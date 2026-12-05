from src.state import ReviewState

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    prioritize_issues
)

from src.tools.report_tools import (
    build_deterministic_report
)

from src.tools.verification_tools import (
    build_verification_requests
)


def build_synthesis_fallback(
    state: ReviewState,
    errors: dict[str, str]
) -> dict:

    # 1. Recover existing findings

    issues = collect_issues(state)

    issues = deduplicate_issues(issues)

    issues = prioritize_issues(issues)

    # 2. Preserve unresolved requests

    requests = build_verification_requests(
        issues
    )

    # 3. Try deterministic reporting

    try:

        report = build_deterministic_report(
            issues,
            errors
        )

    except Exception:

        # Last-resort minimal report

        report = (
            "# AI Code Review Report\n\n"
            "WARNING: The analysis is incomplete.\n\n"
            "Detailed report generation failed.\n\n"
            f"Available findings: {len(issues)}\n\n"
            "Structured findings remain available "
            "in the review state."
        )

    # 4. Record the degraded mode

    report += (
        "\n\n## 6. AI-Generated Synthesis\n\n"
        "Mode: FALLBACK\n\n"
        "Normal synthesis could not be completed. "
        "Cloud synthesis is not retried.\n\n"
        "## 7. Verification Status\n\n"
        "- Human review required: True\n"
        f"- Verification requests: {len(requests)}\n"
    )

    # 5. Return deterministic decisions

    return {
        "final_report": report,
        "review_required": True,
        "verification_requests": requests
    }