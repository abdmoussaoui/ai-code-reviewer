import pytest

from src.tools.security_tools import (
    detect_dangerous_calls,
    detect_hardcoded_secrets,
)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_dangerous_calls_encoding(tmp_path, encoding):
    file = tmp_path / "example.py"

    file.write_text(
        'result = eval("1 + 2")\n',
        encoding=encoding
    )

    issues = detect_dangerous_calls(str(file))

    assert len(issues) == 1
    assert issues[0]["rule_id"] == "SEC001"
    assert issues[0]["line"] == 1


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_hardcoded_secrets_encoding(tmp_path, encoding):
    file = tmp_path / "config.py"

    file.write_text(
        'api_key = "fake-test-key"\n',
        encoding=encoding
    )

    issues = detect_hardcoded_secrets(str(file))

    assert len(issues) == 1
    assert issues[0]["rule_id"] == "SEC005"
    assert issues[0]["line"] == 1