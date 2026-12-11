# v110.0.1 — 並列実行で競合するテストの修正

**前提バージョン**: v110.0.0 完了
**対象マイルストーン**: v111.0.0 — Build Weight 1.0（[roadmap-v110.1-v111.0.md](../../roadmap/roadmap-v110.1-v111.0.md) の「v110.0.1」。2026-12-11 に差し込み）
**依存関係**: なし
**ブランチ**: `exp/dele`

---

## 背景

DELE v0.2.0（評価器）の完了確認（2026-12-10〜11）で、`cargo test` が並列に実行したときだけ、不定期に落ちることが分かった。

| 観測 | 結果 |
|---|---|
| 本体のテストのバイナリ（`cargo test --bin fav`）を並列（既定）で 10 回 | 6 回で何かが落ちた |
| 同じものを 1 スレッド（`--test-threads=1`）で 1 回 | 全件合格（全体で 84 秒。並列なら約 24 秒） |
| DELE の評価器による評価 2 回（G3） | 2 回とも落ちた |
| 2026-12-09 のベースライン計測 2 回 | 2 回とも合格（たまたまだった） |

原因は 2 つ。どちらも、テストどうしがプロセスの中の同じものを使っていることによる。

1. **一時ファイルを共有している。** `driver::v9120_tests` の補助関数 `compile_src` は、固定の名前のファイル
   （`std::env::temp_dir()` の `fav_v9120_compile.fav`）に書いてからコンパイルする。これを使う 2 件
   （`interface_keyword_does_not_cause_parse_error`、`impl_keyword_does_not_cause_parse_error`）が並列に走ると、
   書いている途中や、相手が書いた中身を読んで構文エラーになる。
   このモジュールだけを並列に 20 回実行して 2 回、本体のテストのバイナリで 10 回中 3 回落ちた。
2. **プロセスのカレントディレクトリを変えている。** 9 件のテストが `std::env::set_current_dir` で一時的にカレントディレクトリを変える。
   そのうち 7 件は `CWD_MUTEX` で互いに排他しているが、相対パスで読むほかのテスト（`"../infra/..."` などを読む箇所が `driver.rs` に約 340）は排他していない。
   その間に相対パスで読むと、ファイルが見つからない。
   観測したのは `driver::v100300_tests::docker_compose_uses_json_server`（「指定されたパスが見つかりません」。本体のテストのバイナリで 10 回中 4 回）。
   ほかの相対パスのテストも、同じ理由で落ち得る。

あわせて、同じモジュールの 2 件が同じ環境変数 `PGSSLMODE` を消したり入れたりしていることが、spec-reviewer の確認で分かった
（`driver::v12600_tests::postgres_sslmode_default_is_prefer` と `inject_postgres_config_sets_pgsslmode`。今回は観測していない）。
前者が消した直後に後者が `require` を入れると、前者が落ちる。同じ種類の競合なので、このバージョンで直す。

CI（Linux）でも同じ競合は起こり得る（観測はしていない）。DELE のループは評価のたびにテストを走らせるので、
このままでは正しい候補も半分以上の確率で不合格になる。

### 方針（2026-12-11 のユーザー判断）

- DELE の評価器の側で吸収する（1 スレッドで実行する、不安定なテストの一覧を持つ）のではなく、**favnir 側でテストを直す**。
  直した後のコミットを、DELE の基準コミットとして取り直す（DELE v0.2.0 の作業）
- 版は **v110.0.1**。`fav/Cargo.toml` のバージョンは **110.0.0 のまま**にする。
  上げると、古い版のバージョン確認のテスト（`cargo_toml_version_is_*`）を一括で書き換える必要がある。
  これは、やめる方向で決めた版ごとの儀式にあたる（記録するのは v110.8.0）
- テスト名は変えず、テストを足しも消しもしない（基準のテスト名の集合 4,643 件を保つ。版ごとのテストも足さない。
  [ロードマップ](../../roadmap/roadmap-v110.1-v111.0.md)「人の判断 2」）

---

## 実装内容

### 1. 一時ファイルをテストごとに分ける

`driver::v9120_tests::compile_src` は、呼ばれるたびに新しい一時ディレクトリ（`tempfile::tempdir()`）を作り、その中のファイルに書く。
一時ディレクトリはコンパイルが終わるまで保ち、終わったら消す（`compile_file_to_bytes` は最初にファイルを読み込むので、関数の終わりまで保てば足りる）。

