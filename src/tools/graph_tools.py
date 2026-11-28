from pathlib import Path

import networkx as nx

# from src.tools.ast_tools import extract_imports
from src.tools.ast_tools import extract_internal_imports

def build_dependency_graph(project_path: str) -> nx.DiGraph:
    root = Path(project_path)

    if not root.is_dir():
        raise ValueError("Invalid project directory")

    graph = nx.DiGraph()

    excluded = {
        "__pycache__", ".venv", "venv", ".git"
    }

    files = [
        file for file in root.rglob("*.py")
        if not excluded.intersection(
            file.relative_to(root).parts
        )
    ]

    modules = {}

    # 1. Register all modules
    for file in files:
        relative = file.relative_to(root)
        parts = list(relative.with_suffix("").parts)

        if parts[-1] == "__init__" and len(parts) > 1:
            parts.pop()

        module = ".".join(parts)
        modules[module] = file

        graph.add_node(
            module,
            file=relative.as_posix()
        )

    # 2. Extract and add dependencies
    available_modules = set(modules.keys())

    for module, file in modules.items():

        imports = extract_internal_imports(
            str(file),
            module,
            available_modules
        )

        for imported_module, line in imports.items():
            graph.add_edge(
                module,
                imported_module,
                line=line
            )

    return graph


#  added

def detect_cycles(graph: nx.DiGraph) -> list[list[str]]:
    return list(nx.simple_cycles(graph))




def normalize_cycle(cycle: list[str]) -> tuple:
    rotations = [
        tuple(cycle[i:] + cycle[:i])
        for i in range(len(cycle))
    ]

    return min(rotations)


def compare_graphs(
    before: nx.DiGraph,
    after: nx.DiGraph
) -> dict:

    before_edges = set(before.edges())
    after_edges = set(after.edges())

    before_cycles = {
        normalize_cycle(cycle)
        for cycle in detect_cycles(before)
    }

    after_cycles = {
        normalize_cycle(cycle)
        for cycle in detect_cycles(after)
    }

    return {
        "added_nodes": sorted(set(after.nodes) - set(before.nodes)),
        "removed_nodes": sorted(set(before.nodes) - set(after.nodes)),
        "added_edges": sorted(after_edges - before_edges),
        "removed_edges": sorted(before_edges - after_edges),
        "new_cycles": sorted(after_cycles - before_cycles),
        "resolved_cycles": sorted(before_cycles - after_cycles)
    }