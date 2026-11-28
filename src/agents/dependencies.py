from pathlib import Path

from src.models import CodeIssue
from src.state import ReviewState

from src.tools.graph_tools import (
    build_dependency_graph,
    compare_graphs
)

from src.tools.architecture_tools import (
    detect_new_violations
)

from src.tools.tree_sitter_tools import (
    analyze_python_syntax
)


def find_import_line(file_path: str, target: str) -> int | None:
    result = analyze_python_syntax(file_path)

    for item in result["imports"]:
        if target in item["statement"]:
            return item["line"]

    return None


def dependency_agent(state: ReviewState) -> dict:
    issues = []

    if not state.get("base_path") or not state.get("head_path"):
        return {"dependency_issues": issues}

    try:
        before = build_dependency_graph(state["base_path"])
        after = build_dependency_graph(state["head_path"])

        comparison = compare_graphs(before, after)

        # Detection of new circular dependencies
        for cycle in comparison["new_cycles"]:

            cycle_edges = list(zip(
                cycle,
                cycle[1:] + cycle[:1]
            ))

            added_edges = comparison["added_edges"]

            source, target = next(
                edge for edge in cycle_edges
                if edge in added_edges
            )

            # file = f"{source}.py"
            # file_path = Path(state["head_path"]) / file
            file = after.nodes[source]["file"]
            file_path = Path(state["head_path"]) / file

            evidence = " -> ".join(
                list(cycle) + [cycle[0]]
            )

            issues.append(CodeIssue(
                agent="dependencies",
                category="architecture",
                severity="high",
                file=file,
                line=after.edges[source, target].get("line"),
                title="Circular dependency detected",
                evidence=evidence,
                recommendation="Remove the circular dependency by separating shared responsibilities.",
                rule_id="DEP001",
                confidence="confirmed"
            ))

        # Detection of new architectural violations
        rules = state.get("architecture_rules", [])

        violations = detect_new_violations(
            before,
            after,
            rules
        )

        for violation in violations:

            source = violation["source"]
            target = violation["target"]

            # file = f"{source}.py"
            # file_path = Path(state["head_path"]) / file
            
            file = after.nodes[source]["file"]
            file_path = Path(state["head_path"]) / file

            issues.append(CodeIssue(
                agent="dependencies",
                category="architecture",
                severity=violation["severity"],
                file=file,
                # line=find_import_line(str(file_path), target),
                line=after.edges[source, target].get("line"),
                title="Architecture rule violation",
                evidence=f"{source} -> {target}",
                recommendation=violation["description"],
                rule_id=violation["rule_id"],
                confidence="confirmed"
            ))

        return {"dependency_issues": issues}

    except Exception as error:
        return {
            "dependency_issues": issues,
            "errors": {"dependencies": str(error)}
        }