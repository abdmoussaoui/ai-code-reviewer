import pytest

from src.orchestration.routing import (
    get_routing_status,
    MAX_VERIFICATION_ITERATIONS
)


REQUEST = {
    "agent": "security",
    "rule_id": "SEC001",
    "action": "verify_security_context"
}


@pytest.mark.parametrize(
    "state, expected_status",
    [
        (
            {
                "errors": {},
                "verification_requests": [],
                "review_required": True,
                "iteration_count": 0
            },
            "no_verification_needed"
        ),
        (
            {
                "errors": {},
                "verification_requests": [REQUEST],
                "iteration_count": 0
            },
            "verification_pending"
        ),
        (
            {
                "errors": {},
                "verification_requests": [REQUEST],
                "iteration_count":
                    MAX_VERIFICATION_ITERATIONS - 1
            },
            "verification_pending"
        ),
        (
            {
                "errors": {},
                "verification_requests": [REQUEST],
                "iteration_count":
                    MAX_VERIFICATION_ITERATIONS
            },
            "iteration_limit_reached"
        ),
        (
            {
                "errors": {
                    "security": "Tool timeout"
                },
                "verification_requests": [REQUEST],
                "iteration_count": 0
            },
            "analysis_incomplete"
        )
    ]
)
def test_routing_decision(
    state,
    expected_status
):

    result = get_routing_status(state)

    assert result == expected_status