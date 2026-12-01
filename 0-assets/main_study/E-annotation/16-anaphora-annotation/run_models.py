"""Step 16, pilot, part 2: the pilot items annotated by a language model through OpenRouter.

Each item of data/pilot/items.parquet (pilot_items.py) is sent on its own: the guide and the answer
format (prompts/guide.txt or another guide given with --guide, and prompts/answer_format.txt) as the system message, the item's text as the
user message, temperature 0. The raw answer, the parsed answer, the token counts and the cost that
OpenRouter reports are stored per item in data/pilot/runs/RUN/ITEM.json (RUN: the model's name and
the settings, see run_name), so a run can be stopped and continued and nothing is paid for twice.

The key is read from the environment variable OPENROUTER_SHADOWMOSES_KEY. The texts are public
Reddit comments with their user names; providers that keep prompts for training are excluded unless
--allow-data-collection is given. --budget (US dollars) stops a run before it costs more.

Run: poetry run python 0-assets/main_study/E-annotation/16-anaphora-annotation/run_models.py --model MODEL [--reasoning none]
     [--guide guide_v2.txt] [--limit N] [--budget 2.0] [--workers 8]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pyarrow.parquet as pq
from openai import OpenAI

HERE = Path(__file__).resolve().parent
PILOT = HERE / "data" / "pilot"
KEY_VARIABLE = "OPENROUTER_SHADOWMOSES_KEY"
SENSES = ("poster", "post", "other_person", "overpowered", "other", "unclear")
GENDERS = ("male", "female", "other", "unknown", "unclear")
PRONOUN_FORMS = {  # what an answer may contain under "pronouns", and the pronoun it is counted as
    **dict.fromkeys(("he", "him", "his", "himself"), "he"),
    **dict.fromkeys(("she", "her", "hers", "herself"), "she"),
    **dict.fromkeys(("they", "them", "their", "theirs", "themself", "themselves"), "they"),
    **dict.fromkeys(("it", "its", "itself"), "it"),
}
DOUBLE = re.compile(r"^\(?s\)?/?he$|^(he|him|his|she|her|hers)\s*(/|or)\s*(he|him|his|she|her|hers)$")


def system_prompt(guide: str = "guide.txt") -> str:
    return (HERE / "prompts" / guide).read_text().strip() + "\n\n" + (HERE / "prompts" / "answer_format.txt").read_text().strip()


def run_name(model: str, reasoning: str, prompt: str = "") -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model) + ("" if reasoning == "default" else f"__reasoning-{reasoning}") + (f"__{prompt}" if prompt else "")


def pronoun_class(form: str) -> str | None:
    """he, she, they, it or double for an entry of "pronouns"; None for anything that is not a third-person pronoun."""
    form = form.strip().lower().replace("’", "'")
    form = re.sub(r"'(s|re|d|ll|ve)$", "", form)
    if form in PRONOUN_FORMS:
        return PRONOUN_FORMS[form]
    return "double" if DOUBLE.match(form) else None


def parse(answer: str, tokens: int) -> tuple[dict | None, str]:
    """The answer as a checked object, or None and what is wrong with it."""
    # Models that answer without reasoning sometimes write an object and then a corrected one: the last one counts.
    decoder, objects, position = json.JSONDecoder(), [], 0
    while (start := (answer or "").find("{", position)) >= 0:
        try:
            data, position = decoder.raw_decode(answer, start)
        except json.JSONDecodeError:
            position = start + 1
            continue
        if isinstance(data, dict) and "gender" in data:
            objects.append(data)
    if not objects:
        return None, "no JSON object with an answer"
    data = objects[-1]
    senses = data.get("op", [])
    if not isinstance(senses, list) or any(sense not in SENSES for sense in senses):
        return None, f"op: {senses!r}"
    problem = "" if len(senses) == tokens else f"op has {len(senses)} entries for {tokens} tokens"
    if len(objects) > 1:
        problem = (problem + "; " if problem else "") + f"{len(objects)} objects in the answer, the last one taken"
    senses = (senses + ["unclear"] * tokens)[:tokens]
    gender = data.get("gender")
    if gender not in GENDERS:
        return None, f"gender: {gender!r}"
    pronouns = data.get("pronouns", [])
    if not isinstance(pronouns, list) or not all(isinstance(entry, str) for entry in pronouns):
        return None, f"pronouns: {pronouns!r}"
    other_words = data.get("other_words", [])
    return {"op": senses, "addressed": "yes" if str(data.get("addressed", "")).lower() in ("yes", "true") else "no",
            "pronouns": [entry.strip().lower() for entry in pronouns],
            "other_words": [str(entry) for entry in other_words] if isinstance(other_words, list) else [],
            "gender": gender, "sign": str(data.get("sign") or "") if gender == "unclear" else "", "note": str(data.get("note") or "")}, problem


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", required=True)
    parser.add_argument("--reasoning", default="default", choices=("default", "none", "minimal", "low", "medium", "high"),
                        help="how much the model may reason before answering; default: the model's own setting")
    parser.add_argument("--guide", default="guide.txt", help="the guide in prompts/ (guide.txt, or guide_v2.txt)")
    parser.add_argument("--limit", type=int, help="only the first N items (in item order)")
    parser.add_argument("--budget", type=float, default=2.0, help="stop when the run has cost this much (US dollars)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--max-tokens", type=int, default=2000)
    parser.add_argument("--allow-data-collection", action="store_true")
    args = parser.parse_args()
    if not os.environ.get(KEY_VARIABLE):
        raise SystemExit(f"Set {KEY_VARIABLE} to an OpenRouter key")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ[KEY_VARIABLE], max_retries=4, timeout=180)
    items = sorted(pq.read_table(PILOT / "items.parquet", columns=["item", "tokens", "text"]).to_pylist(), key=lambda item: item["item"])
    if args.limit:
        items = items[:args.limit]
    folder = PILOT / "runs" / run_name(args.model, args.reasoning, "" if args.guide == "guide.txt" else Path(args.guide).stem)
    folder.mkdir(parents=True, exist_ok=True)
    system, lock, spent, stop = system_prompt(args.guide), threading.Lock(), [0.0], threading.Event()
    extra = {"usage": {"include": True}}
    if not args.allow_data_collection:
        extra["provider"] = {"data_collection": "deny"}
    if args.reasoning != "default":
        extra["reasoning"] = {"effort": args.reasoning} if args.reasoning != "none" else {"effort": "none", "enabled": False}

    def annotate(item: dict) -> str:
        path = folder / f"{item['item']}.json"
        if path.exists() and json.loads(path.read_text())["parsed"] is not None:
            return "kept"  # an answer that could not be read is asked for again
        if stop.is_set():
            return "skipped"
        started = time.monotonic()
        try:
            response = client.chat.completions.create(
                model=args.model, temperature=0, max_tokens=args.max_tokens, extra_body=extra,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": item["text"]}])
        except Exception as error:  # noqa: BLE001 (reported, and the item is tried again on the next run)
            return f"error: {type(error).__name__}: {str(error)[:200]}"
        if not response.choices:
            return f"error: no choices: {str(response)[:200]}"
        answer = response.choices[0].message.content or ""
        usage = response.usage.model_dump() if response.usage else {}
        parsed, problem = parse(answer, item["tokens"])
        path.write_text(json.dumps({
            "item": item["item"], "model": response.model, "provider": getattr(response, "provider", None), "answer": answer,
            "parsed": parsed, "problem": problem, "finish_reason": response.choices[0].finish_reason,
            "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
            "cost": usage.get("cost"), "seconds": round(time.monotonic() - started, 2)}, ensure_ascii=False, indent=1))
        with lock:
            spent[0] += usage.get("cost") or 0.0
            if spent[0] >= args.budget:
                stop.set()
        return "done" if parsed else f"unparsed: {problem}"

    with ThreadPoolExecutor(args.workers) as pool:
        results = list(pool.map(annotate, items))
    counts: dict[str, int] = {}
    for result in results:
        counts[result.split(":")[0]] = counts.get(result.split(":")[0], 0) + 1
    for result in sorted({result for result in results if result.startswith("error")})[:5]:
        print(result)
    stored = [json.loads(path.read_text()) for path in folder.glob("P*.json")]
    cost = sum(record["cost"] or 0 for record in stored)
    print(f"{folder.name}: {counts}; stored {len(stored)}, parsed {sum(record['parsed'] is not None for record in stored)}; "
          f"cost of this run ${spent[0]:.4f}, of all stored answers ${cost:.4f}"
          + ("; stopped at the budget" if stop.is_set() else ""))


if __name__ == "__main__":
    main()
