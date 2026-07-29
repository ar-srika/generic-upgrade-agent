"""Git history analysis tools — churn, hotspots, and author statistics."""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path
from typing import Any

import git

from ..models.schemas import HotspotFile

logger = logging.getLogger(__name__)


def compute_git_hotspots(
    repo_path: str,
    file_complexities: dict[str, int] | None = None,
    max_hotspots: int = 15,
) -> list[HotspotFile]:
    """Analyze Git repository history to identify churn + complexity hotspots.

    Parameters
    ----------
    repo_path:
        Path to local git repo.
    file_complexities:
        Mapping of relative file path -> cyclomatic complexity score.
    max_hotspots:
        Max hotspot files to return.

    Returns
    -------
    list[HotspotFile]
        Ranked list of hotspot files.
    """
    root = Path(repo_path).resolve()
    complexities = file_complexities or {}

    try:
        repo = git.Repo(str(root), search_parent_directories=True)
    except (git.InvalidGitRepositoryError, git.NoSuchPathError) as exc:
        logger.debug("Git analysis skipped (not a valid git repo): %s", exc)
        return []

    churn_counter: Counter[str] = Counter()
    author_counter: dict[str, list[str]] = {}

    try:
        # Scan last 200 commits
        commits = list(repo.iter_commits(max_count=200))
        for commit in commits:
            author_name = commit.author.name or "unknown"
            for stats_file in commit.stats.files.keys():
                # Normalize separators
                norm_file = stats_file.replace("\\", "/")
                churn_counter[norm_file] += 1
                if norm_file not in author_counter:
                    author_counter[norm_file] = []
                if author_name not in author_counter[norm_file]:
                    author_counter[norm_file].append(author_name)
    except Exception as exc:
        logger.warning("Error reading git commit history: %s", exc)
        return []

    hotspots: list[HotspotFile] = []
    for rel_path, churn in churn_counter.items():
        # Filter out git/build noise
        if any(p in rel_path for p in {"node_modules", ".git", "target", "build", "dist", ".venv"}):
            continue

        comp = complexities.get(rel_path, 1)
        score = round(churn * comp * 0.5, 2)

        hotspots.append(
            HotspotFile(
                file_path=rel_path,
                churn_count=churn,
                complexity=comp,
                hotspot_score=score,
                last_authors=author_counter.get(rel_path, [])[:3],
            )
        )

    # Sort descending by hotspot score
    hotspots.sort(key=lambda h: h.hotspot_score, reverse=True)
    return hotspots[:max_hotspots]
