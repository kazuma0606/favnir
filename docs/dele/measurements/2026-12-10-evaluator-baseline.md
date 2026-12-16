# 計測記録: 評価器による基準コミットの評価（DELE v0.2.0 の完了確認、2026-12-10〜11。v0.2.1 の評価し直し、2026-12-15〜16）

DELE v0.2.0 の評価器（`dele eval`）で、基準コミットを評価した記録。
あわせて、着手前に行った G4（ブートストラップ）の確認と、完了確認の 1 回目と 2 回目が不合格になった原因を残す。
2 回目の調べで favnir のテストが並列実行で競合することが分かり、favnir v110.0.1 で直して、基準コミットを `599f477` から `9f319ac` に取り直した（§4）。
評価器を直した DELE v0.2.1 で、同じ基準コミットを評価し直した記録も §6 に残す。

- 計画: [v0.2.0 の spec](../versions/v0.2.0/spec.md)（完了条件、検証コマンド）、[v0.2.1 の spec](../versions/v0.2.1/spec.md)（§6）
- 前回の計測: [2026-12-09 のベースライン計測](2026-12-09-baseline.md)（使い捨てのスクリプト。target はリポジトリの中）
- 結果の JSON（`paths` を伏せたもの）: [3 回目（完了確認、`9f319ac`）](data/2026-12-11-evaluator-baseline.json)、
  [2 回目（不合格、`599f477`）](data/2026-12-11-evaluator-run2.json)、[1 回目（不合格、`599f477`）](data/2026-12-10-evaluator-run1.json)、
  [v0.2.1 の 1 回目（§6）](data/2026-12-15-evaluator-v021.json)、[v0.2.1 の 3 回目（§6）](data/2026-12-16-evaluator-v021-run3.json)
- スクリプト: [watch_g4.ps1](scripts/watch_g4.ps1)（G4 の確認のメモリの監視）、[g4_gate_check.py](scripts/g4_gate_check.py)（G4 のゲートの関数の確認）、
  [parens_target_check.py](scripts/parens_target_check.py)（括弧と空白を含む target での G3 の読み取りの確認。§6）

ユーザー名を含む絶対パスは伏せた（`<home>`、`<candidate>` など）。

---

## 1. 環境

| 項目 | 値 |
|---|---|
| OS | Windows 11 Pro 10.0.26300 |
| CPU | 論理 20 |
| RAM | 128 GB |
| Python | 3.14.3（uv） |
| Rust | rustc 1.93.1、cargo 1.93.1 |
| wasm-pack | 0.14.0 |
| git | 2.52.0.windows.1（システムの設定に `core.autocrlf=true`） |
| 評価器 | `exp/dele` の `8cafe3e`（1・2 回目）、`9f319ac`（3 回目）に、v0.2.0 の未コミットの変更（`loop/`）を載せたもの。結果の `evaluator.dirty` に並ぶ |
| 候補 | 基準コミット（1・2 回目は `599f477`、3 回目は `9f319ac`）の linked worktree（`%LOCALAPPDATA%` の下。リポジトリの外） |
| target | 候補の外（`--target-dir`）。favnir 本体は `<target>/fav`、WASM は `<target>/wasm` |
| Ollama | 評価の前に `/api/ps` で、どちらもモデルを読み込んでいないことを確かめた（11435 は応答なし、WSL の 11434 は空） |

---

## 2. G4 の確認（2026-12-10、評価器を作る前）

2026-12-09 の計測で G4 は「合格 0.9 秒」と記録したが、当時のコマンド `cargo test --locked bootstrap_full_self_hosting` は、
当たる 4 件がすべて `#[ignore]` なので 0 件の実行だった（ログに `0 passed; 0 failed; 4 ignored`）。CI の `cargo test --locked` も実行していない。
本命のテストを実際に実行して確かめた。どちらも `599f477` と同じコード（`fav/` に差分なし）で、人のチェックアウトの既存の `fav/target` を使った。

