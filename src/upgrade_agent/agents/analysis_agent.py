"""Analysis Agent — detect tech stack, build tools, and dependency versions."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import AnalysisResult, BuildTool, Dependency
from ..state import UpgradeState
from ..tools.repo_scanner import get_repo_size_mb, scan_repository

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are the Analysis Agent of the Generic Upgrade Agent pipeline.

Your job is to analyse the raw repository scan data provided and produce a structured, 
accurate summary of:
1. Programming languages detected
2. Frameworks and libraries in use
3. Build tools and package managers
4. Key dependencies and their versions
5. Overall codebase size and complexity indicators

Be concise and factual. Do not suggest changes yet — that is for later agents.
"""


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    """Analysis Agent node.

    Scans the repository and uses Gemini to produce a structured
    :class:`~upgrade_agent.models.schemas.AnalysisResult`.

    Parameters
    ----------
    state:
        The current pipeline state.

    Returns
    -------
    dict
        A partial state update with ``analysis_result`` and appended ``messages``.
    """
    repo_path: str = state["repo_path"]
    logger.info("[AnalysisAgent] Scanning repository: %s", repo_path)

    settings = get_settings()

    # ── Size guard ────────────────────────────────────────────────────────────
    size_mb = get_repo_size_mb(repo_path)
    if size_mb > settings.max_repo_size_mb:
        raise ValueError(
            f"Repository size ({size_mb:.1f} MB) exceeds the configured limit "
            f"({settings.max_repo_size_mb} MB). Set MAX_REPO_SIZE_MB to override."
        )

    # ── Structural scan ───────────────────────────────────────────────────────
    scan = scan_repository(repo_path)
    logger.debug("[AnalysisAgent] Scan complete: %d files, %d lines", scan["total_files"], scan["total_lines"])

    # ── LLM summary ───────────────────────────────────────────────────────────
    llm = _build_llm()
    structured_llm = llm.with_structured_output(AnalysisResult)

    prompt_content = f"""{_SYSTEM_PROMPT}

## Repository Scan Data

- **Path**: {repo_path}
- **Total files**: {scan['total_files']}
- **Total lines**: {scan['total_lines']}
- **Languages detected**: {scan['languages']}
- **Frameworks detected**: {scan['frameworks']}
- **Build tools**: {scan['build_tools']}
- **Dependencies (sample, first 40)**: {scan['dependencies'][:40]}
- **Target versions requested**: {state.get('target_versions', {})}

Based on this data, produce a complete AnalysisResult. 
For each dependency, set is_outdated=True if you believe the version is behind the latest stable.
Fill the `summary` field with a 3-5 sentence human-readable narrative.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[AnalysisAgent] Invoking Gemini for structured analysis…")

    result: AnalysisResult = structured_llm.invoke([user_message])

    # Ensure repo_path is set (structured output may omit it)
    result = result.model_copy(
        update={
            "repo_path": repo_path,
            "total_files": scan["total_files"],
            "total_lines": scan["total_lines"],
            "raw_metadata": scan["raw_metadata"],
        }
    )

    logger.info(
        "[AnalysisAgent] Done — %d languages, %d deps",
        len(result.languages),
        len(result.dependencies),
    )

    return {
        "analysis_result": result,
        "messages": [user_message],
    }
