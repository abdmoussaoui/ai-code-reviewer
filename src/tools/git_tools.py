import subprocess
from pathlib import Path


def get_git_diff(base_path: str, head_path: str) -> str:
    if not Path(base_path).is_dir():
        raise ValueError("Invalid base directory")

    if not Path(head_path).is_dir():
        raise ValueError("Invalid head directory")

    result = subprocess.run(
        ["git", "--no-pager", "diff", "--no-index",
         "--", base_path, head_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30
    )

    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr)

    return result.stdout


def get_changed_files(base_path: str, head_path: str) -> list[str]:
    base = Path(base_path)
    head = Path(head_path)

    if not base.is_dir() or not head.is_dir():
        raise ValueError("Invalid project directory")

    base_files = {
        p.relative_to(base).as_posix(): p
        for p in base.rglob("*.py")
        if "__pycache__" not in p.parts
    }

    head_files = {
        p.relative_to(head).as_posix(): p
        for p in head.rglob("*.py")
        if "__pycache__" not in p.parts
    }

    changed_files = []

    for name in sorted(base_files.keys() | head_files.keys()):
        if name not in base_files or name not in head_files:
            changed_files.append(name)
        elif base_files[name].read_bytes() != head_files[name].read_bytes():
            changed_files.append(name)

    return changed_files