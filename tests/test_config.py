"""Tests for src.config defaults."""

import unittest

from src import config


class TestConfig(unittest.TestCase):
    def test_defaults_are_valid(self) -> None:
        self.assertTrue(config.AUTOBAHN_API_BASE_URL.startswith("https://"))
        self.assertGreater(config.API_TIMEOUT_SECONDS, 0)
        self.assertGreater(config.APP_PORT, 0)
        self.assertEqual(len(config.DEFAULT_MAP_CENTER), 2)
        self.assertEqual(config.DB_PATH.name, "autobahn.db")


if __name__ == "__main__":
    unittest.main()
