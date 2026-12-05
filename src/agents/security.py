from pathlib import Path

from src.models import CodeIssue
from src.state import ReviewState

from src.tools.security_comparison import (
    compare_file_security
)

from src.tools.security_rules import (
    load_security_rules,
    evaluate_security_issues
)

from src.tools.security_batch_context import (
    security_batch_context
)


def _security_agent_core(state: ReviewState) -> dict:
    issues = []
    errors = []

    if not state.get("base_path") or not state.get("head_path"):
        return {"security_issues": issues}

    try:

        rules_path = (
            Path(__file__).resolve().parents[2]
            / "rules"
            / "security_policy.json"
        )

        rules = load_security_rules(str(rules_path))

    except Exception:
        return {
            "security_issues": [],
            "errors": {
                "security": "Unable to load security policy"
            }
        }

    base = Path(state["base_path"]).resolve()
    head = Path(state["head_path"]).resolve()

    for file in state.get("changed_files", []):

        if not file.endswith(".py"):
            continue

        before_path = (base / file).resolve()
        after_path = (head / file).resolve()

        # Prevent access outside the analyzed project
        if (
            not before_path.is_relative_to(base)
            or not after_path.is_relative_to(head)
        ):
            errors.append("Invalid file path")
            continue

        # Ignore deleted files
        if not after_path.is_file():
            continue

        try:

            # 1. Compare security observations
            result = compare_file_security(
                str(before_path),
                str(after_path)
            )

            # 2. Apply security policy
            evaluated = evaluate_security_issues(
                result["new_issues"],
                rules
            )

            # 3. Generate structured observations
            for issue in evaluated:

                sources = ", ".join(
                    issue.get("sources", [])
                )

                issues.append(CodeIssue(
                    agent="security",
                    category="security",
                    severity=issue["severity"],
                    file=file,
                    line=issue["line"],
                    title=issue["title"],
                    evidence=(
                        f"{issue['evidence']} "
                        f"| Sources: {sources}"
                    ),
                    recommendation=issue["recommendation"],
                    rule_id=issue["rule_id"],
                    confidence=issue["confidence"]
                ))

        except Exception as error:

            errors.append(
                f"{file}: {type(error).__name__}"
            )

    output = {"security_issues": issues}

    if errors:
        output["errors"] = {
            "security": "; ".join(errors)
        }

    return output

#
def security_agent(state: ReviewState) -> dict:

    with security_batch_context(state):

        return _security_agent_core(state)