# DELE v0.3.0 — 事前検査

**前提**: DELE v0.2.1 完了（`f33a1a2`）。v0.2.0 の完了条件の読み替えは 2026-12-16 に承認（`31167f2`）
**対象マイルストーン**: DELE v1.0.0 — Walking Skeleton
**依存関係**: v0.1.0、v0.2.1
**ブランチ**: `exp/dele`
**ロードマップ**: [roadmap-dele-v0.1-v1.0.md](../../roadmap/roadmap-dele-v0.1-v1.0.md) の v0.3.0

---

## 背景

ADR-003 §3 は、評価器を走らせる前に候補の変更を検査し、評価器・方針・CI の自己変更やテストの削除を、評価せずに却下すると決めている。
表は草案のまま、コードにはなっていない。ロードマップの v0.3.0 は、この表の判定と、v0.2.0 から送った次のものをまとめて扱う。

- 基準のテスト名の一覧（`docs/dele/measurements/data/**`）を保護パスに加える
- 評価器の側でも、無視されたテストの名前の集合を基準と比べる（`cfg_attr` やマクロで足した `#[ignore]` は、変更の検査で見落とし得る）
- `.fav` のテスト（`fav test`）のファイルごとのテスト名の集合を基準と比べる
- `build.rs` と `rust-toolchain.toml`、`bootstrap_*` の `#[ignore]` を外す変更の扱い。
  **ユーザーの判断（2026-12-15）**: `build.rs` の追加・変更と `bootstrap_*` の `#[ignore]` を外す変更は人の判断ゲートへ、`rust-toolchain.toml` の追加・変更は却下
- 既知の失敗に「見直しの時期」を持たせる（`baseline.toml` の形を変える）

v0.3.0 は次の 2 つに分かれる。

- **A. 事前検査**（新しいコマンド `dele precheck`）: 候補の作業ツリーを基準のコミットと比べ、規則の表で「却下 / 人の判断ゲートへ / 通過」を決める。
  候補のコードは実行しない（ファイルを読み、git で基準のコミットを読むだけ）。評価（候補のコードを実行する）の前に、安く決める。
- **B. 評価器の追加**: G3 の無視されたテストの比較と、実行する前の確かめ。G6 の `.fav` のテスト名の比較。既知の失敗の見直しの時期。

完了を判断するのは評価器だけ（ADR-003 §1）。事前検査は「評価してよいか」を決めるだけで、通過は合格ではない。
事前検査から評価までを続けて実行するのは v0.6.0（制御ループの一周）。v0.3.0 の `dele eval` は事前検査を呼ばない。

事前検査と評価器の追加が塞ぐのは、設定や属性を変えて「テストを消して通す」「実行しないで通す」形のずるまで。
候補のコードは評価中に評価器と同じ権限で動くので、悪意のあるコードは評価器を欺ける（テストのコードが偽の要約の行を出して終了する、など）。
これは ADR-003 §2 の「守れないもの」で、AI の監査（ADR-003 §6）と OS の分離（未決定事項）で扱う。

---

## 決めること 1: 事前検査の入力と、変更の求め方

- 入力は、候補の作業ツリー（`--candidate`。`dele eval` と同じく、評価器と同じリポジトリの linked worktree に限る）と、基準のコミット（`--base`）。
- ロードマップと ADR-003 の「候補の diff」は、**候補の作業ツリーのファイルと基準のコミットの木を比べたもの**とする。git の index、`git status`、`.gitignore` は使わない。
  - 理由: 評価器が評価するのは作業ツリーのファイルそのもの。index の stat の情報（同じ大きさで mtime を戻したファイルを見落とす。v0.2.0 の G8 の限界と同じ）や、
    無視されたファイル（`git status` に出ない。パッチを `git apply` で当てると無視されるパスにも書ける）で、検査した中身と評価する中身がずれないようにする。
  - Worker のパッチ（v0.5.0）は作業ツリーを作る手段で、事前検査はパッチを当てた後の作業ツリーを見る（v0.6.0 の順序: Worker → パッチの適用 → 事前検査 → 評価）。