同じ形の補助関数はほかに `driver::v701000_tests::compile_src` があるが、使うテストが 1 件なので競合しない。一貫性のため同じ形に直す。
固定の名前の一時ファイルはほかにもある（スコープ外を参照）が、1 回の `cargo test` の中では名前が重なっていない。

### 2. テストの中でカレントディレクトリを変えない

テストは基準のディレクトリ（一時ディレクトリ）を渡すか、絶対パスで呼び、`set_current_dir` を使わない。
カレントディレクトリから `fav.toml` を探す関数には、探し始めるディレクトリを受け取る版（`_at`）を足し、既存の関数はカレントディレクトリを渡してそれを呼ぶだけにする。
コマンドの振る舞い（出力、エラーの文言、終了コード）は変えない。

| テスト | 呼ぶ関数 | 変更 |
|---|---|---|
| `driver::tests::fav_new_script_creates_files`、`fav_new_pipeline_creates_files`、`fav_new_lib_creates_files` | `create_script_project(root, name)` など | 関数はもともとパスを受け取る。テストで `dir.path().join(...)` を渡す（製品のコードは変えない） |
| `driver::tests::fav_new_fails_on_existing_dir`、`fav_new_invalid_template_fails` | `try_cmd_new(name, template)` | テストで絶対パス（`dir.path().join(...)` の文字列）を渡す（`driver::v248000_tests` などと同じ形。製品のコードは変えない） |
| `driver::tests::watch_collect_paths_returns_fav_files`、`watch_collect_paths_excludes_non_fav` | `collect_watch_paths(None)` | `collect_watch_paths_at(start, file)` を足す。`collect_watch_paths` はカレントディレクトリ（取れなければ `.`。今と同じ）を渡す |
| `driver::duckdb_rune_tests::deploy_dry_run_prints_steps` | `cmd_deploy(...)` | `cmd_deploy_at(start, ...)` を足す。`cmd_deploy` はカレントディレクトリを渡す |
| `driver::registry_tests::publish_dry_run_does_not_panic` | `cmd_publish(...)` | `cmd_publish_at(start, ...)` を足す。`cmd_publish` はカレントディレクトリを渡す |

- `cmd_deploy_at` の `start` は、`fav.toml` を探し始める場所で、見つからないときは root の代わりになる（今の `cwd` と同じ扱い）。
  root から作るパス（`target/native/<name>`、`package_project_zip`）は root が基準のまま。
  それ以外の相対パス（出力先 `.fav-deploy`、`out_dir`、`bootstrap.zip` など）は、これまでどおりプロセスのカレントディレクトリが基準のままにする
  （コマンドの振る舞いを変えないため）。関数のコメントにそう書く。`cmd_publish_at` も同じ（dry run の経路で使うのは root を基準にした `runes/` だけ）
- 足す関数は `driver` モジュールの中だけで使う（`pub` にしない。`cmd_deploy` と `cmd_publish` は `main.rs` から呼ばれるので `pub` のまま）。
  名前は既存の `collect_watch_paths_from_dir` と紛れないよう `_at` にそろえる
- `driver::tests` の `use super::{...}` に `collect_watch_paths_at` を足し、使わなくなる名前（`collect_watch_paths`、`std::path::Path` など）を外す
  （CI の `cargo clippy -- -D warnings` はテストのコードを見ないので、テストのビルドの警告が増えないことを別に確かめる）
- `CWD_MUTEX` は使うテストが無くなるので消す
- テスト名、テストで確かめる内容（assert）は変えない

### 3. 同じ環境変数を書き換える 2 件を排他する

`driver::v12600_tests` に、`PGSSLMODE` を書き換えるテスト用の `static` な `Mutex` を置き、`postgres_sslmode_default_is_prefer` と
`inject_postgres_config_sets_pgsslmode` はそれを取ってから `PGSSLMODE` を触る（`PGSSLMODE` を触るテストはこの 2 件だけ）。

### 4. 必須ゲートへの影響

| ゲート | 影響 |
|---|---|
| G1、G2 | `driver.rs` の変更。ビルドと clippy で確かめる |
| G3 | 直す対象。テスト名の集合は基準と**同じ**であることを確かめる（ロードマップの「基準を含む」より厳しくする。テストを足しも消しもしないため） |
| G4 | 既知の失敗（DELE v0.2.0）。変えない |
| G5、G6 | `self/*.fav` は変えない。CI と同じチェックで確かめるだけ |
| G7 | `driver` は本体（`main.rs`）でだけ宣言され、ライブラリ（`lib.rs`）には無い。WASM には影響しない |
| G8 | テストが書き換える `fav/tmp/` の生成ファイルを元に戻した後、`git status --porcelain -- fav/` が ` M fav/src/driver.rs` だけ |

