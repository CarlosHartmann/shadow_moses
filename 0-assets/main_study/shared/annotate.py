"""A local page for annotating a sample: one item per screen, buttons for the labels, every click saved.

A step that has something for the author to label describes it as a task and calls serve(task):
- "title": what is annotated;
- "guide": the guide, shown on the page on demand;
- "fields": what is labelled per item, in order. An option field has "name", "title" and "options"
  (each with "value", optionally "label", a "key" on the keyboard, and "sets": values that choosing
  it gives to other fields); "only_if" names values of another field under which the field can be
  set, and it is emptied when they no longer hold. A text field has "text": True; with "selection":
  True and a "key" it also offers to take over the words that are selected in the comment. A field
  with "marks": True is filled by clicking words in a pane: its value is the numbers of the chosen
  words in rising order ("1, 3, 4"), "0" if the author says that none is to be chosen, and empty as
  long as the author has said nothing;
- "items": what is shown, in order: "id", "meta" (a line under the id), "link", and "panes" (each a
  "title", a "text" and optionally "role": "target" for the comment that is judged, "folded" for a
  pane that is closed at first). A pane whose words can be clicked names the field in "marks" and
  gives "spans", the places of the words in its text ([start, end], numbered from 1 in this order),
  and optionally "anchor", a place that is shown as the point from which the words count (the text
  before it is shown pale), and "pale", the numbers of the words whose frames are shown pale (they
  can be clicked like the others);
- "labels": the path of the file that holds the labels;
- "warnings", optional: labels that do not go together. Each has "when" (per field, the values under
  which it holds; all of them must hold) and a "text", which the page shows above the labels of an
  item as long as it holds. A warning refuses nothing: the labels are saved as they are.

Addresses in the texts (http://, https://, www.) are shown as links that open in a new tab, except
in a pane whose words can be clicked.

A task with a field of clicked words also gets "your clicks" (c): every annotated item with the
sentences in which words were chosen (the chosen words filled, the other words of these sentences
framed), or "none", and the values of its other fields; the id of an item leads to it. It is there
for looking over what was clicked and changes nothing.

The keys n, g, c, the arrows and, in a task with clicked words, the digits are the page's own: a
field cannot have them. A digit chooses the words 1 to 9 (0: none); with Shift held it chooses the
words 10 to 19 (Shift+0 is 10), by the key and not by the sign that the keyboard writes with Shift.

The page is served on this machine only (127.0.0.1) and loads nothing from elsewhere. Every label is
written to the file at once, so there is nothing to save and nothing to close. The file is a table
with tabs: one line per item that has a label, the columns "item" and the names of the fields. It is
written anew as a whole each time, first under another name and then moved into place, so a crash
cannot leave half a file.
"""

from __future__ import annotations

import csv
import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE / "annotate.html"
PORT = 8765


def read_labels(path: Path, fields: list[dict]) -> dict[str, dict[str, str]]:
    """The labels in the file: per item, the value of every field ("" where there is none)."""
    if not path.exists():
        return {}
    names = [field["name"] for field in fields]
    with path.open(newline="", encoding="utf-8") as handle:
        return {row["item"]: {name: row.get(name) or "" for name in names} for row in csv.DictReader(handle, delimiter="\t")}


def write_labels(path: Path, fields: list[dict], labels: dict[str, dict[str, str]], order: list[str]) -> int:
    """Write the labels of the items that have any, in the order of the task; returns how many items that is."""
    names = [field["name"] for field in fields]
    rows = [[item] + [labels[item].get(name, "") for name in names] for item in order
            if item in labels and any(labels[item].get(name) for name in names)]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["item"] + names)
        writer.writerows(rows)
    os.replace(temporary, path)
    return len(rows)


def marks(name: str, value: str, most: int | None) -> str:
    """The value of a field of clicked words as it is stored: "" (nothing said), "0" (none), or the numbers in rising order ("1, 3").

    Raises ValueError for anything else: something that is no number, a number beyond `most` (the number of words that
    can be clicked in the item, if it is known), or 0 together with other numbers.
    """
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if any(not part.isdecimal() for part in parts):
        raise ValueError(f"{name}: {value!r} is no list of numbers")
    numbers = sorted({int(part) for part in parts})
    if numbers[:1] == [0] and len(numbers) > 1:
        raise ValueError(f"{name}: 0 (none) cannot stand beside other numbers")
    if most is not None and numbers and numbers[-1] > most:
        raise ValueError(f"{name}: there is no word {numbers[-1]} (the item has {most})")
    return ", ".join(str(number) for number in numbers)


