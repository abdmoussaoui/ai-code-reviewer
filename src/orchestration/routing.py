from typing import Literal

from src.state import ReviewState


MAX_VERIFICATION_ITERATIONS = 2


RoutingStatus = Literal[
    "analysis_incomplete",
    "no_verification_needed",
    "iteration_limit_reached",
    "verification_pending"
]


def get_routing_status(
    state: ReviewState
) -> RoutingStatus:

    # 1. Stop if the analysis is incomplete

    if state.get("errors", {}):

        return "analysis_incomplete"

    # 2. Stop if no verification is requested

    requests = state.get(
        "verification_requests",
        []
    )

    if not requests:

        return "no_verification_needed"

    # 3. Check the verification budget

    iteration_count = state.get(
        "iteration_count",
        0
    )

    if (
        iteration_count
        >= MAX_VERIFICATION_ITERATIONS
    ):

        return "iteration_limit_reached"

    # 4. Additional verification is required

    return "verification_pending"



FeedbackRoutingStatus = Literal[
    "analysis_incomplete",
    "no_verification_needed",
    "iteration_limit_reached",
    "no_progress",
    "verification_pending"
]


def get_feedback_status(
    state: ReviewState
) -> FeedbackRoutingStatus:

    # 1. Apply the existing routing policy

    status = get_routing_status(state)

    if status != "verification_pending":

        return status

    # 2. Stop if the previous cycle made no progress

    if state.get("verification_progress") is False:

        return "no_progress"

    # 3. Continue verification

    return "verification_pending"