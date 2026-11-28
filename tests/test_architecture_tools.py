from src.tools.graph_tools import build_dependency_graph

from src.tools.architecture_tools import (
    load_architecture_rules,
    detect_architecture_violations,
    detect_new_violations
)


def test_load_rules():
    rules = load_architecture_rules("rules/architecture.json")

    assert len(rules) == 1
    assert rules[0]["id"] == "ARCH001"


def test_no_violation_before():
    graph = build_dependency_graph("examples/before")
    rules = load_architecture_rules("rules/architecture.json")

    assert detect_architecture_violations(graph, rules) == []


def test_violation_after():
    graph = build_dependency_graph("examples/after")
    rules = load_architecture_rules("rules/architecture.json")

    violations = detect_architecture_violations(graph, rules)

    assert len(violations) == 1
    assert violations[0]["rule_id"] == "ARCH001"
    assert violations[0]["source"] == "prices"
    assert violations[0]["target"] == "orders"


def test_new_violations():
    before = build_dependency_graph("examples/before")
    after = build_dependency_graph("examples/after")
    rules = load_architecture_rules("rules/architecture.json")

    assert len(detect_new_violations(before, after, rules)) == 1
    assert detect_new_violations(after, after, rules) == []
    