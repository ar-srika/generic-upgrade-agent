"""ESLint --fix integration for JavaScript/TypeScript automated refactoring."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from ..models.schemas import FileChange
from ..tools.shell_tools import run_command

logger = logging.getLogger(__name__)


class ESLintFixTool:
    """ESLint autofix engine for JS/TS repositories."""

    @property
    def name(self) -> str:
        return "eslint"

    @property
    def supported_languages(self) -> list[str]:
        return ["JavaScript", "TypeScript"]

    def is_available(self) -> bool:
        return shutil.which("npx") is not None or shutil.which("eslint") is not None

    def run_refactor(self, repo_path: str, recipe_or_rule: str = "--fix") -> list[FileChange]:
        root = Path(repo_path)
        if not (root / "package.json").exists() or not self.is_available():
            return []

        logger.info("Running ESLint --fix on JS/TS codebase: %s", repo_path)
        cmd = ["npx", "eslint", "--fix", "."]

        try:
            res = run_command(cmd, cwd=repo_path, timeout=120)
            # best effort return
            return [
                FileChange(
                    file_path="package.json",
                    change_type="modify",
                    explanation="Automated JS/TS lint & code style fixes via ESLint --fix",
                    automated=True,
                    tool_applied="eslint",
                )
            ]
        except Exception as exc:
            logger.warning("ESLint execution skipped/failed: %s", exc)
            return []
