from src.models import CodeIssue
from src.state import ReviewState


def collect_issues(state: ReviewState) -> list[CodeIssue]:

    issues = []

    issue_keys = (
        "dependency_issues",
        "quality_issues",
        "security_issues"
    )

    for key in issue_keys:

        issues.extend(state.get(key, []))

    return issues

SEVERITY_ORDER = {
    "low": 1,
    "medium": 2,
    "high": 3
}


CONFIDENCE_ORDER = {
    "to_verify": 1,
    "probable": 2,
    "confirmed": 3
}


def get_issue_key(issue: CodeIssue) -> tuple:

    return (
        issue.category,
        issue.rule_id,
        issue.file.replace("\\", "/"),
        issue.line,
        issue.title.strip().lower(),
        issue.evidence.strip()
    )


def deduplicate_issues(
    issues: list[CodeIssue]
) -> list[CodeIssue]:

    unique_issues = {}

    for issue in issues:

        key = get_issue_key(issue)

        if key not in unique_issues:

            unique_issues[key] = issue

        else:

            existing = unique_issues[key]

            current_priority = (
                SEVERITY_ORDER[issue.severity],
                CONFIDENCE_ORDER[issue.confidence]
            )

            existing_priority = (
                SEVERITY_ORDER[existing.severity],
                CONFIDENCE_ORDER[existing.confidence]
            )

            if current_priority > existing_priority:

                unique_issues[key] = issue

    return list(unique_issues.values())
# Classification par catégorie
def group_issues_by_category(
    issues: list[CodeIssue]
) -> dict:

    groups = {
        "architecture": [],
        "quality": [],
        "security": []
    }

    for issue in issues:

        groups[issue.category].append(issue)

    return groups

#Priorisation
def prioritize_issues(
    issues: list[CodeIssue]
) -> list[CodeIssue]:

    return sorted(
        issues,
        key=lambda issue: (
            -SEVERITY_ORDER[issue.severity],
            -CONFIDENCE_ORDER[issue.confidence],
            issue.file,
            issue.line or 0,
            issue.rule_id or ""
        )
    )

#Calcul des statistiques
def compute_statistics(
    issues: list[CodeIssue]
) -> dict:

    statistics = {
        "total_issues": len(issues),

        "by_severity": {
            "high": 0,
            "medium": 0,
            "low": 0
        },

        "by_category": {
            "architecture": 0,
            "quality": 0,
            "security": 0
        },

        "by_agent": {
            "dependencies": 0,
            "technical_debt": 0,
            "security": 0
        },

        "by_confidence": {
            "confirmed": 0,
            "probable": 0,
            "to_verify": 0
        },

        "affected_files": 0
    }

    files = set()

    for issue in issues:

        statistics["by_severity"][
            issue.severity
        ] += 1

        statistics["by_category"][
            issue.category
        ] += 1

        statistics["by_agent"][
            issue.agent
        ] += 1

        statistics["by_confidence"][
            issue.confidence
        ] += 1

        files.add(
            issue.file.replace("\\", "/")
        )

    statistics["affected_files"] = len(files)

    return statistics