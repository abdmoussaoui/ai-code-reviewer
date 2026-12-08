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
        help="Enable GroqCloud synthesis"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("LANGGRAPH SEQUENTIAL WORKFLOW")
    print("=" * 60)

    print("LLM enabled:", args.llm)

    start = perf_counter()

    # Execute the complete workflow

    result = run_review(
        "examples/before",
        "examples/after",
        use_llm=args.llm
    )

    elapsed = perf_counter() - start

    # Compute final statistics

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\nCOMPLETED ANALYSIS AGENTS")

    pprint(result["completed_agents"])

    print("\nGLOBAL STATISTICS")

    pprint(statistics)

    print("\nERRORS")

    pprint(result.get("errors", {}))

    print("\nSYNTHESIS DECISIONS")

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Iteration count:",
        result["iteration_count"]
    )

    print(
        "Total verification requests:",
        len(result["verification_requests"])
    )

    pprint(result["verification_requests"])

    print("\nFINAL REVIEW REPORT")

    print(result["final_report"])

    # Save the report

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    filename = (
        "workflow_sequential_hybrid.md"
        if args.llm
        else "workflow_sequential_local.md"
    )

    report_path = reports_dir / filename

    report_path.write_text(
        result["final_report"],
        encoding="utf-8"
    )

    print(
        f"\nTotal execution time: {elapsed:.2f} s"
    )

    print("Report saved:", report_path)


if __name__ == "__main__":
    main()