"""Semgrep static analysis integration tool."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from ..models.schemas import SemgrepFinding, Severity
from .shell_tools import run_command

logger = logging.getLogger(__name__)


def is_semgrep_available() -> bool:
    """Check if `semgrep` executable is installed and available in PATH."""
    return shutil.which("semgrep") is not None


def run_semgrep(repo_path: str, timeout: int = 120) -> list[SemgrepFinding]:
    """Execute Semgrep static analysis rules on repository.

    Parameters
    ----------
    repo_path:
        Absolute path to target repo.
    timeout:
        Max timeout for command in seconds.

    Returns
    -------
    list[SemgrepFinding]
        List of findings formatted as `SemgrepFinding` models.
    """
    if not is_semgrep_available():
        logger.info("Semgrep is not installed on PATH. Skipping Semgrep analysis.")
        return []

    logger.info("Running Semgrep static analysis on: %s", repo_path)
    cmd = ["semgrep", "scan", "--json", "--quiet", "--config", "auto"]

    try:
        res = run_command(cmd, cwd=repo_path, timeout=timeout)
        if res.returncode != 0 and not res.stdout:
            return []

        data = json.loads(res.stdout)
        results = data.get("results", [])
        findings: list[SemgrepFinding] = []

        for item in results:
            path = item.get("path", "")
            start_line = item.get("start", {}).get("line", 0)
            check_id = item.get("check_id", "semgrep-finding")
            msg = item.get("extra", {}).get("message", "")
            raw_sev = item.get("extra", {}).get("severity", "WARNING").upper()

            sev = Severity.MEDIUM
            if raw_sev == "ERROR":
                sev = Severity.HIGH
            elif raw_sev == "INFO":
                sev = Severity.LOW

            findings.append(
                SemgrepFinding(
                    rule_id=check_id,
                    file_path=path,
                    line=start_line,
                    message=msg[:300],
                    severity=sev,
                    category=check_id.split(".")[0] if "." in check_id else "static_analysis",
                )
            )

        logger.info("Semgrep finished — found %d findings", len(findings))
        return findings

    except Exception as exc:
        logger.warning("Error running Semgrep: %s", exc)
        return []
