"""Dependency graph construction and version conflict detection using NetworkX."""

from __future__ import annotations

import logging
from typing import Any

import networkx as nx

from ..models.schemas import Dependency

logger = logging.getLogger(__name__)


def build_dependency_graph(dependencies: list[Dependency]) -> tuple[nx.DiGraph, str, list[str]]:
    """Build a NetworkX directed dependency graph and generate DOT representation.

    Parameters
    ----------
    dependencies:
        Extracted dependencies list.

    Returns
    -------
    tuple[nx.DiGraph, str, list[str]]
        - NetworkX DiGraph instance
        - Graphviz DOT string
        - List of detected dependency version conflict warnings
    """
    G = nx.DiGraph()

    # Root node representing repository
    G.add_node("Root", label="Repository Root", type="root")

    conflicts: list[str] = []
    seen_versions: dict[str, set[str]] = {}

    for dep in dependencies:
        pkg = dep.name.lower()
        ver = dep.current_version or "unknown"

        # Track version duplication/conflict
        if pkg not in seen_versions:
            seen_versions[pkg] = set()
        seen_versions[pkg].add(ver)

        node_id = f"{dep.name}@{ver}"
        G.add_node(
            node_id,
            label=f"{dep.name}\\n{ver}",
            package=dep.name,
            version=ver,
            ecosystem=dep.ecosystem,
            is_dev=dep.dev_dependency,
        )
        G.add_edge("Root", node_id)

    # Detect conflicts (multiple versions of same package)
    for pkg, vers in seen_versions.items():
        if len(vers) > 1:
            warn = f"Multiple versions of '{pkg}' detected: {', '.join(sorted(vers))}"
            conflicts.append(warn)

    # Convert to DOT string
    dot_lines = ["digraph DependencyGraph {", '  rankdir="LR";', '  node [shape=box, style=filled, fillcolor="#eef2ff", fontname="sans-serif"];']
    for n, data in G.nodes(data=True):
        label = data.get("label", n)
        if data.get("type") == "root":
            dot_lines.append(f'  "{n}" [label="{label}", fillcolor="#3b82f6", fontcolor="white", shape=ellipse];')
        elif data.get("is_dev"):
            dot_lines.append(f'  "{n}" [label="{label}", fillcolor="#f3f4f6"];')
        else:
            dot_lines.append(f'  "{n}" [label="{label}"];')

    for u, v in G.edges():
        dot_lines.append(f'  "{u}" -> "{v}";')

    dot_lines.append("}")
    dot_str = "\n".join(dot_lines)

    return G, dot_str, conflicts