| 実行のしかた | 結果 |
|---|---|
| 当たる 4 件を並列（`cargo test --locked bootstrap_full_self_hosting -- --ignored`） | 4 件とも 60 秒を超えて走り続け、約 105 秒で `memory allocation of 10061688 bytes failed`。テストのプロセスが `0xc0000409`（`STATUS_STACK_BUFFER_OVERRUN`）で異常終了 |
| 本命の 1 件だけ、1 スレッド（`--exact driver::self_tests::bootstrap_full_self_hosting --test-threads=1 --nocapture`） | Stage 1（`compiler.fav` で `hello.fav` をコンパイル）は成功（`bytecode_A length: 191`）。Stage 2（`compiler.fav` の自己コンパイル）の途中、約 50 秒でメモリが 40 GB を超えた。監視のスクリプトが止めた |

- 1 件の実行は、進み具合を見るため `--nocapture` を付け、[watch_g4.ps1](scripts/watch_g4.ps1) でテストのプロセスの使用メモリを監視した（40 GB で強制終了）
- メモリが際限なく増えるのか、どこかで収まるのかは確かめていない
- この結果から、v0.2.0 では G4 を基準の「既知の失敗」として実行しないことにした（spec 決めること 1）。G4 のコマンドは、本命のテストを確実に 1 件だけ実行する形
  （`cargo test --locked --bin fav -- --include-ignored --exact driver::self_tests::bootstrap_full_self_hosting --test-threads=1`）に直した

---

## 3. 完了確認の 1 回目（2026-12-10、不合格）

PowerShell から起動し、worktree を `git worktree add --detach` で作った。`--clean-builds 3 --rebuilds 3`、所要時間 18.5 分、終了コード 1。

| ゲート | 状態 | 所要時間 | 内容 |
|---|---|---|---|
| G1 | pass | 195.6 秒 | |
| G2 | pass | 53.2 秒 | |
| G3 | **fail** | 71.0 秒 | 失敗 4 件（合格 5,238、無視 95）。テスト名 4,643 件で不足 0、追加 0。バイナリ 5 個、要約の行 5 行 |
| G4 | known_failure | | 実行しない |
| G5 | pass | 24.7 秒 | 既定経路の E0024 が 13 件、要約の行も 13 件 |
| G6 | **fail** | 1.3 秒 | `fav fmt --check` が 2 ファイルとも「would reformat」 |
| G7 | pass | 35.4 秒 | |
| G8 | pass | | 変更は `fav/tmp/**` の 4 ファイルと `crates/favnir-wasm/Cargo.lock` だけ |

食い違いは、spec の「完了確認の結果が基準と食い違ったとき」の手順で調べた。評価器の誤りではなく、評価の環境の違い 2 つと、favnir のときどき落ちるテストだった。

| 落ちたもの | 原因 | 分類 | 確かめ方 |
|---|---|---|---|
| G3 `backend::vm::v10200_tests::snowflake_jwt_well_formed`（ライブラリと本体で 2 件） | テストが外部の `openssl` を起動する。PowerShell の `PATH` には Git の `mingw64\bin` が無く、`openssl spawn: ... program not found` で panic。2026-12-09 の計測は Git Bash から実行したので `openssl` があった | 環境 | ログの panic の文言。PowerShell と Git Bash の `PATH` で `openssl` を探した |
| G3 `driver::v9120_tests::interface_keyword_does_not_cause_parse_error`、`impl_keyword_does_not_cause_parse_error` | 2 件が同じ一時ファイル（`std::env::temp_dir()` の `fav_v9120_compile.fav`）を並列に書いて読む。ときどき、もう一方が書いた中身を読んで構文エラーになる | favnir のときどき落ちるテスト | 1 スレッドで実行すると、CRLF の worktree でも合格。このモジュールだけを並列に 20 回実行して 2 回落ちた |
| G6 `fav fmt --check self/compiler.fav`、`self/checker.fav` | Git for Windows のシステムの設定が `core.autocrlf=true` なので、`git worktree add` で作業ツリーのファイルが CRLF になった。`fav fmt` は LF で書くので「would reformat」。リポジトリの中身と人のチェックアウトは LF | 環境（worktree の作り方） | 人のチェックアウトの `compiler.fav` は LF、worktree のものは CRLF（中身は改行だけが違う）。同じ `fav.exe` で、人のチェックアウトのファイルは終了コード 0 |

