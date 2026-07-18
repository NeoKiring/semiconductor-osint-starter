from __future__ import annotations

import unittest

from semiconductor_osint.orchestration.conflicts import (
    path_patterns_overlap,
    serialized_path_resources,
    task_paths_conflict,
)


class ConflictTests(unittest.TestCase):
    def test_disjoint_paths(self) -> None:
        self.assertFalse(task_paths_conflict(("src/a/**",), ("src/b/**",)))

    def test_parent_child_conflict(self) -> None:
        self.assertTrue(path_patterns_overlap("schemas/**", "schemas/evidence.schema.json"))

    def test_exact_file_conflict(self) -> None:
        self.assertTrue(task_paths_conflict(("pyproject.toml",), ("pyproject.toml",)))

    def test_normalizes_windows_style_nested_patterns(self) -> None:
        self.assertTrue(
            path_patterns_overlap(
                r".\tests\orchestration\**", "tests/orchestration/test_planner.py"
            )
        )

    def test_serialized_rules_produce_stable_resource_names(self) -> None:
        resources = serialized_path_resources(("schemas/evidence.schema.json",), ["schemas/**"])
        self.assertEqual({"serialized-path:schemas"}, resources)


if __name__ == "__main__":
    unittest.main()
