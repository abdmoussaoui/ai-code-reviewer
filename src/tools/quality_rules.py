import json
from pathlib import Path


def load_quality_rules(file_path: str) -> dict:

    source = Path(file_path).read_text(encoding="utf-8")

    return json.loads(source)


def evaluate_metric_changes(
    changes: list[dict],
    rules: dict
) -> list[dict]:

    violations = []

    for change in changes:

        metric = change["metric"]

        if metric not in rules:
            continue

        rule = rules[metric]

        exceeds_threshold = (
            change["after"] >= rule["threshold"]
        )

        significant_increase = (
            not change["is_new"]
            and change["increase"] >= rule["min_increase"]
        )

        if exceeds_threshold or significant_increase:

            severity = (
                "high"
                if change["after"] >= rule["high_threshold"]
                else "medium"
            )

            violations.append({
                **change,
                "rule_id": rule["id"],
                "severity": severity,
                "recommendation": rule["recommendation"]
            })

    return violations