import json

from src.tools.targeted_verification import (
    verify_eval_context
)

from src.tools.report_tools import literal_block

from copy import deepcopy
from typing import Callable

from src.state import ReviewState
from src.models import CodeIssue

from src.agents.dependencies import dependency_agent
from src.agents.technical_debt import technical_debt_agent
from src.agents.security import security_agent
from src.agents.synthesis import synthesis_agent
from src.orchestration.routing import (
    get_routing_status,
    get_feedback_status
)

from src.tools.recovery_tools import (
    build_synthesis_fallback
)




def _run_analysis_node(
    state: ReviewState,
    agent_name: str,
    result_key: str,
    agent: Callable
) -> dict:

    try:

        # Isolate the input state

        local_state = deepcopy(state)

        # Execute the existing agent

        result = agent(local_state)

        # Validate the agent output

        issues = result[result_key]

        if not isinstance(issues, list):
            raise TypeError("Invalid issue list")

        if not all(
            isinstance(issue, CodeIssue)
            for issue in issues
        ):
            raise TypeError("Invalid issue object")

        agent_errors = result.get("errors", {})

        if not isinstance(agent_errors, dict):
            raise TypeError("Invalid error dictionary")

        errors = {}

        if agent_name in agent_errors:

            errors[agent_name] = str(
                agent_errors[agent_name]
            )

        elif agent_errors:

            errors[agent_name] = (
                "Agent reported unexpected errors"
            )

        return {
            result_key: issues,
            "completed_agents": [agent_name],
            "errors": errors
        }

    except Exception as error:

        return {
            result_key: [],
            "completed_agents": [agent_name],
            "errors": {
                agent_name: (
                    f"Agent execution failed: "
                    f"{type(error).__name__}"
                )
            }
        }


def dependencies_node(state: ReviewState) -> dict:

    return _run_analysis_node(
        state=state,
        agent_name="dependencies",
        result_key="dependency_issues",
        agent=dependency_agent
    )


def technical_debt_node(state: ReviewState) -> dict:

    return _run_analysis_node(
        state=state,
        agent_name="technical_debt",
        result_key="quality_issues",
        agent=technical_debt_agent
    )


def security_node(state: ReviewState) -> dict:

    return _run_analysis_node(
        state=state,
        agent_name="security",
        result_key="security_issues",
        agent=security_agent
    )


def synthesis_node(state: ReviewState) -> dict:

    expected_results = {
        "dependencies": "dependency_issues",
        "technical_debt": "quality_issues",
        "security": "security_issues"
    }

    completed = set(
        state.get("completed_agents", [])
    )

    errors = dict(
        state.get("errors", {})
    )

    new_errors = {}

    # 1. Check analysis completeness

    for agent_name, result_key in (
        expected_results.items()
    ):

        if (
            agent_name not in completed
            or result_key not in state
        ):

            if agent_name not in errors:

                new_errors[agent_name] = (
                    "Agent execution or result is missing"
                )

    errors.update(new_errors)

    # 2. Avoid retrying a failed synthesis

    if "synthesis" in errors:

        result = build_synthesis_fallback(
            state,
            errors
        )

    else:

        try:

            # 3. Isolate the input state

            local_state = deepcopy(state)

            local_state["errors"] = errors

            # 4. Execute the normal synthesis

            result = synthesis_agent(local_state)

            # 5. Validate the output structure

            if not isinstance(result, dict):

                raise TypeError(
                    "Invalid synthesis result"
                )

            if not isinstance(
                result.get("final_report"),
                str
            ):

                raise TypeError(
                    "Invalid final report"
                )

            if not result["final_report"].strip():

                raise ValueError(
                    "Empty final report"
                )

            if not isinstance(
                result.get("review_required"),
                bool
            ):

                raise TypeError(
                    "Invalid review decision"
                )

            requests = result.get(
                "verification_requests"
            )

            if not isinstance(requests, list):

                raise TypeError(
                    "Invalid verification requests"
                )

            if not all(
                isinstance(request, dict)
                for request in requests
            ):

                raise TypeError(
                    "Invalid verification request"
                )

        except Exception as error:

            # 6. Record a sanitized error

            message = (
                "Synthesis execution failed: "
                f"{type(error).__name__}"
            )

            new_errors["synthesis"] = message

            errors["synthesis"] = message

            # 7. Recover available findings

            result = build_synthesis_fallback(
                state,
                errors
            )

    # 8. Return only the authorized state updates

    return {
        "final_report": result["final_report"],
        "review_required": result["review_required"],
        "verification_requests":
            result["verification_requests"],
        "errors": new_errors
    }


