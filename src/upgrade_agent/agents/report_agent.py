"""Report Agent — synthesises all results into Markdown and HTML upgrade reports."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import UpgradeReport
from ..report.html_report import generate_html_report
from ..report.markdown_report import generate_markdown_report
from ..state import UpgradeState

logger = logging.getLogger(__name__)


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.2,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    repo_path = state["repo_path"]
    logger.info("[ReportAgent] Generating Markdown & HTML upgrade reports for: %s", repo_path)

    analysis = state.get("analysis_result")
    debt = state.get("debt_result")
    refactor_plan = state.get("refactor_plan")
    test_result = state.get("test_result")

    llm = _build_llm()
    structured_llm = llm.with_structured_output(UpgradeReport)

    prompt_content = f"""You are the Report Agent of Generic Upgrade Agent v0.2.0.

Synthesize all previous agent outputs:

- **Repository**: {repo_path}
- **Languages**: {analysis.languages if analysis else []}
- **Frameworks**: {analysis.frameworks if analysis else []}
- **Rule Matches**: {len(debt.rule_matches) if debt else 0}
- **Debt Effort**: {debt.total_effort_days if debt else 0} days
- **Git Hotspots**: {len(analysis.git_hotspots) if analysis else 0}
- **Refactor Actions Planned**: {len(refactor_plan.actions) if refactor_plan else 0}

Produce a complete UpgradeReport with complexity, feasibility_score (0-10), executive_summary, and recommendations.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[ReportAgent] Invoking Gemini for final report structure…")

    result: UpgradeReport = structured_llm.invoke([user_message])

    result = result.model_copy(
        update={
            "repo_path": repo_path,
            "analysis": analysis,
            "debt": debt,
            "refactor_plan": refactor_plan,
            "test_results": test_result,
        }
    )

    # Generate Markdown and HTML reports
    md_report = generate_markdown_report(result)
    html_report = generate_html_report(result)

    result = result.model_copy(
        update={
            "markdown_report": md_report,
            "html_report": html_report,
        }
    )

    logger.info("[ReportAgent] Generated Markdown and HTML reports successfully.")

    return {
        "report": result,
        "messages": [user_message],
    }
