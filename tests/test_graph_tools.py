"""Tests for dependency graph tools."""

from __future__ import annotations

from upgrade_agent.models.schemas import Dependency
from upgrade_agent.tools.graph_tools import build_dependency_graph


class TestGraphTools:
    def test_build_dependency_graph(self) -> None:
        deps = [
            Dependency(name="django", current_version="3.2.0", ecosystem="pip"),
            Dependency(name="requests", current_version="2.28.0", ecosystem="pip"),
            Dependency(name="django", current_version="5.0.0", ecosystem="pip"),  # Intentional duplicate version
        ]
        G, dot_str, conflicts = build_dependency_graph(deps)
        assert len(G.nodes) > 1
        assert "digraph DependencyGraph" in dot_str
        assert len(conflicts) > 0
        assert "django" in conflicts[0]
