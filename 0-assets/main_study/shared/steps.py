"""Where the steps of the pipeline are.

The folders of the steps are grouped by the kind of work they do (PHASES). A step keeps its number
for good; the number says in which order the steps were built, not in which phase they are or in
which order they run (README.md has the run order). Every script that reads the files or imports
the code of another step asks this module for that step's folder, so that moving a step means
changing this file and nothing else.

A script finds this module from its own place: a step's folder lies two levels below
0-assets/main_study (MAIN), so in a script directly in a step's folder

    HERE = Path(__file__).resolve().parent
    MAIN = HERE.parents[1]
    sys.path.insert(0, str(MAIN / "shared"))
    from steps import step_dir

and one level more (HERE.parents[2]) in a subfolder of a step, as in 08-full-contexts/programmatic.
"""

from __future__ import annotations

from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]  # 0-assets/main_study
PHASES = {
    "1-raw": ("01-extraction_stage",),
    "2-speakers": ("02-filtering", "03a-grouping", "03b-age-grouping", "04-cross-subreddit-data", "05-overlap-audit",
                   "06-baseline-reduction", "07-unique-usernames-and-subreddits", "09-native-speakers", "10-discussion-users",
                   "11-pre-2012-history-check", "12-statement-layer", "13-display-test"),
    "3-discussion-threads": ("08-full-contexts",),
    "4-item-selection": ("14-op-meaning", "15-op-knowledge"),
    "5-annotation": ("16-anaphora-annotation",),
    "6-analysis": (),
}
FOLDERS = {name.split("-")[0]: Path(phase) / name for phase, names in PHASES.items() for name in names}


def step_dir(number: str, main: Path = MAIN) -> Path:
    """The folder of a step, by its number as the folder's name has it ("03a", "08", "14")."""
    return main / FOLDERS[number]


def without_phase(path: Path, main: Path = MAIN) -> str:
    """A path below `main` without its phase folder: "03a-grouping/grouped_flairs.xlsx".

    This is how files were named before the steps were grouped into phases (2026-12-01), and how step 7's
    progress file still names its inputs.
    """
    return Path(*path.relative_to(main).parts[1:]).as_posix()
