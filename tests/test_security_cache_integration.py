import pytest

from pathlib import Path
from unittest.mock import Mock, patch

from src.tools import (
    security_batch_context as batch_context,
    security_batch_tools,
    security_comparison,
    security_cache
)

from src.tools.security_cache import (
    BatchScanCache
)

from src.tools.security_batch_context import (
    security_batch_context,
    get_security_tool_results
)

from src.agents.security import security_agent

from src.orchestration.workflow import run_review

from tests.test_security_batch_integration import (
    make_state,
    install_empty_batch_scanners
)


@pytest.fixture
def isolated_cache(monkeypatch):

    cache = BatchScanCache()

    monkeypatch.setattr(
        batch_context,
        "SECURITY_SCAN_CACHE",
        cache
    )

    monkeypatch.setattr(
        security_cache.metadata,
        "version",
        lambda package: "1.0.0"
    )

    return cache


def test_warm_cache_reuses_batch_results(
    tmp_path,
    monkeypatch,
    isolated_cache
):

    state = make_state(tmp_path)

    state["security_cache"] = True

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    individual = Mock(return_value=[])

    file = (
        Path(state["head_path"])
        / "security.py"
    )

    # Cold cache

    with security_batch_context(state):

        assert get_security_tool_results(
            "Bandit",
            file,
            individual
        ) == []

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    assert len(isolated_cache) == 4

    # Warm cache

    with security_batch_context(state):

        assert get_security_tool_results(
            "Bandit",
            file,
            individual
        ) == []

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    individual.assert_not_called()


def test_disabled_cache_is_not_used(
    tmp_path,
    monkeypatch,
    isolated_cache
):

    state = make_state(tmp_path)

    state["security_cache"] = False

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    for _ in range(2):

        with security_batch_context(state):

            pass

    assert bandit.call_count == 4

    assert semgrep.call_count == 4

    assert len(isolated_cache) == 0


def test_changed_file_invalidates_only_affected_batches(
    tmp_path,
    monkeypatch,
    isolated_cache
):

    state = make_state(tmp_path)

    state["security_cache"] = True

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    with security_batch_context(state):

        pass

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    # Modify only the AFTER version

    file = (
        Path(state["head_path"])
        / "security.py"
    )

    file.write_text(
        "x = 999\n",
        encoding="utf-8"
    )

    with security_batch_context(state):

        pass

    # BEFORE results remain cached.
    # AFTER results must be recomputed.

    assert bandit.call_count == 3

    assert semgrep.call_count == 3

    assert bandit.call_args.args[0] == (
        Path(state["head_path"]).resolve()
    )

    assert semgrep.call_args.args[0] == (
        Path(state["head_path"]).resolve()
    )


def test_cache_preserves_individual_fallback(
    tmp_path,
    monkeypatch,
    isolated_cache
):

    state = make_state(tmp_path)

    state["security_cache"] = True

    _, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    failing_bandit = Mock(
        side_effect=RuntimeError(
            "Simulated batch failure"
        )
    )

    monkeypatch.setattr(
        security_batch_tools,
        "scan_bandit_batch",
        failing_bandit
    )

    individual = Mock(return_value=[])

    file = (
        Path(state["head_path"])
        / "security.py"
    )

    for _ in range(2):

        with security_batch_context(state):

            result = get_security_tool_results(
                "Bandit",
                file,
                individual
            )

            assert result == []

    # Failed Bandit batches are retried.

    assert failing_bandit.call_count == 4

    assert individual.call_count == 2

    # Successful Semgrep batches are cached.

    assert semgrep.call_count == 2

    assert len(isolated_cache) == 2


def test_agent_cache_equivalence(
    tmp_path,
    monkeypatch,
    isolated_cache
):

    state = make_state(tmp_path)

    state["security_cache"] = True

    head = Path(state["head_path"])

    (head / "security.py").write_text(
        "def process(value):\n"
        "    return eval(value)\n",
        encoding="utf-8"
    )

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    individual_bandit = Mock(
        return_value=[]
    )

    individual_semgrep = Mock(
        return_value=[]
    )

    monkeypatch.setattr(
        security_comparison,
        "analyze_with_bandit",
        individual_bandit
    )

    monkeypatch.setattr(
        security_comparison,
        "analyze_with_semgrep",
        individual_semgrep
    )

    # Cold cache

    cold_result = security_agent(state)

    # Warm cache

    warm_result = security_agent(state)

    assert cold_result == warm_result

    assert warm_result.get(
        "errors",
        dict()
    ) == dict()

    issues = warm_result["security_issues"]

    assert len(issues) == 1

    assert issues[0].rule_id == "SEC001"

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    individual_bandit.assert_not_called()

    individual_semgrep.assert_not_called()


@pytest.mark.parametrize(
    "batch_enabled,cache_enabled,expected",
    [
        (False, False, False),
        (False, True, False),
        (True, False, False),
        (True, True, True)
    ]
)
def test_workflow_cache_configuration(
    tmp_path,
    batch_enabled,
    cache_enabled,
    expected
):

    fake_graph = Mock()

    fake_graph.invoke.side_effect = (
        lambda state: state
    )

    with patch(
        "src.orchestration.workflow."
        "build_feedback_workflow",
        return_value=fake_graph
    ):

        with patch(
            "src.orchestration.workflow.prepare_review",
            return_value=dict()
        ):

            result = run_review(
                str(tmp_path),
                str(tmp_path),
                execution_mode="feedback",
                security_batch=batch_enabled,
                security_cache=cache_enabled
            )

    assert result["security_batch"] is (
        batch_enabled
    )

    assert result["security_cache"] is expected

    fake_graph.invoke.assert_called_once()