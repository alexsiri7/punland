"""Model-eval harness for Tune Story (Punland) dialogue and song composition."""

from .cli import main
from .loader import (
    DialogueCase,
    DialogueTurnSpec,
    EvalCase,
    EvalLoadError,
    MemorySpec,
    ScoreBand,
    SongCase,
    default_evals_dir,
    load_cases,
)
from .report import report_to_dict, report_to_json, report_to_markdown
from .runner import (
    DEFAULT_MAX_CALLS,
    CallCapReached,
    CappedModel,
    CaseResult,
    DialogueRunResult,
    EvalReport,
    ParsedSongOutput,
    SongRunResult,
    TurnResult,
    parse_song_eval_output,
    run_case,
    run_suite,
)

__all__ = [
    "CallCapReached",
    "CappedModel",
    "CaseResult",
    "DEFAULT_MAX_CALLS",
    "DialogueCase",
    "DialogueRunResult",
    "DialogueTurnSpec",
    "EvalCase",
    "EvalLoadError",
    "EvalReport",
    "MemorySpec",
    "ParsedSongOutput",
    "ScoreBand",
    "SongCase",
    "SongRunResult",
    "TurnResult",
    "default_evals_dir",
    "load_cases",
    "main",
    "parse_song_eval_output",
    "report_to_dict",
    "report_to_json",
    "report_to_markdown",
    "run_case",
    "run_suite",
]
