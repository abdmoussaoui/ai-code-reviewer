
import json

from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.orchestration.workflow import run_review

from tests.demo_security_audit import (
    build_functional_snapshot,
    compute_input_fingerprints
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

BASE_PATH = PROJECT_ROOT / "examples" / "before"

HEAD_PATH = PROJECT_ROOT / "examples" / "after"

BASELINE_PATH = (
    PROJECT_ROOT
    / "reports"
    / "security_optimization_baseline.json"
)


MODES = (
    "sequential",
    "parallel",
    "conditional",
    "verification",
    "feedback"
)


EXPECTED_RULES = Counter([
    "ARCH001",
    "DEP001",
    "SEC001",
    "QUAL001",
    "QUAL002",
    "F401"
])


EXPECTED_SEVERITIES = Counter(
    high=3,
    medium=2,
    low=1
)


def collect_issues(result):

    issues = []

    for key in (
        "dependency_issues",
        "quality_issues",
        "security_issues"
    ):

        issues.extend(
            result.get(key, [])
        )

    return issues


def execute_review(base, head, mode):

    start = perf_counter()

    result = run_review(
        base_path=str(base),
        head_path=str(head),
        use_llm=False,
        execution_mode=mode,
        security_batch=True,
        security_cache=False,
        security_parallel=False
    )

    elapsed = perf_counter() - start

    return result, elapsed


def validate_common(result):

    report = result.get("final_report")

    checks = dict(
        no_errors=not result.get("errors"),
        valid_report=(
            isinstance(report, str)
            and bool(report.strip())
        ),
        local_synthesis=(
            isinstance(report, str)
            and "LOCAL_ONLY" in report
        )
    )

    return checks


def validate_regression(result, mode):

    issues = collect_issues(result)

    rules = Counter(
        issue.rule_id
        for issue in issues
    )

    severities = Counter(
        issue.severity
        for issue in issues
    )

    confidence = Counter(
        issue.confidence
        for issue in issues
    )

    checks = validate_common(result)

    checks.update(
        correct_issue_count=len(issues) == 6,
        correct_rules=rules == EXPECTED_RULES,
        correct_severities=(
            severities == EXPECTED_SEVERITIES
        ),
        correct_changed_files=(
            set(result.get("changed_files", []))
            == {"orders.py", "prices.py", "security.py"}
        ),
        human_review_required=(
            result.get("review_required") is True
        )
    )

    if mode in (
        "sequential",
        "parallel",
        "conditional"
    ):

        checks["correct_confidence"] = (
            confidence
            == Counter(confirmed=5, probable=1)
        )

        checks["verification_requested"] = (
            len(result.get(
                "verification_requests", []
            )) == 1
        )

    if mode == "conditional":

        checks["correct_routing"] = (
            result.get("routing_status")
            == "verification_pending"
        )

    if mode in ("verification", "feedback"):

        checks["all_findings_confirmed"] = (
            confidence == Counter(confirmed=6)
        )

        checks["no_remaining_requests"] = (
            not result.get("verification_requests")
        )

    if mode == "feedback":

        checks["correct_routing"] = (
            result.get("routing_status")
            == "no_verification_needed"
        )

        checks["one_verification_cycle"] = (
            result.get("iteration_count") == 1
        )

        checks["verification_history_valid"] = (
            len(result.get(
                "verification_history", []
            )) == 1
        )

    return checks


def validate_clean(result, expected_files):

    issues = collect_issues(result)

    checks = validate_common(result)

    checks.update(
        no_findings=len(issues) == 0,
        correct_changed_files=(
            set(result.get("changed_files", []))
            == set(expected_files)
        ),
        no_verification_requests=(
            not result.get("verification_requests")
        ),
        no_verification_cycles=(
            result.get("iteration_count", 0) == 0
        ),
        no_human_review_required=(
            result.get("review_required") is False
        ),
        correct_routing=(
            result.get("routing_status")
            == "no_verification_needed"
        )
    )

    return checks


def print_experiment(
    experiment_id,
    description,
    result,
    elapsed,
    checks
):

    issues = collect_issues(result)

    print("\n" + "=" * 65)

    print(experiment_id, "-", description)

    print("=" * 65)

    print("Total issues:", len(issues))

    print("Changed files:", result.get("changed_files"))

    print("Confidence:", dict(Counter(
        issue.confidence
        for issue in issues
    )))

    print("Routing status:", result.get("routing_status"))

    print("Verification cycles:", result.get(
        "iteration_count", 0
    ))

    print("Review required:", result.get("review_required"))

    print("Errors:", result.get("errors"))

    print(f"Execution time: {elapsed:.4f} s")

    print("\nVALIDATION CHECKS")

    for name, valid in checks.items():

        status = "PASS" if valid else "FAIL"

        print(f"{name}: {status}")

    success = all(checks.values())

    print(
        "\nExperiment:",
        "SUCCESS" if success else "FAILED"
    )

    return success


def run_regression_experiments(reference):

    outcomes = []

    for index, mode in enumerate(MODES, start=1):

        result, elapsed = execute_review(
            BASE_PATH,
            HEAD_PATH,
            mode
        )

        checks = validate_regression(
            result,
            mode
        )

        if mode == "feedback":

            checks["baseline_equivalence"] = (
                build_functional_snapshot(result)
                == reference
            )

        success = print_experiment(
            f"E{index:02d}",
            f"Regression scenario - {mode}",
            result,
            elapsed,
            checks
        )

        outcomes.append(success)

    return outcomes


def run_clean_experiment(
    experiment_id,
    description,
    modified
):

    with TemporaryDirectory(
        prefix="ai-review-validation-"
    ) as directory:

        root = Path(directory)

        base = root / "before"

        head = root / "after"

        base.mkdir()

        head.mkdir()

        original_code = (
            "def calculate(value):\n"
            "    return value * 2\n"
        )

        modified_code = (
            "def calculate(value):\n"
            "    return value * 3\n"
        )

        base_file = base / "calculator.py"

        head_file = head / "calculator.py"

        base_file.write_text(
            original_code,
            encoding="utf-8"
        )

        head_file.write_text(
            modified_code if modified else original_code,
            encoding="utf-8"
        )

        base_before = base_file.read_bytes()

        head_before = head_file.read_bytes()

        result, elapsed = execute_review(
            base,
            head,
            "feedback"
        )

        expected_files = (
            ["calculator.py"]
            if modified
            else []
        )

        checks = validate_clean(
            result,
            expected_files
        )

        checks["inputs_unchanged"] = (
            base_file.read_bytes() == base_before
            and head_file.read_bytes() == head_before
        )

        return print_experiment(
            experiment_id,
            description,
            result,
            elapsed,
            checks
        )


def main():

    print("=" * 65)

    print("GLOBAL END-TO-END VALIDATION")

    print("=" * 65)

    if not BASELINE_PATH.is_file():

        print("Error: reference baseline not found.")

        return 1

    baseline_bytes = BASELINE_PATH.read_bytes()

    baseline = json.loads(
        baseline_bytes.decode("utf-8")
    )

    reference = baseline["functional_result"]

    fingerprints_before = compute_input_fingerprints()

    outcomes = run_regression_experiments(reference)

    outcomes.append(
        run_clean_experiment(
            "E06",
            "Clean modification",
            modified=True
        )
    )

    outcomes.append(
        run_clean_experiment(
            "E07",
            "No modification",
            modified=False
        )
    )

    inputs_unchanged = (
        fingerprints_before
        == compute_input_fingerprints()
    )

    baseline_unchanged = (
        BASELINE_PATH.read_bytes()
        == baseline_bytes
    )

    success = (
        len(outcomes) == 7
        and all(outcomes)
        and inputs_unchanged
        and baseline_unchanged
    )

    print("\n" + "=" * 65)

    print("FINAL GLOBAL VALIDATION")

    print("=" * 65)

    print(
        f"Validated experiments: "
        f"{sum(outcomes)} / {len(outcomes)}"
    )

    print("Reference inputs unchanged:", inputs_unchanged)

    print("Baseline unchanged:", baseline_unchanged)

    print(
        "Overall validation:",
        "SUCCESS" if success else "FAILED"
    )

    return 0 if success else 1


if __name__ == "__main__":

    raise SystemExit(main())