DELE の評価器による G1〜G8 の評価は、基準コミットを取り直すときに DELE v0.2.0 で行う。

---

## 確かめ方

### 構造の確認

- `fav/src/` に `set_current_dir` と `CWD_MUTEX` が無い
- `fav/` の中で変わったファイルが `fav/src/driver.rs` だけ（`git status --porcelain -- fav/` が ` M fav/src/driver.rs` の 1 行。`fav/Cargo.toml`、`Cargo.lock`、`self/*.fav` は変わっていない。`Cargo.toml` の version は `110.0.0`）。
  作業ツリーには DELE v0.2.0 の未コミットの変更（`loop/`、`docs/dele/` など）があるので、リポジトリ全体ではなく `fav/` に絞って見る

### 振る舞いが変わらないことの確認

書き換えた後、`cmd_deploy`、`cmd_publish`、`collect_watch_paths` の既存の関数を直接呼ぶテストは無くなる（テストは `_at` 版を呼ぶ）。
テストを足さずに確かめるため、直す前のバイナリ（`fav-before.exe`）を残しておき、直した後のバイナリと、標準出力・標準エラー・終了コードを比べる。
実行する場所は一時ディレクトリ（リポジトリの外）。スクリプトは [behavior.sh](behavior.sh)。
`fav.toml` には `[rune]` の見出しが要る（見出しが無いと `name` が読まれず、`publish` が前後とも「missing `name`」で一致して、dry run の経路を確かめないまま合格に見える）。
`fav.toml` のあるプロジェクトの 2 通りは、出力に `Done (dry run` があることで、dry run の経路を通ったことを確かめる。

| コマンド | 場所 | 経路 |
|---|---|---|
| `fav deploy --dry-run` | `fav.toml` のあるプロジェクト | `cmd_deploy` の dry run（出力の時刻の 14 桁は伏せて比べる） |
| `fav deploy --dry-run` | 空のディレクトリ | `fav.toml` が無いエラー |
| `fav publish --dry-run` | `fav.toml` と `runes/<名前>/<名前>.fav` のあるプロジェクト | `cmd_publish` の dry run |
| `fav publish --dry-run` | 空のディレクトリ | `fav.toml` が無いエラー |
| `fav watch` | 空のディレクトリ | `collect_watch_paths(None)` の `fav.toml` が無いエラー |

### テストの安定の確認

- **フルのテスト（`cargo test --locked --no-fail-fast`）を並列（既定）で 20 回続けて実行し、20 回とも合格。**
  合格の判定は DELE の G3 と同じく、終了コード 0 で、テストのバイナリの見出し（`Running`、`Doc-tests`）の数と、
  libtest の要約の行（`test result: ok.` で始まり `filtered out` を含む行）の数が同じこと。
  `fav/tests/integration.rs` の 2 件が起動する `fav test` も `test result: ok.` で始まる行を出すが、`filtered out` を含まないので数えない
  （テストのバイナリが要約を出さずに異常終了したものも見逃さないため。`-q` は付けない）。各回のログは、リポジトリの外に残す
- **`driver::v9120_tests` だけを並列で 100 回**続けて実行し、100 回とも合格（原因 1 を絞って確かめる）
- 回数の意味: 直す前と同じ割合で落ちるなら、20 回続けて通る見込みは、全体で約 1e-8、原因 1 だけで約 8e-4、原因 2 だけで約 4e-5。
  20 回で 0 件なら、残る不安定さは 1 回あたり約 14% 未満（95%）までしか言えない。原因 1 は 100 回で約 3% 未満まで言える。
  原因 2 は構造の確認（`set_current_dir` が無いこと）で根拠を持つ

### そのほか

- `cargo build --locked`、`cargo clippy --locked -- -D warnings` が通る
- テストのビルド（`cargo test --no-run`）の警告の行に、直す前に無かった行が無い
- 合格の合計、無視の数、テストのバイナリの数が直す前と同じ（基準: 合格 5,242、無視 95、テストのバイナリ 5 個）
- テスト名の集合が、基準（`docs/dele/measurements/data/2026-12-09-baseline-test-names.txt`、4,643 件）と同じ
- CI と同じチェック（`fav check`、`fav lint`、`fav fmt --check`、`fav test`）が通る

