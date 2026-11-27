from src.state import ReviewState


def technical_debt_agent(state: ReviewState) -> dict:
    return {"quality_issues": []}