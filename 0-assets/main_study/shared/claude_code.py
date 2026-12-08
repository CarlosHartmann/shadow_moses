"""Asking a Claude model through the Claude Code command line, on the account that is logged in there.

The other way of asking a language model besides openrouter.py. It is for runs on the author's
Claude subscription: a request made this way is not paid per token; it counts towards the limits of
the subscription. What a request would have cost at list prices is reported by the command line
and stored, as a measure of size, not as money spent.

One request per item, and nothing else in it: the command line is called once per item in print
mode with the system prompt of the step in place of its own, without tools, without settings,
skills, MCP servers or a stored session, from an empty folder (so that no CLAUDE.md and no memory
of a project is read). The model sees the system prompt and the item's text. The command line adds
a few hundred tokens of its own to a request (about 830 on 2026-12-05, version 2.1.336).

The command line sometimes makes a second request of its own, to a smaller model (claude-haiku-5-5
in about one request in seven on 2026-12-05, reading about as many tokens as the request itself;
seen where the asked model had reasoned before answering). What it is for is not documented. The
answer is that of the model that was asked: the command line reports the usage of the main request
apart ("usage") from the usage per model ("modelUsage"). Both are stored: prompt_tokens,
completion_tokens and reasoning_tokens are those of the main request, "models" has the tokens per
model, and "cost" is the list price of everything.

ask() has the shape of openrouter.ask: the answers are kept in a folder, one file per item, with
the same fields (model, answer, parsed, problem, prompt_tokens, completion_tokens,
reasoning_tokens, cost, seconds) and "via": "claude-code"; an item whose answer could be read is
not asked again; an answer that could not be read is asked for again on the next run.

The command line: the program `claude`. It is looked for in the environment variable CLAUDE_CODE,
on the PATH, and in the folder of the editor extension (~/.vscode/extensions/anthropic.claude-code-*).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

EFFORTS = ("low", "medium", "high", "xhigh", "max")


def binary() -> str:
    """The path of the command line. Raises SystemExit if there is none."""
    named = os.environ.get("CLAUDE_CODE") or shutil.which("claude")
    if named:
        return named
    bundled = sorted(Path.home().glob(".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude"))
    if bundled:
        return str(bundled[-1])
    raise SystemExit("The Claude Code command line was not found: set CLAUDE_CODE to its path")


def run_name(model: str, effort: str, suffix: str = "") -> str:
    """The name of a run's folder: how it was asked, the model, the effort, and what else tells runs apart."""
    return f"claude-code_{model}__effort-{effort}" + (f"__{suffix}" if suffix else "")


def command(program: str, model: str, system: str, effort: str) -> list[str]:
    """The call for one request; the item's text goes in on standard input."""
    return [program, "--print", "--model", model, "--system-prompt", system, "--effort", effort, "--tools", "", "--strict-mcp-config",
            "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence", "--output-format", "json"]


def record(item: str, output: str, parse: Callable[[str], tuple[dict | None, str]], seconds: float) -> dict:
    """What is stored of one request, from what the command line printed. Raises ValueError if that is no result."""
    try:
        result = json.loads(output)
    except json.JSONDecodeError as error:
        raise ValueError(f"no JSON: {output[:200]!r}") from error
    if not isinstance(result, dict) or result.get("is_error") or "result" not in result:
        raise ValueError(f"no result: {str(result)[:300]}")
    usage = result.get("usage") or {}
    models = {name: {"read": sum(used.get(kind) or 0 for kind in ("inputTokens", "cacheCreationInputTokens", "cacheReadInputTokens")),
                     "written": used.get("outputTokens") or 0} for name, used in sorted((result.get("modelUsage") or {}).items())}
    answer = result["result"] or ""
    parsed, problem = parse(answer)
    return {"item": item, "via": "claude-code", "model": ", ".join(models), "models": models, "answer": answer, "parsed": parsed, "problem": problem,
            "finish_reason": result.get("stop_reason"), "turns": result.get("num_turns"),
            "prompt_tokens": sum(usage.get(name) or 0 for name in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            "completion_tokens": usage.get("output_tokens"), "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "cost": result.get("total_cost_usd"), "seconds": round(seconds, 2)}


def ask(items: list[dict], system: str, parse: Callable[[str], tuple[dict | None, str]], folder: Path, model: str,
        effort: str = "low", budget: float = 2.0, workers: int = 4, timeout: int = 600) -> dict:
    """Ask `model` about every item ({"item": name, "text": what the model reads}); returns counts and sizes.

    budget: stop when the requests of this run would have cost this much at list prices (US dollars).
    """
    program = binary()
    folder.mkdir(parents=True, exist_ok=True)
    lock, spent, tokens, stop = threading.Lock(), [0.0], [0], threading.Event()

    def one(item: dict) -> str:
        path = folder / f"{item['item']}.json"
        if path.exists() and json.loads(path.read_text())["parsed"] is not None:
            return "kept"
        if stop.is_set():
            return "skipped"
        started = time.monotonic()
        try:
            done = subprocess.run(command(program, model, system, effort), input=item["text"], capture_output=True, text=True, timeout=timeout, cwd=empty)
            entry = record(item["item"], done.stdout, parse, time.monotonic() - started)
        except (subprocess.TimeoutExpired, ValueError, OSError) as error:  # reported; the item is asked again on the next run
            return f"error: {type(error).__name__}: {str(error)[:200]}"
        path.write_text(json.dumps(entry, ensure_ascii=False, indent=1))
        with lock:
            spent[0] += entry["cost"] or 0.0
            tokens[0] += sum(used["read"] + used["written"] for used in entry["models"].values())
            if spent[0] >= budget:
                stop.set()
        return "done" if entry["parsed"] is not None else f"unparsed: {entry['problem']}"

    with tempfile.TemporaryDirectory() as empty, ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(one, items))
    counts: dict[str, int] = {}
    for result in results:
        counts[result.split(":")[0]] = counts.get(result.split(":")[0], 0) + 1
    return {"counts": counts, "errors": sorted({result for result in results if result.startswith("error")})[:5],
            "cost of this run": spent[0], "tokens of this run": tokens[0], "stopped at the budget": stop.is_set()}
