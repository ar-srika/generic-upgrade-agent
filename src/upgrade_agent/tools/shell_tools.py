"""Safe subprocess execution utilities for shell-based tools."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

# Commands that are never allowed to run
_BLOCKED_COMMANDS = frozenset({"rm", "del", "format", "mkfs", "dd", "shutdown", "reboot"})


class ShellCommandError(RuntimeError):
    """Raised when a shell command exits with a non-zero code."""

    def __init__(self, cmd: list[str], returncode: int, stderr: str) -> None:
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(
            f"Command {cmd!r} exited with code {returncode}.\nstderr: {stderr[:500]}"
        )


def run_command(
    cmd: list[str],
    cwd: str | Path | None = None,
    timeout: int = 120,
    capture_output: bool = True,
    raise_on_error: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a shell command safely.

    Parameters
    ----------
    cmd:
        Command tokens (no shell=True; each token is a separate list element).
    cwd:
        Working directory for the subprocess.
    timeout:
        Maximum execution time in seconds.
    capture_output:
        If ``True``, stdout and stderr are captured and returned.
    raise_on_error:
        If ``True``, raise :class:`ShellCommandError` on non-zero exit.
    env:
        Optional environment variable overrides.

    Returns
    -------
    subprocess.CompletedProcess
        The completed process result.

    Raises
    ------
    ValueError
        If the command is in the blocked list.
    ShellCommandError
        If ``raise_on_error=True`` and the process exits non-zero.
    """
    if not cmd:
        raise ValueError("cmd must be a non-empty list")

    base = cmd[0].lower().split(os.sep)[-1] if os.sep in cmd[0] else cmd[0].lower()  # noqa: F821
    if base in _BLOCKED_COMMANDS:
        raise ValueError(f"Command '{cmd[0]}' is blocked for safety reasons.")

    logger.debug("Running: %s (cwd=%s)", " ".join(cmd), cwd)

    result = subprocess.run(  # noqa: S603
        cmd,
        cwd=str(cwd) if cwd else None,
        timeout=timeout,
        capture_output=capture_output,
        text=True,
        env=env,
    )

    if result.returncode != 0:
        logger.warning(
            "Command %r returned exit code %d.\nstderr: %s",
            cmd,
            result.returncode,
            result.stderr[:300],
        )
        if raise_on_error:
            raise ShellCommandError(cmd, result.returncode, result.stderr)

    return result


import os  # noqa: E402 — imported here to avoid reference in module-level code above


def detect_test_command(repo_path: str) -> list[str] | None:
    """Auto-detect the appropriate test command for a repository.

    Returns ``None`` if no recognisable test setup is found.
    """
    root = Path(repo_path)

    # Python
    if (root / "pytest.ini").exists() or (root / "pyproject.toml").exists():
        return ["python", "-m", "pytest", "--tb=short", "-q"]
    if (root / "setup.py").exists():
        return ["python", "setup.py", "test"]

    # Node.js
    pkg = root / "package.json"
    if pkg.exists():
        import json

        try:
            data = json.loads(pkg.read_text())
            scripts: dict[str, str] = data.get("scripts", {})
            if "test" in scripts:
                return ["npm", "test"]
        except (OSError, json.JSONDecodeError):
            pass

    # Maven
    if (root / "pom.xml").exists():
        return ["mvn", "test", "-B", "-q"]

    # Gradle
    if (root / "gradlew").exists():
        return ["./gradlew", "test"]
    if (root / "build.gradle").exists():
        return ["gradle", "test"]

    # Go
    if (root / "go.mod").exists():
        return ["go", "test", "./..."]

    # Rust
    if (root / "Cargo.toml").exists():
        return ["cargo", "test"]

    # Ruby
    if (root / "Rakefile").exists():
        return ["rake", "test"]

    return None
