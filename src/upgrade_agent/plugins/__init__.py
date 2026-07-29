"""Plugins package."""

from .base import StackPlugin
from .registry import PluginRegistry, get_registry

__all__ = ["StackPlugin", "PluginRegistry", "get_registry"]
