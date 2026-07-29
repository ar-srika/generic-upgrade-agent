"""Refactor Agent — plan and apply refactorings with OpenRewrite, 2to3, ESLint, and LLM patch generation."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import FileChange, RefactorAction, RefactorPlan, RefactorStatus
from ..refactoring.eslint_fix import ESLintFixTool
from ..refactoring.openrewrite import OpenRewriteTool
from ..refactoring.python_2to3 import Python2to3Tool
from ..state import UpgradeState

logger = logging.getLogger(__name__)

_PLAN_SYSTEM_PROMPT = """You are the Refactor Agent (Planning Phase) of Generic Upgrade Agent v0.2.0.

Given Analysis, Debt findings, and Rules Engine matches, produce a RefactorPlan.

Select the appropriate `refactoring_tool` when applicable:
- "openrewrite" for Java / Spring Boot migrations
- "2to3" for Python 2 to 3 migrations
- "eslint" for JS/TS lint & autofix
- "llm" for custom code patch generation

For custom LLM patches, specify exact original_snippet and new_snippet.
"""


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def plan(state: UpgradeState) -> dict[str, Any]:
    analysis = state.get("analysis_result")
    debt = state.get("debt_result")
    if analysis is None or debt is None:
        raise ValueError("RefactorAgent.plan requires both analysis_result and debt_result.")

    logger.info("[RefactorAgent] Generating refactor plan…")

    openrewrite_tool = OpenRewriteTool()
    py2to3_tool = Python2to3Tool()
    eslint_tool = ESLintFixTool()

    tool_availability = {
        "openrewrite": openrewrite_tool.is_available(),
        "2to3": py2to3_tool.is_available(),
        "eslint": eslint_tool.is_available(),
    }

    llm = _build_llm()
    structured_llm = llm.with_structured_output(RefactorPlan)

    rules_text = "\n".join([f"- [{r.rule_id}] {r.title}: {r.recommendation}" for r in debt.rule_matches])
    debt_text = "\n".join([f"- [{d.id}] {d.title} ({d.category})" for d in debt.items[:15]])

    prompt_content = f"""{_PLAN_SYSTEM_PROMPT}

## Available Refactoring Tools: {tool_availability}
## Triggered Rules:
{rules_text or 'None'}

## Debt Items:
{debt_text or 'None'}

Produce a complete RefactorPlan with actions resolving these items.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[RefactorAgent] Invoking Gemini for refactor plan…")

    result: RefactorPlan = structured_llm.invoke([user_message])
    result = result.model_copy(update={"tool_availability": tool_availability})

    return {
        "refactor_plan": result,
        "messages": [user_message],
    }


def apply(state: UpgradeState) -> dict[str, Any]:  # noqa: C901
    plan_obj = state.get("refactor_plan")
    if plan_obj is None:
        raise ValueError("RefactorAgent.apply requires refactor_plan in state.")

    settings = get_settings()
    repo_path = Path(state["repo_path"])

    logger.info("[RefactorAgent] Applying approved actions (dry_run=%s)…", settings.dry_run)

    openrewrite_tool = OpenRewriteTool()
    py2to3_tool = Python2to3Tool()
    eslint_tool = ESLintFixTool()

    updated_actions = []
    for action in plan_obj.actions:
        if action.status != RefactorStatus.APPROVED:
            updated_actions.append(action)
            continue

        applied_changes: list[FileChange] = []
        action_failed = False

        # Route to tool if specified
        if action.refactoring_tool == "openrewrite" and openrewrite_tool.is_available() and not settings.dry_run:
            tool_changes = openrewrite_tool.run_refactor(str(repo_path), "org.openrewrite.java.spring.boot3.UpgradeSpringBoot_3_0")
            applied_changes.extend(tool_changes)
        elif action.refactoring_tool == "2to3" and py2to3_tool.is_available() and not settings.dry_run:
            tool_changes = py2to3_tool.run_refactor(str(repo_path))
            applied_changes.extend(tool_changes)
        elif action.refactoring_tool == "eslint" and eslint_tool.is_available() and not settings.dry_run:
            tool_changes = eslint_tool.run_refactor(str(repo_path))
            applied_changes.extend(tool_changes)

        # Apply LLM text substitution file changes
        for change in action.file_changes:
            if not change.automated:
                applied_changes.append(change)
                continue

            target_file = repo_path / change.file_path

            if change.change_type == "modify" and change.original_snippet and change.new_snippet:
                if not target_file.exists():
                    action_failed = True
                    break
                try:
                    content = target_file.read_text(encoding="utf-8")
                    if change.original_snippet in content:
                        new_content = content.replace(change.original_snippet, change.new_snippet, 1)
                        if not settings.dry_run:
                            target_file.write_text(new_content, encoding="utf-8")
                    applied_changes.append(change)
                except OSError:
                    action_failed = True
                    break
            else:
                applied_changes.append(change)

        updated_action = action.model_copy(
            update={
                "status": RefactorStatus.FAILED if action_failed else RefactorStatus.APPLIED,
                "file_changes": applied_changes,
            }
        )
        updated_actions.append(updated_action)

    updated_plan = plan_obj.model_copy(update={"actions": updated_actions})
    return {"refactor_plan": updated_plan}
