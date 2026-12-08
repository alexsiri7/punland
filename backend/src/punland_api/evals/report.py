"""Serialize an `EvalReport` to JSON or Markdown."""

from __future__ import annotations

import json
from typing import Any

from .runner import CaseResult, DialogueRunResult, EvalReport, SongRunResult


def _run_to_dict(run: DialogueRunResult | SongRunResult) -> dict[str, Any]:
    if isinstance(run, DialogueRunResult):
        return {
            "run": run.run,
            "passed": run.passed,
            "fired": list(run.fired),
            "failures": list(run.failures),
            "turns": [
                {
                    "say": t.say,
                    "line": t.line,
                    "fired": list(t.fired),
                    **({"reason": t.reason} if t.reason is not None else {}),
                }
                for t in run.turns
            ],
        }
    out: dict[str, Any] = {
        "run": run.run,
        "passed": run.passed,
        "failures": list(run.failures),
        "lines": list(run.lines) if run.lines is not None else None,
    }
    if run.score is not None:
        out["score"] = run.score
    if run.reordered_score is not None:
        out["reordered_score"] = run.reordered_score
    if run.reason is not None:
        out["reason"] = run.reason
    return out


def _case_to_dict(case: CaseResult) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": case.case_id,
        "kind": case.kind,
        "passed": case.passed,
        "pass_rate": round(case.pass_rate, 4),
        "threshold": case.threshold,
        "passed_runs": case.passed_runs,
        "completed_runs": case.completed_runs,
        "expected_runs": case.expected_runs,
        "capped": case.capped,
        "runs": [_run_to_dict(r) for r in case.runs],
    }
    if case.character is not None:
        out["character"] = case.character
    if case.description:
        out["description"] = case.description
    return out


def report_to_dict(report: EvalReport) -> dict[str, Any]:
    return {
        "model": report.model,
        "calls_used": report.calls_used,
        "max_calls": report.max_calls,
        "capped": report.capped,
        "total_cases": len(report.cases),
        "passed_cases": report.passed_cases,
        "failed_cases": report.failed_cases,
        "all_passed": report.all_passed,
        "cases": [_case_to_dict(c) for c in report.cases],
    }


def report_to_json(report: EvalReport) -> str:
    return json.dumps(report_to_dict(report), indent=2, ensure_ascii=False) + "\n"


def _case_notes(case: CaseResult) -> str:
    notes: list[str] = []
    if case.kind == "song":
        scores = [
            r.score for r in case.runs if isinstance(r, SongRunResult) and r.score is not None
        ]
        if scores:
            lo, hi = min(scores), max(scores)
            notes.append(f"score {lo}" if lo == hi else f"scores {lo}–{hi}")
    if case.capped:
        notes.append(f"capped ({case.completed_runs}/{case.expected_runs} runs)")
    return "; ".join(notes)


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def report_to_markdown(report: EvalReport) -> str:
    status = "PASS" if report.all_passed else "FAIL"
    lines = [
        f"# Punland model evals — {status}",
        "",
        (
            f"- **Model:** `{report.model}`"
            f" · **Cases:** {report.passed_cases}/{len(report.cases)} passed"
            f" · **Calls:** {report.calls_used}/{report.max_calls}"
            + (" (capped)" if report.capped else "")
        ),
        "",
        "| Case | Kind | Pass rate | Threshold | Status | Notes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for case in report.cases:
        if case.completed_runs > 0:
            rate = f"{case.passed_runs}/{case.completed_runs} ({case.pass_rate:.0%})"
        else:
            rate = f"0/{case.expected_runs} (skipped)"
        case_status = "PASS" if case.passed else ("SKIP" if case.completed_runs == 0 else "FAIL")
        lines.append(
            f"| `{_escape_cell(case.case_id)}` | {case.kind} | {rate} | "
            f"{case.threshold:.0%} | {case_status} | {_escape_cell(_case_notes(case))} |"
        )

    failing = [c for c in report.cases if not c.passed]
    if failing:
        lines.extend(["", "## Failures", ""])
        for case in failing:
            lines.append(f"### `{case.case_id}`")
            if case.completed_runs == 0:
                lines.append("- Skipped: model call cap reached before any run started.")
                lines.append("")
                continue
            bad_runs = [r for r in case.runs if not r.passed]
            for run in bad_runs[:3]:
                reasons = "; ".join(run.failures)
                lines.append(f"- Run {run.run}: {reasons}")
                if isinstance(run, DialogueRunResult):
                    for turn in run.turns:
                        fired = f" [fired: {', '.join(turn.fired)}]" if turn.fired else ""
                        lines.append(f"  - Cat: {turn.say!r} → {turn.line!r}{fired}")
                elif isinstance(run, SongRunResult) and run.lines:
                    score_part = f" (score={run.score})" if run.score is not None else ""
                    lines.append(f"  - Lyrics{score_part}: {' / '.join(run.lines[:4])}")
            if len(bad_runs) > 3:
                lines.append(f"- … and {len(bad_runs) - 3} more failing run(s)")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"
