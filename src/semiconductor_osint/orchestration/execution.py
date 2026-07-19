from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .attempt_logs import allocate_attempt_directory, stage_log_paths
from .models import Route, TaskSpec
from .results import write_json_atomic


@dataclass(frozen=True)
class AgentResult:
    returncode: int
    stdout_path: Path
    stderr_path: Path
    final_path: Path
    elapsed_seconds: float


def _logs(root: Path, plan_id: str, task_id: str, stage: str) -> tuple[Path, Path, Path]:
    base = root / ".orchestrator" / "logs" / plan_id / task_id
    paths = stage_log_paths(allocate_attempt_directory(base), stage)
    return paths.stdout, paths.stderr, paths.final


def _contract_text(task: TaskSpec) -> str:
    # PLAN-0002 bootstrap (PLAN-0001 remediation): inline the contract so workers
    # never need to Read an absolute path outside their own worktree.
    try:
        return task.contract_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return f"(contract file unavailable: {task.contract_path.as_posix()})"


def worktree_environment(worktree: Path) -> dict[str, str]:
    """Return an environment that imports the target worktree before any install."""
    environment = os.environ.copy()
    source = str(worktree / "src")
    inherited = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = source if not inherited else os.pathsep.join((source, inherited))
    return environment


def _prompt(task: TaskSpec, stage: str, base_commit: str) -> str:
    contract = _contract_text(task)
    if stage == "implementation":
        return (
            f"Implement {task.task_id}. Read AGENTS.md in the working directory. "
            f"Base commit: {base_commit}. Work only within writable_paths. "
            "Do not merge, push, release, deploy, modify risk/routing fields, or touch "
            "another Task. Run Task tests and leave a clean, reviewable working tree with "
            "the implementation changes.\n"
            "Task Contract (inline, authoritative):\n"
            "-----BEGIN TASK CONTRACT-----\n"
            f"{contract}\n"
            "-----END TASK CONTRACT-----"
        )
    return (
        f"Review {task.task_id} independently. Read AGENTS.md in the working directory. "
        f"Compare HEAD against base commit {base_commit}. Do not edit files. "
        "Use the Read, Glob, and Grep tools for inspection; do not run ad-hoc shell commands. "
        "Assess scope, acceptance criteria, tests, security, PIT correctness, error handling, "
        "and maintainability. "
        "Return only the required structured review result.\n"
        "Task Contract (inline, authoritative):\n"
        "-----BEGIN TASK CONTRACT-----\n"
        f"{contract}\n"
        "-----END TASK CONTRACT-----"
    )


def run_agent(
    root: Path,
    plan_id: str,
    task: TaskSpec,
    route: Route,
    worktree: Path,
    stage: str,
    base_commit: str,
) -> AgentResult:
    stdout_path, stderr_path, final_path = _logs(root, plan_id, task.task_id, stage)
    agent_final_path = final_path
    profile = route.implementation_profile if stage == "implementation" else route.reviewer_profile
    backend = route.implementation_backend if stage == "implementation" else route.reviewer_backend
    model = route.implementation_model if stage == "implementation" else route.reviewer_model
    prompt = _prompt(task, stage, base_commit)

    if backend == "codex":
        executable = shutil.which("codex")
        if not executable:
            raise FileNotFoundError("Codex CLI is not on PATH")
        sandbox = "workspace-write" if stage == "implementation" else "read-only"
        agent_final_path = final_path.with_name(f".{final_path.name}.agent-output")
        command = [
            executable,
            "exec",
            "--cd",
            str(worktree),
            "--model",
            model,
            "--sandbox",
            sandbox,
            "--ephemeral",
            "--output-last-message",
            str(agent_final_path),
        ]
        if stage == "review":
            command += ["--output-schema", str(root / "schemas/review-result.schema.json")]
        command.append(prompt)
    elif backend == "claude":
        executable = shutil.which("claude")
        if not executable:
            raise FileNotFoundError("Claude Code CLI is not on PATH")
        command = [
            executable,
            "-p",
            prompt,
            "--model",
            model,
            "--output-format",
            "json",
            "--no-session-persistence",
            "--max-turns",
            "40" if stage == "implementation" else "25",
            "--permission-mode",
            "acceptEdits" if stage == "implementation" else "dontAsk",
        ]
        if stage == "review":
            command += [
                "--json-schema",
                (root / "schemas/review-result.schema.json").read_text(encoding="utf-8"),
            ]
    else:
        raise ValueError(f"Unsupported backend {backend!r} for profile {profile}")

    started = time.monotonic()
    with (
        stdout_path.open("w", encoding="utf-8") as out,
        stderr_path.open("w", encoding="utf-8") as err,
    ):
        cp = subprocess.run(
            command,
            cwd=worktree,
            stdout=out,
            stderr=err,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=worktree_environment(worktree),
            check=False,
            timeout=task.timeout_seconds,
        )
    elapsed = time.monotonic() - started

    if backend == "codex" and agent_final_path.is_file():
        text_result = agent_final_path.read_text(encoding="utf-8", errors="replace")
        try:
            structured_result = json.loads(text_result)
        except json.JSONDecodeError:
            structured_result = text_result
        write_json_atomic(final_path, structured_result)
        agent_final_path.unlink()

    if backend == "claude" and cp.returncode == 0:
        # Claude JSON envelope is stdout; preserve structured output separately.
        try:
            envelope = json.loads(stdout_path.read_text(encoding="utf-8", errors="replace"))
            if not isinstance(envelope, dict):
                return AgentResult(cp.returncode, stdout_path, stderr_path, final_path, elapsed)
            result = (
                envelope["structured_output"]
                if "structured_output" in envelope
                else envelope.get("result")
            )
            if isinstance(result, dict):
                write_json_atomic(final_path, result)
            elif isinstance(result, str):
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    pass
                write_json_atomic(final_path, result)
            elif result is not None:
                # A non-object is retained as valid JSON so contract validation
                # can deterministically reject it as structured output.
                write_json_atomic(final_path, result)
        except (json.JSONDecodeError, OSError):
            pass

    return AgentResult(cp.returncode, stdout_path, stderr_path, final_path, elapsed)


def run_test_commands(task: TaskSpec, worktree: Path) -> list[tuple[str, int]]:
    results: list[tuple[str, int]] = []
    for command in task.test_commands:
        cp = subprocess.run(
            command, cwd=worktree, shell=True, env=worktree_environment(worktree), check=False
        )
        results.append((command, cp.returncode))
        if cp.returncode:
            break
    return results
