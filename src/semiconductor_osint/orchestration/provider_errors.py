"""Deterministic classification of agent and provider failures."""

from __future__ import annotations

import re
from enum import StrEnum


class ProviderErrorCategory(StrEnum):
    PROVIDER_SESSION_LIMIT = "provider_session_limit"
    PROVIDER_RATE_LIMIT = "provider_rate_limit"
    PROVIDER_AUTH_ERROR = "provider_auth_error"
    PROVIDER_MODEL_UNAVAILABLE = "provider_model_unavailable"
    PROVIDER_PERMISSION_DENIED = "provider_permission_denied"
    TRANSIENT_NETWORK_ERROR = "transient_network_error"
    INVALID_STRUCTURED_OUTPUT = "invalid_structured_output"
    DETERMINISTIC_TEST_FAILURE = "deterministic_test_failure"
    REVIEW_CHANGES_REQUIRED = "review_changes_required"
    UNKNOWN_AGENT_FAILURE = "unknown_agent_failure"


_SESSION_LIMIT = re.compile(
    r"(?:\b429\b|too many requests).{0,160}(?:session|usage|quota).{0,80}"
    r"(?:limit|exhaust|exceed|reset)"
    r"|(?:session|usage|quota).{0,80}(?:limit|exhaust|exceed).{0,160}\b429\b",
    re.IGNORECASE | re.DOTALL,
)
_RATE_LIMIT = re.compile(r"\b429\b|rate[ -]?limit|too many requests", re.IGNORECASE)
_AUTH = re.compile(
    r"\b401\b|unauthori[sz]ed|invalid (?:api[ -]?)?key|authentication (?:failed|required)",
    re.IGNORECASE,
)
_MODEL = re.compile(
    r"model.{0,80}(?:not found|unavailable|overloaded|does not exist|not supported)",
    re.IGNORECASE | re.DOTALL,
)
_PERMISSION = re.compile(r"\b403\b|permission denied|access denied|forbidden", re.IGNORECASE)
_NETWORK = re.compile(
    r"timed? out|timeout|connection (?:reset|refused|aborted)|temporary failure in name resolution|"
    r"name or service not known|network (?:is )?unreachable|dns|econnreset|econnrefused",
    re.IGNORECASE,
)


def classify_agent_failure(
    returncode: int,
    stdout: str,
    stderr: str,
    final_result_present: bool,
) -> ProviderErrorCategory | None:
    """Classify one agent invocation without inferring beyond captured evidence.

    A successful invocation with a result is not a failure and returns ``None``.
    Session exhaustion is deliberately checked before generic rate limiting.
    """

    text = f"{stdout}\n{stderr}"
    if _SESSION_LIMIT.search(text):
        return ProviderErrorCategory.PROVIDER_SESSION_LIMIT
    if _RATE_LIMIT.search(text):
        return ProviderErrorCategory.PROVIDER_RATE_LIMIT
    if _AUTH.search(text):
        return ProviderErrorCategory.PROVIDER_AUTH_ERROR
    if _MODEL.search(text):
        return ProviderErrorCategory.PROVIDER_MODEL_UNAVAILABLE
    if _PERMISSION.search(text):
        return ProviderErrorCategory.PROVIDER_PERMISSION_DENIED
    if _NETWORK.search(text):
        return ProviderErrorCategory.TRANSIENT_NETWORK_ERROR
    if returncode == 0 and not final_result_present:
        return ProviderErrorCategory.INVALID_STRUCTURED_OUTPUT
    if returncode != 0:
        return ProviderErrorCategory.UNKNOWN_AGENT_FAILURE
    return None


ERROR_CATEGORIES = tuple(category.value for category in ProviderErrorCategory)
