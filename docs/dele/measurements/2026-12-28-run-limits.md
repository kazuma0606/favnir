# DELE v0.7.0　停止と再開の確認（2026-12-28）

[ADR-007](../adr/007-run-limits.md)・[仕様](../versions/v0.7.0/spec.md)・[試験の記録](../versions/v0.7.0/tasks.md)

Linux、Python 3.14.10、Git 2.56.1。容量不足は実際の空きで複数回確認し、境界値と途中での低下は取得関数を差し替えて再現した。ディスクを埋めず、過去の試行や別のプロジェクトの領域を使わなかった。G4 は実行していない。

## 1. 空き容量が試行開始の条件を満たさない場合

実装中の DELE と基準データだけを検証用の Git リポジトリに固定し、基準 `9f319ac` のオブジェクトは元のリポジトリから読み取った。見本の `evaluator_commit` はこの検証用のコミットを指す。試行を開始できた場合にもビルドを必要としない `bad_patch` を指定した。

```bash
uv run --locked dele --state-dir "$state" state init
uv run --locked dele --state-dir "$state" run --scenario bad_patch --json
uv run --locked dele --state-dir "$state" state events --json
uv run --locked dele --state-dir "$state" state verify
uv run --locked dele --state-dir "$state" resume "$run_id" --json
uv run --locked dele --state-dir "$state" state events --json --after 4
```

`$state` はリポジトリの外に用意した新しい置き場。`$run_id` は `run` の出力の `run_id`。

| 確認 | 結果 |
|---|---|
| `state` と `git` の空き | 見本の実行ではどちらも 27,827,011,584 バイト。同じボリューム。開始条件は各 30,000,000,000 バイト |
| `run` | 終了コード 3、`state=stopped`、`stop_reason=limit`、`attempts=0`、`failed=0`。作業ツリー・評価領域とも作成せず |
| `state verify` | 整合性、再生、状態の写し、成果物がすべて正常。参照なし・書きかけ各 0 件 |
| `resume` | 終了コード 3、返った JSON は元と同じ。追記は 0 件、`last_seq=4` |

[4 件のイベント](data/2026-12-28-limit-events.json)は `run.started`、`task.added`、`task.started`、`run.stopped` の順。
`state artifact <sha256>` で [開始時の上限](data/2026-12-28-limit-policy.json)と[停止時の観測](data/2026-12-28-limit-resources.json)を読み、バイト数と SHA-256 がイベントの参照に一致した。
同じ条件で別の置き場でも確認した。書き手の排他と `.dele-active` がある間に別プロセスから全イベント、`--after 2` の 2 件、成果物を読み出し、記録は変わらなかった。

### 画面での読み方

