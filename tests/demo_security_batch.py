import json

from collections import Counter
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from src.tools.bandit_tools import (
    analyze_with_bandit
)

from src.tools.semgrep_tools import (
    analyze_with_semgrep
)

from src.tools import security_batch_tools

from tests.demo_security_audit import (
    compute_input_fingerprints
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

BASELINE_PATH = (
    PROJECT_ROOT
    / "reports"
    / "security_optimization_baseline.json"
)


def finding_signature(issue, tool):

    signature = (
        issue["rule_id"],
        issue["severity"],
        issue["line"]
    )

    if tool == "Bandit":

        signature += (
            issue["confidence"],
        )

    return signature


def normalize_results(results, tool):

    return {
        file: Counter(
            finding_signature(issue, tool)
            for issue in issues
        )
        for file, issues in results.items()
    }


def compare_results(
    individual_results,
    batch_results,
    tool
):

    individual = normalize_results(
        individual_results,
        tool
    )

    batch = normalize_results(
        batch_results,
        tool
    )

    return individual == batch


def main():

    baseline = json.loads(
        BASELINE_PATH.read_text(
            encoding="utf-8"
        )
    )

    fingerprints_before = (
        compute_input_fingerprints()
    )

    if fingerprints_before != baseline[
        "input_fingerprints"
    ]:

        raise SystemExit(
            "Baseline inputs have changed."
        )

    changed_files = baseline[
        "functional_result"
    ]["changed_files"]

    print("=" * 64)
    print("SECURITY BATCH PROCESSING COMPARISON")
    print("=" * 64)

    tools = [
        (
            "Bandit",
            analyze_with_bandit,
            security_batch_tools.scan_bandit_batch
        ),
        (
            "Semgrep",
            analyze_with_semgrep,
            security_batch_tools.scan_semgrep_batch
        )
    ]

    individual_total = 0.0

    batch_total = 0.0

    individual_calls = 0

    batch_calls = 0

    all_equivalent = True

    for version in ["before", "after"]:

        root = (
            PROJECT_ROOT
            / "examples"
            / version
        )

        files = [
            file.replace("\\", "/")
            for file in changed_files
            if (root / file).is_file()
        ]

        print("\n" + "=" * 64)

        print("VERSION:", version.upper())

        print("Files:", files)

        for (
            tool,
            individual_scanner,
            batch_scanner
        ) in tools:

            print("\nTOOL:", tool)

            # 1. Individual analysis

            start = perf_counter()

            individual_results = dict()

            for file in files:

                individual_results[file] = (
                    individual_scanner(
                        str(root / file)
                    )
                )

                individual_calls += 1

            individual_time = (
                perf_counter() - start
            )

            # 2. Batch analysis

            with patch.object(
                security_batch_tools,
                "_run_json",
                wraps=security_batch_tools._run_json
            ) as tracked_run:

                start = perf_counter()

                batch_results = batch_scanner(
                    root,
                    files
                )

                batch_time = (
                    perf_counter() - start
                )

                batch_calls += tracked_run.call_count

            # 3. Functional comparison

            equivalent = compare_results(
                individual_results,
                batch_results,
                tool
            )

            all_equivalent = (
                all_equivalent and equivalent
            )

            individual_total += individual_time

            batch_total += batch_time

            print(
                "Individual calls:",
                len(files)
            )

            print(
                "Batch calls:",
                tracked_run.call_count
            )

            print(
                f"Individual time: "
                f"{individual_time:.4f} s"
            )

            print(
                f"Batch time: "
                f"{batch_time:.4f} s"
            )

            print("\nFindings per file:")

            for file in files:

                print(
                    f"  {file}: "
                    f"individual="
                    f"{len(individual_results[file])}, "
                    f"batch="
                    f"{len(batch_results[file])}"
                )

            print(
                "Equivalent findings:",
                equivalent
            )

    print("\n" + "=" * 64)
    print("BATCH PROCESSING SUMMARY")
    print("=" * 64)

    print(
        "Total individual calls:",
        individual_calls
    )

    print(
        "Total batch calls:",
        batch_calls
    )

    print(
        f"Total individual time: "
        f"{individual_total:.4f} s"
    )

    print(
        f"Total batch time: "
        f"{batch_total:.4f} s"
    )

    if batch_total > 0:

        print(
            f"Speedup: "
            f"{individual_total / batch_total:.3f}x"
        )

    if individual_total > 0:

        reduction = (
            1 - batch_total / individual_total
        ) * 100

        print(
            f"Time reduction: "
            f"{reduction:.2f}%"
        )

    inputs_unchanged = (
        fingerprints_before
        == compute_input_fingerprints()
    )

    print(
        "\nAll findings equivalent:",
        all_equivalent
    )

    print(
        "Inputs unchanged:",
        inputs_unchanged
    )

    valid = (
        all_equivalent
        and inputs_unchanged
        and individual_calls == 12
        and batch_calls == 4
    )

    print(
        "Overall validation:",
        "SUCCESS" if valid else "FAILED"
    )

    if not valid:

        raise SystemExit(1)


if __name__ == "__main__":
    main()