対応:

- worktree を `git -c core.autocrlf=false worktree add --detach` で作り直し（作業ツリーのファイルが LF になることを確かめた）、Git Bash から起動する（spec の検証コマンドと README を直した）
- 環境を変えたので、target を消して最初からやり直した（指標の基準値は、基準コミットを取り直した後の 3 回目の値にした。§5）
- `driver::v9120_tests` の 2 件は、favnir 側で直す提案にした（spec「人への提案」8）。完了確認でこの 2 件だけが落ちたら、もう 1 回だけ評価し直して両方を記録する決まりにした
- 後のバージョンに送ったもの: worktree の作り方（v0.5.0）、外部のツールの事前確認（v0.7.0）、ときどき落ちるテストの扱い（v0.6.0 の前に人が決める）

1 回目の指標（参考。作業ツリーが CRLF だった以外は 2 回目と同じ条件）: クリーンビルド 243.2 / 219.8 / 235.4 秒（中央値 235.4）、再ビルド 7.3 / 7.1 / 7.2 秒、
全ゲートの後の `<target>/fav` 8.57 GB、WASM 用 0.22 GB。

---

## 4. 完了確認の 2 回目（2026-12-11、不合格）と favnir v110.0.1

§3 の対応のとおり、Git Bash から起動し、worktree を `core.autocrlf=false` で作り、空の target から評価した（`599f477`）。
`--clean-builds 3 --rebuilds 3`、所要時間 17.2 分、終了コード 1（判定 `fail`、`complete` は `true`、`unverified_gates` は `["G4"]`）。

| ゲート | 状態 | 所要時間 | 内容 |
|---|---|---|---|
| G1 | pass | 198.0 秒 | |
| G2 | pass | 51.0 秒 | |
| G3 | **fail** | 69.9 秒 | 失敗 2 件（`driver::v9120_tests` の 2 件。合格 5,240、無視 95）。テスト名 4,643 件で不足 0、追加 0。バイナリ 5 個、要約の行 5 行 |
| G4 | known_failure | | 実行しない |
| G5 | pass | 23.9 秒 | 既定経路の E0024 が 13 件、要約の行も 13 件 |
| G6 | pass | 1.3 秒 | |
| G7 | pass | 29.3 秒 | |
| G8 | pass | | 変更は `fav/tmp/gen_order_test.csv`・`.parquet` と `crates/favnir-wasm/Cargo.lock` だけ。git のメタデータの変化なし |

落ちたのは §3 と同じ 2 件だけだった。spec の決まりでは「もう 1 回だけ評価し直す」だが、2 回続けて落ちたので、評価し直す前に落ち方を測った（いずれも `599f477` のコード）。

| 実行のしかた | 結果 |
|---|---|
| 本体のテストのバイナリ（`cargo test --bin fav`）を並列（既定）で 10 回 | 6 回で何かが落ちた（`driver::v9120_tests` の 2 件が 3 回、`driver::v100300_tests::docker_compose_uses_json_server` が 4 回） |
| `driver::v9120_tests` だけを並列で 20 回 | 2 回落ちた |
| 本体のテストのバイナリを 1 スレッド（`--test-threads=1`）で 1 回 | 全件合格（84 秒。並列なら約 24 秒） |

原因は、テストどうしがプロセスの中の同じものを使っていたこと。

1. `driver::v9120_tests` の補助関数 `compile_src` が、固定の名前の一時ファイル（`std::env::temp_dir()` の `fav_v9120_compile.fav`）を共有していた
2. 9 件のテストが `std::env::set_current_dir` でプロセスのカレントディレクトリを変えていた（7 件は互いに排他していたが、相対パスで読むほかの約 340 箇所は排他していない）。
   その間に `docker_compose_uses_json_server` などが相対パスで読むと、ファイルが見つからない
