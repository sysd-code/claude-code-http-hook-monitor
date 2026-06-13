import json
import queue
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path

from flask import Flask, request

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def load_config():
    path = Path(__file__).parent / "config.json"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}

CONFIG = load_config()
PORT = CONFIG.get("port", 58080)

# ---------------------------------------------------------------------------
# State definitions
# ---------------------------------------------------------------------------

# status -> (label text, color)
STATUS_DEF = {
    "waiting":    ("○ 入力待ち",    "#888888"),
    "working":    ("● 作業中",      "#22aa22"),
    "tool":       ("● ツール実行中", "#2266cc"),
    "permission": ("⚠ 許可待ち",   "#dd8800"),
    "error":      ("✕ エラー停止",  "#cc2222"),
}

def event_to_state(data: dict) -> tuple[str, str] | None:
    """Return (status, detail) or None to ignore the event."""
    event = data.get("hook_event_name", "")
    tool_name = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}
    command = tool_input.get("command", "")
    tool_detail = f"{tool_name}: {command}" if command else tool_name

    match event:
        case "SessionStart":
            return ("waiting", "")
        case "UserPromptSubmit":
            return ("working", "")
        case "PreToolUse":
            return ("tool", tool_detail)
        case "PermissionRequest":
            return ("permission", tool_detail)
        case "Stop":
            return ("waiting", f"Stop {datetime.now().strftime('%H:%M')}")
        case "StopFailure":
            reason = data.get("stop_reason", "")
            return ("error", f"Error: {reason}" if reason else "Error")
        case "SessionEnd":
            return ("__delete__", "")
        case _:
            return None

# ---------------------------------------------------------------------------
# HTTP server (Flask, background thread)
# ---------------------------------------------------------------------------

flask_app = Flask(__name__)
event_queue: queue.Queue = queue.Queue()


@flask_app.route("/hooks", methods=["POST"])
def receive_hook():
    data = request.get_json(force=True, silent=True) or {}
    event_queue.put(data)
    return "", 200


def start_server(port: int):
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)
    flask_app.run(host="0.0.0.0", port=port, use_reloader=False)

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class MonitorApp:
    ROW_PAD = 4
    COL_WIDTHS = (260, 160, 340)  # session_id, status, detail

    def __init__(self, root: tk.Tk, port: int):
        self.root = root
        self.root.title(f"Claude Code Monitor  (:{port}/hooks)")
        self.root.wm_attributes("-topmost", True)
        self.root.resizable(True, True)

        self._rows: dict[str, dict] = {}  # session_id -> {frame, status_var, detail_var}
        self._build_ui()
        self._poll_queue()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#222222")
        header.pack(fill="x")
        for text, width in zip(("Session ID", "状態", "詳細"), self.COL_WIDTHS):
            tk.Label(
                header, text=text, width=width // 8, anchor="w",
                bg="#222222", fg="white", font=("Consolas", 10, "bold"),
                padx=6, pady=4,
            ).pack(side="left")
        tk.Label(header, text="", width=8, bg="#222222").pack(side="left")

        # Scrollable body
        self._canvas = tk.Canvas(self.root, bg="#1a1a1a", highlightthickness=0)
        scrollbar = tk.Scrollbar(self.root, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._body = tk.Frame(self._canvas, bg="#1a1a1a")
        self._body_window = self._canvas.create_window((0, 0), window=self._body, anchor="nw")

        self._body.bind("<Configure>", self._on_body_resize)
        self._canvas.bind("<Configure>", self._on_canvas_resize)

    def _on_body_resize(self, _event):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_resize(self, event):
        self._canvas.itemconfig(self._body_window, width=event.width)

    # ------------------------------------------------------------------
    # Queue polling
    # ------------------------------------------------------------------

    def _poll_queue(self):
        try:
            while True:
                data = event_queue.get_nowait()
                self._process_event(data)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _process_event(self, data: dict):
        session_id = data.get("session_id")
        if not session_id:
            return

        result = event_to_state(data)
        if result is None:
            return

        status, detail = result

        if status == "__delete__":
            self._remove_row(session_id)
        else:
            if session_id not in self._rows:
                self._add_row(session_id)
            self._update_row(session_id, status, detail)

    # ------------------------------------------------------------------
    # Row management
    # ------------------------------------------------------------------

    def _add_row(self, session_id: str):
        frame = tk.Frame(self._body, bg="#1a1a1a", pady=self.ROW_PAD)
        frame.pack(fill="x", padx=2)

        sid_label = tk.Label(
            frame, text=session_id[:32], anchor="w",
            width=self.COL_WIDTHS[0] // 8,
            bg="#1a1a1a", fg="#cccccc", font=("Consolas", 10),
            padx=6,
        )
        sid_label.pack(side="left")

        status_var = tk.StringVar()
        status_color_var = {"color": "#888888"}
        status_label = tk.Label(
            frame, textvariable=status_var, anchor="w",
            width=self.COL_WIDTHS[1] // 8,
            bg="#1a1a1a", fg="#888888", font=("Consolas", 10),
            padx=6,
        )
        status_label.pack(side="left")

        detail_var = tk.StringVar()
        detail_label = tk.Label(
            frame, textvariable=detail_var, anchor="w",
            width=self.COL_WIDTHS[2] // 8,
            bg="#1a1a1a", fg="#aaaaaa", font=("Consolas", 10),
            padx=6,
        )
        detail_label.pack(side="left")

        delete_btn = tk.Button(
            frame, text="Delete", font=("Consolas", 9),
            bg="#444444", fg="#cccccc", relief="flat", padx=6, pady=2,
            command=lambda sid=session_id: self._remove_row(sid),
        )
        delete_btn.pack(side="left", padx=4)

        self._rows[session_id] = {
            "frame": frame,
            "status_label": status_label,
            "status_var": status_var,
            "detail_label": detail_label,
            "detail_var": detail_var,
        }

    def _update_row(self, session_id: str, status: str, detail: str):
        row = self._rows[session_id]
        label_text, color = STATUS_DEF.get(status, ("?", "#888888"))
        row["status_var"].set(label_text)
        row["status_label"].configure(fg=color)
        row["detail_var"].set(detail)

    def _remove_row(self, session_id: str):
        row = self._rows.pop(session_id, None)
        if row:
            row["frame"].destroy()

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    server_thread = threading.Thread(target=start_server, args=(PORT,), daemon=True)
    server_thread.start()

    root = tk.Tk()
    root.configure(bg="#1a1a1a")
    root.geometry("840x300")
    MonitorApp(root, PORT)
    root.mainloop()


if __name__ == "__main__":
    main()
