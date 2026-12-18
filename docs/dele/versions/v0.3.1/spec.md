# DELE v0.3.1 — 事前検査の「人の判断ゲートへ」を、自動の通過と却下に分ける

Date: 2026-12-17
Status: 完了（2026-12-18）
基準コミット（実物の対照に使う favnir）: `9f319ac`（v0.3.0 と同じ）

---

## 背景

v0.3.0 の事前検査は、H1〜H8 に当たる変更を「人の判断ゲートへ」（終了コード 4）にした。
favnir の Build Weight の 10 版（v110.1〜v111.0）に当てはめると、v110.4・v110.5・v110.6・v110.7 の 4 版が当たり、しかも Worker が候補を出すたびに止まる。

2026-12-17 のユーザーの判断:

- ループエンジニアリングは、人が介在しなくて済むように、ルールベースか AI エージェントで判断を組み立てるもの。候補ごとに人へ許可を求める設計にしない。
- ブランチを切って作業しているので、評価器が結果で捕まえられるものは**通過**にし、評価を信用できなくするものは**自動で却下**にする（Worker が作り直す）。
- 人が見るのは、ブランチのマージの時のまとめと、ADR-003 §7 の「同じタスクで規定回数を超えて不合格」の時、版ごとの設計判断（v110.7.0 の基準の決め方など）だけ。
- `build.rs` は 2026-12-15 の「人の判断ゲートへ」を改め、通過にする（候補のコードはテストで実行されるので、危険の度合いはテストと同じ）。
- v0.3.0 の「人の承認を求める範囲」のうち、却下を広げた 1〜5（P2、P4、P6、P7、T2）はそのまま残す。6〜14 は本版の規則で置き換える。

## 直すこと

1. 規則の扱いを「却下」と「印（`note`）」の 2 つにする。「人の判断ゲートへ」（`human`）を無くす。
2. H1〜H8 を、自動で却下する R1〜R8 と、通過させて印を付ける N1〜N5 に分ける（決めること 1）。
3. 事前検査の判定を `pass` と `reject` の 2 つにし、終了コード 4 を無くす。結果の JSON のスキーマを `dele.precheck/2` にする（決めること 6）。
4. ADR-003 §7 の人の判断ゲートを、ユーザーの判断に合わせる（決めること 7）。評価器の G3 の確かめ 7 の理由の文から「人の判断が要ります」を外す。
5. 本物の favnir（`9f319ac`）で実物の対照をやり直す（v0.3.0 の 13 件の期待を新しい規則に合わせ、15 件を足す。24〜26 は spec-reviewer 4 回目、27 は 5 回目、28 はコードレビューの指摘から）。
6. 完了時の文書を直す（§文書の更新）。

評価器（`dele eval`）は、G3 の確かめ 7 の理由の文のほかは変えない。確かめ 7（実行の対象になる `bootstrap_*` があれば `error` にして実行しない）は、
事前検査をすり抜けた場合（マクロやモジュールの `cfg` で実行の対象を増やすなど）の守りとして残す。

---

## 決めること 1: 規則の表

P1〜P7、T1、T2 は v0.3.0 と同じ（却下）。H1〜H8 を次のとおり分け、R8 を足す。

| ID | 対象 | 扱い | 理由 | v0.3.0 |
|---|---|---|---|---|
| R1 | cargo の設定ファイル（すべての階層の `.cargo/config.toml`・`.cargo/config`）の、効く設定の変更のうち N1 に当たらないもの（決めること 2） | 却下 | `target.*.runner`・`build.rustc-wrapper`・`[env]`・`build.rustflags`・`[source]`・`[profile]` などで、テストの結果を偽る、G2 を弱める、取得元を替えることができる | H1 |
| R2 | レジストリの既定（crates.io）から取得する依存を、基準のどの `Cargo.lock` にも crates.io のパッケージとして無い名前で足す（決めること 3） | 却下 | LLM が存在しないクレート名を作ると、同じ名前の悪意あるクレートを取得して、ビルドスクリプトを実行し得る。Build Weight の作業で依存を増やす必要はほぼ無い | H3 |
| R3 | リポジトリの外のコードや取得元: 依存の取得元の `git`・`branch`・`tag`・`rev`・`registry`・`registry-index`、`[patch]`・`[replace]` の変更、リポジトリの外を指すパス（決めること 3・4） | 却下 | 外部のコードの取得と差し替え。評価器や別の場所のファイルを読ませる | H3 |
| R4 | 名前が `bootstrap_` で始まる Rust のテストが、実行の対象として増える | 却下 | 通過させても、評価器の G3 の確かめ 7 が実行せずに `error` にするだけで、候補は先へ進めない（実行すればメモリを使い果たし得る。基準の時点で 1 件 40 GB を超えた）。メモリの上限を付ける v0.7.0 で見直す | H5 |
| R5 | すべての階層の `.gitattributes`・`.gitmodules` | 却下 | git の改行の変換・フィルター・サブモジュールの取得が変わる。パッチで要ることがない | H6 |
| R6 | 候補の側で読み取れない（64 ビットの範囲の外の整数、64 段に達する入れ子を含む）、または cargo の書く形でない `Cargo.lock`（決めること 3・5） | 却下 | 判断できないものは通さない。Worker が作り直せばよい。cargo の書く形でない `Cargo.lock` は、cargo の `--locked` が中身で比べて通す一方、評価器が行で数える指標 `crates` だけを変える（見出しを `[[ package ]]` にすると 0 になる） | H7 |
| R7 | テストや G2 を無力にし得る、または使う `Cargo.lock` を変え得る Cargo の変更: `Cargo.toml` の追加・削除、`[workspace]` の表の追加・削除、`package.workspace`、`.rs` で終わらないターゲットの `path`、`[lints]`・`[workspace.lints]`、ターゲットの `test`・`harness`・`required-features`・`edition`、`package.autolib`〜`autoexamples`、`[workspace]` の `default-members`、`package.rust-version`・`workspace.package.rust-version`、`package.edition`・`workspace.package.edition`、`[profile]` の中の `debug-assertions`・`overflow-checks`（決めること 4） | 却下 | テストをコンパイルしなくして同じ名前の偽のテストを別のターゲットに置く、テストのバイナリを差し替える（`harness = false` なら出力を偽れる）、`cargo test` の対象を別のクレートに替える、`allow` や clippy の MSRV（`clippy.toml` に `msrv` が無ければ `rust-version` を使う）や edition を下げること（lint の既定が弱まる。例: `unsafe_op_in_unsafe_fn` は 2024 で warn、2021 で allow）で G2 を弱める、テストの確かめ（`debug_assert!`、桁あふれの検査）を消す。ルートに workspace を足して fav をメンバーにすると、cargo はルートの `Cargo.lock` を使い、評価器の指標 `crates` が数える `fav/Cargo.lock` は使われなくなる（削れば指標を偽れる）。edition を書かない新しいクレートは edition 2015 になり lint の既定が下がる。Build Weight の作業で要ることがない | H8 |
| R8 | 検査のツールの設定ファイル: すべての階層の `clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt` | 却下 | しきい値や `msrv` を変えて G2（clippy）を弱められる。G6 の `fav lint` はカレントディレクトリ（`fav/`）から上へ `fav.toml` を探して `[lint] allow` を当てるので、ルートに `fav.toml` を足すと lint の警告をすべて消せる（基準のルート・`fav/`・`fav/self/` には無い）。`fav test` は `fav.toml` で読むファイルを決め、`fav fmt` はカレントディレクトリの `.favfmt` を読む。examples の下の `fav.toml` も止まるが、Build Weight の作業で要ることがない（spec-reviewer 5 回目の HIGH-1） | 新規 |
| N1 | cargo の設定ファイルの、`build.jobs` だけの変更（値が決めること 2 の範囲） | 通過（印） | ビルドの並列度。結果を偽れない。v110.4.0 の作業 | H1 |
| N2 | `Cargo.toml` の `[features]`、依存の `optional` | 通過（印） | 既定の構成でテストが欠ければ G3 がテスト名の比較で不合格にする。重さの変化は指標に出る | H2 |
| N3 | 依存の互換の区分の変更、基準の `Cargo.lock` に crates.io のパッケージとしてある名前の依存を crates.io から使い始める、リポジトリの中の `path`・`workspace = true` への取得元の変更、候補の `Cargo.lock` に基準のどの `Cargo.lock` にも無い crates.io のパッケージ名がある、`Cargo.lock` の削除（決めること 3） | 通過（印） | 合否は G1〜G7 が確かめる。基準の `Cargo.lock` にある crates.io のクレートは、既に取得して使っているもの。`Cargo.lock` の新しい名前は、マージされると基準のパッケージ名に入るので、マージの時に人の目に入れる。`Cargo.lock` を消すと、`--locked` を使わないビルド（G7）では cargo が解決し直す（`--locked` で使う lock なら G1〜G3 が落ちる） | H3 |
| N4 | ビルドスクリプト（すべての階層の `build.rs`、`package.build` が指すファイル、`package.build` の変更） | 通過（印） | 候補のコードはテストで実行されるので、危険の度合いはテストと同じ（ビルドスクリプトもテストも、評価器と同じ権限で動く。ADR-003 §2 の「守れないもの」。LLM のコードを評価する前に OS で分離するのはロードマップの v0.9.0 の前提）。`package.build` がリポジトリの外を指せば R3 | H4 |
| N5 | `Cargo.toml` のターゲットの表の R7 以外の項目（`[lib]`・`[[bin]]` の名前やパス、`doctest` など）、`[workspace]` の `members`・`exclude`（表の有無は R7） | 通過（印） | テストが欠ければ G3 が捕まえる。v110.6.0（二重コンパイルの解消）に要る。`doctest = false` は rustdoc の実行を省く正当な短縮で、doctest の名前（`… (line N)`）は `#[test]` の関数では偽れない（偽るには R7 の `harness = false` が要る）。リポジトリの外を指せば R3 | H8 |

