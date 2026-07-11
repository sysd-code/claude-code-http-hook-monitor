# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 起動

```bash
.venv\Scripts\python monitor.py
```

依存インストール：

```bash
.venv\Scripts\pip install -r requirements.txt
```

## 設定

`config.json` で制御する：

```json
{
  "port": 58080,
  "host": "127.0.0.1"
}
```

- `host` を `"0.0.0.0"` にすると全インターフェースで受信
- ファイルがなければデフォルト値を使用

## アーキテクチャ

単一ファイル `monitor.py` に全ロジックが入っている。

**スレッド構成**：Flask（バックグラウンドスレッド）と tkinter GUI（メインスレッド）を `queue.Queue` で繋ぐ。

```
Claude Code → POST /hooks → Flask thread → event_queue → tkinter after() polling → GUI更新
```

**主要コンポーネント**：

- `event_to_state(data)` — hook イベント名をセッション状態に変換。`None` を返すと無視。
- `ResizableHeader` — Canvas ベースのヘッダー。カラム境界ドラッグで幅変更。`_col_widths` リストを `MonitorApp` と共有。
- `MonitorApp._poll_queue()` — 100ms ごとにキューをドレインして `_process_event` を呼ぶ。`root.after()` で自己スケジュール。
- `MonitorApp._add_row()` / `_update_row()` / `_remove_row()` — セッション行の追加・更新・削除。各行は `cells: list[Frame]` でカラム幅変更に対応。
- `MonitorApp._toggle_compact()` — 詳細表示と簡易表示を切り替え。切り替え前のウィンドウサイズを `_prev_geometry` に保存し、戻るときに復元する。
- `MonitorApp._refresh_compact()` — `_rows` の `status_key` を集計してステータスごとの件数ラベルを更新する。
- `MonitorApp._sound_enabled` — コントロールバーの「許可待ちで音を鳴らす」チェックボックスと連動する `tk.BooleanVar`（デフォルト `False`）。`_update_row()` は遷移前の `status_key` と比較し、新規に `permission` 状態になった時だけ `root.bell()`（tkinter 標準・OS 非依存）で通知音を鳴らす。

**セッション状態遷移**：

```
SessionStart → waiting
UserPromptSubmit → working
PreToolUse → tool（詳細欄にツール名:コマンド）
PermissionRequest → permission
PostToolUse / PostToolUseFailure / PermissionDenied → working（許可待ち解除）
Stop / StopFailure → waiting
SessionEnd → 行削除
```

## Claude Code 側の hook 設定

`~/.claude/settings.json` に以下を追加しないとイベントが届かない：

```json
{
  "hooks": {
    "SessionStart":      [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "UserPromptSubmit":  [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "PreToolUse":        [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "PermissionRequest": [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "PostToolUse":        [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "PostToolUseFailure": [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "PermissionDenied":   [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "Stop":               [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "StopFailure":       [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "SessionEnd":        [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }]
  }
}
```

## 動作確認用 curl

```bash
curl -X POST http://localhost:58080/hooks -H "Content-Type: application/json" \
  -d '{"session_id":"test1","hook_event_name":"SessionStart"}'

curl -X POST http://localhost:58080/hooks -H "Content-Type: application/json" \
  -d '{"session_id":"test1","hook_event_name":"UserPromptSubmit"}'

curl -X POST http://localhost:58080/hooks -H "Content-Type: application/json" \
  -d '{"session_id":"test1","hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"npm test"}}'

curl -X POST http://localhost:58080/hooks -H "Content-Type: application/json" \
  -d '{"session_id":"test1","hook_event_name":"Stop"}'
```
