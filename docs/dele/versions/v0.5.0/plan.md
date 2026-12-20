# DELE v0.5.0 Plan — Worker と作業ツリー

Date: 2026-12-20

[spec](spec.md) の順に部品を作り、各段階の振る舞いの試験と strict の型チェックを通してから接続する。

## Step 0　着手前

- HEAD と作業ツリーの一覧を控え、v0.4.0 のテストを再実行する。
- 基準コミットの入力を読み、既存の環境だけで正解パッチを用意できることを確かめる。依存の解決は一時コピーでオフラインに限る。
- 既存の設計判断、後の版との境界、作用を記録する順、掃除の対象と異常時の手順をレビューし、[tasks](tasks.md) に残す。

## Step 1　Worker の型と記録

- `worker/model.py` に凍結したメッセージ・要求・応答、Worker の Protocol、時間切れと環境の誤りの区別を置く。
- プロンプトや本文を JSON にしても情報が変わらないこと、入力と時間制限の形を確認する。

## Step 2　偽の Worker

- `worker/fake.py` と同梱する固定パッチを作る。正解は基準の 2 ファイルのコピーで 3 依存を外し、`cargo tree --offline` と `--locked` で lock を確認してから差分を取る。残りは小さな固定差分と応答の制御。
- 9 種類が区別でき、同じ指定で応答が変わらず、重複が同じタスクを渡すこと、時間切れと中断の区別を確かめる。

## Step 3　作業ツリーの作成と掃除

- `worker/worktree.py` で環境変数の除去、実行ファイルの解決、git の引数と時間の上限をまとめる。既存の `Evaluator`・`Candidate`・`validate_candidate`・事前検査の木の検査・置き場の検査を使う。
- 一時リポジトリで detached HEAD、autocrlf、フック、別の git を指す環境変数、パスの衝突、登録のすり替え、リンク、Git のロック、消してはならない場所と正しい掃除を確認する。既存の作業ツリーやブランチは動かさない。

## Step 4　パッチの適用

- `worker/patch.py` で一時 index の検証と実際の適用を分ける。Git が余分な行を無視して一部だけを適用しないよう、差分の外の文章と未完の差分を検査する。期待する tree、元のバイト列と書き込み先を固定し、前後の検証で別の変更の混入を拒否する。
- 正常・破損・変更なし・適用不能・複数ファイル・無視ファイル・リンク・危険なパス・作業ツリーや index の汚れ・git の故障を確認する。拒否の理由と候補のバイトも見る。事前の `--check --cached` での入力の拒否と、git の異常終了、確認済みのデータを実際に書けない場合を区別する。

## Step 5　状態ストアとの接続

- `StateWriter` が開いた置き場を明示し、`worker/run.py` と `worker/__init__.py` から公開する。既存のイベントと成果物の仕組みを使い、状態スキーマを変えない。
- Worker 呼び出し中に開始イベントが見えること、失敗理由、パッチの保存と記録した木、掃除後の再生、再送、時間切れと中断、使用中の書き手の故障を確かめる。
- 中断の試験用の子は自分で起動したものだけにする。開いたままの step を後始末のために偽って閉じない。作成途中の失敗と作成済みの候補での失敗の両方を確認する。

## Step 6　版と実物での確認

- `pyproject.toml` と `uv.lock` の版、CLI の期待値、`loop/README.md`、`loop/CHANGELOG.md` を更新する。
- `docs/dele/measurements/scripts/worker_controls.py` で基準の実物を読む。計測専用の新しい状態ストアを用意し、試行ごとに作った作業ツリーで適用、事前検査、掃除を確認する。正解はパッケージ数と初回・再読の時間も比較する。ビルドや G4 は行わない。出力には利用者名、絶対パス、プロンプトの本文を載せない。計測後は作ったものだけを片づける。

## Step 7　全体の検証

`loop/` から実行する。計測と pytest は重ねない。

```bash
uv sync --locked
uv run dele --version
uv run basedpyright
uv run basedpyright --pythonplatform Windows
uv run basedpyright ../docs/dele/measurements/scripts/worker_controls.py
uv run --locked pytest -q -rs
uv run --locked python -X warn_default_encoding -m pytest -q -rs
```

## Step 8　文書と最終確認

- 計測記録、DELE の README、版の表・結果と持ち越しを更新する。`git worktree list`、`git diff --name-only 5f0cfd6`、`git status --short --untracked-files=all`、`git diff --check` を確認する。
- 仕様・計画・タスクの対応、記録の値を見直し、完了条件を満たしたら tasks を COMPLETE にする。コードレビューを行って対応を記録し、変更範囲を確認してコミットする。