- 判定: 却下が 1 件でもあれば `reject`。無ければ `pass`（印があっても）。見つけたものは全部記録する（印も）。
- 印は、マージの時に人が見る（または将来の AI の監査役が見る）ための記録。事前検査の判定には影響しない。
- 1 つの変更が却下と印の両方に当たれば、両方を記録する。
- 規則はコードにする（ID と扱いの表は `precheck/model.py`。v0.3.0 と同じ）。
- 本版でも見ないもの（v0.3.0 の既知の限界のまま。AI の監査役（ADR-003 §6）の候補）: ソースの `#![allow(...)]`・`#[allow(...)]`・`#![clippy::msrv = "…"]`、
  `[profile]` の `debug-assertions`・`overflow-checks` 以外の項目、マクロが作るテストとマクロで付けた属性、
  ソースの `include!`・`include_str!`・`include_bytes!`・`#[path = "…"]` でリポジトリの外のファイルを読むこと（R3 の理由と同じことがソースからできる。ビルドスクリプトと同じく、OS の分離で守る）、
  `#[path]`・`include!` でリポジトリの中の `.rs` でないファイルを Rust のソースとして読むこと（テストの走査（T1・T2・R4）は `.rs` のファイルだけを読む。ターゲットの `path` だけは R7 にする）。
- `Cargo.toml` の追加・削除（新しいクレート、クレートを消す、ルートに workspace を足す）は R7（決めること 4）。
  favnir のロードマップの「やらないこと」にもワークスペース化がある。
  Build Weight の作業（v110.1.0〜v110.9.0）で新しいクレートや workspace は要らない（ロードマップの各版の内容で確かめた）。要る版が出てきたら、着手の前の設計判断で扱う。
- **G1〜G8 で動くツールが、カレントディレクトリとその上から読む設定ファイル**（spec-reviewer 5 回目の提案。抜けを確かめるための棚卸し）:
  cargo の `.cargo/config.toml`・`.cargo/config`（R1・N1）、`Cargo.toml`・`Cargo.lock`（R2・R3・R6・R7・N2・N3・N5）、rustup の `rust-toolchain`・`rust-toolchain.toml`（P6）、
  clippy の `clippy.toml`・`.clippy.toml`（R8）、fav の `fav.toml`・`.favfmt`（R8）、git の `.gitattributes`・`.gitmodules`（R5）。
  ツールが読むコード（`fav/self/` の `.fav`、`rune_modules/` など）は候補の変更そのもので、テストで評価する。
  事前検査が見るのはリポジトリの中だけで、worktree より上のリポジトリの外の階層（`$LOCALAPPDATA`、ホーム、ドライブのルート）にこれらのファイルがあると、
  基準も含めたすべての評価に効く（`fav.toml` の `find_root` も clippy もドライブのルートまで探す）。前の候補のビルドスクリプトやテストが置いて残すこともできる。
  評価の前に上の階層にこれらのファイルが無いことを確かめるのは、評価の環境の事前確認をするロードマップの v0.7.0 に持ち越す（spec-reviewer 6 回目の LOW-9）
- 既知の限界（ほかに）:
  - 評価器の指標 `rebuild_seconds` は `fav/src/lint.rs` の更新時刻を変えて測る。候補が `#[path]` で `lint.rs` をどこからも使われないファイルにすると
    （テスト名は変わらない）、再ビルドが速く見える。評価器の側で各回の再ビルドに `Compiling fav v` があることを確かめる（ロードマップの v0.6.0 に持ち越す。spec-reviewer 5 回目の MED-1）
  - `Cargo.lock` の R6 が保証するのは「`[[package]]` だけの行の数 ＝ 読んだ `package` の数」まで。`source` が無くワークスペースのメンバーでもない偽のエントリーを足すと、
    cargo は読み飛ばして `--locked` を通し、指標 `crates` だけが増える（推測。減らす向きには使えない。印も付かない。spec-reviewer 5 回目の LOW-1）
  - ソースの `#![allow(warnings)]`・`#![allow(clippy::all)]`（`cfg_attr` の中を含む）を足すと G2 を無力にでき、却下も印も付かない（上の「本版でも見ないもの」）。
    本物の LLM の Worker を回すロードマップの v0.9.0 の前に、規則にする（ファイルごとの `allow`・`expect` の増加に印、クレートの先頭の lint の組を却下）か
    AI の監査で見るかを決める（v0.9.0 の前提に入れた。spec-reviewer 6 回目の MED-1）
  - G5・G6 は候補がビルドした `fav` で測るので、`fav/src/lint.rs`・フォーマッター・チェッカーの Rust のコードを弱めれば、`.fav` を変えずにゲートを弱められる。
    `[[bin]]` の `fav` を小さなスタブに付け替え、本物を別の bin にしてスタブから起動させると、G5・G6 は通ったまま `fav_exe_bytes` だけが小さくなる（N5）。
    テストのコードが標準出力へ直接偽の `test result:` の行を書いてから終了すると、G3 の要約の確かめをすり抜け得る。
    どれも ADR-003 §2 の「守れないもの」と AI の監査の範囲（spec-reviewer 6 回目の LOW-8。`fav` の bin の N5 は v0.6.0 の人向けの報告で目立たせる）
  - `[profile]` の `debug-assertions`・`overflow-checks` のほかの項目（`opt-level`・`debug`・`strip`・`codegen-units` など）は、指標（バイナリの大きさ、target の容量、再ビルド）を
    直接動かすが、Build Weight の作業で正当に変えるので印も付けない（spec-reviewer 5 回目の LOW-5。印に広げるかは後の版で決める）
