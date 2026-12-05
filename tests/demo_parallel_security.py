import json

from tests.demo_batch_workflow import (
    execute_workflow,
    compare_snapshots,
    BASELINE_PATH
)

from tests.demo_security_audit import (
    compute_input_fingerprints
)


def main():

    baseline = json.loads(
        BASELINE_PATH.read_text(
            encoding="utf-8"
        )
    )

    reference = baseline[
        "functional_result"
    ]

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

    print("SECURITY TOOLS CONCURRENCY EVALUATION")

    print("=" * 64)

    # Experiment 1: Sequential security tools

    print("\nEXPERIMENT 1: SEQUENTIAL TOOLS")

    (
        sequential,
        sequential_time,
        sequential_calls,
        sequential_valid
    ) = execute_workflow(
        True,
        cache_enabled=False,
        parallel_enabled=False
    )

    # Experiment 2: Concurrent security tools

    print("\nEXPERIMENT 2: CONCURRENT TOOLS")

    (
        parallel,
        parallel_time,
        parallel_calls,
        parallel_valid
    ) = execute_workflow(
        True,
        cache_enabled=False,
        parallel_enabled=True
    )

    print("\n" + "=" * 64)

    print("FUNCTIONAL EQUIVALENCE")

    print("=" * 64)

    checks = [
        compare_snapshots(
            reference,
            sequential,
            "Sequential vs baseline"
        ),
        compare_snapshots(
            reference,
            parallel,
            "Concurrent vs baseline"
        ),
        compare_snapshots(
            sequential,
            parallel,
            "Sequential vs concurrent"
        )
    ]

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
        f"Sequential tools: "
        f"{sequential_time:.4f} s"
    )

    print(
        f"Concurrent tools: "
        f"{parallel_time:.4f} s"
    )

    print(
        f"Time saved: "
        f"{sequential_time - parallel_time:.4f} s"
    )

    speedup = (
        sequential_time / parallel_time
    )

    print(
        f"Speedup: {speedup:.3f}x"
    )

    reduction = (
        1 - parallel_time / sequential_time
    ) * 100

    print(
        f"Time reduction: {reduction:.2f}%"
    )

    print(
        "Sequential total calls:",
        sum(sequential_calls.values())
    )

    print(
        "Concurrent total calls:",
        sum(parallel_calls.values())
    )

    expected_calls = dict(
        individual_bandit=0,
        individual_semgrep=0,
        batch=4
    )

    call_pattern_valid = (
        sequential_calls == expected_calls
        and parallel_calls == expected_calls
    )

    print(
        "Expected call pattern:",
        call_pattern_valid
    )

    valid = all([
        sequential_valid,
        parallel_valid,
        all(checks),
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