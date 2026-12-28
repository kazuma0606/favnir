# DELE 観察画面の読み取り手順

v0.6.1、2026-12-27。[全 53 件の JSON](data/2026-12-27-state-events.json) は以下のコマンドの出力。画面の開発にはこのファイルだけでも使える。イベントの順番は `seq` で決める。

## 読み取りコマンド

```bash
# loop/ で実行。状態ストアは実行側が初期化したものを指定する。
uv run --locked dele --state-dir ../../dele-state state show --json
uv run --locked dele --state-dir ../../dele-state state events --json
uv run --locked dele --state-dir ../../dele-state state events --json --after 16
uv run --locked dele --state-dir ../../dele-state state artifact "$sha256"
```

3 つとも書き手のロックを取らず、SQLite を `mode=ro` で開く。終了コード 0 のときだけ標準出力を使う。診断は標準エラーに出る。画面に `init`・`run`・`resume` は不要。

- **いま**　既存の `show`（`dele.state.show/1`）の `current_run` は実行中の run、なければ直近の run、実行前は null。`runs[].state` で稼働中か確認する。`current_run.tasks[].open_step` は `{step_id, kind}` または null。開いた段は「終了未確認」を表し、プロセスの生存までは示さない。`show` には置き場の絶対パスがあるため、共有する見本には含めていない。
- **試み**　`events` を `run_id`・`task_id`・`attempt_id` でまとめる。番号は `attempt.started.payload.number`。試みの結果は `attempt.finished` の `payload.outcome`・`reason`・`detail` を使う。最後の段が掃除や報告の成功でも、それより前の段で失敗していることがある。
- **1 回の試み**　`step_id` で開始、終了、放棄を結ぶ。段の名前は `step.started` の `payload.step`。開始だけでも指示を開ける。成果物を選び、`artifacts[].sha256` を `artifact` に渡す。

### イベントと差分

`events --json` の最上位は `schema`（`dele.state.events/1`）、`dele_version`（読み取り側）、`format`（`dele.state/1`）、`store_id`、`after`、`last_seq`、`events`。1 件ごとに次の全項目がある。

| 項目 | 意味 |
|---|---|
| `seq`、`event_id`、`kind` | ストア内の連番、イベントの ID、種類 |
| `run_id`、`task_id`、`attempt_id`、`step_id` | 対象の ID。該当しないものは null |
| `payload` | 種類ごとの JSON オブジェクト |
| `artifacts` | 添付順の配列。各要素は `name`、`sha256`、`size`（バイト）。添付がなければ空配列 |
| `recorded_at` | 記録日時。UTC、ミリ秒 |

初回の `after` は 0。次からは処理し終えた最大の `seq` を `--after` に渡す。0 以上の符号付き 64 ビット整数を受け付け、指定値より大きいものだけを昇順で返す。差分が空でも `events: []` と同じスナップショットのストア全体の末尾 `last_seq`（空のストアでは null）を返す。`store_id` が変わった、または末尾が後退した場合は先頭から読み直す。`show` と `events` は別々の読み取りなので、`show.events.last_seq` を使って未読分を飛ばさない。

### ADR-005 と実装の対応

[ADR-005 §3・§4](../adr/005-state-store.md) のイベント 14 種の名前、必須項目と状態遷移に変更はない。次の表は `payload` 内の項目名。`step.finished` には段の名前を繰り返さない。再開時の照合で放棄した段は `step.abandoned` で閉じる。

| `kind` | `payload` |
|---|---|
| `run.started` | `base_commit`、`roadmap`、`dele_version`、任意の `evaluator_commit` |
| `run.stopped` | `reason`、`detail` |
| `run.resumed`、`task.escalated`、`task.reopened`、`step.abandoned` | `detail` |
| `run.completed`、`task.started`、`task.passed` | 空オブジェクト |
| `task.added` | `key`、`title` |
| `attempt.started` | `number` |
| `attempt.finished` | `outcome`（`passed`・`failed`・`aborted`）、`reason`（合格は null）、`detail` |
| `step.started` | `step`（`worktree`・`worker`・`apply`・`precheck`・`evaluate`・`commit`・`cleanup`・`report`）、`intent` |
| `step.finished` | `status`（`succeeded`・`failed`・`error`）、`summary` |

