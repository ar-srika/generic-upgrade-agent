"""Repository scanning utilities — language/framework/dependency detection with Plugin system integration."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from ..models.schemas import BuildTool, Dependency
from ..plugins import get_registry

logger = logging.getLogger(__name__)


def scan_repository(repo_path: str) -> dict[str, Any]:
    """Scan a repository directory using the plugin registry system.

    Parameters
    ----------
    repo_path:
        Absolute path to the repository root.

    Returns
    -------
    dict
        Structured metadata including languages, frameworks, framework_versions,
        build_tools, dependencies, total_files, total_lines, and active_plugins.
    """
    root = Path(repo_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Repository path does not exist or is not a directory: {root}")

    registry = get_registry()
    active_plugins = registry.detect_applicable(str(root))

    languages: list[str] = []
    build_tools: list[dict[str, str]] = []
    frameworks: list[str] = []
    framework_versions: dict[str, str] = {}
    dependencies: list[Dependency] = []
    active_plugin_names: list[str] = []

    # File and line counts
    total_files = 0
    total_lines = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d
            for d in dirnames
            if d
            not in {
                ".git",
                "node_modules",
                "__pycache__",
                ".venv",
                "venv",
                "env",
                ".idea",
                ".vscode",
                "dist",
                "build",
                "target",
                ".gradle",
            }
        ]

        for fname in filenames:
            total_files += 1
            fpath = Path(dirpath) / fname
            try:
                text = fpath.read_text(encoding="utf-8", errors="ignore")
                total_lines += text.count("\n")
            except OSError:
                pass

    # Run active plugins
    for plugin in active_plugins:
        active_plugin_names.append(plugin.name)
        for lang in plugin.supported_languages:
            if lang not in languages:
                languages.append(lang)

        # Extract dependencies & framework versions
        try:
            deps = plugin.extract_dependencies(str(root))
            dependencies.extend(deps)
        except Exception as exc:
            logger.warning("Error running plugin %s dependency extractor: %s", plugin.name, exc)

        try:
            fw_vers = plugin.extract_framework_versions(str(root))
            framework_versions.update(fw_vers)
            for fw in fw_vers.keys():
                if fw not in frameworks:
                    frameworks.append(fw)
        except Exception as exc:
            logger.warning("Error running plugin %s framework extractor: %s", plugin.name, exc)

        # Build tools mapping
        for indicator in plugin.file_indicators:
            if (root / indicator).exists():
                build_tools.append({"name": plugin.ecosystem.title(), "config_file": indicator})

    # Deduplicate dependencies
    seen_dep: set[tuple[str, str | None]] = set()
    dedup_deps: list[Dependency] = []
    for d in dependencies:
        key = (d.name.lower(), d.current_version)
        if key not in seen_dep:
            seen_dep.add(key)
            dedup_deps.append(d)

    return {
        "languages": languages,
        "frameworks": frameworks,
        "framework_versions": framework_versions,
        "build_tools": build_tools,
        "dependencies": dedup_deps,
        "total_files": total_files,
        "total_lines": total_lines,
        "active_plugins": active_plugin_names,
        "raw_metadata": {"active_plugins": active_plugin_names},
    }


def get_repo_size_mb(repo_path: str) -> float:
    """Return the on-disk size of the repository in megabytes."""
    total = 0
    for dirpath, dirnames, filenames in os.walk(repo_path):
        dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules"}]
        for fname in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, fname))
            except OSError:
                pass
    return total / (1024 * 1024)
