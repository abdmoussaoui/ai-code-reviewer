import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import sys


def analyze_with_semgrep(file_path: str) -> list[dict]:

    path = Path(file_path).resolve()

    config = (
        Path(__file__).resolve().parents[2]
        / "rules"
        / "security.yml"
    )

    if not path.is_file():
        raise ValueError("Invalid file path")

    if not config.is_file():
        raise ValueError("Missing Semgrep configuration")

    executable = (
        Path(sys.executable).parent / "semgrep.exe"
        if sys.platform == "win32"
        else Path(sys.executable).parent / "semgrep"
    )

    with TemporaryDirectory() as workdir:

        result = subprocess.run(
            [
                str(executable),
                "scan",
                "--config", str(config),
                "--json",
                "--quiet",
                "--metrics=off",
                "--disable-version-check",
                "--disable-nosem",
                "--no-git-ignore",
                "--no-rewrite-rule-ids",
                str(path)
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=workdir,
            timeout=120
        )

    if result.returncode not in (0, 1):
        raise RuntimeError("Semgrep execution failed")

    data = json.loads(result.stdout)

    if data.get("errors"):
        raise RuntimeError("Semgrep analysis failed")

    severity_mapping = {
        "ERROR": "high",
        "WARNING": "medium",
        "INFO": "low"
    }

    issues = []

    for item in data["results"]:

        issues.append({
            "rule_id": item["check_id"],
            "severity": severity_mapping.get(
                item["extra"]["severity"],
                "medium"
            ),
            "line": item["start"]["line"],
            "message": item["extra"]["message"],
            "evidence": (
                f"Semgrep detected {item['check_id']}"
            ),
            "recommendation": (
                "Review the detected security risk "
                "and use a safer implementation."
            )
        })

    return issues