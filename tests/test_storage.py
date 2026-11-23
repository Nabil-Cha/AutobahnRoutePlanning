"""Tests for src.storage SQLite persistence and validation."""

import tempfile
import unittest
from pathlib import Path

from src.storage import get_markers, init_db, replace_markers


class TestStorage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_autobahn.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_replace_and_get_markers_filters_invalid_entries(self) -> None:
        markers = [
            {
                "name": "Frankfurt",
                "lat": 50.1109,
                "lon": 8.6821,
                "popup": "Frankfurt am Main",
                "tooltip": "Frankfurt",
                "color": "red",
            },
            {"lat": 95.0, "lon": 8.0},  # out of range lat
            {"tooltip": "missing coordinates"},
            "not-a-dict",
        ]

        stored_count = replace_markers(markers, db_path=self.db_path)
        self.assertEqual(stored_count, 1)

        loaded = get_markers(db_path=self.db_path)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["name"], "Frankfurt")
        self.assertAlmostEqual(loaded[0]["lat"], 50.1109)
        self.assertAlmostEqual(loaded[0]["lon"], 8.6821)

    def test_replace_markers_rejects_all_invalid_non_empty_list(self) -> None:
        replace_markers(
            [{"lat": 50.0, "lon": 8.0}],
            db_path=self.db_path,
        )

        with self.assertRaises(ValueError):
            replace_markers([{"tooltip": "no coords"}], db_path=self.db_path)

        # Existing valid data should remain untouched
        self.assertEqual(len(get_markers(db_path=self.db_path)), 1)


if __name__ == "__main__":
    unittest.main()
