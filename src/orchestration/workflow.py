import json

from pathlib import Path

from langgraph.graph import (
    StateGraph,
    START,
    END
)



from src.state import ReviewState

from src.tools.review_tools import prepare_review


from src.orchestration.nodes import (
    dependencies_node,
    technical_debt_node,
    security_node,
    synthesis_node,
    verification_pending_node,
    finalize_node,
    provisional_synthesis_node,
    verification_node,
    finalize_verification_node,
    feedback_verification_node,
    finalize_feedback_node
)

from src.orchestration.routing import (
    get_routing_status,
    get_feedback_status
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Define a custom exception for review preparation errors
class ReviewPreparationError(RuntimeError):

    pass

# Build a sequential workflow
def build_sequential_workflow():

    # 1. Create the graph

    builder = StateGraph(ReviewState)

    # 2. Register nodes

    builder.add_node(
        "dependencies",
        dependencies_node
    )

    builder.add_node(
        "technical_debt",
        technical_debt_node
    )

    builder.add_node(
        "security",
        security_node
    )

    builder.add_node(
        "synthesis",
        synthesis_node
    )

    # 3. Define sequential transitions

    builder.add_edge(
        START,
        "dependencies"
    )

    builder.add_edge(
        "dependencies",
        "technical_debt"
    )

    builder.add_edge(
        "technical_debt",
        "security"
    )

    builder.add_edge(
        "security",
        "synthesis"
    )

    builder.add_edge(
        "synthesis",
        END
    )

    # 4. Compile the graph

    return builder.compile()


# Build a parallel workflow
def build_parallel_workflow():

    # 1. Create the graph

    builder = StateGraph(ReviewState)

    # 2. Register nodes

    builder.add_node(
        "dependencies",
        dependencies_node
    )

    builder.add_node(
        "technical_debt",
        technical_debt_node
    )

    builder.add_node(
        "security",
        security_node
    )

    builder.add_node(
        "synthesis",
        synthesis_node
    )

    # 3. Fan-out

    builder.add_edge(
        START,
        "dependencies"
    )

    builder.add_edge(
        START,
        "technical_debt"
    )

    builder.add_edge(
        START,
        "security"
    )

    # 4. Fan-in

    builder.add_edge(
        [
            "dependencies",
            "technical_debt",
            "security"
        ],
        "synthesis"
    )

    # 5. Finish the workflow

    builder.add_edge(
        "synthesis",
        END
    )

    return builder.compile()

# Build a conditional workflow
def build_conditional_workflow():

    builder = StateGraph(ReviewState)

    # 1. Register analysis nodes

    builder.add_node(
        "dependencies",
        dependencies_node
    )

    builder.add_node(
        "technical_debt",
        technical_debt_node
    )

    builder.add_node(
        "security",
        security_node
    )

    builder.add_node(
        "synthesis",
        synthesis_node
    )

    # 2. Register decision destination nodes

    builder.add_node(
        "verification_pending",
        verification_pending_node
    )

    builder.add_node(
        "finalize",
        finalize_node
    )

    # 3. Fan-out

    builder.add_edge(
        START,
        "dependencies"
    )

    builder.add_edge(
        START,
        "technical_debt"
    )

    builder.add_edge(
        START,
        "security"
    )

    # 4. Fan-in

    builder.add_edge(
        [
            "dependencies",
            "technical_debt",
            "security"
        ],
        "synthesis"
    )

    # 5. Conditional routing

    builder.add_conditional_edges(
        "synthesis",
        get_routing_status,
        {
            "verification_pending":
                "verification_pending",

            "analysis_incomplete":
                "finalize",

            "no_verification_needed":
                "finalize",

            "iteration_limit_reached":
                "finalize"
        }
    )

    # 6. Terminal edges

    builder.add_edge(
        "verification_pending",
        END
    )

    builder.add_edge(
        "finalize",
        END
    )

    return builder.compile()



# Build a verification-focused workflow
def build_verification_workflow():

    builder = StateGraph(ReviewState)

    # 1. Register the nodes

    builder.add_node(
        "dependencies",
        dependencies_node
    )

    builder.add_node(
        "technical_debt",
        technical_debt_node
    )

    builder.add_node(
        "security",
        security_node
    )

    builder.add_node(
        "provisional_synthesis",
        provisional_synthesis_node
    )

    builder.add_node(
        "verification",
        verification_node
    )

    builder.add_node(
        "final_synthesis",
        finalize_verification_node
    )

    # 2. Fan-out

    builder.add_edge(
        START,
        "dependencies"
    )

    builder.add_edge(
        START,
        "technical_debt"
    )

    builder.add_edge(
        START,
        "security"
    )

    # 3. Fan-in

    builder.add_edge(
        [
            "dependencies",
            "technical_debt",
            "security"
        ],
        "provisional_synthesis"
    )

    # 4. Conditional decision

    builder.add_conditional_edges(
        "provisional_synthesis",
        get_routing_status,
        {
            "verification_pending":
                "verification",

            "analysis_incomplete":
                "final_synthesis",

            "no_verification_needed":
                "final_synthesis",

            "iteration_limit_reached":
                "final_synthesis"
        }
    )

    # 5. Regenerate synthesis after verification

    builder.add_edge(
        "verification",
        "final_synthesis"
    )

    # 6. Finish the workflow

    builder.add_edge(
        "final_synthesis",
        END
    )

    return builder.compile()



# Build a feedback-focused workflow
def build_feedback_workflow():

    builder = StateGraph(ReviewState)

    # 1. Register analysis nodes

    builder.add_node(
        "dependencies",
        dependencies_node
    )

    builder.add_node(
        "technical_debt",
        technical_debt_node
    )

    builder.add_node(
        "security",
        security_node
    )

    # 2. Register synthesis and verification nodes

    builder.add_node(
        "provisional_synthesis",
        provisional_synthesis_node
    )

    builder.add_node(
        "verification",
        feedback_verification_node
    )

    builder.add_node(
        "final_synthesis",
        finalize_feedback_node
    )

    # 3. Fan-out

    builder.add_edge(
        START,
        "dependencies"
    )

    builder.add_edge(
        START,
        "technical_debt"
    )

    builder.add_edge(
        START,
        "security"
    )

    # 4. Fan-in

    builder.add_edge(
        [
            "dependencies",
            "technical_debt",
            "security"
        ],
        "provisional_synthesis"
    )

    # 5. Conditional routing

    builder.add_conditional_edges(
        "provisional_synthesis",
        get_feedback_status,
        {
            "verification_pending":
                "verification",

            "analysis_incomplete":
                "final_synthesis",

            "no_verification_needed":
                "final_synthesis",

            "iteration_limit_reached":
                "final_synthesis",

            "no_progress":
                "final_synthesis"
        }
    )

    # 6. Feedback loop

    builder.add_edge(
        "verification",
        "provisional_synthesis"
    )

    # 7. Finish the workflow

    builder.add_edge(
        "final_synthesis",
        END
    )

    return builder.compile()



# Main function to run the code review
def run_review(
    base_path: str,
    head_path: str,
    use_llm: bool = False,
    execution_mode: str = "sequential",
    security_batch: bool = False,
    security_cache: bool = False,
    security_parallel: bool = False
) -> ReviewState:

    # 1. Select the workflow

    if execution_mode == "sequential":

        graph = build_sequential_workflow()

    elif execution_mode == "parallel":

        graph = build_parallel_workflow()

    elif execution_mode == "conditional":

        graph = build_conditional_workflow()

    elif execution_mode == "verification":

        graph = build_verification_workflow()

    elif execution_mode == "feedback":

        graph = build_feedback_workflow()

    else:

        raise ValueError(
            f"Invalid execution mode: {execution_mode}"
        )

    # 2. Validate and prepare the input data

    try:

        if not Path(base_path).is_dir():

            raise ValueError(
                "Base directory is unavailable"
            )

        if not Path(head_path).is_dir():

            raise ValueError(
                "Head directory is unavailable"
            )

        state = prepare_review(
            base_path,
            head_path
        )

    except Exception as error:

        raise ReviewPreparationError(
            "Review input preparation failed: "
            f"{type(error).__name__}"
        ) from None

    # 3. Load and validate architecture rules

    try:

        rules_path = (
            PROJECT_ROOT
            / "rules"
            / "architecture.json"
        )

        architecture_rules = json.loads(
            rules_path.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(
            architecture_rules,
            list
        ):

            raise ValueError(
                "Invalid architecture rules"
            )

    except Exception as error:

        raise ReviewPreparationError(
            "Architecture rule loading failed: "
            f"{type(error).__name__}"
        ) from None

    state["architecture_rules"] = (
        architecture_rules
    )

    # 4. Configure cloud authorization

    state["use_llm"] = use_llm is True

    # Configure security batch processing
    state["security_batch"] = security_batch is True

    # Configure security cache usage
    state["security_cache"] = (
    security_batch is True
    and security_cache is True
)

    # Configure parallel security processing
    state["security_parallel"] = (
        security_batch is True
        and security_parallel is True
    )

    # 5. Execute the workflow

    final_state = graph.invoke(state)

    return final_state