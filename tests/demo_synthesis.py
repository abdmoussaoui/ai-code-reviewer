import argparse
import json

from pathlib import Path
from pprint import pprint
from time import perf_counter

from src.tools.review_tools import prepare_review

from src.agents.dependencies import dependency_agent
from src.agents.technical_debt import technical_debt_agent
from src.agents.security import security_agent
from src.agents.synthesis import synthesis_agent


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--llm",
        action="store_true",
        help="Enable GroqCloud synthesis"
    )

    args = parser.parse_args()

    start = perf_counter()

    # 1. Prepare shared state

    state = prepare_review(
        "examples/before",
        "examples/after"
    )

    # 2. Load architecture rules

    state["architecture_rules"] = json.loads(
        Path("rules/architecture.json").read_text(
            encoding="utf-8"
        )
    )

    # 3. Configure LLM authorization

    state["use_llm"] = args.llm

    # 4. Execute the three analysis agents

    for agent in (
        dependency_agent,
        technical_debt_agent,
        security_agent
    ):

        result = agent(state)

        errors = {
            **state.get("errors", {}),
            **result.get("errors", {})
        }

        state.update(result)

        state["errors"] = errors

    # 5. Execute Agent 4

    synthesis_start = perf_counter()

    result = synthesis_agent(state)

    state.update(result)

    synthesis_time = (
        perf_counter() - synthesis_start
    )

    # 6. Display the final report

    print("=" * 60)
    print("AGENT 4 - SYNTHESIS AGENT")
    print("=" * 60)

    print("LLM enabled:", state["use_llm"])

    print("\n" + state["final_report"])

    # 7. Display structured decisions

    print("\n" + "=" * 60)
    print("SYNTHESIS DECISIONS")
    print("=" * 60)

    print(
        "Review required:",
        state["review_required"]
    )

    requests = state["verification_requests"]

    print(
        "Total verification requests:",
        len(requests)
    )

    for request in requests:

        pprint(request)

    print("\nErrors:", state.get("errors", {}))

    # 8. Save final report

    reports_dir = Path("reports")

    reports_dir.mkdir(exist_ok=True)

    filename = (
        "synthesis_hybrid.md"
        if args.llm
        else "synthesis_local.md"
    )

    report_path = reports_dir / filename

    report_path.write_text(
        state["final_report"],
        encoding="utf-8"
    )

    # 9. Display execution times

    elapsed = perf_counter() - start

    print(f"\nSynthesis time: {synthesis_time:.2f} s")

    print(f"Total execution time: {elapsed:.2f} s")

    print("Report saved:", report_path)


if __name__ == "__main__":
    main()