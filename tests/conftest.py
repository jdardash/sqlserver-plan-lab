"""Skip the tests that run real SQL when the lab container is not up.

Three tests go through `docker exec` into `planlab-mssql`. On a machine where the
container is stopped they used to fail with a Docker error, which reads as a broken
repo in any run that covers several projects. They now skip with the command that
starts the container. On GitHub Actions (`GITHUB_ACTIONS` is set) nothing is skipped,
so a container that failed to start still fails the build. Not `CI`: the workspace
runner (`devx test`) sets CI=true for every repo, which turned a stopped container
into three failures again (2026-12-04).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lab.sqlcmd import CONTAINER

SKIP_REASON = (
    f"{CONTAINER} is not running; start it with `docker compose up -d`, "
    "then `python -m lab seed`"
)


def container_running() -> bool:
    try:
        p = subprocess.run(
            ["docker", "inspect", "--format", "{{.State.Running}}", CONTAINER],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0 and p.stdout.strip() == "true"


def pytest_configure(config):
    config.addinivalue_line("markers", "needs_db: runs real SQL in the lab container")


def pytest_collection_modifyitems(config, items):
    wanted = [item for item in items if "needs_db" in item.keywords]
    if not wanted or os.environ.get("GITHUB_ACTIONS") or container_running():
        return
    skip = pytest.mark.skip(reason=SKIP_REASON)
    for item in wanted:
        item.add_marker(skip)
