from src.agents.technical_debt import technical_debt_agent
from src.tools.review_tools import prepare_review


def main():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    result = technical_debt_agent(state)

    print("=" * 60)
    print("AGENT 2 - TECHNICAL DEBT DETECTOR")
    print("=" * 60)

    if result.get("errors"):
        print("Errors:", result["errors"])

    issues = result["quality_issues"]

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