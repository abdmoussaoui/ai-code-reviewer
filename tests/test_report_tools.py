from unittest.mock import patch

from src.models import CodeIssue

from src.tools.llm_tools import LLMError

from src.tools.report_tools import (
    build_deterministic_report,
    generate_final_report
)


VALID_SUMMARY = """
## Executive Summary
One potential security risk was detected.

## Main Risks
Potentially unsafe eval usage.

## Recommended Actions
Use safer parsing methods.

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


def test_deterministic_report():

    report = build_deterministic_report(
        [make_issue()]
    )

    assert "# AI Code Review Report" in report

    assert "| Total issues | 1 |" in report

    assert "| High severity | 1 |" in report

    assert "SEC001" in report
    assert "security.py" in report
    assert "Line: 6" in report
    assert "AST detected SEC001" in report


def test_empty_report():

    report = build_deterministic_report([])

    assert "| Total issues | 0 |" in report

    assert "No new issues were detected" in report


def test_hybrid_report():

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        report = generate_final_report(
            [make_issue()],
            use_llm=True
        )

        assert "Mode: HYBRID" in report

        assert "Executive Summary" in report

        assert "SEC001" in report

        mock_llm.assert_called_once()

        prompt = mock_llm.call_args.args[0]

        assert "security.py" not in prompt

        assert "AST detected SEC001" not in prompt


def test_report_fallback():

    with patch(
        "src.tools.report_tools.generate_llm_response",
        side_effect=LLMError("API unavailable")
    ):

        report = generate_final_report(
            [make_issue()],
            use_llm=True
        )

        assert "Mode: FALLBACK" in report

        assert "SEC001" in report

        assert "| Total issues | 1 |" in report


def test_local_only_report():

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        report = generate_final_report(
            [make_issue()]
        )

        assert "Mode: LOCAL_ONLY" in report

        mock_llm.assert_not_called()


def test_incomplete_analysis():

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        report = generate_final_report(
            [make_issue()],
            use_llm=True,
            errors={
                "dependencies": "Analysis failed"
            }
        )

        assert "Mode: FALLBACK" in report

        assert "analysis is incomplete" in report

        mock_llm.assert_not_called()


def test_empty_report_without_api_call():

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        report = generate_final_report(
            [],
            use_llm=True
        )

        assert "Mode: LOCAL_ONLY" in report

        mock_llm.assert_not_called()


def test_invalid_llm_summary():

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value="Invalid report format"
    ):

        report = generate_final_report(
            [make_issue()],
            use_llm=True
        )

        assert "Mode: FALLBACK" in report

        assert "SEC001" in report