---

## 完了条件

- [x] `driver::v9120_tests` と `driver::v701000_tests` の `compile_src` が、呼ばれるたびに別の一時ディレクトリを使う
- [x] `fav/src/` に `set_current_dir` と `CWD_MUTEX` が無い
- [x] `PGSSLMODE` を書き換える 2 件が、同じ `Mutex` で排他している
- [x] `deploy --dry-run`、`publish --dry-run`、`watch` の出力と終了コードが、直す前のバイナリと同じ（上の表の 5 通り）
- [x] `cargo build --locked`、`cargo clippy --locked -- -D warnings` が通る。テストのビルドの警告の行に、直す前に無かった行が無い
- [x] フルのテストを並列で 20 回続けて実行し、20 回とも合格（終了コード 0、見出しの数と libtest の要約の行（`filtered out` を含む行）の数が同じ）
- [x] `driver::v9120_tests` を並列で 100 回続けて実行し、100 回とも合格
- [x] 合格 5,242、無視 95、テストのバイナリ 5 個。テスト名の集合が基準の 4,643 件と同じ（追加 0、不足 0）
- [x] CI と同じ `fav` のチェックが通る
- [x] `fav/` の中で変わったファイルが `fav/src/driver.rs` だけ。`fav/Cargo.toml` のバージョンが `110.0.0` のまま
- [x] `CHANGELOG.md` に `[v110.0.1]`、`versions/current.md` に v110.0.1 を記録する（ロードマップは着手前に記録済み）

---

## 検証コマンド

Git Bash で、リポジトリのルートから。`$L` はリポジトリの外のログの置き場。
`fav` のチェックは CI（`.github/workflows/ci.yml`）と同じく、ビルドした `./target/debug/fav` で行う
（`fav/Cargo.toml` には `[[bin]]` が 2 つあり、`cargo run` は実行するものを決められない）。

