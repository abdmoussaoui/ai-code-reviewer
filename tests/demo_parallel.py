from time import perf_counter
from pathlib import Path
from pprint import pprint

from src.orchestration.workflow import run_review

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    compute_statistics
)


def execute_workflow(mode):

    start = perf_counter()

    result = run_review(
        "examples/before",
        "examples/after",
        use_llm=False,
        execution_mode=mode
    )

    elapsed = perf_counter() - start

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\n" + "=" * 60)
    print(f"{mode.upper()} WORKFLOW")
    print("=" * 60)

    print("\nCompleted agents:")

    pprint(result["completed_agents"])

    print("\nStatistics:")

    pprint(statistics)

    print("\nErrors:", result["errors"])

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Verification requests:",
        len(result["verification_requests"])
    )

    print("\nVerification details:")

    pprint(result["verification_requests"])

    print(f"\nExecution time: {elapsed:.2f} s")

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    report_path = (
        reports_dir
        / f"comparison_{mode}.md"
    )

    report_path.write_text(
        result["final_report"],
        encoding="utf-8"
    )

    print("Report saved:", report_path)

    return result, elapsed


def main():

    print("=" * 60)
    print("SEQUENTIAL VS PARALLEL COMPARISON")
    print("=" * 60)

    # 1. Execute sequential architecture

    sequential_result, sequential_time = (
        execute_workflow("sequential")
    )

    # 2. Execute parallel architecture

    parallel_result, parallel_time = (
        execute_workflow("parallel")
    )

    # 3. Compare deterministic outputs

    keys = [
        "dependency_issues",
        "quality_issues",
        "security_issues",
        "completed_agents",
        "errors",
        "review_required",
        "verification_requests",
        "final_report",
        "iteration_count"
    ]

    equivalent = all(
        sequential_result[key] == parallel_result[key]
        for key in keys
    )

    # 4. Validate analysis completeness

    analysis_success = (
        not sequential_result["errors"]
        and not parallel_result["errors"]
    )

    # 5. Calculate performance indicators

    speedup = sequential_time / parallel_time

    time_saved = sequential_time - parallel_time

    reduction = (
        time_saved / sequential_time
    ) * 100

    # 6. Display comparison

    print("\n" + "=" * 60)
    print("PERFORMANCE COMPARISON")
    print("=" * 60)

    print(
        f"Sequential time: {sequential_time:.2f} s"
    )

    print(
        f"Parallel time: {parallel_time:.2f} s"
    )

    print(f"Time saved: {time_saved:.2f} s")

    print(f"Speedup: {speedup:.3f}x")

    print(f"Time reduction: {reduction:.2f}%")

    print("\nEquivalent results:", equivalent)

    print("Analysis successful:", analysis_success)

    status = (
        equivalent and analysis_success
    )

    print(
        "Validation:",
        "SUCCESS" if status else "FAILED"
    )

    if not status:

        raise SystemExit(1)


if __name__ == "__main__":
    main()