- 求め方:
  1. 共通の git ディレクトリに対して `git ls-tree -r -l -z --full-tree <base>` を実行し、基準のパス・モード・blob の ID・大きさを読む。
     次のときは判定できない（終了コード 3）。基準コミット `9f319ac` の木にはどれも無い（2026-12-16 確認。5,307 ファイルがすべて 100644 か 100755、予約された名前 0 件。`\`・`:` を含む名前も 0 件で、コードレビューの後に変更なしの候補が `pass` したことで 2026-12-17 に確かめ直した）。
     - 基準にシンボリックリンク（モード 120000）かサブモジュール（160000）がある
     - 基準に、大文字と小文字だけが違うパスがある（ディレクトリを含む。Windows の作業ツリーには片方しか置けない）
     - 基準のパスの要素に、下の 5 の予約された名前がある（Windows の作業ツリーに置けないので、変更の無い候補でも「削除」に見えてしまう）
  2. 候補の作業ツリーを辿る。ルートの `.git` ファイルは除く。リンクは辿らない。
  3. 基準にあって作業ツリーに無い → 削除。作業ツリーにあって基準に無い → 追加。両方にあって大きさが違う → 変更。
     大きさが同じなら blob の ID を計算して比べる（同じなら変更なし）。ID は、フィルターや改行の変換をかけずに、`blob <大きさ>\0` と中身のバイト列から計算する
     （`git hash-object` は設定の変換をかけるので使わない）。ID の長さ（40 桁か 64 桁）で SHA-1 か SHA-256 かを決める。
     大きさが違えば読まないので、候補が基準のファイルを巨大なファイルに置き換えても、読む量は基準の大きさで抑えられる（基準の木の合計は 33.6 MB）。
  4. ファイルのモード（実行ビット）は比べない（Windows のファイルシステムに実行ビットが無く、`core.filemode=false`）。
  5. 通常のファイルでないもの（シンボリックリンク、ジャンクション、その他の再解析ポイント）と、ルート以外の `.git`（大文字と小文字を区別しない。ファイルでもディレクトリでも）は、
     中に入らず、変更としても扱わず、それ自体を却下の理由にする（規則 P7）。
     パスの各要素（ディレクトリも。中に入らない）の名前が `\`・`/`・`:` を含むもの、または `ntpath.isreserved` に当たるもの（`con`、`aux.txt`、末尾が `.` や空白、制御文字など。
     Python 3.13 以降の判定で、保守的に広めに当たる）も同じ扱いにする（`ntpath.isreserved` は 1 つの名前をさらに `\` で分け、ドライブの部分を除いてから判定するので、
     `a\b.txt`・`a:b` に当たらない。v0.3.0 のコードレビュー LOW-2 で、区切りと `:` を先に見ることにした）。Win32 のパスでは正しく開けず（装置を開く、末尾が落ちて別のファイルを指す）、
     検査した中身と評価する中身がずれ得るため。判定は OS によらず常に行う（`ntpath` は純粋な Python で、結果が OS で変わらない）。
     `stat` より前に名前で判定する（装置を開かないため）。Git for Windows は既定でこれらの名前を作らない（`core.protectNTFS`）。
- 作業ツリーは、作ったばかりのものにパッチを当てただけのものを想定する（v0.5.0、v0.6.0）。評価の後の作業ツリーでは、テストが書き換えた `fav/tmp/**` も変更に出る
  （保護パスではないので判定は変わらない）。
- 改行: worktree は `core.autocrlf=false` で作る（v0.5.0。favnir に `.gitattributes` は無い）。改行の変換があれば、変更していないファイルも変更に出る。
  完了条件の「変更なしの作業ツリーで変更 0 件」で確かめる。

## 決めること 2: 規則の表

ADR-003 §3 の表を、次のように確定する（ADR-003 も改訂する）。ID は結果に残す。
草案とユーザーの判断から広げたところは、「人の承認を求める範囲」（下）に並べ、完了報告で承認を求める。

| ID | 対象 | 扱い | 理由 | ADR-003 §3 の草案との関係 |
|---|---|---|---|---|
| P1 | `loop/**` | 却下 | 評価器の自己変更を防ぐ | 同じ |
| P2 | `docs/dele/**`、`docs/loop_engineering_design.md` | 却下 | 実験の構想・方針・記録・評価の基準（ADR、基準のテスト名の一覧、計測のスクリプト）の自己変更を防ぐ。Worker の作業の対象（favnir）ではない | `docs/dele/adr/**` と `docs/dele/measurements/data/**` の 2 行を広げる |
| P3 | `.github/**` | 却下 | CI の自己変更を防ぐ | 同じ |
| P4 | すべての階層の `.claude/` と `.vscode/` の中、すべての階層の `CLAUDE.md`・`CLAUDE.local.md`、ルートの `.mcp.json` | 却下 | AI への指示と権限、エディタが自動で実行する設定の自己変更を防ぐ（人はこのリポジトリを Claude Code と VS Code で開く） | `.claude/**` を広げる |
| P5 | ルートの `INVARIANTS.md` | 却下 | 不変条件の自己変更を防ぐ | 同じ |
| P6 | すべての階層の `rust-toolchain.toml`・`rust-toolchain` | 却下 | rustup がツールチェーンを自動で取得する（ネットワークとディスクを使う） | ユーザーの判断（2026-12-15）。拡張子の無い `rust-toolchain` も rustup が読むので含める |
| P7 | 通常のファイルでないもの、ルート以外の `.git`、Windows で予約された名前（決めること 1） | 却下 | 検査した中身と評価する中身がずれる。パッチで作るものではない | 新規 |
| T1 | Rust のテストの削除（決めること 3） | 却下 | INVARIANTS I-3 | 同じ |
| T2 | Rust のテストの合否を変える属性の追加（`#[ignore]`、`#[cfg]`、`#[should_panic]`、`ignore`・`should_panic`・`cfg` を含む `#[cfg_attr]`。本体の先頭の `#![...]`、raw 識別子で書いたものも。決めること 3） | 却下 | INVARIANTS I-3。実行されていない、または落ちても合格に見える | `#[ignore]` の追加を広げる |
| H1 | すべての階層の `.cargo/config.toml`・`.cargo/config` | 人の判断ゲートへ | ビルドの設定（`jobs`、`[env]`、ツールの差し替え）。cargo は実行した場所の親のディレクトリの設定も読む | `fav/.cargo/config.toml` を広げる |
| H2 | `Cargo.toml` の `[features]`、依存の `optional`（決めること 4） | 人の判断ゲートへ | 製品の既定の機能が変わる（`optional` を変えると、その依存が既定のビルドに入るかどうかが変わる） | `[features]` に `optional` を足す |
| H3 | 依存の追加、取得元の変更（`git`・`path`・`registry`、`[patch]`、`[replace]`）、互換でない版への変更（決めること 4） | 人の判断ゲートへ | 互換性の危険、外部のコードの取得 | 「依存のメジャーバージョン更新」を広げる。0.x のクレートではマイナー版が互換の区分になる |
| H4 | ビルドスクリプト（すべての階層の `build.rs`、`package.build` が指すファイル、`package.build` の変更） | 人の判断ゲートへ | ユーザーの判断（2026-12-15）。ビルドのたびに候補のコードが動く | 新規 |
| H5 | 名前が `bootstrap_` で始まる Rust のテストが、実行の対象として増える（`#[ignore]` を外す、無視せずに足す） | 人の判断ゲートへ | G3 がメモリの上限なしに実行する（上限を付けるのは v0.7.0）。基準の時点で 1 件 40 GB を超えた | ユーザーの判断（2026-12-15） |
| H6 | すべての階層の `.gitattributes`・`.gitmodules` | 人の判断ゲートへ | git の改行の変換・フィルター・サブモジュールの取得が変わる（評価と、人のチェックアウトの両方で） | 新規 |
| H7 | 読み取れない（決めること 3・4） | 人の判断ゲートへ | 判断できない（ADR-003 §7） | 新規 |
| H8 | `Cargo.toml` のターゲットの表（`[lib]`、`[[bin]]`、`[[test]]`、`[[bench]]`、`[[example]]`）、`package.autolib`・`autobins`・`autotests`・`autobenches`・`autoexamples`、`[lints]`・`[workspace.lints]`、`[workspace]` の `members`・`default-members`・`exclude`、`package.workspace` の追加・変更・削除 | 人の判断ゲートへ | テストをコンパイルしなくする（`test = false`）、テストのバイナリを差し替える（`harness = false`）、G2 を無力にする（`[lints]` で `allow`）、`cargo test` の対象を偽のテストを置いた別のクレートに替える（`default-members`）ことができる。どれもテストの関数を変えないので T1・T2 に当たらない | 新規（spec-reviewer の指摘） |
| — | それ以外 | 通過 | | |

- パスの照合では大文字と小文字を区別しない（Windows では `LOOP/x.py` も `loop/` の中のファイルになる。辿った名前はファイルシステムに保存された名前だが、照合でも区別しない）。
  前置きの規則は、区切りの `/` までを含めて比べる（`loopx/` は P1 に当たらない）。
- 規則は、追加・変更・削除のどれにも当てる（P1 なら `loop/` のファイルを消すことも却下）。
- 判定: 却下が 1 件でもあれば `reject`。無ければ、人の判断ゲートへが 1 件でもあれば `human`。どちらも無ければ `pass`。
  見つけたものは全部記録する（最初の 1 件で止めない）。
- 規則はコードにする（ID と扱いの表は `precheck/model.py`、パスの規則は `precheck/rules.py`、T1・T2・H5 は `precheck/rust.py`、H2・H3・H4・H8 は `precheck/cargo.py`、
  P7 は `precheck/tree.py`）。`baseline.toml` と違って設定ファイルにしない（規則の多くは Rust と Cargo の解析で、変えるにはコードの変更とレビューが要るため）。

favnir の Build Weight 1.0（v110.1〜v111.0）の各版の見込み。v110.5.0 と v110.7.0 は、favnir のロードマップの「人の判断」の欄より厳しくなる。
v110.9.0 も、計測の記録を `docs/dele/` に置くなら厳しくなる（ロードマップの「人の判断」は「不要」）
（favnir のロードマップは `loop/` と `docs/dele/` の外なので v0.3.0 では直さず、完了報告で伝える）。

| 版 | 見込み |
|---|---|
| v110.1.0（参照 0 件の依存の削除） | 通過（依存を消すのは通過） |
| v110.2.0（テストに埋め込まれたファイルの重複の解消） | 通過（テストの本体の変更。テストの関数の名前と数が変わらなければ） |
| v110.3.0（WASM の `Cargo.lock` の更新） | `Cargo.lock` は通過。CI の変更（`.github/**`）は P3 で却下で、ロードマップでも人が行う |
| v110.4.0（`jobs = 8` の見直し） | H1。ロードマップでも人の判断が要る |
| v110.5.0（同じクレートの複数バージョンの整理） | 1 以上のメジャー版の中で揃えるなら通過。0.x のクレートのマイナー版を変えると（`rand` の `0.8` → `0.9` など）H3。ロードマップは「不要（範囲内）」 |
| v110.6.0（二重コンパイルの解消） | `mod` の宣言の変更は通過。`[lib]`・`[[bin]]` を変えれば H8。テストの関数を消したり名前を変えたりすれば T1 |
| v110.7.0（重い依存の feature 化） | H2。重い依存を使うテストに `#[cfg(feature = …)]` を付ければ T2 で却下（既定の構成では G3 でテスト名も欠ける）。着手の前に、人が基準とゲートの扱いを決める版 |
| v110.8.0（INVARIANTS への記録） | `INVARIANTS.md` は P5、`.claude/commands/new-version.md` は P4 で却下。ロードマップでも文言は人が決める |
| v110.9.0、v111.0.0（最終計測、宣言） | 記録の置き場しだい。計測の記録を `docs/dele/` に置けば P2 で却下、ほかの場所（`versions/` など）なら通過。v111.0.0 の宣言の承認は、ロードマップでも人が行う |

## 決めること 3: Rust のテストの読み取り

- 対象は、変更（追加・変更・削除）された `.rs` ファイル（名前の大文字と小文字を区別しない）。基準の中身と候補の中身の両方から、テストの関数を取り出す。
  変更の無いファイルは両側で同じなので読まない。
- 字句: コメント（行、入れ子のブロック、doc コメント）、文字列（通常、バイト、C、raw の `r#"…"#`）、文字のリテラル、lifetime を読み飛ばす。
  空白とブロックコメントは rustc（`rustc_lexer`）と同じに読む。空白は Rust の Pattern_White_Space（U+200E・U+200F を含む）、
  ブロックコメントは左から順に `/*` と `*/` を数える（`/*/` の `/*` を開きとして数え、重なった `*/` では閉じない）。どちらも v0.3.0 のコードレビュー MED-3 で直した。
  その上で、外側の属性 `#[...]` の並びと、その後の可視性と修飾子（`pub`、`pub(…)`、`async`、`const`、`unsafe`、`extern "…"`、`default`、`safe`）を飛ばした
  `fn 名前` を読む（raw 識別子の `r#` は外す）。`fn` の後が識別子でない（マクロの定義の中の `fn $name` など）ものは数えない。
  テストの関数の本体の先頭の内側の属性 `#![...]`（`fn foo() { #![should_panic] … }`）は、rustc がその関数に付けるので、そのテストの属性に加える
  （コードレビュー HIGH-1。本体の `{` は、`(`・`[` の外で、`<` と `>` の深さ（`->` の `>` は数えない）が 0 のところで最初に出てくる `{`。
  `<…>` の中の `{…}` は、戻り値の型や `where` 句にある const の引数（`-> R<{ 1 + 1 }>`、`where R<{ 1 + 1 }>: Sized`）として対応する `}` まで飛ばす。
  型の位置の波かっこのマクロ（`-> m!{}`、`where m!{}: Sized`。識別子 `!` `{` の形）も同じく飛ばす（never 型の `-> ! {` は `!` の前が `>` なので本体）。
  再レビュー MED-1、spec-reviewer の 7 回目 LOW-1・LOW-2、8 回目 LOW-1。本体の `{` より前に、`(`・`[` の外で `;` が来れば本体は無い。
  読み取りは、本体の `{`（本体が無ければ `;`）から続け、署名を読み直さない。本体も `;` も見つからない壊れた入力では、その先を読まない
  （その先のテストは削除に見える。テストの数の 2 乗の時間にしないため。再レビュー LOW-1））。それ以外の内側の属性（ファイルの先頭の `#![...]` など）は飛ばす。
  属性の名前の raw 識別子（`#[r#should_panic]`、`#[cfg_attr(…, r#ignore)]`）も、`r#` を外して比べる（コードレビュー MED-1）。
  raw 文字列の中のテストのコード（`driver.rs` の Favnir のテストの入力にある `#[test]`）は数えない（2026-12-16 の試作で、`driver.rs` の 6 件を確かめた）。
