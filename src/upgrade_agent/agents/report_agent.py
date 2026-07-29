"""Report Agent — synthesise all results into a final upgrade report."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import RefactorStatus, Severity, UpgradeComplexity, UpgradeReport
from ..state import UpgradeState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are the Report Agent of the Generic Upgrade Agent pipeline.

You have access to the complete output of the Analysis, Debt, Refactor, and Test agents.

Your job is to produce a final UpgradeReport that includes:
1. An overall upgrade complexity estimate (trivial/low/medium/high/very_high)
2. A feasibility score from 0 (impossible) to 10 (trivial)
3. Total estimated effort in person-days
4. An overall risk level (low/medium/high/critical)
5. An executive_summary (3-5 sentences for non-technical stakeholders)
6. A prioritised list of recommendations (5-10 action items)
7. A complete markdown_report (detailed, ready to be saved as a .md file)

The markdown report should include:
- Executive summary
- Tech stack overview
- Key findings (debt, complexity)
- Refactor plan summary
- Test results
- Risks and mitigations
- Recommended next steps with effort estimates
"""


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.2,
    )


def run(state: UpgradeState) -> dict[str, Any]:  # noqa: C901
    """Report Agent node.

    Synthesises all previous agent outputs into a final
    :class:`~upgrade_agent.models.schemas.UpgradeReport`.

    Parameters
    ----------
    state:
        Current pipeline state.

    Returns
    -------
    dict
        Partial state update with ``report`` and appended ``messages``.
    """
    repo_path = state["repo_path"]
    logger.info("[ReportAgent] Generating final upgrade report for: %s", repo_path)

    analysis = state.get("analysis_result")
    debt = state.get("debt_result")
    refactor_plan = state.get("refactor_plan")
    test_result = state.get("test_result")
    human_approved = state.get("human_approved", False)
    human_feedback = state.get("human_feedback", "")

    llm = _build_llm()
    structured_llm = llm.with_structured_output(UpgradeReport)

    # Build context sections
    analysis_section = f"""
## Analysis Results
- Languages: {analysis.languages if analysis else "N/A"}
- Frameworks: {analysis.frameworks if analysis else "N/A"}
- Build tools: {[bt.name for bt in analysis.build_tools] if analysis else "N/A"}
- Total files: {analysis.total_files if analysis else "N/A"}
- Total lines: {analysis.total_lines if analysis else "N/A"}
- Summary: {analysis.summary if analysis else "N/A"}
"""

    debt_section = f"""
## Debt Results
- Total debt items: {len(debt.items) if debt else 0}
- Total estimated effort: {debt.total_effort_days if debt else 0} days
- Hotspot files: {debt.hotspot_files if debt else []}
- Critical items: {sum(1 for d in debt.items if d.severity == Severity.CRITICAL) if debt else 0}
- High items: {sum(1 for d in debt.items if d.severity == Severity.HIGH) if debt else 0}
- Summary: {debt.summary if debt else "N/A"}
"""

    refactor_section = ""
    if refactor_plan:
        applied = sum(1 for a in refactor_plan.actions if a.status == RefactorStatus.APPLIED)
        failed = sum(1 for a in refactor_plan.actions if a.status == RefactorStatus.FAILED)
        refactor_section = f"""
## Refactor Plan
- Total actions planned: {len(refactor_plan.actions)}
- Human approved: {human_approved}
- Actions applied: {applied}
- Actions failed: {failed}
- Human feedback: {human_feedback or "None"}
- Summary: {refactor_plan.summary}
"""

    test_section = ""
    if test_result:
        post = test_result.post_run
        test_section = f"""
## Test Results
- Post-refactor: {f"{post.passed} passed, {post.failed} failed, exit {post.exit_code}" if post else "Not run"}
- Coverage after: {test_result.coverage_after}%
- Regressions: {test_result.regressions}
- Summary: {test_result.summary}
"""

    prompt_content = f"""{_SYSTEM_PROMPT}

# Repository: {repo_path}
# Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}

{analysis_section}
{debt_section}
{refactor_section}
{test_section}

## Errors encountered
{state.get('errors', []) or 'None'}

Produce a complete UpgradeReport.
For the `markdown_report` field, write a full, well-formatted markdown document 
(use headings, tables, bullet lists, code blocks as appropriate).
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[ReportAgent] Invoking Gemini for final report…")

    result: UpgradeReport = structured_llm.invoke([user_message])

    # Fill in sub-results directly from state
    result = result.model_copy(
        update={
            "repo_path": repo_path,
            "analysis": analysis,
            "debt": debt,
            "refactor_plan": refactor_plan,
            "test_results": test_result,
        }
    )

    logger.info(
        "[ReportAgent] Done — complexity=%s, feasibility=%.1f, effort=%.1f days",
        result.complexity.value,
        result.feasibility_score,
        result.total_effort_days,
    )

    return {
        "report": result,
        "messages": [user_message],
    }
