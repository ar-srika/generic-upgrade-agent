"""Tests for the repo_scanner tool."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from upgrade_agent.tools.repo_scanner import scan_repository, get_repo_size_mb, STACK_INDICATORS


class TestScanRepository:
    def test_python_repo_detected(self, sample_python_repo: str) -> None:
        result = scan_repository(sample_python_repo)
        assert any("Python" in lang for lang in result["languages"])

    def test_java_repo_detected(self, sample_java_repo: str) -> None:
        result = scan_repository(sample_java_repo)
        assert any("Java" in lang for lang in result["languages"])

    def test_node_repo_detected(self, sample_node_repo: str) -> None:
        result = scan_repository(sample_node_repo)
        assert any("JavaScript" in lang for lang in result["languages"])

    def test_dependencies_extracted_python(self, sample_python_repo: str) -> None:
        result = scan_repository(sample_python_repo)
        dep_names = [d["name"].lower() for d in result["dependencies"]]
        assert "django" in dep_names

    def test_dependencies_extracted_node(self, sample_node_repo: str) -> None:
        result = scan_repository(sample_node_repo)
        dep_names = [d["name"].lower() for d in result["dependencies"]]
        assert "react" in dep_names

    def test_file_counts_positive(self, sample_python_repo: str) -> None:
        result = scan_repository(sample_python_repo)
        assert result["total_files"] > 0
        assert result["total_lines"] > 0

    def test_empty_repo(self, empty_repo: str) -> None:
        result = scan_repository(empty_repo)
        assert result["languages"] == []
        assert result["dependencies"] == []
        assert result["total_files"] == 0

    def test_invalid_path_raises(self) -> None:
        with pytest.raises(ValueError, match="does not exist"):
            scan_repository("/nonexistent/path/xyz")

    def test_frameworks_detected_node(self, sample_node_repo: str) -> None:
        result = scan_repository(sample_node_repo)
        # React and Express should be detected
        assert any("React" in f or "Express" in f for f in result["frameworks"])

    def test_frameworks_detected_python(self, sample_python_repo: str) -> None:
        result = scan_repository(sample_python_repo)
        assert any("Django" in f or "Flask" in f for f in result["frameworks"])


class TestGetRepoSizeMb:
    def test_returns_float(self, sample_python_repo: str) -> None:
        size = get_repo_size_mb(sample_python_repo)
        assert isinstance(size, float)
        assert size >= 0

    def test_empty_repo_zero_size(self, empty_repo: str) -> None:
        size = get_repo_size_mb(empty_repo)
        assert size == 0.0


class TestStackIndicators:
    def test_all_indicators_have_three_fields(self) -> None:
        for key, val in STACK_INDICATORS.items():
            assert len(val) == 3, f"Indicator '{key}' should have 3 elements, got {len(val)}"
