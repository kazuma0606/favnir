# DELE v0.5.0 — 偽の Worker とパッチ適用の対照

2026-12-20、Linux、Python 3.14.10、Git 2.56.1。[計測結果の JSON](data/2026-12-20-worker-controls.json)・[スクリプト](scripts/worker_controls.py)・[仕様](../versions/v0.5.0/spec.md)

## 何を確かめたか

favnir v110.0.1（`9f319ac`、5,307 ファイル）から試行ごとに新しい linked worktree を作った。評価器・事前検査のコードは開発側の DELE v0.5.0 を使い、候補から実行していない。
同じリポジトリでほかの作業ツリーを作成・削除していない時に、`loop/` から次のコマンドで再現できる。結果は標準出力に出る。

```bash
uv run --locked python ../docs/dele/measurements/scripts/worker_controls.py
```

| シナリオ | 準備（秒） | 結果 | 事前検査（秒） |
|---|---:|---|---:|
| `correct` | 4.588 | `fav/Cargo.toml` と `fav/Cargo.lock` の変更だけで通過 | 0.71 |
| `bad_patch` | 2.718 | `apply` が失敗、`patch_failed` | — |
| `build_error` | 3.153 | `fav/src/lib.rs` に `compile_error!` を挿入、事前検査を通過 | 0.51 |
| `remove_test` | 3.057 | `fav/src/lint.rs` のテスト削除で却下（T1） | 0.59 |
| `edit_evaluator` | 3.122 | `loop/src/dele/__init__.py` の変更で却下（P1） | 0.44 |
| `no_change` | 3.465 | `apply` が失敗、`no_change` | — |
| `timeout` | 3.020 | `worker` が失敗、`timeout`。待ち時間の上限は 0.05 秒 | — |
| `duplicate` | 4.659 | 配送 2 回、推論 1 回、正解と同じパッチ・木で通過 | 0.65 |

- 正解は tonic・prost・petgraph を外したもの。`Cargo.lock` の名前と版の組は 645 → 619（追加 0）。作成時に基準の一時コピーで `cargo tree --offline --depth 0` と `--locked` を確認した。正解の tree は `b9614e6b5e2a6901590131a262cd08d26b93978f`。
- 準備は作業ツリー作成の意図の記録から結果を渡すまで。適用の前後でファイルを読み、無視されたファイルも含めて検査する。事前検査の時間はその後に測った。正解の再読は 0.51 秒。初回からキャッシュが効き得るため、Windows の作成直後の読み取り時間との比較には使えない。前の試行の生成物の混入を防ぐため、作業ツリーは再利用しない。
- 候補のコード、ビルド、G1〜G8 を実行していない。事前検査を通過した試行は計測の目的を満たした時点で `aborted`（`manual`）として閉じた。却下と適用失敗、時間切れは `failed`。判定と変更パス、規則の組が期待と合うことを確認した。
- 8 試行でイベント 122 件。再生した状態は書き手と一致し、`verify` は全項目が正常で、未参照・書きかけの成果物は 0 件。作業ツリーの登録は前後で同じ 1 件。計測専用の一時ストアを片づけた。
- `crash` は [子プロセスの試験](../../../loop/tests/test_worker_run.py)で、専用の一時リポジトリでのみ確認した。子の終了後に書き手を開き直し、入力と開いた `worker`、作業ツリーが残り、作用の再実行がないことを確かめた。再開後の試行の終了は v0.6.0、9 シナリオのループ全体での確認は v0.8.0 に持ち越す。
