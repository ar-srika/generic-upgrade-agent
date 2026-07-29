"""Analysis Agent — detect tech stack, build tools, dependency versions, git hotspots, and build dependency graph."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import AnalysisResult
from ..plugins import get_registry
from ..state import UpgradeState
from ..tools.git_tools import compute_git_hotspots
from ..tools.graph_tools import build_dependency_graph
from ..tools.repo_scanner import get_repo_size_mb, scan_repository

logger = logging.getLogger(__name__)


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    repo_path: str = state["repo_path"]
    logger.info("[AnalysisAgent] Scanning repository: %s", repo_path)

    settings = get_settings()

    # Size check
    size_mb = get_repo_size_mb(repo_path)
    if size_mb > settings.max_repo_size_mb:
        raise ValueError(f"Repository size ({size_mb:.1f} MB) exceeds limit ({settings.max_repo_size_mb} MB).")

    # Plugin scan
    scan = scan_repository(repo_path)

    # Compute complexity per active plugin
    registry = get_registry()
    file_complexities: dict[str, int] = {}
    for plugin_name in scan.get("active_plugins", []):
        plugin = registry.get(plugin_name)
        if plugin:
            try:
                c_res = plugin.compute_complexity(repo_path)
                for item in c_res:
                    file_complexities[item["file"]] = item["complexity"]
            except Exception as exc:
                logger.warning("Error computing complexity in %s: %s", plugin_name, exc)

    # Compute Git Hotspots
    git_hotspots = compute_git_hotspots(repo_path, file_complexities=file_complexities)

    # Build Dependency Graph
    _, dot_graph, conflicts = build_dependency_graph(scan["dependencies"])

    # LLM summary
    llm = _build_llm()
    structured_llm = llm.with_structured_output(AnalysisResult)

    prompt_content = f"""You are the Analysis Agent of Generic Upgrade Agent v0.2.0.

Produce a complete AnalysisResult given the raw scan data below:

- **Path**: {repo_path}
- **Active Plugins**: {scan['active_plugins']}
- **Languages**: {scan['languages']}
- **Frameworks**: {scan['frameworks']}
- **Framework Versions**: {scan['framework_versions']}
- **Build Tools**: {scan['build_tools']}
- **Total Files**: {scan['total_files']} | **LOC**: {scan['total_lines']}
- **Git Hotspots Count**: {len(git_hotspots)}
- **Dependency Conflicts Detected**: {conflicts}
- **Dependencies Sample**: {scan['dependencies'][:30]}

Write a concise narrative `summary` (3-5 sentences) summarizing the architecture and upgrade surface.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[AnalysisAgent] Invoking Gemini for analysis…")

    result: AnalysisResult = structured_llm.invoke([user_message])

    result = result.model_copy(
        update={
            "repo_path": repo_path,
            "total_files": scan["total_files"],
            "total_lines": scan["total_lines"],
            "languages": scan["languages"],
            "frameworks": scan["frameworks"],
            "framework_versions": scan["framework_versions"],
            "build_tools": scan["build_tools"],
            "dependencies": scan["dependencies"],
            "git_hotspots": git_hotspots,
            "dependency_graph_dot": dot_graph,
            "dependency_conflicts": conflicts,
            "active_plugins": scan["active_plugins"],
            "raw_metadata": scan["raw_metadata"],
        }
    )

    return {
        "analysis_result": result,
        "messages": [user_message],
    }
