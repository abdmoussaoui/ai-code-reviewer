from time import perf_counter
from pprint import pprint

from src.tools.github_tools import prepare_github_review

from src.orchestration.workflow import run_review


def main():

    url = "https://github.com/psf/requests/pull/7441"

    start = perf_counter()

    print("=" * 60)
    print("GITHUB MULTI-AGENT CODE REVIEW")
    print("=" * 60)

    with prepare_github_review(url) as (info, before, after):

        print("Repository:", info["repository"])
        print("Pull Request:", info["number"])
        print("Title:", info["title"])

        result = run_review(
            base_path=str(before),
            head_path=str(after),
            use_llm=False,
            execution_mode="feedback",
            security_batch=True
        )

        print("\nCHANGED FILES")
        pprint(result.get("changed_files"))

        print("\nAGENT RESULTS")

        print(
            "Dependency issues:",
            len(result.get("dependency_issues", []))
        )

        print(
            "Quality issues:",
            len(result.get("quality_issues", []))
        )

        print(
            "Security issues:",
            len(result.get("security_issues", []))
        )

        print("\nCompleted agents:")
        pprint(result.get("completed_agents"))

        print("\nErrors:")
        pprint(result.get("errors"))

        print("\nFINAL REPORT")
        print(result.get("final_report"))

        assert not result.get("errors")

        assert set(result.get("completed_agents", [])) >= {
            "dependencies",
            "technical_debt",
            "security"
        }

        assert result.get("final_report")

        print("\nValidation: SUCCESS")

    print("Temporary directories cleaned:", not before.exists() and not after.exists())

    print(
        "Total execution time:",
        round(perf_counter() - start, 2),
        "seconds"
    )


if __name__ == "__main__":
    main()