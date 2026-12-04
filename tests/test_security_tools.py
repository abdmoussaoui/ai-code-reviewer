from src.tools.security_tools import detect_dangerous_calls
from src.tools.security_tools import detect_hardcoded_secrets

def test_security_before():

    result = detect_dangerous_calls(
        "examples/before/security.py"
    )

    assert result == []


def test_security_after():

    result = detect_dangerous_calls(
        "examples/after/security.py"
    )

    assert len(result) == 1
    assert result[0]["rule_id"] == "SEC001"
    assert result[0]["function"] == "eval"
    assert result[0]["severity"] == "high"
    assert result[0]["line"] == 6


def test_dangerous_system_call(tmp_path):

    file = tmp_path / "unsafe.py"

    file.write_text(
        "import os\n"
        "def run(command):\n"
        "    os.system(command)\n",
        encoding="utf-8"
    )

    result = detect_dangerous_calls(str(file))

    assert len(result) == 1
    assert result[0]["rule_id"] == "SEC003"
    assert result[0]["line"] == 3
def test_hardcoded_password(tmp_path):

    file = tmp_path / "config.py"

    file.write_text(
        'password = "fake_password_123"\n',
        encoding="utf-8"
    )

    result = detect_hardcoded_secrets(str(file))

    assert len(result) == 1
    assert result[0]["rule_id"] == "SEC005"
    assert result[0]["variable"] == "password"
    assert result[0]["severity"] == "high"
    assert result[0]["line"] == 1

    assert "fake_password_123" not in str(result)


def test_hardcoded_api_key(tmp_path):

    file = tmp_path / "config.py"

    file.write_text(
        'API_KEY = "fake_key_123456"\n',
        encoding="utf-8"
    )

    result = detect_hardcoded_secrets(str(file))

    assert len(result) == 1
    assert result[0]["variable"] == "API_KEY"


def test_safe_environment_variable(tmp_path):

    file = tmp_path / "config.py"

    file.write_text(
        "import os\n"
        'password = os.getenv("DB_PASSWORD")\n',
        encoding="utf-8"
    )

    assert detect_hardcoded_secrets(str(file)) == []


def test_normal_variable(tmp_path):

    file = tmp_path / "config.py"

    file.write_text(
        'username = "admin"\n',
        encoding="utf-8"
    )

    assert detect_hardcoded_secrets(str(file)) == []