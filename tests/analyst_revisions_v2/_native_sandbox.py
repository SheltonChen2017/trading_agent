"""Availability check for tests that actually start a native sandbox."""

# Capture the runner before fixtures replace process execution for worker tests.
from subprocess import DEVNULL, run

import pytest


def require_native_child_sandbox() -> None:
    """Run a harmless native probe before exercising the real child policy."""
    result = run(
        ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", "/usr/bin/true"],
        env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
        stdin=DEVNULL,
        capture_output=True,
        timeout=5,
        check=False,
    )
    if (result.returncode == 71 and not result.stdout
            and result.stderr == b"sandbox-exec: sandbox_apply: Operation not permitted\n"):
        pytest.skip("native sandbox application denied by the host")
    assert result.returncode == 0 and not result.stdout and not result.stderr