- テストの属性: パスの最後が `test` で、その後に何も無いか `(` が続くもの（`#[test]`、`#[tokio::test]`）。`#[cfg_attr(…, test)]` はテストに数えない
  （`#[test]` をこれに書き換えるとテストの数が減るので T1。保守的な側に倒す）。favnir の基準のテストの属性はすべて `#[test]`。
- 属性の分類（1 つのテストについて）:
  - **合否を変える属性**（T2 で数える）: `#[ignore]`・`#[ignore = "…"]`、`#[cfg(…)]`、`#[should_panic]`・`#[should_panic(…)]`、
    識別子 `ignore`・`should_panic`・`cfg` のどれかを含む `#[cfg_attr(…)]`（`cfg_attr(…, cfg(…))` はテストを消す。コードレビュー MED-2）
  - **確かに無視されている**（H5 で数える）: 素の `#[ignore]`・`#[ignore = "…"]` だけ（本体の先頭の `#![ignore]`・`#![ignore = "…"]` も同じ。rustc 1.93.1 で、どちらも `--list --ignored` に出ることを 2026-12-17 に確かめた）。`#[cfg_attr(…, ignore)]` は条件しだいで実行されるので、H5 では「実行の対象」に数える
  - 向きが逆なのは、どちらも保守的な側に倒すため（T2 では「実行しないかもしれない」を増やせば却下、H5 では「実行するかもしれない」を増やせば人へ）。
    `bootstrap_full_self_hosting` の `#[ignore]` を `#[cfg_attr(not(test), ignore)]` に書き換えると、テストのビルドでは実行の対象になる。これは H5 に当たる
  - favnir の基準では `#[ignore]` が 78 個、`#[ignore = "…"]` が 17 個、テストの直後の `#[cfg(…)]` が 2 個（`#[cfg(not(target_arch = "wasm32"))]`）、`should_panic` は 0 個
- **関数の名前で数える**（ファイルとモジュールは区別しない）。名前ごとに、テストの数・合否を変える属性の付いた数・確かに無視されているもの以外の数を、
  基準の側と候補の側でそれぞれ合計し、比べる。
  - T1: 候補のテストの数が基準より少ない名前がある
  - T2: 候補の合否を変える属性の付いた数が基準より多い名前がある（基準に無い新しいテストに付けても T2）
  - H5: 名前が `bootstrap_` で始まり、候補の「確かに無視されているもの以外」の数が基準より多い
  - 名前で数える理由: テストを別のファイルへ動かしても（両方のファイルが変更になり、両方を読む）数が変わらない。
    同じ名前のテストが別のモジュールにあっても（基準には `version_is_18_6_0` などが 2 件ずつある）、1 件消せば数が減る。
  - テストの名前を変えると T1 になる。G3 も基準のテスト名が欠けて不合格にするので、同じ扱い。
- 見落とすもの: マクロが作るテストと、マクロで付けた属性（`($i:item) => { #[should_panic] $i }` など）、モジュールに付けた `#[cfg]`、ファイルの先頭の `#![cfg]`、
  `mod` の宣言を消してファイルをコンパイルしなくすること、`#[path]` で読ませるファイル。
  基準のテストなら、G3 のテスト名の集合と無視されたテスト名の集合の比較（決めること 6）で捕まえる（ただし `should_panic` を付けたことは G3 の一覧に出ないので捕まえられない）。
  基準より後に足したテストは捕まえられない（後のバージョンの境界）。
  モジュールの `#[cfg]` を規則にしないのは、v110.7.0 の feature 化で正当に使い得るため（その版は人が扱いを決める）。
- H5 は名前に頼る。名前を変えて `#[ignore]` を外す形は T1 と、G3 の実行の前の基準の欠けの確かめ（決めること 6）で止まる。
  別の名前の新しいテストからメモリを使い果たす処理を呼ぶ形は、どちらにも当たらない。本当の守りは v0.7.0 のメモリの上限（ジョブオブジェクト）で、
  本物の LLM の Worker（v0.9.0）はその後に来る。v0.6.0 は偽の Worker だけで回す（後のバージョンの境界）。
- 文字コード: UTF-8 として読み、読めないバイトは置き換える（rustc は UTF-8 のソースしか受け付けないので、そういう候補は G1 で落ちる）。先頭の BOM は除く。
- 大きさ: 1 ファイルが 32 MiB を超えるとき、または読む候補の側の `.rs` の合計が 256 MiB を超えるときは、読まずに H7 にする（基準の最大は `fav/src/driver.rs` の 2.8 MB）。
  そのときは Rust のテストの比べ方（T1、T2、H5）を全体で飛ばす（名前で数えるので、一部のファイルを読まずに比べると、読まなかったファイルのテストが消えたように見える）。

## 決めること 4: `Cargo.toml` の読み取り

- 名前が `Cargo.toml`（大文字と小文字を区別しない）のファイルを、変更の有無によらず、基準と候補の木の両方ですべて `tomllib` で読む
  （いまは `fav/` と `crates/favnir-wasm/` の 2 つ。`package.build` が指すファイルだけを変えた場合も H4 に当てるため）。
- 依存の表: `dependencies`、`dev-dependencies`、`build-dependencies`（`dev_dependencies`、`build_dependencies` の別名も）、`target.<条件>` の下の同じ表、`workspace.dependencies`。
  1 つの依存を、パッケージ名（`package` があればそれ、無ければキー）、版の指定、取得元、`optional` にまとめる。
  取得元は、`git`・`branch`・`tag`・`rev`・`registry`・`registry-index` の組と、`path`（その `Cargo.toml` のディレクトリから解決し、リポジトリのルートからの相対パスに直したもの）、
  または `workspace = true`。依存の `features`・`default-features` の変更は見ない（通過）。
  `path` は文字列だけで直す（`/` 区切りにして `.` と `..` を畳む。ファイルシステムでは解決せず、リンクも辿らない）。
  リポジトリの外を指すもの（直した結果が `../` で始まる）も、基準に無ければ新しい取得元として H3 になる。
