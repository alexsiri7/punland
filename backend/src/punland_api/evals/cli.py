"""The `punland-evals` CLI: validate eval cases (`--dry-run`) or run them against the model."""

from __future__ import annotations

import argparse
import asyncio
import fnmatch
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from ..characters import (
    Character,
    HintLadder,
    Says,
    acts_hints_from_content,
    attach_deals,
    attach_gives_hints,
    collect_hints,
    deals_from_content,
    gives_hints_from_content,
    load_characters,
    load_hints,
    load_says,
    says_from,
)
from ..config import Settings
from ..model import Model, RequestyModel, model_from_settings
from .loader import (
    DialogueCase,
    EvalCase,
    EvalLoadError,
    SongCase,
    default_content_dir,
    default_evals_dir,
    load_cases,
    write_eval_states,
)
from .report import report_to_json, report_to_markdown, transcript_markdown
from .runner import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_MAX_CALLS,
    DEFAULT_MAX_SECONDS,
    MAX_ALLOWED_CALLS,
    run_suite,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="punland-evals",
        description="Validate or run Tune Story (Punland) dialogue and song model evals.",
    )
    parser.add_argument(
        "--evals-dir",
        type=Path,
        default=None,
        help="Directory containing <character>/*.yaml and song/*.yaml (default: backend/evals).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate all eval cases (including song cases) without calling the model.",
    )
    parser.add_argument(
        "--write-states",
        action="store_true",
        help="Write each dialogue eval case's YAML state into evals/plans.json for vitest.",
    )
    parser.add_argument(
        "--filter",
        dest="filters",
        action="append",
        default=[],
        help="Run only cases whose id matches this substring or glob (repeatable).",
    )
    parser.add_argument(
        "--max-calls",
        type=int,
        default=DEFAULT_MAX_CALLS,
        help=(
            f"Hard cap on total model calls across the run "
            f"(default: {DEFAULT_MAX_CALLS}, max: {MAX_ALLOWED_CALLS})."
        ),
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=None,
        help="Override the number of runs per case.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override the configured dialogue/song model name.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Write the JSON report to this path.",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=None,
        help="Write the Markdown report to this path.",
    )
    parser.add_argument(
        "--max-seconds",
        type=float,
        default=DEFAULT_MAX_SECONDS,
        help="Fail a chat turn slower than this, unless its case sets maxSeconds.",
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        help=(
            "Also ask a judge model to review each chat turn's line and options "
            f"(one call a turn; default model: {DEFAULT_JUDGE_MODEL})."
        ),
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default=DEFAULT_JUDGE_MODEL,
        help=f"Requesty model ID for --judge verdicts (default: {DEFAULT_JUDGE_MODEL}).",
    )
    parser.add_argument(
        "--transcripts-out",
        type=Path,
        default=None,
        help="Write every chat turn (line, options, time, verdict) as Markdown to this path.",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Exit 0 even if eval cases fail; still exit non-zero on harness or input errors.",
    )
    return parser


def _matches_filters(case_id: str, filters: Sequence[str]) -> bool:
    if not filters:
        return True
    return any(f in case_id or fnmatch.fnmatchcase(case_id, f) for f in filters)


def _estimate_calls(
    cases: Sequence[EvalCase], runs_override: int | None, *, judge: bool = False
) -> int:
    total = 0
    for case in cases:
        runs = runs_override if runs_override is not None else case.runs
        if isinstance(case, DialogueCase):
            # Trigger turns can make two calls (tool call + follow-up line).
            per_run = len(case.lines) + (1 if case.fires or any(t.fires for t in case.lines) else 0)
            if judge:
                per_run += len(case.lines)
        else:
            per_run = 2 if case.reorder_within is not None else 1
        total += runs * per_run
    return total


def _load_eval_characters() -> dict[str, Character]:
    """Load character sheets, attaching deals/givesHints from frontend content if not packaged."""
    chars = load_characters()
    if any(c.deals for c in chars.values()):
        return chars
    chars_path = default_content_dir() / "characters.json"
    if chars_path.is_file():
        data = json.loads(chars_path.read_text(encoding="utf-8"))
        chars = attach_deals(chars, deals_from_content(data, str(chars_path)))
        chars = attach_gives_hints(chars, gives_hints_from_content(data, str(chars_path)))
    return chars


def _load_eval_says() -> tuple[Says, ...]:
    """Load game-wide `says`, falling back to frontend content if not yet packaged."""
    loaded = load_says()
    if loaded:
        return loaded
    says_path = default_content_dir() / "says.json"
    if says_path.is_file():
        return says_from(json.loads(says_path.read_text(encoding="utf-8")), str(says_path))
    return ()


