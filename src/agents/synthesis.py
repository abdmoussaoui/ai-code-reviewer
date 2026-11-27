from src.state import ReviewState


def synthesis_agent(state: ReviewState) -> dict:
    return {
        "final_report": "Synthesis not implemented yet.",
        "review_required": True,
        "verification_requests": []
    }