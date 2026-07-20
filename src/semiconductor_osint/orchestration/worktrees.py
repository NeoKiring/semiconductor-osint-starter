from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
import subprocess


class GitError(RuntimeError):
    pass


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    cp = subprocess.run(
        ["git", *args],
        cwd=root,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if check and cp.returncode:
        raise GitError(f"git {' '.join(args)} failed: {cp.stderr.strip()}")
    return cp


def slug(value: str) -> str:
    return value.lower().replace("_", "-").replace("/", "-")


@dataclass(frozen=True)
class WorktreePaths:
    integration: Path
    task: Path
    integration_branch: str
    task_branch: str


class WorktreeManager:
    def __init__(self, repo: Path, plan_id: str, integration_branch: str, parent_name: str) -> None:
        self.repo = repo
        repo_key = hashlib.sha256(str(repo.resolve()).encode()).hexdigest()[:10]
        self.parent = repo.parent / parent_name / f"{repo.name}-{repo_key}" / slug(plan_id)
        self.integration_path = self.parent / "integration"
        self.integration_branch = integration_branch

    def ensure_repository(self) -> None:
        if git(self.repo, "rev-parse", "--is-inside-work-tree", check=False).stdout.strip() != "true":
            raise GitError("Parallel orchestration requires an initialized Git repository")
        if git(self.repo, "rev-parse", "--verify", "HEAD", check=False).returncode:
            raise GitError("Parallel orchestration requires at least one commit")

    def ensure_integration(self, base_ref: str) -> Path:
        self.ensure_repository()
        self.parent.mkdir(parents=True, exist_ok=True)
        if self.integration_path.exists():
            return self.integration_path
        exists = git(self.repo, "show-ref", "--verify", f"refs/heads/{self.integration_branch}", check=False).returncode == 0
        args = ["worktree", "add"]
        if not exists:
            args += ["-b", self.integration_branch]
        args += [str(self.integration_path), self.integration_branch if exists else base_ref]
        git(self.repo, *args)
        return self.integration_path

    def task_branch(self, task_id: str) -> str:
        return f"ai/task/{slug(task_id)}"

    def task_path(self, task_id: str) -> Path:
        return self.parent / slug(task_id)

    def create_task(self, task_id: str, base_ref: str) -> WorktreePaths:
        path = self.task_path(task_id)
        branch = self.task_branch(task_id)
        if not path.exists():
            exists = git(self.repo, "show-ref", "--verify", f"refs/heads/{branch}", check=False).returncode == 0
            args = ["worktree", "add"]
            if not exists:
                args += ["-b", branch]
            args += [str(path), branch if exists else base_ref]
            git(self.repo, *args)
        return WorktreePaths(self.integration_path, path, self.integration_branch, branch)

    def remove_task(self, task_id: str, force: bool = False) -> None:
        path = self.task_path(task_id)
        if path.exists():
            args = ["worktree", "remove"]
            if force:
                args.append("--force")
            args.append(str(path))
            git(self.repo, *args)

    def prune(self) -> None:
        git(self.repo, "worktree", "prune")
