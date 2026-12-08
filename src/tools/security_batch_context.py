import logging

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from pathlib import Path

from src.tools import security_batch_tools

from src.tools.security_cache import (
    SECURITY_SCAN_CACHE
)

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

logger = logging.getLogger(__name__)

MAX_BATCH_FILES = 32
MAX_SECURITY_WORKERS = 2

_BATCH_RESULTS = ContextVar(
    "security_batch_results",
    default=None
)


def build_scan_plan(state):

    base = Path(state["base_path"]).resolve()

    head = Path(state["head_path"]).resolve()

    if not base.is_dir() or not head.is_dir():

        raise ValueError(
            "Invalid review directories"
        )

    before_files = []

    after_files = []

    changed_files = sorted(
        set(state.get("changed_files", []))
    )

    for file in changed_files:

        relative = Path(
            file.replace("\\", "/")
        )

        if relative.is_absolute():

            raise ValueError(
                "Expected a relative path"
            )

        if relative.suffix != ".py":
            continue

        before_path = (
            base / relative
        ).resolve()

        after_path = (
            head / relative
        ).resolve()

        if (
            not before_path.is_relative_to(base)
            or not after_path.is_relative_to(head)
        ):

            raise ValueError(
                "Source path outside review directories"
            )

        # Deleted files do not introduce new findings

        if not after_path.is_file():
            continue

        after_files.append(
            relative.as_posix()
        )

        # A new file has no previous version

        if before_path.is_file():

            before_files.append(
                relative.as_posix()
            )

    return [
        (base, before_files),
        (head, after_files)
    ]



#
def scan_security_batch(
    tool_name,
    scanner,
    root,
    chunk,
    use_cache
):

    try:

        if use_cache:

            grouped = SECURITY_SCAN_CACHE.get_or_scan(
                tool_name,
                root,
                chunk,
                scanner
            )

        else:

            grouped = scanner(
                root,
                chunk
            )

        # Validate batch results

        if not isinstance(grouped, dict):

            raise TypeError(
                "Invalid batch results"
            )

        if set(grouped) != set(chunk):

            raise ValueError(
                "Incomplete batch results"
            )

        pending = dict()

        for file, issues in grouped.items():

            if not isinstance(issues, list):

                raise TypeError(
                    "Invalid finding list"
                )

            if not all(
                isinstance(issue, dict)
                for issue in issues
            ):

                raise TypeError(
                    "Invalid finding"
                )

            path = (root / file).resolve()

            pending[(tool_name, path)] = issues

        return pending

    except Exception as error:

        logger.warning(
            "Batch %s failed (%s); "
            "using individual scans.",
            tool_name,
            type(error).__name__
        )

        return dict()
def prepare_batch_results(state):

    results = dict()

    plan = build_scan_plan(state)

    use_cache = (
        state.get("security_cache") is True
    )

    use_parallel = (
        state.get("security_parallel") is True
    )

    tools = [
        (
            "Bandit",
            security_batch_tools.scan_bandit_batch
        ),
        (
            "Semgrep",
            security_batch_tools.scan_semgrep_batch
        )
    ]

    with ExitStack() as stack:

        executor = None

        if use_parallel:

            executor = stack.enter_context(
                ThreadPoolExecutor(
                    max_workers=MAX_SECURITY_WORKERS,
                    thread_name_prefix="security"
                )
            )

        for root, files in plan:

            for start in range(
                0,
                len(files),
                MAX_BATCH_FILES
            ):

                chunk = files[
                    start:start + MAX_BATCH_FILES
                ]

                if executor is None:

                    # Sequential execution

                    for tool_name, scanner in tools:

                        pending = scan_security_batch(
                            tool_name,
                            scanner,
                            root,
                            chunk,
                            use_cache
                        )

                        results.update(pending)

                else:

                    # Concurrent execution

                    futures = []

                    for tool_name, scanner in tools:

                        future = executor.submit(
                            scan_security_batch,
                            tool_name,
                            scanner,
                            root,
                            chunk,
                            use_cache
                        )

                        futures.append(future)

                    # Wait for both tools before
                    # processing the next batch

                    for future in futures:

                        pending = future.result()

                        results.update(pending)

    return results


@contextmanager
def security_batch_context(state):

    results = None

    if state.get("security_batch") is True:

        try:

            results = prepare_batch_results(
                state
            )

        except Exception as error:

            logger.warning(
                "Batch preparation failed (%s); "
                "using individual scans.",
                type(error).__name__
            )

    token = _BATCH_RESULTS.set(results)

    try:

        yield

    finally:

        # Restore the previous execution context

        _BATCH_RESULTS.reset(token)


def get_security_tool_results(
    tool_name,
    file_path,
    individual_scanner
):

    results = _BATCH_RESULTS.get()

    if results is not None:

        path = Path(file_path).resolve()

        key = (tool_name, path)

        if key in results:

            # Protect stored findings from mutation

            return deepcopy(results[key])

    # Original analysis or fallback

    return individual_scanner(file_path)