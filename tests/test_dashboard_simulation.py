"""Tests for offline provider laboratory scenarios."""
from __future__ import annotations

import pytest

from dashboard.simulation import run_simulation


@pytest.mark.parametrize(
    ("mode", "expected_success", "expected_failure", "expected_blocked", "state"),
    [
        ("healthy", 5, 0, 0, "closed"),
        ("timeout", 0, 3, 2, "open"),
        ("http_503", 0, 3, 2, "open"),
        ("recover_after_one_failure", 4, 1, 0, "closed"),
    ],
)
def test_provider_scenarios(
    mode: str,
    expected_success: int,
    expected_failure: int,
    expected_blocked: int,
    state: str,
) -> None:
    result = run_simulation(mode, attempts=5, threshold=3)
    assert result["successes"] == expected_success
    assert result["failures"] == expected_failure
    assert result["blocked"] == expected_blocked
    assert result["breaker_state"] == state
    assert len(result["rows"]) == 5


@pytest.mark.parametrize(
    ("attempts", "threshold"),
    [(0, 1), (1, 0), (True, 1), (1, False)],
)
def test_provider_scenario_rejects_invalid_controls(
    attempts: int, threshold: int
) -> None:
    with pytest.raises(ValueError):
        run_simulation("healthy", attempts, threshold)


def test_provider_scenario_rejects_unknown_mode() -> None:
    with pytest.raises(ValueError):
        run_simulation("real-provider", 1, 1)
