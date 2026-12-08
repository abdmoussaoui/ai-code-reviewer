import ast
from pathlib import Path

from src.models import CodeIssue
from src.state import ReviewState

from src.tools.quality_tools import compare_file_quality
from src.tools.metrics_tools import collect_functions

from src.tools.quality_rules import (
    load_quality_rules,
    evaluate_metric_changes
)


def find_function_line(
    file_path: str,
    function_name: str
) -> int | None:

    source = Path(file_path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source)

    functions = collect_functions(tree)

    node = functions.get(function_name)

    return node.lineno if node else None


def technical_debt_agent(state: ReviewState) -> dict:

    issues = []
    errors = []

    if not state.get("base_path") or not state.get("head_path"):
        return {"quality_issues": issues}

    try:
        rules = load_quality_rules("rules/quality.json")

    except Exception as error:
        return {
            "quality_issues": [],
            "errors": {"technical_debt": str(error)}
        }

    base = Path(state["base_path"])
    head = Path(state["head_path"])

    for file in state.get("changed_files", []):

        if not file.endswith(".py"):
            continue

        before_path = base / file
        after_path = head / file

        if not after_path.is_file():
            continue

        try:
            result = compare_file_quality(
                str(before_path),
                str(after_path)
            )

            # 1. Metric violations
            violations = evaluate_metric_changes(
                result["metric_changes"],
                rules
            )

            for violation in violations:

                function = violation["function"]
                metric = violation["metric"]

                issues.append(CodeIssue(
                    agent="technical_debt",
                    category="quality",
                    severity=violation["severity"],
                    file=file,
                    line=find_function_line(
                        str(after_path),
                        function
                    ),
                    title=f"Increased {metric}",
                    evidence=(
                        f"Function {function}: "
                        f"{violation['before']} -> "
                        f"{violation['after']} "
                        f"(+{violation['increase']})"
                    ),
                    recommendation=violation["recommendation"],
                    rule_id=violation["rule_id"],
                    confidence="confirmed"
                ))

            # 2. New duplicate functions
            for duplicate in result["new_duplicates"]:

                issues.append(CodeIssue(
                    agent="technical_debt",
                    category="quality",
                    severity="medium",
                    file=file,
                    line=duplicate["duplicate_line"],
                    title="Duplicate function body",
                    evidence=(
                        f"{duplicate['original']} and "
                        f"{duplicate['duplicate']} "
                        "have identical function bodies"
                    ),
                    recommendation=(
                        "Review the duplication and extract "
                        "shared logic when appropriate."
                    ),
                    rule_id="QUAL004",
                    confidence="probable"
                ))

            # 3. New Ruff diagnostics
            for diagnostic in result["new_ruff_issues"]:

                severity = (
                    "high"
                    if diagnostic["rule_id"] == "F821"
                    else "low"
                )

                issues.append(CodeIssue(
                    agent="technical_debt",
                    category="quality",
                    severity=severity,
                    file=file,
                    line=diagnostic["line"],
                    title="Ruff code quality issue",
                    evidence=diagnostic["message"],
                    recommendation=(
                        "Review and resolve the reported "
                        "Ruff diagnostic."
                    ),
                    rule_id=diagnostic["rule_id"],
                    confidence="confirmed"
                ))

        except Exception as error:
            errors.append(f"{file}: {error}")

    output = {"quality_issues": issues}

    if errors:
        output["errors"] = {
            "technical_debt": "; ".join(errors)
        }

    return output