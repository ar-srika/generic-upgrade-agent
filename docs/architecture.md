# Architecture

## Overview

The Generic Upgrade Agent is a **multi-agent AI pipeline** built on [LangGraph](https://langchain-ai.github.io/langgraph/), a stateful graph execution framework from LangChain.

Each agent is a node in the graph. State flows through the graph as an `UpgradeState` TypedDict, with each node reading from and writing to it.

## System Diagram

```mermaid
flowchart LR
    A["🔍 Analysis Agent\n(scan_repository + Gemini)"]
    B["🏚 Debt Agent\n(AST analysis + Gemini)"]
    C["🔧 Refactor Agent\n(plan phase + Gemini)"]
    D["👤 Human Review\n(LangGraph interrupt)"]
    E["⚙ Refactor Agent\n(apply phase)"]
    F["🧪 Test Agent\n(run tests + Gemini)"]
    G["📊 Report Agent\n(Gemini)"]

    A --> B --> C --> D
    D -- "Approved" --> E --> F --> G
    D -- "Rejected" --> F --> G
```

## Components

### State (`state.py`)

`UpgradeState` is a `TypedDict` shared across all nodes. Key fields:

| Field | Type | Description |
|-------|------|-------------|
| `repo_path` | `str` | Repository to upgrade |
| `target_versions` | `dict` | Desired version targets |
| `analysis_result` | `AnalysisResult` | Output of Analysis Agent |
| `debt_result` | `DebtResult` | Output of Debt Agent |
| `refactor_plan` | `RefactorPlan` | Proposed changes |
| `human_approved` | `bool` | Human review decision |
| `test_result` | `TestResult` | Test execution results |
| `report` | `UpgradeReport` | Final report |
| `messages` | `list[BaseMessage]` | Conversation trace |

### Orchestrator (`orchestrator.py`)

Builds and compiles the LangGraph `StateGraph`. The `human_review_node` uses LangGraph's `interrupt()` primitive to suspend the graph and wait for operator input.

**Checkpointing**: Uses `MemorySaver` by default. For production, swap in `SqliteSaver` or a Redis-backed checkpointer for persistence across process restarts.

### Analysis Agent (`agents/analysis_agent.py`)

1. Calls `scan_repository()` — a pure-Python traversal that detects stack indicators and parses config files.
2. Passes the raw scan data to Gemini with `with_structured_output(AnalysisResult)` for LLM-enhanced enrichment.

### Debt Agent (`agents/debt_agent.py`)

1. Optionally runs Python AST analysis (`analyse_python_files()`) to enrich with cyclomatic complexity and deprecated API findings.
2. Passes the analysis result + AST data to Gemini for structured debt classification.

### Refactor Agent (`agents/refactor_agent.py`)

Two functions:
- **`plan()`** — LLM generates a `RefactorPlan` with `RefactorAction` items, each containing `FileChange` objects with exact `original_snippet` / `new_snippet`.
- **`apply()`** — Text-substitution engine. Only runs after human approval. Replaces `original_snippet` with `new_snippet` in the actual files.

### Human Review Node (`orchestrator.py:human_review_node`)

Uses `langgraph.types.interrupt()` to suspend the graph. The CLI (or any external caller) can then:
1. Read `state.values["refactor_plan"]` to display the plan.
2. Get user input (approve/reject + optional feedback).
3. Call `graph.update_state(config, {"human_approved": True/False})` and resume.

### Test Agent (`agents/test_agent.py`)

Auto-detects the test command (`detect_test_command()`) and runs it via `run_command()`. Parses pytest/Jest/Maven-style output for pass/fail/coverage counts. Passes results to Gemini for regression analysis.

### Report Agent (`agents/report_agent.py`)

Synthesises all previous results into an `UpgradeReport` with:
- `complexity` (trivial → very_high)
- `feasibility_score` (0–10)
- `total_effort_days`
- `executive_summary`
- `recommendations` (prioritised list)
- `markdown_report` (full markdown document)

## Data Flow

```
CLI input
  → UpgradeState{repo_path, target_versions}
    → Analysis Agent → UpgradeState{+analysis_result}
      → Debt Agent → UpgradeState{+debt_result}
        → Refactor Agent (plan) → UpgradeState{+refactor_plan}
          → [INTERRUPT] Human Review → UpgradeState{+human_approved}
            → Refactor Agent (apply) → UpgradeState{refactor_plan updated}
              → Test Agent → UpgradeState{+test_result}
                → Report Agent → UpgradeState{+report}
                  → CLI output / saved markdown
```

## Design Decisions

### Why LangGraph?

LangGraph provides first-class support for stateful, multi-step agent workflows with checkpointing and the `interrupt()` primitive for human-in-the-loop patterns. It is the best-in-class library for this use case.

### Why Gemini?

Google Gemini (1.5 Pro) has a 1M token context window, making it suitable for large repositories. It supports structured output via `with_structured_output()` through the `langchain-google-genai` integration.

### Why Pydantic v2 schemas?

Strong typing ensures agents produce well-structured outputs that downstream agents can rely on. Pydantic v2's validation also catches model hallucinations (e.g., out-of-range `feasibility_score`).

### Why text substitution for the apply step?

Generating diffs and applying them via the LLM would be expensive and error-prone for large files. The `original_snippet → new_snippet` approach is deterministic, auditable, and safe — the exact change is shown to the human reviewer before it is applied.
