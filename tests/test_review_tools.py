from src.tools.review_tools import prepare_review


def test_prepare_review():
    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    assert state["review_id"]
    assert len(state["changed_files"]) == 3
    assert state["diff"] != ""
    assert state["dependency_issues"] == []
    assert state["quality_issues"] == []
    assert state["security_issues"] == []
    assert state["iteration_count"] == 0
    assert state["errors"] == {}