"""Tests for Git churn and hotspot analysis."""

from __future__ import annotations

from upgrade_agent.tools.git_tools import compute_git_hotspots


class TestGitTools:
    def test_non_git_repo_returns_empty(self, tmp_path) -> None:
        hotspots = compute_git_hotspots(str(tmp_path))
        assert hotspots == []

    def test_git_repo_hotspots(self, sample_python_repo: str) -> None:
        # Should gracefully return empty list or parsed hotspots if git repo is initialized
        hotspots = compute_git_hotspots(sample_python_repo)
        assert isinstance(hotspots, list)
