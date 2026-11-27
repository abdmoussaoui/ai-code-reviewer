from src.state import ReviewState


def test_review_state():
    state: ReviewState = {
        "review_id": "REV-001",
        "base_path": "examples/before",
        "head_path": "examples/after",
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [],
        "iteration_count": 0,
        "errors": {}
    }

    assert state["review_id"] == "REV-001"
    assert state["iteration_count"] == 0
    assert state["dependency_issues"] == []