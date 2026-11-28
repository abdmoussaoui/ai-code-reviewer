import json
import subprocess
import sys
from pathlib import Path


def analyze_with_ruff(file_path: str) -> list[dict]:

    path = Path(file_path).resolve()

    if not path.is_file():
        raise ValueError("Invalid file path")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--isolated",
            "--no-cache",
            "--no-fix",
            "--select", "F,E711,E722",
            "--output-format", "json",
            str(path)
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30
    )

    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)

    diagnostics = json.loads(result.stdout)

    return [
        {
            "rule_id": item["code"],
            "message": item["message"],
            "line": item["location"]["row"],
            "column": item["location"]["column"]
        }
        for item in diagnostics
    ]