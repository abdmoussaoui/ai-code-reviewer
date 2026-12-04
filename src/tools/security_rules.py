import json
from pathlib import Path


def load_security_rules(file_path: str) -> dict:

    source = Path(file_path).read_text(
        encoding="utf-8"
    )

    return json.loads(source)


def evaluate_security_issues(
    issues: list[dict],
    rules: dict
) -> list[dict]:

    evaluated = []

    for issue in issues:

        rule_id = issue["rule_id"]

        rule = rules.get(rule_id, {})

        sources = set(issue.get("sources", []))

        if len(sources) >= 2:
            confidence = "probable"

        elif "AST" in sources:
            confidence = "probable"

        else:
            confidence = "to_verify"

        evaluated.append({
            **issue,
            "title": rule.get(
                "title",
                issue["message"]
            ),
            "severity": rule.get(
                "severity",
                issue["severity"]
            ),
            "recommendation": rule.get(
                "recommendation",
                issue["recommendation"]
            ),
            "confidence": confidence
        })

    return evaluated