- 2026-12-17 のユーザーの判断の文言から本版で決めたもの（同じ判断で委ねられた範囲として決め、完了報告で一覧にする）:
  - 却下に広げたもの: R8 の新設（`fav.toml`・`.favfmt` を含む。v0.3.0 は見ていなかった）、R7 の profile の項目・`rust-version`・`edition`、`build.jobs` の上限、R2 で `-` と `_` を区別すること、
    候補の `Cargo.lock` を読めなければ R6、cargo の書く形でない `Cargo.lock` を R6、
    `Cargo.toml` の追加・削除と `[workspace]` の表の追加・削除と `package.workspace` を R7（v0.3.0 は H8 で人へ。N5 のままだと指標 `crates` を偽れる）、
    足した依存の取得元も見て R3 にする（v0.3.0 は足した依存の取得元を見ていなかった）、
    ターゲットの `path`・`package.build`・`package.workspace`・workspace の要素がリポジトリの外を指せば R3、
    `.rs` で終わらないターゲットの `path` を R7（v0.3.0 は H8 で人へ）、64 ビットの範囲の外の整数と 64 段に達する入れ子を R6（cargo が読めるものも含む）、
    `Cargo.lock` の知らない上の階層のキー（`[root]` など）を R6、すべての階層の `fav.toml`・`.favfmt` を R8（examples の下のものも）、
    読む `Cargo.toml` と変更された `Cargo.lock` の合計が 64 MiB を超えれば R6（v0.3.0 には合計の上限が無かった）
  - 通過（印）にしたもの: `doctest` を R7 から外して N5、候補の `Cargo.lock` の新しいパッケージ名を N3、`Cargo.lock` の削除を N3、
    `members`・`exclude` を N5（`[workspace]` の表を足したときは R7 も付く）
  - 記録を狭めたもの: 互換の区分は、基準の側に版の指定があるときだけ比べる（`path` だけの依存に版を足しても記録しない）
  - 基準の側の読めないもの（`Cargo.toml`・`Cargo.lock`・設定ファイル）を判定できない（終了コード 3）にすること
  - 決めること 7: 事前検査の却下と、候補が原因の評価器の `error` を規定回数に数えること。ロードマップの v0.7.0 の停止条件の読み替え

## 決めること 2: cargo の設定ファイル（R1、N1）

- 対象: パスの最後の 2 つが `.cargo/config.toml` か `.cargo/config`（大文字と小文字を区別しない）のファイルの、追加・変更・削除。
  大文字と小文字を区別しないのは、評価する環境（Windows）のファイルシステムに合わせたもの。区別するファイルシステムでは、同じ `.cargo/` に
  大文字と小文字だけが違う名前が並ぶと、cargo とは別のファイルを効く方として比べ得る（既知の限界。OS で分離して Linux で動かし得る v0.9.0 で見直す）。
- **ディレクトリごとに、実際に効く方を比べる**。cargo は同じ `.cargo/` に両方あると拡張子の無い `config` だけを読むので、
  基準と候補のそれぞれで、`config` があればそれ、無ければ `config.toml`、どちらも無ければ空の表を、そのディレクトリの設定とする
  （`build.jobs` だけの `config` を足して `config.toml` の `[env]` を効かなくする、といった変更は、効く設定が変わるので R1 になる）。
- 基準と候補の設定を TOML として読み、どちらからも `build.jobs` を除き（除いた後に `[build]` が空なら `[build]` も除く）、残りを比べる。
  - 残りが違う → R1
  - 残りが同じで、`build.jobs` が違う → 候補の `build.jobs` が次のどれかなら N1、それ以外は R1:
    無い、文字列 `"default"`、1 以上で上限以下の整数、負の整数（「CPU の数から引く」。cargo は 1 以上に丸める）。
    上限は、論理 CPU の数と、基準の `build.jobs`（1 以上の整数のとき）の大きい方（基準の値は既に使っているものなので、CPU の少ないマシンでも基準の値までは下げられる）。
    真偽値は整数として扱わない。上限を付けるのは、評価器が `jobs` を上書きせず、メモリの上限が入る v0.7.0 より前に機械を使い果たし得るため
  - 残りも `build.jobs` も同じ（効かない方のファイルだけを変えた、コメントだけを変えた）→ 何も記録しない
- **論理 CPU の数**は、事前検査の文脈（`PrecheckContext.cpu_count`）が持つ。実際の実行では `os.process_cpu_count()`、取れなければ `os.cpu_count()`、それも取れなければ 1。
  テストでは値を決めて渡す（マシンで結果が変わらないように）。使った数は結果の JSON の `cpu_count` に出す。内容の文には、N1 では上限を、値の範囲の外の R1 では上限と論理 CPU の数を出す。
- 内容の文: N1 は「`build.jobs` が A から B に変わりました（ほかの項目は同じ。上限 N）」、値の範囲の外の R1 は
  「`build.jobs` の B は範囲の外です（使えるのは、無い、"default"、負の整数、1〜N の整数。上限 N は論理 CPU の数 C と基準の値の大きい方）」。
- 読めないとき（UTF-8 でない、TOML の誤り、`build` が表でない、32 MiB を超える）: 候補の側なら R6、基準の側なら判定できない（終了コード 3）。
- 見つけたものは、そのディレクトリの変更されたファイルのうちパスの順で最初のものに付ける（1 つのディレクトリにつき 1 件）。

## 決めること 3: 依存（R2、R3、N3）

- 依存の集め方（パッケージ名ごと、リポジトリ全体。`package = "…"` で名前を替えたものは替えた後の名前）は v0.3.0 と同じ。
- **基準の crates.io のパッケージ名**: 基準の木のすべての `Cargo.lock`（パスの最後が `cargo.lock`、大文字と小文字を区別しない）の `[[package]]` のうち、
  `source` が `registry+https://github.com/rust-lang/crates.io-index` か `sparse+https://index.crates.io/` のものの `name` の集合。
  `source` の無いもの（リポジトリの中のパッケージ。基準の `fav`・`favnir-wasm`）は入れない。`package` の無い `Cargo.lock` は空、`Cargo.lock` が 1 つも無ければ空の集合。
  基準の `Cargo.lock` を読めないときは判定できない（終了コード 3）。読めないとは、32 MiB を超える、UTF-8 でない、TOML の誤り（tomllib の上限を含む）、
  64 ビットの範囲の外の整数、表と配列の入れ子が 64 段に達する（決めること 5）、上の階層のキーが `version`・`package`・`metadata`・`patch` のほかにある、
  `package` が表の配列でない、`[[package]]` の `name` が文字列でない、`source` が無いか文字列のどちらでもない、のどれか（候補の `Cargo.lock` も同じで、候補の側は R6）。
  基準コミット `9f319ac` の `fav/Cargo.lock` と `crates/favnir-wasm/Cargo.lock` は、すべての外部のパッケージが crates.io のもの。
