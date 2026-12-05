import re

from src.models import CodeIssue

from src.tools.synthesis_tools import (
    prioritize_issues,
    compute_statistics
)

from src.tools.prompt_tools import (
    SYSTEM_PROMPT,
    build_synthesis_prompt
)

from src.tools.llm_tools import (
    generate_llm_response,
    LLMError
)


def literal_block(text: str) -> str:

    longest = max(
        (len(match) for match in re.findall(r"`+", text)),
        default=2
    )

    fence = "`" * max(3, longest + 1)

    return f"{fence}text\n{text}\n{fence}"


def build_deterministic_report(
    issues: list[CodeIssue],
    errors: dict | None = None
) -> str:

    prioritized = prioritize_issues(issues)

    stats = compute_statistics(prioritized)

    severity = stats["by_severity"]
    category = stats["by_category"]
    confidence = stats["by_confidence"]

    lines = [
        "# AI Code Review Report",
        "",
        "## 1. Review Statistics",
        "",
        "| Indicator | Value |",
        "|---|---:|",
        f"| Total issues | {stats['total_issues']} |",
        f"| Affected files | {stats['affected_files']} |",
        f"| High severity | {severity['high']} |",
        f"| Medium severity | {severity['medium']} |",
        f"| Low severity | {severity['low']} |",
        "",
        "## 2. Issues by Category",
        "",
        "| Category | Count |",
        "|---|---:|",
        f"| Architecture | {category['architecture']} |",
        f"| Quality | {category['quality']} |",
        f"| Security | {category['security']} |",
        "",
        "## 3. Confidence Levels",
        "",
        f"- Confirmed: {confidence['confirmed']}",
        f"- Probable: {confidence['probable']}",
        f"- To verify: {confidence['to_verify']}",
        "",
        "## 4. Detailed Findings",
        ""
    ]

    if not prioritized:

        lines.append(
            "No new issues were detected by the "
            "available static analysis tools."
        )

    for index, issue in enumerate(
        prioritized, start=1
    ):

        details = "\n".join([
            f"Rule: {issue.rule_id or 'N/A'}",
            f"Title: {issue.title}",
            f"Agent: {issue.agent}",
            f"Category: {issue.category}",
            f"Severity: {issue.severity}",
            f"Confidence: {issue.confidence}",
            f"File: {issue.file}",
            f"Line: {issue.line or 'N/A'}",
            f"Evidence: {issue.evidence}",
            f"Recommendation: {issue.recommendation}"
        ])

        lines.extend([
            f"### Finding {index}",
            "",
            literal_block(details),
            ""
        ])

    lines.extend([
        "",
        "## 5. Review Assessment",
        ""
    ])

    if errors:

        lines.append(
            "WARNING: The analysis is incomplete "
            "because one or more agents reported errors."
        )

    elif severity["high"] > 0:

        lines.append(
            "High-severity findings require priority "
            "review before approval."
        )

    elif prioritized:

        lines.append(
            "Review the reported findings before "
            "approving the changes."
        )

    else:

        lines.append(
            "No new findings were reported. "
            "This does not guarantee that the code "
            "is free of defects or vulnerabilities."
        )

    return "\n".join(lines)


def validate_llm_summary(summary: str) -> bool:

    required_sections = [
        "## Executive Summary",
        "## Main Risks",
        "## Recommended Actions",
        "## Limitations"
    ]

    headings = [
        line.strip()
        for line in summary.splitlines()
        if line.strip().startswith("## ")
    ]

    return headings == required_sections


def generate_final_report(
    issues: list[CodeIssue],
    use_llm: bool = False,
    errors: dict | None = None
) -> str:

    report = build_deterministic_report(
        issues,
        errors
    )

    report += "\n\n## 6. AI-Generated Synthesis\n\n"

    if not use_llm:

        return (
            report
            + "Mode: LOCAL_ONLY\n\n"
            + "Cloud synthesis was not enabled."
        )

    if errors:

        return (
            report
            + "Mode: FALLBACK\n\n"
            + "AI synthesis skipped because "
            + "the analysis is incomplete."
        )

    if not issues:

        return (
            report
            + "Mode: LOCAL_ONLY\n\n"
            + "No findings require AI synthesis."
        )

    try:

        prompt = build_synthesis_prompt(issues)

        summary = generate_llm_response(
            prompt,
            system_prompt=SYSTEM_PROMPT
        )

        if not validate_llm_summary(summary):

            raise LLMError(
                "Invalid synthesis format"
            )

        report += (
            "Mode: HYBRID\n\n"
            "The following AI-generated synthesis "
            "requires human verification.\n\n"
        )

        report += literal_block(summary)

    except LLMError:

        report += (
            "Mode: FALLBACK\n\n"
            "AI synthesis is unavailable or invalid. "
            "The deterministic findings remain "
            "available above."
        )

    return report