3. （同じ種類。観測はしていない）`driver::v12600_tests` の 2 件が、同じ環境変数 `PGSSLMODE` を並列に書き換えていた

2026-12-09 のベースライン計測で 2 回とも合格したのは、たまたまだった（1 回あたり約 6 割で落ちるので、2 回とも通る見込みは約 16%）。
このままでは、ループが評価のたびに正しい候補も半分以上の確率で不合格にする。

ユーザーの判断（2026-12-11）: 評価器で吸収せず（落ちたテストだけを評価し直す、基準に不安定なテストの一覧を持たせる、は v0.6.0 の前に決める）、
favnir 側で先に直す。版は v110.0.1、`fav/Cargo.toml` は 110.0.0 のまま。直したコミットを基準コミットに取り直し、完了確認をやり直す。

favnir v110.0.1（`9f319ac`。[spec](../../../versions/v110-v115/v110.0.1/spec.md)）:

- 1 は、呼ぶたびに別の一時ディレクトリを使う。2 は、テストでカレントディレクトリを変えず、`collect_watch_paths`・`cmd_deploy`・`cmd_publish` に
  探し始めるディレクトリを受け取る版（`_at`）を足した（コマンドの振る舞いは、直す前のバイナリと 5 通りで比べて同じ）。3 は同じ `Mutex` で排他
- テスト名の集合は 4,643 件のまま（基準の一覧と同じ）。合格 5,242、無視 95、テストのバイナリ 5 個
- 直した後、フルのテスト（`cargo test --locked --no-fail-fast`）を並列で 20 回続けて実行し、20 回とも合格。`driver::v9120_tests` だけを並列で 100 回実行し、100 回とも合格
- 残る危険（ほかの環境変数の書き換え、固定の名前の一時ファイル）は spec「人への提案」8 に書いた。固定の名前の一時ファイルは、
  `cargo test` を 2 つ同時に走らせると衝突するので、評価の間は同じマシンで別の `cargo test` を走らせない

2 回目の指標（参考。`599f477`、空の target から）: クリーンビルド 220.6 / 208.7 / 195.4 秒（中央値 208.7）、再ビルド 7.1 / 7.3 / 7.2 秒（中央値 7.2）、
テスト 23.3 秒、全ゲートの後の `<target>/fav` 8.56 GB、WASM 用 0.22 GB、クレート 645、`fav.exe` 141.9 MB、テストのバイナリ 513.8 MB（4 ファイル）。

G4 のゲートの関数の確認（[g4_gate_check.py](scripts/g4_gate_check.py)、2 回目の target を使い回した）は、3 通りとも期待どおりだった。
3 回目の後にも同じ確認をした（§5）。

---

## 5. 完了確認の 3 回目（2026-12-11、基準コミット `9f319ac`、合格）

基準コミットを favnir v110.0.1 の `9f319ac` に取り直し（`baseline.toml` の `name` を `2026-12-11` に。テスト名の一覧は 2026-12-09 のものと同じ）、
同じパスに worktree を `core.autocrlf=false` で作り直し、target を消して、Git Bash から評価した。
評価の前に、Ollama は 11435 が応答なし、WSL の 11434 がモデル 0 件だった。評価の間、同じマシンでほかの `cargo` は走らせていない。

`--clean-builds 3 --rebuilds 3`、所要時間 20.1 分、終了コード 0。判定 `pass`、`complete` は `true`、`unverified_gates` は `["G4"]`。
判定は `pass` だが、v0.2.0 の完了条件の読み替え（G4 と G8 の期待する結果、評価器の固定を v0.6.0 に送ること、G4 が未検証であること）は人の承認を要した（spec の完了条件）。2026-12-16 に承認された。