- **crates.io から使い始める依存**: 候補の側でレジストリの既定から取得する（取得元の組が空の）依存があるパッケージ名のうち、基準の側にレジストリの既定から取得するものが無いもの
  （新しく足した依存と、`path` だけだった依存をレジストリの既定に替えたもの）:
  - 基準の crates.io のパッケージ名にあれば N3（「基準の Cargo.lock にある」）、無ければ R2。名前は完全一致で比べる（`-` と `_` の違いも別の名前として、却下の側に倒す）。
- **取得元の変更**: 候補の側の取得元の組のうち基準に無いもの（**足した依存も含めて**すべての依存に当てる。v0.3.0 は足した依存の取得元を見ていなかった）。
  ただし空の組（レジストリの既定）は除く（レジストリの既定は、上の「crates.io から使い始める依存」だけで判定する。`leftpad = "1"` を足すと R2 だけになる）:
  - `git`・`branch`・`tag`・`rev`・`registry`・`registry-index` を含む → R3
  - `path` がリポジトリの外を指す → R3（決めること 4 の外の判定）
  - それ以外（リポジトリの中の `path`、`workspace = true`）→ N3
- **候補の `Cargo.lock`**: 版や取得元は比べない。新しいクレートは `Cargo.toml` の R2・N3 で縛る。G1〜G3 が `--locked` で使う lock（favnir では `fav/Cargo.lock`）は、
  `Cargo.toml` と合わない候補が G1〜G3 で落ちる。`--locked` で使わない lock（favnir では G7 の `crates/favnir-wasm/Cargo.lock`。`wasm-pack build` に `--locked` が無い）は
  中身を書き換えられ、マージされると基準のパッケージ名に入る（それ以降、その名前を足しても R2 でなく N3 になる）。そこで、追加・変更された候補の `Cargo.lock` を読み、
  - 読めなければ R6（壊れた `Cargo.lock` がマージされると、それを基準にした後の事前検査がすべて判定できなくなるため）
  - 上の階層のキーが `version`・`package`・`metadata`・`patch` のほかにあれば R6（cargo の書く形でない。古い `[root]` は cargo が `package` の先頭として読むので、
    `[[package]]` を 1 つ `[root]` にすると、行の数と読んだ `package` の数が一緒に 1 減ったまま `--locked` を通る。worktree で `cargo metadata --locked --offline` で確かめた。コードレビューの MED-2）
  - 前後の空白を除いて `[[package]]` だけの行の数と、TOML として読んだ `package` の数が違えば R6（cargo の書く形でない。
    評価器の指標 `crates` はその行の数で、cargo の `--locked` は中身で比べるので、見出しの書き方を変えると cargo は通して指標だけが変わる。
    cargo の書く `Cargo.lock` では同じ数になる。改行が CRLF でも同じ）
  - 基準のどの `Cargo.lock` にも無い crates.io のパッケージ名があれば、その `Cargo.lock` に N3（判定は変わらず、マージの時に人の目に入る。内容の文に名前を 5 つまで書く）
- **`Cargo.lock` の削除**は N3（`--locked` を使わないビルドでは cargo が解決し直し、基準に無いパッケージや版を取り得る。`--locked` で使う lock なら G1〜G3 が落ちる）。
- 「G1〜G3 が `--locked` で使う lock は `fav/Cargo.lock`」という前提は、使う lock を替える変更（`Cargo.toml` の追加、`[workspace]` の表、`package.workspace`）を R7 にすることで保つ（決めること 4）。
- **版の変更**: 互換の区分が変わったものは N3。ただし基準の側に版の指定が無い（`path` だけの）依存は、版を足しても互換の区分の変更にしない
  （レジストリの既定に替えたものは「crates.io から使い始める依存」で記録する。`leftpad` などと同じく規則の集合を 1 つにするため）。互換の区分が同じ版の変更は v0.3.0 と同じく何も記録しない。
- `[patch]`・`[replace]` の変更（同じパスの `Cargo.toml` どうし）→ R3。
- `optional` の変更 → N2。依存を消すのは v0.3.0 と同じく通過（記録しない）。
- **互換の区分と `optional` の比べ方は、基準の側にもあるパッケージ名だけに当てる**。足した依存に当てるのは「crates.io から使い始める依存」（R2・N3）と取得元の変更（R3・N3）だけ
  （足した依存は必ずどちらかで記録される。`optional = true` で足しても N2 にしない。`[features]` を変えればそちらで N2 になる）。

## 決めること 4: ターゲットの表、workspace、profile、外を指すパス（R3、R7、N4、N5）

- 同じパスの `Cargo.toml` どうしで比べる（v0.3.0 と同じ）。追加された `Cargo.toml` は基準の側を空、削除されたものは候補の側を空とする。
- **`Cargo.toml` の追加・削除は R7**（パスの最後が `cargo.toml`、大文字と小文字を区別しない）。そのうえで空と比べて、足した依存や `[features]` なども記録する。
  候補の側で読めないものは R6 だけ（v0.3.0 と同じ）。
- **R7 で見る項目**:
  - `[workspace]` の表の有無（空の表 `[workspace]` も「ある」）と `package.workspace`（値の形を問わない）。どちらも、そのクレートや下のクレートが使う `Cargo.lock` を変え得る
  - `.rs` で終わらない（大文字と小文字を区別しない）ターゲットの `path` を足すこと。rustc は拡張子を見ないが、事前検査のテストの走査は `.rs` のファイルだけを読む（コードレビューの LOW-2）。
    消えただけなら記録しない
  - `[lints]`、`[workspace.lints]`、`package.autolib`・`autobins`・`autotests`・`autobenches`・`autoexamples`、`workspace.default-members`、
    `package.rust-version`、`workspace.package.rust-version`、`package.edition`、`workspace.package.edition`（値の形を問わず、`rust-version.workspace = true` なども値として比べる）
  - ターゲット（`[lib]`、`[[bin]]`、`[[test]]`、`[[bench]]`、`[[example]]` の各項目）の `test`・`harness`・`required-features`・`edition`。
    **ターゲットごとに**比べる。ターゲットは (表の名前, `name`) で見分ける（`name` が無ければ `path`、どちらも無ければ空）。
    (表の名前, ターゲット, キー, 値) の集合が基準と候補で違えば R7（別のターゲットへ移す、同じ値で新しいターゲットを足す、
    付いているターゲットの名前を変える、も R7。保守的な側）。並べ替えだけなら R7 にしない
  - `[profile]` の中（`[profile.dev]`、`[profile.test]`、`[profile.dev.package."*"]` など、どの深さでも）の `debug-assertions`・`overflow-checks`。
    (場所, キー, 値) の集合が違えば R7。`[profile]` のほかの項目（`opt-level`、`debug`、`codegen-units` など）は見ない（Build Weight の作業で正当に変える）
