import argparse
import hashlib
import json
import os
import platform
import random
import statistics

from datetime import datetime, timezone
from importlib import metadata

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


# Configuration:
# batch, cache, parallel

MODES = dict(
    S1=(False, False, False),
    S2=(True, False, False),
    S3=(True, True, False),
    S4=(True, True, False),
    S5=(True, False, True),
    S6=(True, True, True),
    S7=(True, True, True)
)


LABELS = dict(
    S1="Individual",
    S2="Batch",
    S3="Cold Cache",
    S4="Warm Cache",
    S5="Batch Parallel",
    S6="Combined Cold",
    S7="Combined Warm"
)


# Cold and warm experiments must stay together.

BLOCKS = (
    ("S1",),
    ("S2",),
    ("S3", "S4"),
    ("S5",),
    ("S6", "S7")
)


def build_schedule(rounds, seed):

    if rounds < 1:

        raise ValueError(
            "At least one round is required."
        )

    rng = random.Random(seed)

    schedule = []

    for _ in range(rounds):

        blocks = list(BLOCKS)

        rng.shuffle(blocks)

        schedule.append(blocks)

    return schedule


def expected_calls(mode):

    if mode == "S1":

        return dict(
            individual_bandit=6,
            individual_semgrep=6,
            batch=0
        )

    if mode in ("S4", "S7"):

        return dict(
            individual_bandit=0,
            individual_semgrep=0,
            batch=0
        )

    return dict(
        individual_bandit=0,
        individual_semgrep=0,
        batch=4
    )


def expected_cache_entries(mode):

    if mode in ("S3", "S4", "S6", "S7"):

        return 4

    return 0


def collect_environment():

    versions = dict()

    for package in [
        "langgraph",
        "pydantic",
        "bandit",
        "semgrep",
        "ruff"
    ]:

        try:

            versions[package] = metadata.version(
                package
            )

        except metadata.PackageNotFoundError:

            versions[package] = "unavailable"

    return dict(
        python=platform.python_version(),
        operating_system=platform.system(),
        os_release=platform.release(),
        architecture=platform.machine(),
        logical_cpu_count=os.cpu_count(),
        packages=versions
    )


def summarize(records):

    summary = dict()

    for mode in MODES:

        selected = [
            record
            for record in records
            if record["mode"] == mode
        ]

        if not selected:

            continue

        times = [
            record["time_seconds"]
            for record in selected
        ]

        calls = [
            record["total_calls"]
            for record in selected
        ]

        summary[mode] = dict(
            label=LABELS[mode],
            runs=len(times),
            mean_seconds=statistics.mean(times),
            median_seconds=statistics.median(times),
            min_seconds=min(times),
            max_seconds=max(times),
            stdev_seconds=(
                statistics.stdev(times)
                if len(times) > 1
                else None
            ),
            median_calls=statistics.median(calls)
        )

    if "S1" in summary:

        reference = summary["S1"][
            "median_seconds"
        ]

        for values in summary.values():

            median = values["median_seconds"]

            values["speedup_vs_s1"] = (
                reference / median
            )

            values["reduction_vs_s1_percent"] = (
                1 - median / reference
            ) * 100

    return summary


def validate_measurement(
    mode,
    snapshot,
    reference,
    calls,
    review_valid,
    cache_entries,
    inputs_unchanged
):

    return dict(
        review_valid=bool(review_valid),
        functional_equivalence=(
            snapshot == reference
        ),
        call_pattern_valid=(
            calls == expected_calls(mode)
        ),
        cache_state_valid=(
            cache_entries
            == expected_cache_entries(mode)
        ),
        inputs_unchanged=inputs_unchanged
    )


def print_summary(summary):

    print("\n" + "=" * 100)

    print("FINAL BENCHMARK SUMMARY")

    print("=" * 100)

    header = (
        f"{'Mode':<6}"
        f"{'Mean(s)':>12}"
        f"{'Median(s)':>12}"
        f"{'Min(s)':>12}"
        f"{'Max(s)':>12}"
        f"{'Std(s)':>12}"
        f"{'Calls':>8}"
        f"{'Speedup':>12}"
    )

    print(header)

    print("-" * 100)

    for mode, values in summary.items():

        stdev = values["stdev_seconds"]

        std_text = (
            f"{stdev:.4f}"
            if stdev is not None
            else "N/A"
        )

        print(
            f"{mode:<6}"
            f"{values['mean_seconds']:>12.4f}"
            f"{values['median_seconds']:>12.4f}"
            f"{values['min_seconds']:>12.4f}"
            f"{values['max_seconds']:>12.4f}"
            f"{std_text:>12}"
            f"{values['median_calls']:>8.0f}"
            f"{values['speedup_vs_s1']:>11.3f}x"
        )


