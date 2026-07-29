"""LangGraph pipeline orchestrator — wires all 5 agents into a stateful graph.

Pipeline:
    analysis → debt → refactor_plan → [HUMAN REVIEW interrupt] → refactor_apply → test → report

The graph is compiled with a :class:`langgraph.checkpoint.memory.MemorySaver` so that
it can be paused at the human-review node and resumed after the operator approves or
rejects the proposed changes.
"""

from __future__ import annotations

import logging
from typing import Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

try:
    from langgraph.checkpoint.memory import InMemorySaver
except ImportError:
    InMemorySaver = MemorySaver  # type: ignore[misc,assignment]

from .agents import analysis_agent, debt_agent, refactor_agent, report_agent, test_agent
from .models.schemas import RefactorStatus
from .state import UpgradeState

logger = logging.getLogger(__name__)


# ─── Human Review Node ─────────────────────────────────────────────────────────


def human_review_node(state: UpgradeState) -> dict:
    """Pause the pipeline and wait for human approval of the refactor plan.

    LangGraph's :func:`~langgraph.types.interrupt` suspends the graph at this
    node and serialises the current state to the checkpointer.  The caller
    (CLI or external API) is responsible for:

    1. Displaying ``state["refactor_plan"].summary`` to the operator.
    2. Resuming the graph via ``graph.invoke(None, config)`` with a
       ``state["human_approved"]`` update injected beforehand.

    The value returned by ``interrupt()`` is whatever the caller passes as
    ``resume_value`` when it resumes the graph.
    """
    plan = state.get("refactor_plan")
    if plan is None:
        logger.warning("[HumanReview] No refactor plan found — auto-rejecting.")
        return {"human_approved": False, "human_feedback": "No plan available."}

    logger.info("[HumanReview] Suspending pipeline for human review…")

    # Interrupt: serialise state and wait for the caller to resume
    review_payload = {
        "summary": plan.summary,
        "total_actions": len(plan.actions),
        "total_files_affected": plan.total_files_affected,
        "total_effort_days": plan.total_effort_days,
        "actions": [
            {
                "id": a.id,
                "title": a.title,
                "description": a.description,
                "risk": a.risk.value,
                "effort_days": a.effort_days,
                "files": [c.file_path for c in a.file_changes],
            }
            for a in plan.actions
        ],
    }

    decision: dict = interrupt(review_payload)  # ← suspends here

    approved: bool = decision.get("approved", False)
    feedback: str = decision.get("feedback", "")

    logger.info("[HumanReview] Decision received — approved=%s", approved)

    # If approved, mark all PENDING actions as APPROVED
    if approved and plan:
        updated_actions = [
            a.model_copy(update={"status": RefactorStatus.APPROVED})
            if a.status == RefactorStatus.PENDING
            else a
            for a in plan.actions
        ]
        updated_plan = plan.model_copy(update={"actions": updated_actions})
        return {
            "human_approved": True,
            "human_feedback": feedback,
            "refactor_plan": updated_plan,
        }

    return {
        "human_approved": False,
        "human_feedback": feedback,
    }


# ─── Routing ───────────────────────────────────────────────────────────────────


def _route_after_review(
    state: UpgradeState,
) -> Literal["refactor_apply", "test"]:
    """Route to apply if approved; skip directly to test/report if rejected."""
    if state.get("human_approved"):
        return "refactor_apply"
    logger.info("[Orchestrator] Refactor plan rejected — skipping apply, going to test.")
    return "test"


# ─── Graph Factory ─────────────────────────────────────────────────────────────


def create_graph(checkpointer: MemorySaver | None = None) -> "CompiledGraph":  # type: ignore[name-defined]
    """Build and compile the upgrade pipeline graph.

    Parameters
    ----------
    checkpointer:
        A LangGraph checkpointer instance.  Defaults to an :class:`InMemorySaver`.
        Pass a persistent checkpointer (e.g. ``SqliteSaver``) for long-running jobs.

    Returns
    -------
    CompiledGraph
        The compiled LangGraph ready to be invoked or streamed.
    """
    if checkpointer is None:
        checkpointer = InMemorySaver()

    workflow: StateGraph = StateGraph(UpgradeState)

    # ── Register nodes ────────────────────────────────────────────────────────
    workflow.add_node("analysis", analysis_agent.run)
    workflow.add_node("debt", debt_agent.run)
    workflow.add_node("refactor_plan", refactor_agent.plan)
    workflow.add_node("human_review", human_review_node)
    workflow.add_node("refactor_apply", refactor_agent.apply)
    workflow.add_node("test", test_agent.run)
    workflow.add_node("report", report_agent.run)

    # ── Wire edges ────────────────────────────────────────────────────────────
    workflow.set_entry_point("analysis")
    workflow.add_edge("analysis", "debt")
    workflow.add_edge("debt", "refactor_plan")
    workflow.add_edge("refactor_plan", "human_review")
    workflow.add_conditional_edges(
        "human_review",
        _route_after_review,
        {"refactor_apply": "refactor_apply", "test": "test"},
    )
    workflow.add_edge("refactor_apply", "test")
    workflow.add_edge("test", "report")
    workflow.add_edge("report", END)

    return workflow.compile(checkpointer=checkpointer)
