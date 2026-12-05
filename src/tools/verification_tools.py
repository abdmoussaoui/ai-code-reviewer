from src.models import CodeIssue

from src.tools.synthesis_tools import (
    prioritize_issues
)


VERIFICATION_ACTIONS = {
    "dependencies": "verify_dependency_structure",
    "technical_debt": "verify_quality_metrics",
    "security": "verify_security_context"
}


def needs_verification(issue: CodeIssue) -> bool:

    return (
        issue.confidence == "to_verify"
        or (
            issue.severity == "high"
            and issue.confidence == "probable"
        )
    )


def build_verification_requests(
    issues: list[CodeIssue]
) -> list[dict]:

    requests = []

    seen = set()

    for issue in prioritize_issues(issues):

        if not needs_verification(issue):
            continue

        file = issue.file.replace("\\", "/")

        key = (
            issue.agent,
            issue.rule_id,
            file,
            issue.line
        )

        if key in seen:
            continue

        seen.add(key)

        if issue.confidence == "to_verify":

            reason = (
                "The finding requires additional "
                "verification."
            )

        else:

            reason = (
                "High-severity finding with "
                "probable confidence."
            )

        requests.append({
            "agent": issue.agent,
            "rule_id": issue.rule_id,
            "file": file,
            "line": issue.line,
            "severity": issue.severity,
            "confidence": issue.confidence,
            "action": VERIFICATION_ACTIONS[
                issue.agent
            ],
            "reason": reason
        })

    return requests


def requires_human_review(
    issues: list[CodeIssue],
    errors: dict | None = None
) -> bool:

    return bool(issues or errors)