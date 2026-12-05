from time import perf_counter

from src.tools.llm_tools import (
    generate_llm_response,
    DEFAULT_MODEL,
    LLMError
)


def main():

    print("=" * 60)
    print("CLOUD LLM DEMONSTRATION")
    print("=" * 60)

    print("Provider: GroqCloud")
    print("Model:", DEFAULT_MODEL)

    prompt = (
        "A Python code review detected a circular "
        "dependency between orders.py and prices.py. "
        "Explain the problem and propose a solution "
        "in three short sentences."
    )

    print("\nPrompt:", prompt)

    start = perf_counter()

    try:

        response = generate_llm_response(prompt)

        print("\nLLM Response:")
        print(response)

        elapsed = perf_counter() - start

        print(f"\nResponse time: {elapsed:.2f} seconds")

        print("Status: SUCCESS")

    except LLMError as error:

        print("\nError:", error)
        print("Status: FAILED")


if __name__ == "__main__":
    main()