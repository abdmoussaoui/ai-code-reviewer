import ast
from pathlib import Path


class ComplexityVisitor(ast.NodeVisitor):

    def __init__(self):
        self.complexity = 1

    def generic_visit(self, node):

        if isinstance(node, (
            ast.If,
            ast.For,
            ast.AsyncFor,
            ast.While,
            ast.IfExp,
            ast.ExceptHandler
        )):
            self.complexity += 1

        elif isinstance(node, ast.BoolOp):
            self.complexity += len(node.values) - 1

        elif isinstance(node, ast.comprehension):
            self.complexity += 1 + len(node.ifs)

        super().generic_visit(node)

    def visit_FunctionDef(self, node):
        pass

    def visit_AsyncFunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass


# def calculate_complexity(file_path: str) -> dict:

#     source = Path(file_path).read_text(encoding="utf-8")
#     tree = ast.parse(source, filename=str(file_path))

#     results = {}

#     for node in ast.walk(tree):

#         if isinstance(node, (
#             ast.FunctionDef,
#             ast.AsyncFunctionDef
#         )):
#             visitor = ComplexityVisitor()

#             for statement in node.body:
#                 visitor.visit(statement)

#             results[node.name] = visitor.complexity

#     return results

def calculate_complexity(file_path: str) -> dict:

    source = Path(file_path).read_text(encoding="utf-8")
    tree = ast.parse(source)

    results = {}

    for name, node in collect_functions(tree).items():

        visitor = ComplexityVisitor()

        for statement in node.body:
            visitor.visit(statement)

        results[name] = visitor.complexity

    return results


class NestingVisitor(ast.NodeVisitor):

    def __init__(self):
        self.current_depth = 0
        self.max_depth = 0

    def generic_visit(self, node):

        is_control = isinstance(node, (
            ast.If,
            ast.For,
            ast.AsyncFor,
            ast.While,
            ast.Try,
            ast.With,
            ast.AsyncWith,
            ast.Match
        ))

        if is_control:
            self.current_depth += 1

            self.max_depth = max(
                self.max_depth,
                self.current_depth
            )

        super().generic_visit(node)

        if is_control:
            self.current_depth -= 1

    def visit_FunctionDef(self, node):
        pass

    def visit_AsyncFunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass


# def calculate_nesting_depth(file_path: str) -> dict:

#     source = Path(file_path).read_text(encoding="utf-8")
#     tree = ast.parse(source, filename=str(file_path))

#     results = {}

#     for node in ast.walk(tree):

#         if isinstance(node, (
#             ast.FunctionDef,
#             ast.AsyncFunctionDef
#         )):
#             visitor = NestingVisitor()

#             for statement in node.body:
#                 visitor.visit(statement)

#             results[node.name] = visitor.max_depth

#     return results

def calculate_nesting_depth(file_path: str) -> dict:

    source = Path(file_path).read_text(encoding="utf-8")
    tree = ast.parse(source)

    results = {}

    for name, node in collect_functions(tree).items():

        visitor = NestingVisitor()

        for statement in node.body:
            visitor.visit(statement)

        results[name] = visitor.max_depth

    return results

# def calculate_function_length(file_path: str) -> dict:

#     source = Path(file_path).read_text(encoding="utf-8")
#     tree = ast.parse(source, filename=str(file_path))

#     results = {}

#     for node in ast.walk(tree):

#         if isinstance(node, (
#             ast.FunctionDef,
#             ast.AsyncFunctionDef
#         )):
#             length = node.end_lineno - node.lineno + 1

#             results[node.name] = length

#     return results



def calculate_function_length(file_path: str) -> dict:

    source = Path(file_path).read_text(encoding="utf-8")
    tree = ast.parse(source)

    return {
        name: node.end_lineno - node.lineno + 1
        for name, node in collect_functions(tree).items()
    }


def detect_duplicate_functions(file_path: str) -> list[dict]:

    source = Path(file_path).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(file_path))

    signatures = {}
    duplicates = []

    for node in ast.walk(tree):

        if isinstance(node, (
            ast.FunctionDef,
            ast.AsyncFunctionDef
        )):

            body = ast.Module(
                body=node.body,
                type_ignores=[]
            )

            signature = ast.dump(
                body,
                include_attributes=False
            )

            if signature in signatures:

                original = signatures[signature]

                duplicates.append({
                    "original": original["name"],
                    "duplicate": node.name,
                    "original_line": original["line"],
                    "duplicate_line": node.lineno
                })

            else:
                signatures[signature] = {
                    "name": node.name,
                    "line": node.lineno
                }

    return duplicates



class FunctionCollector(ast.NodeVisitor):

    def __init__(self):
        self.scope = []
        self.functions = {}

    def visit_ClassDef(self, node):
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_FunctionDef(self, node):
        qualified_name = ".".join(
            self.scope + [node.name]
        )

        self.functions[qualified_name] = node

        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)


def collect_functions(tree):
    collector = FunctionCollector()
    collector.visit(tree)

    return collector.functions