import json
import os

from pathlib import Path
from http.client import HTTPSConnection, HTTPException
from dotenv import load_dotenv


DEFAULT_MODEL = "openai/gpt-oss-20b"

API_HOST = "api.groq.com"
API_PATH = "/openai/v1/chat/completions"

ENV_PATH = (
    Path(__file__).resolve().parents[2]
    / ".env"
)


class LLMError(RuntimeError):
    pass


def get_api_key() -> str:

    load_dotenv(ENV_PATH)

    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key:
        raise LLMError(
            "GROQ_API_KEY is not configured"
        )

    return api_key


def generate_llm_response(
    prompt: str,
    system_prompt: str = "You are a code review assistant.",
    model: str = DEFAULT_MODEL,
    timeout: int = 60
) -> str:

    if not prompt.strip():
        raise ValueError("Prompt cannot be empty")

    api_key = get_api_key()

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.6,
        "max_completion_tokens": 2048,
        "reasoning_effort": "low",
        "include_reasoning": False,
        "stream": False
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    connection = HTTPSConnection(
        API_HOST,
        timeout=timeout
    )

    try:

        connection.request(
            "POST",
            API_PATH,
            body=json.dumps(payload).encode("utf-8"),
            headers=headers
        )

        response = connection.getresponse()

        if response.status == 401:
            raise LLMError(
                "Invalid Groq API key"
            )

        if response.status == 429:
            raise LLMError(
                "Groq API rate limit exceeded"
            )

        if response.status != 200:
            raise LLMError(
                f"Groq HTTP error: {response.status}"
            )

        data = json.loads(
            response.read().decode("utf-8")
        )

        choice = data["choices"][0]

        if choice.get("finish_reason") == "length":
            raise LLMError(
                "LLM response was truncated"
            )

        content = choice["message"]["content"]

        if not isinstance(content, str):
            raise LLMError("Invalid LLM response")

        if not content.strip():
            raise LLMError("Empty LLM response")

        return content.strip()

    except (OSError, HTTPException):

        raise LLMError(
            "Groq API is unavailable or timed out"
        ) from None

    except (ValueError, KeyError, TypeError, IndexError):

        raise LLMError(
            "Invalid response from Groq API"
        ) from None

    finally:

        connection.close()