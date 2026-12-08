import argparse

from collections import defaultdict
from contextlib import ExitStack
from functools import wraps
from statistics import median
from threading import Lock
from time import perf_counter
from unittest.mock import patch

from src.orchestration import nodes

from src.tools import security_comparison

from src.orchestration.workflow import run_review

from src.tools.synthesis_tools import (
    collect_issues,
    deduplicate_issues,
    compute_statistics
)


# Functions to instrument

TARGETS = [

    # Analysis agents

    (
        "Agent 1 - Dependencies",
        nodes,
        "dependency_agent"
    ),

    (
        "Agent 2 - Technical debt",
        nodes,
        "technical_debt_agent"
    ),

    (
        "Agent 3 - Security",
        nodes,
        "security_agent"
    ),

    (
        "Agent 4 - Synthesis",
        nodes,
        "synthesis_agent"
    ),

    # Security analysis tools

    (
        "AST - Dangerous calls",
        security_comparison,
        "detect_dangerous_calls"
    ),

    (
        "AST - Hardcoded secrets",
        security_comparison,
        "detect_hardcoded_secrets"
    ),

    (
        "Bandit",
        security_comparison,
        "analyze_with_bandit"
    ),

    (
        "Semgrep",
        security_comparison,
        "analyze_with_semgrep"
    ),

    # Additional verification

    (
        "Targeted verification",
        nodes,
        "verify_eval_context"
    )
]


def timed_function(
    function,
    label,
    measurements,
    lock
):

    @wraps(function)
    def wrapper(*args, **kwargs):

        start = perf_counter()

        try:

            # Execute the real function

            return function(
                *args,
                **kwargs
            )

        finally:

            # Record time even if the function fails

            elapsed = (
                perf_counter() - start
            )

            # Protect concurrent measurements

            with lock:

                measurements[label].append(
                    elapsed
                )

    return wrapper


def profile_once():

    measurements = defaultdict(list)

    lock = Lock()

    # Temporarily instrument the functions

    with ExitStack() as stack:

        for label, module, function_name in TARGETS:

            original = getattr(
                module,
                function_name,
                None
            )

            if not callable(original):

                raise RuntimeError(
                    "Profiling target not found: "
                    f"{module.__name__}.{function_name}"
                )

            wrapper = timed_function(
                original,
                label,
                measurements,
                lock
            )

            stack.enter_context(
                patch.object(
                    module,
                    function_name,
                    wrapper
                )
            )

        # Execute the real feedback workflow

        start = perf_counter()

        result = run_review(
            "examples/before",
            "examples/after",
            use_llm=False,
            execution_mode="feedback"
        )

        total_time = (
            perf_counter() - start
        )

    # All original functions are restored here

    return result, measurements, total_time


def print_measurements(measurements):

    print(
        f"{'Component':<30}"
        f"{'Calls':>8}"
        f"{'Total(s)':>12}"
        f"{'Average(s)':>14}"
    )

    print("-" * 64)

    for label, _, _ in TARGETS:

        durations = measurements.get(
            label,
            []
        )

        calls = len(durations)

        total = sum(durations)

        average = (
            total / calls
            if calls
            else 0.0
        )

        print(
            f"{label:<30}"
            f"{calls:>8}"
            f"{total:>12.4f}"
            f"{average:>14.4f}"
        )


def print_security_breakdown(measurements):

    ast_time = (
        sum(
            measurements.get(
                "AST - Dangerous calls",
                []
            )
        )
        +
        sum(
            measurements.get(
                "AST - Hardcoded secrets",
                []
            )
        )
    )

    bandit_time = sum(
        measurements.get("Bandit", [])
    )

    semgrep_time = sum(
        measurements.get("Semgrep", [])
    )

    security_time = sum(
        measurements.get(
            "Agent 3 - Security",
            []
        )
    )

    other_time = (
        security_time
        - ast_time
        - bandit_time
        - semgrep_time
    )

    components = {

        "AST": ast_time,

        "Bandit": bandit_time,

        "Semgrep": semgrep_time,

        "Other operations": other_time
    }

    print("\nSECURITY AGENT BREAKDOWN")

    print("-" * 50)

    for label, elapsed in components.items():

        percentage = (
            100 * elapsed / security_time
            if security_time > 0
            else 0
        )

        print(
            f"{label:<22}"
            f"{elapsed:>10.4f} s"
            f"{percentage:>10.2f}%"
        )

    print("-" * 50)

    print(
        f"Total security time: "
        f"{security_time:.4f} s"
    )

    print(
        "Bandit calls:",
        len(measurements.get("Bandit", []))
    )

    print(
        "Semgrep calls:",
        len(measurements.get("Semgrep", []))
    )

    external_time = (
        bandit_time + semgrep_time
    )

    external_percentage = (
        external_time / security_time * 100
        if security_time > 0
        else 0
    )

    print(
        f"External tools share: "
        f"{external_percentage:.2f}%"
    )


