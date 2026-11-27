from src.state import ReviewState


def dependency_agent(state: ReviewState) -> dict:
    return {"dependency_issues": []}