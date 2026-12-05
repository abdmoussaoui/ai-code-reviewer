
import pytest
import networkx as nx

from unittest.mock import Mock

from src import visualize_workflow as visualizer


@pytest.mark.parametrize(
    "mode",
    [
        "sequential",
        "parallel",
        "conditional",
        "verification",
        "feedback"
    ]
)
def test_export_workflow(mode, tmp_path):

    compiled = visualizer.BUILDERS[mode]()

    graph = compiled.get_graph()

    paths = visualizer.export_graph(
        graph,
        mode,
        tmp_path
    )

    assert paths["mermaid"].is_file()

    assert paths["markdown"].is_file()

    assert paths["dot"].is_file()

    mermaid = paths["mermaid"].read_text(
        encoding="utf-8"
    )

    markdown = paths["markdown"].read_text(
        encoding="utf-8"
    )

    dot = paths["dot"].read_text(
        encoding="utf-8"
    )

    assert mermaid == graph.draw_mermaid()

    assert "```mermaid" in markdown

    assert "digraph LangGraph" in dot

    for node_id in graph.nodes:

        assert visualizer.quote_dot(node_id) in dot

    for edge in graph.edges:

        expected = (
            visualizer.quote_dot(edge.source)
            + " -> "
            + visualizer.quote_dot(edge.target)
        )

        assert expected in dot


def test_feedback_contains_cycle():

    compiled = visualizer.BUILDERS["feedback"]()

    graph = compiled.get_graph()

    network = nx.DiGraph()

    network.add_nodes_from(graph.nodes)

    network.add_edges_from(
        (edge.source, edge.target)
        for edge in graph.edges
    )

    assert any(
        edge.conditional
        for edge in graph.edges
    )

    assert not nx.is_directed_acyclic_graph(
        network
    )

    dot = visualizer.build_dot(graph)

    assert "style=dashed" in dot


def test_render_svg(tmp_path, monkeypatch):

    dot_path = tmp_path / "feedback.dot"

    dot_path.write_text(
        "digraph Test { A -> B; }",
        encoding="utf-8"
    )

    monkeypatch.setattr(
        visualizer.shutil,
        "which",
        lambda name: "dot"
    )

    runner = Mock()

    monkeypatch.setattr(
        visualizer.subprocess,
        "run",
        runner
    )

    result = visualizer.render_svg(dot_path)

    assert result == tmp_path / "feedback.svg"

    runner.assert_called_once_with(
        [
            "dot",
            "-Tsvg",
            str(dot_path),
            "-o",
            str(result)
        ],
        check=True,
        capture_output=True,
        timeout=30,
        shell=False
    )


def test_graphviz_unavailable(
    tmp_path,
    monkeypatch
):

    monkeypatch.setattr(
        visualizer.shutil,
        "which",
        lambda name: None
    )

    with pytest.raises(
        RuntimeError,
        match="Graphviz is not installed"
    ):

        visualizer.render_svg(
            tmp_path / "feedback.dot"
        )


def test_invalid_workflow_mode():

    with pytest.raises(SystemExit) as error:

        visualizer.main([
            "--mode",
            "unknown"
        ])

    assert error.value.code == 2
