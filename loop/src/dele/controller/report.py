"""試行ごとの Markdown 報告。リンクは成果物の格納位置からの相対パス。"""

import json
from collections import Counter
from typing import cast

from dele.controller.outcome import Outcome
from dele.controller.task import BASE_CRATES, TITLE
from dele.resources.budget import MAX_FAILURES
from dele.evaluator.model import ALL_GATES, JsonObject, JsonValue
from dele.state.machine import AttemptRecord, StepRecord, notes_for_run
from dele.state.model import ArtifactRef, AttemptState, StepKind, printable
from dele.state.steps import record_step
from dele.state.store import StateWriter

_LABELS = {AttemptState.PASSED: "合格", AttemptState.FAILED: "不合格", AttemptState.ABORTED: "中断"}
_GATES = ("ビルド", "Clippy", "テスト", "自己コンパイル", "型検査", "lint・整形・言語テスト", "WASM", "作業ツリーと Git")


def _safe(value: object) -> str:
    return printable(str(value)).replace("`", "｀").replace("|", "｜").replace("<", "＜").replace(">", "＞")


def _number(value: JsonValue, scale: int = 1) -> str:
    return f"{value / scale:,.2f}" if isinstance(value, (int, float)) and not isinstance(value, bool) else "未計測"


def _metrics(data: JsonObject) -> list[str]:
    crates = data.get("crates")
    count = f"{crates}（{crates - BASE_CRATES:+d}）" if type(crates) is int else "未計測"
    return [
        "## 指標", "",
        "| 指標 | 基準 | 候補 |", "|---|---:|---:|",
        f"| Cargo.lock のパッケージ | {BASE_CRATES} | {count} |",
        f"| テスト名 | 4,643 | {data.get('tests') if type(data.get('tests')) is int else '未計測'} |",
        f"| クリーンビルド（秒） | 254.7 | {_number(data.get('clean_build_seconds'))} |",
        f"| 再ビルド（秒） | 11.1 | {_number(data.get('rebuild_seconds'))} |",
        f"| テスト実行（秒） | 23.2 | {_number(data.get('test_seconds'))} |",
        f"| target（GB） | 8.55 | {_number(data.get('target_bytes'), 10**9)} |",
        f"| fav（MB） | 141.9 | {_number(data.get('fav_exe_bytes'), 10**6)} |", "",
        "基準値は `docs/dele/measurements/2026-12-10-evaluator-baseline.md` §5（Windows）。"
        "時間や容量は環境差を含む参考値。採用に必要な指標はパッケージ数が 645 未満になること。", "",
    ]


def _gates(data: JsonObject) -> list[str]:
    rows = ["## 必須ゲート", "", "| ID | 内容 | 結果 |", "|---|---|---|"]
    statuses = data.get("gates")
    for gate, label in zip(ALL_GATES, _GATES, strict=True):
        state = statuses.get(gate.value, "結果なし") if isinstance(statuses, dict) else "結果なし"
        text = "**未検証（known_failure）**" if state == "known_failure" else _safe(state)
        rows.append(f"| {gate.value} | {label} | {text} |")
    rows.extend(["", "G4 は基準での修正を確認できず未検証。v1.0.0 の宣言前に見直す。G3 の監視は 5 件、免除は 0 件。"])
    reasons = data.get("reasons")
    if isinstance(reasons, dict):
        rows.extend(f"- {_safe(gate)} `{_safe(reason)}`" for gate, reason in reasons.items())
    if type(data.get("passed")) is int:
        rows.append(f"テストの成功 {data['passed']} 件、失敗 {data.get('failed')} 件、無視 {data.get('ignored')} 件。")
    watched, failed = data.get("watched_failures"), data.get("failed_names")
    if isinstance(watched, list):
        rows.extend(f"- **監視対象の再発** `{_safe(name)}`" for name in watched)
    if isinstance(failed, list) and failed:
        rows.extend(f"- 失敗 `{_safe(name)}`" for name in failed if not isinstance(watched, list) or name not in watched)
        rows.append("失敗はこの試行に保持する。新たな不安定性を疑う場合は同じ条件で基準でも再現を調べる。")
    return [*rows, ""]


