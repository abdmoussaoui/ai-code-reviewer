import json
import os
import subprocess
import sys

from pathlib import Path
from tempfile import TemporaryDirectory


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class BatchScanError(RuntimeError):
    pass


def prepare_targets(root, files):

    root = Path(root).resolve()

    if not root.is_dir():
        raise BatchScanError(
            "Invalid review directory."
        )

    targets = dict()

    for file in files:

        relative = Path(
            str(file).replace("\\", "/")
        )

        if relative.is_absolute():
            raise BatchScanError(
                "Expected a relative source path."
            )

        path = (root / relative).resolve()

        if not path.is_relative_to(root):
            raise BatchScanError(
                "Source path is outside the review directory."
            )

        if not path.is_file():
            raise BatchScanError(
                "Source file is unavailable."
            )

        if path.suffix != ".py":
            raise BatchScanError(
                "Expected a Python source file."
            )

        targets[path] = path.relative_to(
            root
        ).as_posix()

    return targets


def _run_json(
    command,
    timeout,
    accepted_codes
):

    try:

        with TemporaryDirectory() as directory:

            cwd = Path(directory).resolve()

            process = subprocess.run(
                command,
                cwd=str(cwd),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                shell=False
            )

            if process.returncode not in accepted_codes:

                raise BatchScanError(
                    "External security tool failed."
                )

            data = json.loads(process.stdout)

    except (
        OSError,
        subprocess.SubprocessError,
        ValueError
    ) as error:

        raise BatchScanError(
            f"Batch execution failed: "
            f"{type(error).__name__}"
        ) from None

    if not isinstance(data, dict):

        raise BatchScanError(
            "Invalid security report."
        )

    errors = data.get("errors")

    if not isinstance(errors, list):

        raise BatchScanError(
            "Missing tool error information."
        )

    if errors:

        raise BatchScanError(
            "The security tool reported scan errors."
        )

    return data, cwd


def resolve_report_path(path, cwd):

    path = Path(path)

    if not path.is_absolute():

        path = cwd / path

    return path.resolve()


def check_coverage(
    targets,
    scanned_paths,
    cwd
):

    scanned = {
        resolve_report_path(path, cwd)
        for path in scanned_paths
    }

    expected = set(targets)

    if not expected.issubset(scanned):

        raise BatchScanError(
            "One or more target files were not scanned."
        )


def get_target_name(
    filename,
    targets,
    cwd
):

    path = resolve_report_path(
        filename,
        cwd
    )

    if path not in targets:

        raise BatchScanError(
            "Unexpected file in security report."
        )

    return targets[path]


def scan_bandit_batch(root, files):

    targets = prepare_targets(
        root,
        files
    )

    if not targets:
        return dict()

    grouped = {
        name: []
        for name in targets.values()
    }

    command = [
        sys.executable,
        "-m",
        "bandit",
        "-f",
        "json",
        "-q",
        "--ignore-nosec"
    ]

    command.extend(
        str(path)
        for path in targets
    )

    data, cwd = _run_json(
        command,
        timeout=60,
        accepted_codes=(0, 1)
    )

    # Validate file coverage using Bandit metrics

    metrics = data.get("metrics")

    if not isinstance(metrics, dict):

        raise BatchScanError(
            "Missing Bandit coverage information."
        )

    scanned_paths = [
        path
        for path in metrics
        if path != "_totals"
    ]

    check_coverage(
        targets,
        scanned_paths,
        cwd
    )

    results = data.get("results")

    if not isinstance(results, list):

        raise BatchScanError(
            "Invalid Bandit results."
        )

    # Group individual findings by source file

    for item in results:

        file = get_target_name(
            item["filename"],
            targets,
            cwd
        )


        grouped[file].append({
            "rule_id": item["test_id"],
            "severity": item["issue_severity"].lower(),
            "confidence": item["issue_confidence"].lower(),
            "line": item["line_number"],
            "message": item["test_name"],
            "evidence": (
                f"Bandit detected {item['test_id']}: "
                f"{item['test_name']}"
            ),
            "recommendation": (
                "Review the security issue and "
                "use a safer implementation."
            )
        })
        # ___

    return grouped


def scan_semgrep_batch(root, files):

    targets = prepare_targets(
        root,
        files
    )

    if not targets:
        return dict()

    grouped = {
        name: []
        for name in targets.values()
    }

    executable_name = (
        "semgrep.exe"
        if os.name == "nt"
        else "semgrep"
    )

    executable = Path(
        sys.executable
    ).with_name(executable_name)

    config = (
        PROJECT_ROOT
        / "rules"
        / "security.yml"
    )

    if not config.is_file():

        raise BatchScanError(
            "Semgrep configuration is unavailable."
        )

    command = [
        str(executable),
        "scan",
        "--config",
        str(config),
        "--json",
        "--quiet",
        "--metrics=off",
        "--disable-version-check",
        "--disable-nosem",
        "--no-git-ignore",
        "--no-rewrite-rule-ids"
    ]

    command.extend(
        str(path)
        for path in targets
    )

    data, cwd = _run_json(
        command,
        timeout=120,
        accepted_codes=(0,)
    )

    # Validate the files effectively scanned

    paths = data.get("paths", dict())

    scanned_paths = paths.get("scanned")

    if not isinstance(scanned_paths, list):

        raise BatchScanError(
            "Missing Semgrep coverage information."
        )

    check_coverage(
        targets,
        scanned_paths,
        cwd
    )

    severity_mapping = {
        "ERROR": "high",
        "WARNING": "medium",
        "INFO": "low"
    }

    results = data.get("results")

    if not isinstance(results, list):

        raise BatchScanError(
            "Invalid Semgrep results."
        )

    for item in results:

        file = get_target_name(
            item["path"],
            targets,
            cwd
        )

        extra = item["extra"]

        severity = severity_mapping.get(
            extra["severity"]
        )

        if severity is None:

            raise BatchScanError(
                "Unknown Semgrep severity."
            )


        grouped[file].append({
            "rule_id": item["check_id"],
            "severity": severity,
            "line": item["start"]["line"],
            "message": extra["message"],
            "evidence": (
                f"Semgrep detected {item['check_id']}"
            ),
            "recommendation": (
                "Review the detected security risk "
                "and use a safer implementation."
            )
        })
        # __

    return grouped