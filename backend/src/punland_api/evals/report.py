"""Serialize an `EvalReport` to JSON or Markdown."""

from __future__ import annotations

import json
from typing import Any

from .runner import CaseResult, DialogueRunResult, EvalReport, SongRunResult, TurnResult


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
                    "options": list(t.options),
                    "fired": list(t.fired),
                    **({"seconds": round(t.seconds, 2)} if t.seconds is not None else {}),
                    **(
                        {"npc_seconds": round(t.npc_seconds, 2)}
                        if t.npc_seconds is not None
                        else {}
                    ),
                    **({"reason": t.reason} if t.reason is not None else {}),
                    **({"verdict": t.verdict} if t.verdict is not None else {}),
                    **({"mood": t.mood} if t.mood is not None else {}),
                    **({"gesture": t.gesture} if t.gesture is not None else {}),
                    **({"picked": t.picked} if t.picked is not None else {}),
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
        **({"judge_model": report.judge_model} if report.judge_model is not None else {}),
        "calls_used": report.calls_used,
        "max_calls": report.max_calls,
        "capped": report.capped,
        "total_cases": len(report.cases),
        "passed_cases": report.passed_cases,
        "failed_cases": report.failed_cases,
        "all_passed": report.all_passed,
        **({"latency": report.latency} if report.latency else {}),
        **({"npc_latency": report.npc_latency} if report.npc_latency else {}),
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


def _turn_lines(turn: TurnResult) -> list[str]:
    fired = f" [fired: {', '.join(turn.fired)}]" if turn.fired else ""
    if turn.seconds is not None and turn.npc_seconds is not None and turn.npc_seconds > 0:
        secs = f" (npc {turn.npc_seconds:.1f} s / total {turn.seconds:.1f} s)"
    elif turn.seconds is not None:
        secs = f" ({turn.seconds:.1f} s)"
    else:
        secs = ""
    picked = f" [picked: {turn.picked}]" if turn.picked else ""
    say = repr(turn.say) if turn.say is not None else "(walks up)"
    out = [f"  - Cat: {say}{picked} → {turn.line!r}{fired}{secs}"]
    if turn.options:
        out.append(f"    - Options: {' / '.join(turn.options)}")
    if turn.verdict:
        out.append(f"    - Judge: {turn.verdict}")
    return out


def transcript_markdown(report: EvalReport) -> str:
    """Every chat turn of the run, with its options, time and verdict, to read through."""
    lines = ["# Chat transcripts", ""]
    for case in report.cases:
        if case.kind != "dialogue" or not case.runs:
            continue
        lines.append(f"## `{case.case_id}`")
        if case.description:
            lines.append(f"_{case.description.strip()}_")
        for run in case.runs:
            if not isinstance(run, DialogueRunResult):
                continue
            mark = "pass" if run.passed else "FAIL: " + "; ".join(run.failures)
            lines.append(f"- Run {run.run} ({mark})")
            for turn in run.turns:
                lines.extend(_turn_lines(turn))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def report_to_markdown(report: EvalReport) -> str:
    status = "PASS" if report.all_passed else "FAIL"
    lines = [
        f"# Punland model evals — {status}",
        "",
        (
            f"- **Model:** `{report.model}`"
            + (f" · **Judge:** `{report.judge_model}`" if report.judge_model else "")
            + f" · **Cases:** {report.passed_cases}/{len(report.cases)} passed"
            + f" · **Calls:** {report.calls_used}/{report.max_calls}"
            + (" (capped)" if report.capped else "")
        ),
        *(
            [
                f"- **Chat turns:** {lat['turns']:g} · p50 {lat['p50']} s · p90 {lat['p90']} s"
                f" · slowest {lat['max']} s"
            ]
            if (lat := report.latency)
            else []
        ),
        *(
            [
                f"- **NPC Call 1 TTFT (SSE):** {nlat['turns']:g} · p50 {nlat['p50']} s"
                f" · p90 {nlat['p90']} s · slowest {nlat['max']} s"
            ]
            if (nlat := report.npc_latency)
            else []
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
                        lines.extend(_turn_lines(turn))
                elif isinstance(run, SongRunResult) and run.lines:
                    score_part = f" (score={run.score})" if run.score is not None else ""
                    lines.append(f"  - Lyrics{score_part}: {' / '.join(run.lines[:4])}")
            if len(bad_runs) > 3:
                lines.append(f"- … and {len(bad_runs) - 3} more failing run(s)")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"