def _findings(writer: StateWriter, attempt: AttemptRecord, precheck: ArtifactRef | None) -> list[str]:
    result = ["## 事前検査とマージ前の確認", ""]
    if precheck is None:
        return [*result, "事前検査の結果なし。", ""]
    # 表示用の最初の 20 件より後にも N5 があり得る。規則ごとの集計には全件を使う。
    data = cast(JsonObject, json.loads(writer.artifacts.check(precheck).read_bytes()))
    findings = cast(list[JsonObject], data["findings"])
    counts = Counter(str(f["rule"]) for f in findings)
    result.append(f"判定 `{_safe(data['verdict'])}`。変更 {len(cast(list[JsonValue], data['changes']))} 件。")
    if counts["N5"]:
        result.append("**N5 要確認。fav の実行ファイルの付け替え、ターゲットと workspace の変更を確認する。**")
    if counts:
        result.append("規則別の件数は " + "、".join(f"{_safe(k)} が {v} 件" for k, v in sorted(counts.items())) + "。")
    notes = [n for n in notes_for_run(writer.model, attempt.run_id) if n.attempt_id == attempt.attempt_id]
    result.extend(f"- `{_safe(n.rule)}` `{_safe(n.path)}` `{_safe(n.detail)}`" for n in notes)
    if notes and notes[0].notes_total > len(notes):
        result.append("印の続きは `precheck.json` に記録。")
    return [*result, ""]


def _resources(writer: StateWriter, steps: list[StepRecord], refs: tuple[ArtifactRef, ...]) -> list[str]:
    cleanup = next((s for s in reversed(steps) if s.kind == StepKind.CLEANUP and s.summary), None)
    # 再開時には中断前の値を使う。試行の開始以降に観測を保存できなかった場合も区別する。
    recorded = next((s for s in reversed(steps) if s.kind in (StepKind.CLEANUP, StepKind.EVALUATE)
                     and "resources" in s.intent), None)
    if recorded:
        data = recorded.intent["resources"]
        moment = "掃除前" if recorded.kind == StepKind.CLEANUP else "評価前"
    else:
        start = next((r for r in refs if r.name == "resources.json"), None)
        if not start:
            return []
        data = cast(JsonValue, json.loads(writer.artifacts.check(start).read_bytes()))
        moment = "試行開始時"
    if not isinstance(data, dict):
        return []
    free = data.get("free_bytes")
    minimum = data.get("minimum_bytes")
    if not isinstance(free, dict) or not isinstance(minimum, dict):
        return []
    lines = [
        "## 資源と後片付け", "", f"記録した時点は{moment}。最小値と最大値は実行開始からの観測値。", "",
        f"- 開始時 {_number(data.get('start_bytes'), 10**9)} GB、処理中 {_number(data.get('abort_bytes'), 10**9)} GB 以上",
        f"- 実行の残り {_number(data.get('remaining_seconds'))} 秒。空きの監視間隔 {_safe(data.get('poll_seconds'))} 秒",
        f"- メモリ {_safe(data.get('memory_method'))}、上限 {_number(data.get('memory_bytes'), 2**30)} GiB、"
        f"確認間隔 {_safe(data.get('memory_poll_ms'))} ms、観測した最大値 {_number(data.get('peak_memory_bytes'), 2**20)} MiB",
    ]
    for key in ("state", "git"):
        lines.append(f"- {key} の空き（バイト） 最後 {_safe(free.get(key))}、最小 {_safe(minimum.get(key))}")
    kept = (cleanup.summary or {}).get("temporary") if cleanup else None
    if kept == "removed":
        lines.append("- 評価の出力と根拠の成果物を保持。専用の target と tmp を削除した。")
    if kept == "retained":
        lines.append("- 評価の一時領域を保持。出力や停止時の状況を確認すること。")
    return [*lines, ""]


