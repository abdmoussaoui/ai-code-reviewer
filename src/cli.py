
import argparse
import sys

from src.orchestration.workflow import (
    run_review,
    ReviewPreparationError
)


EXECUTION_MODES = (
    "sequential",
    "parallel",
    "conditional",
    "verification",
    "feedback"
)


SECURITY_MODES = dict(
    individual=(False, False, False),
    batch=(True, False, False),
    cache=(True, True, False),
    concurrent=(True, False, True),
    combined=(True, True, True)
)


def build_parser():

    parser = argparse.ArgumentParser(
        prog="ai-code-reviewer",
        description=(
            "Multi-agent code review and "
            "architectural regression detection."
        )
    )

    parser.add_argument(
        "--base",
        required=True,
        help="Path to the original source directory."
    )

    parser.add_argument(
        "--head",
        required=True,
        help="Path to the modified source directory."
    )

    parser.add_argument(
        "--mode",
        choices=EXECUTION_MODES,
        default="feedback",
        help="LangGraph orchestration mode."
    )

    parser.add_argument(
        "--security-mode",
        choices=tuple(SECURITY_MODES),
        default="batch",
        help="Security analysis optimization strategy."
    )

    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Explicitly enable hybrid LLM synthesis."
    )

    return parser


def main(argv=None):

    parser = build_parser()

    args = parser.parse_args(argv)

    batch, cache, parallel = SECURITY_MODES[
        args.security_mode
    ]

    try:

        result = run_review(
            base_path=args.base,
            head_path=args.head,
            use_llm=args.use_llm,
            execution_mode=args.mode,
            security_batch=batch,
            security_cache=cache,
            security_parallel=parallel
        )

    except ReviewPreparationError:

        print(
            "Error: unable to prepare the review. "
            "Check the input directories and configuration.",
            file=sys.stderr
        )

        return 1

    except KeyboardInterrupt:

        print(
            "Review interrupted.",
            file=sys.stderr
        )

        return 130

    except Exception as error:

        print(
            "Review failed: "
            + type(error).__name__,
            file=sys.stderr
        )

        return 1

    report = result.get("final_report")

    if not isinstance(report, str) or not report.strip():

        print(
            "Error: no valid review report was generated.",
            file=sys.stderr
        )

        return 1

    print(report)

    if result.get("errors"):

        print(
            "Warning: review completed with analysis errors. "
            "The report may be incomplete.",
            file=sys.stderr
        )

        return 1

    return 0


if __name__ == "__main__":

    raise SystemExit(main())
