"""LangGraph state definition shared across all agent nodes."""

from __future__ import annotations

from typing import Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from .models.schemas import (
    AnalysisResult,
    DebtResult,
    RefactorPlan,
    TestSuiteResult,
    UpgradeReport,
)


class UpgradeState(TypedDict, total=False):
    """Shared state object passed between every node in the upgrade pipeline.

    All fields are optional (``total=False``) so that individual nodes only
    need to return the keys they mutate.
    """

    # ── Input ──────────────────────────────────────────────────────────────────
    repo_path: str
    """Absolute path (or URL) of the repository to upgrade."""

    target_versions: dict[str, str]
    """Desired version map, e.g. ``{"python": "3.12", "django": "5.0"}``."""

    # ── Agent Outputs ──────────────────────────────────────────────────────────
    analysis_result: AnalysisResult | None
    """Result produced by the Analysis Agent."""

    debt_result: DebtResult | None
    """Result produced by the Debt Agent."""

    refactor_plan: RefactorPlan | None
    """Proposed changes from the Refactor Agent (pending human approval)."""

    # ── Human-in-the-loop ─────────────────────────────────────────────────────
    human_approved: bool
    """Set to ``True`` by the human review node when the refactor plan is approved."""

    human_feedback: str
    """Optional free-text feedback from the human reviewer."""

    # ── Post-refactor ─────────────────────────────────────────────────────────
    test_result: TestSuiteResult | None
    """Result produced by the Test Agent."""

    report: UpgradeReport | None
    """Final report produced by the Report Agent."""

    # ── Meta ──────────────────────────────────────────────────────────────────
    messages: Annotated[list[BaseMessage], add_messages]
    """Running conversation / reasoning trace (append-only via LangGraph reducer)."""

    errors: list[str]
    """Non-fatal errors accumulated during the pipeline run."""