def _load_eval_hints(characters: dict[str, Character]) -> tuple[HintLadder, ...]:
    """Load goal and deal hint ladders, falling back to frontend content if not yet packaged."""
    loaded = load_hints(characters)
    if loaded:
        return loaded
    acts_path = default_content_dir() / "acts.json"
    if acts_path.is_file():
        goal_hints, goal_names = acts_hints_from_content(
            json.loads(acts_path.read_text(encoding="utf-8")), str(acts_path)
        )
        return collect_hints(goal_hints, characters, goal_names)
    return ()


def main(
    argv: Sequence[str] | None = None,
    *,
    model: Model | None = None,
    judge_model: Model | None = None,
    characters: dict[str, Character] | None = None,
    says: tuple[Says, ...] | None = None,
    hints: tuple[HintLadder, ...] | None = None,
) -> int:
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.max_calls < 0 or args.max_calls > MAX_ALLOWED_CALLS:
        print(
            f"punland-evals: --max-calls must be between 0 and {MAX_ALLOWED_CALLS}",
            file=sys.stderr,
        )
        return 2
    if args.runs is not None and args.runs < 1:
        print("punland-evals: --runs must be >= 1", file=sys.stderr)
        return 2

    evals_dir = args.evals_dir if args.evals_dir is not None else default_evals_dir()
    if args.write_states:
        try:
            plans_path = write_eval_states(evals_dir)
        except EvalLoadError as exc:
            print(
                f"punland-evals: failed to write states ({len(exc.errors)} error(s)):",
                file=sys.stderr,
            )
            for err in exc.errors:
                print(f"  - {err}", file=sys.stderr)
            return 2
        print(f"punland-evals: wrote states to {plans_path}")
        return 0
    loaded_characters = characters if characters is not None else _load_eval_characters()

    try:
        all_cases = load_cases(evals_dir, loaded_characters)
    except EvalLoadError as exc:
        print(f"punland-evals: validation failed ({len(exc.errors)} error(s)):", file=sys.stderr)
        for err in exc.errors:
            print(f"  - {err}", file=sys.stderr)
        return 2

    cases = [c for c in all_cases if _matches_filters(c.id, args.filters)]
    if not cases:
        print(f"punland-evals: no eval cases matched in {evals_dir}", file=sys.stderr)
        return 2

    dialogue_count = sum(1 for c in cases if isinstance(c, DialogueCase))
    song_count = sum(1 for c in cases if isinstance(c, SongCase))
    estimated = _estimate_calls(cases, args.runs, judge=args.judge)

    if args.dry_run:
        judge_note = f", judge {args.judge_model}" if args.judge else ""
        print(
            f"punland-evals: dry-run OK — {len(cases)} case(s) valid "
            f"({dialogue_count} dialogue, {song_count} song; ~{estimated} calls estimated, "
            f"cap {args.max_calls}{judge_note})."
        )
        for case in cases:
            runs = args.runs if args.runs is not None else case.runs
            kind = "song" if isinstance(case, SongCase) else "dialogue"
            print(f"  - [{kind}] {case.id} (runs={runs}, pass>={case.pass_rate:.0%})")
        return 0

    settings = Settings.from_env()
    if args.model:
        settings = replace(settings, dialogue_model=args.model)

    if model is None:
        if not settings.requesty_api_key:
            print(
                "punland-evals: REQUESTY_API_KEY is not set; "
                "set it to run real-model evals or pass --dry-run to validate cases.",
                file=sys.stderr,
            )
            return 2
        active_model: Model = model_from_settings(settings)
    else:
        active_model = model

    active_judge_model: Model | None = None
    if args.judge:
        if judge_model is not None:
            active_judge_model = judge_model
        elif model is not None:
            active_judge_model = model
        else:
            active_judge_model = RequestyModel(
                settings.requesty_api_key, args.judge_model, effort="", timeout=60
            )

    loaded_says = says if says is not None else _load_eval_says()
    loaded_hints = hints if hints is not None else _load_eval_hints(loaded_characters)

    report = asyncio.run(
        run_suite(
            cases,
            loaded_characters,
            active_model,
            model_name=settings.dialogue_model,
            max_calls=args.max_calls,
            runs_override=args.runs,
            max_seconds=args.max_seconds,
            judge=args.judge,
            judge_model=active_judge_model,
            judge_model_name=args.judge_model if args.judge else None,
            says=loaded_says,
            hints=loaded_hints,
        )
    )

    markdown = report_to_markdown(report)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(report_to_json(report), encoding="utf-8")
    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(markdown, encoding="utf-8")

    if args.transcripts_out is not None:
        args.transcripts_out.parent.mkdir(parents=True, exist_ok=True)
        args.transcripts_out.write_text(transcript_markdown(report), encoding="utf-8")

    print(markdown, end="")
    if args.report_only or report.all_passed:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
