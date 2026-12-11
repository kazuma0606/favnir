# v110.0.1 Plan — 並列実行で競合するテストの修正

---

## 実装順序

> tasks.md との対応: Step 1 = T1、Step 2 = T2、Step 3 = T3、Step 4 = T4、Step 5 = T5、Step 6 = T6
> （T0: 事前確認、T7: 最終確認と tasks.md の更新は tasks.md 固有のため Step には含めない）

変更するのは `fav/src/driver.rs` だけ（ほかに文書）。`self/*.fav`、`Cargo.toml`、`Cargo.lock` は変えない。
ロードマップへの記録は着手前に済ませた（spec-reviewer の指摘。T0）。

### Step 1: 直す前の記録

spec の検証コマンドの「直す前に」を実行する。リポジトリの外（`$L`）に次のものを残す。

- 比べるためのバイナリ（`fav-before.exe`）
- 振る舞いの出力（[behavior.sh](behavior.sh) で 5 通り。`before-*.stdout`・`.stderr`・`.code`）
- テストのビルドのログと、警告の行（`warning-lines-before.txt`。数ではなく行で比べる）
- `git status --porcelain -- fav/` の出力（空。作業ツリーには DELE v0.2.0 の未コミットの変更があるので `fav/` に絞る）

### Step 2: 一時ファイルをテストごとに分ける

- `driver::v9120_tests::compile_src`（`driver.rs` 28193 行あたり）と `driver::v701000_tests::compile_src`（58010 行あたり）を次の形にする

  ```rust
  fn compile_src(src: &str) -> Result<Vec<u8>, String> {
      // テストが並列に走っても同じファイルを書かないよう、呼ぶたびに別の一時ディレクトリを使う
      let dir = tempfile::tempdir().unwrap();
      let tmp = dir.path().join("compile.fav");
      std::fs::write(&tmp, src).unwrap();
      crate::compiler_fav_runner::compile_file_to_bytes(tmp.to_str().unwrap())
  }
  ```

  `dir` は関数の終わりまで生きるので、コンパイルが終わってから消える。`tempfile` は既に `dev-dependencies` にある

### Step 3: 製品の関数に、探し始めるディレクトリを受け取る版を足す

すべて `driver.rs` の中。既存の関数の本体を新しい関数に移し、既存の関数はそれを呼ぶだけにする。

- `fn collect_watch_paths_at(start: &Path, file: Option<&str>) -> Vec<PathBuf>`:
  本体は今の `collect_watch_paths` で、`std::env::current_dir()` の代わりに `start` から `FavToml::find_root` する。
  `file` が `Some` のときは今と同じく、`start` を使わずに返す。
  `collect_watch_paths(file)` はカレントディレクトリ（取れなければ `.`）を渡す
- `fn cmd_deploy_at(start: &Path, <cmd_deploy と同じ引数>)`: 本体は今の `cmd_deploy` で、`cwd` の代わりに `start` を使う
  （`FavToml::find_root(start).unwrap_or_else(|| start.to_path_buf())`）。
  コメント: 「`start` は fav.toml を探し始める場所で、見つからないときは root の代わり。root から作るパスは root が基準。
  出力先（`.fav-deploy`、`out_dir`、`bootstrap.zip` など）の相対パスは、これまでどおりプロセスのカレントディレクトリが基準」。
  `pub fn cmd_deploy(...)` はカレントディレクトリ（取れなければ `.`）を取って `cmd_deploy_at` を呼ぶ
- `fn cmd_publish_at(start: &Path, <cmd_publish と同じ引数>)`: 同じ形。`pub fn cmd_publish(...)` はカレントディレクトリを渡す

カレントディレクトリを取れなかったときの扱い（`unwrap_or_else(|_| PathBuf::from("."))`）は、既存の関数の側に残す。
`try_cmd_new` は変えない（テストから絶対パスで呼ぶ）。

### Step 4: テストを直す

- `driver::tests` の 3 件（`fav_new_script_creates_files` など）: `set_current_dir` をやめ、`create_*_project(&dir.path().join("_test_script"), "_test_script")` の形で呼ぶ
- `fav_new_fails_on_existing_dir`: `std::fs::create_dir(dir.path().join("_existing_proj"))` の後、
  `try_cmd_new(dir.path().join("_existing_proj").to_str().unwrap(), "script")`
- `fav_new_invalid_template_fails`: `try_cmd_new(dir.path().join("_no_such_tpl_proj").to_str().unwrap(), "nonexistent")`
- `watch_collect_paths_*` 2 件: `collect_watch_paths_at(root, None)`
- `driver::duckdb_rune_tests::deploy_dry_run_prints_steps`: `crate::driver::cmd_deploy_at(root, Some("production"), ...)`（ほかの引数は今と同じ。
  `duckdb_rune_tests` の `use` は `super::tests::{...}` だけなので、publish と同じく修飾して呼ぶ）
