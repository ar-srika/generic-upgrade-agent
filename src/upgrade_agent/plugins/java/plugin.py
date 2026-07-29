"""Java stack plugin for Generic Upgrade Agent."""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from ...models.schemas import Dependency

logger = logging.getLogger(__name__)


class Plugin:
    """Java / JVM stack plugin implementation."""

    @property
    def name(self) -> str:
        return "java"

    @property
    def ecosystem(self) -> str:
        return "maven"

    @property
    def file_indicators(self) -> list[str]:
        return [
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "settings.gradle",
        ]

    @property
    def supported_languages(self) -> list[str]:
        return ["Java", "Kotlin", "Scala"]

    def detect(self, repo_path: str) -> bool:
        root = Path(repo_path)
        for ind in self.file_indicators:
            if (root / ind).exists():
                return True
        return any(root.rglob("*.java")) or any(root.rglob("*.kt"))

    def extract_dependencies(self, repo_path: str) -> list[Dependency]:
        root = Path(repo_path)
        deps: list[Dependency] = []

        # Parse pom.xml
        pom = root / "pom.xml"
        if pom.exists():
            try:
                tree = ET.parse(pom)
                pom_root = tree.getroot()
                # strip namespace
                ns = ""
                if pom_root.tag.startswith("{"):
                    ns = pom_root.tag.split("}")[0] + "}"

                for dep_elem in pom_root.findall(f".//{ns}dependency"):
                    group = dep_elem.find(f"{ns}groupId")
                    artifact = dep_elem.find(f"{ns}artifactId")
                    ver_elem = dep_elem.find(f"{ns}version")
                    scope_elem = dep_elem.find(f"{ns}scope")

                    if group is not None and artifact is not None:
                        name = f"{group.text}:{artifact.text}"
                        version = ver_elem.text if ver_elem is not None else None
                        is_dev = scope_elem is not None and scope_elem.text in ("test", "provided")
                        deps.append(
                            Dependency(
                                name=name,
                                current_version=version,
                                ecosystem="maven",
                                dev_dependency=is_dev,
                            )
                        )
            except Exception as exc:
                logger.warning("Error parsing pom.xml in Java plugin: %s", exc)

        # Parse build.gradle basic matching
        gradle = root / "build.gradle"
        if gradle.exists():
            try:
                content = gradle.read_text(encoding="utf-8", errors="ignore")
                matches = re.findall(r"['\"]([a-zA-Z0-9\._\-]+:[a-zA-Z0-9\._\-]+):?([a-zA-Z0-9\._\-]+)?['\"]", content)
                for group_artifact, ver in matches:
                    deps.append(
                        Dependency(
                            name=group_artifact,
                            current_version=ver if ver else None,
                            ecosystem="gradle",
                        )
                    )
            except Exception as exc:
                logger.warning("Error reading build.gradle in Java plugin: %s", exc)

        return deps

    def extract_framework_versions(self, repo_path: str) -> dict[str, str]:
        deps = self.extract_dependencies(repo_path)
        versions: dict[str, str] = {}

        for d in deps:
            if "spring-boot" in d.name and d.current_version:
                versions["spring-boot"] = d.current_version
            if "spring-framework" in d.name and d.current_version:
                versions["spring"] = d.current_version

        # Check Java version in pom.xml
        pom = Path(repo_path) / "pom.xml"
        if pom.exists():
            try:
                content = pom.read_text(encoding="utf-8", errors="ignore")
                java_ver_match = re.search(r"<java\.version>(.*?)</java\.version>", content)
                if java_ver_match:
                    versions["java"] = java_ver_match.group(1).strip()
            except Exception:
                pass

        return versions

    def compute_complexity(self, repo_path: str) -> list[dict[str, Any]]:
        root = Path(repo_path)
        results: list[dict[str, Any]] = []

        for java_file in root.rglob("*.java"):
            try:
                content = java_file.read_text(encoding="utf-8", errors="ignore")
                # Fast heuristic complexity calculation for Java
                decision_keywords = ["if ", "if(", "else if", "for ", "for(", "while ", "while(", "catch ", "switch "]
                cc = 1 + sum(content.count(kw) for kw in decision_keywords)
                rel_path = str(java_file.relative_to(root))
                results.append({"file": rel_path, "complexity": cc})
            except OSError:
                pass
        return results

    def get_refactor_tools(self) -> list[str]:
        return ["openrewrite"]
