import streamlit as st
from time import perf_counter
from datetime import datetime
from src.cli import SECURITY_MODES
import graphviz
import altair as alt
import pandas as pd
from src.tools.graph_tools import build_dependency_graph
from src.tools.github_tools import prepare_github_review
from src.tools.pdf_report_tools import generate_pdf_report
from src.tools.report_presentation import split_report_synthesis, safe_display_markdown

from src.orchestration.workflow import (
    run_review,
    ReviewPreparationError
)

PALETTE = {
    "total": "#64748B",
    "high": "#DC2626",
    "medium": "#D97706",
    "low": "#16A34A",
    "primary": "#2563EB",
    "architecture": "#2563EB",
    "quality": "#7C3AED",
    "security": "#0F766E",
}

st.set_page_config(
    page_title="AI Code Reviewer",
    page_icon=":material/code:",
    layout="wide"
)

if "review_result" not in st.session_state:
    st.session_state.review_result = None

if "execution_time" not in st.session_state:
    st.session_state.execution_time = None

for key in ("architecture_snapshot", "architecture_error", "review_source",
            "review_configuration", "reviewed_at", "pdf_report", "pdf_error"):
    if key not in st.session_state:
        st.session_state[key] = None

st.markdown("""
<style>
.block-container { padding-top: 2rem; max-width: 1440px; }
h1, h2, h3 { letter-spacing: -0.025em; }
h1 { font-size: 1.85rem !important; }
[data-testid="stMetric"] { border: 1px solid rgba(100, 116, 139, .3); border-radius: 6px; padding: 1rem; }
[data-testid="stMetricValue"] { font-size: 1.65rem; }
[data-testid="stSidebar"] { border-right: 1px solid rgba(100, 116, 139, .3); }
[data-testid="stTabs"] [role="tab"] { font-weight: 500; padding: .75rem 1rem; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color: #2563EB; }
[data-testid="stTabs"] [data-baseweb="tab-highlight"] { background-color: #2563EB; }
[data-testid="stSidebar"] .stButton button { font-weight: 600; }
[data-testid="stExpander"] { border-radius: 6px; }
</style>
""", unsafe_allow_html=True)
st.title(":material/code: AI Code Reviewer")
st.caption("Multi-agent code intelligence")

# Sidebar configuration

with st.sidebar:

    st.header(":material/settings: Configuration", anchor=False)

    source_mode = st.radio(
        "Review source",
        ["Local folders", "GitHub Pull Request"]
    )

    if source_mode == "Local folders":

        st.markdown(":material/folder_open: **Local directories**")
        base_path = st.text_input(
            "Base version",
            value="examples/before"
        )

        head_path = st.text_input(
            "Head version",
            value="examples/after"
        )

    else:

        st.markdown(":material/account_tree: **GitHub pull request**")
        pr_url = st.text_input(
            "Public Pull Request URL",
            value="https://github.com/psf/requests/pull/7441"
        )

        st.caption(
            "Public repositories only. Python files are analyzed. "
            "For closed PRs, the comparison may differ from the historical diff."
        )

    st.divider()

    execution_mode = st.selectbox(
        "Execution mode",
        options=[
            "sequential",
            "parallel",
            "conditional",
            "verification",
            "feedback"
        ],
        index=4
    )

    security_mode = st.selectbox(
        "Security optimization",
        options=list(SECURITY_MODES),
        index=1
    )

    batch, cache, parallel = SECURITY_MODES[security_mode]

    st.divider()
    st.caption("AI SYNTHESIS")
    enable_llm = st.checkbox(
        "Enable Cloud LLM",
        value=False
    )

    run_button = st.button(
        "Start Review",
        type="primary",
        icon=":material/play_arrow:",
        width="stretch"
    )


def severity_metric(label, value, severity, icon_path):
    """Render a compact metric with a semantic accent and a local vector icon."""
    color = PALETTE[severity]
    st.html(f"""
        <div style="border: 1px solid rgba(100,116,139,.3); border-left: 3px solid {color};
                    border-radius: 6px; padding: 1rem; min-height: 110px;">
            <div style="display:flex; align-items:center; gap:.5rem; font-size:.875rem;">
                <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24"
                     fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round"
                     stroke-linejoin="round">{icon_path}</svg>
                <span>{label}</span>
            </div>
            <div style="color:{color}; font-size:1.65rem; font-weight:600; margin-top:.4rem;">{value}</div>
        </div>
    """)


