from unittest.mock import patch

from src.models import CodeIssue
from src.agents.synthesis import synthesis_agent
from src.tools.llm_tools import LLMError


VALID_SUMMARY = """
## Executive Summary
The review identifies a potential security risk.

## Main Risks
Potentially unsafe eval usage.

## Recommended Actions
Use suitable parsing methods.

## Limitations
Exploitability has not been established.
""".strip()


def make_issue():

    return CodeIssue(
        agent="security",
        category="security",
        severity="high",
        file="security.py",
        line=6,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use safer parsing.",
        rule_id="SEC001",
        confidence="probable"
    )


def make_state(issues=None, use_llm=False):

    return {
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": (
            issues if issues is not None else []
        ),
        "errors": {},
        "use_llm": use_llm
    }


def test_synthesis_local_report():

    state = make_state([make_issue()])

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_agent(state)

        assert result["review_required"] is True

        assert len(
            result["verification_requests"]
        ) == 1

        assert "SEC001" in result["final_report"]

        assert "Mode: LOCAL_ONLY" in (
            result["final_report"]
        )

        assert "Verification requests: 1" in (
            result["final_report"]
        )

        mock_llm.assert_not_called()


def test_synthesis_deduplication():

    issue = make_issue()

    state = make_state([
        issue,
        issue.model_copy()
    ])

    result = synthesis_agent(state)

    assert "| Total issues | 1 |" in (
        result["final_report"]
    )

    assert len(
        result["verification_requests"]
    ) == 1

    # The original state remains unchanged

    assert len(state["security_issues"]) == 2


def test_synthesis_hybrid_report():

    state = make_state(
        [make_issue()],
        use_llm=True
    )

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        result = synthesis_agent(state)

        assert "Mode: HYBRID" in (
            result["final_report"]
        )

        assert "Executive Summary" in (
            result["final_report"]
        )

        assert result["review_required"] is True

        mock_llm.assert_called_once()


def test_synthesis_fallback():

    state = make_state(
        [make_issue()],
        use_llm=True
    )

    with patch(
        "src.tools.report_tools.generate_llm_response",
        side_effect=LLMError("API unavailable")
    ):

        result = synthesis_agent(state)

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        assert "SEC001" in result["final_report"]

        assert len(
            result["verification_requests"]
        ) == 1


def test_synthesis_empty_review():

    state = make_state([], use_llm=True)

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_agent(state)

        assert result["review_required"] is False

        assert result["verification_requests"] == []

        assert "| Total issues | 0 |" in (
            result["final_report"]
        )

        mock_llm.assert_not_called()


def test_synthesis_missing_agent_results():

    state = {
        "dependency_issues": [],
        "quality_issues": [],
        "use_llm": True
    }

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_agent(state)

        assert result["review_required"] is True

        assert "analysis is incomplete" in (
            result["final_report"]
        )

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        mock_llm.assert_not_called()


def test_synthesis_agent_errors():

    state = make_state(
        [make_issue()],
        use_llm=True
    )

    state["errors"] = {
        "dependencies": "Analysis failed"
    }

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_agent(state)

        assert result["review_required"] is True

        assert "analysis is incomplete" in (
            result["final_report"]
        )

        assert "Mode: FALLBACK" in (
            result["final_report"]
        )

        mock_llm.assert_not_called()