"""RefactoringTool Protocol — interface for external automated refactoring tools."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from ..models.schemas import FileChange


@runtime_checkable
class RefactoringTool(Protocol):
    """Protocol for refactoring engine integrations (OpenRewrite, 2to3, ESLint)."""

    @property
    def name(self) -> str:
        """Tool name: ``openrewrite`` | ``2to3`` | ``eslint``"""
        ...

    @property
    def supported_languages(self) -> list[str]:
        """Supported languages."""
        ...

    def is_available(self) -> bool:
        """Return True if the underlying CLI/executable is installed."""
        ...

    def run_refactor(self, repo_path: str, recipe_or_rule: str) -> list[FileChange]:
        """Apply refactoring recipe/rule and return produced file changes."""
        ...