def compute_dashboard_statistics(result):

    dependency_issues = result.get("dependency_issues", [])
    quality_issues = result.get("quality_issues", [])
    security_issues = result.get("security_issues", [])

    all_issues = (
        dependency_issues
        + quality_issues
        + security_issues
    )

    return {
        "total": len(all_issues),
        "high": sum(
            issue.severity == "high" for issue in all_issues
        ),
        "medium": sum(
            issue.severity == "medium" for issue in all_issues
        ),
        "low": sum(
            issue.severity == "low" for issue in all_issues
        ),
        "architecture": len(dependency_issues),
        "quality": len(quality_issues),
        "security": len(security_issues),
        "changed_files": len(result.get("changed_files", [])),
        "iterations": result.get("iteration_count", 0)
    }

def prepare_issues_table(result):

    rows = []

    for key in [
        "dependency_issues",
        "quality_issues",
        "security_issues"
    ]:

        for issue in result.get(key, []):

            rows.append({
                "Rule": issue.rule_id,
                "Agent": issue.agent,
                "Category": issue.category,
                "Severity": issue.severity,
                "Title": issue.title,
                "File": issue.file,
                "Line": issue.line,
                "Confidence": issue.confidence,
                "Evidence": issue.evidence,
                "Recommendation": issue.recommendation
            })

    return rows

# - visualisation
def create_dependency_chart(graph, new_edges=None):

    new_edges = new_edges or set()

    chart = graphviz.Digraph()

    chart.attr(rankdir="TB", bgcolor="transparent")
    chart.attr("node", fontname="Arial", color="#CBD5E1", fontcolor="#0F172A", style="rounded,filled", fillcolor="#FFFFFF", margin="0.15")

    node_ids = {
        node: f"n{index}"
        for index, node in enumerate(graph.nodes())
    }

    for node in graph.nodes():

        chart.node(
            node_ids[node],
            label=graphviz.escape(str(node)),
            shape="box"
        )

    for source, target in graph.edges():

        is_new = (source, target) in new_edges

        chart.edge(
            node_ids[source],
            node_ids[target],
            color="#DC2626" if is_new else "#94A3B8",
            penwidth="3" if is_new else "1"
        )

    return chart
# _ fin visualisation


def capture_architecture(result):

    try:
        base_graph = build_dependency_graph(result["base_path"])
        head_graph = build_dependency_graph(result["head_path"])

        new_edges = set(head_graph.edges()) - set(base_graph.edges())

        snapshot = {
            "before": create_dependency_chart(base_graph).source,
            "after": create_dependency_chart(head_graph, new_edges).source,
            "new_dependencies": len(new_edges)
        }

        return snapshot, None

    except Exception as error:
        return None, type(error).__name__


def execute_review(base, head, options):

    result = run_review(
        base_path=str(base),
        head_path=str(head),
        **options
    )

    snapshot, graph_error = capture_architecture(result)

    return result, snapshot, graph_error


# Main content

st.header("Review overview", anchor=False)

if run_button:

    st.session_state.review_result = None
    st.session_state.execution_time = None
    st.session_state.architecture_snapshot = None
    st.session_state.architecture_error = None
    st.session_state.review_source = None
    st.session_state.pdf_report = None
    st.session_state.pdf_error = None
    st.session_state.review_configuration = None
    st.session_state.reviewed_at = None

    try:

        start_time = perf_counter()

        options = {
            "use_llm": enable_llm,
            "execution_mode": execution_mode,
            "security_batch": batch,
            "security_cache": cache,
            "security_parallel": parallel
        }

        if source_mode == "GitHub Pull Request":

            with st.spinner("Downloading GitHub sources and running the review..."):

                with prepare_github_review(pr_url) as (info, before, after):

                    if not any(before.rglob("*.py")) and not any(after.rglob("*.py")):
                        raise ReviewPreparationError("No Python files found.")

                    result, snapshot, graph_error = execute_review(
                        before, after, options
                    )

                review_source = {
                    "mode": source_mode,
                    "pull_request": info
                }

        else:

            with st.spinner("Running multi-agent code review..."):

                result, snapshot, graph_error = execute_review(
                    base_path, head_path, options
                )

            review_source = {
                "mode": source_mode,
                "base_path": base_path,
                "head_path": head_path
            }

        st.session_state.review_result = result
        st.session_state.architecture_snapshot = snapshot
        st.session_state.architecture_error = graph_error
        st.session_state.review_source = review_source
        st.session_state.review_configuration = {
            "execution_mode": execution_mode,
            "security_optimization": security_mode,
            "cloud_synthesis": enable_llm,
        }
        st.session_state.reviewed_at = datetime.now().astimezone()

        st.session_state.execution_time = (
            perf_counter() - start_time
        )

    except ReviewPreparationError:

        st.error("Unable to prepare the review. Check the source and Python files.")

    except ValueError:

        st.error("Invalid review input or unsupported GitHub archive.")

    except Exception as error:

        st.error(f"Review failed: {type(error).__name__}")



