"""Regression tests for safe publication of normalized historical captures."""

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from historical import encode


class Historical(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.snap = root / "start.json"
        self.snap.write_text(
            json.dumps(
                {
                    "data": {
                        "Snapshot": {"height": 10, "coin": "DEMO", "levels": [[], []]}
                    }
                }
            )
        )
        self.hour = root / "one.gz"
        self.out = root / "input"
        self.summary = root / "input.json"

    def archive(self, *heights):
        with gzip.open(self.hour, "wt") as f:
            for height in heights:
                print(
                    json.dumps(
                        {"block_number": height, "block_time": "test", "events": []}
                    ),
                    file=f,
                )

    def test_gap_does_not_publish_partial_input(self):
        self.archive(11, 13)
        with self.assertRaises(ValueError):
            encode(self.snap, [self.hour], self.out)
        self.assertFalse(self.out.exists())
        self.assertFalse(self.summary.exists())

    def test_keep_existing_summary(self):
        self.summary.write_text("preserve")
        with self.assertRaises(FileExistsError):
            encode(self.snap, [self.hour], self.out)
        self.assertEqual(self.summary.read_text(), "preserve")
        self.assertFalse(self.out.exists())

    def test_binary_cannot_be_its_own_summary(self):
        with self.assertRaises(ValueError):
            encode(self.snap, [self.hour], self.summary)
        self.assertFalse(self.summary.exists())

    def test_publish_once(self):
        self.archive(10, 11, 12)
        encode(self.snap, [self.hour], self.out)
        self.assertEqual(self.out.stat().st_size, 144)
        self.assertEqual(json.loads(self.summary.read_text())["end"], 12)
        with self.assertRaises(FileExistsError):
            encode(self.snap, [self.hour], self.out)
