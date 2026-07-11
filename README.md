# Claude Code HTTP Hook Monitor

複数の Claude Code セッションが「作業中」か「入力待ち」かを、一覧でひと目に把握できる GUI モニター。

Claude Code の HTTP フックイベントを受信し、セッションごとの状態をリアルタイム表示します。

```
┌──────────────────────────────────────────────────────────────┐
│  Claude Code Monitor  (127.0.0.1:58080/hooks)               │
├──────────────┬─────────────────┬──────────────────┬─────────┤
│ Session ID   │ 状態            │ 詳細              │         │
├──────────────┼─────────────────┼──────────────────┼─────────┤
│ abc123...    │ ● 作業中        │ Bash: npm test   │ Delete  │
│ def456...    │ ○ 入力待ち      │ Stop 14:32       │ Delete  │
│ ghi789...    │ ⚠ 許可待ち      │ Bash: rm -rf ... │ Delete  │
└──────────────┴─────────────────┴──────────────────┴─────────┘
```

## セットアップ

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## 起動

```bash
.venv\Scripts\python monitor.py
```

## Claude Code 側の設定

`~/.claude/settings.json` に以下を追加します。これがないとイベントが届きません。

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
    "StopFailure":        [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "SessionEnd":         [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }]
  }
}
```

設定後、Claude Code を再起動してください。

## 設定ファイル

`config.json` でポートとホストを変更できます。

```json
{
  "port": 58080,
  "host": "127.0.0.1"
}
```

| キー | デフォルト | 説明 |
|------|-----------|------|
| `port` | `58080` | リッスンするポート番号 |
| `host` | `"127.0.0.1"` | バインドするホスト。`"0.0.0.0"` で全インターフェース受信 |

`config.json` を変更した場合は、モニターの再起動と settings.json の URL 更新が必要です。

## 表示される状態

| 表示 | 意味 |
|------|------|
| ○ 入力待ち | ユーザーの次のプロンプトを待っている |
| ● 作業中 | Claude が応答を生成中 |
| ● ツール実行中 | ツール（Bash, Edit 等）を実行中。詳細欄にコマンドを表示 |
| ⚠ 許可待ち | ユーザーへの許可ダイアログが表示されている |
| ✕ エラー停止 | API エラーで応答が終了した |

## 操作

- **列幅変更**：ヘッダーのカラム境界をドラッグ
- **行削除**：各行右端の Delete ボタン（`SessionEnd` イベントでも自動削除）
- **ウィンドウ**：常に最前面表示
- **簡易表示**：右上の「簡易表示」ボタンでステータスごとの件数のみを表示する小さいビューに切り替え。「詳細表示」ボタンで元のサイズ・位置に戻る
- **通知音**：コントロールバーの「許可待ちで音を鳴らす」チェックボックス（デフォルト OFF）を有効にすると、セッションが新規に「⚠ 許可待ち」状態になった瞬間にシステムベル音を鳴らす

```
┌──────────────────────────────────────────────────────┐
│                                          [詳細表示]   │
│  ○ 入力待ち  ● 作業中  ● ツール  ⚠ 許可待ち  ✕ エラー │
│      2           1        0          0        0       │
└──────────────────────────────────────────────────────┘
```

---

# Claude Code HTTP Hook Monitor (English)

A GUI monitor that gives you an at-a-glance view of whether each Claude Code session is working or waiting for input.

Receives HTTP hook events from Claude Code and displays per-session status in real time.

```
┌──────────────────────────────────────────────────────────────┐
│  Claude Code Monitor  (127.0.0.1:58080/hooks)               │
├──────────────┬─────────────────┬──────────────────┬─────────┤
│ Session ID   │ Status          │ Detail           │         │
├──────────────┼─────────────────┼──────────────────┼─────────┤
│ abc123...    │ ● Working       │ Bash: npm test   │ Delete  │
│ def456...    │ ○ Waiting       │ Stop 14:32       │ Delete  │
│ ghi789...    │ ⚠ Permission    │ Bash: rm -rf ... │ Delete  │
└──────────────┴─────────────────┴──────────────────┴─────────┘
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Start

```bash
.venv\Scripts\python monitor.py
```

## Claude Code Configuration

Add the following to `~/.claude/settings.json`. Without this, no events will be received.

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
    "StopFailure":        [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }],
    "SessionEnd":         [{ "hooks": [{ "type": "http", "url": "http://localhost:58080/hooks" }] }]
  }
}
```

Restart Claude Code after saving the settings.

## Configuration File

Port and host can be changed via `config.json`.

```json
{
  "port": 58080,
  "host": "127.0.0.1"
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `port` | `58080` | Port number to listen on |
| `host` | `"127.0.0.1"` | Bind address. Use `"0.0.0.0"` to accept connections on all interfaces |

If you change `config.json`, restart the monitor and update the URL in `settings.json`.

## Session States

| Display | Meaning |
|---------|---------|
| ○ Waiting | Waiting for the user's next prompt |
| ● Working | Claude is generating a response |
| ● Tool Running | Executing a tool (Bash, Edit, etc.). The command is shown in the Detail column |
| ⚠ Permission | A permission dialog is being shown to the user |
| ✕ Error | Response ended due to an API error |

## Controls

- **Resize columns**: Drag the column dividers in the header
- **Delete a row**: Click the Delete button at the right of each row (rows are also removed automatically on `SessionEnd`)
- **Window**: Always stays on top
- **Compact mode**: Click the "簡易表示" button (top-right) to switch to a compact view showing only per-status session counts. Click "詳細表示" to return to the full view at the previous size and position.
- **Sound notification**: Enable the "許可待ちで音を鳴らす" checkbox in the control bar (off by default) to play a system bell whenever a session newly enters the "⚠ Permission" state.

```
┌──────────────────────────────────────────────────────┐
│                                        [詳細表示]     │
│  ○ Waiting  ● Working  ● Tool  ⚠ Permission  ✕ Error │
│      2           1        0          0           0    │
└──────────────────────────────────────────────────────┘
```
