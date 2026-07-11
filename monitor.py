import argparse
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

def _parse_args():
    parser = argparse.ArgumentParser(description="Claude Code HTTP Hook Monitor")
    parser.add_argument("--host", default=None, help="Bind host (e.g. 0.0.0.0)")
    parser.add_argument("--port", type=int, default=None, help="Bind port")
    return parser.parse_args()

_args = _parse_args()
PORT = _args.port if _args.port is not None else CONFIG.get("port", 58080)
HOST = _args.host if _args.host is not None else CONFIG.get("host", "127.0.0.1")

# ---------------------------------------------------------------------------
# State definitions
# ---------------------------------------------------------------------------

STATUS_DEF = {
    "waiting":    ("○ 入力待ち",    "#888888"),
    "working":    ("● 作業中",      "#22aa22"),
    "tool":       ("● ツール実行中", "#2266cc"),
    "permission": ("⚠ 許可待ち",   "#dd8800"),
    "error":      ("✕ エラー停止",  "#cc2222"),
}

def event_to_state(data: dict) -> tuple[str, str] | None:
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
        case "PostToolUse":
            return ("working", "")
        case "PostToolUseFailure":
            return ("working", "")
        case "PermissionDenied":
            return ("working", "")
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
# HTTP server
# ---------------------------------------------------------------------------

flask_app = Flask(__name__)
event_queue: queue.Queue = queue.Queue()


@flask_app.route("/hooks", methods=["POST"])
def receive_hook():
    data = request.get_json(force=True, silent=True) or {}
    event_name = data.get("hook_event_name", "UNKNOWN")
    session_id = data.get("session_id", "")[:12]
    print(f"[HOOK] {event_name} | session={session_id}", flush=True)
    event_queue.put(data)
    return "", 200


def start_server(host: str, port: int):
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    flask_app.run(host=host, port=port, use_reloader=False)

# ---------------------------------------------------------------------------
# Resizable header
# ---------------------------------------------------------------------------

class ResizableHeader(tk.Canvas):
    """Column header that lets the user drag dividers to resize columns."""

    DIVIDER_HIT = 5   # px tolerance for grabbing a divider
    HEIGHT = 26
    BG = "#222222"
    FG = "white"
    DIVIDER_COLOR = "#555555"

    def __init__(self, parent, col_names: list[str], col_widths: list[int],
                 on_resize, **kw):
        super().__init__(parent, height=self.HEIGHT, bg=self.BG,
                         highlightthickness=0, **kw)
        self._col_names = col_names
        self._col_widths = col_widths   # shared mutable list
        self._on_resize = on_resize
        self._drag_col: int | None = None
        self._drag_start_x: int = 0
        self._drag_start_w: int = 0

        self.bind("<Motion>", self._on_motion)
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

        self.redraw()

    def redraw(self):
        self.delete("all")
        x = 0
        for i, (name, w) in enumerate(zip(self._col_names, self._col_widths)):
            self.create_text(x + 8, self.HEIGHT // 2, text=name, anchor="w",
                             fill=self.FG, font=("Consolas", 10, "bold"))
            x += w
            self.create_line(x, 0, x, self.HEIGHT, fill=self.DIVIDER_COLOR)

    def _divider_index(self, x: int) -> int | None:
        cumx = 0
        for i, w in enumerate(self._col_widths[:-1]):
            cumx += w
            if abs(x - cumx) <= self.DIVIDER_HIT:
                return i
        return None

    def _on_motion(self, event):
        cursor = "sb_h_double_arrow" if self._divider_index(event.x) is not None else ""
        self.configure(cursor=cursor)

    def _on_press(self, event):
        col = self._divider_index(event.x)
        if col is not None:
            self._drag_col = col
            self._drag_start_x = event.x
            self._drag_start_w = self._col_widths[col]

    def _on_drag(self, event):
        if self._drag_col is None:
            return
        delta = event.x - self._drag_start_x
        new_w = max(60, self._drag_start_w + delta)
        self._col_widths[self._drag_col] = new_w
        self._on_resize(self._drag_col, new_w)
        self.redraw()

    def _on_release(self, _event):
        self._drag_col = None

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

