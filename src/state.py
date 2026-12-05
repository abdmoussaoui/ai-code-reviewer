from typing import TypedDict
from src.models import CodeIssue


class ReviewState(TypedDict, total=False):
    review_id: str
    base_path: str
    head_path: str
    changed_files: list[str]
    diff: str
    architecture_rules: list[dict]

    # Résultats des trois agents d'analyse
    dependency_issues: list[CodeIssue]
    quality_issues: list[CodeIssue]
    security_issues: list[CodeIssue]

    # Résultats du synthétiseur
    final_report: str
    review_required: bool
    verification_requests: list[dict]
    iteration_count: int

    # Gestion des erreurs
    errors: dict[str, str]
    # Option pour utiliser le LLM 
    use_llm: bool