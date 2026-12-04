from src.tools.semgrep_tools import analyze_with_semgrep


def test_semgrep_before():

    result = analyze_with_semgrep(
        "examples/before/security.py"
    )

    assert result == []


def test_semgrep_after():

    result = analyze_with_semgrep(
        "examples/after/security.py"
    )

    assert len(result) == 1

    assert result[0]["rule_id"] == (
        "semgrep-unsafe-eval"
    )

    assert result[0]["line"] == 6
    assert result[0]["severity"] == "high"


def test_semgrep_system_call(tmp_path):

    file = tmp_path / "unsafe.py"

    file.write_text(
        "import os\n"
        "def run(command):\n"
        "    os.system(command)\n",
        encoding="utf-8"
    )

    result = analyze_with_semgrep(str(file))

    assert len(result) == 1

    assert result[0]["rule_id"] == (
        "semgrep-unsafe-system"
    )

    assert result[0]["line"] == 3