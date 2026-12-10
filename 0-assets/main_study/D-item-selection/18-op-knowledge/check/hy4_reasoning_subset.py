"""A check of 2026-12-10: hy4 with reasoning answered only a part of the benchmarks of steps 17b and 18 before its budget ended.

benchmark_models.txt of both steps scores a run on all comments and counts a comment without an
answer as lost, which says little about a run that was stopped. This prints, for both steps, the
figures of hy4 with reasoning on the comments it answered and those of the other runs on exactly
the same comments (step 18: the decided way, with `refer` and `link` by Sonnet), and for step 17b
how the other runs read the comments on which it was cut off. The notes of both steps quote it.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/check/hy4_reasoning_subset.py
"""
import sys
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

M = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(M / "shared"), str(M / "D-item-selection" / "17-op-meaning"), str(M / "D-item-selection" / "18-op-knowledge")]
import openrouter
import op_meaning_models as m17
items = pq.read_table(m17.HERE / "data" / "benchmark" / "items.parquet").to_pylist()
targets = {row[0] for row in duckdb.connect().execute(f"SELECT id FROM read_parquet('{m17.TARGETS}')").fetchall()}
usable = m17.benchmark(items, m17.read_labels(), targets)
runs = {folder.name.split("__prompt")[0]: openrouter.stored(folder) for folder in sorted(m17.RUNS.glob("*")) if folder.is_dir() and not folder.name.endswith("__reserve")}
low = runs["tencent_hy4__reasoning-low__host-deepinfra-fp8"]
answered = {item["item"] for item in usable if item["sent"] and ((low.get(item["item"]) or {}).get("parsed") or {}).get("meanings") and len(low[item["item"]]["parsed"]["meanings"]) == len(item["gold"])}
subset = [item for item in usable if item["item"] in answered]
cut = [item["item"] for item in usable if item["sent"] and item["item"] in low and item["item"] not in answered]
print(f"17b: hy4 low answered {len(answered)} comments readably; cut off or unusable: {len(cut)}; never asked: {sum(item['sent'] for item in usable) - len(answered) - len(cut)}")
for name in ("tencent_hy4__reasoning-low__host-deepinfra-fp8", "tencent_hy4__reasoning-none__host-deepinfra-fp8", "tencent_hy4-flash__reasoning-low__host-deepinfra-fp8", "z-ai_glm-5.4__reasoning-low__host-nebius-fp8", "openai_gpt-6.1-terra__reasoning-low", "anthropic_claude-sonnet-5.5__reasoning-low"):
    r = m17.score(subset, runs[name])
    print(f"  {name[:52]:52} tokens {r['tokens same']} of {r['tokens']}; dropped wrongly {len(r['dropped wrongly'])} of {r['poster comments']}; kept wrongly {len(r['kept wrongly'])} of {r['other comments']}; other_person {r['other_person found']} of {r['other_person tokens']}")
# how the other runs do on the comments where hy4 low was cut off
hard = [item for item in usable if item["item"] in cut]
for name in ("z-ai_glm-5.4__reasoning-low__host-nebius-fp8", "openai_gpt-6.1-terra__reasoning-low", "tencent_hy4__reasoning-none__host-deepinfra-fp8"):
    r = m17.score(hard, runs[name]); print(f"  on the {len(hard)} cut off: {name[:40]} tokens {r['tokens same']} of {r['tokens']}")

import op_knowledge_models as m18, op_knowledge_links
pages = m18.page_items(); labels = m18.gold(); scored = [item for item in pages if item["item"] in labels]
def stored(question, start):
    folder = next(f for f in sorted((m18.RUNS / question).glob("*")) if f.name.startswith(start) and f.name.endswith(m18.prompt_mark(question)))
    return openrouter.stored(folder)
link = stored("link", "anthropic_claude-sonnet-5.5"); refer = stored("refer", "anthropic_claude-sonnet-5.5"); seen = m18.looked(scored, link)
def entries(shown, names, only=None):
    out = []
    for item in scored:
        if only is not None and item["item"] not in only: continue
        name = item["known"]["name"]
        out.append({"item": item["item"], **{f: labels[item["item"]][f] for f in ("gender", "sign", "username", "link")}, "known": item["known"],
                    "shown": ((shown.get(item["item"]) or {}).get("parsed") or {}).get("shown"),
                    "name": ((names.get(m18.file_name(name)) or {}).get("parsed") or {}).get("username") if name else "none",
                    "looked": seen[item["item"]], "refer": ((refer.get(item["item"]) or {}).get("parsed") or {}).get("refer")})
    return out
models = {"hy4 low": "tencent_hy4__reasoning-low", "hy4 none": "tencent_hy4__reasoning-none", "terra": "openai_gpt-6.1-terra", "glm": "z-ai_glm", "sonnet": "anthropic_claude-sonnet-5.5__reasoning-low__host"}
full = m18.score(entries(stored("shown", models["hy4 low"]), stored("username", models["hy4 low"])), False, True, True)
have = {e["item"] for e in entries(stored("shown", models["hy4 low"]), stored("username", models["hy4 low"]))} - set(full["no answer"])
print(f"18: hy4 low has an answer for {len(have)} of {len(scored)} comments (decided way, refer and link by Sonnet)")
for label, start in models.items():
    r = m18.score(entries(stored("shown", start), stored("username", start), have), False, True, True)
    print(f"  {label:9} scored {r['scored']}: called unknown {r['unknown kept'] + len(r['unknown wrongly'])}, right {r['unknown kept']} of {r['unknown']}, wrongly {len(r['unknown wrongly'])}; user name {r['names same']} of {r['names']}")
