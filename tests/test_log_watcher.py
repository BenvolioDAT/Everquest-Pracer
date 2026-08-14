from __future__ import annotations

import unittest
from pathlib import Path

from eql_journal.services.log_watcher import IncrementalLogReader, infer_log_identity


class LogWatcherTests(unittest.TestCase):
    def test_character_and_server_are_inferred_from_log_filename(self) -> None:
        self.assertEqual(
            infer_log_identity(Path("eqlog_Benvolio_Freeport.txt")),
            ("Benvolio", "Freeport"),
        )

    def test_new_lines_partial_lines_and_truncation(self) -> None:
        path = Path("tests/runtime/eqlog_Aria_Test.txt").resolve()
        try:
            path.write_bytes(b"old\n")
            reader = IncrementalLogReader()
            reader.select(path, start_at_end=True)
            reader.start()
            self.assertEqual(reader.poll(), [])
            with path.open("ab") as output:
                output.write(b"new one\npartial")
            self.assertEqual(reader.poll(), ["new one"])
            with path.open("ab") as output:
                output.write(b" end\n")
            self.assertEqual(reader.poll(), ["partial end"])
            path.write_bytes(b"after truncate\n")
            self.assertEqual(reader.poll(), ["after truncate"])
            # A file can be truncated and regrow beyond the old offset between
            # polls. The anchor detects this even when size alone cannot.
            path.write_bytes(b"replacement line that is longer than every earlier byte position\n")
            self.assertEqual(reader.poll(), ["replacement line that is longer than every earlier byte position"])
        finally:
            if path.exists():
                path.unlink()


if __name__ == "__main__":
    unittest.main()
