import ast
import tokenize

from pathlib import Path


def verify_eval_context(
    head_path: str,
    file: str,
    line: int | None
) -> tuple[str, str]:

    # 1. Validate the source location

    if not head_path or not file:

        return (
            "error",
            "Missing source location."
        )

    if line is None:

        return (
            "inconclusive",
            "The finding has no source line."
        )

    try:

        root = Path(head_path).resolve()

        source_path = (
            root / file.replace("\\", "/")
        ).resolve()

        if not source_path.is_relative_to(root):

            return (
                "error",
                "Source path is outside the review directory."
            )

        if (
            not source_path.is_file()
            or source_path.suffix != ".py"
        ):

            return (
                "error",
                "Python source file is unavailable."
            )

        # 2. Read the source without executing it

        with tokenize.open(str(source_path)) as stream:

            source = stream.read()

        # 3. Build the AST

        tree = ast.parse(source)

    except (
        OSError,
        SyntaxError,
        UnicodeError,
        ValueError
    ):

        return (
            "error",
            "The source could not be read or parsed."
        )

    # 4. Inspect function definitions

    for function in ast.walk(tree):

        if not isinstance(
            function,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue

        parameters = {
            arg.arg
            for arg in (
                function.args.posonlyargs
                + function.args.args
                + function.args.kwonlyargs
            )
        }

        # 5. Accept a direct return pattern

        body = list(function.body)

        # Ignore an optional function docstring

        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):

            body = body[1:]

        if len(body) != 1:
            continue

        statement = body[0]

        if not isinstance(statement, ast.Return):
            continue

        call = statement.value

        if not isinstance(call, ast.Call):
            continue

        # 6. Match the exact reported call

        if call.lineno != line:
            continue

        if not isinstance(call.func, ast.Name):
            continue

        if call.func.id != "eval":
            continue

        if "eval" in parameters:
            continue

        if not call.args:
            continue

        argument = call.args[0]

        # 7. Check direct parameter usage

        if (
            isinstance(argument, ast.Name)
            and argument.id in parameters
        ):

            return (
                "confirmed",
                "AST confirms a direct call named eval "
                "with a function parameter as its "
                "first argument. Runtime name resolution "
                "and exploitability are not established."
            )

    # 8. Preserve uncertainty if evidence is insufficient

    return (
        "inconclusive",
        "The direct parameter-to-eval pattern "
        "could not be established."
    )