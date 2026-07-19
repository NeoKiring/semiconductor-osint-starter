from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from semiconductor_osint.orchestration.results import (
    EmptyResultError,
    InvalidEncodingResultError,
    InvalidResultError,
    MissingResultError,
    TruncatedResultError,
    read_json_result,
    write_json_atomic,
)


class AtomicResultsTests(unittest.TestCase):
    def test_atomic_write_round_trip_in_japanese_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "日本語の結果" / "完了.json"
            value = {"status": "完了", "items": [1, 2, 3]}

            write_json_atomic(path, value)

            self.assertEqual(read_json_result(path), value)
            self.assertEqual(list(path.parent.glob("*.tmp")), [])

    def test_failed_replace_leaves_absent_target_and_cleans_temp(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "result.json"
            with patch("semiconductor_osint.orchestration.results.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    write_json_atomic(path, {"new": True})

            self.assertFalse(path.exists())
            self.assertEqual(list(path.parent.iterdir()), [])

    def test_failed_replace_preserves_previous_complete_result(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "result.json"
            previous = {"old": True}
            path.write_text(json.dumps(previous), encoding="utf-8")

            with patch("semiconductor_osint.orchestration.results.os.replace", side_effect=OSError):
                with self.assertRaises(OSError):
                    write_json_atomic(path, {"new": True})

            self.assertEqual(read_json_result(path), previous)

    def test_read_rejects_missing_empty_truncated_and_invalid_results(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(MissingResultError):
                read_json_result(root / "missing.json")

            empty = root / "empty.json"
            empty.write_text(" \n", encoding="utf-8")
            with self.assertRaises(EmptyResultError):
                read_json_result(empty)

            truncated = root / "truncated.json"
            truncated.write_text('{"status": ', encoding="utf-8")
            with self.assertRaises(TruncatedResultError):
                read_json_result(truncated)

            invalid = root / "invalid.json"
            invalid.write_text('{"status" nope}', encoding="utf-8")
            with self.assertRaises(InvalidResultError):
                read_json_result(invalid)

            invalid_encoding = root / "invalid-encoding.json"
            invalid_encoding.write_bytes(b"\xff")
            with self.assertRaises(InvalidEncodingResultError):
                read_json_result(invalid_encoding)


if __name__ == "__main__":
    unittest.main()
