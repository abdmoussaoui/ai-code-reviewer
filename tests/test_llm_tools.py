import json
import pytest

from unittest.mock import MagicMock, patch

from src.tools.llm_tools import (
    generate_llm_response,
    get_api_key,
    LLMError,
    DEFAULT_MODEL
)


@pytest.fixture
def mock_groq():

    with patch(
        "src.tools.llm_tools.get_api_key",
        return_value="fake_test_key"
    ):

        with patch(
            "src.tools.llm_tools.HTTPSConnection"
        ) as mock_connection:

            connection = mock_connection.return_value

            yield connection


def make_response(status=200, content="Test response"):

    response = MagicMock()

    response.status = status

    response.read.return_value = json.dumps({
        "choices": [
            {
                "message": {
                    "content": content
                },
                "finish_reason": "stop"
            }
        ]
    }).encode("utf-8")

    return response


def test_llm_success(mock_groq):

    mock_groq.getresponse.return_value = make_response(
        content="Fix circular dependencies."
    )

    result = generate_llm_response(
        "Analyze the dependency issue."
    )

    assert result == "Fix circular dependencies."

    mock_groq.request.assert_called_once()
    mock_groq.close.assert_called_once()

    request = mock_groq.request.call_args

    payload = json.loads(request.kwargs["body"])

    assert payload["model"] == DEFAULT_MODEL

    assert request.kwargs["headers"]["Authorization"] == (
        "Bearer fake_test_key"
    )


def test_llm_unavailable(mock_groq):

    mock_groq.request.side_effect = (
        ConnectionRefusedError()
    )

    with pytest.raises(LLMError):

        generate_llm_response("Test prompt")

    mock_groq.close.assert_called_once()


def test_llm_empty_response(mock_groq):

    mock_groq.getresponse.return_value = make_response(
        content=""
    )

    with pytest.raises(LLMError):

        generate_llm_response("Test prompt")


def test_llm_rate_limit(mock_groq):

    mock_groq.getresponse.return_value = make_response(
        status=429
    )

    with pytest.raises(
        LLMError,
        match="rate limit"
    ):

        generate_llm_response("Test prompt")


def test_llm_invalid_response(mock_groq):

    response = MagicMock()

    response.status = 200
    response.read.return_value = b"invalid JSON"

    mock_groq.getresponse.return_value = response

    with pytest.raises(LLMError):

        generate_llm_response("Test prompt")


def test_llm_empty_prompt():

    with pytest.raises(ValueError):

        generate_llm_response("")


def test_llm_missing_api_key(monkeypatch):

    monkeypatch.delenv(
        "GROQ_API_KEY",
        raising=False
    )

    with patch("src.tools.llm_tools.load_dotenv"):

        with pytest.raises(
            LLMError,
            match="not configured"
        ):

            get_api_key() 