"""Shared pytest fixtures and test configuration."""

from __future__ import annotations

from pathlib import Path

import pytest


# ─── Sample Repo Fixtures ──────────────────────────────────────────────────────

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_python_repo(tmp_path: Path) -> str:
    """Create a minimal Python repo fixture in a temp directory."""
    (tmp_path / "requirements.txt").write_text(
        "django==3.2.0\nrequests==2.20.0\nflask==1.1.0\n"
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "sample"\nversion = "0.1.0"\n'
        '[project.dependencies]\ndjango = ">=3.2"\n'
    )
    (tmp_path / "app.py").write_text(
        "import urllib2\n\ndef get_data():\n    return urllib2.urlopen('http://example.com').read()\n"
    )
    (tmp_path / "utils.py").write_text(
        "def helper(x):\n    if x > 0:\n        if x > 10:\n            return x * 2\n    return x\n"
    )
    (tmp_path / "manage.py").write_text("#!/usr/bin/env python\nimport django\n")
    return str(tmp_path)


@pytest.fixture
def sample_java_repo(tmp_path: Path) -> str:
    """Create a minimal Java/Maven repo fixture."""
    pom = """<?xml version="1.0"?>
<project>
  <groupId>com.example</groupId>
  <artifactId>sample</artifactId>
  <version>1.0.0</version>
  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter</artifactId>
      <version>2.7.0</version>
    </dependency>
  </dependencies>
</project>
"""
    (tmp_path / "pom.xml").write_text(pom)
    src = tmp_path / "src" / "main" / "java" / "com" / "example"
    src.mkdir(parents=True)
    (src / "Application.java").write_text(
        "package com.example;\npublic class Application { public static void main(String[] args) {} }\n"
    )
    return str(tmp_path)


@pytest.fixture
def sample_node_repo(tmp_path: Path) -> str:
    """Create a minimal Node.js repo fixture."""
    import json

    pkg = {
        "name": "sample-app",
        "version": "1.0.0",
        "dependencies": {
            "react": "^16.8.0",
            "express": "^4.17.0",
        },
        "devDependencies": {
            "jest": "^26.0.0",
        },
        "scripts": {"test": "jest"},
    }
    (tmp_path / "package.json").write_text(json.dumps(pkg, indent=2))
    (tmp_path / "index.js").write_text("const express = require('express');\n")
    return str(tmp_path)


@pytest.fixture
def empty_repo(tmp_path: Path) -> str:
    """An empty directory."""
    return str(tmp_path)