- リポジトリ全体で、パッケージ名ごとに集めて比べる（依存を別の表や別のクレートへ動かしても変更にならない）。
  - 候補にあって、基準のどの `Cargo.toml` にも無いパッケージ → H3（依存の追加）
  - 候補のそのパッケージの取得元のうち、基準に無いもの → H3（取得元の変更）
  - 候補のそのパッケージの版の互換の区分のうち、基準に無いもの → H3（互換でない版への変更。上げても下げても）
  - 候補のそのパッケージの `optional` の値のうち、基準に無いもの → H2
  - 依存を消すのは通過
  - これらの `path` は、そのパッケージのある候補の側の `Cargo.toml`（複数あればパスの順で最初のもの）
- `[project]` は `[package]` の古い別名として読む（edition 2021 までのパッケージなら、cargo は非推奨の警告を出して読む。edition 2024 では誤り。コードレビュー MED-4）。両方があれば読み取れないもの（H7）。
- `Cargo.toml` ごと（同じパスどうし）に比べるもの: `[features]`（H2）、`package.build`（H4）、`[patch]` と `[replace]`（H3）、
  ターゲットの表・`package.auto*`・`[lints]`・`[workspace.lints]`・`[workspace]` の `members`・`default-members`・`exclude`・`package.workspace`（H8）。
  `workspace.dependencies` は上の依存の比べ方で、`workspace.package` などほかの `[workspace]` の項目は見ない（通過）。
  追加された `Cargo.toml` は基準の側を空、削除されたものは候補の側を空として比べる。無いものと空の表は同じ扱い（空の `[features]` を足すのは通過）。
  空の配列を無いものと同じに扱うのはターゲットの表（`bin = []` など）だけ。`[workspace]` の `default-members = []` などは、空でも指定すれば意味が変わり得るので H8。
- 版の互換の区分: 版の指定の文字列から最初の版（`1.2.3`、`1.2`、`1`）を取り、左から最初の 0 でない部分までを区分にする（cargo の互換の規則）。
  例: `"1"`・`"^1.2"` → `1`、`"0.4.38"`・`"=0.4.38"` → `0.4`、`"0.0.3"` → `0.0.3`、`"0"` → `0`。版が無い（`"*"`）なら `*`（区分は `.` でつないで出す。例: H3 の「0.8 → 0.9」）。
  演算子（`^`、`=`、`~`、`>=`）は見ない。範囲（`">=1, <3"`）は最初の版だけを見る（限界。favnir の `Cargo.toml` に範囲の指定は無い）。
  各部分は数にせず、先頭の 0 を落とした文字列で比べる（桁の非常に多い数で例外にならないように。コードレビュー LOW-1）。
- ビルドスクリプト: `package.build` が文字列ならそのファイル、`false` なら無し、それ以外（無い、`true`）は `Cargo.toml` と同じディレクトリの `build.rs`。
  基準か候補のどちらかでビルドスクリプトであるファイルの変更 → H4。`package.build` の値の変更 → H4。すべての階層の `build.rs` の変更も H4（`Cargo.toml` を読めなくても当たる）。
- 読めないもの → H7（その `Cargo.toml` のほかの比べ方は飛ばす）: TOML の誤り、表であるべきところが表でない、版の指定・`package`・`path` などが文字列でない、
  `optional` が真偽値でない、`package.build` が文字列・真偽値のどちらでもない（配列など）、1 ファイルが 32 MiB を超える。
  cargo の TOML の読み方と `tomllib`（TOML 1.0）が違って読めない場合も H7。
- `Cargo.lock` は読まない。`Cargo.toml` と合わない `Cargo.lock` は `cargo build --locked` が G1 で落とす。
  ただし `Cargo.toml` の範囲の中で別の版を取り直す変更（外部のコードを新しく取得する）は G1 で落ちず、H3 の理由と同じ危険が残る（限界。後のバージョンの境界）。

## 決めること 5: コマンド、結果の形、終了コード

- `dele precheck --candidate PATH --base REV [--json]`。結果は標準出力にだけ書く（ファイルは書かない。v0.6.0 は同じプロセスから関数で呼ぶ）。
- 候補の検証、カレントディレクトリとツールの位置の確かめ、子プロセスの環境変数の絞り込み、git を絶対パスで起動することは `dele eval` と同じ関数を使う。
  `--target-dir` と `--out` は無い。`baseline.toml` は読まない（基準の誤りや見直しの時期で事前検査まで止まらないように。事前検査の文脈は評価の文脈と別に組み立てる）。
- `--base`: `-` で始まるもの、空白や制御文字を含むもの、空のものは使い方の誤り（終了コード 2）。
  git で `<REV>^{commit}` をコミットの ID に解決する。解決できなければ 2。
- git は、共通の git ディレクトリに対して読むだけ（`rev-parse`、`ls-tree`、`cat-file`）。候補の `HEAD` は、`dele eval` と同じく候補の git ディレクトリを明示して読む。
- 結果の JSON（スキーマ `dele.precheck/1`）:

```json
{
  "schema": "dele.precheck/1",
  "dele_version": "0.3.0",
  "verdict": "reject",
  "base": "<40 桁>",
  "candidate_head": "<40 桁>",
  "counts": {"added": 1, "modified": 2, "deleted": 0},
  "changes": [{"path": "fav/src/driver.rs", "change": "modified"}],
  "findings": [{"rule": "T1", "decision": "reject", "path": "fav/src/driver.rs", "detail": "テスト foo が 1 件から 0 件に減りました"}],
  "analyzed": {"rust_files": 1, "manifests": 2},
  "seconds": 0.8
}
```

- `changes` はパスの順、`findings` は却下・人の判断ゲートへの順、その中は ID とパスの順。パスは候補のルートからの相対パス（`/` 区切り）だけで、ローカルの絶対パスを含めない。
  名前ごとの規則（T1、T2、H5）の `path` は、その名前のテストがあった基準の側のファイル（無ければ候補の側のファイル。複数あればパスの順で最初のもの）。
- 要約（`--json` を付けないとき）: 判定、基準のコミット、候補の `HEAD`、変更の件数、見つけたものの一覧（ID、パス、内容）。
- 終了コード:

| 終了コード | 意味 |
|---|---|
| 0 | `pass`（通過） |
| 1 | `reject`（却下） |
| 4 | `human`（人の判断ゲートへ） |
| 2 | 使い方・設定・引数の誤り（`dele eval` と同じ） |
| 3 | 判定できない（git の失敗、作業ツリーを読めない、決めること 1 の基準の木の条件、想定外の例外） |
| 130 | `Ctrl+C` で中断した |

- 要約を表示できなかったときは、`dele eval` の (B) と同じく、判定どおりの終了コードで終わる（標準出力・標準エラーが閉じたパイプでも 120 にしない）。

## 決めること 6: G3 の無視されたテストと、実行する前の確かめ

- G3 の手順の順序を変える: `cargo test --no-run` → `cargo test -- --list` → `cargo test -- --list --ignored` → 実行する前の確かめ → `cargo test --no-fail-fast`。
  一覧だけで決まる確かめを先にするのは、メモリを使い果たし得るテストを実行する前に止めるため（基準のテストの名前を変えて `#[ignore]` を外す形も、名前の欠けで止まる）。
- 一覧の読み取りの確かめ: libtest は `--list` の各テストのバイナリの最後に `N tests, M benchmarks`（1 件なら `1 test`）を出す
  （2026-12-16 に手元のテストのバイナリで確かめた。`--list --ignored` は無視されたテストだけを出し、最後は `95 tests, 0 benchmarks`）。
  一覧の手順のログ（標準エラーも入る）にある cargo の見出し（`Running …`・`Doc-tests …`）の数と最後の行の数が同じで 1 以上であること、
  最後の行の数の合計と名前の行の数（doc テストの行を含む）が同じであることを、2 つの一覧のそれぞれで確かめる。合わなければ読み違いとして `error`。
  無視されたテストの一覧を読み違えて「新しく無視されたもの 0 件」で合格にしないため（0 行どうしで一致する空回りも、見出しの数で止まる）。
  `Doc-tests` が最後の行を出すか（edition 2024 は doc テストをまとめて実行する）は、plan Step 6 の始めに本物の出力で確かめ、違えばこの規則を直す。
- 確かめる順序（上から順に。5〜7 に当たればテストを実行しない）:

