import argparse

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

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--llm",
        action="store_true",
        help="Enable final GroqCloud synthesis"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("LANGGRAPH FEEDBACK LOOP WORKFLOW")
    print("=" * 60)

    print("LLM enabled:", args.llm)

    start = perf_counter()

    result = run_review(
        "examples/before",
        "examples/after",
        use_llm=args.llm,
        execution_mode="feedback"
    )

    elapsed = perf_counter() - start

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\nFINAL STATISTICS")

    pprint(statistics)

    print("\nCOMPLETED ANALYSIS AGENTS")

    pprint(result["completed_agents"])

    print("\n" + "=" * 60)
    print("FEEDBACK LOOP HISTORY")
    print("=" * 60)

    history = result.get(
        "verification_history",
        []
    )

    for cycle in range(
        1,
        result["iteration_count"] + 1
    ):

        print(f"\n--- Cycle {cycle} ---")

        cycle_records = [
            record
            for record in history
            if record.get("cycle") == cycle
        ]

        pprint(cycle_records)

    print("\n" + "=" * 60)
    print("STOPPING DECISION")
    print("=" * 60)

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Verification cycles:",
        result["iteration_count"]
    )

    print(
        "Maximum cycles:",
        MAX_VERIFICATION_ITERATIONS
    )

    print(
        "Last cycle progress:",
        result.get("verification_progress")
    )

    print(
        "Remaining verification requests:",
        len(result["verification_requests"])
    )

    print(
        "Stopping reason:",
        result["routing_status"]
    )

    print(
        "Verification records:",
        len(history)
    )

    print("\nRemaining requests:")

    pprint(result["verification_requests"])

    print("\nErrors:")

    pprint(result["errors"])

    print("\nFINAL REVIEW REPORT")

    print(result["final_report"])

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    filename = (
        "workflow_feedback_hybrid.md"
        if args.llm
        else "workflow_feedback_local.md"
    )

    report_path = reports_dir / filename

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