| ゲート | 状態 | 所要時間 | 内容 |
|---|---|---|---|
| G1 | pass | 234.3 秒 | |
| G2 | pass | 49.3 秒 | |
| G3 | pass | 67.2 秒 | 合格 5,242、失敗 0、無視 95。テスト名 4,643 件で不足 0、追加 0。バイナリ 5 個、要約の行 5 行 |
| G4 | known_failure | | 実行しない |
| G5 | pass | 23.3 秒 | 既定経路の E0024 が 13 件、要約の行も 13 件 |
| G6 | pass | 1.3 秒 | `fav test` は checker 47、compiler 12、codegen 8、lexer 8、parser 6 件が合格 |
| G7 | pass | 31.9 秒 | |
| G8 | pass | | 変更は `fav/tmp/gen_order_test.csv`・`.parquet`（既知の生成ファイル）と `crates/favnir-wasm/Cargo.lock`（既知の問題）だけ。git のメタデータの変化なし |

- 候補の中に `fav/target/` と `crates/favnir-wasm/target/` は作られなかった
- 評価器の `dirty` は 33 件（v0.2.0 の未コミットの変更。すべて `loop/`）。評価器のチェックアウトの固定は v0.6.0
- 子プロセスから消した環境変数は 4 件（名前だけを記録。`removed_env_vars`）。`build_env_vars` は空

### 指標（基準値。空の target から）

| 指標 | 値 | 2 回目（`599f477`、参考） |
|---|---|---|
| クリーンビルド（3 回） | 254.7 / 241.4 / 260.3 秒（中央値 254.7） | 220.6 / 208.7 / 195.4 秒（中央値 208.7） |
| クリーンビルドの target（各回） | 6.18 GB | 6.18 GB |
| 再ビルド（3 回） | 11.5 / 11.1 / 10.8 秒（中央値 11.1） | 7.1 / 7.3 / 7.2 秒（中央値 7.2） |
| テスト（G3 の実行） | 23.2 秒 | 23.3 秒 |
| 全ゲートの後の `<target>/fav` | 8.55 GB（`debug/deps` 4.29、`debug/build` 2.12、`debug/incremental` 1.62） | 8.56 GB |
| WASM 用 | 0.22 GB | 0.22 GB |
| クレート | 645 | 645 |
| `fav.exe` | 141.9 MB | 141.9 MB |
| テストのバイナリ | 510.1 MB（4 ファイル） | 513.8 MB（4 ファイル） |
| C: の空き（開始 → 終了） | 69.1 GB → 58.7 GB | 80.2 GB → 71.8 GB |

- ディスクの使用の最大は約 8.8 GB（クリーンビルドは共有の target が空のうちに測り、各回の直後に消す。最大は全ゲートの後の target と WASM 用の和）。
  spec の見込み（最大で約 14 GB）より小さい。C: の空きは 10.4 GB 減っていて、残りの約 1.6 GB は評価の置き場の外
  （同じ時間帯のほかのプロセス、OS の一時ファイルなど。確かめていない）。2 回目は 8.4 GB 減で、target と WASM 用の和とほぼ合う
- 2 回目と 3 回目で `fav/` の中のコードの違いは `fav/src/driver.rs` だけ（テストの直しと、振る舞いを変えない `_at` の関数の追加）なのに、
  クリーンビルドの中央値が 22%、再ビルドの中央値が 54% 長かった。同じ日の朝と夜で、マシンの状態（温度、ほかのプロセス）の違いと見ている（原因は確かめていない）。
  評価のたびにこの程度ぶれるので、指標の変化をレポートで比べる v0.6.0 では、1 回の評価の値ではなく、ぶれの幅を見て閾値を決める（ロードマップの v0.6.0 に送った）

### G4 のゲートの関数の確認（3 回目の target を使い回した）

[g4_gate_check.py](scripts/g4_gate_check.py) で、`gates.BOOTSTRAP_TEST` と `BOOTSTRAP_ARGS` を差し替え、G4 を既知の失敗にしない基準で 3 通り動かした。
2 回実行し、どちらも 3 通りとも期待どおりだった（1 回目は全体で 45 秒。出力が文字化けしたので、2 回目は UTF-8 で出力して
[data/2026-12-11-g4-gate-check.txt](data/2026-12-11-g4-gate-check.txt) に残した）。