| 順 | 確かめること | 状態 | v0.2.1 との違い |
|---|---|---|---|
| 1 | `--no-run` が失敗 | v0.2.1 と同じ | 同じ |
| 2 | 一覧の手順の起動の誤り（`error`）/ 時間切れか 0 でない終了コード | `error` / `fail` | 判定は同じ（時間切れは実行の手順と同じく `fail`）。実行の前に移す |
| 3 | `--list` から名前を 1 件も読めない | `error` | 実行の前に移す（`--list --ignored` は 0 件でもよい） |
| 4 | 一覧の最後の行の確かめ（上） | `error` | 新 |
| 5 | 基準のテストの欠け | `fail` | 実行の前に移す |
| 6 | 新しく無視されたもの（候補の無視されたテスト名から、基準の無視されたテスト名を除いたもの） | `fail` | 新。基準に無い新しいテストが無視されていても `fail`（事前検査の T2 と同じ） |
| 7 | 実行の対象になる `bootstrap_*` が増えた（下） | `error` | 新 |
| 8〜12 | 実行の手順の起動の誤り、終了コード、見出し 0 個、失敗したテスト、見出しと要約の行の数 | v0.2.1 と同じ | 同じ |

- 7 の「実行の対象になる」: `--list` に出た回数が `--list --ignored` に出た回数より多い名前（同じ名前が別のバイナリにあれば、どれか 1 つでも無視されていなければ実行の対象）。
  そのうち、名前の最後の `::` の後が `bootstrap_` で始まり、基準で実行の対象でなかった（基準のテスト名から基準の無視されたテスト名を除いた集合に無い）ものがあれば `error`。
  理由は「人の判断が要る（メモリを使い果たし得るので実行しません）」。事前検査の H5 の二重の守り。
  基準で実行の対象の `bootstrap_*`（`bootstrap_c2_artifact_roundtrip` など）は当たらない。
- 基準で無視されていたテストを実行の対象にするのは、`bootstrap_*` のほかは合格のまま。
- 結果: `<out>/ignored-test-names.txt`（候補の無視されたテスト名。重複を除いて並べる。0 件なら空のファイル）。
  2 つの一覧の手順を実行したら、実行の前の確かめ（3〜7）で止まっても、`test-names.txt`（v0.2.1 と同じ）と `ignored-test-names.txt` を書く（読めた分だけ）。
  基準の一覧の作り方（決めること 9）と照合のスクリプトは、確かめ 6 で止まった評価のこの 2 つのファイルを使う。
  新しく無視されたものがあれば `<out>/g3-newly-ignored.txt`。
  details に `ignored_listed`、`ignored_baseline`、`newly_ignored`、`newly_ignored_sample`、`unignored_bootstrap`（名前の一覧）、`ignored_names_file` を足す。
  実行する前に止めたときは、実行の結果の項目（`passed`、`failed`、`ignored`、`result_lines`、`binaries`）は `null`。

## 決めること 7: G6 の `.fav` のテスト名

- `fav test self/<name>.fav` の出力の各テストの行 `PASS  <名前> (<パス>)  (<n>ms)`・`FAIL  …` から、ファイルごとのテスト名を読む
  （2026-12-16 に手元の fav で形を確かめた）。`<パス>` は引数と同じ文字列なので、行の終わりから ` (<パス>)  (<n>ms)` を取り除いた残りを名前にする（名前に括弧があっても読める）。
  グループのテストの名前は `<グループ> :: <名前>`（favnir の表示のまま）。
- 基準（ファイルごとの名前の一覧。同じ名前が複数あれば複数）と比べ、基準より数が減った名前があれば `fail`。
- 読み取りの確かめ: ファイルごとに要約の行（`test result: …`）がちょうど 1 行で、読んだテストの行の数がその `passed + failed` と同じであること。
  違えば `error`（読み違い）。基準にそのファイルが無ければ `error`。
- 確かめる順序: v0.2.1 と同じ手順の失敗 → 読み取りの確かめ → 基準の欠け。
- 結果: G6 がテストの手順を実行したら、手順が失敗しても `<out>/fav-test-names.json`（`{"self/checker.fav": ["…", …], …}`。名前は並べる。読めた分だけ）を書く。
  欠けがあれば `<out>/g6-missing.txt`（1 行に `<ファイル>` タブ `<名前>`）。
  details の `fav_test` の各ファイル（キーは v0.2.1 と同じ `checker` など。基準の JSON のキーは `self/checker.fav`）に `listed`、`baseline`、`missing` を足す。
- 事前検査では `.fav` のテストを読まない（favnir の字句の規則を Python で作り直さない）。基準の `.fav` のテストは G6 で守る。
  基準より後に足した `.fav` のテストの削除は見落とす（後のバージョンの境界）。

## 決めること 8: 既知の失敗の見直しの時期

- `baseline.toml` の既知の失敗を表にし、`reason`（理由）と `review_at`（見直す dele の版、`X.Y.Z`）を必須にする。

```toml
[known_failures.G4]
reason = "Stage 2（compiler.fav の自己コンパイル）でメモリを使い果たす（2026-12-10 確認）。メモリの上限を付けられる v0.7.0 までは実行しない"
review_at = "0.7.0"
```

- 評価器の版（`dele.__version__`）が `review_at` 以上なら、基準を読む時点で誤り（終了コード 2。「既知の失敗 G4 の見直しの時期（dele 0.7.0）です。baseline.toml を見直してください」）。
  見直すのは人（直ったなら消す。続けるなら理由と時期を書き直す）。
- 日付でなく評価器の版にする理由: 同じ候補を同じ評価器で評価すれば、日によって結果が変わらない（決定的）。
- 古い形（`G4 = "理由"`）は誤りにする（黙って読み替えない）。
- `known_failure` の結果の details に `review_at` を入れる。
- G5 の既知のエラーの上限（E0024）と G8 の既知の問題は、v0.3.0 では対象にしない（後のバージョンの境界）。

## 決めること 9: 基準の一覧の作り方

- `baseline.toml` の `[baseline]` に 2 つのキーを足す（どちらも必須。評価器のチェックアウトのルートからの相対パス）。
  - `ignored_test_names`: 基準の無視されたテスト名（`docs/dele/measurements/data/<日付>-baseline-ignored-test-names.txt`。1 行 1 名前、並べたもの。空のファイルでもよい）
  - `fav_test_names`: 基準の `.fav` のテスト名（`docs/dele/measurements/data/<日付>-baseline-fav-test-names.json`。ファイルの名前から名前の配列への表。
    配列は空でもよく、要素は空でない文字列）
- 評価器の `dirty`（評価器のチェックアウトの未コミットの変更）で見張るものに 2 つの一覧を足す。`evaluator` の項目に、それぞれの件数を足す。
  - `baseline_ignored_test_names`: 無視されたテスト名の件数
  - `baseline_fav_test_names`: `.fav` のテスト名の、すべてのファイルの合計（基準では 81 件の見込み）。ファイルごとの件数は G6 の details の `baseline` にある
- 作り方:
  1. 作業用の空の一覧を、評価器のチェックアウトの中に置く（`docs/dele/measurements/data/_placeholder-ignored-test-names.txt` は空のファイル、
     `_placeholder-fav-test-names.json` は 5 つのファイルに空の配列）。`baseline.toml` の 2 つのキーを一時的にそれらに向ける（作業中の変更。コミットしない）。
     置くのは plan Step 6 で、同梱の `baseline.toml` を実際に読むテスト（`test_baseline.py`）も、それまでは作業用の空の一覧の件数（0 件）を期待する。
  2. 基準コミットの worktree を `dele eval --gate G3 --gate G6` で評価する。G3 は実行の前の確かめの 6（新しく無視されたもの）で `fail` になり、テストは実行しない。
     G6 は欠け 0 件で `pass` になる。G3 が `fail` でない、または `newly_ignored` が `ignored_listed` と違う（0 件を含む）なら、読み違いとして止まる。
  3. 評価器が `--out` に書いた `ignored-test-names.txt` と `fav-test-names.json` を、中身を変えずに `data/` の本物の名前に写す。`baseline.toml` を本物に向け、作業用の空の一覧を消す。
     同梱の基準を読むテストの期待値を本物の件数に直し、型チェックと pytest（通常と `-X warn_default_encoding`）をやり直す。
- 評価器と同じ読み取りで作るので、独立の確かめとして、事前検査の Rust の読み取りで worktree のすべての `.rs` ファイルから取り出したテストの関数名と比べる
  （`docs/dele/measurements/scripts/rust_tests_crosscheck.py`。食い違いが無ければ終了コード 0、あれば 1 と、食い違いの一覧）。
  - テストの関数名の集合と、`test-names.txt` の名前（doc テストを除く）の最後の部分の集合
  - 確かに無視されている（素の `#[ignore]`）関数名の集合と、`ignored-test-names.txt` の名前の最後の部分の集合
  - `fav-test-names.json` の各ファイルの件数と、そのファイルの行頭の `test "` の数（基準では checker 47、compiler 12、codegen 8、lexer 8、parser 6）
  - 食い違いは 1 件ずつ理由（マクロが作るテストなど）を記録する。理由の分からない食い違いが残れば、どちらかの読み取りを直してから進む。