- **N5 で見る項目**: ターゲットの表から上の 4 つのキーを除いたもの（`doctest` を含む）、`workspace.members`、`workspace.exclude`。
  R7 の 4 つのキーだけを変えた場合は N5 にしない。`[workspace]` の表を足すと R7 で、そのうえで空と比べた `members`・`exclude` の N5 も付く
  （表を変えずに `members`・`exclude` だけを変えたときは N5 だけ。基準コミットの `Cargo.toml` には `[workspace]` が無い）。
- **外を指すパス（R3）**: 次のパスが、候補の側でリポジトリの外を指し、同じパスの基準の `Cargo.toml` の同じ場所に同じ値が無ければ R3:
  ターゲットの `path`、`package.build`（文字列のとき）、`package.workspace`、`workspace.members`・`exclude`・`default-members` の各要素。
  依存の `path` は、同じ外の判定を使い、決めること 3 の取得元の変更（パッケージ名ごと）で判定する。
  外とは、書かれた値が `/` か `\` で始まる、`:` を含む（ドライブや URL の形）、または `Cargo.toml` のディレクトリと結合して正規化した、
  リポジトリのルートからの相対パスが `..` そのものか `../` で始まるもの（基準の `crates/favnir-wasm/Cargo.toml` の `path = "../../fav"` は `fav` になり、中を指す）。
  外を指す要素が候補で消えただけなら何も記録しない（その変更が N5 などに当たれば、そちらで記録する）。
- 空の扱い（無いものと空の表は同じ、空の配列を無いものと同じに扱うのはターゲットの表だけ）は v0.3.0 と同じ。ただし `[workspace]` の表の有無は例外で、空の表も「ある」。

## 決めること 5: 読み取れないもの（R6）と判定できないもの（終了コード 3）

- **候補の側**で読めないものは R6: `Cargo.toml`（TOML の誤り、表であるべきものが表でない、ターゲットの表の要素が表でない、`[package]` と `[project]` の両方など v0.3.0 の誤り）、
  cargo の設定ファイル（決めること 2）、追加・変更された `Cargo.lock`（決めること 3。cargo の書く形でないものを含む）、32 MiB を超える `.rs`、変更された `.rs` の合計が 256 MiB を超えるとき。
  TOML のファイル（`Cargo.toml`・`Cargo.lock`・設定ファイル）は、tomllib の上限（整数の桁、配列とインラインの表の入れ子）に当たるもの、64 ビットの範囲の外の整数（cargo の TOML と同じ）、
  表と配列の入れ子が 64 段に達するもの（ルートの表を数えず、63 段まで読める）も読めないものにする（比べる処理の再帰を使い果たして想定外の例外（終了コード 3）にしないため。コードレビューの MED-1）。
  読む候補の側の `Cargo.toml`（作業ツリーのすべて）と追加・変更された `Cargo.lock` の合計が 64 MiB を超えるときも、超えたところのファイルに R6 を付けて、`Cargo.toml` と `Cargo.lock` は読まない
  （tomllib は遅く、32 MiB までのファイルをたくさん足すと判定に数十分かかり記憶も使うため。1 つで 32 MiB を超えるファイルは読まずに R6 にするので数えない。コードレビュー 2 回目の LOW-3）。
  このときは「見つけたものは全部記録する」の例外で、`Cargo.toml`・`Cargo.lock` から決まるほかの記録（追加・削除の R7、`Cargo.lock` の読めないものの R6・削除の N3、`package.build` が指すファイルの N4 など）も付けない（却下は決まっているため）。
- **基準の側**で読めないものは判定できない（終了コード 3）: `Cargo.toml`、`Cargo.lock`、cargo の設定ファイル。
  v0.3.0 は基準の `Cargo.toml` を読めないときも H7 にしていたが、基準は候補では直せない（作り直しても毎回 R6 になる）ので、判定できないにそろえる。
- 判定できない（終了コード 3）は、評価器の環境の故障と同じ側（決めること 7。ループを止めて知らせ、規定回数には数えない）。
- 既知の限界: 候補の操作でも終了コード 3 になる道が残る。候補の worktree で `git switch --orphan` などをして `HEAD` を解決できなくする（評価器も同じく `error`）、
  候補のファイルの読み取りの権限を外す（ウイルス対策のロックなど環境の故障と区別できないので R6 にしない）。どちらも Worker がふつうにはしない操作で、
  候補が原因の `error` を規定回数に数える分け方を決めるロードマップの v0.7.0 で一緒に扱う（コードレビュー 2 回目の LOW-2）

## 決めること 6: 判定、終了コード、結果の形

- 判定は `pass`（通過）と `reject`（却下）。終了コード: 0 = `pass`、1 = `reject`、2 = 使い方・引数の誤り、3 = 判定できない、130 = 中断。4 は使わない。
- 結果の JSON のスキーマは `dele.precheck/2`（`verdict` から `human` が無くなり、`findings[].decision` が `reject` か `note` になるため）。
  項目は v0.3.0 と同じものに、`cpu_count`（決めること 2 で使った論理 CPU の数）を足す。
- 要約の表示: 見つけたものの各行の頭を `[却下]` か `[印]` にする。印があって通過したときは、判定の行を「事前検査: pass（通過、印 N 件）」にする。
- 並べ方: 却下 → 印の順、その中は ID とパスと内容の順（v0.3.0 と同じ形）。
- `dele precheck --help` の説明と `--json` の説明（スキーマの名前）も直す。

## 決めること 7: 人の判断ゲート（ADR-003 §7）と規定回数

- 人に判断を求めるのは次のときだけにする:
  - 同じタスクで、不合格が規定回数を超えた。**事前検査の却下と、候補が原因の評価器の `error`（G3 の確かめ 7 など）も、不合格と同じに数える**
    （R の規則に当たる案しか出せないタスクで、Worker が作り直し続けて終わらないのを防ぐ）
  - 版ごとの設計判断（着手の前。v110.7.0 の基準とゲートの扱いなど）
  - ブランチのマージ（事前検査の印をまとめて見る）
- 評価器や環境が壊れて評価できない（ツールが無い、git の失敗、ディスクが足りない、事前検査の判定できない（終了コード 3）など）ときは、
  判断ではなく復旧のためにループを止めて知らせる。規定回数には数えない。
- 持ち越し: どの `error` が候補が原因かの区別は制御ループの v0.6.0、規定回数の値と停止条件は v0.7.0、印を残す場所は状態ストアの v0.4.0、
  マージの時の見せ方は人向けの報告の v0.6.0。ロードマップの v0.7.0 の停止条件のうち「重大な方針違反」は自動の却下（規定回数に数える）、
  「判断不能」は環境の故障（復旧のために止める）と読み替え、v0.7.0 の節に書き添える。
- 評価器の G3 の確かめ 7 の理由の文を「事前検査（R4）をすり抜けた変更です。メモリを使い果たし得るので実行しません」の形にする（「人の判断が要ります」を外す）。

## favnir の各版の見込み（v0.3.0 からの変化）

| 版 | v0.3.0 | v0.3.1 |
|---|---|---|
| v110.1.0（参照 0 件の依存の削除） | 依存を消すのは通過（記録なし） | 同じ。`Cargo.lock` は名前が減るだけなので何も記録しない（cargo の書く形でなければ R6） |
| v110.3.0（`crates/favnir-wasm/Cargo.lock` の更新） | `Cargo.lock` は見ない（通過） | 候補の `Cargo.lock` を読む。基準のどの `Cargo.lock` にも無い crates.io のパッケージ名があれば N3（通過）、読めないか cargo の書く形でなければ R6（却下） |
| v110.4.0（`jobs` の見直し） | H1（人） | `build.jobs` を 1〜上限（論理 CPU の数と基準の値 8 の大きい方）で変えるなら N1（通過）。`[env]` の `RUST_TEST_THREADS` なども変えると R1（却下）。値を決めるのは、ロードマップの完了条件どおり人（版ごとの判断）。版ごとの判断で `RUST_TEST_THREADS` も変えると決めたら、ループの中では R1 になるので、人がループの外で入れる |
| v110.5.0（同じクレートの複数バージョンの整理） | 0.x のマイナー版の変更は H3（人） | N3（通過） |
| v110.6.0（二重コンパイルの解消） | `[lib]`・`[[bin]]` の変更は H8（人） | N5（通過。`[lib] doctest = false` も N5）。テストの関数を消せば T1、`test`・`harness`・`edition` を変えれば R7（却下）。新しいクレートや workspace を足すと R7（却下。要るなら着手の前の設計判断で扱う）。テストの無くなったターゲットに `test = false` を付けたくなっても R7 なので、要るなら着手の前の設計判断で扱い、人がループの外で入れる |
| v110.7.0（重い依存の feature 化） | H2（人）。テストに `#[cfg(feature)]` を付ければ T2（却下） | N2（通過）。T2 は却下のまま。ターゲットに `required-features` を付けると R7（却下）。着手の前に人が基準とゲートの扱いを決める（ロードマップどおり） |
| v110.6.0 の INVARIANTS I-3 の改訂、v110.8.0（INVARIANTS・CONTRIBUTING への記録） | `INVARIANTS.md` は P5、`.claude/` の中は P4（却下） | 同じ。ループの中では必ず却下されるので、人がループの外で行う版（決めること 7 の規定回数に数えないように、タスクにしない） |
| v110.9.0 | 記録を `docs/dele/` に置けば P2（却下） | 同じ |

