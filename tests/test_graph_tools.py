from src.tools.graph_tools import build_dependency_graph
from src.tools.graph_tools import detect_cycles
from src.tools.graph_tools import compare_graphs

def test_graph_before():
    graph = build_dependency_graph("examples/before")

    assert graph.number_of_nodes() == 3
    assert graph.number_of_edges() == 1
    assert graph.has_edge("orders", "prices")


def test_graph_after():
    graph = build_dependency_graph("examples/after")

    assert graph.number_of_nodes() == 3
    assert graph.number_of_edges() == 2
    assert graph.has_edge("orders", "prices")
    assert graph.has_edge("prices", "orders")
    
    
    
#  addes

def test_no_cycles_before():
    graph = build_dependency_graph("examples/before")
    cycles = detect_cycles(graph)

    assert cycles == []


def test_cycles_after():
    graph = build_dependency_graph("examples/after")
    cycles = detect_cycles(graph)

    assert len(cycles) == 1
    assert set(cycles[0]) == {"orders", "prices"}
    
    
    
    
def test_compare_graphs():
    before = build_dependency_graph("examples/before")
    after = build_dependency_graph("examples/after")

    result = compare_graphs(before, after)

    assert result["added_edges"] == [("prices", "orders")]
    assert result["removed_edges"] == []
    assert result["new_cycles"] == [("orders", "prices")]


def test_no_new_regression():
    graph = build_dependency_graph("examples/after")

    result = compare_graphs(graph, graph)

    assert result["added_edges"] == []
    assert result["new_cycles"] == []


def test_resolved_cycles():
    before = build_dependency_graph("examples/after")
    after = build_dependency_graph("examples/before")

    result = compare_graphs(before, after)

    assert result["new_cycles"] == []
    assert result["resolved_cycles"] == [("orders", "prices")]
    
    
def test_nested_project(tmp_path):
    services = tmp_path / "services"
    models = tmp_path / "models"

    services.mkdir()
    models.mkdir()

    (services / "prices.py").write_text(
        "from models.product import Product",
        encoding="utf-8"
    )

    (models / "product.py").write_text(
        "class Product:\n    pass\n",
        encoding="utf-8"
    )

    graph = build_dependency_graph(str(tmp_path))

    assert graph.has_node("services.prices")
    assert graph.has_node("models.product")

    assert graph.has_edge(
        "services.prices",
        "models.product"
    )

    assert graph.nodes["services.prices"]["file"] == (
        "services/prices.py"
    )