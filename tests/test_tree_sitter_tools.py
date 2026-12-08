from src.tools.tree_sitter_tools import analyze_python_syntax


def test_tree_sitter_before():
    result = analyze_python_syntax("examples/before/orders.py")

    assert result["has_errors"] is False
    assert result["imports"][0]["statement"] == (
        "from prices import calculate_price"
    )


def test_tree_sitter_after():
    result = analyze_python_syntax("examples/after/prices.py")

    assert result["has_errors"] is False
    assert result["imports"][0]["statement"] == (
        "from orders import create_order"
    )
    assert result["imports"][0]["line"] == 1


def test_tree_sitter_invalid_syntax(tmp_path):
    file = tmp_path / "invalid.py"
    file.write_text("def broken(:", encoding="utf-8")

    result = analyze_python_syntax(str(file))

    assert result["has_errors"] is True