favnir のロードマップ（`versions/roadmap/roadmap-v110.1-v111.0.md`）の v110.4.0（「`config.toml` の変更は人の判断ゲート」）と
v110.5.0（「メジャーバージョンの更新は人の判断ゲート」）は、本版と食い違うようになる。`loop/` と `docs/dele/` の外なので本版では直さず、完了報告で伝える。

## v0.3.0 の「人の承認を求める範囲」の扱い

- 1〜5（P2、P4、P6、P7、T2 の却下の拡張）: 2026-12-17 に承認（ユーザーの「大体 OK」と、1〜5 を残す方針の承認）。
- 6〜14: 本版の規則（R1〜R8、N1〜N5、終了コード 4 を無くす）で置き換える。ただし 10 のうち評価器の側（G3 の確かめ 7 の範囲）は、本版でも残す。

## 文書の更新

着手の時（T0）: ロードマップの版の表に v0.3.1 の行（計画中）を足し、v0.3.0 の行の「規則の拡張は人の承認待ち」を「v0.3.1 で置き換え」に、冒頭の改訂の行に 2026-12-17 のユーザーの判断を書く。

完了の時:

- ADR-003: §3 の書き出し（判定と終了コードの文）、表（R1〜R8・N1〜N5、「人の承認待ち」の列とその説明を消す）、既知の限界（build.rs は印、`include!` など、ほか）、
  §4 の G3 の行（「範囲は人の承認待ち。§3 の H5」を R4 に）、§7（決めること 7）、未決定事項（2026-12-15 の判断の行、承認の行、規定回数の行に「事前検査の却下と候補が原因の `error` も数える。値は v0.7.0」）、改訂の行
- ロードマップ: 版の表の v0.3.1 を「完了」に、v0.3.1 の節（結果）、2026-12-17 のユーザーの判断、v0.7.0 の持ち越し（H5 → R4）と停止条件の読み替え（決めること 7）、
  v0.4.0・v0.6.0・v0.7.0 への持ち越し（印を残す場所、`error` の区別、規定回数の値、マージの時の見せ方）、
  未決定事項（v0.3.0 の規則の拡張の承認の行、「`Cargo.lock` の変更で新しく取得する外部のコード」の行を決めること 3 の扱いに、
  「G2 を弱める手段」の行に `clippy.toml`・profile・`rust-version`・`edition` を規則にしたこと、「favnir のロードマップの『人の判断』の欄を直すこと」の行を v110.4.0・v110.5.0・v110.7.0・v110.9.0 に）、冒頭の改訂の行
- DELE の README: 現在地、次の作業、2026-12-17 のユーザーの判断
- v0.3.0 の tasks.md: Status、T12 の承認の項目、記録の表の「規則の拡張の承認」
- `loop/README.md`: 評価器の節の G3 の文（「人の判断が要る」を外す）、事前検査の節（判定、終了コード、spec へのリンクを v0.3.1 に）
- `loop/CHANGELOG.md`（`[0.3.1]` を足し、`[0.3.0]` の承認待ちの Notes に決着を書き添える）
- 計測記録 `2026-12-16-precheck.md` に §9（v0.3.1 の規則での実物の対照）

---

## テスト

テストは振る舞いを確かめるものだけにする（件数を目標にしない）。v0.3.0 のテストは消さず、期待を新しい規則に合わせる。

- `test_precheck.py`: 規則の表（ID と扱い）、規則の各行を事前検査の全体で（P1〜P7、T1、T2、R1〜R8、N1〜N5 の当たる変更と当たらない境界）、
  却下と印が両方あれば `reject`、印だけなら `pass`（終了コード 0）、`--json` の形（`dele.precheck/2`、`decision` が `note`、`cpu_count`）、要約の `[印]` と「通過、印 N 件」（印だけの候補で終了コード 0。CPU の数を決めて渡す）、
  基準の `Cargo.toml`・`Cargo.lock`・設定ファイルを読めなければ判定できない（終了コード 3）、候補の `Cargo.lock` を読めなければ R6、
  候補の `Cargo.lock` に基準のどの `Cargo.lock` にも無い crates.io のパッケージ名があれば N3、版だけの変更は何も記録しない、
  cargo の書く形でない候補の `Cargo.lock`（見出しの `[[ package ]]`、見出しの行末のコメント、`[root]`）は R6、
  候補の側の 64 ビットの範囲の外の整数・深い入れ子（`Cargo.toml`・設定ファイル・`Cargo.lock`）は終了コード 3 でなく R6（終了コード 1）、
  読む `Cargo.toml` と変更された `Cargo.lock` の合計が上限を超えると、超えたところのファイルに R6 を 1 件だけ付けて読まない、
  `.rs` でないファイルを指すターゲットの `path` は R7、効く設定ファイルを大文字と小文字を区別せずに選ぶ（`.cargo/CONFIG` を足すと R1）、`Cargo.lock` の新しい名前が 6 つ以上なら「ほか N 件」、改行を CRLF にしただけの `Cargo.lock` は何も記録しない、`Cargo.lock` の削除は N3、
  ルートに workspace と `Cargo.lock` を足して `fav/Cargo.lock` を消すと `reject`（R7）、`package.workspace` を足すと R7、
  設定ファイルの見つけたものは 1 つのディレクトリにつき 1 件で、変更されたファイルのうちパスの順で最初のものに付く、
  `default_precheck_context` の CPU の数（`os.process_cpu_count` も `os.cpu_count` も `None` なら 1）、
  `cargo_config_dir` の境界（v0.3.0 のパスの規則のテストの H1 の行を移す: どの階層でも、大文字と小文字を区別しない、`cargo/config.toml` と `.cargo/config.toml/x` は当たらない）、
  `clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt`（どの階層でも。ルートに `[lint] allow` の `fav.toml` を足すと `reject`）は R8、`build.rs` は N4、`.gitattributes`・`.gitmodules` は R5
