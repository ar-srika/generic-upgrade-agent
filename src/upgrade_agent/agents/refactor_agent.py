"""Refactor Agent — plan and apply code transformations after human approval."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import FileChange, RefactorPlan, RefactorStatus
from ..state import UpgradeState

logger = logging.getLogger(__name__)

_PLAN_SYSTEM_PROMPT = """You are the Refactor Agent (Planning Phase) of the Generic Upgrade Agent pipeline.

Given the Analysis and Debt results, produce a concrete, actionable RefactorPlan.

Rules:
1. Group related changes into RefactorActions (each action resolves one or more debt items).
2. For each action, provide FileChanges with the EXACT original and replacement code snippets.
3. Mark `automated=True` only for changes that can be applied safely via text substitution.
4. Mark `automated=False` for changes that require manual developer review (e.g., API redesigns).
5. Assign a `risk` level (low/medium/high/critical) based on how likely the change is to break things.
6. Estimate `effort_days` for each action realistically.
7. Write a `summary` (5-8 sentences) that a human reviewer can use to make an approval decision.

Be specific: include EXACT file paths and code snippets where possible.
"""

_APPLY_SYSTEM_PROMPT = """You are the Refactor Agent (Apply Phase).

You will be given:
- The repository path
- An approved RefactorPlan
- Specific RefactorActions to apply

Your job is to generate the exact new file content for each FileChange, 
given the original snippet and the proposed replacement.

Return the final content for each file as a JSON object:
{"file_path": "...", "new_content": "..."}
"""


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def plan(state: UpgradeState) -> dict[str, Any]:
    """Refactor Agent — planning node.

    Produces a :class:`~upgrade_agent.models.schemas.RefactorPlan` for human review.
    """
    analysis = state.get("analysis_result")
    debt = state.get("debt_result")
    if analysis is None or debt is None:
        raise ValueError("RefactorAgent.plan requires both analysis_result and debt_result.")

    logger.info("[RefactorAgent] Generating refactor plan…")

    llm = _build_llm()
    structured_llm = llm.with_structured_output(RefactorPlan)

    debt_items_text = "\n".join(
        f"  [{item.id}] [{item.severity.value.upper()}] {item.title} — {item.description} "
        f"(file: {item.file_path or 'N/A'}, line: {item.line_number or 'N/A'})"
        for item in debt.items
    )

    prompt_content = f"""{_PLAN_SYSTEM_PROMPT}

## Repository: {analysis.repo_path}
## Languages: {analysis.languages}
## Frameworks: {analysis.frameworks}
## Target Versions: {state.get('target_versions', 'Not specified')}

## Debt Items to Address
{debt_items_text}

## Analysis Summary
{analysis.summary}

## Debt Summary
{debt.summary}

Produce a complete RefactorPlan. Each RefactorAction must:
- Have a unique `id` (e.g. "refactor-001")
- Reference `debt_item_ids` from the list above
- Include specific `file_changes` with `original_snippet` and `new_snippet`
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[RefactorAgent] Invoking Gemini for refactor plan…")

    result: RefactorPlan = structured_llm.invoke([user_message])

    logger.info(
        "[RefactorAgent] Plan ready — %d actions, %d files affected",
        len(result.actions),
        result.total_files_affected,
    )

    return {
        "refactor_plan": result,
        "messages": [user_message],
    }


def apply(state: UpgradeState) -> dict[str, Any]:
    """Refactor Agent — apply node (runs only after human approval).

    Applies approved :class:`~upgrade_agent.models.schemas.RefactorAction`\\s to
    the repository files on disk.

    In dry-run mode (``DRY_RUN=true``), changes are logged but NOT written.
    """
    plan_obj = state.get("refactor_plan")
    if plan_obj is None:
        raise ValueError("RefactorAgent.apply requires refactor_plan in state.")

    settings = get_settings()
    repo_path = Path(state["repo_path"])

    logger.info(
        "[RefactorAgent] Applying %d approved actions (dry_run=%s)…",
        len(plan_obj.actions),
        settings.dry_run,
    )

    updated_actions = []
    for action in plan_obj.actions:
        if action.status != RefactorStatus.APPROVED:
            updated_actions.append(action)
            continue

        applied_changes: list[FileChange] = []
        action_failed = False

        for change in action.file_changes:
            if not change.automated:
                logger.info(
                    "[RefactorAgent] Skipping manual change in %s (automated=False)",
                    change.file_path,
                )
                applied_changes.append(change)
                continue

            target_file = repo_path / change.file_path

            if change.change_type == "delete":
                if not settings.dry_run and target_file.exists():
                    target_file.unlink()
                    logger.info("[RefactorAgent] Deleted %s", change.file_path)
                applied_changes.append(change)
                continue

            if change.change_type == "create":
                if not settings.dry_run:
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    target_file.write_text(change.new_snippet or "", encoding="utf-8")
                    logger.info("[RefactorAgent] Created %s", change.file_path)
                applied_changes.append(change)
                continue

            # modify — replace original_snippet with new_snippet
            if change.change_type == "modify" and change.original_snippet and change.new_snippet:
                if not target_file.exists():
                    logger.warning("[RefactorAgent] File not found: %s", change.file_path)
                    action_failed = True
                    break

                try:
                    content = target_file.read_text(encoding="utf-8")
                    if change.original_snippet not in content:
                        logger.warning(
                            "[RefactorAgent] Original snippet not found in %s — skipping",
                            change.file_path,
                        )
                        applied_changes.append(change)
                        continue

                    new_content = content.replace(
                        change.original_snippet, change.new_snippet, 1
                    )

                    if not settings.dry_run:
                        target_file.write_text(new_content, encoding="utf-8")
                        logger.info("[RefactorAgent] Modified %s", change.file_path)
                    else:
                        logger.info(
                            "[RefactorAgent] [DRY RUN] Would modify %s", change.file_path
                        )

                    applied_changes.append(change)

                except OSError as exc:
                    logger.error("[RefactorAgent] Failed to apply change to %s: %s", change.file_path, exc)
                    action_failed = True
                    break

        updated_action = action.model_copy(
            update={
                "status": RefactorStatus.FAILED if action_failed else RefactorStatus.APPLIED,
                "file_changes": applied_changes,
            }
        )
        updated_actions.append(updated_action)

    updated_plan = plan_obj.model_copy(update={"actions": updated_actions})

    applied = sum(1 for a in updated_actions if a.status == RefactorStatus.APPLIED)
    failed = sum(1 for a in updated_actions if a.status == RefactorStatus.FAILED)
    logger.info("[RefactorAgent] Apply complete — %d applied, %d failed", applied, failed)

    return {"refactor_plan": updated_plan}