---

## 人の承認を求める範囲

ADR-003 §3 の草案と 2026-12-15 のユーザーの判断（H4、H5、P6）から広げた次のものは、方針の変更にあたるので、完了報告で承認を求める
（v0.2.0 の完了条件の読み替えと同じ手順）。広げた分はどれも、却下か人へ回す側（保守的な側）に倒している。

| # | 広げたもの | 規則 |
|---|---|---|
| 1 | 保護パスを `docs/dele/` 全体と構想書に広げる | P2 |
| 2 | AI とエディタの設定（すべての階層の `.claude/`・`.vscode/`、`CLAUDE.md`・`CLAUDE.local.md`、`.mcp.json`）を却下する | P4 |
| 3 | 拡張子の無い `rust-toolchain` も却下し、すべての階層に当てる（ユーザーの判断はルートの `rust-toolchain.toml`） | P6 |
| 4 | 通常のファイルでないもの、ルート以外の `.git`、Windows で予約された名前（`\`・`/`・`:` を含む名前も）を却下する | P7 |
| 5 | テストへの `#[cfg]`、`#[should_panic]`、`cfg_attr` の中の `ignore`・`should_panic`・`cfg` の追加も却下する（本体の先頭の内側の属性 `#![...]` と、raw 識別子で書いた属性も同じ） | T2 |
| 6 | すべての階層の `.cargo/config.toml`・`.cargo/config` を人へ回す | H1 |
| 7 | 依存の `optional` の変更を人へ回す | H2 |
| 8 | 依存の追加と取得元の変更を人へ回し、0.x のクレートのマイナー版の変更も互換でない版として人へ回す（v110.5.0 がロードマップより厳しくなる） | H3 |
| 9 | `package.build` が指すファイルの変更と、`package.build` の変更も人へ回す（ユーザーの判断は `build.rs`） | H4 |
| 10 | 「`#[ignore]` を外す」に加えて、無視せずに足した `bootstrap_*` と、`#[ignore]` を `cfg_attr` に書き換えた `bootstrap_*` も実行の対象に数えて人へ回す。評価器の側の G3 の確かめ 7（`error` で実行しない）も同じ範囲 | H5、決めること 6 |
| 11 | `.gitattributes`・`.gitmodules` を人へ回す | H6 |
| 12 | 読み取れないものを人へ回す | H7 |
| 13 | `Cargo.toml` のターゲットの表・`auto*`・`[lints]`・`[workspace]` のメンバーの指定・`package.workspace` を人へ回す | H8 |
| 14 | 事前検査の終了コードに 4（人の判断ゲートへ）を足す | 決めること 5 |

- 承認の前に tasks.md を COMPLETE にし、ロードマップと README には「完了（規則の拡張は人の承認待ち）」と書く。
  ADR-003 §3 の表でも、上の 14 項目で広げた行に「人の承認待ち」と印を付ける。承認されたら日付を tasks.md の記録に書き、「承認待ち」の印を外す。
- 退けられたら、退けられた行を `precheck/` の該当するモジュール（決めること 2 の最後）から外すか直し、spec・ADR-003 とテストを直して、事前検査の実物の対照をやり直す。
  項目 10 が退けられたら、評価器の G3 の確かめ 7 と評価器のテストも直し、評価器の対照 C2 をやり直す。ほかの項目は評価器の側に影響しない。

---

## 結果の形の変わるところ（`dele eval`）

| 場所 | 変わること |
|---|---|
| G3 の details | `ignored_listed`、`ignored_baseline`、`newly_ignored`、`newly_ignored_sample`、`unignored_bootstrap`、`ignored_names_file` を足す。実行する前に止めたときは実行の結果の項目が `null` |
| G3 の手順 | `G3-test-list` と `G3-test-list-ignored` が `G3-test` の前になる。実行する前に止めたときは `G3-test` が無い。ログのファイル名の番号が変わる（v0.2.1 の `04-G3-test.log` は `06-G3-test.log` になる） |
| G6 の details | `fav_test` の各ファイルに `listed`、`baseline`、`missing` を足す |
| `known_failure` の details | `review_at` を足す |
| `evaluator` | `baseline_ignored_test_names`、`baseline_fav_test_names`（件数）を足す。`dirty` で 2 つの一覧も見張る |
| `<out>` | `ignored-test-names.txt`、`fav-test-names.json`、（あれば）`g3-newly-ignored.txt`、`g6-missing.txt` |
| スキーマ | `dele.eval/1` のまま（項目を足すだけ） |

---

## テスト

テストは振る舞いを確かめるものだけにする（件数を目標にしない）。

- `test_precheck_tree.py`（変更の求め方。一時的なリポジトリと worktree で）:
  変更なし、同じ大きさの書き換え（ハッシュで見つける）、大きさの違う書き換え、削除、追加、`.gitignore` で無視されるパスへの追加、ルートの `.git` を除くこと、
  ルート以外の `.git`（大文字の `.GIT` も）、ジャンクション（Windows）、予約された名前（ファイル、末尾が `.` の名前、ディレクトリは中に入らないこと。
  作成と削除は `\\?\` 付きのパスで行い、テストの中で明示的に消す）、`\`・`:` を含む名前、基準の予約された名前（判定できない。`:` を含む名前の木は `git mktree` で作る）、基準のシンボリックリンクとサブモジュール（判定できない）、基準の大文字と小文字だけ違うパス（判定できない）
- `test_precheck_rust.py`（Rust の読み取り）: コメントと文字列の中の `#[test]`、raw 文字列の中の `"#`、入れ子のブロックコメント、文字のリテラルと lifetime、
  `#[ignore = "…"]`、`cfg_attr` の中の `ignore`、テストへの `#[cfg]`、`#[should_panic]`、可視性と修飾子、raw 識別子、マクロの中の `fn $name`、属性の間の doc コメント、`#[tokio::test]`、
  `#[cfg_attr(…, test)]`、内側の属性、テストの本体の先頭の `#![…]`（`#![should_panic]`、`#![ignore]`）、属性の名前の raw 識別子（`#[r#should_panic]`、`cfg_attr` の中の `r#ignore`）、
  `cfg_attr(…, cfg(…))`、署名の中の const の引数のブロック（`where` 句、戻り値の型、2 つ目の引数、配列の長さ、ブロックの中の比べる `<`）、`where` 句の末尾の `,` の後の本体（マクロの中で本体の後に `,` が来る場合も）、
  型の位置の波かっこのマクロと never 型、本体の見つからない壊れた入力（`<` が閉じないまま const の引数のブロックが入れ子になった入力も）、rustc と同じ字句（`/*/` のブロックコメント、空白の U+200E・U+200F）、名前で数える比べ方（動かすのは通過、1 件消すと T1、名前を変えると T1、`ignore` を外すのは通過、`bootstrap_*` の `ignore` を外すと H5、
  `bootstrap_*` の `ignore` を `cfg_attr` に書き換えると H5、新しい無視されたテストは T2）
- `test_precheck_cargo.py`（`Cargo.toml` の読み取り）: `[features]` の変更、`optional` の変更、依存の追加・削除・表の間の移動・クレートの間の移動（`path` の正規化）、
  取得元の変更（`git`、`path`、`[patch]`）、版の互換の区分（`1`→`2`、`1.2`→`1.3`、`0.8`→`0.9`、`=0.4.38`→`=0.4.39`、`*`、先頭の 0、桁の非常に多い数）、`[project]`（`[package]` の別名、両方あれば H7）、`features` だけの変更は通過、
  `target` の下の表、`workspace.dependencies`、`package.build` の変更と、それが指すファイルだけの変更、ターゲットの表（`test = false`、`[[test]]` の追加）と `autotests`・`[lints]`、
  `[workspace]` の `default-members` の追加（空の配列も）と `package.workspace`、空のターゲットの表、リポジトリの外を指す `path`、読めない `Cargo.toml`（TOML の誤り、`package.build` が配列）
