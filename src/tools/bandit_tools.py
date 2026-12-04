import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def analyze_with_bandit(file_path: str) -> list[dict]:

    path = Path(file_path).resolve()

    if not path.is_file():
        raise ValueError("Invalid file path")

    with TemporaryDirectory() as workdir:

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bandit",
                "-f", "json",
                "-q",
                "--ignore-nosec",
                str(path)
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=workdir,
            timeout=60
        )

    if result.returncode not in (0, 1):
        raise RuntimeError("Bandit execution failed")

    data = json.loads(result.stdout)

    if data.get("errors"):
        raise RuntimeError("Bandit could not analyze the file")

    issues = []

    for item in data["results"]:

        issues.append({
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
                "Review the security issue and use "
                "a safer implementation."
            )
        })

    return issues