| ケース | テスト | 期待 | 結果 |
|---|---|---|---|
| 無視されていない短いテスト | `driver::v110000_tests::cargo_toml_version_is_110_0_0` | `pass` | `pass`（合格 1、要約の行 1） |
| `#[ignore]` が付いた失敗するテスト（`--include-ignored` で実行される） | `driver::v160000_tests::version_is_16_0_0` | `fail` | `fail`（失敗 1、終了コード 101） |
| 当たらない名前 | `driver::no_such_module::no_such_test` | `fail` | `fail`（0 件の実行） |

---

## 6. v0.2.1 の評価し直し（2026-12-15〜16、基準コミット `9f319ac`）

評価器を DELE v0.2.1 で直した（v0.2.0 のコードレビューの指摘。[v0.2.1 の spec](../versions/v0.2.1/spec.md)）後に、同じ基準コミットを 2 回評価した。
Git Bash から、worktree を `core.autocrlf=false` で作り、`--clean-builds` と `--rebuilds` は付けていない（指標の基準値は §5 のまま）。
評価の前に、Ollama は 11435 が応答なし、WSL の 11434 がモデル 0 件だった。評価の間、同じマシンでほかの `cargo` は走らせていない。
評価器は v0.2.1 をコミットする前のチェックアウトで、`dirty` は 19 件（すべて `loop/`）。

| ゲート | 1 回目（空の target） | 2 回目（target を使い回す） |
|---|---|---|
| G1 | pass 267.9 秒。`stale_fav_removed: false` | pass 14.1 秒。`stale_fav_removed: true`（fav のクレートだけをビルドし直した） |
| G2 | pass 48.6 秒 | pass 13.6 秒 |
| G3 | pass 72.1 秒。合格 5,242、失敗 0、無視 95。テスト名 4,643 件で不足 0、追加 0。バイナリ 5 個、要約の行 5 行 | pass 50.3 秒。同じ |
| G4 | known_failure（実行しない） | 同じ |
| G5 | pass 23.2 秒。既定経路の E0024 が 13 件、要約の行も 13 件 | pass 23.2 秒。同じ |
| G6 | pass 1.3 秒 | pass 1.3 秒 |
| G7 | pass 39.0 秒 | pass 23.3 秒 |
| G8 | pass。変更は `crates/favnir-wasm/Cargo.lock`（既知の問題）と `fav/tmp/gen_order_test.csv`・`.parquet`（既知の生成ファイル）で、3 件とも ` M`。git のメタデータの変化なし | 同じ |
| 判定 | `pass`、`complete` が `true`、`unverified_gates` が `["G4"]`、終了コード 0 | 同じ |
| 所要時間 | 7.6 分 | 2.1 分 |

- 1 回目は v0.2.0 の 3 回目（§5）と同じ結果になった。候補の中に `fav/target/` と `crates/favnir-wasm/target/` は作られなかった。`metrics.errors` は 2 回とも空
- 2 回目は、1 回目が残した `<target>/fav/debug/fav.exe` を G1 が消し（`stale_fav_removed: true`）、cargo が作り直したものを G5・G6 が使って合格した。
  worktree を作り直すとファイルの更新時刻が変わるので、G1 は fav のクレートをビルドし直す（ログに `Compiling fav` が 1 行、14.0 秒）。
  「何も変わっていなければ、消してもビルドし直さない」ことは、評価の前に手作業で確かめた: favnir の `fav/target` で `fav.exe` だけを消して
  `cargo build --locked` を実行すると、ビルドし直さずに 0.66 秒で同じ中身の `fav.exe` を作り直した（2026-12-15）
- 2 回目の所要時間は、spec の見込み（5〜8 分）より短い 2.1 分だった（fav のクレートの増分ビルドで済んだ）

