import tempfile
import unittest
from pathlib import Path

from notes.store import NoteStore


class NoteStoreTest(unittest.TestCase):
    def test_adds_and_reads_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = NoteStore(Path(tmp) / "notes.json")
            store.add("buy milk")
            store.add("call bob")
            self.assertEqual(store.all(), ["buy milk", "call bob"])

    def test_missing_file_is_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = NoteStore(Path(tmp) / "notes.json")
            self.assertEqual(store.all(), [])


if __name__ == "__main__":
    unittest.main()
