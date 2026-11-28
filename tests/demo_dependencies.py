from src.agents.dependencies import dependency_agent
from src.tools.review_tools import prepare_review
from src.tools.architecture_tools import load_architecture_rules


def main():
    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    state["architecture_rules"] = load_architecture_rules(
        "rules/architecture.json"
    )

    result = dependency_agent(state)

    print("=" * 60)
    print("AGENT 1 - DEPENDENCY ANALYST")
    print("=" * 60)

    if result.get("errors"):
        print("Errors:", result["errors"])
        return

    issues = result["dependency_issues"]

    print(f"\nTotal issues detected: {len(issues)}")

    for index, issue in enumerate(issues, start=1):
        print(f"\n--- Issue {index} ---")
        print("Rule:", issue.rule_id)
        print("Title:", issue.title)
        print("Severity:", issue.severity)
        print("File:", issue.file)
        print("Line:", issue.line)
        print("Evidence:", issue.evidence)
        print("Recommendation:", issue.recommendation)
        print("Confidence:", issue.confidence)


if __name__ == "__main__":
    main()