def checked(fields: list[dict], values: dict, limits: dict[str, int] | None = None) -> dict[str, str]:
    """The values of one item as they are stored. Raises ValueError for a field or a value that the task does not have.

    limits: per field of clicked words, how many words the item offers.
    """
    known = {field["name"]: field for field in fields}
    if set(values) - set(known):
        raise ValueError(f"unknown field: {sorted(set(values) - set(known))}")
    result = {}
    for name, field in known.items():
        value = str(values.get(name) or "")
        if field.get("marks"):
            result[name] = marks(name, value, (limits or {}).get(name, 0) if limits is not None else None)
            continue
        if not field.get("text") and value and value not in [option["value"] for option in field["options"]]:
            raise ValueError(f"{name}: {value!r} is none of its values")
        result[name] = value.strip() if field.get("text") else value
    for name, field in known.items():  # a field that depends on another is empty when its condition does not hold
        for other, allowed in (field.get("only_if") or {}).items():
            if result[other] not in allowed:
                result[name] = ""
    return result


class Annotation:
    """The task and its labels, shared by the requests of the page."""

    def __init__(self, task: dict) -> None:
        self.task, self.path, self.fields = task, Path(task["labels"]), task["fields"]
        self.order = [item["id"] for item in task["items"]]
        self.limits = {item["id"]: {pane["marks"]: len(pane["spans"]) for pane in item["panes"] if pane.get("marks")} for item in task["items"]}
        self.labels = read_labels(self.path, self.fields)
        self.lock = threading.Lock()

    def state(self) -> dict:
        return {"title": self.task["title"], "guide": self.task.get("guide", ""), "fields": self.fields, "items": self.task["items"],
                "warnings": self.task.get("warnings", []),
                "labels": {item: self.labels[item] for item in self.order if item in self.labels}, "file": str(self.path)}

    def label(self, item: str, values: dict) -> int:
        if item not in self.order:
            raise ValueError(f"unknown item: {item!r}")
        with self.lock:
            self.labels[item] = checked(self.fields, values, self.limits[item])
            return write_labels(self.path, self.fields, self.labels, self.order)


def handler(annotation: Annotation) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status: int, body: bytes, kind: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 (the name is given by the base class)
            if self.path == "/":
                self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/task":
                self.reply(200, json.dumps(annotation.state(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
            else:
                self.reply(404, b"not found", "text/plain")

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/label":
                return self.reply(404, b"not found", "text/plain")
            try:
                request = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                saved = annotation.label(request["item"], request["values"])
            except (ValueError, KeyError, TypeError) as error:
                return self.reply(400, json.dumps({"error": str(error)}).encode(), "application/json")
            self.reply(200, json.dumps({"saved": saved, "values": annotation.labels[request["item"]]}).encode(), "application/json")

        def log_message(self, *arguments) -> None:  # the page asks often; no line per request
            pass

    return Handler


def server(task: dict, port: int = PORT) -> ThreadingHTTPServer:
    """The server for a task on 127.0.0.1, on `port` or the next free one after it (port 0: any free one)."""
    annotation = Annotation(task)
    for candidate in ([0] if port == 0 else range(port, port + 20)):
        try:
            return ThreadingHTTPServer(("127.0.0.1", candidate), handler(annotation))
        except OSError:
            continue
    raise SystemExit(f"no free port from {port} on")


def serve(task: dict, port: int = PORT, browser: bool = True) -> None:
    """Show the page and keep saving until the script is stopped (Ctrl+C)."""
    running = server(task, port)
    address = f"http://127.0.0.1:{running.server_address[1]}/"
    print(f"{task['title']}: {len(task['items'])} items, labels in {task['labels']}\nOpen {address} (stop with Ctrl+C; every label is already saved)")
    if browser:
        webbrowser.open(address)
    try:
        running.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        running.server_close()
