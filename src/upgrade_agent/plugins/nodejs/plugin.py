"""NodeJS / JS / TS stack plugin for Generic Upgrade Agent."""

from __future__ import annotations

import json
import logging

from pathlib import Path
from typing import Any

from ...models.schemas import Dependency

logger = logging.getLogger(__name__)


class Plugin:
    """Node.js / JS / TS stack plugin implementation."""

    @property
    def name(self) -> str:
        return "nodejs"

    @property
    def ecosystem(self) -> str:
        return "npm"

    @property
    def file_indicators(self) -> list[str]:
        return [
            "package.json",
            "package-lock.json",
            "yarn.lock",
            "pnpm-lock.yaml",
        ]

    @property
    def supported_languages(self) -> list[str]:
        return ["JavaScript", "TypeScript"]

    def detect(self, repo_path: str) -> bool:
        root = Path(repo_path)
        for ind in self.file_indicators:
            if (root / ind).exists():
                return True
        return any(root.rglob("*.js")) or any(root.rglob("*.ts")) or any(root.rglob("*.jsx")) or any(root.rglob("*.tsx"))

    def extract_dependencies(self, repo_path: str) -> list[Dependency]:
        root = Path(repo_path)
        deps: list[Dependency] = []
        pkg_json = root / "package.json"

        if pkg_json.exists():
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8"))
                prod_deps = data.get("dependencies", {})
                for name, ver in prod_deps.items():
                    deps.append(
                        Dependency(
                            name=name,
                            current_version=str(ver).lstrip("^~>="),
                            ecosystem="npm",
                            dev_dependency=False,
                        )
                    )
                dev_deps = data.get("devDependencies", {})
                for name, ver in dev_deps.items():
                    deps.append(
                        Dependency(
                            name=name,
                            current_version=str(ver).lstrip("^~>="),
                            ecosystem="npm",
                            dev_dependency=True,
                        )
                    )
            except Exception as exc:
                logger.warning("Error parsing package.json in Node plugin: %s", exc)

        return deps

    def extract_framework_versions(self, repo_path: str) -> dict[str, str]:
        deps = self.extract_dependencies(repo_path)
        versions: dict[str, str] = {}

        target_frameworks = {
            "react": "react",
            "next": "next",
            "vue": "vue",
            "nuxt": "nuxt",
            "@angular/core": "angular",
            "express": "express",
            "nest": "@nestjs/core",
        }

        dep_map = {d.name.lower(): d.current_version for d in deps if d.current_version}

        for label, pkg in target_frameworks.items():
            if pkg.lower() in dep_map:
                versions[label] = dep_map[pkg.lower()]

        # Node version engine check
        pkg_json = Path(repo_path) / "package.json"
        if pkg_json.exists():
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8"))
                node_engine = data.get("engines", {}).get("node")
                if node_engine:
                    versions["node"] = str(node_engine)
            except Exception:
                pass

        return versions

    def compute_complexity(self, repo_path: str) -> list[dict[str, Any]]:
        root = Path(repo_path)
        results: list[dict[str, Any]] = []

        exts = {".js", ".ts", ".jsx", ".tsx"}
        for js_file in root.rglob("*"):
            if js_file.suffix not in exts:
                continue
            parts = js_file.parts
            if any(p in parts for p in {"node_modules", "dist", "build", ".next", "coverage"}):
                continue
            try:
                content = js_file.read_text(encoding="utf-8", errors="ignore")
                keywords = ["if ", "if(", "else if", "for ", "for(", "while ", "while(", "catch ", "switch ", "&&", "||", " ? "]
                cc = 1 + sum(content.count(kw) for kw in keywords)
                rel_path = str(js_file.relative_to(root))
                results.append({"file": rel_path, "complexity": cc})
            except OSError:
                pass

        return results

    def get_refactor_tools(self) -> list[str]:
        return ["eslint_autofix", "angular_schematics"]
