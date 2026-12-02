"""Asking a language model through OpenRouter: one request per item, every answer kept in a file.

The key is read from the environment variable KEY_VARIABLE. A run is a folder with one JSON file
per item (the answer as it came, what was read from it, tokens, cost, time). An item whose answer
is there and could be read is not asked again, so a run can be stopped and taken up again; it
stops by itself when it has cost `budget` US dollars.

Providers that keep prompts for training are excluded unless allow_data_collection is set.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

KEY_VARIABLE = "OPENROUTER_SHADOWMOSES_KEY"
REASONING = ("default", "none", "minimal", "low", "medium", "high")


def run_name(model: str, reasoning: str = "default", suffix: str = "") -> str:
    """The folder name of a run: the model, how much it may reason, and what else tells runs apart."""
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", model) + ("" if reasoning == "default" else f"__reasoning-{reasoning}")
    return name + (f"__{suffix}" if suffix else "")


def last_object(answer: str) -> dict | None:
    """The last JSON object in an answer (models sometimes write a first attempt and then a corrected one)."""
    decoder, found, place = json.JSONDecoder(), None, 0
    while (place := answer.find("{", place)) >= 0:
        try:
            value, end = decoder.raw_decode(answer, place)
        except json.JSONDecodeError:
            place += 1
            continue
        if isinstance(value, dict):
            found = value
        place = end
    return found


def ask(items: list[dict], system: str, parse: Callable[[str], tuple[dict | None, str]], folder: Path, model: str,
        reasoning: str = "default", budget: float = 2.0, workers: int = 8, max_tokens: int = 500,
        allow_data_collection: bool = False) -> dict:
    """Ask `model` about every item ({"item": name, "text": what the model reads}); returns counts and costs.

    parse(answer) gives what was read from an answer (None if it could not be read) and a remark.
    """
    from openai import OpenAI
    if not os.environ.get(KEY_VARIABLE):
        raise SystemExit(f"Set {KEY_VARIABLE} to an OpenRouter key")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ[KEY_VARIABLE], max_retries=4, timeout=180)
    folder.mkdir(parents=True, exist_ok=True)
    lock, spent, stop = threading.Lock(), [0.0], threading.Event()
    extra: dict = {"usage": {"include": True}}
    if not allow_data_collection:
        extra["provider"] = {"data_collection": "deny"}
    if reasoning != "default":
        extra["reasoning"] = {"effort": reasoning} if reasoning != "none" else {"effort": "none", "enabled": False}

    def one(item: dict) -> str:
        path = folder / f"{item['item']}.json"
        if path.exists() and json.loads(path.read_text())["parsed"] is not None:
            return "kept"
        if stop.is_set():
            return "skipped"
        started = time.monotonic()
        try:
            response = client.chat.completions.create(
                model=model, temperature=0, max_tokens=max_tokens, extra_body=extra,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": item["text"]}])
        except Exception as error:  # noqa: BLE001 (reported; the item is asked again on the next run)
            return f"error: {type(error).__name__}: {str(error)[:200]}"
        if not response.choices:
            return f"error: no choices: {str(response)[:200]}"
        answer = response.choices[0].message.content or ""
        usage = response.usage.model_dump() if response.usage else {}
        parsed, problem = parse(answer)
        path.write_text(json.dumps({
            "item": item["item"], "model": response.model, "provider": getattr(response, "provider", None), "answer": answer,
            "parsed": parsed, "problem": problem, "finish_reason": response.choices[0].finish_reason,
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cost": usage.get("cost"), "seconds": round(time.monotonic() - started, 2)}, ensure_ascii=False, indent=1))
        with lock:
            spent[0] += usage.get("cost") or 0.0
            if spent[0] >= budget:
                stop.set()
        return "done" if parsed is not None else f"unparsed: {problem}"

    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(one, items))
    counts: dict[str, int] = {}
    for result in results:
        counts[result.split(":")[0]] = counts.get(result.split(":")[0], 0) + 1
    return {"counts": counts, "errors": sorted({result for result in results if result.startswith("error")})[:5],
            "cost of this run": spent[0], "stopped at the budget": stop.is_set()}


def stored(folder: Path) -> dict[str, dict]:
    """The records of a run, by item."""
    return {path.stem: json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))}
