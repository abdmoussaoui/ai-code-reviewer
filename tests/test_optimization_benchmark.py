import pytest

from tests.demo_optimization_benchmark import (
    MODES,
    build_schedule,
    expected_calls,
    summarize,
    validate_measurement
)


def test_schedule_is_reproducible():

    first = build_schedule(
        rounds=3,
        seed=42
    )

    second = build_schedule(
        rounds=3,
        seed=42
    )

    assert first == second

    assert len(first) == 3


def test_schedule_contains_all_modes():

    schedule = build_schedule(
        rounds=3,
        seed=42
    )

    for blocks in schedule:

        modes = [
            mode
            for block in blocks
            for mode in block
        ]

        assert sorted(modes) == sorted(MODES)

        assert ("S3", "S4") in blocks

        assert ("S6", "S7") in blocks


def test_summary_statistics():

    records = []

    for mode, times, calls in [
        ("S1", [10, 20, 30], 12),
        ("S2", [4, 5, 6], 4)
    ]:

        for elapsed in times:

            records.append(
                dict(
                    mode=mode,
                    time_seconds=elapsed,
                    total_calls=calls
                )
            )

    result = summarize(records)

    assert result["S1"]["median_seconds"] == 20

    assert result["S1"]["mean_seconds"] == 20

    assert result["S1"]["stdev_seconds"] == 10

    assert result["S2"]["median_seconds"] == 5

    assert result["S2"]["speedup_vs_s1"] == 4

    assert result["S2"][
        "reduction_vs_s1_percent"
    ] == pytest.approx(75)

    assert result["S2"]["median_calls"] == 4


def test_measurement_validation():

    reference = dict(
        final_report="Expected report"
    )

    checks = validate_measurement(
        mode="S4",
        snapshot=reference.copy(),
        reference=reference,
        calls=expected_calls("S4"),
        review_valid=True,
        cache_entries=4,
        inputs_unchanged=True
    )

    assert all(checks.values())

    invalid_checks = validate_measurement(
        mode="S4",
        snapshot=dict(
            final_report="Different report"
        ),
        reference=reference,
        calls=expected_calls("S2"),
        review_valid=True,
        cache_entries=0,
        inputs_unchanged=False
    )

    assert not invalid_checks[
        "functional_equivalence"
    ]

    assert not invalid_checks[
        "call_pattern_valid"
    ]

    assert not invalid_checks[
        "cache_state_valid"
    ]

    assert not invalid_checks[
        "inputs_unchanged"
    ]