from uuid import uuid4

from src.state import ReviewState
from src.tools.git_tools import get_git_diff, get_changed_files


def prepare_review(base_path: str, head_path: str) -> ReviewState:
    return {
        "review_id": str(uuid4()),
        "base_path": base_path,
        "head_path": head_path,
        "changed_files": get_changed_files(base_path, head_path),
        "diff": get_git_diff(base_path, head_path),
        "architecture_rules": [],
        "dependency_issues": [],
        "quality_issues": [],
        "security_issues": [],
        "final_report": "",
        "review_required": False,
        "verification_requests": [],
        "iteration_count": 0,
        "errors": {},
        "completed_agents": [],
        "use_llm": False,

    }