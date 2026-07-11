# Claude Code HTTP Hook Monitor — 仕様書

## 目的

複数の Claude Code セッションが「作業中」か「ユーザーの入力待ち」かを、一覧でひと目に把握できるようにする。

## 実装言語

Python

## 機能要件

### HTTP 受信

- Claude Code のフックから送られてくる HTTP POST リクエストを受信する
- 受信したイベントをもとにセッション状態を更新する（内容に対して判断・介入は行わない）
- レスポンスは常に `200 OK` を返す（空ボディ）
- エンドポイントは `/hooks` 固定
- リッスンするポート番号は設定で変更可能とする

### 表示

- セッション ID（`session_id`）ごとに行を設け、現在の状態を一覧表示する
- 各セッション行に Delete ボタンを配置し、手動でその行を削除できる
- GUI は常に最前面表示（他ウィンドウより手前）

### 通知音

- コントロールバーに「許可待ちで音を鳴らす」チェックボックスを設け、ユーザーが有効／無効を切り替えられるようにする（デフォルトは無効）
- 有効時、セッションが新規に「許可待ち」状態へ遷移した瞬間にシステムベル音（tkinter `bell()`、OS 非依存）を鳴らす
- 既に「許可待ち」状態のセッションが再度同じイベントを受けても、状態が変化しない限り音は鳴らさない

## セッション状態とイベントの対応

| セッション状態 | トリガーイベント | 補足 |
|-------------|--------------|------|
| 待機中（入力待ち） | `SessionStart` | セッション開始直後 |
| **作業中** | `UserPromptSubmit` | プロンプト受付 → 作業開始 |
| 作業中（ツール実行中） | `PreToolUse` | 実行中のツール名・コマンドを補足表示 |
| **許可待ち** | `PermissionRequest` | ユーザーへの許可ダイアログ表示中 |
| **作業中** | `PostToolUse` | 許可承認後のツール完了 → 「許可待ち」を解除 |
| **作業中** | `PermissionDenied` | 許可拒否 → Claude は作業継続 |
| **待機中（入力待ち）** | `Stop` | 応答完了 → ユーザー待ち |
| **待機中（入力待ち）** | `StopFailure` | API エラーで応答終了 → ユーザー待ち |
| 終了 | `SessionEnd` | セッション行を一覧から削除 |

## 表示レイアウト（イメージ）

```
┌─────────────────────────────────────────────────────────┐
│  Claude Code Monitor                                    │
├──────────────┬─────────────────┬───────────────────────┤
│ Session ID   │ 状態            │ 詳細                   │
├──────────────┼─────────────────┼───────────────────────┤
│ abc123       │ ● 作業中        │ Bash: npm test        │ [Delete] │
│ def456       │ ○ 入力待ち      │ Stop 14:32            │ [Delete] │
│ ghi789       │ ⚠ 許可待ち      │ Bash: rm -rf /tmp/x  │ [Delete] │
└──────────────┴─────────────────┴───────────────────────┴──────────┘
```

## 受信データ形式

HTTP POST、`Content-Type: application/json`。

共通フィールド：

```json
{
  "session_id": "abc123",
  "hook_event_name": "PreToolUse",
  "transcript_path": "/path/to/transcript.jsonl",
  "cwd": "/current/working/directory",
  "permission_mode": "default"
}
```

`PreToolUse` / `PostToolUse` では `tool_name`・`tool_input` が、`UserPromptSubmit` では `prompt` が追加される。

## 参考

- [Claude Code フック仕様](https://code.claude.com/docs/ja/hooks)
