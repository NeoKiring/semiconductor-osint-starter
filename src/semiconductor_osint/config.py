from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProjectPaths:
    repository_root: Path
    vault_path: Path


def repository_root() -> Path:
    """Resolve the repository root from this installed source file."""
    return Path(__file__).resolve().parents[2]


def load_paths() -> ProjectPaths:
    root = repository_root()
    configured = os.environ.get("OSINT_VAULT_PATH", "../semiconductor-osint-vault")
    vault = Path(configured).expanduser()
    if not vault.is_absolute():
        vault = (root / vault).resolve()
    return ProjectPaths(repository_root=root, vault_path=vault)
