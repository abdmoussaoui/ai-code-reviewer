from src.tools.quality_tools import compare_file_quality


def test_quality_regression():

    result = compare_file_quality(
        "examples/before/orders.py",
        "examples/after/orders.py"
    )

    changes = {
        item["metric"]: item["increase"]
        for item in result["metric_changes"]
    }

    assert changes["complexity"] == 3
    assert changes["nesting"] == 3
    assert changes["length"] == 10


def test_new_ruff_issue():

    result = compare_file_quality(
        "examples/before/prices.py",
        "examples/after/prices.py"
    )

    assert len(result["new_ruff_issues"]) == 1

    assert result["new_ruff_issues"][0]["rule_id"] == "F401"


def test_no_quality_regression():

    result = compare_file_quality(
        "examples/after/orders.py",
        "examples/after/orders.py"
    )

    assert result["metric_changes"] == []
    assert result["new_duplicates"] == []
    assert result["new_ruff_issues"] == []


def test_new_file(tmp_path):

    file = tmp_path / "new_file.py"

    file.write_text(
        "def calculate(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    result = compare_file_quality(
        str(tmp_path / "missing.py"),
        str(file)
    )

    assert len(result["metric_changes"]) > 0

    assert all(
        item["is_new"]
        for item in result["metric_changes"]
    )


def test_new_duplication(tmp_path):

    before = tmp_path / "before.py"
    after = tmp_path / "after.py"

    before.write_text(
        "def function_a(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    after.write_text(
        "def function_a(x):\n"
        "    return x * 2\n"
        "\n"
        "def function_b(x):\n"
        "    return x * 2\n",
        encoding="utf-8"
    )

    result = compare_file_quality(
        str(before),
        str(after)
    )

    assert len(result["new_duplicates"]) == 1