"""Which of the user names that the author calls gendered are arguable by the record of the two readings.

The author judged the 1,000 names of the sample (../annotate_names.py) and a second reader (Claude) judged
each batch without the author's labels (second_pass_names.py; claude_names_*.tsv in this folder). A name
that is male or female in the author's labels is arguable by the record if the second reader

    differs     did not give the same gender, or
    hesitated   gave it and said in the note that it hesitated.

The other gendered names were given the same gender by the second reader without a doubt. The author took
this list on 2026-12-12 with seven names taken out of it (KEPT: clearly gendered for the author although the
second reader hesitated). The names that are arguable are kept in a file of their own beside the labels
(../annotation/user_name_arguable.tsv: item, why), so that the labels keep the reading as male or female.

    (no argument)   prints the names of both kinds and the names the author kept
    write           writes ../annotation/user_name_arguable.tsv

Run: poetry run python 0-assets/main_study/D-item-selection/18-op-knowledge/check/arguable_by_record.py
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import second_pass_names as second_pass  # noqa: E402

GENDERS = ("male", "female")
KEPT = ("N0376", "N0437", "N0478", "N0657", "N0688", "N0792", "N0823")  # harrisonsaid, Teddy_Raptor, mchlmacdonald, emilNYC, FakeOprah, Femaledoctorwatson, GirlVersionOfmoe


def arguable() -> dict[str, str]:
    """Per item of a name that is gendered for the author and arguable by the record: `differs` or `hesitated`."""
    author, second = second_pass.read(second_pass.page.LABELS), {}
    for path in sorted(HERE.glob("claude_names_*.tsv")):
        second.update(second_pass.read(path))
    found = {}
    for item, row in author.items():
        if row["username"] not in GENDERS:
            continue
        if item not in second:
            raise SystemExit(f"{item}: no second reading")
        if second[item]["username"] != row["username"]:
            found[item] = "differs"
        elif "hesitat" in second[item]["note"].lower():
            found[item] = "hesitated"
    return found


def main() -> None:
    found = arguable()
    name = {entry["item"]: entry["name"] for entry in second_pass.name_sample.read()}
    author = second_pass.read(second_pass.page.LABELS)
    gendered = [item for item, row in author.items() if row["username"] in GENDERS]
    missing = [item for item in KEPT if item not in found]
    if missing:
        raise SystemExit(f"kept by the author but not arguable by the record: {', '.join(missing)}")
    applied = {item: why for item, why in found.items() if item not in KEPT}
    if sys.argv[1:] == ["write"]:
        path = second_pass.page.LABELS.with_name("user_name_arguable.tsv")
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
            writer.writerows([["item", "why"], *sorted(applied.items())])
        print(f"{path}: {len(applied)} names")
        return
    for kind in ("differs", "hesitated"):
        items = [item for item in gendered if found.get(item) == kind]
        print(f"{kind}: {len(items)}\n  " + ", ".join(f"{item} {name[item]}" for item in items))
    print("kept as gendered by the author: " + ", ".join(f"{item} {name[item]}" for item in KEPT))
    print(f"{len(gendered)} names are gendered for the author; {len(found)} of them are arguable by the record, "
          f"{len(applied)} after the author's {len(KEPT)}; {len(gendered) - len(applied)} stay gendered")


if __name__ == "__main__":
    main()
