import pytest

from pathlib import Path
from threading import Barrier, Lock
from unittest.mock import Mock, patch

from src.tools import (
    security_batch_context as batch_context,
    security_batch_tools,
    security_cache
)

from src.tools.security_cache import (
    BatchScanCache
)

from src.tools.security_batch_context import (
    security_batch_context,
    get_security_tool_results
)

from src.orchestration.workflow import run_review

from tests.test_security_batch_integration import (
    make_state,
    install_empty_batch_scanners
)


def test_parallel_tools_overlap(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    state["security_parallel"] = True

    barrier = Barrier(2, timeout=10)

    lock = Lock()

    started = []

    def scanner(root, files):

        with lock:

            started.append(root.name)

        # Both tools must reach this point
        # before either can continue.

        barrier.wait()

        return {
            file: []
            for file in files
        }

    monkeypatch.setattr(
        security_batch_tools,
        "scan_bandit_batch",
        scanner
    )

    monkeypatch.setattr(
        security_batch_tools,
        "scan_semgrep_batch",
        scanner
    )

    individual = Mock(return_value=[])

    with security_batch_context(state):

        for version in ["base_path", "head_path"]:

            file = (
                Path(state[version])
                / "security.py"
            )

            for tool in ["Bandit", "Semgrep"]:

                result = get_security_tool_results(
                    tool,
                    file,
                    individual
                )

                assert result == []

    individual.assert_not_called()

    assert started == [
        "before",
        "before",
        "after",
        "after"
    ]


def test_parallel_disabled(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    state["security_parallel"] = False

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    executor = Mock(
        side_effect=AssertionError(
            "Executor must not be created"
        )
    )

    monkeypatch.setattr(
        batch_context,
        "ThreadPoolExecutor",
        executor
    )

    with security_batch_context(state):

        pass

    executor.assert_not_called()

    assert bandit.call_count == 2

    assert semgrep.call_count == 2


def test_parallel_preserves_fallback(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    state["security_parallel"] = True

    _, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    def failing_bandit(root, files):

        if root.name == "before":

            raise RuntimeError(
                "Simulated batch failure"
            )

        return {
            file: []
            for file in files
        }

    monkeypatch.setattr(
        security_batch_tools,
        "scan_bandit_batch",
        failing_bandit
    )

    individual = Mock(return_value=[])

    before = (
        Path(state["base_path"])
        / "security.py"
    )

    after = (
        Path(state["head_path"])
        / "security.py"
    )

    with security_batch_context(state):

        get_security_tool_results(
            "Bandit",
            before,
            individual
        )

        get_security_tool_results(
            "Bandit",
            after,
            individual
        )

        get_security_tool_results(
            "Semgrep",
            before,
            individual
        )

        get_security_tool_results(
            "Semgrep",
            after,
            individual
        )

    individual.assert_called_once_with(
        before
    )

    assert semgrep.call_count == 2


def test_parallel_with_warm_cache(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    state["security_parallel"] = True

    state["security_cache"] = True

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

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    individual = Mock(return_value=[])

    for _ in range(2):

        with security_batch_context(state):

            for version in [
                "base_path",
                "head_path"
            ]:

                file = (
                    Path(state[version])
                    / "security.py"
                )

                for tool in [
                    "Bandit",
                    "Semgrep"
                ]:

                    assert get_security_tool_results(
                        tool,
                        file,
                        individual
                    ) == []

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    assert len(cache) == 4

    individual.assert_not_called()


@pytest.mark.parametrize(
    "batch_enabled,parallel_enabled,expected",
    [
        (False, False, False),
        (False, True, False),
        (True, False, False),
        (True, True, True)
    ]
)
def test_workflow_parallel_configuration(
    tmp_path,
    batch_enabled,
    parallel_enabled,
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
                security_parallel=parallel_enabled
            )

    assert result["security_batch"] is (
        batch_enabled
    )

    assert result["security_parallel"] is expected

    fake_graph.invoke.assert_called_once()