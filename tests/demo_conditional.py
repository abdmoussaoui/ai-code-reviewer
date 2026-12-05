from pathlib import Path
from pprint import pprint
from time import perf_counter

from src.orchestration.workflow import run_review

from src.orchestration.routing import (
    MAX_VERIFICATION_ITERATIONS
)

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    compute_statistics
)


def main():

    print("=" * 60)
    print("LANGGRAPH CONDITIONAL WORKFLOW")
    print("=" * 60)

    start = perf_counter()

    result = run_review(
        "examples/before",
        "examples/after",
        use_llm=False,
        execution_mode="conditional"
    )

    elapsed = perf_counter() - start

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\nGLOBAL STATISTICS")

    pprint(statistics)

    print("\nCOMPLETED AGENTS")

    pprint(result["completed_agents"])

    print("\nERRORS")

    pprint(result["errors"])

    print("\n" + "=" * 60)
    print("ROUTING DECISION")
    print("=" * 60)

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Verification requests:",
        len(result["verification_requests"])
    )

    print(
        "Iteration count:",
        result["iteration_count"]
    )

    print(
        "Maximum iterations:",
        MAX_VERIFICATION_ITERATIONS
    )

    print(
        "Routing status:",
        result["routing_status"]
    )

    print("\nVERIFICATION DETAILS")

    pprint(result["verification_requests"])

    print("\nFINAL REVIEW REPORT")

    print(result["final_report"])

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    report_path = (
        reports_dir
        / "workflow_conditional.md"
    )

    report_path.write_text(
        result["final_report"],
        encoding="utf-8"
    )

    print(
        f"\nExecution time: {elapsed:.2f} s"
    )

    print("Report saved:", report_path)


if __name__ == "__main__":
    main()