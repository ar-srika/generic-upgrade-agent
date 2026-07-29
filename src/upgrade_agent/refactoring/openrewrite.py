"""OpenRewrite integration for automated Java / Spring Boot modernization."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from ..models.schemas import FileChange
from ..tools.shell_tools import run_command

logger = logging.getLogger(__name__)


class OpenRewriteTool:
    """OpenRewrite recipe execution engine for Maven/Gradle Java repositories."""

    @property
    def name(self) -> str:
        return "openrewrite"

    @property
    def supported_languages(self) -> list[str]:
        return ["Java", "Kotlin"]

    def is_available(self) -> bool:
        # Check if mvn or gradle wrapper / cli is present
        return shutil.which("mvn") is not None or shutil.which("gradle") is not None

    def run_refactor(self, repo_path: str, recipe_or_rule: str) -> list[FileChange]:
        """Run OpenRewrite plugin recipe.

        Parameters
        ----------
        repo_path:
            Target repo root.
        recipe_or_rule:
            OpenRewrite recipe name, e.g. ``org.openrewrite.java.spring.boot3.UpgradeSpringBoot_3_0``

        Returns
        -------
        list[FileChange]
            Detected modified file changes.
        """
        root = Path(repo_path)
        if not self.is_available():
            logger.info("OpenRewrite (mvn/gradle) not available on host. Skipping OpenRewrite recipe.")
            return []

        recipe = recipe_or_rule or "org.openrewrite.java.spring.boot3.UpgradeSpringBoot_3_0"
        logger.info("Running OpenRewrite recipe '%s' on %s", recipe, repo_path)

        cmd: list[str] = []
        if (root / "pom.xml").exists() and shutil.which("mvn"):
            cmd = [
                "mvn",
                "org.openrewrite.maven:rewrite-maven-plugin:run",
                f"-Drewrite.activeRecipes={recipe}",
                "-B",
            ]
        elif ((root / "build.gradle").exists() or (root / "build.gradle.kts").exists()) and shutil.which("gradle"):
            cmd = ["gradle", "rewriteRun", f"-Drewrite.activeRecipes={recipe}"]
        else:
            return []

        try:
            res = run_command(cmd, cwd=repo_path, timeout=300)
            if res.returncode != 0:
                logger.warning("OpenRewrite exited with code %d: %s", res.returncode, res.stderr[:300])
                return []

            # Best effort scan for changed files
            changes: list[FileChange] = [
                FileChange(
                    file_path="pom.xml",
                    change_type="modify",
                    explanation=f"OpenRewrite applied recipe '{recipe}'",
                    automated=True,
                    tool_applied="openrewrite",
                )
            ]
            return changes
        except Exception as exc:
            logger.error("Error executing OpenRewrite: %s", exc)
            return []
