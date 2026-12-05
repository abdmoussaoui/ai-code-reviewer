import pytest

from unittest.mock import patch

from src.models import CodeIssue

from src.tools.targeted_verification import (
    verify_eval_context
)

from src.tools.verification_tools import (
    build_verification_requests
)

from src.orchestration import nodes

from src.orchestration.nodes import (
    verification_node
)

from src.orchestration.workflow import (
    build_verification_workflow
)


DIRECT_SOURCE = (
    "raise RuntimeError('Do not execute')\n"
    "def process(value):\n"
    "    return eval(value)\n"
)


VALID_SUMMARY = """
## Executive Summary
The review reports a security concern.

## Main Risks
Potentially unsafe evaluation.

## Recommended Actions
Replace unsafe evaluation.

## Limitations
Runtime exploitability is not established.
""".strip()


def make_issue():

    return CodeIssue(
        agent="security",
        category="security",
        severity="high",
        file="security.py",
        line=3,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use suitable parsing.",
        rule_id="SEC001",
        confidence="probable"
    )


def make_state(tmp_path):

    issue = make_issue()

    return {
        "head_path": str(tmp_path),
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [issue],
        "completed_agents": [],
        "errors": {},
        "iteration_count": 0,
        "use_llm": False,
        "verification_requests":
            build_verification_requests([issue])
    }


def test_verify_direct_eval_parameter(tmp_path):

    source = tmp_path / "security.py"

    source.write_text(
        DIRECT_SOURCE,
        encoding="utf-8"
    )

    outcome, detail = verify_eval_context(
        str(tmp_path),
        "security.py",
        3
    )

    assert outcome == "confirmed"

    assert "function parameter" in detail

    assert "exploitability are not established" in detail


@pytest.mark.parametrize(
    "source_code, line",
    [
        (
            DIRECT_SOURCE,
            10
        ),
        (
            "def process(value):\n"
            "    return eval(transform(value))\n",
            2
        )
    ]
)
def test_verification_inconclusive(
    tmp_path,
    source_code,
    line
):

    source = tmp_path / "security.py"

    source.write_text(
        source_code,
        encoding="utf-8"
    )

    outcome, detail = verify_eval_context(
        str(tmp_path),
        "security.py",
        line
    )

    assert outcome == "inconclusive"


def test_verification_rejects_external_path(tmp_path):

    head = tmp_path / "head"

    head.mkdir()

    outside = tmp_path / "outside.py"

    outside.write_text(
        DIRECT_SOURCE,
        encoding="utf-8"
    )

    outcome, detail = verify_eval_context(
        str(head),
        "../outside.py",
        3
    )

    assert outcome == "error"

    assert "outside" in detail


def test_verification_missing_file(tmp_path):

    outcome, detail = verify_eval_context(
        str(tmp_path),
        "missing.py",
        1
    )

    assert outcome == "error"


def test_verification_node_updates_finding(tmp_path):

    source = tmp_path / "security.py"

    source.write_text(
        DIRECT_SOURCE,
        encoding="utf-8"
    )

    state = make_state(tmp_path)

    original_issue = state["security_issues"][0]

    result = verification_node(state)

    updated_issue = result["security_issues"][0]

    assert updated_issue.confidence == "confirmed"

    assert updated_issue.severity == "high"

    assert updated_issue.rule_id == "SEC001"

    assert "Targeted verification" in (
        updated_issue.evidence
    )

    assert result["iteration_count"] == 1

    assert result["errors"] == {}

    history = result["verification_history"]

    assert len(history) == 1

    assert history[0]["outcome"] == "confirmed"

    assert history[0]["confidence_before"] == (
        "probable"
    )

    assert history[0]["confidence_after"] == (
        "confirmed"
    )

    # The original state is preserved

    assert original_issue.confidence == "probable"

    assert state["iteration_count"] == 0


def test_verification_node_unsupported_action(tmp_path):

    state = make_state(tmp_path)

    state["verification_requests"][0]["action"] = (
        "unsupported_action"
    )

    result = verification_node(state)

    assert result["security_issues"][0].confidence == (
        "probable"
    )

    assert result["verification_history"][0][
        "outcome"
    ] == "unsupported"

    assert result["iteration_count"] == 1

    assert result["errors"] == {}


def test_verification_node_preserves_issue_on_error(
    tmp_path
):

    state = make_state(tmp_path)

    # No source file is created

    result = verification_node(state)

    assert result["security_issues"][0].confidence == (
        "probable"
    )

    assert "verification" in result["errors"]

    assert result["verification_history"][0][
        "outcome"
    ] == "error"


@pytest.mark.parametrize(
    "use_llm",
    [False, True]
)
def test_integrated_verification_workflow(
    tmp_path,
    monkeypatch,
    use_llm
):

    source = tmp_path / "security.py"

    source.write_text(
        DIRECT_SOURCE,
        encoding="utf-8"
    )

    state = make_state(tmp_path)

    state["use_llm"] = use_llm

    state["security_issues"] = []

    state["verification_requests"] = []

    # Simulate the initial analysis agents

    def fake_dependencies(state):

        return {
            "dependency_issues": [],
            "errors": {}
        }

    def fake_quality(state):

        return {
            "quality_issues": [],
            "errors": {}
        }

    def fake_security(state):

        return {
            "security_issues": [make_issue()],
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

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        graph = build_verification_workflow()

        result = graph.invoke(state)

        assert result["errors"] == {}

        assert result["iteration_count"] == 1

        assert result["security_issues"][0].confidence == (
            "confirmed"
        )

        assert result["verification_requests"] == []

        assert result["review_required"] is True

        assert result["routing_status"] == (
            "no_verification_needed"
        )

        assert len(
            result["verification_history"]
        ) == 1

        assert "## 9. Verification History" in (
            result["final_report"]
        )

        if use_llm:

            assert "Mode: HYBRID" in (
                result["final_report"]
            )

            mock_llm.assert_called_once()

        else:

            assert "Mode: LOCAL_ONLY" in (
                result["final_report"]
            )

            mock_llm.assert_not_called()