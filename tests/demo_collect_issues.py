import json
from pathlib import Path

from src.tools.review_tools import prepare_review
from src.agents.dependencies import dependency_agent
from src.agents.technical_debt import technical_debt_agent
from src.agents.security import security_agent
from src.tools.synthesis_tools import collect_issues
from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues
)

from pprint import pprint

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    group_issues_by_category,
    prioritize_issues,
    compute_statistics
)
from src.tools.prompt_tools import (
    SYSTEM_PROMPT,
    build_synthesis_prompt
)
from src.tools.report_tools import (
    generate_final_report
)
from src.tools.verification_tools import (
    build_verification_requests,
    requires_human_review
)

def main():

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    # Load architecture rules
    state["architecture_rules"] = json.loads(
        Path("rules/architecture.json").read_text(
            encoding="utf-8"
        )
    )

    # Run the three agents
    for agent in (
        dependency_agent,
        technical_debt_agent,
        security_agent
    ):

        result = agent(state)

        errors = {
            **state.get("errors", {}),
            **result.get("errors", {})
        }

        state.update(result)
        state["errors"] = errors

    # Collect all issues
    issues = collect_issues(state)

    #
    unique_issues = deduplicate_issues(issues)

    print("\nBefore deduplication:", len(issues))

    print("After deduplication:", len(unique_issues))

    print(
        "Duplicates removed:",
        len(issues) - len(unique_issues)
    )

    print(
        "Unique rules:",
        [issue.rule_id for issue in unique_issues]
    )
    
    #
    print("=" * 60)
    print("GLOBAL ISSUES COLLECTION")
    print("=" * 60)

    print("Dependency issues:", len(
        state["dependency_issues"]
    ))

    print("Quality issues:", len(
        state["quality_issues"]
    ))

    print("Security issues:", len(
        state["security_issues"]
    ))

    print("\nTotal issues:", len(issues))
    print("Rules:", [i.rule_id for i in issues])
    print("Errors:", state.get("errors", {}))

    #
    prioritized = prioritize_issues(unique_issues)

    groups = group_issues_by_category(
        unique_issues
    )

    statistics = compute_statistics(
        unique_issues
    )

    print("\n" + "=" * 60)
    print("CLASSIFICATION AND PRIORITIZATION")
    print("=" * 60)

    for index, issue in enumerate(
        prioritized, start=1
    ):

        print(
            f"{index}. {issue.rule_id} | "
            f"{issue.severity.upper()} | "
            f"{issue.confidence} | "
            f"{issue.file}:{issue.line}"
        )

    print("\nISSUES BY CATEGORY")

    for category, items in groups.items():

        print(f"{category}: {len(items)}")

    print("\nGLOBAL STATISTICS")

    pprint(statistics)
    #
    # 7. Prompt engineering

    prompt = build_synthesis_prompt(prioritized)

    print("\n" + "=" * 60)
    print("SYSTEM PROMPT")
    print("=" * 60)

    print(SYSTEM_PROMPT)

    print("\n" + "=" * 60)
    print("USER PROMPT")
    print("=" * 60)

    print(prompt)

    # 8. Final hybrid report

    report = generate_final_report(
        prioritized,
        use_llm=True,
        errors=state.get("errors", {})
    )

    print("\n" + "=" * 60)
    print("FINAL REVIEW REPORT")
    print("=" * 60)

    print(report)

    # Save the report locally

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    report_path = reports_dir / "review_demo.md"

    report_path.write_text(
        report,
        encoding="utf-8"
    )

    print("\nReport saved:", report_path)

    # 9. Verification requests

    requests = build_verification_requests(
        prioritized
    )

    review_required = requires_human_review(
        prioritized,
        state.get("errors", {})
    )

    print("\n" + "=" * 60)
    print("VERIFICATION REQUESTS")
    print("=" * 60)

    print("Review required:", review_required)

    print("Total verification requests:", len(requests))

    for index, request in enumerate(
        requests, start=1
    ):

        print(f"\n--- Request {index} ---")

        pprint(request)
if __name__ == "__main__":
    main()