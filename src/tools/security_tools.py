import ast
from pathlib import Path


DANGEROUS_CALLS = {
    "eval": {
        "rule_id": "SEC001",
        "severity": "high",
        "message": "Potentially unsafe eval usage",
        "recommendation": "Avoid eval and use safer parsing or explicit operations."
    },
    "exec": {
        "rule_id": "SEC002",
        "severity": "high",
        "message": "Potentially unsafe exec usage",
        "recommendation": "Avoid executing dynamically generated code."
    },
    "os.system": {
        "rule_id": "SEC003",
        "severity": "high",
        "message": "Potentially unsafe system command",
        "recommendation": "Avoid shell execution with untrusted input."
    },
    "pickle.loads": {
        "rule_id": "SEC004",
        "severity": "high",
        "message": "Potentially unsafe deserialization",
        "recommendation": "Never deserialize untrusted data with pickle."
    }
}


def get_call_name(node) -> str:

    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        parent = get_call_name(node.value)

        return f"{parent}.{node.attr}" if parent else ""

    return ""


def detect_dangerous_calls(file_path: str) -> list[dict]:

    source = Path(file_path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=str(file_path))

    issues = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Call):

            name = get_call_name(node.func)

            if name in DANGEROUS_CALLS:

                rule = DANGEROUS_CALLS[name]

                issues.append({
                    **rule,
                    "function": name,
                    "line": node.lineno,
                    "evidence": ast.get_source_segment(
                        source, node
                    )
                })

    return issues

SENSITIVE_NAMES = {
    "password",
    "passwd",
    "api_key",
    "secret_key",
    "access_token",
    "auth_token",
    "private_key",
    "client_secret",
    "db_password"
}


def detect_hardcoded_secrets(file_path: str) -> list[dict]:

    source = Path(file_path).read_text(encoding="utf-8-sig")
    tree = ast.parse(source, filename=str(file_path))

    issues = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Assign):
            targets = node.targets

        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]

        else:
            continue

        if not isinstance(node.value, ast.Constant):
            continue

        if not isinstance(node.value.value, str):
            continue

        if not node.value.value.strip():
            continue

        for target in targets:

            if isinstance(target, ast.Name):
                name = target.id

            elif isinstance(target, ast.Attribute):
                name = target.attr

            else:
                continue

            if name.lower() in SENSITIVE_NAMES:

                issues.append({
                    "rule_id": "SEC005",
                    "severity": "high",
                    "variable": name,
                    "line": node.lineno,
                    "message": "Potential hardcoded secret",
                    "evidence": f"{name} = [REDACTED]",
                    "recommendation": (
                        "Store sensitive values in environment "
                        "variables or a secure secret manager."
                    )
                })

    return issues