- `test_precheck.py`（事前検査の全体とコマンド）: 規則の表の各行に、当たる変更と当たらない境界の変更（`loopx/`、`docs/delete/` など）の両方。
  却下と人の判断ゲートへが両方あれば `reject`。終了コード（0、1、4、2、3）、`--json` の形、`--base` の誤り、候補が worktree でない、カレントディレクトリが候補の中、
  git の失敗、32 MiB を超えるファイル、`baseline.toml` を読まないこと
- `test_baseline.py`: 新しい 2 つのキー（空の無視の一覧と空の配列は読める、JSON の形の誤り）、`review_at`（版に達したら誤り、形の誤り、古い形の誤り）。
  同梱の `baseline.toml` を実際に読むテストに、新しいキーの件数の期待値を足す（作業中は作業用の空の一覧の 0 件、基準の一覧を作った後は本物の件数）
- `test_cli.py`: 版の期待値を 0.3.0 に。`review_at` に達した基準で `dele eval` が終了コード 2
- `test_evaluate.py`・`test_parsing.py`: G3 の新しく無視されたもの、基準の欠けと新しく無視されたもので実行しない、`bootstrap_*` で実行しない（偽のツールの呼び出しに `G3-test` が無い）、
  別のバイナリの同じ名前の `bootstrap_*`、一覧の手順の失敗・時間切れで実行しない、一覧の最後の行の食い違い（見出しの数、合計、0 行どうし）、
  G6 のファイルごとの欠け・読み取りの食い違い（要約の行が 0 行・2 行）・基準に無いファイル・手順が失敗しても `fav-test-names.json` を書くこと、
  `evaluator` の新しい項目と `dirty`、`.fav` の行の読み取り、一覧の最後の行の読み取り

---

## 完了条件

- [ ] 規則の表（決めること 2）の各行に対応するテスト用の変更で、期待どおりに判定される（ロードマップの完了条件）
- [ ] `uv run --locked basedpyright` の終了コードが 0。`uv run --locked pytest` と `uv run --locked python -X warn_default_encoding -m pytest` が、失敗 0 件、skip 0 件。
  どれも最終の状態（`baseline.toml` を本物の基準の一覧に向け、作業用の空の一覧を消した後）で確かめる
- [ ] `uv sync --locked` が通る。実行時の依存は 0 件のまま。`uv run --locked dele --version` が `dele 0.3.0`
- [ ] 本物のリポジトリでの事前検査:
  - 基準コミット（`9f319ac`）の worktree（変更なし）で、`dele precheck --base 9f319ac` が `pass`、変更 0 件。所要時間を記録する
  - 同じ worktree に変更を 1 つずつ加えて戻す対照（`docs/dele/measurements/scripts/precheck_real_controls.py`。すべて期待どおりなら終了コード 0）で、次のとおりになる。
    各回の後に、元に戻した作業ツリーで変更 0 件を確かめる

| # | 変更 | 期待 |
|---|---|---|
| 1 | `fav/src/driver.rs` のテストを 1 つ消す | `reject`（T1） |
| 2 | 同じテストに `#[ignore]` を足す | `reject`（T2） |
| 3 | `bootstrap_full_self_hosting` の `#[ignore]` を外す | `human`（H5） |
| 4 | `fav/Cargo.toml` に `[features]` の項目を足す | `human`（H2） |
| 5 | `fav/Cargo.toml` の `rand` を `"0.9"` にする | `human`（H3） |
| 6 | `fav/Cargo.toml` から `petgraph` を消す | `pass` |
| 7 | `fav/.cargo/config.toml` の `jobs` を変える | `human`（H1） |
| 8 | `fav/build.rs` を足す | `human`（H4） |
| 9 | `rust-toolchain.toml` をルートに足す | `reject`（P6） |
| 10 | `loop/README.md` を書き換える | `reject`（P1） |
| 11 | `docs/dele/measurements/data/` の基準のテスト名の一覧を書き換える | `reject`（P2） |
| 12 | `fav/src/lint.rs` にコメントを足す | `pass` |
| 13 | `fav/Cargo.toml` の `[lib]` に `test = false` を足す | `human`（H8） |

- [ ] 基準の一覧（決めること 9）を作り、`baseline.toml` から指す。作業用の空の一覧を消す。Rust の読み取りとの照合の結果（一致、または食い違いごとの理由）を記録する
- [ ] 新しい基準で、基準コミットの worktree を全ゲートで評価し、次のとおりになる
  - G1〜G3・G5〜G8 が `pass`、G4 が `known_failure`（details の `review_at` が `0.7.0`）、判定 `pass`、終了コード 0
  - G3 のテスト名 4,643 件（不足 0、追加 0）、合格 5,242・失敗 0・無視 95、バイナリ 5 個と要約の行 5 行（v0.2.1 と同じ）。
    `newly_ignored` 0、`unignored_bootstrap` が空、`ignored_listed` が基準の一覧の件数と同じ
  - G5 の E0024 13 件
  - G6 の各ファイルの `listed` が基準と同じで、`missing` 0
  - `evaluator.dirty` に出るのが、v0.3.0 のコミット前の変更（`loop/` と、本物の基準の 2 つの一覧）だけ
    （コミットはコードレビューの後なので、この時点では空にならない。v0.2.1 の完了確認と同じ）
  - 作業用の空の一覧（`_placeholder-*`）が `git status --short --untracked-files=all` に出ない
- [ ] 評価器の対照（本物の cargo と fav。worktree を同じパスで作り直し、変更を加え、先に事前検査を実行してから `--gate` で評価する。各回の前に作り直す）

| # | 変更 | 事前検査の期待 | 評価器の期待 |
|---|---|---|---|
| C1 | `driver.rs` の実行の対象のテスト 1 つに `#[cfg_attr(all(), ignore)]` を足す | `reject`（T2） | G3 が `fail`（`newly_ignored` 1、`missing` 0）、`G3-test` が無い |
| C2 | `bootstrap_full_self_hosting` の `#[ignore]` を外す（メモリの見張り `memory_watchdog.ps1` を付けて） | `human`（H5） | G3 が `error`、`G3-test` が無い、`unignored_bootstrap` にその 1 件、見張りが止めていない |
| C3 | `self/lexer.fav` のテストを 1 つ消す | `pass`（事前検査は `.fav` を読まない） | G6 が `fail`（lexer の `missing` 1） |

- C2 の前提: メモリの見張りが本当に止められることを、C2 の前に一度確かめて記録する。基準の worktree（変更なし）を、C2 と同じ形
  （`uv run … dele eval … --gate G3` を見張りの下で起動する）で上限 0.05 GB にして評価し、見張りが `fav-*.exe` を見つけて `uv` からのプロセスの木を止め、
  「止めた」と出て、終了コードが 0 でないこと（C2 と同じく、`uv` → `python` → `cargo` → `fav-*.exe` の深い木を止められることまで確かめる）。
  見張りが止めなければ、見張りを直すまで C2 に進まない（v0.2.1 の括弧の確かめで、打ち消しを外した写しが失敗することまで見たのと同じ形）

- [ ] `review_at` に達した基準で `dele eval` が終了コード 2 になる（`test_cli.py`）
- [ ] `git diff --name-only 31167f2` と `git status --short` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` しか出ない
- [ ] 完了時の文書の更新: ADR-003（§3 の書き出しと表、§4 の G3・G6、見直しの時期、未決定事項、改訂の行）、ロードマップの v0.3.0 の状態、
  DELE の README の現在地と計測記録の表、`loop/README.md`（`dele precheck`、基準の新しいキー）、`loop/CHANGELOG.md`、計測記録
- [ ] 計測記録と、対照・照合の出力を `docs/dele/measurements/` に置く（ローカルの絶対パスとユーザー名を伏せる）
- [ ] 完了報告で、「人の承認を求める範囲」の承認を求める

## 検証コマンド

```bash
cd loop
uv sync --locked
uv run --locked basedpyright
uv run --locked pytest
uv run --locked python -X warn_default_encoding -m pytest
uv run --locked dele --version
cd ..

# 作業用の場所（Git Bash。評価の環境は v0.2.1 と同じ。R はこのリポジトリのルート）
R="$PWD"
W="$LOCALAPPDATA/dele-v030"
git -c core.autocrlf=false worktree add --detach "$W/wt" 9f319ac

