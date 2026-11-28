from pathlib import Path
from collections import Counter

from src.tools.metrics_tools import (
    calculate_complexity,
    calculate_nesting_depth,
    calculate_function_length,
    detect_duplicate_functions
)

from src.tools.ruff_tools import analyze_with_ruff


def analyze_file_quality(file_path: str) -> dict:

    if not Path(file_path).is_file():
        return {
            "complexity": {},
            "nesting": {},
            "length": {},
            "duplicates": [],
            "ruff": []
        }

    return {
        "complexity": calculate_complexity(file_path),
        "nesting": calculate_nesting_depth(file_path),
        "length": calculate_function_length(file_path),
        "duplicates": detect_duplicate_functions(file_path),
        "ruff": analyze_with_ruff(file_path)
    }


def compare_metrics(before: dict, after: dict) -> list[dict]:

    changes = []

    for metric in ("complexity", "nesting", "length"):

        for function, after_value in after[metric].items():

            before_value = before[metric].get(function, 0)

            if after_value > before_value:

                changes.append({
                    "metric": metric,
                    "function": function,
                    "before": before_value,
                    "after": after_value,
                    "increase": after_value - before_value,
                    "is_new": function not in before[metric]
                })

    return changes


def compare_ruff(before: list, after: list) -> list[dict]:

    existing = Counter(
        (item["rule_id"], item["message"])
        for item in before
    )

    new_issues = []

    for item in after:

        key = (item["rule_id"], item["message"])

        if existing[key] > 0:
            existing[key] -= 1
        else:
            new_issues.append(item)

    return new_issues


def compare_duplicates(before: list, after: list) -> list[dict]:

    existing = {
        (item["original"], item["duplicate"])
        for item in before
    }

    return [
        item for item in after
        if (item["original"], item["duplicate"]) not in existing
    ]


def compare_file_quality(
    before_path: str,
    after_path: str
) -> dict:

    before = analyze_file_quality(before_path)
    after = analyze_file_quality(after_path)

    return {
        "metric_changes": compare_metrics(before, after),
        "new_duplicates": compare_duplicates(
            before["duplicates"],
            after["duplicates"]
        ),
        "new_ruff_issues": compare_ruff(
            before["ruff"],
            after["ruff"]
        )
    }