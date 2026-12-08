from tempfile import TemporaryDirectory
from pathlib import Path

from src.tools.github_tools import (
    get_pull_request_info,
    get_merge_base_sha,
    download_commit_archive,
    extract_python_archive
)


def main():

    url = "https://github.com/psf/requests/pull/7441"

    info = get_pull_request_info(url)

    merge_base = get_merge_base_sha(info)

    before_zip = download_commit_archive(
        info, merge_base
    )

    after_zip = download_commit_archive(
        info, info["head_sha"]
    )

    with TemporaryDirectory() as temp:

        root = Path(temp)

        before = extract_python_archive(
            before_zip, root / "before"
        )

        after = extract_python_archive(
            after_zip, root / "after"
        )

        before_files = list(before.rglob("*.py"))
        after_files = list(after.rglob("*.py"))

        print("=" * 60)
        print("GITHUB SOURCE EXTRACTION")
        print("=" * 60)

        print("Repository:", info["repository"])
        print("Pull Request:", info["number"])

        print("Before Python files:", len(before_files))
        print("After Python files:", len(after_files))

        assert before_files
        assert after_files

        print("Extraction: SUCCESS")

    print("Temporary directories cleaned:", not root.exists())


if __name__ == "__main__":
    main()