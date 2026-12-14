"""Step 18 on the benchmark, the third way of treating links: a model that looks at what a link shows and may look things up.

The author opens the links of a post and may look things up (guide.txt); a method that reads only
the text cannot (op_knowledge_models.py: "links ignored", "links set aside"). Here a model gets,
besides the text, the images that the addresses of the post lead to, and tools to search the web
and to open a page. It decides one thing, the question `link` (prompts/link.txt): what the link, or
a lookup, shows about the gender of the post's author. op_knowledge_models.py puts this answer
together with the others and scores it ("links looked at").

Which posts are asked about: those with an address (the "Link:" line, or addresses in the content),
and those whose author or content is deleted (the case for which the guide names a lookup).

Which addresses are not looked at, by a rule and before anything is retrieved: those of a post that
is marked over 18 (as step 14 has it, in its data/screen.parquet). The screen of step 14 read the
text of the discussions and not what their links show: an explicit image can show somebody under
18 without the text saying so. No request is made for such a post, and its link counts as not
looked at (unclear, media). The links of a post in a subreddit for teenagers that is not marked
over 18 are looked at like any other (the author, 2026-12-09; until then the rule left them out as
well). A post that is both was taken out by step 14.

`fetch`: retrieves every other address once and writes data/links/links.tsv (gitignored, like the
images next to it): per address its kind and, for an image, the file that is sent (the first frame,
at most 1,568 pixels wide or high, as JPEG) and the SHA-256 of what was downloaded.
- image: the address gives an image. A page of imgur is taken as its image.
- gone: the address answers that it does not exist (or imgur shows its "removed" image) and the
  Wayback Machine has no copy; with a copy, the kind is image and the note names the copy.
- video, page: nothing is downloaded; the model gets the address and may open it with its tools.
- failed: no answer that could be used (the note says which).
- not looked at: by the rule above.
An address that has a row is not retrieved again (--again does, for all or for the items named).
Of an album of imgur only the first image is taken. imgur answers this machine only through the
author's VPN.

`ask`: one request per post through OpenRouter's Responses API (it needs
OPENROUTER_SHADOWMOSES_KEY and costs money: --budget), with the tools openrouter:web_search and
openrouter:web_fetch, at most --lookups uses of them together. The answers are kept in
data/models/link/RUN/ITEM.json like those of the other questions; an item with a readable answer
is not asked again.

--host fixes the endpoint that answers, as for the other questions (since 2026-12-12; the runs of
2026-12-09 had none). What a search returns and what a page shows change, and links go, so this
question cannot be repeated exactly whatever is fixed; the stored answers are the record.

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/op_knowledge_links.py fetch
     poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/op_knowledge_links.py ask --model MODEL [--reasoning low] [--host HOST] [--budget 2]
     poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/op_knowledge_models.py score
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import op_knowledge_models as models  # noqa: E402
import openrouter  # noqa: E402
from steps import step_dir  # noqa: E402

FOLDER = HERE / "data" / "links"
TABLE = FOLDER / "links.tsv"
SCREEN = step_dir("14") / "data" / "screen.parquet"
COLUMNS = ["item", "address", "kind", "note", "file", "sha256"]
MOST = 3            # addresses of one post that are looked at
SIDE = 1568         # pixels: the longer side of an image that is sent
ADDRESS = re.compile(r"https?://[^\s<>\"`\[\]()]+")
VIDEO = re.compile(r"(?:^|\.)(?:v\.redd\.it|youtube\.com|youtu\.be|gfycat\.com|twitch\.tv|vimeo\.com|streamable\.com)$")
IMGUR_PAGE = re.compile(r"^/(?:(?:a|gallery)/)?(\w{5,})(?:\.\w+)?/?$")
AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
ENDPOINT = "https://openrouter.ai/api/v1/responses"


def addresses(post: str) -> list[str]:
    """The addresses of a rendered post: that of its "Link:" line first, then those in its content; each once, at most MOST."""
    link = re.search(r"^Link: (\S+)", post, flags=re.M)
    content = re.search(r"^Content: (.*)", post, flags=re.M | re.S)
    found = ([link.group(1)] if link else []) + [address.replace("\\", "").rstrip(".,;:!?'*~") for address in ADDRESS.findall(content.group(1) if content else "")]
    return list(dict.fromkeys(found))[:MOST]


def host(address: str) -> str:
    return (urlsplit(address).hostname or "").removeprefix("www.")


def asked(known: dict, found: list[str]) -> bool:
    """Whether the question `link` is put for a post: it has an address, or its author or content is deleted."""
    return bool(found) or known["content gone"] or known["name"] is None


def for_sending(data: bytes) -> bytes:
    """An image as it is sent: the first frame, at most SIDE pixels wide or high, as JPEG."""
    from PIL import Image
    picture = Image.open(io.BytesIO(data))
    picture.seek(0)
    picture = picture.convert("RGB")
    picture.thumbnail((SIDE, SIDE))
    out = io.BytesIO()
    picture.save(out, "JPEG", quality=85)
    return out.getvalue()


def is_image(response) -> bool:
    return response.status_code == 200 and response.headers.get("content-type", "").startswith("image/") and "removed" not in str(response.url)


def archived(address: str, client) -> tuple[str, str, bytes | None] | None:
    """The copy of an address in the Wayback Machine, if it has one: as an image, or as a page that the model may open."""
    import httpx
    try:   # first a copy that the archive holds as an image
        listed = client.get("https://web.archive.org/cdx/search/cdx", params={"url": address, "output": "json", "limit": "1", "fl": "timestamp",
                                                                              "filter": ["statuscode:200", "mimetype:image/.*"]}).json()
        if len(listed) > 1:
            image = client.get(f"https://web.archive.org/web/{listed[1][0]}im_/{address}")
            if is_image(image):
                return "image", f"gone; copy of the Wayback Machine of {listed[1][0][:8]}", image.content
    except (httpx.HTTPError, ValueError):
        pass
    try:   # then its closest copy of any kind
        copy = client.get("https://archive.org/wayback/available", params={"url": address}).json().get("archived_snapshots", {}).get("closest")
        if not copy or not copy.get("available"):
            return None
        image = client.get(f"https://web.archive.org/web/{copy['timestamp']}im_/{address}")
    except (httpx.HTTPError, ValueError):
        return None
    if is_image(image):
        return "image", f"gone; copy of the Wayback Machine of {copy['timestamp'][:8]}", image.content
    return "page", f"gone; the Wayback Machine has a copy of {copy['timestamp'][:8]}: https://web.archive.org/web/{copy['timestamp']}/{address}", None


def retrieve(address: str, client) -> tuple[str, str, bytes | None]:
    """What an address gives: its kind, a note and, for an image, what was downloaded."""
    import httpx
    name = host(address)
    if VIDEO.search(name):
        return "video", "", None
    wanted, page = address, IMGUR_PAGE.match(urlsplit(address).path)
    if name in ("imgur.com", "m.imgur.com") and page:
        wanted = f"https://i.imgur.com/{page.group(1)}.jpg"
    try:
        response = client.get(wanted)
        if wanted != address and not is_image(response):   # an album of imgur: the image that its page names
            html = client.get(address, headers={"Accept": "text/html"})
            named = re.search(r'property="og:image"[^>]*content="([^"?]+)', html.text) if html.status_code == 200 else None
            response = client.get(named.group(1)) if named else html
    except httpx.HTTPError as error:
        return archived(address, client) or (("gone", "no such host", None) if isinstance(error, httpx.ConnectError) else ("failed", f"{type(error).__name__}: {str(error)[:120]}", None))
    if is_image(response):
        return "image", "" if wanted == address else f"taken from {response.url}", response.content
    if response.status_code == 200 and "removed" not in str(response.url):
        return "page", "", None
    if response.status_code in (401, 403, 429):
        return "page", f"status {response.status_code} for this script", None
    gone = response.status_code in (404, 410) or "removed" in str(response.url)
    return archived(address, client) or (("gone", f"status {response.status_code}" if response.status_code != 200 else "removed", None) if gone
                                          else ("failed", f"status {response.status_code}", None))


def read_table() -> list[dict]:
    if not TABLE.exists():
        return []
    with TABLE.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def write_table(rows: list[dict]) -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    with TABLE.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def page_items() -> list[dict]:
    """The comments of the author's page with the addresses of their posts and the discussion they are shown in."""
    import annotate_knowledge
    items = []
    for entry in annotate_knowledge.task()["items"]:
        post, earlier = entry["panes"][0]["text"], entry["panes"][1]["text"]
        items.append({"item": entry["id"], "post": post, "earlier": earlier, "known": models.facts(post), "addresses": addresses(post),
                      "discussion": re.match(r"Discussion: (\S+)", entry["panes"][3]["text"]).group(1)})
    return items


