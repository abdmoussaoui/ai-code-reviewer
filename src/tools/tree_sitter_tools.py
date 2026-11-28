from pathlib import Path

from tree_sitter import Language, Parser
import tree_sitter_python


PYTHON_LANGUAGE = Language(tree_sitter_python.language())


def analyze_python_syntax(file_path: str) -> dict:
    parser = Parser(PYTHON_LANGUAGE)

    source = Path(file_path).read_bytes()
    tree = parser.parse(source)

    imports = []
    stack = [tree.root_node]

    while stack:
        node = stack.pop()

        if node.type in ("import_statement", "import_from_statement"):
            imports.append({
                "statement": node.text.decode("utf-8"),
                "line": node.start_point.row + 1
            })

        stack.extend(reversed(node.children))

    return {
        "has_errors": tree.root_node.has_error,
        "imports": imports
    }