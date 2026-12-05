import argparse

from pathlib import Path
from pprint import pprint
from time import perf_counter

from src.orchestration.workflow import run_review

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
    print("LANGGRAPH TARGETED VERIFICATION WORKFLOW")
    print("=" * 60)

    print("LLM enabled:", args.llm)

    start = perf_counter()

    result = run_review(
        "examples/before",
        "examples/after",
        use_llm=args.llm,
        execution_mode="verification"
    )

    elapsed = perf_counter() - start

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\nFINAL STATISTICS")

    pprint(statistics)

    print("\nCOMPLETED AGENTS")

    pprint(result["completed_agents"])

    print("\n" + "=" * 60)
    print("VERIFICATION HISTORY")
    print("=" * 60)

    history = result.get(
        "verification_history",
        []
    )

    print("Verification records:", len(history))

    for index, entry in enumerate(
        history,
        start=1
    ):

        print(f"\n--- Verification {index} ---")

        pprint(entry)

    print("\n" + "=" * 60)
    print("FINAL SECURITY FINDINGS")
    print("=" * 60)

    for issue in result["security_issues"]:

        pprint(issue.model_dump())

    print("\n" + "=" * 60)
    print("FINAL WORKFLOW DECISION")
    print("=" * 60)

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Iteration count:",
        result["iteration_count"]
    )

    print(
        "Remaining verification requests:",
        len(result["verification_requests"])
    )

    print(
        "Routing status:",
        result["routing_status"]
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
        "workflow_verification_hybrid.md"
        if args.llm
        else "workflow_verification_local.md"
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