| 指標 | 1 回目 | 2 回目 |
|---|---|---|
| テスト（G3 の実行） | 23.2 秒 | 23.1 秒 |
| 全ゲートの後の `<target>/fav` | 8.30 GB（`debug/deps` 4.29、`debug/build` 2.12、`debug/incremental` 1.37） | 9.66 GB（開始時 8.30 GB。`target_fresh: false`） |
| WASM 用 | 0.22 GB | |
| `fav.exe` | 141.9 MB | 141.9 MB |
| テストのバイナリ | 510.1 MB（4 ファイル、`missing` 0） | 510.1 MB（4 ファイル、`missing` 0） |
| C: の空き（開始 → 終了） | 67.97 GB → 59.26 GB | 59.26 GB → 58.31 GB |

- 1 回目の `<target>/fav` が §5 の 8.55 GB より小さいのは、`debug/incremental` の差（1.37 GB と 1.62 GB）。§5 は再ビルドの計測（3 回）をしたので、その分の増分ビルドの生成物が多い
- 2 回目に target が 1.36 GB 増えたのは、worktree を作り直して fav のクレートをビルドし直した分（増分ビルドの生成物が積み重なる）。
  target を使い回すと評価のたびに増えるので、上限と `cargo clean` は v0.7.0（ADR-004 §2。v0.2.0 の spec「後のバージョン」）

### コードレビューの指摘の後の 3 回目（2026-12-16）

v0.2.1 の code-reviewer と spec-reviewer の指摘で、評価器が cargo に渡す端末の設定（`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never` を足した）などを
直したので、worktree を同じパスで作り直し、2 回目の target を使い回してもう一度評価した。利用者の環境には逆の設定
（`CARGO_TERM_VERBOSE=true`、`CARGO_TERM_QUIET=true`、`CARGO_TERM_PROGRESS_WHEN=always`）を入れた。評価の前の C: の空きは 54 GB、
Ollama は 11435 が応答なし、WSL の 11434 がモデル 0 件、ほかの `cargo` は走っていなかった。評価器の `dirty` は 20 件（すべて `loop/`）。
結果の JSON（`paths` を伏せたもの）は [data/2026-12-16-evaluator-v021-run3.json](data/2026-12-16-evaluator-v021-run3.json)。

