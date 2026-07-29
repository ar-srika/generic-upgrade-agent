"""Tests for shell_tools utilities."""

from __future__ import annotations

import pytest

from upgrade_agent.tools.shell_tools import run_command, detect_test_command, ShellCommandError


class TestRunCommand:
    def test_successful_command(self) -> None:
        result = run_command(["python", "--version"])
        assert result.returncode == 0

    def test_captures_output(self) -> None:
        result = run_command(["python", "-c", "print('hello')"])
        assert "hello" in result.stdout

    def test_non_zero_exit_no_raise(self) -> None:
        result = run_command(["python", "-c", "import sys; sys.exit(1)"])
        assert result.returncode == 1

    def test_non_zero_exit_with_raise(self) -> None:
        with pytest.raises(ShellCommandError) as exc_info:
            run_command(
                ["python", "-c", "import sys; sys.exit(2)"],
                raise_on_error=True,
            )
        assert exc_info.value.returncode == 2

    def test_blocked_command_raises(self) -> None:
        with pytest.raises(ValueError, match="blocked"):
            run_command(["rm", "-rf", "/"])

    def test_empty_command_raises(self) -> None:
        with pytest.raises(ValueError):
            run_command([])


class TestDetectTestCommand:
    def test_python_repo_detected(self, sample_python_repo: str) -> None:
        cmd = detect_test_command(sample_python_repo)
        assert cmd is not None
        assert "pytest" in " ".join(cmd) or "python" in cmd[0]

    def test_java_repo_detected(self, sample_java_repo: str) -> None:
        cmd = detect_test_command(sample_java_repo)
        assert cmd is not None
        assert "mvn" in cmd[0] or "test" in cmd

    def test_node_repo_detected(self, sample_node_repo: str) -> None:
        cmd = detect_test_command(sample_node_repo)
        assert cmd is not None
        assert "npm" in cmd[0]

    def test_empty_repo_returns_none(self, empty_repo: str) -> None:
        cmd = detect_test_command(empty_repo)
        assert cmd is None
