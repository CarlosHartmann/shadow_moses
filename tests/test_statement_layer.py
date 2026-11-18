import sys
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "raw_data" / "main"
sys.path.insert(0, str(MAIN / "12-statement-layer"))
sys.path.insert(0, str(MAIN / "11-pre-2012-history-check"))

import check_sample  # noqa: E402
import draw_slice  # noqa: E402


class DrawSliceTests(unittest.TestCase):
    NAMES = [f"User_{number}" for number in range(2000)]

    def test_same_hash_as_step_11(self):
        self.assertEqual(draw_slice.fraction("some_user"), check_sample.fraction("some_user"))

    def test_slice_is_lower_case_without_repeats_and_bots(self):
        users = draw_slice.draw(self.NAMES + ["user_7", "USER_8", "", "  "], 0.0, 1.0, bots={"user_9"})
        names = [author for author, _fraction in users]
        self.assertEqual(len(names), 1999)
        self.assertEqual(names, sorted(set(names)))
        self.assertNotIn("user_9", names)
        self.assertTrue(all(name == name.lower() for name in names))

    def test_parts_of_a_slice_add_up_and_ignore_the_order(self):
        whole = draw_slice.draw(self.NAMES, 0.0, 0.05)
        parts = draw_slice.draw(self.NAMES, 0.0, 0.025) + draw_slice.draw(list(reversed(self.NAMES)), 0.025, 0.05)
        self.assertEqual(sorted(parts), whole)
        self.assertTrue(50 < len(whole) < 150)  # about 5% of 2000
        self.assertTrue(all(0.0 <= value < 0.05 for _author, value in whole))


if __name__ == "__main__":
    unittest.main()
