import ast
from pathlib import Path


def extract_imports(file_path: str) -> set[str]:
    source = Path(file_path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=str(file_path))

    imports = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module)

    return imports


def extract_internal_imports(
    file_path: str,
    current_module: str,
    available_modules: set[str]
) -> dict[str, int]:

    source = Path(file_path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=str(file_path))

    imports = {}

    if Path(file_path).name == "__init__.py":
        package = current_module
    else:
        package = current_module.rpartition(".")[0]

    def register(module, line):
        if module in available_modules:
            if module != current_module:
                imports.setdefault(module, line)

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):
            for alias in node.names:
                register(alias.name, node.lineno)

        elif isinstance(node, ast.ImportFrom):

            if node.level > 0:
                parts = package.split(".") if package else []

                if node.level > len(parts):
                    continue

                keep = len(parts) - node.level + 1
                parts = parts[:keep]

                if node.module:
                    parts.append(node.module)

                base = ".".join(parts)

            else:
                base = node.module or ""

            for alias in node.names:

                candidate = (
                    f"{base}.{alias.name}"
                    if base else alias.name
                )

                if candidate in available_modules:
                    register(candidate, node.lineno)
                else:
                    register(base, node.lineno)

    return imports