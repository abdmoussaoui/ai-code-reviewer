import pytest

from io import BytesIO
from zipfile import ZipFile

from src.tools import github_tools


def make_zip(files):

    buffer = BytesIO()

    with ZipFile(buffer, "w") as archive:

        for name, content in files.items():
            archive.writestr(name, content)

    return buffer.getvalue()


def test_valid_pull_request_url():

    result = github_tools.parse_pull_request_url(
        "https://github.com/psf/requests/pull/7441"
    )

    assert result == ("psf", "requests", 7441)


@pytest.mark.parametrize("url", [
    "",
    "https://google.com",
    "https://github.com/psf/requests",
    "https://github.com/psf/requests/issues/7441"
])
def test_invalid_pull_request_url(url):

    with pytest.raises(ValueError):
        github_tools.parse_pull_request_url(url)


def test_extract_python_files(tmp_path):

    archive = make_zip({
        "repository/src/main.py": "print('hello')",
        "repository/README.md": "# Project"
    })

    destination = tmp_path / "before"

    result = github_tools.extract_python_archive(
        archive, destination
    )

    assert result == destination.resolve()
    assert (destination / "src/main.py").exists()
    assert not (destination / "README.md").exists()


@pytest.mark.parametrize("filename", [
    "repository/../../outside.py",
    "repository/../outside.py",
    "repository/folder\\outside.py",
    "repository/CON.py"
])
def test_unsafe_archive_path(tmp_path, filename):

    normalized = filename.replace("\\", "/")

    archive = make_zip({
        normalized: "print('test')"
    })

    if "\\" in filename:

        archive = archive.replace(
            normalized.encode("utf-8"),
            filename.encode("utf-8")
        )

    with pytest.raises(ValueError):

        github_tools.extract_python_archive(
            archive,
            tmp_path / "before"
        )

def test_invalid_commit_sha():

    info = {
        "owner": "psf",
        "repository": "requests"
    }

    with pytest.raises(ValueError):

        github_tools.download_commit_archive(
            info, "invalid-sha"
        )


def test_temporary_directory_cleanup(monkeypatch):

    info = {
        "owner": "test",
        "repository": "project",
        "head_sha": "b" * 40
    }

    archive = make_zip({
        "repository/main.py": "x = 1"
    })

    monkeypatch.setattr(
        github_tools,
        "get_pull_request_info",
        lambda url: info.copy()
    )

    monkeypatch.setattr(
        github_tools,
        "get_merge_base_sha",
        lambda data: "a" * 40
    )

    monkeypatch.setattr(
        github_tools,
        "download_commit_archive",
        lambda data, sha: archive
    )

    with github_tools.prepare_github_review(
        "https://github.com/test/project/pull/1"
    ) as (metadata, before, after):

        assert before.exists()
        assert after.exists()

        assert (before / "main.py").exists()
        assert (after / "main.py").exists()

        assert metadata["merge_base_sha"] == "a" * 40

    assert not before.exists()
    assert not after.exists()