# Display stored results
if st.session_state.review_result is not None:

    result = st.session_state.review_result

    report = result.get("final_report")

    if result.get("errors"):

        st.warning("Review completed with analysis errors.")

    elif not isinstance(report, str) or not report.strip():

        st.error("No valid review report was generated.")

    else:

        st.success("Review completed.")

    review_source = st.session_state.review_source or {}

    if review_source.get("mode") == "GitHub Pull Request":

        info = review_source["pull_request"]

        st.subheader("GitHub Pull Request")
        st.text(f"{info['owner']}/{info['repository']} — PR #{info['number']}")
        st.text(info["title"])

        with st.expander("Reviewed commits"):
            st.text(f"Base branch: {info['base_branch']}")
            st.text(f"Head branch: {info['head_branch']}")
            st.text(f"Merge base: {info['merge_base_sha']}")
            st.text(f"Head SHA: {info['head_sha']}")

        st.caption("The analysis covers Python files only.")

        if info.get("state") == "closed":
            st.caption("Closed PR: the current commit comparison may differ from the historical diff.")

    elif review_source.get("mode") == "Local folders":

        st.caption("Source: Local folders")
        st.text(f"Before: {review_source['base_path']}")
        st.text(f"After: {review_source['head_path']}")

    (
        tab_overview,
        tab_findings,
        tab_architecture,
        tab_verification,
        tab_report
    ) = st.tabs([
        ":material/dashboard: Overview",
        ":material/search_check: Findings",
        ":material/account_tree: Architecture",
        ":material/verified_user: Verification",
        ":material/description: Report"
    ])

    with tab_overview:
        st.subheader("Multi-Agent Execution Status")

        completed_agents = result.get("completed_agents", [])
        errors = result.get("errors", {})

        agents = [
            ("Dependency Analyst", "dependencies", "dependency_issues", "account_tree"),
            ("Technical Debt Detector", "technical_debt", "quality_issues", "code"),
            ("Security Reviewer", "security", "security_issues", "shield")
        ]

        columns = st.columns(4)

        for column, (name, agent_id, issues_key, icon) in zip(
            columns[:3], agents
        ):

            with column:

                st.markdown(f":material/{icon}: **{name}**")

                if agent_id in errors:
                    st.badge("Analysis error", color="red", icon=":material/error:")
                elif agent_id in completed_agents:
                    st.badge("Completed", color="green", icon=":material/check_circle:")
                else:
                    st.badge("Not completed", color="gray", icon=":material/schedule:")

                st.metric(
                    "Issues",
                    len(result.get(issues_key, []))
                )

        with columns[3]:

            st.markdown(":material/assignment: **Synthesizer**")

            if "synthesis" in errors:
                st.badge("Synthesis error", color="red", icon=":material/error:")

            elif isinstance(report, str) and report.strip():

                if errors:
                    st.badge("Partial report", color="orange", icon=":material/warning:")
                else:
                    st.badge("Report generated", color="green", icon=":material/check_circle:")

            else:
                st.badge("Report unavailable", color="orange", icon=":material/warning:")

        st.divider()
        stats = compute_dashboard_statistics(result)

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            severity_metric("Total findings", stats["total"], "total", '<circle cx="12" cy="12" r="9"/><path d="M12 8v4m0 4h.01"/>')
        with col2:
            severity_metric("High severity", stats["high"], "high", '<path d="M12 3 2 21h20L12 3z"/><path d="M12 9v4m0 4h.01"/>')
        with col3:
            severity_metric("Medium severity", stats["medium"], "medium", '<circle cx="12" cy="12" r="9"/><path d="M12 8v4m0 4h.01"/>')
        with col4:
            severity_metric("Low severity", stats["low"], "low", '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>')

        st.divider()

        col1, col2, col3 = st.columns(3)

        col1.metric("Architecture", stats["architecture"], icon=":material/account_tree:")
        col2.metric("Technical Debt", stats["quality"], icon=":material/code:")
        col3.metric("Security", stats["security"], icon=":material/shield:")

        st.divider()

        col1, col2 = st.columns(2)

        col1.metric("Changed Files", stats["changed_files"], icon=":material/difference:")
        col2.metric("Verification Cycles", stats["iterations"], icon=":material/verified_user:")

        with st.expander("Changed files"):
            changed_files = result.get("changed_files", [])
            if changed_files:
                for file in changed_files:
                    st.text(str(file))
            else:
                st.info("No changed files.")

        st.divider()

        st.subheader("Issues Distribution")

        chart1, chart2 = st.columns(2)

        with chart1:

            st.markdown("#### Issues by Severity")

            severity_data = {
                "Severity": ["High", "Medium", "Low"],
                "Issues": [
                    stats["high"],
                    stats["medium"],
                    stats["low"]
                ]
            }

            severity_chart = alt.Chart(pd.DataFrame(severity_data)).mark_bar().encode(
                x=alt.X("Severity:N", sort=["High", "Medium", "Low"]),
                y=alt.Y("Issues:Q", axis=alt.Axis(tickMinStep=1)),
                color=alt.Color(
                    "Severity:N",
                    scale=alt.Scale(domain=["High", "Medium", "Low"],
                                    range=[PALETTE["high"], PALETTE["medium"], PALETTE["low"]]),
                    legend=None
                ),
                tooltip=["Severity", "Issues"]
            )
            st.altair_chart(severity_chart, width="stretch")

        with chart2:

            st.markdown("#### Issues by Category")

            category_data = {
                "Category": [
                    "Architecture",
                    "Technical Debt",
                    "Security"
                ],
                "Issues": [
                    stats["architecture"],
                    stats["quality"],
                    stats["security"]
                ]
            }

            category_chart = alt.Chart(pd.DataFrame(category_data)).mark_bar().encode(
                x=alt.X("Category:N", sort=["Architecture", "Technical Debt", "Security"]),
                y=alt.Y("Issues:Q", axis=alt.Axis(tickMinStep=1)),
                color=alt.Color(
                    "Category:N",
                    scale=alt.Scale(
                        domain=["Architecture", "Technical Debt", "Security"],
                        range=[PALETTE["architecture"], PALETTE["quality"], PALETTE["security"]],
                    ),
                    legend=None,
                ),
                tooltip=["Category", "Issues"],
            )
            st.altair_chart(category_chart, width="stretch")
        if result.get("review_required"):

            st.warning("Human review required.")
        st.caption("Results from the last executed review.")

        st.metric(
            "Execution Time",
            f"{st.session_state.execution_time:.2f} s",
            icon=":material/schedule:"
        )

    with tab_findings:
        st.divider()

        st.subheader(":material/search_check: Detailed Findings")

        issues = prepare_issues_table(result)

        filter1, filter2 = st.columns(2)

        with filter1:

            selected_severities = st.multiselect(
                "Filter by severity",
                ["high", "medium", "low"],
                default=["high", "medium", "low"]
            )

        with filter2:

            selected_agents = st.multiselect(
                "Filter by agent",
                ["dependencies", "technical_debt", "security"],
                default=[
                    "dependencies",
                    "technical_debt",
                    "security"
                ]
            )

        filtered_issues = [
            issue for issue in issues
            if issue["Severity"] in selected_severities
            and issue["Agent"] in selected_agents
        ]

        st.caption(
            f"Showing {len(filtered_issues)} of {len(issues)} issues"
        )

        if filtered_issues:

            with st.expander("Findings at a glance", expanded=True):
                for issue in filtered_issues:
                    badge_column, detail_column = st.columns([1, 5])
                    severity = issue["Severity"]
                    with badge_column:
                        st.badge(severity.title(), color={
                            "high": "red", "medium": "orange", "low": "green"
                        }.get(severity, "gray"))
                    with detail_column:
                        st.text(f"{issue['Rule']} | {issue['File']}:{issue['Line']} | {issue['Title']}")

            st.dataframe(
                filtered_issues,
                width="stretch",
                hide_index=True
            )

        else:

            if issues:
                st.info("No findings match the selected filters.")
            elif result.get("errors"):
                st.warning("No findings are available; one or more analyses failed.")
            else:
                st.info("No findings were detected by this review.")

    with tab_architecture:
        st.divider()
        st.subheader(":material/account_tree: Architecture Comparison")

        snapshot = st.session_state.architecture_snapshot

        if snapshot is None:

            error = st.session_state.architecture_error or "Snapshot unavailable"
            st.warning(f"Unable to display graphs: {error}")

        else:

            try:

                col1, col2 = st.columns(2)

                with col1:
                    st.markdown("#### Before")
                    st.graphviz_chart(snapshot["before"])

                with col2:
                    st.markdown("#### After")
                    st.graphviz_chart(snapshot["after"])

                st.metric("New Dependencies", snapshot["new_dependencies"])
                st.caption("Red arrows represent newly introduced dependencies.")

            except Exception as error:
                st.warning(
                    f"Unable to display graphs: {type(error).__name__}"
                )

    with tab_verification:
        st.divider()

        st.subheader(":material/verified_user: Agentic Verification")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Verification Cycles",
            result.get("iteration_count", 0)
        )

        col2.metric(
            "Verification Records",
            len(result.get("verification_history", []))
        )

        col3.metric(
            "Remaining Requests",
            len(result.get("verification_requests", []))
        )

        routing_status = result.get("routing_status")

        st.write(
            "Routing Status:",
            routing_status or "Not applicable"
        )

        history = result.get("verification_history", [])

        if history:

            for index, record in enumerate(history, start=1):

                with st.expander(
                    f"Verification {index} - {record.get('rule_id')}",
                    expanded=True
                ):

                    st.write("Agent:", record.get("agent"))

                    st.write("File:", record.get("file"))

                    st.write("Line:", record.get("line"))

                    before, after = st.columns(2)

                    before.metric(
                        "Confidence Before",
                        record.get("confidence_before", "N/A")
                    )

                    after.metric(
                        "Confidence After",
                        record.get("confidence_after", "N/A")
                    )

                    st.write("Outcome:", record.get("outcome"))

                    st.info(record.get("detail", ""))

        else:

            st.info("No verification cycle was executed.")

    with tab_report:
        if isinstance(report, str) and report.strip():

            st.divider()

            st.subheader(":material/description: Final Review Report")

            if st.session_state.pdf_report is None and st.session_state.pdf_error is None:
                try:
                    st.session_state.pdf_report = generate_pdf_report(
                        result,
                        source=st.session_state.review_source,
                        configuration=st.session_state.review_configuration,
                        execution_time=st.session_state.execution_time,
                        architecture=st.session_state.architecture_snapshot,
                        reviewed_at=st.session_state.reviewed_at,
                    )
                except Exception:
                    st.session_state.pdf_error = True

            markdown_column, pdf_column = st.columns(2)
            with markdown_column:
                st.download_button(
                    label="Download Markdown (.md)", icon=":material/download:",
                    data=report, file_name="ai_code_review.md", mime="text/markdown",
                    width="stretch", on_click="ignore"
                )
            with pdf_column:
                if st.session_state.pdf_report is not None:
                    st.download_button(
                        label="Download PDF (.pdf)", icon=":material/picture_as_pdf:",
                        data=st.session_state.pdf_report, file_name="ai_code_review.pdf",
                        mime="application/pdf", width="stretch", on_click="ignore"
                    )
                else:
                    st.warning("PDF export is unavailable for this review. Markdown export remains available.")

            with st.container(border=True):
                prefix, synthesis_mode, synthesis, suffix = split_report_synthesis(report)
                st.markdown(prefix)
                if synthesis_mode:
                    st.subheader(":material/neurology: AI-Generated Synthesis")
                    st.badge(synthesis_mode.replace("_", " "), color="blue")
                    if synthesis_mode == "HYBRID":
                        st.caption("AI-generated synthesis requires human verification.")
                    st.markdown(safe_display_markdown(synthesis))
                    if suffix:
                        st.markdown(suffix)
                elif prefix != report:
                    st.markdown(report)

        else:
            st.info("No report is available for this review.")


else:

    st.info("Select a review source and start a review to see results here.")
