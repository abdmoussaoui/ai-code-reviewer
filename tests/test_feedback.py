import pytest

from unittest.mock import patch

from src.models import CodeIssue

from src.orchestration import nodes

from src.orchestration.routing import (
    get_feedback_status
)

from src.orchestration.workflow import (
    build_feedback_workflow,
    run_review
)


VALID_SUMMARY = """
## Executive Summary
The review reports security concerns.

## Main Risks
Potentially unsafe evaluation.

## Recommended Actions
Replace unsafe evaluation.

## Limitations
Runtime exploitability is not established.
""".strip()


def make_issue(line=2, confidence="probable"):

    return CodeIssue(
        agent="security",
        category="security",
        severity="high",
        file="security.py",
        line=line,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use suitable parsing.",
        rule_id="SEC001",
        confidence=confidence
    )


def make_state(tmp_path, use_llm=False):

    return {
        "head_path": str(tmp_path),
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [],
        "completed_agents": [],
        "verification_requests": [],
        "verification_history": [],
        "errors": {},
        "iteration_count": 0,
        "use_llm": use_llm
    }


def install_fake_agents(
    monkeypatch,
    issues
):

    calls = []

    def fake_dependencies(state):

        calls.append("dependencies")

        return {
            "dependency_issues": [],
            "errors": {}
        }

    def fake_quality(state):

        calls.append("technical_debt")

        return {
            "quality_issues": [],
            "errors": {}
        }

    def fake_security(state):

        calls.append("security")

        return {
            "security_issues": issues,
            "errors": {}
        }

    monkeypatch.setattr(
        nodes,
        "dependency_agent",
        fake_dependencies
    )

    monkeypatch.setattr(
        nodes,
        "technical_debt_agent",
        fake_quality
    )

    monkeypatch.setattr(
        nodes,
        "security_agent",
        fake_security
    )

    return calls


REQUEST = {
    "agent": "security",
    "rule_id": "SEC001"
}


@pytest.mark.parametrize(
    "state, expected_status",
    [
        (
            {
                "verification_requests": [REQUEST],
                "iteration_count": 0
            },
            "verification_pending"
        ),
        (
            {
                "verification_requests": [REQUEST],
                "iteration_count": 1,
                "verification_progress": False
            },
            "no_progress"
        ),
        (
            {
                "verification_requests": [REQUEST],
                "iteration_count": 2,
                "verification_progress": True
            },
            "iteration_limit_reached"
        ),
        (
            {
                "verification_requests": [],
                "iteration_count": 1
            },
            "no_verification_needed"
        ),
        (
            {
                "verification_requests": [REQUEST],
                "errors": {
                    "security": "Timeout"
                }
            },
            "analysis_incomplete"
        )
    ]
)
def test_feedback_routing(
    state,
    expected_status
):

    assert get_feedback_status(state) == (
        expected_status
    )


@pytest.mark.parametrize(
    "use_llm",
    [False, True]
)
def test_feedback_success(
    tmp_path,
    monkeypatch,
    use_llm
):

    source = tmp_path / "security.py"

    source.write_text(
        "def process(value):\n"
        "    return eval(value)\n",
        encoding="utf-8"
    )

    calls = install_fake_agents(
        monkeypatch,
        [make_issue()]
    )

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        graph = build_feedback_workflow()

        result = graph.invoke(
            make_state(tmp_path, use_llm)
        )

        assert result["errors"] == {}

        assert result["iteration_count"] == 1

        assert result["verification_progress"] is True

        assert result["verification_requests"] == []

        assert result["routing_status"] == (
            "no_verification_needed"
        )

        assert result["security_issues"][0].confidence == (
            "confirmed"
        )

        assert result["review_required"] is True

        assert len(
            result["verification_history"]
        ) == 1

        assert result["verification_history"][0][
            "cycle"
        ] == 1

        # The initial agents must run only once

        assert sorted(calls) == [
            "dependencies",
            "security",
            "technical_debt"
        ]

        if use_llm:

            mock_llm.assert_called_once()

            assert "Mode: HYBRID" in (
                result["final_report"]
            )

        else:

            mock_llm.assert_not_called()

            assert "Mode: LOCAL_ONLY" in (
                result["final_report"]
            )