def verification_pending_node(
    state: ReviewState
) -> dict:

    report = state["final_report"]

    report += (
        "\n\n## 8. Workflow Decision\n\n"
        "- Routing status: verification_pending\n"
        "- Additional verification is required.\n"
        "- Verification has not yet been executed.\n"
    )

    return {
        "routing_status": "verification_pending",
        "final_report": report
    }


def finalize_node(
    state: ReviewState
) -> dict:

    status = get_routing_status(state)

    explanations = {

        "analysis_incomplete": (
            "The workflow stopped because "
            "the analysis is incomplete."
        ),

        "no_verification_needed": (
            "No additional automatic "
            "verification was requested."
        ),

        "iteration_limit_reached": (
            "The maximum number of verification "
            "iterations has been reached. "
            "Unresolved findings require review."
        )
    }

    report = state["final_report"]

    report += (
        "\n\n## 8. Workflow Decision\n\n"
        f"- Routing status: {status}\n"
        f"- {explanations[status]}\n"
    )

    return {
        "routing_status": status,
        "final_report": report
    }

# Provisional synthesis node for testing purposes
def provisional_synthesis_node(
    state: ReviewState
) -> dict:

    local_state = {
        **state,
        "use_llm": False
    }

    return synthesis_node(local_state)



# Provisional verification node for testing purposes
def verification_node(
    state: ReviewState
) -> dict:

    requests = state.get(
        "verification_requests",
        []
    )

    if not requests:
        return {}

    security_issues = list(
        state.get("security_issues", [])
    )

    history = list(
        state.get("verification_history", [])
    )

    errors = {}

    # Process each verification request

    for request in requests:

        entry = {
            "agent": request.get("agent"),
            "rule_id": request.get("rule_id"),
            "file": request.get("file"),
            "line": request.get("line")
        }

        # Check whether this action is supported

        if (
            request.get("agent") != "security"
            or request.get("action")
                != "verify_security_context"
            or request.get("rule_id") != "SEC001"
        ):

            entry.update({
                "outcome": "unsupported",
                "detail": (
                    "No targeted verifier is "
                    "implemented for this action."
                )
            })

            history.append(entry)

            continue

        # Locate the original finding

        matching_indices = [
            index
            for index, issue in enumerate(
                security_issues
            )
            if (
                issue.agent == request.get("agent")
                and issue.rule_id
                    == request.get("rule_id")
                and issue.file.replace("\\", "/")
                    == request.get("file")
                and issue.line == request.get("line")
            )
        ]

        if not matching_indices:

            entry.update({
                "outcome": "inconclusive",
                "detail": (
                    "The original finding "
                    "could not be located."
                )
            })

            history.append(entry)

            continue

        # Execute targeted static verification

        first_issue = security_issues[
            matching_indices[0]
        ]


        try:

            outcome, detail = verify_eval_context(
                state.get("head_path", ""),
                first_issue.file,
                first_issue.line
            )

            if outcome not in (
                "confirmed",
                "inconclusive",
                "error"
            ):

                raise ValueError(
                    "Invalid verification outcome"
                )

            if not isinstance(detail, str):

                raise TypeError(
                    "Invalid verification detail"
                )

        except Exception as error:

            outcome = "error"

            detail = (
                "Targeted verification failed: "
                f"{type(error).__name__}"
            )
        # ______________

        confidence_before = first_issue.confidence

        # Update findings only when evidence is sufficient

        if outcome == "confirmed":

            for index in matching_indices:

                issue = security_issues[index]

                evidence = issue.evidence

                if detail not in evidence:

                    evidence += (
                        " | Targeted verification: "
                        + detail
                    )

                security_issues[index] = (
                    issue.model_copy(
                        update={
                            "confidence": "confirmed",
                            "evidence": evidence
                        }
                    )
                )

        elif outcome == "error":

            errors["verification"] = (
                "One or more targeted "
                "verification checks failed."
            )

        # Record the verification result

        entry.update({
            "outcome": outcome,
            "detail": detail,
            "confidence_before": confidence_before,
            "confidence_after": (
                security_issues[
                    matching_indices[0]
                ].confidence
            )
        })

        history.append(entry)

    # Return updated state

    return {
        "security_issues": security_issues,
        "verification_history": history,
        "iteration_count": (
            state.get("iteration_count", 0) + 1
        ),
        "errors": errors
    }


