"""Step 18, the user names: the page on which the author says which user names are gendered.

One user name per screen (../../shared/annotate.py), and nothing else: no post, no subreddit, no
answer of a model. The names are those of annotation/user_name_sample.tsv (name_sample.py), in its
order. The author's labels are what a first pass by a model over the user names is measured
against (op_knowledge_models.py, the question `name_pass`; notes.txt).

What is stored, in annotation/user_name_labels.tsv (one line per name that has a label):
- username: male, female, none or arguable (guide_names.txt). Male and female are for the names that nearly
  every reader would read so; arguable (since 2026-12-12) is a name that can be read as gendered but need not
  be, and such a name is in neither group of H8. A name counts as judged when this is filled;
- unsure: "yes" if the author marked the name as not sure;
- note.

The page is served on another port than the pages of the comments, so that both can be open.
Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/annotate_names.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE.parents[1]
sys.path[:0] = [str(HERE), str(MAIN / "shared")]
import annotate  # noqa: E402
import name_sample  # noqa: E402

LABELS = HERE / "annotation" / "user_name_labels.tsv"
PORT = annotate.PORT + 1
FIELDS = [
    {"name": "username", "title": "Does the user name have a gendered name or word?",
     "options": [{"value": "male", "key": "1"}, {"value": "female", "key": "2"}, {"value": "none", "key": "3"},
                 {"value": "arguable", "key": "4"}]},
    {"name": "unsure", "title": "Not sure about this name? Mark it, to find it again (say why in the note if you like)",
     "options": [{"value": "yes", "label": "not sure", "key": "u"}]},
    {"name": "note", "title": "Note", "text": True},
]


def task() -> dict:
    names = name_sample.read()
    if not names:
        raise SystemExit(f"{name_sample.KEY.name} is not there: draw the names first (name_sample.py).")
    return {"title": "Step 18: gendered user names", "guide": (HERE / "guide_names.txt").read_text(), "fields": FIELDS, "labels": str(LABELS),
            "items": [{"id": entry["item"], "meta": "the user name of the author of a post", "link": "",
                       "panes": [{"title": "The user name", "text": entry["name"], "role": "target"}]} for entry in names]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true", help="do not open the page; only print its address")
    args = parser.parse_args()
    annotate.serve(task(), args.port, not args.no_browser)


if __name__ == "__main__":
    main()
