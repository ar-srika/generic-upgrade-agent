"""Python stack plugin for Generic Upgrade Agent."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import toml

from ...models.schemas import Dependency
from ...tools.ast_tools import compute_cyclomatic_complexity

logger = logging.getLogger(__name__)


class Plugin:
    """Python stack plugin implementation."""

    @property
    def name(self) -> str:
        return "python"

    @property
    def ecosystem(self) -> str:
        return "pip"

    @property
    def file_indicators(self) -> list[str]:
        return [
            "requirements.txt",
            "requirements-dev.txt",
            "pyproject.toml",
            "Pipfile",
            "setup.py",
            "setup.cfg",
        ]

    @property
    def supported_languages(self) -> list[str]:
        return ["Python"]

    def detect(self, repo_path: str) -> bool:
        root = Path(repo_path)
        for ind in self.file_indicators:
            if (root / ind).exists():
                return True
        # Check if any .py files exist
        return any(root.rglob("*.py"))

    def extract_dependencies(self, repo_path: str) -> list[Dependency]:
        root = Path(repo_path)
        deps: list[Dependency] = []
        seen: set[str] = set()

        # Parse requirements.txt
        for req_name in ("requirements.txt", "requirements-dev.txt"):
            req_file = root / req_name
            if req_file.exists():
                try:
                    for line in req_file.read_text(encoding="utf-8").splitlines():
                        line = line.strip()
                        if not line or line.startswith("#") or line.startswith("-"):
                            continue
                        dep_name = line
                        ver = None
                        for sep in ("==", ">=", "<=", "~=", "!=", ">", "<"):
                            if sep in line:
                                dep_name, ver = line.split(sep, 1)
                                ver = ver.strip().split(",")[0]
                                break
                        dep_name = dep_name.strip()
                        if dep_name and dep_name.lower() not in seen:
                            seen.add(dep_name.lower())
                            deps.append(
                                Dependency(
                                    name=dep_name,
                                    current_version=ver,
                                    ecosystem="pip",
                                    dev_dependency="dev" in req_name,
                                )
                            )
                except OSError as exc:
                    logger.warning("Error reading %s: %s", req_file, exc)

        # Parse pyproject.toml
        pyproj = root / "pyproject.toml"
        if pyproj.exists():
            try:
                data = toml.loads(pyproj.read_text(encoding="utf-8"))
                raw_deps = (
                    data.get("project", {}).get("dependencies", [])
                    or data.get("tool", {}).get("poetry", {}).get("dependencies", {})
                )
                if isinstance(raw_deps, list):
                    for entry in raw_deps:
                        dep_name = entry
                        ver = None
                        for sep in (">=", "==", "~=", "!=", ">", "<"):
                            if sep in entry:
                                dep_name, ver = entry.split(sep, 1)
                                ver = ver.strip().split(",")[0]
                                break
                        dep_name = dep_name.strip()
                        if dep_name and dep_name.lower() not in seen:
                            seen.add(dep_name.lower())
                            deps.append(
                                Dependency(
                                    name=dep_name,
                                    current_version=ver,
                                    ecosystem="pip",
                                )
                            )
                elif isinstance(raw_deps, dict):
                    for dep_name, ver in raw_deps.items():
                        if dep_name and dep_name.lower() not in seen:
                            seen.add(dep_name.lower())
                            deps.append(
                                Dependency(
                                    name=dep_name,
                                    current_version=str(ver),
                                    ecosystem="pip",
                                )
                            )
            except Exception as exc:
                logger.warning("Error parsing pyproject.toml in Python plugin: %s", exc)

        return deps

    def extract_framework_versions(self, repo_path: str) -> dict[str, str]:
        deps = self.extract_dependencies(repo_path)
        versions: dict[str, str] = {}
        known_frameworks = {"django", "flask", "fastapi", "tornado", "celery", "sqlalchemy", "pydantic"}

        for d in deps:
            if d.name.lower() in known_frameworks and d.current_version:
                versions[d.name.lower()] = d.current_version

        # Check python version specification in pyproject.toml
        pyproj = Path(repo_path) / "pyproject.toml"
        if pyproj.exists():
            try:
                data = toml.loads(pyproj.read_text(encoding="utf-8"))
                req_py = data.get("project", {}).get("requires-python")
                if req_py:
                    versions["python"] = str(req_py)
            except Exception:
                pass

        return versions

    def compute_complexity(self, repo_path: str) -> list[dict[str, Any]]:
        root = Path(repo_path)
        results: list[dict[str, Any]] = []
        for py_file in root.rglob("*.py"):
            parts = py_file.parts
            if any(p in parts for p in {"__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build"}):
                continue
            try:
                source = py_file.read_text(encoding="utf-8", errors="ignore")
                cc = compute_cyclomatic_complexity(source)
                rel_path = str(py_file.relative_to(root))
                results.append({"file": rel_path, "complexity": cc})
            except OSError:
                pass
        return results

    def get_refactor_tools(self) -> list[str]:
        return ["2to3", "ruff_autofix"]
