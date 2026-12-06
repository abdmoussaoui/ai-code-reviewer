import re
import requests
from io import BytesIO
from zipfile import is_zipfile
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile
import shutil
import stat

from contextlib import contextmanager
from tempfile import TemporaryDirectory

def parse_pull_request_url(url):

    pattern = (
        r"https://github\.com/"
        r"([a-zA-Z0-9-]+)/"
        r"([a-zA-Z0-9_.-]+)/"
        r"pull/([1-9][0-9]*)/?"
    )

    match = re.fullmatch(pattern, url.strip())

    if not match:
        raise ValueError("Invalid GitHub Pull Request URL.")

    owner, repo, number = match.groups()

    return owner, repo, int(number)


def get_pull_request_info(url):

    owner, repo, number = parse_pull_request_url(url)

    api_url = (
        f"https://api.github.com/repos/"
        f"{owner}/{repo}/pulls/{number}"
    )

    response = requests.get(
        api_url,
        headers={
            "Accept": "application/vnd.github+json"
        },
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    return {
        "owner": owner,
        "repository": repo,
        "number": number,
        "title": data["title"],
        "state": data["state"],
        "base_branch": data["base"]["ref"],
        "head_branch": data["head"]["ref"],
        "base_sha": data["base"]["sha"],
        "head_sha": data["head"]["sha"],
        "changed_files": data["changed_files"]
    }


def get_merge_base_sha(pr_info):

    owner = pr_info["owner"]
    repo = pr_info["repository"]

    base_sha = pr_info["base_sha"]
    head_sha = pr_info["head_sha"]

    api_url = (
        f"https://api.github.com/repos/{owner}/{repo}"
        f"/compare/{base_sha}...{head_sha}"
    )

    response = requests.get(
        api_url,
        headers={
            "Accept": "application/vnd.github+json"
        },
        params={"per_page": 1},
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    return data["merge_base_commit"]["sha"]



def download_commit_archive(pr_info, commit_sha):

    owner = pr_info["owner"]
    repo = pr_info["repository"]

    if not re.fullmatch(r"[a-fA-F0-9]{40}", commit_sha):
        raise ValueError("Invalid commit SHA.")

    api_url = (
        f"https://api.github.com/repos/{owner}/{repo}"
        f"/zipball/{commit_sha}"
    )

    max_size = 30 * 1024 * 1024

    archive = bytearray()

    with requests.get(
        api_url,
        headers={
            "Accept": "application/vnd.github+json"
        },
        stream=True,
        timeout=(10, 60)
    ) as response:

        response.raise_for_status()

        for chunk in response.iter_content(chunk_size=65536):

            if len(archive) + len(chunk) > max_size:
                raise ValueError("Archive exceeds 30 MB.")

            archive.extend(chunk)

    if not is_zipfile(BytesIO(archive)):
        raise ValueError("Invalid ZIP archive.")

    return bytes(archive)

def extract_python_archive(archive_bytes, destination):

    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=False)

    max_files = 10000
    max_size = 100 * 1024 * 1024

    total_size = 0

    with ZipFile(BytesIO(archive_bytes)) as archive:

        entries = archive.infolist()

        if len(entries) > max_files:
            raise ValueError("Too many archive entries.")

        for entry in entries:

            if entry.is_dir():
                continue

            parts = entry.orig_filename.split("/")

            if not parts[-1].lower().endswith(".py"):
                continue

            if len(parts) < 2:
                raise ValueError("Invalid archive structure.")

            for part in parts:

                if (
                    part in ("", ".", "..")
                    or part.endswith((" ", "."))
                    or PureWindowsPath(part).is_reserved()
                    or re.search(r'[<>:"\\|?*\x00-\x1f]', part)
                    or part.lower() == ".git"
                ):
                    raise ValueError("Unsafe archive path.")

            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError("Symbolic links are not allowed.")

            total_size += entry.file_size

            if total_size > max_size:
                raise ValueError("Extraction exceeds 100 MB.")

            # Remove the GitHub root directory
            target = destination.joinpath(*parts[1:]).resolve()

            if not target.is_relative_to(destination):
                raise ValueError("Unsafe extraction path.")

            target.parent.mkdir(parents=True, exist_ok=True)

            with archive.open(entry) as source:
                with target.open("xb") as output:
                    shutil.copyfileobj(source, output)

    return destination



@contextmanager
def prepare_github_review(url):

    info = get_pull_request_info(url)

    merge_base = get_merge_base_sha(info)

    info["merge_base_sha"] = merge_base

    with TemporaryDirectory(prefix="ai-review-") as temp:

        root = Path(temp)

        before = extract_python_archive(
            download_commit_archive(info, merge_base),
            root / "before"
        )

        after = extract_python_archive(
            download_commit_archive(info, info["head_sha"]),
            root / "after"
        )

        yield info, before, after