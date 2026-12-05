from src.models import CodeIssue

from src.tools.verification_tools import (
    needs_verification,
    build_verification_requests,
    requires_human_review
)


def make_issue(
    severity="high",
    confidence="probable"
):

    return CodeIssue(
        agent="security",
        category="security",
        severity=severity,
        file="security.py",
        line=6,
        title="Potentially unsafe eval usage",
        evidence="AST detected SEC001",
        recommendation="Use safer parsing.",
        rule_id="SEC001",
        confidence=confidence
    )


def test_high_probable_verification():

    issue = make_issue()

    assert needs_verification(issue) is True

    requests = build_verification_requests(
        [issue]
    )

    assert len(requests) == 1

    assert requests[0]["agent"] == "security"

    assert requests[0]["rule_id"] == "SEC001"

    assert requests[0]["file"] == "security.py"

    assert requests[0]["line"] == 6

    assert requests[0]["action"] == (
        "verify_security_context"
    )


def test_confirmed_issue_no_verification():

    issue = make_issue(
        confidence="confirmed"
    )

    assert needs_verification(issue) is False

    assert build_verification_requests(
        [issue]
    ) == []


def test_to_verify_low_severity():

    issue = make_issue(
        severity="low",
        confidence="to_verify"
    )

    assert needs_verification(issue) is True

    requests = build_verification_requests(
        [issue]
    )

    assert len(requests) == 1


def test_medium_probable_no_verification():

    issue = make_issue(
        severity="medium",
        confidence="probable"
    )

    assert needs_verification(issue) is False


def test_duplicate_verification_requests():

    issue = make_issue()

    requests = build_verification_requests([
        issue,
        issue.model_copy()
    ])

    assert len(requests) == 1


def test_empty_verification_requests():

    assert build_verification_requests([]) == []

    assert requires_human_review([]) is False


def test_human_review_required():

    issue = make_issue(
        confidence="confirmed"
    )

    assert requires_human_review(
        [issue]
    ) is True

    assert requires_human_review(
        [],
        errors={"security": "Analysis failed"}
    ) is True