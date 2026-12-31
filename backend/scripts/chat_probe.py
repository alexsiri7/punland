"""Time real chat turns against the router, one way of asking for thinking at a time.

    python scripts/chat_probe.py --reps 2 --characters bartender,cop --variants off,low,default

Builds the prompts /dialogue/turn sends for a game that says nothing of its state, so without the
lines that wait on a condition (bundled Tune Story characters, a fresh chat and a mid-chat reply),
posts them to Requesty's chat completions, and prints each variant's wall time, completion tokens
and the line it said. The key is REQUESTY_API_KEY, or none when the cloud
environment's network secret adds it on the way out. Every call is billed: keep --reps small.
"""

import argparse
import asyncio
import json
import os
import statistics
import time

import httpx

from punland_api import config
from punland_api.characters import load_characters, load_hints, load_says
from punland_api.conversation import Conversation, fire_tool, prepare
from punland_api.facts import GameFacts
from punland_api.model import REQUESTY_BASE_URL

VARIANTS: dict[str, dict] = {
    "default": {},
    "off": {"thinking": {"type": "disabled"}},
    "low": {"reasoning_effort": "low"},
    "none": {"reasoning_effort": "none"},
    "output-low": {"output_config": {"effort": "low"}},
}
REPLIES = ["Hi there, what's going on tonight?", "Tell me about yourself."]


# A chat already under way, so the prompt carries history as the game's do (3-4k tokens).
HISTORY = tuple(
    entry
    for n in range(6)
    for entry in (
        {"speaker": "cat", "text": f"Question {n}: what do you think of the music round here?"},
        {"speaker": "character", "text": "Oh, it's loud, love, and getting louder every night."},
    )
)


async def call(
    client: httpx.AsyncClient, model: str, messages: list, extra: dict, tools: list
) -> dict:
    body = {
        "model": model,
        "messages": messages,
        "response_format": {"type": "json_object"},
        "max_tokens": config.TRIGGER_MAX_TOKENS if tools else config.MAX_TOKENS,
        **extra,
    }
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    headers = {}
    if key := os.environ.get("REQUESTY_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    started = time.monotonic()
    res = await client.post(f"{REQUESTY_BASE_URL}/chat/completions", json=body, headers=headers)
    seconds = time.monotonic() - started
    if res.status_code != 200:
        return {"seconds": seconds, "error": f"{res.status_code} {res.text[:200]}"}
    data = res.json()
    usage = data.get("usage") or {}
    choice = (data.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    content = message.get("content") or ""
    if not content and message.get("tool_calls"):
        content = json.dumps({"line": f"(tool call) {message['tool_calls'][0]['function']}"})
    try:
        line = json.loads(content).get("line", "")
    except (ValueError, AttributeError):
        line = f"(not JSON) {content[:80]}"
    return {
        "seconds": seconds,
        "completion": usage.get("completion_tokens"),
        "prompt": usage.get("prompt_tokens"),
        "finish": choice.get("finish_reason"),
        "line": line,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--characters", default="bartender,cop,sheryl-caw")
    parser.add_argument("--variants", default="default,off,low")
    parser.add_argument("--model", default=config.DEFAULT_DIALOGUE_MODEL)
    args = parser.parse_args()
    characters = load_characters()
    says, hints = load_says(), load_hints(characters)
    prompts = []
    for cid in args.characters.split(","):
        for reply, conv in ((REPLIES[0], Conversation()), (REPLIES[1], Conversation(HISTORY))):
            p = prepare(characters[cid], conv, reply, facts=GameFacts(), says=says, hints=hints)
            tools = [fire_tool(p.offered)] if p.offered else []
            prompts.append((cid, p.messages, tools))
    async with httpx.AsyncClient(timeout=30) as client:
        for name in args.variants.split(","):
            results = []
            for _ in range(args.reps):
                for cid, messages, tools in prompts:
                    r = await call(client, args.model, messages, VARIANTS[name], tools)
                    results.append((cid, r))
            ok = [r for _, r in results if "error" not in r]
            print(f"\n== {name} {VARIANTS[name]}: {len(ok)}/{len(results)} answered")
            if ok:
                secs = sorted(r["seconds"] for r in ok)
                toks = [r["completion"] or 0 for r in ok]
                print(
                    f"   seconds p50 {statistics.median(secs):.2f} max {secs[-1]:.2f}; "
                    f"completion tokens median {statistics.median(toks):.0f} max {max(toks)}"
                )
            for cid, r in results[: len(prompts)]:
                shown = r.get("error") or f"[{r['completion']} tok] {r['line'][:110]}"
                print(f"   {cid:12} {r['seconds']:.2f}s p{r.get('prompt')} {shown}")


if __name__ == "__main__":
    asyncio.run(main())
