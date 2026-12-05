import json

from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from src.orchestration.workflow import run_review

from src.tools import (
    security_comparison,
    security_batch_tools
)

from tests.demo_security_audit import (
    build_functional_snapshot,
    compute_input_fingerprints
)

from tests.demo_profile import (
    print_review_validation
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

BASELINE_PATH = (
    PROJECT_ROOT
    / "reports"
    / "security_optimization_baseline.json"
)


def execute_workflow(
    enabled,
    cache_enabled=False,
    parallel_enabled=False
):


    if enabled and cache_enabled:

        label = "BATCH + CACHE"

    elif enabled:

        label = "BATCH"

    else:

        label = "INDIVIDUAL"

    # __

    if enabled and parallel_enabled:

        label += " + PARALLEL TOOLS"



    print("\n" + "=" * 64)

    print(f"FEEDBACK WORKFLOW - {label}")

    print("=" * 64)

    with patch.object(
        security_comparison,
        "analyze_with_bandit",
        wraps=security_comparison.analyze_with_bandit
    ) as individual_bandit:

        with patch.object(
            security_comparison,
            "analyze_with_semgrep",
            wraps=security_comparison.analyze_with_semgrep
        ) as individual_semgrep:

            with patch.object(
                security_batch_tools,
                "_run_json",
                wraps=security_batch_tools._run_json
            ) as batch_calls:

                start = perf_counter()

                result = run_review(
                    str(
                        PROJECT_ROOT
                        / "examples"
                        / "before"
                    ),
                    str(
                        PROJECT_ROOT
                        / "examples"
                        / "after"
                    ),
                    use_llm=False,
                    execution_mode="feedback",
                    security_batch=enabled,
                    security_cache=cache_enabled,
                    security_parallel=parallel_enabled

                )

                elapsed = (
                    perf_counter() - start
                )

                counts = {
                    "individual_bandit":
                        individual_bandit.call_count,

                    "individual_semgrep":
                        individual_semgrep.call_count,

                    "batch":
                        batch_calls.call_count
                }

    print("\nEXTERNAL TOOL CALLS")

    for name, count in counts.items():

        print(f"{name}: {count}")

    print(
        "Total calls:",
        sum(counts.values())
    )

    valid = print_review_validation(
        result
    )

    print(
        f"\nWorkflow time: {elapsed:.4f} s"
    )

    snapshot = build_functional_snapshot(
        result
    )

    return (
        snapshot,
        elapsed,
        counts,
        valid
    )


def compare_snapshots(
    reference,
    candidate,
    label
):

    keys = set(reference) | set(candidate)

    differences = [
        key
        for key in sorted(keys)
        if reference.get(key) != candidate.get(key)
    ]

    print(
        f"{label}:",
        not differences
    )

    if differences:

        print(
            "Different fields:",
            differences
        )

    return not differences


def main():

    baseline = json.loads(
        BASELINE_PATH.read_text(
            encoding="utf-8"
        )
    )

    fingerprints = (
        compute_input_fingerprints()
    )

    if fingerprints != baseline[
        "input_fingerprints"
    ]:

        raise SystemExit(
            "Baseline inputs have changed."
        )

    print("=" * 64)
    print("COMPLETE BATCH WORKFLOW EVALUATION")
    print("=" * 64)

    # Original implementation

    (
        individual,
        individual_time,
        individual_counts,
        individual_valid
    ) = execute_workflow(False)

    # Optimized implementation

    (
        batch,
        batch_time,
        batch_counts,
        batch_valid
    ) = execute_workflow(True)

    print("\n" + "=" * 64)

    print("FUNCTIONAL EQUIVALENCE")

    print("=" * 64)

    reference = baseline[
        "functional_result"
    ]

    original_equivalent = compare_snapshots(
        reference,
        individual,
        "Individual vs original baseline"
    )

    batch_equivalent = compare_snapshots(
        reference,
        batch,
        "Batch vs original baseline"
    )

    pair_equivalent = compare_snapshots(
        individual,
        batch,
        "Individual vs Batch"
    )

    inputs_unchanged = (
        fingerprints
        == compute_input_fingerprints()
    )

    print(
        "Inputs unchanged:",
        inputs_unchanged
    )

    print("\n" + "=" * 64)

    print("PERFORMANCE COMPARISON")

    print("=" * 64)

    print(
        f"Individual time: "
        f"{individual_time:.4f} s"
    )

    print(
        f"Batch time: "
        f"{batch_time:.4f} s"
    )

    print(
        f"Time saved: "
        f"{individual_time - batch_time:.4f} s"
    )

    print(
        f"Speedup: "
        f"{individual_time / batch_time:.3f}x"
    )

    reduction = (
        1 - batch_time / individual_time
    ) * 100

    print(
        f"Time reduction: "
        f"{reduction:.2f}%"
    )

    print(
        "Individual total calls:",
        sum(individual_counts.values())
    )

    print(
        "Batch total calls:",
        sum(batch_counts.values())
    )

    expected_individual = {
        "individual_bandit": 6,
        "individual_semgrep": 6,
        "batch": 0
    }

    expected_batch = {
        "individual_bandit": 0,
        "individual_semgrep": 0,
        "batch": 4
    }

    call_pattern_valid = (
        individual_counts == expected_individual
        and batch_counts == expected_batch
    )

    print(
        "Expected call pattern:",
        call_pattern_valid
    )

    valid = all([
        individual_valid,
        batch_valid,
        original_equivalent,
        batch_equivalent,
        pair_equivalent,
        inputs_unchanged,
        call_pattern_valid
    ])

    print(
        "\nOverall validation:",
        "SUCCESS" if valid else "FAILED"
    )

    if not valid:

        raise SystemExit(1)


if __name__ == "__main__":
    main()