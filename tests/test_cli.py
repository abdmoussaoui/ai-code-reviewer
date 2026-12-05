
import pytest

from unittest.mock import Mock

from src import cli


def test_cli_default_configuration(
    monkeypatch,
    capsys
):

    reviewer = Mock(
        return_value=dict(
            final_report="Test review report",
            errors=dict()
        )
    )

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    code = cli.main([
        "--base", "before",
        "--head", "after"
    ])

    assert code == 0

    reviewer.assert_called_once_with(
        base_path="before",
        head_path="after",
        use_llm=False,
        execution_mode="feedback",
        security_batch=True,
        security_cache=False,
        security_parallel=False
    )

    assert "Test review report" in (
        capsys.readouterr().out
    )


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("individual", (False, False, False)),
        ("batch", (True, False, False)),
        ("cache", (True, True, False)),
        ("concurrent", (True, False, True)),
        ("combined", (True, True, True))
    ]
)
def test_cli_security_modes(
    monkeypatch,
    mode,
    expected
):

    reviewer = Mock(
        return_value=dict(
            final_report="Report",
            errors=dict()
        )
    )

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    code = cli.main([
        "--base", "before",
        "--head", "after",
        "--security-mode", mode
    ])

    assert code == 0

    kwargs = reviewer.call_args.kwargs

    actual = (
        kwargs["security_batch"],
        kwargs["security_cache"],
        kwargs["security_parallel"]
    )

    assert actual == expected


def test_cli_explicit_llm(
    monkeypatch
):

    reviewer = Mock(
        return_value=dict(
            final_report="Hybrid report"
        )
    )

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    code = cli.main([
        "--base", "before",
        "--head", "after",
        "--mode", "parallel",
        "--use-llm"
    ])

    assert code == 0

    kwargs = reviewer.call_args.kwargs

    assert kwargs["use_llm"] is True

    assert kwargs["execution_mode"] == "parallel"


def test_cli_missing_arguments(
    monkeypatch
):

    reviewer = Mock()

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    with pytest.raises(SystemExit) as error:

        cli.main([])

    assert error.value.code == 2

    reviewer.assert_not_called()


def test_cli_invalid_security_mode(
    monkeypatch
):

    reviewer = Mock()

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    with pytest.raises(SystemExit) as error:

        cli.main([
            "--base", "before",
            "--head", "after",
            "--security-mode", "unknown"
        ])

    assert error.value.code == 2

    reviewer.assert_not_called()


def test_cli_preparation_error(
    monkeypatch,
    capsys
):

    reviewer = Mock(
        side_effect=cli.ReviewPreparationError(
            "Sensitive internal information"
        )
    )

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    code = cli.main([
        "--base", "invalid",
        "--head", "after"
    ])

    captured = capsys.readouterr()

    assert code == 1

    assert "unable to prepare" in captured.err

    assert "Sensitive internal information" not in (
        captured.err
    )


def test_cli_incomplete_review(
    monkeypatch,
    capsys
):

    reviewer = Mock(
        return_value=dict(
            final_report="Partial report",
            errors=dict(
                security="RuntimeError"
            )
        )
    )

    monkeypatch.setattr(
        cli,
        "run_review",
        reviewer
    )

    code = cli.main([
        "--base", "before",
        "--head", "after"
    ])

    captured = capsys.readouterr()

    assert code == 1

    assert "Partial report" in captured.out

    assert "incomplete" in captured.err


def test_cli_missing_report(
    monkeypatch,
    capsys
):

    monkeypatch.setattr(
        cli,
        "run_review",
        Mock(return_value=dict())
    )

    code = cli.main([
        "--base", "before",
        "--head", "after"
    ])

    assert code == 1

    assert "no valid review report" in (
        capsys.readouterr().err
    )


def test_cli_unexpected_error(
    monkeypatch,
    capsys
):

    monkeypatch.setattr(
        cli,
        "run_review",
        Mock(
            side_effect=RuntimeError(
                "Sensitive internal details"
            )
        )
    )

    code = cli.main([
        "--base", "before",
        "--head", "after"
    ])

    captured = capsys.readouterr()

    assert code == 1

    assert "RuntimeError" in captured.err

    assert "Sensitive internal details" not in (
        captured.err
    )


def test_cli_interruption(
    monkeypatch,
    capsys
):

    monkeypatch.setattr(
        cli,
        "run_review",
        Mock(side_effect=KeyboardInterrupt)
    )

    code = cli.main([
        "--base", "before",
        "--head", "after"
    ])

    assert code == 130

    assert "interrupted" in (
        capsys.readouterr().err
    )
