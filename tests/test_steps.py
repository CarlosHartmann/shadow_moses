"""Tests for 0-assets/main_study/shared/steps.py: the one place that says where each step is."""

import re
import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
import steps  # noqa: E402


class StepsTests(unittest.TestCase):
    def test_every_listed_folder_is_there(self):
        self.assertEqual(steps.MAIN, MAIN)
        for phase, names in steps.PHASES.items():
            self.assertTrue((MAIN / phase).is_dir(), phase)
            for name in names:
                self.assertTrue((MAIN / phase / name).is_dir(), name)

    def test_every_step_folder_is_listed(self):
        """A step that is added or moved without changing steps.py is found here."""
        found = {(phase.name, step.name) for phase in MAIN.iterdir() if phase.is_dir() and re.match(r"[A-Z]-", phase.name)
                 for step in phase.iterdir() if step.is_dir() and re.match(r"\d\d[ab]?-", step.name)}
        listed = {(phase, name) for phase, names in steps.PHASES.items() for name in names}
        self.assertEqual(found, listed)
        self.assertFalse([folder.name for folder in MAIN.iterdir() if re.match(r"\d\d[ab]?-", folder.name)])  # none left outside a phase

    def test_numbers(self):
        self.assertEqual(steps.step_dir("03a"), MAIN / "B-speakers" / "03a-grouping")
        self.assertEqual(steps.step_dir("13"), MAIN / "C-discussion-threads" / "13-trees-rebuild")
        self.assertEqual(steps.step_dir("19", Path("/x")), Path("/x/E-annotation/19-anaphora-annotation"))
        self.assertEqual(len(steps.FOLDERS), sum(len(names) for names in steps.PHASES.values()))  # no number twice
        with self.assertRaises(KeyError):
            steps.step_dir("99")

    def test_without_phase(self):
        self.assertEqual(steps.without_phase(MAIN / "B-speakers" / "03a-grouping" / "grouped_flairs.xlsx"), "03a-grouping/grouped_flairs.xlsx")


if __name__ == "__main__":
    unittest.main()
