
import argparse
import json
import shutil
import subprocess
import sys

from pathlib import Path

from src.orchestration.workflow import (
    build_sequential_workflow,
    build_parallel_workflow,
    build_conditional_workflow,
    build_verification_workflow,
    build_feedback_workflow
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "graphs"


BUILDERS = dict(
    sequential=build_sequential_workflow,
    parallel=build_parallel_workflow,
    conditional=build_conditional_workflow,
    verification=build_verification_workflow,
    feedback=build_feedback_workflow
)


def quote_dot(value):

    return json.dumps(
        str(value),
        ensure_ascii=False
    )


def build_dot(graph):

    lines = [
        "digraph LangGraph {",
        '  rankdir=TB;',
        '  bgcolor="white";',
        '  node [shape=box, style="rounded,filled",'
        ' fillcolor="#E8F0FE", fontname="Arial"];',
        '  edge [fontname="Arial", color="#64748B"];'
    ]

    for node_id in graph.nodes:

        attributes = []

        if node_id in ("__start__", "__end__"):

            attributes = [
                'shape=oval',
                'fillcolor="#CBD5E1"'
            ]

        node = "  " + quote_dot(node_id)

        if attributes:

            node += " [" + ", ".join(attributes) + "]"

        lines.append(node + ";")

    for edge in graph.edges:

        attributes = []

        if edge.conditional:

            attributes.append('style=dashed')

            attributes.append('color="#D97706"')

        if edge.data is not None:

            attributes.append(
                "label=" + quote_dot(edge.data)
            )

        line = (
            "  "
            + quote_dot(edge.source)
            + " -> "
            + quote_dot(edge.target)
        )

        if attributes:

            line += (
                " [" + ", ".join(attributes) + "]"
            )

        lines.append(line + ";")

    lines.append("}")

    return "\n".join(lines) + "\n"


def export_graph(graph, mode, output_dir):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    mermaid = graph.draw_mermaid()

    mermaid_path = (
        output_dir / f"{mode}.mmd"
    )

    markdown_path = (
        output_dir / f"{mode}.md"
    )

    dot_path = (
        output_dir / f"{mode}.dot"
    )

    mermaid_path.write_text(
        mermaid,
        encoding="utf-8"
    )

    markdown = (
        f"# LangGraph Workflow: {mode}\n\n"
        "```mermaid\n"
        + mermaid
        + "\n```\n"
    )

    markdown_path.write_text(
        markdown,
        encoding="utf-8"
    )

    dot_path.write_text(
        build_dot(graph),
        encoding="utf-8"
    )

    return dict(
        mermaid=mermaid_path,
        markdown=markdown_path,
        dot=dot_path
    )


def render_svg(dot_path):

    executable = shutil.which("dot")

    if executable is None:

        raise RuntimeError(
            "Graphviz is not installed or is not in PATH."
        )

    dot_path = Path(dot_path)

    svg_path = dot_path.with_suffix(".svg")

    subprocess.run(
        [
            executable,
            "-Tsvg",
            str(dot_path),
            "-o",
            str(svg_path)
        ],
        check=True,
        capture_output=True,
        timeout=30,
        shell=False
    )

    return svg_path


def main(argv=None):

    parser = argparse.ArgumentParser(
        description="Export LangGraph workflow diagrams."
    )

    parser.add_argument(
        "--mode",
        choices=tuple(BUILDERS) + ("all",),
        default="feedback"
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT
    )

    parser.add_argument(
        "--svg",
        action="store_true",
        help="Render SVG diagrams using local Graphviz."
    )

    args = parser.parse_args(argv)

    modes = (
        list(BUILDERS)
        if args.mode == "all"
        else [args.mode]
    )

    try:

        for mode in modes:

            compiled = BUILDERS[mode]()

            graph = compiled.get_graph()

            paths = export_graph(
                graph,
                mode,
                args.output
            )

            print("\n" + "=" * 60)

            print("WORKFLOW:", mode.upper())

            print("=" * 60)

            print("Nodes:", len(graph.nodes))

            print("Edges:", len(graph.edges))

            print("\nGRAPH STRUCTURE")

            for edge in graph.edges:

                kind = (
                    "conditional"
                    if edge.conditional
                    else "direct"
                )

                print(
                    f"{edge.source} -> {edge.target}"
                    f" [{kind}]"
                )

            if args.svg:

                paths["svg"] = render_svg(
                    paths["dot"]
                )

            print("\nEXPORTED FILES")

            for name, path in paths.items():

                print(f"{name}: {path}")

        print("\nOverall validation: SUCCESS")

        return 0

    except RuntimeError as error:

        print(
            str(error),
            file=sys.stderr
        )

        return 1

    except Exception as error:

        print(
            "Graph export failed: "
            + type(error).__name__,
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())