def not_looked_at(items: list[dict]) -> dict[str, str]:
    """Per item whose links are not looked at, the reason (the mark of step 14's screen)."""
    import duckdb
    wanted = ", ".join(f"'{item['discussion']}'" for item in items)
    adult = dict(duckdb.connect().execute(f"SELECT discussion_id, over_18 FROM read_parquet('{SCREEN}') WHERE discussion_id IN ({wanted})").fetchall())
    return reasons_for(items, adult)


def reasons_for(items: list[dict], adult: dict[str, bool]) -> dict[str, str]:
    """adult: per discussion of the screen whether its post is marked over 18."""
    reasons = {}
    for item in items:
        if item["discussion"] not in adult:
            reasons[item["item"]] = "the discussion is not in the screen of step 14"
        elif adult[item["discussion"]]:
            reasons[item["item"]] = "the post is marked over 18"
    return reasons


def fetch(again: list[str] | None = None) -> None:
    """again: None keeps every row that is there; a list retrieves its items again (all items if it is empty)."""
    import httpx
    items = [item for item in page_items() if item["addresses"]]
    reasons = not_looked_at(items)
    have = {(row["item"], row["address"]): row for row in read_table() if again is None or (again and row["item"] not in again)}
    rows = []
    with httpx.Client(follow_redirects=True, timeout=40, headers={"User-Agent": AGENT, "Accept": "image/webp,image/png,image/jpeg,image/gif,*/*;q=0.5"}) as client:
        for item in items:
            for place, address in enumerate(item["addresses"], start=1):
                row = have.get((item["item"], address))
                if row is None and item["item"] in reasons:
                    row = {"kind": "not looked at", "note": reasons[item["item"]], "file": "", "sha256": ""}
                elif row is None:
                    kind, note, data = retrieve(address, client)
                    row = {"kind": kind, "note": note, "file": "", "sha256": ""}
                    if data:
                        try:
                            sent = for_sending(data)
                        except Exception as error:  # noqa: BLE001 (not an image that can be read)
                            row.update(kind="failed", note=f"{type(error).__name__}: {str(error)[:120]}")
                        else:
                            row.update(file=f"{item['item']}_{place}.jpg", sha256=hashlib.sha256(data).hexdigest())
                            FOLDER.mkdir(parents=True, exist_ok=True)
                            (FOLDER / row["file"]).write_bytes(sent)
                    print(f"{item['item']}  {row['kind']:<8}  {address}  {row['note']}", flush=True)
                rows.append({"item": item["item"], "address": address, **{column: row[column] for column in COLUMNS[2:]}})
                write_table(rows)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    print(f"{len(rows)} addresses of {len(items)} posts: " + ", ".join(f"{kind} {count}" for kind, count in sorted(counts.items())) + f"; {TABLE}")