def finalize_verification_node(
    state: ReviewState
) -> dict:

    # 1. Regenerate the synthesis

    result = synthesis_node(state)

    # 2. Build an updated local state

    updated_state = {
        **state,
        **result,
        "errors": {
            **state.get("errors", {}),
            **result.get("errors", {})
        }
    }

    # 3. Reevaluate the routing decision

    status = get_routing_status(
        updated_state
    )

    history = state.get(
        "verification_history",
        []
    )

    # 4. Enrich the final report

    report = result["final_report"]

    report += (
        "\n\n## 8. Workflow Decision\n\n"
        f"- Routing status: {status}\n"
        f"- Verification cycles: "
        f"{state.get('iteration_count', 0)}\n"
        f"- Verification records: {len(history)}\n"
    )

    if status == "verification_pending":

        report += (
            "\nUnresolved verification requests remain. "
            "This workflow supports only one "
            "verification cycle.\n"
        )

    elif status == "analysis_incomplete":

        report += (
            "\nThe analysis is incomplete. "
            "Human review is required.\n"
        )

    if history:

        report += (
            "\n\n## 9. Verification History\n\n"
        )

        report += literal_block(
            json.dumps(
                history,
                indent=2,
                ensure_ascii=False
            )
        )

    return {
        **result,
        "final_report": report,
        "routing_status": status
    }



def feedback_verification_node(
    state: ReviewState
) -> dict:

    # 1. Count previous verification records

    old_history = state.get(
        "verification_history",
        []
    )

    previous_count = len(old_history)

    # 2. Execute the existing targeted verifier

    result = verification_node(state)

    history = result.get(
        "verification_history",
        old_history
    )

    # 3. Extract records from the current cycle

    new_records = history[previous_count:]

    # 4. Measure confidence improvement

    progress = any(
        record.get("confidence_before")
            in ("probable", "to_verify")
        and record.get("confidence_after")
            == "confirmed"
        for record in new_records
    )

    # 5. Add the cycle number to new records

    cycle = result.get(
        "iteration_count",
        state.get("iteration_count", 0)
    )

    updated_history = list(old_history)

    for record in new_records:

        updated_history.append({
            **record,
            "cycle": cycle
        })

    # 6. Return structured updates

    return {
        **result,
        "verification_history": updated_history,
        "verification_progress": progress
    }


def finalize_feedback_node(
    state: ReviewState
) -> dict:

    # 1. Generate the final synthesis

    result = synthesis_node(state)

    # 2. Merge the latest state and errors

    updated_state = {
        **state,
        **result,
        "errors": {
            **state.get("errors", {}),
            **result.get("errors", {})
        }
    }

    # 3. Determine the stopping reason

    status = get_feedback_status(
        updated_state
    )

    history = state.get(
        "verification_history",
        []
    )

    explanations = {

        "analysis_incomplete": (
            "The workflow stopped because "
            "the analysis is incomplete."
        ),

        "no_verification_needed": (
            "No additional automatic "
            "verification was requested."
        ),

        "iteration_limit_reached": (
            "The maximum number of verification "
            "cycles has been reached."
        ),

        "no_progress": (
            "Early stopping: the previous "
            "verification cycle produced no "
            "confidence improvement."
        ),

        "verification_pending": (
            "Unresolved verification requests remain."
        )
    }

    # 4. Build the workflow report

    report = result["final_report"]

    report += (
        "\n\n## 8. Workflow Decision\n\n"
        f"- Routing status: {status}\n"
        f"- Verification cycles: "
        f"{state.get('iteration_count', 0)}\n"
        f"- Verification records: {len(history)}\n"
        f"- Remaining verification requests: "
        f"{len(result['verification_requests'])}\n"
        f"- {explanations[status]}\n"
    )

    if result["verification_requests"]:

        report += (
            "\nUnresolved findings are preserved "
            "and require human review.\n"
        )

    # 5. Include verification history

    if history:

        report += (
            "\n\n## 9. Verification History\n\n"
        )

        report += literal_block(
            json.dumps(
                history,
                indent=2,
                ensure_ascii=False
            )
        )

    return {
        **result,
        "routing_status": status,
        "final_report": report
    }