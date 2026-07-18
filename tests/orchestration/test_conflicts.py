from __future__ import annotations

import unittest

from semiconductor_osint.orchestration.conflicts import path_patterns_overlap, task_paths_conflict


class ConflictTests(unittest.TestCase):
    def test_disjoint_paths(self) -> None:
        self.assertFalse(task_paths_conflict(("src/a/**",), ("src/b/**",)))

    def test_parent_child_conflict(self) -> None:
        self.assertTrue(path_patterns_overlap("schemas/**", "schemas/evidence.schema.json"))

    def test_exact_file_conflict(self) -> None:
        self.assertTrue(task_paths_conflict(("pyproject.toml",), ("pyproject.toml",)))


if __name__ == "__main__":
    unittest.main()
