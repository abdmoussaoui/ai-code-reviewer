import pytest

from pathlib import Path
from unittest.mock import Mock, patch

from src.agents.security import security_agent

from src.tools import (
    security_batch_tools,
    security_comparison,
    security_batch_context as batch_context
)

from src.tools.security_batch_context import (
    security_batch_context,
    get_security_tool_results
)

from src.orchestration.workflow import run_review


def make_state(tmp_path, files=None):

    if files is None:

        files = ["security.py"]

    before = tmp_path / "before"

    after = tmp_path / "after"

    before.mkdir()

    after.mkdir()

    for file in files:

        for root in [before, after]:

            path = root / file

            path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            path.write_text(
                "x = 1\n",
                encoding="utf-8"
            )

    return {
        "base_path": str(before),
        "head_path": str(after),
        "changed_files": files,
        "security_batch": True
    }


def install_empty_batch_scanners(monkeypatch):

    bandit = Mock(
        side_effect=lambda root, files: {
            file: []
            for file in files
        }
    )

    semgrep = Mock(
        side_effect=lambda root, files: {
            file: []
            for file in files
        }
    )

    monkeypatch.setattr(
        security_batch_tools,
        "scan_bandit_batch",
        bandit
    )

    monkeypatch.setattr(
        security_batch_tools,
        "scan_semgrep_batch",
        semgrep
    )

    return bandit, semgrep


def test_batch_results_reused(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    individual = Mock(return_value=[])

    file = Path(
        state["head_path"]
    ) / "security.py"

    with security_batch_context(state):

        result = get_security_tool_results(
            "Bandit",
            file,
            individual
        )

        assert result == []

        # A scanned file with no findings
        # must not trigger an individual scan

        individual.assert_not_called()

        result = get_security_tool_results(
            "Semgrep",
            file,
            individual
        )

        assert result == []

        individual.assert_not_called()

    assert bandit.call_count == 2

    assert semgrep.call_count == 2

    # The context must be cleared afterward

    get_security_tool_results(
        "Bandit",
        file,
        individual
    )

    individual.assert_called_once()


def test_failed_batch_falls_back(
    tmp_path,
    monkeypatch,
    caplog
):

    state = make_state(tmp_path)

    install_empty_batch_scanners(monkeypatch)

    def failing_bandit(root, files):

        if root.name == "before":

            raise RuntimeError(
                "Simulated failure"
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

    before_file = Path(
        state["base_path"]
    ) / "security.py"

    after_file = Path(
        state["head_path"]
    ) / "security.py"

    with security_batch_context(state):

        get_security_tool_results(
            "Bandit",
            before_file,
            individual
        )

        get_security_tool_results(
            "Bandit",
            after_file,
            individual
        )

        get_security_tool_results(
            "Semgrep",
            before_file,
            individual
        )

    individual.assert_called_once_with(
        before_file
    )

    assert "using individual scans" in caplog.text


def test_context_restored_after_exception(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    install_empty_batch_scanners(monkeypatch)

    individual = Mock(return_value=[])

    file = Path(
        state["head_path"]
    ) / "security.py"

    with pytest.raises(RuntimeError):

        with security_batch_context(state):

            get_security_tool_results(
                "Bandit",
                file,
                individual
            )

            individual.assert_not_called()

            raise RuntimeError(
                "Simulated agent failure"
            )

    get_security_tool_results(
        "Bandit",
        file,
        individual
    )

    individual.assert_called_once()


def test_added_and_deleted_files(
    tmp_path,
    monkeypatch
):

    state = make_state(
        tmp_path,
        ["added.py", "deleted.py"]
    )

    before = Path(state["base_path"])

    after = Path(state["head_path"])

    (before / "added.py").unlink()

    (after / "deleted.py").unlink()

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    with security_batch_context(state):

        pass

    bandit.assert_called_once_with(
        after.resolve(),
        ["added.py"]
    )

    semgrep.assert_called_once_with(
        after.resolve(),
        ["added.py"]
    )


def test_batch_size_limit(
    tmp_path,
    monkeypatch
):

    state = make_state(
        tmp_path,
        ["a.py", "b.py", "c.py"]
    )

    monkeypatch.setattr(
        batch_context,
        "MAX_BATCH_FILES",
        2
    )

    bandit, semgrep = (
        install_empty_batch_scanners(monkeypatch)
    )

    with security_batch_context(state):

        pass

    assert bandit.call_count == 4

    assert semgrep.call_count == 4

    for call in bandit.call_args_list:

        assert len(call.args[1]) <= 2

    for call in semgrep.call_args_list:

        assert len(call.args[1]) <= 2


def test_security_agent_batch_equivalence(
    tmp_path,
    monkeypatch
):

    state = make_state(tmp_path)

    head = Path(state["head_path"])

    (head / "security.py").write_text(
        "def process(value):\n"
        "    return eval(value)\n",
        encoding="utf-8"
    )

    def fake_bandit(file_path):

        if Path(file_path).parent.name == "before":

            return []

        return [
            {
                "rule_id": "B307",
                "severity": "medium",
                "confidence": "high",
                "line": 2,
                "message": "blacklist",
                "evidence": (
                    "Bandit detected B307: blacklist"
                ),
                "recommendation": (
                    "Review the security issue and "
                    "use a safer implementation."
                )
            }
        ]

    def fake_semgrep(file_path):

        if Path(file_path).parent.name == "before":

            return []

        return [
            {
                "rule_id": "semgrep-unsafe-eval",
                "severity": "high",
                "line": 2,
                "message": "Unsafe eval",
                "evidence": (
                    "Semgrep detected "
                    "semgrep-unsafe-eval"
                ),
                "recommendation": (
                    "Review the detected security risk "
                    "and use a safer implementation."
                )
            }
        ]

    individual_bandit = Mock(
        side_effect=fake_bandit
    )

    individual_semgrep = Mock(
        side_effect=fake_semgrep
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

    monkeypatch.setattr(
        security_batch_tools,
        "scan_bandit_batch",
        lambda root, files: {
            file: fake_bandit(root / file)
            for file in files
        }
    )

    monkeypatch.setattr(
        security_batch_tools,
        "scan_semgrep_batch",
        lambda root, files: {
            file: fake_semgrep(root / file)
            for file in files
        }
    )

    # Original implementation

    individual_state = {
        **state,
        "security_batch": False
    }

    individual_result = security_agent(
        individual_state
    )

    assert individual_bandit.call_count == 2

    assert individual_semgrep.call_count == 2

    individual_bandit.reset_mock()

    individual_semgrep.reset_mock()

    # Optimized implementation

    batch_result = security_agent(state)

    individual_bandit.assert_not_called()

    individual_semgrep.assert_not_called()

    assert batch_result == individual_result

    assert batch_result.get("errors", dict()) == dict()

    issues = batch_result["security_issues"]

    assert len(issues) == 1

    assert issues[0].rule_id == "SEC001"

    assert "AST, Bandit, Semgrep" in (
        issues[0].evidence
    )


@pytest.mark.parametrize(
    "enabled",
    [False, True]
)
def test_workflow_security_batch_option(
    tmp_path,
    enabled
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
                security_batch=enabled
            )

    assert result["security_batch"] is enabled

    assert result["use_llm"] is False

    fake_graph.invoke.assert_called_once()