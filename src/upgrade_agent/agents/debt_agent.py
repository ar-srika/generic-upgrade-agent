"""Debt Agent — identify technical debt, deprecated APIs, and outdated libraries."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import DebtResult
from ..state import UpgradeState
from ..tools.ast_tools import analyse_python_files

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are the Debt Agent of the Generic Upgrade Agent pipeline.

Given the output of the Analysis Agent, your job is to:
1. Identify ALL technical debt items: deprecated APIs, outdated libraries, security vulnerabilities, 
   high-complexity modules, breaking changes between versions.
2. Assign a severity (low / medium / high / critical) and category to each item.
3. Estimate the remediation effort in person-days for each item.
4. Identify the top "hotspot" files — files concentrating the most debt.
5. Write a concise `summary` (4-6 sentences) describing the overall debt landscape.

Be specific: mention exact library names, version numbers, and API names where possible.
Do NOT suggest how to fix yet (that's the Refactor Agent's job) — just identify and describe.
"""


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    """Debt Agent node.

    Uses the :class:`~upgrade_agent.models.schemas.AnalysisResult` from the
    previous step plus optional AST analysis to produce a
    :class:`~upgrade_agent.models.schemas.DebtResult`.

    Parameters
    ----------
    state:
        The current pipeline state.

    Returns
    -------
    dict
        Partial state update with ``debt_result`` and appended ``messages``.
    """
    analysis = state.get("analysis_result")
    if analysis is None:
        raise ValueError("DebtAgent requires analysis_result to be present in state.")

    repo_path = state["repo_path"]
    logger.info("[DebtAgent] Identifying technical debt for: %s", repo_path)

    # ── AST analysis (Python-specific enrichment) ─────────────────────────────
    ast_data: dict[str, Any] = {}
    if "Python" in analysis.languages or "Python/TypeScript" in " ".join(analysis.languages):
        logger.debug("[DebtAgent] Running Python AST analysis…")
        ast_data = analyse_python_files(repo_path)

    # ── LLM structured debt analysis ─────────────────────────────────────────
    llm = _build_llm()
    structured_llm = llm.with_structured_output(DebtResult)

    outdated_deps = [d for d in analysis.dependencies if d.is_outdated]
    dep_summary = "\n".join(
        f"  - {d.name} {d.current_version} → {d.latest_version or 'unknown latest'} [{d.ecosystem}]"
        for d in outdated_deps[:30]
    )

    ast_section = ""
    if ast_data:
        high_complexity = ast_data.get("high_complexity_files", [])[:10]
        deprecated = ast_data.get("deprecated_patterns", [])[:20]
        ast_section = f"""
## Python AST Analysis
- **High-complexity files** (cyclomatic > 10): {high_complexity}
- **Deprecated patterns found**: {deprecated}
- **Files analysed**: {ast_data.get('total_analysed', 0)}
"""

    prompt_content = f"""{_SYSTEM_PROMPT}

## Analysis Result Summary
- **Languages**: {analysis.languages}
- **Frameworks**: {analysis.frameworks}
- **Build tools**: {[bt.name for bt in analysis.build_tools]}
- **Total files**: {analysis.total_files}
- **Total lines**: {analysis.total_lines}
- **Analysis summary**: {analysis.summary}

## Outdated Dependencies ({len(outdated_deps)} found)
{dep_summary or "  (none detected)"}

## All Dependencies (first 50)
{chr(10).join(f"  - {d.name} {d.current_version} [{d.ecosystem}]" for d in analysis.dependencies[:50])}

{ast_section}

## Target Versions Requested
{state.get('target_versions', 'Not specified')}

Produce a complete DebtResult with specific, actionable debt items.
Each item must have a unique `id` (e.g. "debt-001", "debt-002").
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[DebtAgent] Invoking Gemini for debt analysis…")

    result: DebtResult = structured_llm.invoke([user_message])

    logger.info(
        "[DebtAgent] Done — %d debt items, %.1f total effort days",
        len(result.items),
        result.total_effort_days,
    )

    return {
        "debt_result": result,
        "messages": [user_message],
    }
