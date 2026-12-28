# DELE v0.6.1　観察画面のための記録と読み取り

2026-12-27。v0.6.0 を前提に、画面から書き手を操作せずに試行の流れをたどれるようにする。[ADR-005 §6・§8](../../adr/005-state-store.md) に従う。画面の実装は範囲外。

## 1　イベント

`dele --state-dir DIR state events --json [--after N]` は `dele.state.events/1` を返す。`schema`、`dele_version`、`format`、`store_id`、`after`、`last_seq`、`events` を持つ。状態の置き場の絶対パスは加えない。

- `N` は 0 以上の符号付き 64 ビット整数、既定は 0。`seq > N` の確定済みレコードだけを昇順で返す。各イベントは `seq`、`event_id`、`kind`、`run_id`、`task_id`、`attempt_id`、`step_id`、`payload`、`artifacts`、`recorded_at` を持つ。該当しない ID は null。`payload` はオブジェクト。`artifacts` は添付順の配列で、各要素は `name`、`sha256`、`size`（バイト）。
- `last_seq` は同じ読み取り時点でのストア全体の末尾。空なら null。差分がなくても `events` は配列。`store_id` が変わるか末尾が後退したら、画面は過去の表示を破棄して先頭から読み直す。
- `show` と同じ読み取り専用の接続とスナップショットを使う。書き手のロックは取得しない。履歴全体の正当性の検査は `state verify` に任せる。

## 2　Worker

- `worker` の `step.started` に `worker-request.json` を添付する既存の順序を維持する。呼び出し前に全文を確定する。メッセージの順、話者、本文と生成条件に、文脈に使ったファイルのリポジトリ相対名 `files` を加える。添付のためにファイルを読み直さない。
- `step.finished` の `worker-response.json` は抽出前の `text` を保持する。現行の契約では返答全体が unified diff なので、同じ本文の UTF-8 バイトを `candidate.patch` として保存する。適用が失敗しても両方残す。
- 時間切れに部分応答があれば返答だけを添付して `partial: true` とする。受け取っていないものを作らず、部分応答を適用しない。開始後にプロセスが停止しても依頼を読める。
- `payload.summary` に `worker`（既存の Worker 名）、分かる場合だけ `model_id`、`input_tokens`、`output_tokens` を加える。0 と不明を区別する。環境変数、資格情報、例外本文を収集しない。指示や返答の本文はローカルで扱い、秘密を含む入力を Worker に渡さない。

## 3　成果物

`dele --state-dir DIR state artifact SHA256` は確定したイベントから参照されたものに限り、大きさと SHA-256 を照合してからバイト列を標準出力に書く。改行や説明を加えない。未参照・欠損・破損時は失敗し、診断は標準エラーに出す。手順 1 と同じく書き手のロックは取らない。

## 4　途中経過

評価器は選択されたゲートの開始と終了ごとに、出力先の `progress.json`（`dele.eval.progress/1`）を一時ファイルから置換する。現在のゲートと各ゲートの状態・時刻を残す。制御側では `evaluate` の開始イベントの `payload.intent.area` にある状態ディレクトリからの相対名に `out/progress.json` を連結すると見つかる。

候補も書ける表示専用データである。読み書きの失敗、欠落、偽造で合否・保存・再開の判断を変えない。確定した結果はイベントとその成果物を優先する。

## 完了条件

状態機械の前提、必須項目、表、形式 `dele.state/1` を変更しない。既存の状態を読み出せること、同時に書き手がいる場合、差分、異常系と表示専用データの独立性を試す。偽の Worker を通した合格と不合格の出力見本を用意し、ローカルのパスや利用者名を公開しない。
