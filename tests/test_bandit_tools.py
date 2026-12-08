from src.tools.bandit_tools import analyze_with_bandit


def test_bandit_before():

    result = analyze_with_bandit(
        "examples/before/security.py"
    )

    assert result == []


def test_bandit_after():

    result = analyze_with_bandit(
        "examples/after/security.py"
    )

    issue = next(
        item for item in result
        if item["rule_id"] == "B307"
    )

    assert issue["line"] == 6
    assert issue["severity"] == "medium"


def test_bandit_hardcoded_password(tmp_path):

    file = tmp_path / "config.py"

    file.write_text(
        'password = "fake_password_123"\n',
        encoding="utf-8"
    )

    result = analyze_with_bandit(str(file))

    assert any(
        item["rule_id"] == "B105"
        for item in result
    )

    assert "fake_password_123" not in str(result)