def compare_modes(summary, first, second, label):

    reference = summary[first]["median_seconds"]

    optimized = summary[second]["median_seconds"]

    speedup = reference / optimized

    reduction = (
        1 - optimized / reference
    ) * 100

    print(f"\n{label}")

    print(f"Comparison: {first} -> {second}")

    print(f"Reference: {reference:.4f} s")

    print(f"Optimized: {optimized:.4f} s")

    print(f"Speedup: {speedup:.3f}x")

    print(f"Time reduction: {reduction:.2f}%")

    return dict(
        reference=first,
        optimized=second,
        speedup=speedup,
        reduction_percent=reduction
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--runs",
        type=int,
        default=3
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    if args.runs < 1:

        parser.error(
            "--runs must be positive"
        )

    baseline_bytes = BASELINE_PATH.read_bytes()

    baseline = json.loads(
        baseline_bytes
    )

    baseline_hash = hashlib.sha256(
        baseline_bytes
    ).hexdigest()

    reference = baseline["functional_result"]

    fingerprints = compute_input_fingerprints()

    if fingerprints != baseline["input_fingerprints"]:

        raise SystemExit(
            "Baseline inputs have changed."
        )

    schedule = build_schedule(
        args.runs,
        args.seed
    )

    environment = collect_environment()

    records = []

    print("=" * 64)

    print("FINAL SECURITY OPTIMIZATION BENCHMARK")

    print("=" * 64)

    print("Rounds:", args.runs)

    print("Configurations:", len(MODES))

    print("Total executions:", args.runs * len(MODES))

    print("Random seed:", args.seed)

    print("Environment:", environment)

    SECURITY_SCAN_CACHE.clear()

    try:

        for round_number, blocks in enumerate(
            schedule,
            start=1
        ):

            print("\n" + "=" * 64)

            print(f"ROUND {round_number}/{args.runs}")

            print("Execution order:", blocks)

            print("=" * 64)

            for block in blocks:

                # Independent experimental block

                SECURITY_SCAN_CACHE.clear()

                for mode in block:

                    batch, cache, parallel = MODES[mode]

                    if (
                        compute_input_fingerprints()
                        != fingerprints
                    ):

                        raise SystemExit(
                            "Inputs changed before execution."
                        )

                    print("\n" + "-" * 64)

                    print(
                        f"ROUND {round_number} - "
                        f"{mode}: {LABELS[mode]}"
                    )

                    print("-" * 64)

                    (
                        snapshot,
                        elapsed,
                        calls,
                        review_valid
                    ) = execute_workflow(
                        batch,
                        cache_enabled=cache,
                        parallel_enabled=parallel
                    )

                    inputs_unchanged = (
                        compute_input_fingerprints()
                        == fingerprints
                    )

                    entries = len(
                        SECURITY_SCAN_CACHE
                    )

                    checks = validate_measurement(
                        mode,
                        snapshot,
                        reference,
                        calls,
                        review_valid,
                        entries,
                        inputs_unchanged
                    )

                    compare_snapshots(
                        reference,
                        snapshot,
                        "Functional equivalence"
                    )

                    valid = all(checks.values())

                    print("Cache entries:", entries)

                    print("Checks:", checks)

                    print(
                        "Experiment validation:",
                        "SUCCESS" if valid else "FAILED"
                    )

                    records.append(
                        dict(
                            round=round_number,
                            execution_order=len(records) + 1,
                            mode=mode,
                            label=LABELS[mode],
                            time_seconds=elapsed,
                            calls=calls,
                            total_calls=sum(calls.values()),
                            cache_entries=entries,
                            cache_bytes=(
                                SECURITY_SCAN_CACHE.size_bytes
                            ),
                            checks=checks,
                            valid=valid
                        )
                    )

                    if not valid:

                        raise SystemExit(
                            f"Benchmark failed in {mode}."
                        )

        summary = summarize(records)

        print_summary(summary)

        print("\n" + "=" * 64)

        print("OPTIMIZATION CONTRIBUTIONS")

        print("=" * 64)

        comparisons = [
            compare_modes(
                summary,
                "S1",
                "S2",
                "Batch Processing"
            ),
            compare_modes(
                summary,
                "S2",
                "S3",
                "Cold Cache Comparison"
            ),
            compare_modes(
                summary,
                "S3",
                "S4",
                "Warm Cache Effect"
            ),
            compare_modes(
                summary,
                "S2",
                "S5",
                "Tools Concurrency"
            ),
            compare_modes(
                summary,
                "S3",
                "S6",
                "Concurrency with Cold Cache"
            ),
            compare_modes(
                summary,
                "S6",
                "S7",
                "Combined Warm Cache Effect"
            ),
            compare_modes(
                summary,
                "S1",
                "S7",
                "Total Combined Optimization"
            )
        ]

        inputs_unchanged = (
            compute_input_fingerprints()
            == fingerprints
        )

        baseline_unchanged = (
            hashlib.sha256(
                BASELINE_PATH.read_bytes()
            ).hexdigest()
            == baseline_hash
        )

        valid = (
            len(records) == args.runs * len(MODES)
            and all(
                record["valid"]
                for record in records
            )
            and inputs_unchanged
            and baseline_unchanged
        )

        timestamp = datetime.now(
            timezone.utc
        )

        report = dict(
            created_at=timestamp.isoformat(),
            rounds=args.runs,
            random_seed=args.seed,
            environment=environment,
            execution_mode="feedback",
            use_llm=False,
            schedule=schedule,
            baseline_sha256=baseline_hash,
            records=records,
            summary=summary,
            comparisons=comparisons,
            inputs_unchanged=inputs_unchanged,
            baseline_unchanged=baseline_unchanged,
            valid=valid
        )

        filename = (
            "optimization_benchmark_"
            + timestamp.strftime(
                "%Y%m%d_%H%M%S_%f"
            )
            + ".json"
        )

        output = BASELINE_PATH.parent / filename

        with output.open(
            "x",
            encoding="utf-8"
        ) as file:

            json.dump(
                report,
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False
            )

        print("\n" + "=" * 64)

        print("FINAL VALIDATION")

        print("=" * 64)

        print(
            "Validated executions:",
            sum(
                record["valid"]
                for record in records
            ),
            "/",
            args.runs * len(MODES)
        )

        print("Inputs unchanged:", inputs_unchanged)

        print("Baseline unchanged:", baseline_unchanged)

        print("Report saved:", output)

        print(
            "Overall validation:",
            "SUCCESS" if valid else "FAILED"
        )

        if not valid:

            raise SystemExit(1)

    finally:

        SECURITY_SCAN_CACHE.clear()


if __name__ == "__main__":

    main()