### Worker の入出力

`artifact` は小文字の 16 進 64 桁を受け付け、確定した参照、サイズと SHA-256 を検証後、元のバイト列だけを返す。出力に末尾の改行は足さない。未参照、欠損、破損時は中身を出力しない。`name` は表示に使い、ファイルパスとして解釈しない。

| 段とイベント | 添付 | 内容 |
|---|---|---|
| `worker` の `step.started` | `worker-request.json` | `role`、`model_id`、`messages[]`（`role`・`content`）、`num_ctx`、`max_tokens`、`temperature`、`seed`、`files[]`（文脈に使ったリポジトリ相対名） |
| `worker` の `step.finished` | `worker-response.json` | 受信したままの `text` と `input_tokens`、`output_tokens`、`duration_ns`、`load_ns`、`prompt_eval_ns`、`eval_ns`、`model_digest`、`server_version`。不明な値は null |
| `worker` の `step.finished` | `candidate.patch` | 現行の Worker は返答全体が unified diff。本文の UTF-8 バイト列を適用前に保存する。`apply` の開始でも同じものを参照する |

`payload.intent.request` と `payload.summary.response`・`patch` は対応する SHA-256。`payload.summary.worker` に Worker 名（例 `fake/correct`）、分かる場合だけ `model_id`・`input_tokens`・`output_tokens` を記録する。値 0 は既知の値。偽の Worker の依頼に入る `model_id: "fake"` はモデルの実名を表さない。以前の記録には `files` や概要の追加項目がない場合がある。

時間切れで部分応答を受け取った場合は `partial: true` と返答だけを残し、適用しない。未受信なら返答を作らない。強制終了で終了イベントがなければ開始時に確定した指示までたどれる。記録対象に環境や通信の認証情報を含めない。指示と返答の本文はそのまま残るため、秘密を渡さず、画面ではテキストとして扱う。

### 評価の途中経過

`eval --out DIR` では `DIR/progress.json`。制御ループでは開いている `evaluate` の `step.started.payload.intent.area`（`e/<step_id>`）に `out/progress.json` を続け、状態の置き場から相対的に読む。

- `schema` は `dele.eval.progress/1`。`eval_run_id` は評価器側の ID。`updated_at` は UTC、ミリ秒。`current_gate` は `G3` など、段の合間や終了後は null。
- `gates[]` は選択したゲートの `id`、`status`、`started_at`、`finished_at`。時刻は未到達なら null。状態は `pending`・`running`・`pass`・`fail`・`known_failure`・`skipped`・`error`・`interrupted`。
- 候補が上書きできるため表示に限る。リンクをたどらず、欠損・破損なら進捗不明とし、段が閉じたら表示を切り替える。強制終了では最後の表示が残り得る。確定した評価は `step.finished.payload.summary.verdict`、試みの結果は `attempt.finished.payload.outcome` で確認する。

## 見本の確認箇所

別の検証用リポジトリで偽の Worker と制御ループを実行した。Git、状態ストア、成果物、読み取りコマンドは実物。評価の外部コマンドはテスト用に置き換えた。Favnir の実評価は [v0.6.0 の計測](2026-12-21-single-task.md) を参照。

| `seq` | シナリオ | 確認点 |
|---|---|---|
| 1〜16 | `bad_patch` | 7 が指示、8 が返答とパッチ、10 の `apply` で失敗、15 が `failed / patch_failed` |
| 17〜39 | `correct` | 23 が指示、24 が返答とパッチ、29〜30 が評価、32 が候補の保存、37 が `passed` |
| 40〜53 | `timeout` | 46 が指示、47 は未受信で添付なし、52 が `failed / timeout` |

`state verify` を通し、`--after 16` の 37 件が末尾と一致すること、全 25 種の SHA-256 を `artifact` で取り出し、長さとハッシュが一致することを確認した。
