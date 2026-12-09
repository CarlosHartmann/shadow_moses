"""Tests for the list of the dump files (0-assets/main_study/A-raw/01-extraction_stage/dump_checksums.py). They need no dumps."""

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "0-assets" / "main_study"
sys.path.insert(0, str(MAIN / "shared"))
from steps import step_dir  # noqa: E402

sys.path.insert(0, str(step_dir("01")))
import dump_checksums  # noqa: E402


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.dumps = Path(self.folder.name) / "comments"
        self.dumps.mkdir()
        self.table = Path(self.folder.name) / "dumps_comments.tsv"
        self.said = []

    def put(self, name: str, content: bytes, modified: int) -> None:
        (self.dumps / name).write_bytes(content)
        os.utime(self.dumps / name, (modified, modified))

    def record(self) -> dict:
        return dump_checksums.record(self.dumps, self.table, say=self.said.append)

    def test_the_table_lists_the_dumps_in_the_order_of_their_names(self):
        self.put("RC_2010-02.zst", b"february", 1_300_000_000)
        self.put("RC_2010-01.zst", b"", 1_200_000_000)
        self.put("notes.txt", b"no dump", 1_200_000_000)
        rows = self.record()
        self.assertEqual(list(rows), ["RC_2010-01.zst", "RC_2010-02.zst"])
        self.assertEqual(rows["RC_2010-02.zst"], {"file": "RC_2010-02.zst", "bytes": "8", "modified": "2011-03-13 07:06:40",
                                                  "sha256": hashlib.sha256(b"february").hexdigest()})
        self.assertEqual(rows["RC_2010-01.zst"]["sha256"], hashlib.sha256(b"").hexdigest())
        lines = self.table.read_text().splitlines()
        self.assertEqual(lines[0], "file\tbytes\tmodified\tsha256")
        self.assertEqual([line.split("\t")[0] for line in lines[1:]], ["RC_2010-01.zst", "RC_2010-02.zst"])
        self.assertEqual(dump_checksums.read(self.table), rows)
        self.assertFalse(list(self.table.parent.glob("*.tmp")))

    def test_a_second_run_reads_only_what_is_new_or_changed(self):
        self.put("RC_2010-01.zst", b"january", 1_200_000_000)
        self.put("RC_2010-02.zst", b"february", 1_300_000_000)
        self.put("RC_2010-03.zst", b"march", 1_300_000_000)
        first = self.record()
        self.assertEqual(len(self.said), 3)
        self.said.clear()
        self.put("RC_2010-02.zst", b"FEBRUARY", 1_300_000_500)   # the same size, another time of change
        (self.dumps / "RC_2010-03.zst").unlink()
        self.put("RC_2010-04.zst", b"april", 1_300_000_000)
        second = self.record()
        self.assertEqual(list(second), ["RC_2010-01.zst", "RC_2010-02.zst", "RC_2010-04.zst"])
        self.assertEqual(second["RC_2010-01.zst"], first["RC_2010-01.zst"])
        self.assertEqual(second["RC_2010-02.zst"]["sha256"], hashlib.sha256(b"FEBRUARY").hexdigest())
        self.assertEqual(len(self.said), 2)   # January was not read again
        self.assertTrue(all("RC_2010-01" not in line for line in self.said))

    def test_a_row_is_trusted_only_with_the_size_and_time_of_its_file(self):
        self.put("RC_2010-01.zst", b"january", 1_200_000_000)
        self.table.write_text("file\tbytes\tmodified\tsha256\nRC_2010-01.zst\t7\t2008-01-10 21:20:00\tabc\n")
        self.assertEqual(self.record()["RC_2010-01.zst"]["sha256"], "abc")
        self.table.write_text("file\tbytes\tmodified\tsha256\nRC_2010-01.zst\t6\t2008-01-10 21:20:00\tabc\n")
        self.assertEqual(self.record()["RC_2010-01.zst"]["sha256"], hashlib.sha256(b"january").hexdigest())


if __name__ == "__main__":
    unittest.main()