def test_feedback_early_stopping(
    tmp_path,
    monkeypatch
):

    source = tmp_path / "security.py"

    source.write_text(
        "def process(value):\n"
        "    return eval(transform(value))\n",
        encoding="utf-8"
    )

    install_fake_agents(
        monkeypatch,
        [make_issue()]
    )

    graph = build_feedback_workflow()

    result = graph.invoke(
        make_state(tmp_path)
    )

    assert result["iteration_count"] == 1

    assert result["verification_progress"] is False

    assert result["routing_status"] == "no_progress"

    assert len(
        result["verification_requests"]
    ) == 1

    assert result["security_issues"][0].confidence == (
        "probable"
    )

    assert result["review_required"] is True

    assert result["errors"] == {}

    assert "Early stopping" in (
        result["final_report"]
    )


def test_feedback_iteration_limit(
    tmp_path,
    monkeypatch
):

    calls = install_fake_agents(
        monkeypatch,
        [
            make_issue(line=2),
            make_issue(line=4),
            make_issue(line=6)
        ]
    )

    attempts = {}

    def simulated_verifier(
        head_path,
        file,
        line
    ):

        attempts[line] = (
            attempts.get(line, 0) + 1
        )

        # First finding is confirmed in cycle 1

        if line == 2:

            return (
                "confirmed",
                "Simulated evidence for finding 1."
            )

        # Second finding is confirmed in cycle 2

        if line == 4 and attempts[line] >= 2:

            return (
                "confirmed",
                "Simulated evidence for finding 2."
            )

        # Remaining findings stay unresolved

        return (
            "inconclusive",
            "Insufficient evidence."
        )

    monkeypatch.setattr(
        nodes,
        "verify_eval_context",
        simulated_verifier
    )

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        graph = build_feedback_workflow()

        result = graph.invoke(
            make_state(tmp_path, use_llm=True)
        )

        assert result["iteration_count"] == 2

        assert result["routing_status"] == (
            "iteration_limit_reached"
        )

        assert result["verification_progress"] is True

        assert len(
            result["verification_requests"]
        ) == 1

        assert result["verification_requests"][0][
            "line"
        ] == 6

        assert len(
            result["security_issues"]
        ) == 3

        assert len(
            result["verification_history"]
        ) == 5

        assert attempts == {
            2: 1,
            4: 2,
            6: 2
        }

        assert sorted(calls) == [
            "dependencies",
            "security",
            "technical_debt"
        ]

        assert result["review_required"] is True

        assert result["errors"] == {}

        mock_llm.assert_called_once()


def test_feedback_without_verification(
    tmp_path,
    monkeypatch
):

    install_fake_agents(
        monkeypatch,
        [make_issue(confidence="confirmed")]
    )

    with patch(
        "src.orchestration.nodes.verify_eval_context"
    ) as mock_verifier:

        graph = build_feedback_workflow()

        result = graph.invoke(
            make_state(tmp_path)
        )

        assert result["iteration_count"] == 0

        assert result["routing_status"] == (
            "no_verification_needed"
        )

        assert result["verification_requests"] == []

        assert result["verification_history"] == []

        assert result["review_required"] is True

        mock_verifier.assert_not_called()


def test_feedback_verification_error(
    tmp_path,
    monkeypatch
):

    # The source file does not exist

    install_fake_agents(
        monkeypatch,
        [make_issue()]
    )

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        graph = build_feedback_workflow()

        result = graph.invoke(
            make_state(tmp_path, use_llm=True)
        )

        assert result["iteration_count"] == 1

        assert result["routing_status"] == (
            "analysis_incomplete"
        )

        assert "verification" in result["errors"]

        assert result["security_issues"][0].confidence == (
            "probable"
        )

        assert len(
            result["verification_requests"]
        ) == 1

        assert result["review_required"] is True

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        mock_llm.assert_not_called()


def test_run_review_feedback_mode(
    tmp_path,
    monkeypatch
):

    source = tmp_path / "security.py"

    source.write_text(
        "def process(value):\n"
        "    return eval(value)\n",
        encoding="utf-8"
    )

    install_fake_agents(
        monkeypatch,
        [make_issue()]
    )

    with patch(
        "src.orchestration.workflow.prepare_review",
        return_value=make_state(tmp_path)
    ):

        result = run_review(
            "examples/before",
            "examples/after",
            execution_mode="feedback"
        )

    assert result["errors"] == {}

    assert result["iteration_count"] == 1

    assert result["routing_status"] == (
        "no_verification_needed"
    )
