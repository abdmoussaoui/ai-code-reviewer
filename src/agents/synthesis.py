from src.state import ReviewState

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    prioritize_issues
)

from src.tools.report_tools import (
    generate_final_report
)

from src.tools.verification_tools import (
    build_verification_requests,
    requires_human_review
)


def synthesis_agent(state: ReviewState) -> dict:

    # 1. Check analysis completeness

    errors = dict(state.get("errors", {}))

    expected_results = {
        "dependencies": "dependency_issues",
        "technical_debt": "quality_issues",
        "security": "security_issues"
    }

    for agent, key in expected_results.items():

        if key not in state:

            errors.setdefault(
                agent,
                "Agent results are missing"
            )

    # 2. Collect all findings

    issues = collect_issues(state)

    # 3. Remove duplicate findings

    unique_issues = deduplicate_issues(issues)

    # 4. Prioritize findings

    prioritized = prioritize_issues(
        unique_issues
    )

    # 5. Build verification requests

    verification_requests = (
        build_verification_requests(prioritized)
    )

    # 6. Determine whether human review is needed

    review_required = requires_human_review(
        prioritized,
        errors
    )

    # 7. Check explicit cloud authorization

    use_llm = state.get("use_llm", False) is True

    # 8. Generate the final report

    final_report = generate_final_report(
        prioritized,
        use_llm=use_llm,
        errors=errors
    )

    # 9. Append deterministic verification status

    final_report += (
        "\n\n## 7. Verification Status\n\n"
        f"- Human review required: {review_required}\n"
        f"- Verification requests: "
        f"{len(verification_requests)}\n"
    )

    if verification_requests:

        final_report += (
            "\nAdditional static verification "
            "has been requested but is not yet completed."
        )

    # 10. Return structured outputs

    return {
        "final_report": final_report,
        "review_required": review_required,
        "verification_requests": verification_requests
    }