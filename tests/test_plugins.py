"""Tests for the plugin architecture and stack plugins."""

from __future__ import annotations

from pathlib import Path

from upgrade_agent.plugins import StackPlugin, get_registry
from upgrade_agent.plugins.java.plugin import Plugin as JavaPlugin
from upgrade_agent.plugins.nodejs.plugin import Plugin as NodePlugin
from upgrade_agent.plugins.python.plugin import Plugin as PythonPlugin


class TestPluginSystem:
    def test_registry_loads_builtins(self) -> None:
        registry = get_registry()
        assert "python" in registry.plugin_names
        assert "java" in registry.plugin_names
        assert "nodejs" in registry.plugin_names

    def test_python_plugin_detection(self, sample_python_repo: str) -> None:
        plugin = PythonPlugin()
        assert plugin.detect(sample_python_repo) is True
        deps = plugin.extract_dependencies(sample_python_repo)
        assert len(deps) > 0
        vers = plugin.extract_framework_versions(sample_python_repo)
        assert isinstance(vers, dict)

    def test_java_plugin_detection(self, sample_java_repo: str) -> None:
        plugin = JavaPlugin()
        assert plugin.detect(sample_java_repo) is True
        deps = plugin.extract_dependencies(sample_java_repo)
        assert len(deps) > 0
        vers = plugin.extract_framework_versions(sample_java_repo)
        assert "spring-boot" in vers

    def test_nodejs_plugin_detection(self, sample_node_repo: str) -> None:
        plugin = NodePlugin()
        assert plugin.detect(sample_node_repo) is True
        deps = plugin.extract_dependencies(sample_node_repo)
        assert len(deps) > 0
        vers = plugin.extract_framework_versions(sample_node_repo)
        assert "react" in vers or "express" in vers