def what_is_sent(item: dict, rows: list[dict]) -> tuple[str, list[str]]:
    """The text of a request and the files of its images, in the order in which the text names them."""
    lines, files = [], []
    for place, row in enumerate(rows, start=1):
        if row["kind"] == "image":
            files.append(row["file"])
            said = f"an image, attached as image {len(files)}" + (f" ({row['note']})" if row["note"].startswith("gone") else "")
        elif row["kind"] == "video":
            said = "a video; it was not retrieved and cannot be watched here"
        elif row["kind"] == "page":
            said = "a page; it was not retrieved" + (f" ({row['note']})" if row["note"].startswith("gone") else "")
        elif row["kind"] == "gone":
            said = "gone: the address no longer exists, and the Wayback Machine has no copy"
        else:
            said = f"could not be retrieved ({row['note']})"
        lines.append(f"{place}. {row['address']}: {said}")
    gone = [what for what, yes in (("the author of the post is deleted", item["known"]["name"] is None), ("the content of the post is deleted or removed", item["known"]["content gone"])) if yes]
    text = (models.shown_text(item["post"], item["earlier"]) + "\n\n=====\nThe addresses of the post and what was retrieved from them:\n"
            + ("\n".join(lines) if lines else "The post has no address.") + ("\n\nNote: " + "; ".join(gone) + "." if gone else ""))
    return text, files


def parse(answer: str) -> tuple[dict | None, str]:
    found = openrouter.last_object(answer) or {}
    if found.get("link") not in models.LINKS:
        return None, f"no answer among {', '.join(models.LINKS)}: {str(found.get('link'))[:60]}"
    return {"link": found["link"], "why": str(found.get("reason") or "")[:300]}, ""


def answer_of(response: dict) -> tuple[str, list[dict]]:
    """The text of a response of the Responses API, and what else it holds without the parts that only the provider can read: the uses of a tool, the reasoning."""
    texts, others = [], []
    for part in response.get("output") or []:
        if part.get("type") == "message":
            texts += [piece.get("text", "") for piece in part.get("content") or [] if piece.get("type") == "output_text"]
        else:
            others.append({key: value for key, value in part.items() if key not in ("encrypted_content", "signature", "id")})
    return "\n".join(texts), others


def uses(others: list[dict]) -> int:
    """How often a tool was used in a response."""
    return sum(str(part.get("type", "")).startswith("openrouter:") for part in others)


