"""Where the steps of the pipeline are.

The folders of the steps are grouped by the kind of work they do (PHASES, lettered A to G). The
numbers of the steps follow the phases; they are not the order in which the steps run (README.md
has the run order, and the numbers that some steps had until 2026-12-01 and until 2026-12-05). Every script that reads the files or imports
the code of another step asks this module for that step's folder, so that moving a step means
changing this file and nothing else.

A script finds this module from its own place: a step's folder lies two levels below
0-assets/main_study (MAIN), so in a script of a step

    HERE = Path(__file__).resolve().parent
    MAIN = HERE.parents[1]
    sys.path.insert(0, str(MAIN / "shared"))
    from steps import step_dir
"""

from __future__ import annotations

from pathlib import Path

MAIN = Path(__file__).resolve().parents[1]  # 0-assets/main_study
PHASES = {
    "A-raw": ("01-extraction_stage",),
    "B-speakers": ("02-filtering", "03a-grouping", "03b-age-grouping", "04-cross-subreddit-data", "05-overlap-audit",
                   "06-baseline-reduction", "07-unique-usernames-and-subreddits", "08-native-speakers", "09-discussion-users",
                   "10-pre-2012-history-check", "11-statement-layer", "12-display-test"),
    "C-discussion-threads": ("13-trees-rebuild",),
    "D-item-selection": ("14-moderation-filter", "15-language-filter", "16-packages", "17-op-meaning", "18-op-knowledge"),
    "E-annotation": ("19-anaphora-annotation",),
    "F-analysis": (),
    "G-Visualization": (),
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
