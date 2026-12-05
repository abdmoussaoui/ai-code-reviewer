import pytest

from unittest.mock import Mock

from src.tools import (
    security_cache,
    security_batch_tools
)

from src.tools.security_cache import (
    BatchScanCache,
    BatchScanError
)


@pytest.fixture(autouse=True)
def fixed_tool_versions(monkeypatch):

    monkeypatch.setattr(
        security_cache.metadata,
        "version",
        lambda package: "1.0.0"
    )


@pytest.fixture
def source_file(tmp_path):

    path = tmp_path / "security.py"

    path.write_text(
        "x = 1\n",
        encoding="utf-8"
    )

    return path


def make_scanner():

    return Mock(
        side_effect=lambda root, files: {
            file: []
            for file in files
        }
    )


def test_cache_hit_and_isolation(
    tmp_path,
    source_file
):

    cache = BatchScanCache()

    scanner = Mock(
        return_value={
            "security.py": [
                {
                    "rule_id": "B307",
                    "severity": "medium",
                    "line": 1
                }
            ]
        }
    )

    first = cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    # Mutate the first returned result

    first["security.py"][0]["severity"] = "low"

    second = cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert second["security.py"][0][
        "severity"
    ] == "medium"

    scanner.assert_called_once()

    assert len(cache) == 1


def test_content_change_invalidates_cache(
    tmp_path,
    source_file
):

    cache = BatchScanCache()

    scanner = make_scanner()

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    source_file.write_text(
        "x = 2\n",
        encoding="utf-8"
    )

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert scanner.call_count == 2


def test_semgrep_config_change(
    tmp_path,
    source_file,
    monkeypatch
):

    rules = tmp_path / "rules"

    rules.mkdir()

    config = rules / "security.yml"

    config.write_text(
        "rules: []\n",
        encoding="utf-8"
    )

    monkeypatch.setattr(
        security_batch_tools,
        "PROJECT_ROOT",
        tmp_path
    )

    cache = BatchScanCache()

    scanner = make_scanner()

    cache.get_or_scan(
        "Semgrep",
        tmp_path,
        ["security.py"],
        scanner
    )

    cache.get_or_scan(
        "Semgrep",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert scanner.call_count == 1

    config.write_text(
        "rules: []\n# New configuration\n",
        encoding="utf-8"
    )

    cache.get_or_scan(
        "Semgrep",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert scanner.call_count == 2


def test_tool_version_change(
    tmp_path,
    source_file,
    monkeypatch
):

    cache = BatchScanCache()

    scanner = make_scanner()

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    monkeypatch.setattr(
        security_cache.metadata,
        "version",
        lambda package: "2.0.0"
    )

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert scanner.call_count == 2


def test_different_roots_are_isolated(
    tmp_path
):

    cache = BatchScanCache()

    scanner = make_scanner()

    for name in ["project_a", "project_b"]:

        root = tmp_path / name

        root.mkdir()

        (root / "security.py").write_text(
            "x = 1\n",
            encoding="utf-8"
        )

        cache.get_or_scan(
            "Bandit",
            root,
            ["security.py"],
            scanner
        )

    assert scanner.call_count == 2

    assert len(cache) == 2


def test_failed_scan_is_not_cached(
    tmp_path,
    source_file
):

    cache = BatchScanCache()

    scanner = Mock(
        side_effect=[
            RuntimeError("Simulated failure"),
            {"security.py": []}
        ]
    )

    with pytest.raises(RuntimeError):

        cache.get_or_scan(
            "Bandit",
            tmp_path,
            ["security.py"],
            scanner
        )

    assert len(cache) == 0

    result = cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["security.py"],
        scanner
    )

    assert result == {
        "security.py": []
    }

    assert scanner.call_count == 2

    assert len(cache) == 1


def test_incomplete_result_is_not_cached(
    tmp_path,
    source_file
):

    cache = BatchScanCache()

    scanner = Mock(
        return_value=dict()
    )

    with pytest.raises(
        BatchScanError,
        match="Incomplete"
    ):

        cache.get_or_scan(
            "Bandit",
            tmp_path,
            ["security.py"],
            scanner
        )

    assert len(cache) == 0


def test_lru_eviction(tmp_path):

    cache = BatchScanCache(
        max_entries=2
    )

    scanner = make_scanner()

    for name in ["a.py", "b.py", "c.py"]:

        (tmp_path / name).write_text(
            "x = 1\n",
            encoding="utf-8"
        )

    # Fill the cache

    for name in ["a.py", "b.py"]:

        cache.get_or_scan(
            "Bandit",
            tmp_path,
            [name],
            scanner
        )

    assert scanner.call_count == 2

    # Access A again: B becomes the oldest

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["a.py"],
        scanner
    )

    assert scanner.call_count == 2

    # Insert C: B must be evicted

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["c.py"],
        scanner
    )

    assert scanner.call_count == 3

    assert len(cache) == 2

    # A must still be cached

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["a.py"],
        scanner
    )

    assert scanner.call_count == 3

    # B must be scanned again

    cache.get_or_scan(
        "Bandit",
        tmp_path,
        ["b.py"],
        scanner
    )

    assert scanner.call_count == 4


def test_cache_byte_limit(
    tmp_path,
    source_file
):

    cache = BatchScanCache(
        max_bytes=10
    )

    scanner = make_scanner()

    for _ in range(2):

        cache.get_or_scan(
            "Bandit",
            tmp_path,
            ["security.py"],
            scanner
        )

    assert scanner.call_count == 2

    assert len(cache) == 0

    assert cache.size_bytes == 0


def test_input_change_during_scan(
    tmp_path,
    source_file
):

    cache = BatchScanCache()

    def modifying_scanner(root, files):

        source_file.write_text(
            "x = 999\n",
            encoding="utf-8"
        )

        return {
            "security.py": []
        }

    with pytest.raises(
        BatchScanError,
        match="changed during analysis"
    ):

        cache.get_or_scan(
            "Bandit",
            tmp_path,
            ["security.py"],
            modifying_scanner
        )

    assert len(cache) == 0


def test_empty_batch(tmp_path):

    cache = BatchScanCache()

    scanner = make_scanner()

    result = cache.get_or_scan(
        "Bandit",
        tmp_path,
        [],
        scanner
    )

    assert result == dict()

    scanner.assert_not_called()

    assert len(cache) == 0