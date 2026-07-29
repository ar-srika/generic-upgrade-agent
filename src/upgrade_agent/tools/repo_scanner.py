"""Repository scanning utilities — language/framework/dependency detection."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import toml

logger = logging.getLogger(__name__)

# ─── Tech Stack Indicators ─────────────────────────────────────────────────────

#: Maps config filename → (language label, build-tool label, ecosystem)
STACK_INDICATORS: dict[str, tuple[str, str, str]] = {
    # JVM
    "pom.xml": ("Java", "Maven", "maven"),
    "build.gradle": ("Java/Kotlin", "Gradle", "gradle"),
    "build.gradle.kts": ("Kotlin", "Gradle", "gradle"),
    ".mvn/wrapper/maven-wrapper.properties": ("Java", "Maven", "maven"),
    # JavaScript / TypeScript
    "package.json": ("JavaScript/TypeScript", "npm/yarn/pnpm", "npm"),
    # Python
    "requirements.txt": ("Python", "pip", "pip"),
    "requirements-dev.txt": ("Python", "pip", "pip"),
    "pyproject.toml": ("Python", "pip/poetry/hatch", "pip"),
    "Pipfile": ("Python", "pipenv", "pip"),
    "setup.py": ("Python", "setuptools", "pip"),
    "setup.cfg": ("Python", "setuptools", "pip"),
    # Rust
    "Cargo.toml": ("Rust", "Cargo", "cargo"),
    # Go
    "go.mod": ("Go", "Go modules", "go"),
    # Ruby
    "Gemfile": ("Ruby", "Bundler", "rubygems"),
    # PHP
    "composer.json": ("PHP", "Composer", "packagist"),
    # Dart / Flutter
    "pubspec.yaml": ("Dart/Flutter", "pub", "pub"),
    # .NET
    "*.csproj": ("C#/.NET", "dotnet", "nuget"),
    "*.fsproj": ("F#/.NET", "dotnet", "nuget"),
    "*.vbproj": ("VB.NET", "dotnet", "nuget"),
    # Swift
    "Package.swift": ("Swift", "Swift Package Manager", "spm"),
    # Elixir
    "mix.exs": ("Elixir", "Mix", "hex"),
    # Scala
    "build.sbt": ("Scala", "sbt", "maven"),
    # Haskell
    "stack.yaml": ("Haskell", "Stack", "hackage"),
    "cabal.project": ("Haskell", "Cabal", "hackage"),
    # Clojure
    "project.clj": ("Clojure", "Leiningen", "clojars"),
    "deps.edn": ("Clojure", "tools.deps", "clojars"),
    # Terraform / IaC
    "main.tf": ("HCL/Terraform", "Terraform", "terraform"),
    "Dockerfile": ("Docker", "Docker", "docker"),
    "docker-compose.yml": ("Docker", "Docker Compose", "docker"),
    "docker-compose.yaml": ("Docker", "Docker Compose", "docker"),
}

# ─── Framework Detectors ───────────────────────────────────────────────────────


def _detect_js_frameworks(package_json: dict[str, Any]) -> list[str]:
    """Detect JS/TS frameworks from ``package.json`` deps."""
    deps: dict[str, str] = {}
    deps.update(package_json.get("dependencies", {}))
    deps.update(package_json.get("devDependencies", {}))

    framework_map = {
        "react": "React",
        "next": "Next.js",
        "vue": "Vue.js",
        "nuxt": "Nuxt.js",
        "svelte": "@sveltejs/kit",
        "@angular/core": "Angular",
        "express": "Express",
        "fastify": "Fastify",
        "nestjs": "NestJS",
        "@nestjs/core": "NestJS",
        "gatsby": "Gatsby",
        "remix": "Remix",
        "astro": "Astro",
    }
    return [label for pkg, label in framework_map.items() if pkg in deps]


def _detect_python_frameworks(deps: list[str]) -> list[str]:
    """Detect Python frameworks from a flat list of package names."""
    framework_map = {
        "django": "Django",
        "flask": "Flask",
        "fastapi": "FastAPI",
        "tornado": "Tornado",
        "aiohttp": "aiohttp",
        "pyramid": "Pyramid",
        "starlette": "Starlette",
        "sanic": "Sanic",
        "celery": "Celery",
        "sqlalchemy": "SQLAlchemy",
        "pydantic": "Pydantic",
    }
    lower_deps = [d.lower().split("[")[0].split(">=")[0].split("==")[0].strip() for d in deps]
    return [label for pkg, label in framework_map.items() if pkg in lower_deps]


# ─── Dependency Extractors ─────────────────────────────────────────────────────


def _parse_requirements_txt(path: Path) -> list[dict[str, str]]:
    """Parse a ``requirements.txt`` file into a list of ``{name, version}`` dicts."""
    deps: list[dict[str, str]] = []
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or line.startswith("-"):
                continue
            for sep in ("==", ">=", "<=", "~=", "!=", ">", "<"):
                if sep in line:
                    name, version = line.split(sep, 1)
                    deps.append({"name": name.strip(), "version": version.strip().split(",")[0]})
                    break
            else:
                deps.append({"name": line, "version": "unknown"})
    except OSError as exc:
        logger.warning("Could not read %s: %s", path, exc)
    return deps


def _parse_package_json(path: Path) -> list[dict[str, str]]:
    """Parse ``package.json`` into a list of ``{name, version}`` dicts."""
    deps: list[dict[str, str]] = []
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            for name, ver in data.get(section, {}).items():
                deps.append({"name": name, "version": str(ver)})
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not parse %s: %s", path, exc)
    return deps


def _parse_pyproject_toml(path: Path) -> list[dict[str, str]]:
    """Parse ``pyproject.toml`` into a list of ``{name, version}`` dicts."""
    deps: list[dict[str, str]] = []
    try:
        data = toml.loads(path.read_text(encoding="utf-8"))
        raw_deps: list[str] = (
            data.get("project", {}).get("dependencies", [])
            or data.get("tool", {}).get("poetry", {}).get("dependencies", {})
        )
        if isinstance(raw_deps, list):
            for entry in raw_deps:
                for sep in (">=", "==", "~=", "!=", ">", "<"):
                    if sep in entry:
                        name, ver = entry.split(sep, 1)
                        deps.append({"name": name.strip(), "version": ver.strip().split(",")[0]})
                        break
                else:
                    deps.append({"name": entry.strip(), "version": "unknown"})
        elif isinstance(raw_deps, dict):
            for name, ver in raw_deps.items():
                deps.append({"name": name, "version": str(ver)})
    except (OSError, toml.TomlDecodeError) as exc:
        logger.warning("Could not parse %s: %s", path, exc)
    return deps


# ─── Public API ────────────────────────────────────────────────────────────────


def scan_repository(repo_path: str) -> dict[str, Any]:  # noqa: C901
    """Scan a repository directory and return structured metadata.

    Parameters
    ----------
    repo_path:
        Absolute path to the repository root.

    Returns
    -------
    dict
        A dict with keys: ``languages``, ``frameworks``, ``build_tools``,
        ``dependencies``, ``total_files``, ``total_lines``, ``raw_metadata``.
    """
    root = Path(repo_path).resolve()
    if not root.is_dir():
        raise ValueError(f"Repository path does not exist or is not a directory: {root}")

    languages: list[str] = []
    build_tools: list[dict[str, str]] = []
    frameworks: list[str] = []
    raw_deps: list[dict[str, str]] = []
    raw_metadata: dict[str, Any] = {}

    # Walk the repo once and collect indicators
    package_jsons: list[Path] = []
    requirements_txts: list[Path] = []
    pyproject_tomls: list[Path] = []
    total_files = 0
    total_lines = 0

    for dirpath, dirnames, filenames in os.walk(root):
        # Skip common noise directories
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
            fpath = Path(dirpath) / fname
            total_files += 1

            # Line count (best-effort, text files only)
            try:
                text = fpath.read_text(encoding="utf-8", errors="ignore")
                total_lines += text.count("\n")
            except OSError:
                pass

            # Check against known indicators
            for indicator, (lang, tool, _eco) in STACK_INDICATORS.items():
                # Handle glob-style wildcards (simple *.ext matching)
                if "*" in indicator:
                    ext = indicator.split("*")[1]
                    matches = fname.endswith(ext)
                else:
                    matches = fname == indicator or str(fpath.relative_to(root)) == indicator

                if matches:
                    if lang not in languages:
                        languages.append(lang)
                    bt_entry = {"name": tool, "config_file": str(fpath.relative_to(root))}
                    if bt_entry not in build_tools:
                        build_tools.append(bt_entry)

            if fname == "package.json":
                package_jsons.append(fpath)
            elif fname == "requirements.txt":
                requirements_txts.append(fpath)
            elif fname == "pyproject.toml":
                pyproject_tomls.append(fpath)

    # Extract deps and frameworks from parsed config files
    for pj in package_jsons:
        raw_deps.extend(_parse_package_json(pj))
        try:
            data = json.loads(pj.read_text(encoding="utf-8"))
            frameworks.extend(_detect_js_frameworks(data))
        except (OSError, json.JSONDecodeError):
            pass

    for rt in requirements_txts:
        entries = _parse_requirements_txt(rt)
        raw_deps.extend(entries)
        frameworks.extend(_detect_python_frameworks([e["name"] for e in entries]))

    for pt in pyproject_tomls:
        entries = _parse_pyproject_toml(pt)
        raw_deps.extend(entries)
        frameworks.extend(_detect_python_frameworks([e["name"] for e in entries]))

    # Deduplicate
    frameworks = list(dict.fromkeys(frameworks))

    raw_metadata["scanned_config_files"] = {
        "package_json": [str(p) for p in package_jsons],
        "requirements_txt": [str(p) for p in requirements_txts],
        "pyproject_toml": [str(p) for p in pyproject_tomls],
    }

    return {
        "languages": languages,
        "frameworks": frameworks,
        "build_tools": build_tools,
        "dependencies": raw_deps,
        "total_files": total_files,
        "total_lines": total_lines,
        "raw_metadata": raw_metadata,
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