COL_NAMES = ["Session ID", "状態", "詳細"]
COL_WIDTHS = [260, 160, 340]   # mutable, shared with header and rows
DELETE_COL_W = 72
ROW_HEIGHT = 28
BG = "#1a1a1a"
HEADER_BG = "#222222"


class MonitorApp:
    def __init__(self, root: tk.Tk, host: str, port: int):
        self.root = root
        self.root.title(f"Claude Code Monitor  ({host}:{port}/hooks)")
        self.root.wm_attributes("-topmost", True)
        self.root.resizable(True, True)

        self._col_widths = list(COL_WIDTHS)   # own copy, shared with header
        self._rows: dict[str, dict] = {}
        self._compact_mode = False
        self._prev_geometry = "860x300"
        self._sound_enabled = tk.BooleanVar(value=False)
        self._build_ui()
        self._poll_queue()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Control bar (always visible)
        ctrl_bar = tk.Frame(self.root, bg="#111111")
        ctrl_bar.pack(fill="x", side="top")
        self._toggle_btn = tk.Button(
            ctrl_bar, text="簡易表示",
            command=self._toggle_compact,
            bg="#333333", fg="#cccccc",
            font=("Consolas", 9), relief="flat", padx=8,
        )
        self._toggle_btn.pack(side="right", padx=4, pady=3)

        tk.Checkbutton(
            ctrl_bar, text="許可待ちで音を鳴らす",
            variable=self._sound_enabled,
            bg="#111111", fg="#cccccc", selectcolor="#333333",
            activebackground="#111111", activeforeground="#cccccc",
            font=("Consolas", 9),
        ).pack(side="right", padx=4, pady=3)

        # Full mode frame
        self._full_frame = tk.Frame(self.root, bg=BG)
        self._full_frame.pack(fill="both", expand=True)

        # Header row: resizable columns + fixed-width spacer for Delete column
        header_row = tk.Frame(self._full_frame, bg=HEADER_BG)
        header_row.pack(fill="x")

        self._header = ResizableHeader(
            header_row, COL_NAMES, self._col_widths, self._on_col_resize,
        )
        self._header.pack(side="left", fill="x", expand=True)

        tk.Label(header_row, text="", width=DELETE_COL_W // 8,
                 bg=HEADER_BG).pack(side="left")

        # Scrollable body
        self._scroll_canvas = tk.Canvas(self._full_frame, bg=BG, highlightthickness=0)
        scrollbar = tk.Scrollbar(self._full_frame, orient="vertical",
                                 command=self._scroll_canvas.yview)
        self._scroll_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._scroll_canvas.pack(side="left", fill="both", expand=True)

        self._body = tk.Frame(self._scroll_canvas, bg=BG)
        self._body_win = self._scroll_canvas.create_window(
            (0, 0), window=self._body, anchor="nw"
        )
        self._body.bind("<Configure>", lambda _e: self._scroll_canvas.configure(
            scrollregion=self._scroll_canvas.bbox("all")
        ))
        self._scroll_canvas.bind("<Configure>", lambda e: self._scroll_canvas.itemconfig(
            self._body_win, width=e.width
        ))

        # Compact mode frame (hidden initially)
        self._compact_frame = tk.Frame(self.root, bg=BG)
        self._compact_labels: dict[str, tk.Label] = {}
        counts_row = tk.Frame(self._compact_frame, bg=BG)
        counts_row.pack(expand=True, fill="both", pady=12)
        for key, (label_text, color) in STATUS_DEF.items():
            box = tk.Frame(counts_row, bg=BG, padx=16)
            box.pack(side="left", expand=True)
            tk.Label(box, text=label_text, fg=color, bg=BG,
                     font=("Consolas", 8)).pack()
            count_lbl = tk.Label(box, text="0", fg=color, bg=BG,
                                 font=("Consolas", 20, "bold"))
            count_lbl.pack()
            self._compact_labels[key] = count_lbl

    # ------------------------------------------------------------------
    # Compact mode
    # ------------------------------------------------------------------

    def _toggle_compact(self):
        self._compact_mode = not self._compact_mode
        if self._compact_mode:
            self._prev_geometry = self.root.geometry()
            self._full_frame.pack_forget()
            self._compact_frame.pack(fill="both", expand=True)
            self._toggle_btn.configure(text="詳細表示")
            self._refresh_compact()
            self.root.geometry("700x100")
        else:
            self._compact_frame.pack_forget()
            self._full_frame.pack(fill="both", expand=True)
            self._toggle_btn.configure(text="簡易表示")
            self.root.geometry(self._prev_geometry)

    def _refresh_compact(self):
        counts: dict[str, int] = {k: 0 for k in STATUS_DEF}
        for row in self._rows.values():
            st = row.get("status_key", "waiting")
            counts[st] = counts.get(st, 0) + 1
        for key, lbl in self._compact_labels.items():
            lbl.configure(text=str(counts.get(key, 0)))

    # ------------------------------------------------------------------
    # Column resize callback
    # ------------------------------------------------------------------

    def _on_col_resize(self, col_idx: int, new_w: int):
        for row in self._rows.values():
            row["cells"][col_idx].configure(width=new_w)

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

    def _make_cell(self, parent, col_idx: int, **label_kw) -> tuple[tk.Frame, tk.Label]:
        cell = tk.Frame(parent, width=self._col_widths[col_idx],
                        height=ROW_HEIGHT, bg=BG)
        cell.pack_propagate(False)
        cell.pack(side="left")
        label = tk.Label(cell, bg=BG, anchor="w", padx=6,
                         font=("Consolas", 10), **label_kw)
        label.pack(fill="both", expand=True)
        return cell, label

    def _add_row(self, session_id: str):
        frame = tk.Frame(self._body, bg=BG)
        frame.pack(fill="x", padx=2, pady=2)

        cells: list[tk.Frame] = []

        cell0, sid_lbl = self._make_cell(frame, 0, text=session_id[:40], fg="#cccccc")
        cells.append(cell0)

        status_var = tk.StringVar()
        cell1, status_lbl = self._make_cell(frame, 1, textvariable=status_var, fg="#888888")
        cells.append(cell1)

        detail_var = tk.StringVar()
        cell2, detail_lbl = self._make_cell(frame, 2, textvariable=detail_var, fg="#aaaaaa")
        cells.append(cell2)

        # Delete button (fixed width, not resizable)
        del_frame = tk.Frame(frame, width=DELETE_COL_W, height=ROW_HEIGHT, bg=BG)
        del_frame.pack_propagate(False)
        del_frame.pack(side="left", padx=4)
        tk.Button(
            del_frame, text="Delete", font=("Consolas", 9),
            bg="#444444", fg="#cccccc", relief="flat",
            command=lambda sid=session_id: self._remove_row(sid),
        ).pack(fill="both", expand=True)

        self._rows[session_id] = {
            "frame": frame,
            "cells": cells,
            "status_var": status_var,
            "status_label": status_lbl,
            "detail_var": detail_var,
            "status_key": "waiting",
        }

    def _update_row(self, session_id: str, status: str, detail: str):
        row = self._rows[session_id]
        prev_status = row["status_key"]
        row["status_key"] = status
        label_text, color = STATUS_DEF.get(status, ("?", "#888888"))
        row["status_var"].set(label_text)
        row["status_label"].configure(fg=color)
        row["detail_var"].set(detail)
        if status == "permission" and prev_status != "permission" and self._sound_enabled.get():
            self.root.bell()
        if self._compact_mode:
            self._refresh_compact()

    def _remove_row(self, session_id: str):
        row = self._rows.pop(session_id, None)
        if row:
            row["frame"].destroy()
        if self._compact_mode:
            self._refresh_compact()

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    threading.Thread(target=start_server, args=(HOST, PORT), daemon=True).start()
    root = tk.Tk()
    root.configure(bg=BG)
    root.geometry("860x300")
    MonitorApp(root, HOST, PORT)
    root.mainloop()


if __name__ == "__main__":
    main()