def ask(model: str, reasoning: str, budget: float, workers: int, lookups: int, max_tokens: int, host: str = "") -> None:
    import httpx
    if not os.environ.get(openrouter.KEY_VARIABLE):
        raise SystemExit(f"Set {openrouter.KEY_VARIABLE} to an OpenRouter key")
    system = (HERE / "prompts" / "link.txt").read_text().strip()
    folder = models.RUNS / "link" / openrouter.run_name(model, reasoning, "prompt-" + hashlib.md5(system.encode()).hexdigest()[:8], host)
    folder.mkdir(parents=True, exist_ok=True)
    table: dict[str, list[dict]] = {}
    for row in read_table():
        table.setdefault(row["item"], []).append(row)
    items = [item for item in page_items() if asked(item["known"], item["addresses"])]
    missing = [item["item"] for item in items if item["addresses"] and len(table.get(item["item"], [])) != len(item["addresses"])]
    if missing:
        raise SystemExit(f"Run fetch first: no rows in {TABLE} for {', '.join(missing[:8])}")
    items = [item for item in items if not any(row["kind"] == "not looked at" for row in table.get(item["item"], []))]
    lock, spent, stop = threading.Lock(), [0.0], threading.Event()
    client = httpx.Client(timeout=300, headers={"Authorization": f"Bearer {os.environ[openrouter.KEY_VARIABLE]}"})

    def one(item: dict) -> str:
        path = folder / f"{item['item']}.json"
        if path.exists() and json.loads(path.read_text())["parsed"] is not None:
            return "kept"
        if stop.is_set():
            return "skipped"
        text, files = what_is_sent(item, table.get(item["item"], []))
        content = [{"type": "input_text", "text": text}] + [
            {"type": "input_image", "detail": "auto", "image_url": "data:image/jpeg;base64," + base64.b64encode((FOLDER / file).read_bytes()).decode()} for file in files]
        body = {"model": model, "instructions": system, "input": [{"type": "message", "role": "user", "content": content}], "max_output_tokens": max_tokens,
                "max_tool_calls": lookups, "provider": openrouter.provider(host),
                "tools": [{"type": "openrouter:web_search", "parameters": {"max_results": 5}}, {"type": "openrouter:web_fetch", "parameters": {"max_content_tokens": 6000}}]}
        if reasoning != "default":
            body["reasoning"] = {"effort": reasoning}
        started = time.monotonic()
        try:
            reply = client.post(ENDPOINT, json=body)
            response = reply.json()
        except (httpx.HTTPError, ValueError) as error:
            return f"error: {type(error).__name__}: {str(error)[:200]}"
        if reply.status_code != 200 or response.get("error"):
            return f"error: status {reply.status_code}: {json.dumps(response.get('error') or response)[:300]}"
        answer, others = answer_of(response)
        usage = response.get("usage") or {}
        parsed, problem = parse(answer)
        path.write_text(json.dumps({
            "item": item["item"], "model": response.get("model"), "provider": response.get("provider"), "host": host, "answer": answer, "parsed": parsed, "problem": problem, "status": response.get("status"),
            "images": files, "tool uses": uses(others), "searches": (usage.get("server_tool_use_details") or {}).get("web_search_requests"), "output": others,
            "prompt_tokens": usage.get("input_tokens"), "completion_tokens": usage.get("output_tokens"),
            "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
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
    print(f"link/{folder.name}: {len(items)} requests; {counts}; cost of this run ${spent[0]:.4f}" + ("; stopped at the budget" if stop.is_set() else ""))
    for error in sorted({result for result in results if result.startswith(("error", "unparsed"))})[:8]:
        print(error)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    fetching = commands.add_parser("fetch")
    fetching.add_argument("--again", nargs="*", metavar="ITEM", help="retrieve also the addresses that have a row: those of the items named, or all")
    asking = commands.add_parser("ask")
    asking.add_argument("--model", required=True)
    asking.add_argument("--reasoning", default="default", choices=openrouter.REASONING)
    asking.add_argument("--budget", type=float, default=1.0, help="stop when the run has cost this much (US dollars)")
    asking.add_argument("--workers", type=int, default=6)
    asking.add_argument("--host", default="", help="the one endpoint that may answer (shared/openrouter.py); the runs of 2026-12-09 had none")
    asking.add_argument("--lookups", type=int, default=4, help="the most uses of the tools in one request")
    asking.add_argument("--max-tokens", type=int, default=3000)
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.again)
    else:
        ask(args.model, args.reasoning, args.budget, args.workers, args.lookups, args.max_tokens, args.host)


if __name__ == "__main__":
    main()
