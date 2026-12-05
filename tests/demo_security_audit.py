import json
import hashlib

from collections import Counter
from contextlib import ExitStack
from functools import wraps
from pathlib import Path
from threading import Lock
from time import perf_counter
from unittest.mock import patch

from src.tools import security_comparison

from src.orchestration.workflow import run_review

from tests.demo_profile import print_review_validation


PROJECT_ROOT = Path(__file__).resolve().parents[1]

BASE_PATH = PROJECT_ROOT / "examples" / "before"

HEAD_PATH = PROJECT_ROOT / "examples" / "after"

BASELINE_PATH = (
    PROJECT_ROOT
    / "reports"
    / "security_optimization_baseline.json"
)


def identify_source(path):

    source = Path(path).resolve()

    for version, root in [
        ("before", BASE_PATH),
        ("after", HEAD_PATH)
    ]:

        if source.is_relative_to(root):

            relative_path = source.relative_to(
                root
            ).as_posix()

            return version, relative_path

    return "unknown", "[outside demo directories]"


def audit_tool(function, tool_name, calls, lock):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if args:
            path = args[0]
        else:
            path = next(iter(kwargs.values()))

        version, file = identify_source(path)

        with lock:

            calls[
                (tool_name, version, file)
            ] += 1

        return function(*args, **kwargs)

    return wrapper


def build_functional_snapshot(state):

    snapshot = {}

    # Preserve complete structured findings

    for key in [
        "dependency_issues",
        "quality_issues",
        "security_issues"
    ]:

        snapshot[key] = [
            issue.model_dump(mode="json")
            for issue in state.get(key, [])
        ]

    # Preserve workflow decisions

    for key in [
        "changed_files",
        "completed_agents",
        "errors",
        "iteration_count",
        "verification_history",
        "verification_progress",
        "verification_requests",
        "review_required",
        "routing_status",
        "final_report"
    ]:

        snapshot[key] = state.get(key)

    return snapshot


def compute_input_fingerprints():

    fingerprints = {}

    directories = [
        BASE_PATH,
        HEAD_PATH,
        PROJECT_ROOT / "rules"
    ]

    allowed_suffixes = {
        ".py", ".json", ".yml", ".yaml"
    }

    for directory in directories:

        for path in sorted(directory.rglob("*")):

            if (
                path.is_file()
                and path.suffix in allowed_suffixes
            ):

                relative_path = path.relative_to(
                    PROJECT_ROOT
                ).as_posix()

                fingerprints[relative_path] = (
                    hashlib.sha256(
                        path.read_bytes()
                    ).hexdigest()
                )

    return fingerprints


def main():

    if BASELINE_PATH.exists():

        raise SystemExit(
            "Baseline already exists. "
            "Keep the original baseline "
            "for future comparisons."
        )

    calls = Counter()

    lock = Lock()

    tools = [
        (
            "Bandit",
            "analyze_with_bandit"
        ),
        (
            "Semgrep",
            "analyze_with_semgrep"
        )
    ]

    fingerprints_before = (
        compute_input_fingerprints()
    )

    print("=" * 64)
    print("SECURITY ANALYSIS AUDIT")
    print("=" * 64)

    with ExitStack() as stack:

        for tool_name, function_name in tools:

            original = getattr(
                security_comparison,
                function_name
            )

            wrapper = audit_tool(
                original,
                tool_name,
                calls,
                lock
            )

            stack.enter_context(
                patch.object(
                    security_comparison,
                    function_name,
                    wrapper
                )
            )

        start = perf_counter()

        result = run_review(
            str(BASE_PATH),
            str(HEAD_PATH),
            use_llm=False,
            execution_mode="feedback"
        )

        elapsed = perf_counter() - start

    print("\nCHANGED FILES")

    for file in result["changed_files"]:

        print("-", file)

    print("\nEXTERNAL TOOL CALLS")

    print(
        f"{'Tool':<12}"
        f"{'Version':<12}"
        f"{'File':<24}"
        f"{'Calls':>6}"
    )

    print("-" * 54)

    for (tool, version, file), count in sorted(
        calls.items()
    ):

        print(
            f"{tool:<12}"
            f"{version:<12}"
            f"{file:<24}"
            f"{count:>6}"
        )

    print("\nCALL SUMMARY")

    for tool_name, _ in tools:

        total = sum(
            count
            for (tool, _, _), count in calls.items()
            if tool == tool_name
        )

        print(
            f"{tool_name} calls: {total}"
        )

    print(
        "Total external calls:",
        sum(calls.values())
    )

    # Validate the current call pattern

    expected_calls = Counter()

    for file in result["changed_files"]:

        normalized_file = file.replace("\\", "/")

        for version, root in [
            ("before", BASE_PATH),
            ("after", HEAD_PATH)
        ]:

            if (root / normalized_file).is_file():

                for tool_name, _ in tools:

                    expected_calls[
                        (
                            tool_name,
                            version,
                            normalized_file
                        )
                    ] += 1

    call_pattern_valid = calls == expected_calls

    print(
        "Expected call pattern:",
        call_pattern_valid
    )

    # Validate the functional results

    functional_valid = print_review_validation(
        result
    )

    # Make sure inputs remained unchanged

    fingerprints_after = (
        compute_input_fingerprints()
    )

    inputs_unchanged = (
        fingerprints_before
        == fingerprints_after
    )

    print(
        "Inputs unchanged:",
        inputs_unchanged
    )

    print(
        f"\nWorkflow time: {elapsed:.4f} s"
    )

    valid = (
        call_pattern_valid
        and functional_valid
        and inputs_unchanged
    )

    if not valid:

        raise SystemExit(
            "Audit validation failed. "
            "Baseline was not saved."
        )

    baseline = {

        "execution_mode": "feedback",

        "use_llm": False,

        "workflow_time_seconds": elapsed,

        "input_fingerprints":
            fingerprints_before,

        "external_calls": [
            {
                "tool": tool,
                "version": version,
                "file": file,
                "calls": count
            }
            for (tool, version, file), count
            in sorted(calls.items())
        ],

        "functional_result":
            build_functional_snapshot(result)
    }

    BASELINE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with BASELINE_PATH.open(
        "x",
        encoding="utf-8"
    ) as stream:

        json.dump(
            baseline,
            stream,
            indent=2,
            ensure_ascii=False
        )

    print(
        "\nBaseline saved:",
        BASELINE_PATH.relative_to(PROJECT_ROOT)
    )

    print("Overall audit: SUCCESS")


if __name__ == "__main__":
    main()