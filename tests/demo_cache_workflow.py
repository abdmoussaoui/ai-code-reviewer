import json

from src.tools.security_cache import (
    SECURITY_SCAN_CACHE
)

from tests.demo_batch_workflow import (
    execute_workflow,
    compare_snapshots,
    BASELINE_PATH
)

from tests.demo_security_audit import (
    compute_input_fingerprints
)


def print_cache_status():

    print("\nCACHE STATUS")

    print(
        "Entries:",
        len(SECURITY_SCAN_CACHE)
    )

    print(
        "Serialized size:",
        SECURITY_SCAN_CACHE.size_bytes,
        "bytes"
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
    print("SECURITY CACHE WORKFLOW EVALUATION")
    print("=" * 64)

    SECURITY_SCAN_CACHE.clear()

    try:

        # Experiment 1: Batch without cache

        print("\nEXPERIMENT 1: BATCH WITHOUT CACHE")

        (
            no_cache,
            no_cache_time,
            no_cache_calls,
            no_cache_valid
        ) = execute_workflow(
            True,
            cache_enabled=False
        )

        print_cache_status()

        no_cache_empty = (
            len(SECURITY_SCAN_CACHE) == 0
        )

        # Experiment 2: Cold cache

        SECURITY_SCAN_CACHE.clear()

        print("\nEXPERIMENT 2: COLD CACHE")

        (
            cold,
            cold_time,
            cold_calls,
            cold_valid
        ) = execute_workflow(
            True,
            cache_enabled=True
        )

        print_cache_status()

        cold_entries = len(
            SECURITY_SCAN_CACHE
        )

        # Experiment 3: Warm cache

        # Do not clear the cache here.

        print("\nEXPERIMENT 3: WARM CACHE")

        (
            warm,
            warm_time,
            warm_calls,
            warm_valid
        ) = execute_workflow(
            True,
            cache_enabled=True
        )

        print_cache_status()

        warm_entries = len(
            SECURITY_SCAN_CACHE
        )

        print("\n" + "=" * 64)

        print("FUNCTIONAL EQUIVALENCE")

        print("=" * 64)

        checks = [
            compare_snapshots(
                reference,
                no_cache,
                "No cache vs baseline"
            ),
            compare_snapshots(
                reference,
                cold,
                "Cold cache vs baseline"
            ),
            compare_snapshots(
                reference,
                warm,
                "Warm cache vs baseline"
            ),
            compare_snapshots(
                cold,
                warm,
                "Cold cache vs warm cache"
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
            f"Batch without cache: "
            f"{no_cache_time:.4f} s"
        )

        print(
            f"Cold cache: "
            f"{cold_time:.4f} s"
        )

        print(
            f"Warm cache: "
            f"{warm_time:.4f} s"
        )

        print(
            f"Cold cache overhead: "
            f"{cold_time - no_cache_time:.4f} s"
        )

        print(
            f"Warm cache speedup: "
            f"{no_cache_time / warm_time:.3f}x"
        )

        reduction = (
            1 - warm_time / no_cache_time
        ) * 100

        print(
            f"Warm cache time reduction: "
            f"{reduction:.2f}%"
        )

        print(
            "Calls without cache:",
            sum(no_cache_calls.values())
        )

        print(
            "Calls with cold cache:",
            sum(cold_calls.values())
        )

        print(
            "Calls with warm cache:",
            sum(warm_calls.values())
        )

        expected_batch = {
            "individual_bandit": 0,
            "individual_semgrep": 0,
            "batch": 4
        }

        expected_warm = {
            "individual_bandit": 0,
            "individual_semgrep": 0,
            "batch": 0
        }

        call_pattern_valid = (
            no_cache_calls == expected_batch
            and cold_calls == expected_batch
            and warm_calls == expected_warm
        )

        cache_state_valid = (
            no_cache_empty
            and cold_entries == 4
            and warm_entries == 4
        )

        print(
            "Expected call pattern:",
            call_pattern_valid
        )

        print(
            "Expected cache state:",
            cache_state_valid
        )

        valid = all([
            no_cache_valid,
            cold_valid,
            warm_valid,
            all(checks),
            inputs_unchanged,
            call_pattern_valid,
            cache_state_valid
        ])

        print(
            "\nOverall validation:",
            "SUCCESS" if valid else "FAILED"
        )

        if not valid:

            raise SystemExit(1)

    finally:

        SECURITY_SCAN_CACHE.clear()


if __name__ == "__main__":
    main()