```bash
L="$(cygpath -u "$LOCALAPPDATA")/v110.0.1-check"; mkdir -p "$L"

# 直す前に: 比べるためのバイナリ、振る舞いの出力、テストのビルドの警告、fav/ の状態を残す
(cd fav && cargo build --locked && cp target/debug/fav.exe "$L/fav-before.exe")
bash versions/v110-v115/v110.0.1/behavior.sh "$L/fav-before.exe" "$L/before"
(cd fav && cargo test --locked --no-run > "$L/test-build-before.log" 2>&1)
grep -E "^warning" "$L/test-build-before.log" | LC_ALL=C sort > "$L/warning-lines-before.txt"
git status --porcelain -- fav/ > "$L/status-fav-before.txt"                       # 空

# 直した後に
cd fav
cargo build --locked
cargo clippy --locked -- -D warnings
cargo test --locked --no-run > "$L/test-build-after.log" 2>&1
# 個別の警告の行を比べる（cargo の「generated N warnings」の要約の行は、警告が減っても変わるので除く。並び順はバイト順）
diff <(grep -v 'generated [0-9]* warning' "$L/warning-lines-before.txt" | LC_ALL=C sort) \
     <(grep -E "^warning" "$L/test-build-after.log" | grep -v 'generated [0-9]* warning' | LC_ALL=C sort) | grep '^>' || echo "増えた行なし"
grep -rn "set_current_dir\|CWD_MUTEX" src/ || echo "なし"
grep -n '^version' Cargo.toml                                                  # 110.0.0

# 振る舞いの比較（5 通り）
bash ../versions/v110-v115/v110.0.1/behavior.sh "$PWD/target/debug/fav.exe" "$L/after"
for k in deploy-proj deploy-empty publish-proj publish-empty watch-empty; do
  for e in stdout stderr code; do cmp -s "$L/before-$k.$e" "$L/after-$k.$e" || echo "DIFF $k $e"; done; done
grep -q 'Done (dry run' "$L/after-deploy-proj.stdout" && grep -q 'Done (dry run' "$L/after-publish-proj.stdout" && echo "dry run の経路 OK" || echo "NG: dry run の経路を通っていない"

# フルのテストを並列で 20 回（1 回 30 秒ほど）
for i in $(seq 1 20); do log="$L/full-$i.log"
  cargo test --locked --no-fail-fast > "$log" 2>&1; code=$?
  bins=$(grep -cE '^\s+(Running|Doc-tests) ' "$log"); oks=$(grep -cE '^test result: ok\..* filtered out' "$log")
  if [ $code -ne 0 ] || [ "$bins" -ne "$oks" ]; then echo "run $i: FAILED (exit=$code bins=$bins ok=$oks)"; else echo "run $i: ok"; fi
done
# 合格・無視の合計と、要約の行（= テストのバイナリ）の数。fav test の漏れた要約の行（filtered out が無い）は数えない
grep -E '^test result:.*filtered out' "$L/full-1.log" | awk '{p+=$4; i+=$8} END {print "passed", p, "ignored", i, "binaries", NR}'

# v9120_tests だけを並列で 100 回（落ちた回のログを残す。実行した件数が 0 でないことも確かめる）
for i in $(seq 1 100); do
  cargo test --locked --bin fav -- driver::v9120_tests > "$L/v9120.log" 2>&1
  if [ $? -ne 0 ] || ! grep -q 'test result: ok\. [1-9]' "$L/v9120.log"; then cp "$L/v9120.log" "$L/v9120-failed-$i.log"; echo "run $i: FAILED"; fi
done

# テスト名の集合（基準と同じ）
cargo test --locked -q -- --list 2>/dev/null | grep -E ": (test|bench)$" | sed -E 's/: (test|bench)$//' | sort -u > "$L/names.txt"
tr -d '\r' < ../docs/dele/measurements/data/2026-12-09-baseline-test-names.txt | sort -u | diff - "$L/names.txt" && echo "同じ"

# CI と同じ fav のチェック
./target/debug/fav check --legacy-check self/compiler.fav || echo FAIL
./target/debug/fav check self/checker.fav || echo FAIL
./target/debug/fav check self/cli.fav || echo FAIL
./target/debug/fav lint --deny-warnings --allow W017 --allow W018 --allow W019 self/compiler.fav || echo FAIL
./target/debug/fav lint --deny-warnings --allow W012 --allow W017 --allow W018 --allow W019 self/checker.fav || echo FAIL
./target/debug/fav fmt --check self/compiler.fav || echo FAIL
./target/debug/fav fmt --check self/checker.fav || echo FAIL
for f in checker compiler codegen lexer parser; do ./target/debug/fav test self/$f.fav || echo "FAIL $f"; done

# テストが書き換えた生成ファイルを戻し、fav/ の残りを確かめる
cd ..
git checkout -- fav/tmp
git status --porcelain -- fav/                                                 # " M fav/src/driver.rs" だけ
```

---

## スコープ外

- 環境変数を書き換えるほかのテスト（`set_var`、`remove_var` は `fav/src` に約 45 箇所。本番のコードを含む）。
  同じ変数を書き換えて読む組は、`PGSSLMODE` の 2 件のほかには見つけていないが、全部は調べていない。
  Linux では、並列に `setenv` と `getenv` が走ると未定義動作になり、テストが落ちるだけでなくプロセスごと落ち得る（Windows で落ちなかったことは CI の安全の根拠にならない）。
  残る危険として DELE v0.2.0 の「人への提案」に書き、v110.8.0 で決まりとして記録する（ロードマップに追記済み）
- 固定の名前の一時ファイル（`driver.rs` に 15 箇所、`tests/integration.rs` に 3 箇所。テストごとに名前を変える補助関数（`fav_sh_*` など）も同じ）。
  1 回の `cargo test` の中では名前が重なっていないが、2 つの評価を同時に走らせると衝突する
  （DELE で評価ごとに一時ディレクトリを分ける案。DELE v0.6.0 以降）
- `backend::vm::v10200_tests::snowflake_jwt_well_formed` が外部の `openssl` を必要とすること（DELE v0.2.0 の spec「人への提案」9）
- Windows の `core.autocrlf=true` で `.fav` が CRLF になり `fav fmt --check` が落ちること（同 10）
- `fav/Cargo.toml` のバージョンの更新、版ごとのテストの追加
- DELE の基準コミットの取り直しと評価（DELE v0.2.0 で行う）
- 同じ問題を作らないための決まり（テストで `set_current_dir` を使わない、一時ファイルは `tempfile` で作る、同じ環境変数を触るテストは同じ `Mutex` で排他する）の記録（v110.8.0。ロードマップに追記済み）