試行前に止まると `task.started` と `run.stopped` の間に `attempt.started` がない。タスクは `in_progress` のままなので、実行中かどうかは実行の状態で判断する。
不合格と次の試行の間に止まったときも、直前の試行の `outcome` と実行の `stop_reason` を区別する。観測項目は[仕様](../versions/v0.7.0/spec.md#観察用の記録)を参照。

## 2. 同じタスクでの再試行

[74 件のイベント](data/2026-12-28-retry-events.json)を、[試験用の小さなリポジトリ](../../../loop/tests/controller_support.py)で取得した。
基準と評価器はこの対照用のコミット。Git による作業ツリーの作成・削除、パッチの適用、事前検査、状態ストア、報告と保存の照合は実際の処理を使った。
空き容量は両方とも 30 GB ちょうどに固定した。評価は偽のビルドツールで行い、Favnir 本体の評価や採用とは分けて扱う。

| seq | 応答と結果 |
|---|---|
| 1〜15 | 1 実行目。壊れたパッチで `patch_failed` |
| 16〜35 | 別の作業ツリーで試験用パッチを通過させ、検証用リポジトリのローカル参照だけに保存。試行 2 回、不合格 1 回、実行は `completed` |
| 36〜50 | 2 実行目。壊れたパッチで `patch_failed` |
| 51〜62 | 変更なしで `no_change` |
| 63〜72 | Worker 単独の時間切れで `timeout`。試行 3 回、不合格 3 回 |
| 73〜74 | `task.escalated`、`run.stopped` の順。停止理由は `needs_human` |

- 5 試行とも Worker の指示は `step.started` にあった。34 個の異なる成果物を読み出し、全件でサイズと SHA-256 が一致した。
- 各実行の直後の `resume` は結果を変えなかった。4 回目の試行や二重保存はなく、作業ツリーの残りは 0 件。評価した 1 件は `out/result.json` を保持し、専用の `target` と `tmp` を削除した。
- `--after` の値を 0 から 11 ずつ進め、返る列が毎回全件の該当区間と一致することを確認した。
- 上の 2 例と [v0.6.1 の実評価 53 件](data/2026-12-28-state-events.json)を、画面の `parseEvent` と `buildHistory` で読み込んだ。各例の先頭から 1 件ずつ増やして全時点を確認し、読めないイベントは 0 件だった。画面の実装は変更していない。

## 3. プロセスと資源

- Linux で親が終了コード 0 または 43 で先に終了し、別セッションの孫がファイルに書き続ける場合を試した。ファイルの増加が止まり、孫のプロセスが回収されることを確認した。書き手だけを強制終了した場合も監視役が回収し、目印が消えた。
- 監視対象の処理中に空きの取得値を下げると、その子孫だけが停止した。対照として試験側が起動した別のプロセスは停止しなかった。監視中に目印が差し替わった場合、次の起動を拒否し、目印を保持した。
- 制御側と評価器がそれぞれ監視役を持つ構成でも、評価器役の子から別セッションの孫を起動した。孫が書き込みを始めた時点で空きの取得値を 0 にした 6 回すべてで、3 プロセスの終了と目印の消去を確認した。起動から終了確認まで 0.667〜0.772 秒。実際のビルドは行わず小さな Python のプログラムを使用した。
- 検証用に上限を 40 MiB にした別の対照で、孫だけが 48 MiB を確保する処理を実行した。起動から停止確認までの一例は 0.256 秒、観測した RSS 合計の最大値は 67,149,824 バイト、停止理由は `memory`。目印の残りはなかった。
- Linux では 100 ms ごとの観測の間に上限を超え得る。RSS の合計には共有ページの重複も含む。12 GiB の実運用値までメモリを使う試験や G4 の実行はしていない。
- ディスクは開始時 30 GB、処理中 15 GB のそれぞれで 1 バイト下、一致、1 バイト上を試した。どちらか一方の不足で止まり、読み取り失敗は `environment`。6 時間の境界と Worker の時間切れは時計を差し替えて区別した。
- 実際の子が起動した時点で単調時計の取得値だけを進め、実行開始から 21,600 秒ちょうどにした。子の処理が終了する前に `time` で止まり、回収後に監視の目印が消えた。
- 保存前の不足では参照を作らず、保存開始後の不足では参照の照合を優先した。同じ木を再び作ったときは評価を繰り返さず `limit` で停止した。

### 監視役が異常終了した場合

小さなリポジトリで偽の Worker を `crash` にした。`seq=7` の `step.started` で指示の保存を確認した後、復旧時の監視役の入口だけを試験用の処理に差し替えた。
この処理は指示を受け取ってから外部コマンドを一つも起動せず、`os._exit(79)` で終了する。
残った `.dele-active` により、開き直しても `run` と `resume` は外部コマンドの起動前に拒否された。作業ツリーが 1 件残り、イベントと指示は読み取れた。
対象を起動せずに監視役が終了したと確認できるこの対照に限り、目印を退避して `resume` を実行した。
試行は `interrupted`、不合格は 0 回。Worker の起動は合計 1 回。作業ツリーが片付き、その後の再開でも `seq=14` のまま、整合性検査は正常だった。

## 4. 評価前の実環境の確認

検証用の linked worktree に対し、評価器を制御側と同じ照合用の値の受け渡しで `--gate G3` のみに絞って起動した。
このホストでは `io_uring` を初期化できず、終了コード 3。`resource-stop.json` の `cause` は `environment`、`code` は `io_uring` で、照合用の値は一致した。
ゲートのログ、`progress.json`、`result.json` は作成されなかった。

個々の確認を別々に実行した結果、OS から利用可能な GPU は見つからなかった。OpenSSL 3.5.7、wasm-pack 0.14.0 は起動できた。
通常の PATH にある wasm-bindgen 0.2.130 は基準の 0.2.121 と一致せず、wasm-opt も見つからなかった。ツールの追加、別の Ollama への接続、GPU の解放は行っていない。
[以前のゲストでの実評価](2026-12-21-single-task.md)とは環境が違う。今回の停止確認から Favnir の合否は判断しない。

## 5. Windows 実機での持ち越し

Windows 向けの型検査と、Job の起動失敗・切断・メモリ通知・回収順、ビルド前のロックの代替試験を実施した。
実機では Job 所属とハンドルの継承、親の先行終了、書き手の強制終了、メモリ上限、実行ファイルのロックと解放、ジャンクションの保護を再確認する。
Windows 専用の試験を含む `uv run --locked pytest -q -rs` と、作業ツリーを使う手順の双方を対象とする。

## 6. 完了確認

Linux で `loop/` から uv 0.13.9、Python 3.14.10、basedpyright 1.40.2 を使用した。実行時の追加依存は 0 件。

| 実行した検査 | 結果 |
|---|---|
| `uv run --locked pytest -q -rs --durations=12` | 1,194 件成功、16 件スキップ、失敗なし |
| `uv run --locked python -X warn_default_encoding -m pytest -q -rs --durations=12` | 1,194 件成功、16 件スキップ、失敗なし |
| `uv run basedpyright` と `uv run basedpyright --pythonplatform Windows` | それぞれエラー、警告ともに 0 件 |
| `uv run basedpyright src tests ../docs/dele/measurements/scripts/verify_single_task.py` | エラー、警告ともに 0 件 |
| `uv lock --offline --check`、オフラインでのソース配布物と wheel の作成 | 版は 0.7.0。ソース、基準とパッチの計 62 ファイルの同梱と wheel 内のバイト列を確認 |

スキップは Windows のパス 11 件、ファイルの共有モード 2 件、英字の大小を区別しないパスの置換 1 件、ジャンクション 2 件。
v0.6.1 の試験用と実評価のストアを新しい `state verify` で検査した。`state events --json` の各 53 イベントと `--after 16` の各 37 イベントは [試験用の見本](data/2026-12-27-state-events.json)・[実評価の見本](data/2026-12-28-state-events.json)の対応する範囲と一致した。全件の出力で変わったのは外側の `dele_version` だけ。読んだ前後で DB と既存の WAL の内容に変化はなかった。
