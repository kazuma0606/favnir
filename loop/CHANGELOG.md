# Changelog — DELE loop

DELE のループ基盤（`loop/`）の変更履歴。favnir 本体の履歴はルートの [CHANGELOG.md](../CHANGELOG.md)。

## [0.9.0] — 実験中 — Linux の Ollama Worker

- [ADR-008](../docs/dele/adr/008-isolated-ollama-worker.md) に従い `run --worker ollama` と `--worker-timeout` を追加。固定した基準から指示を作り、依存 3 件の削除と lock の整理を仮の index で確認する。
- 候補のコマンドを bubblewrap に分離し、オフラインの依存、名前空間、資源、各ゲートと再ビルドの実行を照合する。Linux で Cargo 設定の綴りが競合する変更は R1 で却下する。
- 専用 Ollama のモデルと GPU の状態を確認し、受信途中の応答も記録する。状態ストアの形式は維持する。G4 は未検証のまま v1.0.0 宣言前に見直す。
- 基準計測スクリプトの `--diagnose` で実験機の不足条件と未実施の検査を JSON で確認できる。オフライン依存の確認で子孫の終了や所有を確認できないときは作業領域を保全する。
- 実モデルによる合否と報告が得られるまで本版の完了を保留する。

## [0.8.0] — 2026-12-29 — 偽の Worker の障害注入テスト

### Added

- [ADR-002 の 9 シナリオ](../docs/dele/versions/v0.8.0/spec.md)を制御ループ全体で自動検証する試験を追加。同梱パッチによる変更と却下、G1 不合格後の停滞、重複配送時の一度だけの保存を確認する
- 書き手の強制終了、子孫の回収、別プロセスでの再開を検証し、観察画面向けに[中断時のイベントと指示](../docs/dele/measurements/2026-12-28-fault-injection.md)を収録。ループの動作、状態の形式、実行時の依存に変更なし

## [0.7.0] — 2026-12-28 — 資源の事前確認と停止条件

### Added

- [ADR-007](../docs/dele/adr/007-run-limits.md) に従い、試行開始前は各保存先で 30 GB、重い処理の直前と実行中は 15 GB の空きを確認する。試行の報告とイベントに上限と観測を記録する
- 外部プロセスの起動から子孫の終了までを監視。メモリは Windows では Job Object、Linux では RSS 合計で 12 GiB を上限とする。Linux の値は監視の目安
- 評価前に設定、書き込み先、ツール、GPU の状態、Linux の `io_uring`、WASM の版を確認する。評価器が停止した理由も照合して記録する

### Changed

- `dele run` は最大 6 時間、同じタスクを最大 3 試行。`--scenario` を試行順に指定できる。3 回目の不合格で判断待ちになり、同じ木は再評価しない。`resume` は照合・後片付け・報告に限る
- 評価終了と根拠の保存を確認後、当該試行が所有する `target` と `tmp` を片付ける。判定不能や評価中の中断では残す
- 子に渡す環境変数と PATH を許可リストで絞り、Windows の実行ファイルのロックを候補の不合格と取り違えないようにした。Windows 実機確認は持ち越し
- G4 は未検証を継続し、次の見直しを v0.9.0 の前とした。G3 と R4 の保護は継続
- 状態の表と必須項目は変更なし。観察用のイベントと Worker の成果物は v0.6.1 と同じ手順で読める

## [0.6.1] — 2026-12-27 — ループの観察

### Added

- [`dele state events --json` と `dele state artifact`](../docs/dele/measurements/2026-12-27-observation.md) を追加。確定した履歴の差分と成果物を読み取り専用で取得できる
- 評価中にゲートの開始と終了を `progress.json` に書く。表示専用で、合否の判定には使わない

### Changed

- Worker の呼び出し前に確定する指示へ文脈に使ったファイルの一覧を追加。終了時に Worker 名と判明しているモデル名・入出力トークン数を記録し、時間切れ時にも受信済みの返答を保存できる
- 状態ストアの形式は `dele.state/1` を維持。以前の記録も読み取れる

## [0.6.0] — 2026-12-22 — 一試行の実行と再開

### Added

- [`dele run` と `dele resume`](../docs/dele/versions/v0.6.0/spec.md) を追加。偽の Worker、事前検査、評価、合格した候補のローカル参照への保存、掃除、報告を一試行で行う
- `run --eval-timeout SECONDS` で評価器のコマンドごとの上限を指定し、評価の意図に残す。`eval --timeout` とも既定 3,600 秒で、無限大と NaN は拒否する
- [ADR-006](../docs/dele/adr/006-single-task-control.md) に従い、基準と評価器を別々に固定し、停止後は保存の成否と作業ツリーの所有を照合する
- 報告に未検証の G4、監視するテスト 5 件の再発、事前検査の印、指標と根拠の参照を含める

