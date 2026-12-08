import pytest

from unittest.mock import patch

from src.tools.security_batch_tools import (
    BatchScanError,
    prepare_targets,
    scan_bandit_batch,
    scan_semgrep_batch
)


def create_files(tmp_path):

    files = [
        "orders.py",
        "security.py"
    ]

    for file in files:

        (tmp_path / file).write_text(
            "x = 1\n",
            encoding="utf-8"
        )

    return files


@pytest.mark.parametrize(
    "scanner",
    [
        scan_bandit_batch,
        scan_semgrep_batch
    ]
)
def test_empty_batch(
    tmp_path,
    scanner
):

    with patch(
        "src.tools.security_batch_tools._run_json"
    ) as mock_run:

        result = scanner(
            tmp_path,
            []
        )

        assert result == dict()

        mock_run.assert_not_called()


def test_bandit_batch_grouping(tmp_path):

    files = create_files(tmp_path)

    orders = str(
        tmp_path / "orders.py"
    )

    security = str(
        tmp_path / "security.py"
    )

    report = {
        "errors": [],
        "metrics": {
            orders: dict(),
            security: dict(),
            "_totals": dict()
        },
        "results": [
            {
                "filename": security,
                "test_id": "B307",
                "issue_severity": "MEDIUM",
                "issue_confidence": "HIGH",
                "line_number": 6,
                "test_name": "blacklist"
            }
        ]
    }

    with patch(
        "src.tools.security_batch_tools._run_json",
        return_value=(report, tmp_path)
    ) as mock_run:

        result = scan_bandit_batch(
            tmp_path,
            files
        )

    assert result["orders.py"] == []

    assert len(result["security.py"]) == 1

    issue = result["security.py"][0]

    assert issue["rule_id"] == "B307"

    assert issue["severity"] == "medium"

    assert issue["confidence"] == "high"

    assert issue["line"] == 6

    mock_run.assert_called_once()

    command = mock_run.call_args.args[0]

    assert orders in command

    assert security in command


def test_semgrep_batch_grouping(tmp_path):

    files = create_files(tmp_path)

    orders = str(
        tmp_path / "orders.py"
    )

    security = str(
        tmp_path / "security.py"
    )

    report = {
        "errors": [],
        "paths": {
            "scanned": [
                orders,
                security
            ]
        },
        "results": [
            {
                "path": security,
                "check_id": "semgrep-unsafe-eval",
                "start": {
                    "line": 6
                },
                "extra": {
                    "severity": "ERROR",
                    "message": "Potentially unsafe eval"
                }
            }
        ]
    }

    with patch(
        "src.tools.security_batch_tools._run_json",
        return_value=(report, tmp_path)
    ) as mock_run:

        result = scan_semgrep_batch(
            tmp_path,
            files
        )

    assert result["orders.py"] == []

    assert len(result["security.py"]) == 1

    issue = result["security.py"][0]

    assert issue["rule_id"] == (
        "semgrep-unsafe-eval"
    )

    assert issue["severity"] == "high"

    assert issue["line"] == 6

    mock_run.assert_called_once()

    command = mock_run.call_args.args[0]

    assert orders in command

    assert security in command


def test_incomplete_scan(tmp_path):

    files = create_files(tmp_path)

    report = {
        "errors": [],
        "paths": {
            "scanned": [
                str(tmp_path / "orders.py")
            ]
        },
        "results": []
    }

    with patch(
        "src.tools.security_batch_tools._run_json",
        return_value=(report, tmp_path)
    ):

        with pytest.raises(
            BatchScanError,
            match="were not scanned"
        ):

            scan_semgrep_batch(
                tmp_path,
                files
            )


def test_external_path_rejected(tmp_path):

    root = tmp_path / "review"

    root.mkdir()

    outside = tmp_path / "outside.py"

    outside.write_text(
        "x = 1\n",
        encoding="utf-8"
    )

    with pytest.raises(
        BatchScanError,
        match="outside"
    ):

        prepare_targets(
            root,
            ["../outside.py"]
        )


def test_unexpected_report_file(tmp_path):

    files = create_files(tmp_path)

    report = {
        "errors": [],
        "metrics": {
            str(tmp_path / "orders.py"): dict(),
            str(tmp_path / "security.py"): dict(),
            "_totals": dict()
        },
        "results": [
            {
                "filename": str(
                    tmp_path / "unknown.py"
                )
            }
        ]
    }

    with patch(
        "src.tools.security_batch_tools._run_json",
        return_value=(report, tmp_path)
    ):

        with pytest.raises(
            BatchScanError,
            match="Unexpected file"
        ):

            scan_bandit_batch(
                tmp_path,
                files
            )


def test_same_filename_different_directories(
    tmp_path
):

    for directory in ["module_a", "module_b"]:

        folder = tmp_path / directory

        folder.mkdir()

        (folder / "security.py").write_text(
            "x = 1\n",
            encoding="utf-8"
        )

    targets = prepare_targets(
        tmp_path,
        [
            "module_a/security.py",
            "module_b/security.py"
        ]
    )

    assert len(targets) == 2

    assert set(targets.values()) == {
        "module_a/security.py",
        "module_b/security.py"
    }