def _inference(steps: list[StepRecord], evaluation: JsonObject) -> list[str]:
    worker = next((s for s in steps if s.kind == StepKind.WORKER), None)
    if worker is None or worker.intent.get("worker") != "ollama":
        return []
    result = worker.summary or {}
    response = "未取得" if "response" not in result else "一部" if result.get("partial") else "全文"
    released = "確認済み" if result.get("released") is True else "未確認"
    isolation = _safe(evaluation.get("isolation", "未確認"))
    lines = [
        "## ローカル推論", "",
        f"- Worker `ollama`、モデル `{_safe(worker.intent.get('model_id'))}`、"
        f"上限 {_number(worker.intent.get('timeout_seconds'))} 秒",
        f"- 応答 {response}、モデルの解放 {released}、評価時の分離 `{isolation}`",
    ]
    for key, label in (("model_digest", "モデルの digest"), ("server_version", "Ollama の版")):
        if (value := result.get(key, worker.intent.get(key))) is not None:
            lines.append(f"- {label} `{_safe(value)}`")
    for key, label in (("input_tokens", "入力トークン数"), ("output_tokens", "出力トークン数"),
                       ("gpu_free_mib", "推論前の GPU 空き（MiB）"), ("size_vram", "モデルの GPU 使用量（バイト）"),
                       ("gpu_free_after_mib", "解放後の GPU 空き（MiB）")):
        count = result.get(key, worker.intent.get(key))
        if type(count) is int:
            lines.append(f"- {label} {count:,}")
    return [*lines, ""]


def _link(ref: ArtifactRef) -> str:
    return f"- [{ref.name}](../{ref.sha256[:2]}/{ref.sha256})　`{ref.sha256}`"


def write_report(writer: StateWriter, attempt: AttemptRecord, steps: list[StepRecord], outcome: Outcome) -> ArtifactRef:
    run = writer.model.runs[attempt.run_id]
    summaries = {s.kind: s.summary or {} for s in steps}
    intent: JsonObject = {"outcome": outcome.state.value}
    with record_step(writer, attempt, StepKind.REPORT, intent) as step:
        refs = writer.attempt_artifacts(attempt.attempt_id)
        for ref in refs:
            writer.artifacts.verify_file(ref)
        precheck = next((ref for ref in refs if ref.name == "precheck.json"), None)
        rows = [
            f"# Favnir {TITLE}", "",
            f"**{_LABELS[outcome.state]}**　{_safe(outcome.detail)}", "",
            "目的は未使用の直接依存 tonic、prost、petgraph を削除し、依存するパッケージを減らすこと。", "",
            f"- 実行 `{run.run_id}`、試行 {attempt.number} 回目 `{attempt.attempt_id}`",
            f"- 基準 `{run.base_commit}`",
            f"- 評価器 DELE {_safe(run.dele_version)} `{run.evaluator_commit}`",
        ]
        if outcome.reason:
            rows.append(f"- 理由 `{outcome.reason.value}`")
        previous = [a for a in writer.model.attempts.values() if a.task_id == attempt.task_id and a.number < attempt.number]
        failures = sum(a.state == AttemptState.FAILED for a in previous) + int(outcome.state == AttemptState.FAILED)
        rows.append(f"- このタスクの不合格 {failures} 回（規定 {MAX_FAILURES} 回）")
        if failures > MAX_FAILURES:
            rows.append("- **人の判断待ち**　規定回数を超過したため、次の試行は開始しない。")
        if previous:
            rows += ["", "## これまでの試行", ""]
            for earlier in previous:
                last = writer.model.latest_step(earlier.attempt_id)
                if last and last.kind == StepKind.REPORT:
                    for ref in writer.event_artifacts(last.seq):
                        writer.artifacts.verify_file(ref)
                        rows.append(_link(ref) + f"　{earlier.number} 回目　{_safe(earlier.detail)}")
        commit = summaries.get(StepKind.COMMIT, {})
        if outcome.state == AttemptState.PASSED:
            rows += [f"- 保存先 `{commit['ref']}`", f"- 候補 `{commit['commit']}`"]
        applied = summaries.get(StepKind.APPLY, {})
        if "tree" in applied:
            rows.append(f"- 適用後の木 `{applied['tree']}`")
        evaluation = summaries.get(StepKind.EVALUATE, {})
        rows += ["", *_inference(steps, evaluation), *_metrics(evaluation), *_gates(evaluation),
                 *_findings(writer, attempt, precheck)]
        rows += [*_resources(writer, steps, refs), "## 処理の記録", ""]
        rows.extend(f"- `{s.kind.value}`　{s.state.value}" for s in steps)
        rows += ["", "## 根拠（SHA-256）", "", *(_link(r) for r in refs)]
        report = writer.artifacts.put_bytes(("\n".join(rows) + "\n").encode(), "report.md")
        step.artifacts = (report,)
        step.summary = {"report": report.sha256}
    return report