- `driver::registry_tests::publish_dry_run_does_not_panic`: `crate::driver::cmd_publish_at(root, None, None, true, false)`
- 各テストの `let _cwd_guard = CWD_MUTEX.lock()...` と、カレントディレクトリの保存と復元を消す。`CWD_MUTEX` の定義を消す
- `driver::tests` の `use super::{...}` に `collect_watch_paths_at` を足し、使わなくなった `collect_watch_paths` を外す。
  `use std::path::{Path, PathBuf}` の `Path` など、使わなくなった名前も外す（コンパイラの `unused_imports` の警告で確かめる）
- `driver::v12600_tests` に `static PGSSLMODE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());` を置き、
  `postgres_sslmode_default_is_prefer` と `inject_postgres_config_sets_pgsslmode` の先頭で
  `let _guard = PGSSLMODE_LOCK.lock().unwrap_or_else(|e| e.into_inner());` を取る
- テスト名と、テストで確かめる内容（assert）は変えない

`grep -rn "set_current_dir\|CWD_MUTEX" src/` で残りが無いことを確かめる。

### Step 5: 文書

確かめる前に書く（`CHANGELOG.md` はテストに `include_str!` で埋め込まれているので、確かめた後に書き換えるとテストのバイナリが変わるため）。
`CHANGELOG.md` と `current.md` は 2026-12-11、実装の前に書いた（spec-reviewer の再レビュー M3）。
実装が書いた内容と違ってきたら（code-reviewer の指摘で直したときなど）、確かめる前に書き直す。最後に T7 で見直す。

- `CHANGELOG.md` の先頭に `[v110.0.1] — 2026-12-11 — 並列実行で競合するテストの修正`（Fixed）。
  `Total` は 4,500 tests のまま。Cargo のバージョンを据え置いたことも書く
- `versions/current.md`: 最終更新を 2026-12-11 に。「最新安定版」は v110.0.0 のまま（crate のバージョンが変わらないため）にし、
  その下に v110.0.1（テストの修正版。Cargo は 110.0.0 のまま）の 1 行を足す。「次に切る版」は v110.1.0 のまま。
  「v100」の文字列は消さない（`current_md_next_version_is_v100` がこのファイルを読む。このファイルを読むテストはこれだけ）。
  「進行中バージョン」は作業の間 v110.0.1 にし、完了したら元の「なし（Build Weight 1.0 は未着手）」に戻す（T7）。
  `CHANGELOG.md` と同じく、完了の前に書き換えるので、戻すのはコミットの直前（テストのバイナリには影響しない）
- ロードマップは着手前に記録済み。完了したら状態を「完了」にする

### Step 6: 確認

spec の「確かめ方」と「検証コマンド」を上から実行する。

1. 構造の確認（`set_current_dir` と `CWD_MUTEX` が無い。`fav/` の中で変わったファイルは、テストが書き換える `fav/tmp/` を戻した後の 8 で確かめる）
2. `cargo build --locked`、`cargo clippy --locked -- -D warnings`、テストのビルドの警告の行（直す前と `diff`）
3. 振る舞いの比較（5 通り）
4. フルのテストを並列で 20 回（落ちたら、ログの panic の文言を記録して原因を調べる）
5. `driver::v9120_tests` を並列で 100 回
6. 合格の合計・無視・バイナリの数、テスト名の集合
7. CI と同じ `fav` のチェック
8. `fav/tmp/` の生成ファイルを元に戻し、`git status --porcelain -- fav/` が ` M fav/src/driver.rs` だけであることを確かめる

所要時間の目安: ビルド数分、テスト 20 回で約 10 分、v9120 の 100 回で数分。

### 最終確認（T7）

プロジェクトの規則どおり「テスト全通過 → tasks.md を COMPLETE（T0 を含む全チェックボックスを `[x]`）→ code-reviewer → 指摘と対応を tasks.md に記録」の順に進める。
code-reviewer の指摘で `driver.rs` を直したら、Step 6 の 1〜6 をやり直す。
あわせて次のことを行う。

- tasks.md の記録の表（直した後の値、警告、コミット）を埋める
- `CHANGELOG.md` の記述が最後の実装と合っているかを見直す
- `versions/current.md` の「進行中バージョン」を「なし（Build Weight 1.0 は未着手）」に戻す
- ロードマップの v110.0.1 を「完了」にする
- DELE v0.2.0 の spec の「人への提案」8 を更新する（v110.0.1 で直したことと、残る危険: ほかの環境変数の書き換え、固定の名前の一時ファイル）。
  このファイルは DELE 側のコミットに入れる

コミットは `fav/src/driver.rs` と文書（v110.0.1 の spec/plan/tasks/behavior.sh、CHANGELOG、current.md、ロードマップ）だけ。
CHANGELOG、current.md、ロードマップは DELE の作業でも書き換えているので、`git diff` で差分が v110.0.1 の分だけであることを確かめてからコミットする。
`.claude/settings.local.json` と、DELE v0.2.0 の未コミットの変更（`loop/`、`docs/dele/`）は入れない。push はしない。