def print_review_validation(result):

    issues = deduplicate_issues(
        collect_issues(result)
    )

    statistics = compute_statistics(issues)

    print("\nREVIEW VALIDATION")

    print(
        "Total issues:",
        statistics["total_issues"]
    )

    print(
        "Confidence:",
        statistics["by_confidence"]
    )

    print(
        "Severity:",
        statistics["by_severity"]
    )

    print(
        "Rule IDs:",
        sorted(
            issue.rule_id or ""
            for issue in issues
        )
    )

    print(
        "Verification cycles:",
        result["iteration_count"]
    )

    print(
        "Remaining requests:",
        len(result["verification_requests"])
    )

    print(
        "Routing status:",
        result["routing_status"]
    )

    print(
        "Review required:",
        result["review_required"]
    )

    print(
        "Errors:",
        result["errors"]
    )

    expected_rules = [
        "ARCH001",
        "DEP001",
        "F401",
        "QUAL001",
        "QUAL002",
        "SEC001"
    ]

    valid = (

        not result["errors"]

        and sorted(
            issue.rule_id or ""
            for issue in issues
        ) == expected_rules

        and statistics["by_confidence"] == {
            "confirmed": 6,
            "probable": 0,
            "to_verify": 0
        }

        and statistics["by_severity"] == {
            "high": 3,
            "medium": 2,
            "low": 1
        }

        and result["iteration_count"] == 1

        and result["verification_requests"] == []

        and result["routing_status"]
            == "no_verification_needed"

        and result["review_required"] is True
    )

    print(
        "Validation:",
        "SUCCESS" if valid else "FAILED"
    )

    return valid


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--runs",
        type=int,
        default=1,
        help="Number of profiling repetitions"
    )

    args = parser.parse_args()

    if args.runs < 1:

        parser.error(
            "--runs must be at least 1"
        )

    all_times = []

    all_measurements = defaultdict(list)

    all_valid = True

    print("=" * 64)
    print("AI CODE REVIEWER - PERFORMANCE PROFILING")
    print("=" * 64)

    print("Execution mode: feedback")
    print("LLM enabled: False")
    print("Number of runs:", args.runs)

    for index in range(
        1,
        args.runs + 1
    ):

        print("\n" + "=" * 64)

        print(
            f"PROFILING RUN "
            f"{index}/{args.runs}"
        )

        print("=" * 64)

        result, measurements, total_time = (
            profile_once()
        )

        all_times.append(total_time)

        print_measurements(measurements)

        print_security_breakdown(measurements)

        valid = print_review_validation(
            result
        )

        all_valid = all_valid and valid

        print(
            f"\nTotal workflow time: "
            f"{total_time:.4f} s"
        )

        for label, _, _ in TARGETS:

            all_measurements[label].append(
                sum(
                    measurements.get(
                        label,
                        []
                    )
                )
            )

    print("\n" + "=" * 64)
    print("PROFILING SUMMARY")
    print("=" * 64)

    print(
        "Workflow times:",
        [
            round(value, 4)
            for value in all_times
        ]
    )

    print(
        f"Median workflow time: "
        f"{median(all_times):.4f} s"
    )

    print("\nMedian component times:")

    for label, _, _ in TARGETS:

        value = median(
            all_measurements[label]
        )

        print(
            f"{label:<30}"
            f"{value:>12.4f} s"
        )

    print(
        "\nOverall validation:",
        "SUCCESS" if all_valid else "FAILED"
    )

    if not all_valid:

        raise SystemExit(1)


if __name__ == "__main__":
    main()