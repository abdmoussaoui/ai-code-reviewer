from typing import TypedDict
from src.models import CodeIssue
from typing import Annotated, TypedDict


#  added akm
def merge_errors(
    left: dict[str, str],
    right: dict[str, str]
) -> dict[str, str]:

    return {
        **left,
        **right
    }


def merge_completed_agents(
    left: list[str],
    right: list[str]
) -> list[str]:

    return sorted(
        set(left) | set(right)
    )

    #  fin akm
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
    # deprecated: errors: dict[str, str]  # Remplacé par Annotated
    # errors: dict[str, str]
    errors: Annotated[
    dict[str, str],
                merge_errors
                    ]

    #  Gestion des agents terminés
    completed_agents: Annotated[
    list[str],
    merge_completed_agents
]
    # Option pour utiliser le LLM 
    use_llm: bool

    # Option pour exécuter les outils de sécurité en mode batch
    security_batch: bool

    # Option pour activer le cache de sécurité
    security_cache: bool

    # Indicateur pour exécuter les outils de sécurité en parallèle
    security_parallel: bool

    # Statut de routage
    routing_status: str

    # Historique des vérifications
    verification_history: list[dict]

    # Indicateur de progression de la vérification
    verification_progress: bool