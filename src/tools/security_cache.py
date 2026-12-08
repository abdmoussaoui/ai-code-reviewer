import hashlib
import json
import sys

from collections import OrderedDict
from importlib import metadata
from pathlib import Path
from threading import RLock

from src.tools import security_batch_tools

from src.tools.security_batch_tools import (
    BatchScanError,
    prepare_targets
)


CACHE_SCHEMA_VERSION = 1

DEFAULT_MAX_ENTRIES = 32

DEFAULT_MAX_BYTES = 8 * 1024 * 1024


def compute_file_hash(file_path):

    digest = hashlib.sha256()

    with Path(file_path).open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            digest.update(chunk)

    return digest.hexdigest()


def build_cache_key(tool_name, root, files):

    packages = {
        "Bandit": "bandit",
        "Semgrep": "semgrep"
    }

    if tool_name not in packages:

        raise ValueError(
            "Unsupported security tool."
        )

    root = Path(root).resolve()

    targets = prepare_targets(
        root,
        files
    )

    tool_version = metadata.version(
        packages[tool_name]
    )

    file_fingerprints = tuple(
        (
            name,
            str(path),
            compute_file_hash(path)
        )
        for path, name in targets.items()
    )

    config_fingerprint = None

    if tool_name == "Semgrep":

        config = (
            security_batch_tools.PROJECT_ROOT
            / "rules"
            / "security.yml"
        ).resolve()

        config_fingerprint = (
            str(config),
            compute_file_hash(config)
        )

    return (
        CACHE_SCHEMA_VERSION,
        tool_name,
        tool_version,
        str(Path(sys.executable).resolve()),
        sys.version,
        str(root),
        config_fingerprint,
        file_fingerprints
    )


def validate_batch_result(result, files):

    if not isinstance(result, dict):

        raise BatchScanError(
            "Invalid cache candidate."
        )

    if set(result) != set(files):

        raise BatchScanError(
            "Incomplete cache candidate."
        )

    for issues in result.values():

        if not isinstance(issues, list):

            raise BatchScanError(
                "Invalid finding list."
            )

        if not all(
            isinstance(issue, dict)
            for issue in issues
        ):

            raise BatchScanError(
                "Invalid security finding."
            )


class BatchScanCache:

    def __init__(
        self,
        max_entries=DEFAULT_MAX_ENTRIES,
        max_bytes=DEFAULT_MAX_BYTES
    ):

        if max_entries <= 0 or max_bytes <= 0:

            raise ValueError(
                "Cache limits must be positive."
            )

        self.max_entries = max_entries

        self.max_bytes = max_bytes

        self._entries = OrderedDict()

        self._size_bytes = 0

        self._lock = RLock()

    def __len__(self):

        with self._lock:

            return len(self._entries)

    @property
    def size_bytes(self):

        with self._lock:

            return self._size_bytes

    def clear(self):

        with self._lock:

            self._entries.clear()

            self._size_bytes = 0

    def _get(self, key):

        with self._lock:

            if key not in self._entries:

                return None

            payload = self._entries[key]

            # Mark as recently used

            self._entries.move_to_end(key)

        # Return an independent result

        return json.loads(payload)

    def _put(self, key, result):

        payload = json.dumps(
            result,
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")

        payload_size = len(payload)

        # Do not cache oversized results

        if payload_size > self.max_bytes:

            return

        with self._lock:

            if key in self._entries:

                previous = self._entries.pop(key)

                self._size_bytes -= len(previous)

            while (
                len(self._entries) >= self.max_entries
                or
                self._size_bytes + payload_size
                > self.max_bytes
            ):

                _, removed = (
                    self._entries.popitem(last=False)
                )

                self._size_bytes -= len(removed)

            self._entries[key] = payload

            self._size_bytes += payload_size

    def get_or_scan(
        self,
        tool_name,
        root,
        files,
        scanner
    ):

        files = [
            str(file).replace("\\", "/")
            for file in files
        ]

        if not files:

            return dict()

        # 1. Compute the content-based key

        try:

            key_before = build_cache_key(
                tool_name,
                root,
                files
            )

        except (
            OSError,
            metadata.PackageNotFoundError
        ):

            # Cache unavailable:
            # execute the original scanner

            result = scanner(root, files)

            validate_batch_result(result, files)

            return result

        # 2. Search for an existing result

        cached = self._get(key_before)

        if cached is not None:

            return cached

        # 3. Cache miss: execute the scanner

        result = scanner(root, files)

        validate_batch_result(
            result,
            files
        )

        # 4. Check that inputs remained unchanged

        try:

            key_after = build_cache_key(
                tool_name,
                root,
                files
            )

        except (
            OSError,
            metadata.PackageNotFoundError
        ):

            raise BatchScanError(
                "Unable to revalidate scan inputs."
            ) from None

        if key_before != key_after:

            raise BatchScanError(
                "Scan inputs changed during analysis."
            )

        # 5. Store only complete successful results

        self._put(
            key_before,
            result
        )

        return result


SECURITY_SCAN_CACHE = BatchScanCache()