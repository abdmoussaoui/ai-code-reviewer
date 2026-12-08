import json
from pathlib import Path
from fnmatch import fnmatchcase

import networkx as nx


def load_architecture_rules(file_path: str) -> list[dict]:
    source = Path(file_path).read_text(encoding="utf-8-sig")
    return json.loads(source)


def detect_architecture_violations(
    graph: nx.DiGraph,
    rules: list[dict]
) -> list[dict]:

    violations = []

    for rule in rules:
        for source, target in graph.edges():

            if (
                fnmatchcase(source, rule["source"])
                and fnmatchcase(target, rule["target"])
            ):
                violations.append({
                    "rule_id": rule["id"],
                    "source": source,
                    "target": target,
                    "description": rule["description"],
                    "severity": rule["severity"]
                })

    return violations


def detect_new_violations(
    before: nx.DiGraph,
    after: nx.DiGraph,
    rules: list[dict]
) -> list[dict]:

    old_violations = detect_architecture_violations(before, rules)
    new_violations = detect_architecture_violations(after, rules)

    return [
        violation
        for violation in new_violations
        if violation not in old_violations
    ]