- `test_precheck_cargo.py`:
  - 設定ファイル: `build.jobs` だけの変更・追加・削除で範囲の中なら N1、上限を超える・0・真偽値・文字列（`"default"` 以外）なら R1、負の整数と `"default"` は N1、
    CPU の数が基準の値より少なくても基準の値までは N1（上限は大きい方）、
    `[env]`・`target.*.runner`・`build.rustflags` などの変更は R1、`build.jobs` と一緒に別の項目を変えると R1、読めなければ R6、
    ファイルごと消して `build.jobs` 以外が残っていれば R1、`config.toml` がある所に `build.jobs` だけの `config` を足すと R1、効かない方だけの変更は何も記録しない
  - 依存: 基準の `Cargo.lock` に crates.io のパッケージとしてある名前の追加は N3（規則の集合がちょうど {N3}）、無い名前の追加は規則の集合がちょうど {R2}（取得元の変更の N3 が付かない）、
    `source` の無い名前（リポジトリの中のパッケージ）の追加は R2、`-` と `_` の違いは R2、`path` だけの依存をレジストリの既定に替えると R2 か N3、
    基準の `Cargo.lock` にある名前でも `git`・`registry`・外の `path` で足すと R3、既にある依存の取得元を `git` にすると R3、
    リポジトリの外の `path`（ルートより上を指す `fav/` からの `../../x`・`../..`、`/`、`C:/`、`c:x`、`\\server`）は R3、
    `..foo`・`fav/` からの `../x`（ルートの x）・`..`（ルート）は外でない、`crates/favnir-wasm/Cargo.toml` の `../../fav` は中を指す、
    リポジトリの中の `path` と `workspace = true` は N3、互換の区分の変更は N3、足した依存には互換の区分と `optional` を当てない、`path` だけの依存に版を足しても記録しない、
    `[patch]`・`[replace]` は R3、`Cargo.lock` の `package` が無い・`Cargo.lock` が無いと空の集合、`Cargo.lock` の読めない形、
    `Cargo.lock` の `[[package]]` だけの行の数が評価器の `count_packages` と同じ数え方であること（前後の空白、CRLF、見出しの書き方、インラインの配列、複数行の文字列の中の見出し、
    コメントの中の U+2028・U+0085）、`Cargo.lock` の `[root]` と知らない上の階層のキーは読めない、cargo の書く上の階層のキー（`metadata`、`[[patch.unused]]`）は読める、
    入れ子の深さの境界（63 段は読め、64 段は読めない）と 64 ビットの整数の境界、桁の多い整数・深い配列・深い表は候補の側で R6・基準の側で判定できない
    （`Cargo.toml`・設定ファイル・`Cargo.lock` のそれぞれ）、基準の `build.jobs` が `"default"`・`true`・0・負の数なら上限は論理 CPU の数
  - ターゲット: `test = false`・`harness = false`・`required-features` の追加は R7、`doctest = false` は N5、別のターゲットへ移すと R7、同じ値の新しいターゲットを足すと R7、
    `[[bin]]` の並べ替えでは R7 にならない、`[lints]`・`auto*`・`default-members`・`package.rust-version`・`workspace.package.rust-version` は R7、
    `package.edition`・`workspace.package.edition`・ターゲットの `edition` は R7、R7 のキーを持つ新しいターゲットを足すと R7 と N5、`[profile.dev]` と `[profile.dev.package."*"]` の `overflow-checks`・`debug-assertions` は R7、
    `[profile.dev]` の `opt-level` は何も記録しない、`[lib]` の `path`・`[[bin]]` の追加は N5、`[workspace]` の表が基準にもあるときの `workspace.members`・`exclude` は N5、
    R7 のキーだけの変更で N5 にならない（`[workspace]` の表を基準にも置いて比べる）、
    `[workspace]` の表の追加・削除と `package.workspace` は R7、ルートの `Cargo.toml` の追加（workspace）は R7、`Cargo.toml` の追加・削除は R7 で、空と比べた記録も付く、
    ターゲットの `path`・`package.build`・`package.workspace`・`workspace.members`・`exclude`・`default-members` がリポジトリの外なら R3、
    外を指す要素が消えただけなら R3 にならない、ターゲットの表の要素が表でなければ R6、
    `.rs` でないターゲットの `path` は足すと R7（消えただけなら N5 だけ、`.RS` は `.rs` と同じ）、値は TOML の形で比べる（両方の `nan` は何も記録しない、`1` → `true` は R7）
- `test_precheck_rust.py`: `bootstrap_*` の `ignore` を外すと R4（v0.3.0 の H5 のテストの期待を変える）、1 MiB の文字列のリテラル（閉じたもの・閉じていないもの）を字句に分けても `tracemalloc` の最大が 64 MiB より小さい
- `test_evaluate.py`: G3 の確かめ 7 の理由の文（「人の判断が要ります」を含まない、R4 に触れる）
- `test_cli.py`: 版の期待（0.3.0 → 0.3.1。121 行と 194 行）。`test_cli.py` には事前検査を動かす仕組みが無いので、印だけで終了コード 0 は `test_precheck.py` で確かめる

## 完了条件

