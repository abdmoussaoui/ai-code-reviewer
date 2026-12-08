from src.state import ReviewState
from langgraph.graph import StateGraph, START, END

from src.state import (
    ReviewState,
    merge_errors,
    merge_completed_agents
)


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



    #  Test merge_errors function

def test_merge_errors():

    left = {
        "dependencies": "Syntax error"
    }

    right = {
        "security": "Semgrep timeout"
    }

    result = merge_errors(left, right)

    assert result == {
        "dependencies": "Syntax error",
        "security": "Semgrep timeout"
    }


def test_merge_errors_without_mutation():

    left = {
        "dependencies": "Syntax error"
    }

    right = {
        "security": "Timeout"
    }

    result = merge_errors(left, right)

    assert left == {
        "dependencies": "Syntax error"
    }

    assert right == {
        "security": "Timeout"
    }

    assert result is not left
    assert result is not right


def test_merge_errors_same_key():

    left = {
        "security": "Old error"
    }

    right = {
        "security": "New error"
    }

    result = merge_errors(left, right)

    assert result["security"] == "New error"


def test_merge_completed_agents():

    left = [
        "dependencies",
        "security"
    ]

    right = [
        "security",
        "technical_debt"
    ]

    result = merge_completed_agents(
        left,
        right
    )

    assert result == [
        "dependencies",
        "security",
        "technical_debt"
    ]

    assert left == [
        "dependencies",
        "security"
    ]


def test_empty_reducer_updates():

    errors = {
        "security": "Timeout"
    }

    completed = [
        "dependencies"
    ]

    assert merge_errors(errors, {}) == errors

    assert merge_errors({}, {}) == {}

    assert merge_completed_agents(
        completed,
        []
    ) == completed

    assert merge_completed_agents([], []) == []


def test_langgraph_parallel_reducers():

    def mock_dependencies(state: ReviewState):

        return {
            "completed_agents": [
                "dependencies"
            ],
            "errors": {
                "dependencies": "Syntax error"
            }
        }

    def mock_security(state: ReviewState):

        return {
            "completed_agents": [
                "security"
            ],
            "errors": {
                "security": "Timeout"
            }
        }

    def join_results(state: ReviewState):

        return {
            "review_required": bool(
                state["errors"]
            )
        }

    builder = StateGraph(ReviewState)

    builder.add_node(
        "mock_dependencies",
        mock_dependencies
    )

    builder.add_node(
        "mock_security",
        mock_security
    )

    builder.add_node(
        "join_results",
        join_results
    )

    builder.add_edge(
        START,
        "mock_dependencies"
    )

    builder.add_edge(
        START,
        "mock_security"
    )

    builder.add_edge(
        [
            "mock_dependencies",
            "mock_security"
        ],
        "join_results"
    )

    builder.add_edge(
        "join_results",
        END
    )

    graph = builder.compile()

    result = graph.invoke({
        "errors": {},
        "completed_agents": []
    })

    assert result["errors"] == {
        "dependencies": "Syntax error",
        "security": "Timeout"
    }

    assert result["completed_agents"] == [
        "dependencies",
        "security"
    ]

    assert result["review_required"] is True