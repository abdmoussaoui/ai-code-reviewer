from pathlib import Path
from collections import Counter

from src.tools.security_tools import (
    detect_dangerous_calls,
    detect_hardcoded_secrets
)

from src.tools.bandit_tools import analyze_with_bandit
from src.tools.semgrep_tools import analyze_with_semgrep
from src.tools.security_batch_context import (
    get_security_tool_results
)

RULE_MAPPING = {
    "B307": "SEC001",
    "semgrep-unsafe-eval": "SEC001",

    "B102": "SEC002",
    "semgrep-unsafe-exec": "SEC002",

    "B605": "SEC003",
    "semgrep-unsafe-system": "SEC003",

    "B301": "SEC004",
    "semgrep-unsafe-pickle": "SEC004",

    "B105": "SEC005"
}


SEVERITY_ORDER = {
    "low": 1,
    "medium": 2,
    "high": 3
}


def normalize_rule(rule_id: str) -> str:

    return RULE_MAPPING.get(rule_id, rule_id)


def deduplicate_security_issues(
    issues: list[dict]
) -> list[dict]:

    merged = {}

    for issue in issues:

        rule_id = normalize_rule(issue["rule_id"])

        key = (rule_id, issue["line"])

        if key not in merged:

            merged[key] = {
                **issue,
                "rule_id": rule_id,
                "sources": [issue["source"]]
            }

        else:

            existing = merged[key]

            if issue["source"] not in existing["sources"]:
                existing["sources"].append(
                    issue["source"]
                )

            if SEVERITY_ORDER.get(
                issue["severity"], 0
            ) > SEVERITY_ORDER.get(
                existing["severity"], 0
            ):
                existing["severity"] = issue["severity"]

    return sorted(
        merged.values(),
        key=lambda item: (
            item["line"],
            item["rule_id"]
        )
    )


def analyze_file_security(file_path: str) -> list[dict]:

    if not Path(file_path).is_file():
        return []

    issues = []

    ast_issues = (
        detect_dangerous_calls(file_path)
        + detect_hardcoded_secrets(file_path)
    )

    for issue in ast_issues:

        issues.append({
            **issue,
            "evidence": (
                f"AST detected {issue['rule_id']}"
            ),
            "source": "AST"
        })

    for issue in get_security_tool_results("Bandit",file_path,analyze_with_bandit ):

        issues.append({
            **issue,
            "source": "Bandit"
        })

    for issue in get_security_tool_results(
    "Semgrep",
    file_path,
    analyze_with_semgrep
):

        issues.append({
            **issue,
            "source": "Semgrep"
        })

    return deduplicate_security_issues(issues)


def compare_security_issues(
    before: list[dict],
    after: list[dict]
) -> list[dict]:

    existing = Counter(
        item["rule_id"]
        for item in before
    )

    new_issues = []

    for item in after:

        key = item["rule_id"]

        if existing[key] > 0:
            existing[key] -= 1
        else:
            new_issues.append(item)

    return new_issues


def compare_file_security(
    before_path: str,
    after_path: str
) -> dict:

    before = analyze_file_security(before_path)
    after = analyze_file_security(after_path)

    return {
        "before_issues": before,
        "after_issues": after,
        "new_issues": compare_security_issues(
            before,
            after
        )
    }