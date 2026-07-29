"""StackPlugin Protocol — the interface every tech-stack plugin must implement."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from ..models.schemas import Dependency


@runtime_checkable
class StackPlugin(Protocol):
    """Structural interface for a tech-stack analysis plugin.

    Every plugin must implement all methods below.  Use
    :class:`~upgrade_agent.plugins.registry.PluginRegistry` to discover and
    load plugins at runtime.
    """

    @property
    def name(self) -> str:
        """Unique plugin name, e.g. ``"python"``, ``"java"``, ``"nodejs"``."""
        ...

    @property
    def ecosystem(self) -> str:
        """Package ecosystem identifier: ``"pip"``, ``"maven"``, ``"npm"`` …"""
        ...

    @property
    def file_indicators(self) -> list[str]:
        """File names whose presence in a repo signals this plugin applies.

        Examples: ``["pyproject.toml", "requirements.txt"]``.
        """
        ...

    @property
    def supported_languages(self) -> list[str]:
        """Human-readable language labels: ``["Python"]``, ``["Java", "Kotlin"]``."""
        ...

    def detect(self, repo_path: str) -> bool:
        """Return True if this plugin applies to the given repository."""
        ...

    def extract_dependencies(self, repo_path: str) -> list[Dependency]:
        """Parse all dependency manifests and return structured ``Dependency`` objects."""
        ...

    def extract_framework_versions(self, repo_path: str) -> dict[str, str]:
        """Return a mapping of framework/runtime name → detected version string.

        Example: ``{"django": "4.2.3", "python": "3.11"}``
        """
        ...

    def compute_complexity(self, repo_path: str) -> list[dict[str, Any]]:
        """Compute per-file complexity metrics.

        Returns a list of dicts with keys: ``file``, ``complexity`` (int),
        and optional extra metadata.
        """
        ...

    def get_refactor_tools(self) -> list[str]:
        """Return the names of refactoring tools applicable to this stack.

        Examples: ``["2to3"]``, ``["openrewrite"]``, ``["eslint"]``.
        """
        ...