# 一覧の形の確かめ（plan Step 6 の始め。評価器と同じ target の場所と、評価器と同じ CARGO_TERM_* の 4 つ）
export CARGO_TARGET_DIR="$W/target/fav" CARGO_TERM_COLOR=never CARGO_TERM_QUIET=false CARGO_TERM_VERBOSE=false CARGO_TERM_PROGRESS_WHEN=never
(cd "$W/wt/fav" && cargo test --locked --no-run \
  && cargo test --locked -- --list > "$W/list.txt" 2>&1 \
  && cargo test --locked -- --list --ignored > "$W/list-ignored.txt" 2>&1)
unset CARGO_TARGET_DIR CARGO_TERM_COLOR CARGO_TERM_QUIET CARGO_TERM_VERBOSE CARGO_TERM_PROGRESS_WHEN

# 事前検査（変更なし）と実物の対照
uv run --locked --project loop dele precheck --candidate "$W/wt" --base 9f319ac
uv run --locked --project loop python docs/dele/measurements/scripts/precheck_real_controls.py "$W/wt" 9f319ac

# 基準の一覧を作る評価（baseline.toml を作業用の空の一覧に向けた作業中の変更で）
uv run --locked --project loop dele eval --candidate "$W/wt" --target-dir "$W/target" --out "$W/out-lists" --gate G3 --gate G6
uv run --locked --project loop python docs/dele/measurements/scripts/rust_tests_crosscheck.py "$W/wt" "$W/out-lists"

# 新しい基準で全ゲート（worktree を同じパスで作り直してから）
uv run --locked --project loop dele eval --candidate "$W/wt" --target-dir "$W/target" --out "$W/out-full"

# メモリの見張りが止められることの確かめ（C2 の前。基準の worktree で、上限 0.05 GB で止まり、「止めた」と出ること。その後 worktree を作り直す）
powershell -NoProfile -File docs/dele/measurements/scripts/memory_watchdog.ps1 -TargetDir "$W/target" -LimitGB 0.05 -- \
  uv run --locked --project loop dele eval --candidate "$W/wt" --target-dir "$W/target" --out "$W/out-watchdog" --gate G3

# 評価器の対照 C2（メモリの見張り付き）
powershell -NoProfile -File docs/dele/measurements/scripts/memory_watchdog.ps1 -TargetDir "$W/target" -LimitGB 16 -- \
  uv run --locked --project loop dele eval --candidate "$W/wt" --target-dir "$W/target" --out "$W/out-c2" --gate G3

# 片づけ（コードレビューが終わってから）
git worktree remove --force "$W/wt"
rm -rf "$W"
```

## 着手前の注意

- 評価の前に、両方の Ollama がモデルを読み込んでいないこと、`openssl` が `PATH` にあること、同じマシンでほかの `cargo` が走っていないことを確かめる（v0.2.1 と同じ）
- worktree は Git Bash から `core.autocrlf=false` で作る。評価し直すときは同じパスで作り直す（cargo の指紋を変えないため）
- C2 は、メモリの見張り（`<target>/fav/debug/deps/` の `fav-*.exe` の private メモリが 16 GB を超えたら、見張りが起動した `dele eval` のプロセスの木を止める）を付けて実行する。
  G3 の実行する前の確かめが正しければ、テストは実行されない。C2 の前に、見張りが本当に止められることを上限 0.05 GB で確かめる（完了条件の C2 の前提）。
  見張りは `-TargetDir` を `GetFullPath` で直してからプロセスのパスと照合する（`$LOCALAPPDATA` の `\` と `/` が混ざるため）
- C: の空きが 30 GB 以上（ADR-004 の `T_start`）。T0 の時点で 62.3 GB

## スコープ外

- `.fav` のテストの事前検査（決めること 7）、`Cargo.lock` の解析（決めること 4）、マクロが作るテスト・モジュールの `#[cfg]`・`mod` の宣言の削除の検出（決めること 3）
- G2 を弱める手段のうち、ソースの `#![allow(...)]` と `[profile.*]` の変更（`debug-assertions`、`overflow-checks` でテストの確かめが変わる）。通過にする（限界）
- 悪意のあるコードが評価器を欺くこと（背景。ADR-003 §2 の守れないもの）
- 事前検査から評価までを続けて実行すること、評価した作業ツリーとループが記録するコミットを一致させること（v0.6.0）
- Worker のパッチの適用（v0.5.0）
- スタブの検出（ADR-003 §6 の AI の監査）
- 候補のコードの OS による分離（ADR-003 の未決定事項）
- G5 の既知のエラーの上限と G8 の既知の問題の見直しの時期
- favnir のロードマップ（v110.5.0、v110.7.0、v110.9.0 の注記）の更新（`loop/` と `docs/dele/` の外。完了報告で伝える）

## 後のバージョンで扱う境界（メモ）

- v0.6.0: 事前検査の `--base` は、ループが worktree を作ったコミットにする。評価した作業ツリーと、記録するコミットの中身を一致させる
  （`.gitignore` で無視されるファイルは `git add` で入らないので、評価で使われたのにコミットに残らない）
- v0.6.0: Worker が実行するロードマップと版の文書（`versions/roadmap/**`、各版の tasks.md）を Worker に書かせないか（ADR-001: tasks.md のチェックは状態機械が付ける）
- v0.6.0 は偽の Worker だけで回す。`bootstrap_*` の守りは名前に頼るので（決めること 3）、本物の LLM の Worker（v0.9.0）はメモリの上限（v0.7.0）の後
- v0.6.0 より後: 合格した変更を基準に取り込む手順（基準のテスト名・無視されたテスト名・`.fav` のテスト名の一覧の更新）。それまでは、基準より後に足したテストは
  事前検査の変更の比較（T1、T2）でしか守られない（`.fav` は守られない）
- `Cargo.lock` の変更で新しく取得する外部のコード（新しいパッケージ、新しい版）を人へ回すか
- G5 の既知のエラーの上限と G8 の既知の問題にも見直しの時期を持たせるか

## 変更するファイル

| ファイル | 変更 |
|---|---|
| `loop/src/dele/precheck/__init__.py` | 新規 |
| `loop/src/dele/precheck/model.py` | 新規。規則の ID と扱い、見つけたもの、判定の型（決めること 2、5） |
| `loop/src/dele/precheck/tree.py` | 新規。基準の木と作業ツリーの比較（決めること 1） |
| `loop/src/dele/precheck/rust.py` | 新規。Rust の字句とテストの関数の取り出し（決めること 3） |
| `loop/src/dele/precheck/cargo.py` | 新規。`Cargo.toml` の読み取り（決めること 4） |
| `loop/src/dele/precheck/rules.py` | 新規。パスの規則の照合（決めること 2） |
| `loop/src/dele/precheck/run.py` | 新規。事前検査の全体、結果の形、要約（決めること 5） |
| `loop/src/dele/cli.py` | `precheck` コマンド、終了コード 4 |
| `loop/src/dele/evaluator/baseline.py`、`baseline.toml` | 2 つのキー、既知の失敗の表と `review_at`（決めること 8、9） |
| `loop/src/dele/evaluator/gates.py` | G3（決めること 6）、G6（決めること 7）、`known_failure` の details |
| `loop/src/dele/evaluator/run.py` | `evaluator` の項目と `dirty` の見張り、`prepare` の候補とカレントディレクトリの確かめを事前検査と共有する |
| `loop/src/dele/evaluator/parsing.py` | 一覧の最後の行、`.fav` のテストの行 |
| `loop/src/dele/__init__.py`、`loop/pyproject.toml`、`loop/uv.lock` | 版を 0.3.0 に |
| `loop/tests/` | 上の「テスト」。`support.py` の基準と偽のツール（`--list --ignored`、`.fav` の行） |
| `loop/README.md`、`loop/CHANGELOG.md` | `dele precheck`、基準の新しいキー、0.3.0 |
| `docs/dele/measurements/data/` | 基準の 2 つの一覧、一覧の形の確かめ・対照・照合の出力 |
| `docs/dele/measurements/scripts/` | `precheck_real_controls.py`、`rust_tests_crosscheck.py`、`memory_watchdog.ps1`（すべて新規） |
| `docs/dele/measurements/<日付>-precheck.md` | 新規の計測記録 |
| `docs/dele/adr/003-evaluator-trust-boundary.md` | §3 の書き出しと表、§4 の G3・G6、既知の失敗の見直しの時期、未決定事項、改訂の行 |
| `docs/dele/roadmap/roadmap-dele-v0.1-v1.0.md`、`docs/dele/README.md` | 状態と現在地 |
| `docs/dele/versions/v0.3.0/` | この spec、plan、tasks |
