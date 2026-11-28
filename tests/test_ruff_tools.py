from src.tools.ruff_tools import analyze_with_ruff


def test_ruff_before():
    result = analyze_with_ruff(
        "examples/before/prices.py"
    )

    assert result == []


def test_ruff_after():
    result = analyze_with_ruff(
        "examples/after/prices.py"
    )

    assert len(result) == 1
    assert result[0]["rule_id"] == "F401"
    assert result[0]["line"] == 1


def test_ruff_undefined_variable(tmp_path):

    file = tmp_path / "invalid.py"

    file.write_text(
        "def calculate():\n"
        "    return unknown_variable\n",
        encoding="utf-8"
    )

    result = analyze_with_ruff(str(file))

    assert len(result) == 1
    assert result[0]["rule_id"] == "F821"
    assert result[0]["line"] == 2