"""Pure stage-aware task resume decisions."""

from __future__ import annotations

from dataclasses import dataclass

from .models import TaskRuntimeState


@dataclass(frozen=True)
class ResumeDecision:
    stage: str | None
    should_execute: bool
    reason: str


_REVIEW_STATES = {"review_pending", "reviewing", "review_failed"}
_IMPLEMENTATION_FAILURE_STATES = {
    "implementation_failed",
    "verification_failed",
    "scope_violation",
    "changes_requested",
}


def decide_resume(state: TaskRuntimeState, max_attempts: int) -> ResumeDecision:
    """Return the one permitted next stage for the persisted task state."""

    if state.state == "closed":
        return ResumeDecision(None, False, "task is closed")

    if state.state == "verification_failed" and (
        state.stage == "integration" or state.merge_commit is not None
    ):
        return ResumeDecision(
            None,
            False,
            "post-merge verification failure requires explicit recovery",
        )

    if state.state in {"approved", "integrating", "integration_conflict"}:
        if state.state == "approved":
            return ResumeDecision("integration", True, "approved implementation awaits integration")
        return ResumeDecision(None, False, f"{state.state} requires explicit recovery")

    review_state = state.state in _REVIEW_STATES
    if review_state:
        if not state.implementation_commit:
            return ResumeDecision(None, False, "review cannot resume without implementation_commit")
        if state.attempts >= max_attempts:
            return ResumeDecision(None, False, "review retry limit reached")
        return ResumeDecision("review", True, "resume review from stored implementation_commit")

    implementation_state = (
        state.state in _IMPLEMENTATION_FAILURE_STATES
        or state.stage == "implementation"
        or state.state
        in {"planned", "ready", "worktree_created", "implementing", "deterministic_checks"}
    )
    if implementation_state:
        if state.attempts >= max_attempts:
            return ResumeDecision(None, False, "implementation retry limit reached")
        return ResumeDecision("implementation", True, "implementation is incomplete")

    return ResumeDecision(None, False, f"no safe resume rule for state {state.state!r}")
