"""Plugin registry — auto-discovers and manages StackPlugin implementations."""

from __future__ import annotations

import importlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .base import StackPlugin

logger = logging.getLogger(__name__)

# Built-in plugin module paths (relative to this package)
_BUILTIN_PLUGINS: list[str] = [
    "upgrade_agent.plugins.python.plugin",
    "upgrade_agent.plugins.java.plugin",
    "upgrade_agent.plugins.nodejs.plugin",
]


class PluginRegistry:
    """Central registry of all available :class:`~upgrade_agent.plugins.base.StackPlugin` implementations.

    Usage::

        registry = PluginRegistry()
        registry.load_builtins()
        active = registry.detect_applicable(repo_path)
    """

    def __init__(self) -> None:
        self._plugins: dict[str, "StackPlugin"] = {}

    # ── Registration ──────────────────────────────────────────────────────────

    def register(self, plugin: "StackPlugin") -> None:
        """Register a plugin instance.  Overwrites if same name already registered."""
        self._plugins[plugin.name] = plugin
        logger.debug("Registered plugin: %s", plugin.name)

    def load_builtins(self) -> None:
        """Import and register all built-in plugins."""
        for module_path in _BUILTIN_PLUGINS:
            try:
                module = importlib.import_module(module_path)
                plugin_cls = getattr(module, "Plugin", None)
                if plugin_cls is None:
                    logger.warning("Plugin module %s has no 'Plugin' class", module_path)
                    continue
                self.register(plugin_cls())
            except ImportError as exc:
                logger.warning("Failed to load plugin %s: %s", module_path, exc)

    # ── Discovery ─────────────────────────────────────────────────────────────

    def detect_applicable(self, repo_path: str) -> list["StackPlugin"]:
        """Return all plugins that apply to the given repository (in registration order)."""
        return [p for p in self._plugins.values() if p.detect(repo_path)]

    def get(self, name: str) -> "StackPlugin | None":
        """Retrieve a plugin by name."""
        return self._plugins.get(name)

    @property
    def all_plugins(self) -> list["StackPlugin"]:
        return list(self._plugins.values())

    @property
    def plugin_names(self) -> list[str]:
        return list(self._plugins.keys())

    def __repr__(self) -> str:
        return f"PluginRegistry(plugins={self.plugin_names})"


# Module-level singleton — use this rather than instantiating your own.
_registry: PluginRegistry | None = None


def get_registry() -> PluginRegistry:
    """Return the global singleton :class:`PluginRegistry` with all builtins loaded."""
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
        _registry.load_builtins()
    return _registry
