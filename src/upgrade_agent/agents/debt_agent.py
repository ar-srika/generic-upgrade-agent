"""Debt Agent — identify technical debt using Rules Engine, Semgrep, AST, Git hotspots, and Gemini."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import DebtItem, DebtResult, DebtScore, Severity
from ..rules import get_default_engine
from ..state import UpgradeState
from ..tools.semgrep_tools import run_semgrep

logger = logging.getLogger(__name__)


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    analysis = state.get("analysis_result")
    if analysis is None:
        raise ValueError("DebtAgent requires analysis_result to be present in state.")

    repo_path = state["repo_path"]
    logger.info("[DebtAgent] Running Rules Engine, Semgrep, and debt evaluation for: %s", repo_path)

    # 1. Run Rules Engine
    rules_engine = get_default_engine()
    rule_matches = rules_engine.evaluate_all(analysis)
    logger.info("[DebtAgent] Rules engine matched %d modernization rules", len(rule_matches))

    # Convert rule matches to DebtItems
    rule_debt_items: list[DebtItem] = []
    for idx, rm in enumerate(rule_matches, 1):
        rule_debt_items.append(
            DebtItem(
                id=f"rule-{idx:03d}",
                title=rm.title,
                description=rm.description,
                severity=rm.severity,
                category="rule_violation",
                suggested_fix=rm.recommendation,
                effort_days=rm.effort_days,
                rule_id=rm.rule_id,
                source="rules_engine",
            )
        )

    # 2. Run Semgrep Static Analysis
    semgrep_findings = run_semgrep(repo_path)
    semgrep_debt_items: list[DebtItem] = []
    for idx, sf in enumerate(semgrep_findings[:20], 1):
        semgrep_debt_items.append(
            DebtItem(
                id=f"semgrep-{idx:03d}",
                title=f"Semgrep: {sf.rule_id}",
                description=sf.message,
                file_path=sf.file_path,
                line_number=sf.line,
                severity=sf.severity,
                category=sf.category,
                source="semgrep",
            )
        )

    # 3. Calculate Debt Scores per file
    file_scores: dict[str, float] = {}
    hotspot_paths = [h.file_path for h in analysis.git_hotspots]

    for h in analysis.git_hotspots:
        file_scores[h.file_path] = h.hotspot_score * 0.4

    for sf in semgrep_findings:
        file_scores[sf.file_path] = file_scores.get(sf.file_path, 0) + (15 if sf.severity == Severity.HIGH else 5)

    top_debt_scores: list[DebtScore] = []
    for fp, score in sorted(file_scores.items(), key=lambda x: x[1], reverse=True)[:10]:
        sev = Severity.LOW
        if score > 40:
            sev = Severity.CRITICAL
        elif score > 20:
            sev = Severity.HIGH
        elif score > 10:
            sev = Severity.MEDIUM

        top_debt_scores.append(
            DebtScore(
                file_path=fp,
                score=min(round(score, 1), 100.0),
                band=sev,
            )
        )

    # 4. LLM synthesis for overall DebtResult
    llm = _build_llm()
    structured_llm = llm.with_structured_output(DebtResult)

    prompt_content = f"""You are the Debt Agent of Generic Upgrade Agent v0.2.0.

Synthesize all technical debt findings below:

## Rules Engine Triggered ({len(rule_matches)} rules)
{[f"[{rm.rule_id}] {rm.title} ({rm.severity.value})" for rm in rule_matches]}

## Semgrep Findings ({len(semgrep_findings)} findings)
{[f"[{sf.rule_id}] {sf.file_path}:{sf.line}" for sf in semgrep_findings[:10]]}

## Git Hotspots ({len(analysis.git_hotspots)} files)
{[f"{h.file_path} (score: {h.hotspot_score})" for h in analysis.git_hotspots[:5]]}

Produce a complete DebtResult. Combine the rule_debt_items and semgrep_debt_items into `items`, compute `total_effort_days`, and write a comprehensive `summary`.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[DebtAgent] Invoking Gemini for debt synthesis…")

    result: DebtResult = structured_llm.invoke([user_message])

    combined_items = rule_debt_items + semgrep_debt_items + result.items
    total_effort = sum(i.effort_days for i in combined_items)

    result = result.model_copy(
        update={
            "items": combined_items,
            "rule_matches": rule_matches,
            "total_effort_days": round(total_effort, 1),
            "hotspot_files": hotspot_paths[:10],
            "top_debt_scores": top_debt_scores,
        }
    )

    return {
        "debt_result": result,
        "messages": [user_message],
    }
