from src.tools.quality_rules import (
    load_quality_rules,
    evaluate_metric_changes
)

from src.tools.quality_tools import compare_file_quality


def test_load_quality_rules():

    rules = load_quality_rules("rules/quality.json")

    assert len(rules) == 3
    assert rules["complexity"]["threshold"] == 10


def test_quality_violations():

    rules = load_quality_rules("rules/quality.json")

    result = compare_file_quality(
        "examples/before/orders.py",
        "examples/after/orders.py"
    )

    violations = evaluate_metric_changes(
        result["metric_changes"],
        rules
    )

    assert len(violations) == 2

    rule_ids = {
        item["rule_id"] for item in violations
    }

    assert rule_ids == {"QUAL001", "QUAL002"}


def test_acceptable_increase():

    rules = load_quality_rules("rules/quality.json")

    changes = [{
        "metric": "complexity",
        "function": "calculate",
        "before": 1,
        "after": 2,
        "increase": 1,
        "is_new": False
    }]

    assert evaluate_metric_changes(changes, rules) == []


def test_high_severity():

    rules = load_quality_rules("rules/quality.json")

    changes = [{
        "metric": "complexity",
        "function": "calculate",
        "before": 5,
        "after": 16,
        "increase": 11,
        "is_new": False
    }]

    violations = evaluate_metric_changes(changes, rules)

    assert len(violations) == 1
    assert violations[0]["severity"] == "high"


def test_acceptable_new_function():

    rules = load_quality_rules("rules/quality.json")

    changes = [{
        "metric": "complexity",
        "function": "new_function",
        "before": 0,
        "after": 4,
        "increase": 4,
        "is_new": True
    }]

    assert evaluate_metric_changes(changes, rules) == []