### Changed

- 評価結果の置換前に同期し、ループからの評価では一回限りの値、終了コードと判定を照合する。再ビルドの実行をログで確認する
- G8 が index の写しを更新し、追跡中のファイルの内容と共通の Git 参照も比較する。Worker の変更からロードマップと版の手順書を除外する

## [0.5.0] — 2026-12-20 — Worker と候補の準備

### Added

- [推論の差し替え口と偽の Worker](../docs/dele/versions/v0.5.0/spec.md) を追加。9 シナリオをローカルで再現できる
- `prepare_candidate` で試行専用の作業ツリーを作成し、一時 index で検査した差分を適用する。成功時は期待する tree と元のパッチを渡し、終了時には同一性を確認して掃除する
- 推論の入力と応答、パッチ、各 step の意図・結果を既存の状態ストアに記録する。空の差分・適用失敗・時間切れを区別し、環境の故障と中断を別に扱う

## [0.4.0] — 2026-12-20 — 状態ストア

### Added

- [ADR-005](../docs/dele/adr/005-state-store.md) に沿って、実行・タスク・試行・step の状態を記録する SQLite ストアを追加。14 種類のイベントと状態の写しを同じトランザクションで確定する。同じ ID と内容で再送したイベントは一度だけ記録する
- 成果物を SHA-256 ごとに保存する。事前検査の印を実行ごとに取り出せるようにし、採用した試行だけに絞れるようにした
- `dele state init`・`show`（`--json` 対応）・`verify` で、置き場の初期化、状態の表示、イベントと成果物の照合ができる。使い方は [README](README.md#状態の置き場) を参照

### Changed

- 設定で受け取ったパスを正規化前にも保持する。置き場を作るときと開くときに途中のリンクを検査し、制御用ファイルのハードリンクを拒否する

## [0.3.1] — 2026-12-18 — 事前検査の「人の判断ゲートへ」を、自動の通過と却下に分ける

計画: [docs/dele/versions/v0.3.1/](../docs/dele/versions/v0.3.1/spec.md)。2026-12-17 のユーザーの判断（候補ごとに人へ許可を求める設計にしない）による。

### Changed

- 事前検査の判定を `pass`（終了コード 0）と `reject`（1）の 2 つにした。`human` と終了コード 4 を無くした。結果の JSON のスキーマを `dele.precheck/2` にし、
  `findings[].decision` を `reject` か `note`（印）にした。印は判定に影響せず、マージの時に人が見るための記録。JSON に `cpu_count` を足した。
  要約の各行の頭を `[却下]`・`[印]` にし、印があって通過したときは「pass（通過、印 N 件）」と書く
- v0.3.0 の H1〜H8 を、却下の R1〜R8 と印の N1〜N5 に分けた:
  - cargo の設定ファイル: `.cargo/` ごとに効く方のファイル（`config` があればそれ、無ければ `config.toml`）を比べ、`build.jobs` だけの変更で値が範囲の中なら N1、
    それ以外の変更は R1。範囲は、無い・`"default"`・負の整数・1〜上限の整数（上限は論理 CPU の数と基準の値の大きい方）
  - 依存: レジストリの既定から使い始める依存は、基準のどの `Cargo.lock` にも crates.io のパッケージとして無い名前なら R2、あれば N3。取得元の変更は、足した依存も含めて、
    `git`・`registry` など・リポジトリの外の `path` なら R3、中の `path`・`workspace = true` なら N3。互換の区分の変更は N3（基準の側に版の指定があるものだけ）、`optional` は N2。
    `[patch]`・`[replace]` は R3
  - 実行の対象になる `bootstrap_*` の増加は R4、`.gitattributes`・`.gitmodules` は R5、候補の側で読み取れないものと cargo の書く形でない `Cargo.lock` は R6。
    TOML は、tomllib の上限に当たるもの・64 ビットの範囲の外の整数・64 段に達する入れ子（63 段まで）も読めないもの（想定外の例外で終了コード 3 にしない）。
    読む `Cargo.toml` と変更された `Cargo.lock` の合計が 64 MiB を超えるときも R6（読まない）
  - ターゲットの `test`・`harness`・`required-features`・`edition`（ターゲットごとに比べる）、`[lints]`、`auto*`、`default-members`、`package`・`workspace.package` の `rust-version`・`edition`、
    `[profile]` のどの深さでも `debug-assertions`・`overflow-checks` は R7。ターゲットの表のほかの項目（`doctest` を含む）・`[workspace]` のメンバーは N5。
    `Cargo.toml` の追加・削除、`[workspace]` の表の追加・削除、`package.workspace` は R7（cargo の使う `Cargo.lock` を、評価器の数える `fav/Cargo.lock` から外せないように）。
    `.rs` で終わらないターゲットの `path` も R7（テストの走査は `.rs` だけを読む）
  - ビルドスクリプトは N4（2026-12-15 の「人の判断ゲートへ」を改めた）
- 基準の側の `Cargo.toml` を読めないときを、v0.3.0 の H7 から判定できない（終了コード 3）に変えた（基準は候補では直せないため）
- 評価器の G3 の確かめ 7（実行の対象になる `bootstrap_*` の増加）の理由の文から「人の判断が要ります」を外し、「事前検査（R4）をすり抜けた変更です」にした
- 長い文字列のリテラルを含む `.rs` で、事前検査が 1 文字あたり約 600 バイトの記憶を使っていたのを直した（字句の正規表現を所有の量指定子にした。v0.3.0 から）
- `Cargo.toml` の値を、`==` でなく TOML の形で比べるようにした（変えていない `nan` を変更と記録し、`true` と `1` を同じとみなしていた。v0.3.0 から）

### Added

- `clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt`（どの階層でも。検査のツールの設定ファイル）を R8 にした（`fav.toml` の `[lint] allow` で G6 の `fav lint` を黙らせられるため）
- 外を指すパス（ターゲットの `path`、`package.build`、`package.workspace`、`workspace.members`・`exclude`・`default-members`）を R3 にした。
  外の判定は `Cargo.toml` のディレクトリと結合して正規化した、リポジトリのルートからの相対パスで行う
- 基準のすべての `Cargo.lock` の crates.io のパッケージ名を読む（読めなければ判定できない）。追加・変更された候補の `Cargo.lock` を読み、読めなければ R6、
  基準に無い crates.io のパッケージ名があれば N3。`[[package]]` だけの行の数（評価器の指標 `crates` の数え方）と読んだ `package` の数が違えば R6（見出しの書き方を変えても
  cargo の `--locked` は通り、指標だけが変わるため）。`[root]` など cargo の書かない上の階層のキーも R6（cargo は `[root]` を `package` の先頭として読む）。`Cargo.lock` の削除は N3
- `PrecheckContext.cpu_count`（`os.process_cpu_count()`、取れなければ `os.cpu_count()`、それも取れなければ 1）
- 実物の対照のスクリプト（`precheck_real_controls.py`）を 28 件にした（判定に使う論理 CPU の数を書き、64 以上なら止める。1 つの対照で複数のファイルを変え・消せる。1 つ戻せなくても残りを戻す）

### Notes

- 人に判断を求めるのは、同じタスクで不合格が規定回数を超えた（事前検査の却下と候補が原因の評価器の `error` も数える）とき、版ごとの設計判断、ブランチのマージだけにした（ADR-003 §7）。
  規定回数の値と停止条件は v0.7.0、`error` の区別は v0.6.0、印を残す場所は v0.4.0 で決める

## [0.3.0] — 2026-12-17 — 事前検査

計画: [docs/dele/versions/v0.3.0/](../docs/dele/versions/v0.3.0/spec.md)

### Added

- `dele precheck --candidate PATH --base REV [--json]`: 候補の作業ツリーのファイルを基準のコミットの木と比べ（git の index・`git status`・`.gitignore` は使わない）、
  規則の表（P1〜P7、T1、T2、H1〜H8）で `pass`（終了コード 0）・`reject`（1）・`human`（4）を決める。判定できなければ 3。候補のコードは実行しない。
  結果は標準出力だけ（スキーマ `dele.precheck/1`）。Rust のテストの関数を名前ごとに数えて削除（T1）、合否を変える属性の追加（T2）、
  実行の対象になる `bootstrap_*` の増加（H5）を見つける。`Cargo.toml` はすべてを両側で読む（`tomllib`）
- 評価器の G3: テストを実行する前に `cargo test -- --list --ignored` を足し、基準のテストの欠け、新しく無視されたテスト（`fail`）、
  実行の対象になる `bootstrap_*` の増加（`error`。メモリを使い果たし得るので実行しない）を確かめる。一覧の見出しと最後の行（`N tests, M benchmarks`）の数も確かめる。
  `<out>/ignored-test-names.txt`、（あれば）`g3-newly-ignored.txt`。details に `ignored_listed`、`ignored_baseline`、`newly_ignored`、`newly_ignored_sample`、
  `unignored_bootstrap`、`ignored_names_file`
- 評価器の G6: `fav test` の各テストの行からファイルごとのテスト名を読み、基準と比べる（欠けがあれば `fail`、読み取りが合わなければ `error`）。
  `<out>/fav-test-names.json`、（あれば）`g6-missing.txt`。details の `fav_test` の各ファイルに `listed`、`baseline`、`missing`
- `baseline.toml` の `[baseline]` に `ignored_test_names` と `fav_test_names`（基準の一覧）。`evaluator` に `baseline_ignored_test_names`、`baseline_fav_test_names`。
  `dirty` は 2 つの一覧も見張る

### Changed

- `baseline.toml` の既知の失敗を `[known_failures.G4]` の表にし、`reason` と `review_at`（見直す dele の版）を必須にした。評価器の版が `review_at` に達したら、
  基準を読む時点で誤り（終了コード 2）。古い形（`G4 = "理由"`）は誤り。`known_failure` の details に `review_at`
- G3 の手順の順序: `--no-run` → `--list` → `--list --ignored` → 実行する前の確かめ → 実行。実行する前に止めたときは `G3-test` の手順が無く、
  実行の結果の項目（`passed` など）は `null`。ログのファイル名の番号が変わる（`04-G3-test.log` は `06-G3-test.log`）

### Notes

- ADR-003 §3 の草案と 2026-12-15 のユーザーの判断から広げた事前検査の規則と、終了コード 4 は人の承認待ち（ADR-003 §3 の「人の承認待ち」の列、v0.3.0 の spec の「人の承認を求める範囲」）。
  2026-12-17 に決着: 却下の拡張（P2、P4、P6、P7、T2）は承認、ほかは 0.3.1 の規則（R1〜R8、N1〜N5）で置き換え、終了コード 4 は無くした
- 計測のスクリプト（`docs/dele/measurements/scripts/`）: `precheck_real_controls.py`（事前検査の実物の対照 13 件）、`rust_tests_crosscheck.py`（基準の一覧と事前検査の Rust の読み取りの照合）、
  `memory_watchdog.ps1`（`fav-*.exe` の private メモリが上限を超えたらコマンドのプロセスの木を止める）。`g4_gate_check.py` を既知の失敗の表の形に合わせた

## [0.2.1] — 2026-12-16 — 評価器の直し（v0.2.0 のコードレビューから）

計画: [docs/dele/versions/v0.2.1/](../docs/dele/versions/v0.2.1/spec.md)

### Fixed

- G5・G6 が、`--target-dir` に前の評価で残った古い `fav.exe` で合格し得た。G1 がビルドの前に `fav.exe` を消し（G1 の `details.stale_fav_removed`）、
  G1 が合格したのに無ければ G5・G6 を `fail` にする（v0.2.0 は `error`）。読み取り専用なら書き込みを許して消し直し、それでも消せなければ G1 を `error`。`fav_exe_bytes` は G1 が合格したときだけ記録する
- 評価器の想定外の例外が終了コード 1（`fail` と同じ）になっていた。終了コード 3 にし、理由とトレースバックを標準エラーに書く（result.json は書かない）
- result.json を一時ファイルに書いてから置き換える（中断されても、完全なものがあるか無いかのどちらか）。書く間と表示する間の `Ctrl+C` も終了コード 130。
  書き終えた後に要約を表示できない（標準出力が閉じている、など）ときは、判定どおりの終了コードで終わる（v0.2.0 は終了の時の flush で 120 になり得た）。
  中断のときに「書き終えています」と言うのは、`--out` の result.json の `run_id` がこの評価のものと同じときだけ。標準エラーに書けなくても（無い、閉じている）終了コードは変わらない
- G3: `--target-dir` に括弧があると、テストのバイナリの見出しを数え落として偽の不合格になっていた。見出しがあって要約の行が 0 行なら `fail`、
  見出しを読めなければ `error`。cargo に `CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` を渡す
  （設定ファイルの `[term]` や利用者の環境で、見出しが消えたり、コマンドの形に変わったり、進捗の表示が混ざったりしないように）
- G8: 既知の生成ファイル（`fav/tmp/**`）と既知の問題（WASM の `Cargo.lock`）でも、追跡中のファイルの削除や種類の変更は `unexpected` にする。
  前のスナップショットを、候補に対するほかのどの git より先に取る。前のスナップショットや比較の中の例外は G8 の `error` にする（v0.2.0 は評価全体が落ちた）
- 判定: `skipped` があって `fail` が無ければ `error`。`baseline.toml` で G1 を既知の失敗にできなくした
- 指標: 計測の中の例外（開始時の容量を含む）でゲートの結果を失わない（その指標を `null` にし、`metrics.errors` に残す）。`test_binary_bytes` は、見つからないバイナリがあっても件数を残す

### Added

- `metrics.errors`、G1 の `details.stale_fav_removed`
- 括弧と空白を含む target での読み取りの確認スクリプト（`docs/dele/measurements/scripts/parens_target_check.py`）

## [0.2.0] — 2026-12-11 — 評価器

計画: [docs/dele/versions/v0.2.0/](../docs/dele/versions/v0.2.0/spec.md)

### Added

- `dele eval`: 候補の作業ツリーを必須ゲート G1〜G8 で評価し、`result.json`（スキーマ `dele.eval/1`）とステップごとのログを書く。
  `--gate`、`--clean-builds`、`--rebuilds`、`--timeout`、`--json`。終了コード 0・1・2・3・130
- ゲート: G3 は重複を除いたテスト名の集合を基準（4,643 件）と比べ、テストのバイナリの数と要約の行の数も確かめる。
  G4 は本命のテストを完全一致で 1 件だけ実行する形（`--include-ignored`）。G5 は既定経路の `fav check` の件数を基準の上限と比べ、要約の行の件数とも照らす。
  G8 は評価の前後で、作業ツリーのファイル（無視されたファイルを含む）の中身のハッシュ、`.git` ファイル、git のメタデータを比べる
- 基準 `baseline.toml`: 既知の失敗（G4）、既定経路で許すエラーの件数（E0024 13 件）、G8 の既知の生成ファイルと既知の問題、基準のテスト名の一覧の場所
- 指標: クリーンビルドと再ビルドの時間（各回と中央値）、target の容量と内訳、テスト時間、テスト用バイナリの大きさ、クレート数、`fav.exe` の大きさ、空き容量
- 信頼境界: 評価器のコードと基準は `dele` を起動したチェックアウトから読む。候補は同じリポジトリの linked worktree に限り、git を使わずに確かめる。
  候補に対する git は `--git-dir`、`--work-tree`、`GIT_COMMON_DIR` を明示する。ツールは絶対パスで起動し、子プロセスに渡す環境変数を絞る
- 子プロセス: ログはバイトのまま書いて UTF-8 で読む。時間切れと `Ctrl+C` ではプロセスツリーごと止める。結果の中のパスは `<candidate>` などに置き換える
- `config show` に `git_dirs`

### Changed

- 状態の置き場の重なりの確認に、git ディレクトリと共通の git ディレクトリを加えた（worktree では `.git` がファイルで、本当の git ディレクトリがルートの外にある）
- dele のチェックアウトが見つからないときは、`config show` もエラーにする（v0.1.0 では重なりの確認を飛ばしていた）
- パスの補助関数を `dele.paths` に、`ConfigError` を `dele.errors` に移した（`dele.config` からも使える）

### Known issues

- G4 は基準の時点でメモリを使い果たすので、既知の失敗として実行しない（`unverified_gates` に入る）。メモリの上限は v0.7.0
- 候補のコードは評価器と同じ権限で動く（OS の分離は未実装）
- 評価の環境（`PATH` の `openssl`、worktree の改行）が違うと、候補の問題でなくても `fail` になる
- favnir のテストの並列実行の競合（`driver::v9120_tests` の 2 件など）で G3 がときどき落ちていた。favnir v110.0.1 で直し、
  基準コミットをそのコミット（`9f319ac`）に取り直した。環境変数を書き換えるテストなど、同じ種類の危険は残る

## [0.1.0] — 2026-12-10 — `loop/` の骨組み

計画: [docs/dele/versions/v0.1.0/](../docs/dele/versions/v0.1.0/spec.md)

### Added

- uv で管理する Python パッケージ `dele`（Python 3.14、実行時の依存 0 件、`uv.lock` で固定）
- コマンド `dele`: `--help`、`--version`、`config show [--json]`、全体のオプション `--state-dir` と `--config`
- 状態の置き場の設定: `--state-dir` > `DELE_STATE_DIR` > 設定ファイル（TOML）> 既定値。リポジトリとの重なりは両方向ともエラー
  （正規化したパスと同じ実体かどうかの両方で判定。上書きされる指定も検証。Windows の UNC・デバイス・ドライブ相対の形、末尾の空白、制御文字、環境変数の形はエラー）
- UTF-8 の強制: 標準出力と標準エラーを UTF-8 に切り替える。子プロセス用の環境変数 `child_env()`
- 型チェック（basedpyright strict、警告も失敗）とテスト（pytest、警告はエラー）
