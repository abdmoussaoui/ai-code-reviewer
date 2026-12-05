import json
import pytest

from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from src.tools.review_tools import prepare_review

from src.agents.dependencies import dependency_agent
from src.agents.technical_debt import technical_debt_agent
from src.agents.security import security_agent
from src.agents.synthesis import synthesis_agent

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    compute_statistics
)

from src.tools.llm_tools import LLMError


PROJECT_ROOT = Path(__file__).resolve().parents[1]


VALID_SUMMARY = """
## Executive Summary
The review identifies architecture, quality and security concerns.

## Main Risks
Architectural regressions and potentially unsafe eval usage.

## Recommended Actions
Resolve dependency cycles and replace unsafe evaluation.

## Limitations
Static analysis does not establish exploitability.
""".strip()


@pytest.fixture(scope="module")
def analyzed_state():

    state = prepare_review(
        str(PROJECT_ROOT / "examples" / "before"),
        str(PROJECT_ROOT / "examples" / "after")
    )

    state["architecture_rules"] = json.loads(
        (
            PROJECT_ROOT / "rules" / "architecture.json"
        ).read_text(encoding="utf-8")
    )

    agents = (
        ("Dependencies", dependency_agent),
        ("Technical Debt", technical_debt_agent),
        ("Security", security_agent)
    )

    print("\nAGENT PERFORMANCE")

    for name, agent in agents:

        start = perf_counter()

        result = agent(state)

        elapsed = perf_counter() - start

        errors = {
            **state.get("errors", {}),
            **result.get("errors", {})
        }

        state.update(result)
        state["errors"] = errors

        print(f"{name}: {elapsed:.2f} s")

    assert state.get("errors", {}) == {}

    return state


def test_real_agents_findings(analyzed_state):

    issues = deduplicate_issues(
        collect_issues(analyzed_state)
    )

    assert len(issues) == 6

    assert {issue.rule_id for issue in issues} == {
        "DEP001",
        "ARCH001",
        "QUAL001",
        "QUAL002",
        "F401",
        "SEC001"
    }

    stats = compute_statistics(issues)

    assert stats["affected_files"] == 3

    assert stats["by_severity"] == {
        "high": 3,
        "medium": 2,
        "low": 1
    }

    assert stats["by_confidence"] == {
        "confirmed": 5,
        "probable": 1,
        "to_verify": 0
    }


def test_integrated_local_synthesis(analyzed_state):

    state = {
        **analyzed_state,
        "use_llm": False
    }

    with patch(
        "src.tools.report_tools.generate_llm_response"
    ) as mock_llm:

        result = synthesis_agent(state)

        assert "Mode: LOCAL_ONLY" in result["final_report"]

        assert "| Total issues | 6 |" in (
            result["final_report"]
        )

        assert result["review_required"] is True

        requests = result["verification_requests"]

        assert len(requests) == 1

        assert requests[0]["rule_id"] == "SEC001"
        assert requests[0]["agent"] == "security"
        assert requests[0]["file"] == "security.py"
        assert requests[0]["line"] == 6

        mock_llm.assert_not_called()


def test_integrated_hybrid_synthesis(analyzed_state):

    local_result = synthesis_agent({
        **analyzed_state,
        "use_llm": False
    })

    with patch(
        "src.tools.report_tools.generate_llm_response",
        return_value=VALID_SUMMARY
    ) as mock_llm:

        hybrid_result = synthesis_agent({
            **analyzed_state,
            "use_llm": True
        })

        assert "Mode: HYBRID" in (
            hybrid_result["final_report"]
        )

        assert hybrid_result["review_required"] == (
            local_result["review_required"]
        )

        assert hybrid_result["verification_requests"] == (
            local_result["verification_requests"]
        )

        local_facts = local_result["final_report"].split(
            "## 6. AI-Generated Synthesis"
        )[0]

        hybrid_facts = hybrid_result["final_report"].split(
            "## 6. AI-Generated Synthesis"
        )[0]

        assert local_facts == hybrid_facts

        mock_llm.assert_called_once()


def test_integrated_fallback_synthesis(analyzed_state):

    local_result = synthesis_agent({
        **analyzed_state,
        "use_llm": False
    })

    with patch(
        "src.tools.report_tools.generate_llm_response",
        side_effect=LLMError("Simulated API failure")
    ) as mock_llm:

        fallback_result = synthesis_agent({
            **analyzed_state,
            "use_llm": True
        })

        assert "Mode: FALLBACK" in (
            fallback_result["final_report"]
        )

        assert "| Total issues | 6 |" in (
            fallback_result["final_report"]
        )

        assert fallback_result["review_required"] is True

        assert fallback_result["verification_requests"] == (
            local_result["verification_requests"]
        )

        mock_llm.assert_called_once()