| 項目 | 3 回目 |
|---|---|
| ゲート | G1 pass 27.3 秒（`stale_fav_removed: true`、`Compiling fav` が 1 行）、G2 pass 15.7 秒、G3 pass 39.7 秒、G4 known_failure、G5 pass 25.3 秒、G6 pass 1.4 秒、G7 pass 26.7 秒、G8 pass |
| G3 | 合格 5,242、失敗 0、無視 95。テスト名 4,643 件で不足 0、追加 0。バイナリ 5 個、要約の行 5 行 |
| G5 | 既定経路の E0024 が 13 件、要約の行も 13 件 |
| G8 | 変更は 1・2 回目と同じ 3 件で、すべて ` M`。git のメタデータの変化なし |
| 判定 | `pass`、`complete` が `true`、`unverified_gates` が `["G4"]`、終了コード 0、所要時間 2.3 分 |
| 指標 | `metrics.errors` は空。テスト 23.3 秒。`<target>/fav` 9.66 GB（開始時 9.66 GB、`target_fresh: false`）。`fav.exe` 141.9 MB。テストのバイナリ 510.1 MB（4 ファイル、`missing` 0）。C: の空き 57.69 GB → 57.69 GB |
| 実行した条件の証拠 | `environment.build_env_vars` が `["CARGO_TERM_PROGRESS_WHEN", "CARGO_TERM_QUIET", "CARGO_TERM_VERBOSE"]`（評価器が受け取った環境の名前）。G3 のログ（`04-G3-test.log`）に ``Running ` `` で始まる行と `\r` が無く、ほかのログにも無い |

- 合否と件数は 1・2 回目と同じ。直した後の評価器でも基準コミットの結果が変わらないこと（回帰の確認）が、この評価の主な価値。
  利用者の環境の値が評価器の値で上書きされることは単体テストで、候補の設定ファイルに勝つことは下の括弧の確認で確かめた
- 2 回目から target が増えなかった（9.66 GB のまま）のは、同じコミットの worktree を作り直しただけで、増分ビルドの生成物が入れ替わったため
- 3 回目の後に、code-reviewer の再レビューで `cli.py` の表示と終了の処理（標準エラーに書けなかったときの向け直し、中断のときに result.json を読む量）と
  `gates.py` の docstring を直した。合格する評価の正常な経路は通らず、ゲート・指標・cargo に渡す環境は変わらないので、評価し直していない
  （3 回目の result.json は、コミットしたものとは `cli.py` の一部が違うチェックアウトの出力）

### 括弧と空白を含む target での G3 の読み取り

[parens_target_check.py](scripts/parens_target_check.py) で、lib、bin、結合テスト、ドキュメントテストを持つ小さなクレートを `<dir>\p (1)\target` でテストし、
評価器の読み取りの関数で出力を読んだ（2 回の評価が終わった後。出力は [data/2026-12-15-parens-target-check.txt](data/2026-12-15-parens-target-check.txt)。
これは端末の設定を固定する前のスクリプトの出力で、cargo には `CARGO_TARGET_DIR` と `CARGO_TERM_COLOR=never` だけを渡した）。

- v0.2.1: 見出し 4 個、要約の行 4 行、実行ファイルの名前 3 個がすべて `deps/` に実在。`Running` の見出し 3 個はどれも `p (1)` を含む。終了コード 0
- 対照（v0.2.0 の見出しの正規表現）: 見出しを 1 個（`Doc-tests`）しか数えない。v0.2.0 の評価器なら G3 は偽の不合格になる。
  計画の段階に、直す前の評価器でこのスクリプトを実行し、`MISMATCH` になることも確かめた（v0.2.1 の tasks のレビュー記録）

2026-12-16 に、コードレビューの指摘でスクリプトを変えてもう一度実行した（3 回目の評価の前。評価の最中ではない）。クレートの `.cargo/config.toml` に
候補が置き得る `[term]` の設定（`verbose = true`、`quiet = true`、`progress = { when = "always", width = 80 }`）を書き、cargo には評価器の
`dele.evaluator.gates.CARGO_TERM_ENV`（`CARGO_TERM_COLOR=never`、`CARGO_TERM_QUIET=false`、`CARGO_TERM_VERBOSE=false`、`CARGO_TERM_PROGRESS_WHEN=never`）をそのまま渡した。
出力は [data/2026-12-16-parens-target-check-term-config.txt](data/2026-12-16-parens-target-check-term-config.txt)。

- 見出し 4 個、要約の行 4 行、実行ファイル 3 個が `deps/` に実在、`Running` の見出し 3 個とも `p (1)` を含む、出力に `\r` が無い。終了コード 0。
  環境変数が候補の設定ファイルに勝つことを、本物の cargo（1.93.1）で確かめた
- 対照（打ち消しを 1 つずつ外したスクリプトの写し。作業用の場所に置いて実行し、リポジトリには入れていない）:

| 外した打ち消し | 見出し | 要約の行 | `\r` | 結果 |
|---|---|---|---|---|
| `CARGO_TERM_VERBOSE` | 1 個（冗長モードの ``Running `rustc ...` `` は数えない） | 4 行 | 0 | `MISMATCH`、終了コード 1 |
| `CARGO_TERM_QUIET` | 0 個（見出しが消える） | 4 行 | 0 | `MISMATCH`、終了コード 1 |
| `CARGO_TERM_PROGRESS_WHEN` | 4 個 | 4 行 | 5 個 | `MISMATCH`、終了コード 1 |

- 進捗の表示は、この小さなクレートでは見出しの数を崩さなかった（ビルドが終わってから見出しが出る）。それでも出力の形を変えるので、評価器は打ち消す