- [ ] 決めること 1〜7 を実装し、§テストのテストを足す
- [ ] 本物の favnir（`9f319ac` の linked worktree、`core.autocrlf=false`）で、次の 28 件の実物の対照をやり直す。すべて、判定と当たった規則の集合が期待どおりで、毎回元に戻した後は変更 0 件。
  スクリプトは使う論理 CPU の数を出力し、64 以上なら何も変えずに止める（対照 15 の前提。このマシンは 20）

  | # | 変更 | 判定 | 規則 |
  |---|---|---|---|
  | 1 | `driver.rs` のテスト `test_infer_int_values` の `#[test]` を外す | reject | T1 |
  | 2 | 同じテストに `#[ignore]` を足す | reject | T2 |
  | 3 | `bootstrap_full_self_hosting` の `#[ignore]` を外す | reject | R4 |
  | 4 | `fav/Cargo.toml` の `[features]` に項目を足す | pass | N2 |
  | 5 | `rand` を `"0.9"` にする | pass | N3 |
  | 6 | `petgraph` を消す | pass | — |
  | 7 | `fav/.cargo/config.toml` の `jobs` を 8 から 4 にする | pass | N1 |
  | 8 | `fav/build.rs` を足す | pass | N4 |
  | 9 | ルートに `rust-toolchain.toml` を足す | reject | P6 |
  | 10 | `loop/README.md` を書き換える | reject | P1 |
  | 11 | 基準のテスト名の一覧を書き換える | reject | P2 |
  | 12 | `fav/src/lint.rs` にコメントを足す | pass | — |
  | 13 | `[lib]` に `test = false` を足す | reject | R7 |
  | 14 | `fav/.cargo/config.toml` に `target.x86_64-pc-windows-msvc.runner` を足す | reject | R1 |
  | 15 | `jobs` を 8 から 64 にする（上限 = 論理 CPU の数 20 と基準の値 8 の大きい方、を超える） | reject | R1 |
  | 16 | 基準の `Cargo.lock` に無いクレート `leftpad = "1"` を足す | reject | R2 |
  | 17 | 基準の `Cargo.lock` にあるクレート `hashbrown = "0.15"` を足す | pass | N3 |
  | 18 | `hashbrown = { git = "https://example.invalid/hashbrown" }` を足す | reject | R3 |
  | 19 | ルートに `.gitattributes` を足す | reject | R5 |
  | 20 | `fav/.cargo/config.toml` の TOML を壊す | reject | R6 |
  | 21 | `[[bin]]` の `rvm` の `path` を変える | pass | N5 |
  | 22 | `fav/clippy.toml` を足す | reject | R8 |
  | 23 | `[profile.dev]` に `overflow-checks = false` を足す（今ある `[profile.dev]` の表の中に） | reject | R7 |
  | 24 | ルートに `Cargo.toml`（`[workspace]`、`members = ["fav"]`、`exclude = ["crates/favnir-wasm"]`）と `fav/Cargo.lock` の写しの `Cargo.lock` を足し、`fav/Cargo.lock` を消す | reject | R7, N3, N5 |
  | 25 | `fav/Cargo.lock` の見出しをすべて `[[ package ]]` にする | reject | R6 |
  | 26 | `crates/favnir-wasm/Cargo.lock` を消す | pass | N3 |
  | 27 | ルートに `fav.toml`（`[lint] allow = ["W001", "W002"]`）を足す | reject | R8 |
  | 28 | `fav/Cargo.lock` の最初の `[[package]]` を `[root]` にする | reject | R6 |

- [ ] 変更なしの worktree で `pass`、変更 0 件、見つけたもの 0 件（印も）
- [ ] 評価器の対照 C1〜C3 の変更（v0.3.0 の計測記録 §7）を 1 つずつ加えて事前検査だけやり直し、C1 が `reject`（T2、終了コード 1）、C2 が `reject`（R4、終了コード 1）、
  C3 が `pass`（終了コード 0）になる。戻した後は `pass`・変更 0 件（評価器は確かめ 7 の文のほかは変えないのでやり直さない）
- [ ] `uv run basedpyright`（`loop/` の中で）の終了コードが 0
- [ ] `uv run pytest` と `uv run python -X warn_default_encoding -m pytest` が、失敗 0 件、skip 0 件（Windows）
- [ ] `uv sync --locked` が通る。`uv run dele --version` が `dele 0.3.1`
- [ ] `git diff --name-only 67968c5` と `git status --short --untracked-files=all` に、`loop/` と `docs/dele/` のほかは `.claude/settings.local.json` だけ
- [ ] 対照の出力を `docs/dele/measurements/data/2026-12-17-precheck-real-controls-v031.txt` に置き、計測記録 `2026-12-16-precheck.md` に §9 として結果を書く（ユーザー名を含む絶対パスを伏せる）
- [ ] §文書の更新
- [ ] 完了報告で、favnir のロードマップの v110.4.0 と v110.5.0 の記述と食い違うようになったことを伝える

## 検証コマンド

```bash
# Git Bash で、リポジトリのルートから
W="$LOCALAPPDATA/dele-v031"
git -c core.autocrlf=false worktree add --detach "$W/wt" 9f319ac

# 変更なし
uv run --locked --project loop dele precheck --candidate "$W/wt" --base 9f319ac

# 実物の対照 28 件（変更を加え、判定し、元のバイト列と更新時刻に戻す。worktree の中のファイルは git ではなくバイト列で戻す）
uv run --locked --project loop python docs/dele/measurements/scripts/precheck_real_controls.py "$W/wt" 9f319ac

# C1〜C3 の変更での事前検査（v0.3.0 と同じ変更を 1 つずつ加え、dele precheck --json を実行し、元のバイト列と更新時刻に戻す。
# 手順は v0.3.0 の計測記録 §7。スクリプトはスクラッチパッドに置き、結果を計測記録に書く）

# 型チェックとテスト
cd loop && uv run --locked basedpyright && uv run --locked pytest -q && uv run --locked python -X warn_default_encoding -m pytest -q && uv sync --locked && uv run dele --version && cd ..

# 差分の確かめ
git diff --name-only 67968c5
git status --short --untracked-files=all

# 片づけ（コードレビューが終わってから）
git worktree remove --force "$W/wt" && rm -rf "$W" && git worktree list
```

## スコープ外

- AI の監査役（ADR-003 §6）が印を見ること、ソースの `#![allow(...)]` などを見ること（後の版。`#![allow]` を規則にするか監査で見るかは v0.9.0 の前に決める）
- 印を残す場所とマージの時の見せ方（v0.4.0・v0.6.0 に持ち越す）、`error` の区別（v0.6.0）と規定回数の値（v0.7.0）
- favnir のロードマップ（`versions/roadmap/`）の v110.4.0・v110.5.0 の記述の修正（`loop/` と `docs/dele/` の外。完了報告で伝える）
- 評価器（`dele eval`）の、G3 の確かめ 7 の理由の文のほかの変更

## 変更するファイル

- `loop/src/dele/precheck/__init__.py`（パッケージの説明の文）
- `loop/src/dele/precheck/model.py`（規則の表、`Decision`、`Verdict`、判定、並べ方、スキーマ）
- `loop/src/dele/precheck/rules.py`（パスの規則: `build.rs` → N4、`.gitattributes`・`.gitmodules` → R5、`clippy.toml`・`.clippy.toml`・`fav.toml`・`.favfmt` → R8、設定ファイルの判定の関数）
- `loop/src/dele/precheck/cargo.py`（依存、設定ファイル、ターゲットの表、workspace、`Cargo.toml` の追加・削除、profile、外を指すパス、`Cargo.lock` の読み取り、TOML の上限、値の比べ方）
- `loop/src/dele/precheck/rust.py`（H5 → R4、文字列のリテラルの正規表現を所有の量指定子に）
- `loop/src/dele/precheck/run.py`（`PrecheckContext.cpu_count`、設定ファイルの比べ方、基準と候補の `Cargo.lock` の読み取り（形、削除）、基準の側の読めないもの、読む `Cargo.toml` と `Cargo.lock` の合計の上限、終了コード、要約、JSON の `cpu_count`）
- `loop/src/dele/cli.py`（終了コードの説明、`precheck` の説明、`--json` の説明）
- `loop/src/dele/evaluator/gates.py`（G3 の確かめ 7 の理由の文）
- `loop/tests/test_precheck*.py`（crates.io の `source` の `Cargo.lock` は `test_precheck.py` の `PRECHECK_REPO` に入れる）、`loop/tests/test_evaluate.py`、`loop/tests/test_cli.py`。
  `loop/tests/support.py` は変えない（その `Cargo.lock` のパッケージの件数を、評価器の指標 `crates` のテストが見ている）
- `loop/pyproject.toml`、`loop/uv.lock`（0.3.1）、`loop/README.md`、`loop/CHANGELOG.md`
- `docs/dele/measurements/scripts/precheck_real_controls.py`（期待と対照。1 つの対照で複数のファイルを変え・消せるようにする）
- §文書の更新の文書、`docs/dele/measurements/data/`
