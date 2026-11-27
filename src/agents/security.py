from src.state import ReviewState


def security_agent(state: ReviewState) -> dict:
    return {"security_issues": []}