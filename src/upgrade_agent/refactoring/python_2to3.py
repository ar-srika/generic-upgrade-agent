"""Python 2to3 / lib2to3 migration refactoring tool."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from ..models.schemas import FileChange
from ..tools.shell_tools import run_command

logger = logging.getLogger(__name__)


class Python2to3Tool:
    """Python 2 to 3 automated refactoring tool."""

    @property
    def name(self) -> str:
        return "2to3"

    @property
    def supported_languages(self) -> list[str]:
        return ["Python"]

    def is_available(self) -> bool:
        return shutil.which("2to3") is not None

    def run_refactor(self, repo_path: str, recipe_or_rule: str = "all") -> list[FileChange]:
        root = Path(repo_path)
        if not self.is_available():
            logger.info("2to3 command not found on PATH. Skipping 2to3 refactoring.")
            return []

        logger.info("Running 2to3 on Python codebase: %s", repo_path)
        cmd = ["2to3", "-w", "--no-diffs", str(root)]

        try:
            res = run_command(cmd, cwd=repo_path, timeout=120)
            changes: list[FileChange] = []
            for line in (res.stdout or "").splitlines():
                if "Refactoring " in line:
                    file_p = line.replace("Refactoring ", "").strip()
                    try:
                        rel = str(Path(file_p).relative_to(root))
                        changes.append(
                            FileChange(
                                file_path=rel,
                                change_type="modify",
                                explanation="Automated Python 2 to 3 refactoring via 2to3 tool",
                                automated=True,
                                tool_applied="2to3",
                            )
                        )
                    except ValueError:
                        pass
            return changes
        except Exception as exc:
            logger.error("Error executing 2to3: %s", exc)
            return []
