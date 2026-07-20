from __future__ import annotations

import unittest

from semiconductor_osint.orchestration.provider_errors import (
    ERROR_CATEGORIES,
    ProviderErrorCategory,
    classify_agent_failure,
)


class ProviderErrorTests(unittest.TestCase):
    def test_taxonomy_is_closed_and_exact(self) -> None:
        self.assertEqual(
            set(ERROR_CATEGORIES),
            {
                "provider_session_limit",
                "provider_rate_limit",
                "provider_auth_error",
                "provider_model_unavailable",
                "provider_permission_denied",
                "transient_network_error",
                "invalid_structured_output",
                "deterministic_test_failure",
                "review_changes_required",
                "unknown_agent_failure",
            },
        )

    def test_429_usage_or_session_exhaustion_precedes_rate_limit(self) -> None:
        for message in (
            "HTTP 429: session usage limit exhausted; reset at 09:00 UTC",
            "You've exceeded your usage limit for this session (429)",
        ):
            self.assertEqual(
                classify_agent_failure(1, "", message, False),
                ProviderErrorCategory.PROVIDER_SESSION_LIMIT,
            )

    def test_plain_rate_limit_is_not_session_limit(self) -> None:
        self.assertEqual(
            classify_agent_failure(1, "", "HTTP 429 Too Many Requests: rate limited", False),
            ProviderErrorCategory.PROVIDER_RATE_LIMIT,
        )

    def test_missing_success_result_is_invalid_structured_output(self) -> None:
        self.assertEqual(
            classify_agent_failure(0, "", "", False),
            ProviderErrorCategory.INVALID_STRUCTURED_OUTPUT,
        )

    def test_unknown_failure_is_not_guessed(self) -> None:
        self.assertEqual(
            classify_agent_failure(17, "agent stopped", "", False),
            ProviderErrorCategory.UNKNOWN_AGENT_FAILURE,
        )


if __name__ == "__main__":
    unittest.main()
