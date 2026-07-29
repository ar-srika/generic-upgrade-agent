# Usage Guide

## Prerequisites

- Python 3.11+
- A [Google Gemini API key](https://aistudio.google.com/app/apikey)
- The repository you want to upgrade must be accessible as a local directory

## Installation

```bash
pip install generic-upgrade-agent
cp .env.example .env   # then edit .env with your GEMINI_API_KEY
```

## Commands

### `upgrade-agent analyze <path>`

Quick structural scan — no LLM call required. Detects languages, frameworks, build tools, and dependencies.

```bash
upgrade-agent analyze ./my-project
```

### `upgrade-agent run <path>`

Full pipeline: Analysis → Debt → Refactor Plan → **Human Review** → Apply → Test → Report.

```bash
# Basic run
upgrade-agent run ./my-project

# With explicit target versions
upgrade-agent run ./my-project --target python:3.12 --target django:5.0

# Save the final report as markdown
upgrade-agent run ./my-project --output upgrade_report.md

# Preview only — no file changes will be written even if you approve
DRY_RUN=true upgrade-agent run ./my-project
```

## Human Review Step

After the Refactor Agent proposes changes, the pipeline pauses:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  refactor-001  [MEDIUM RISK]  Upgrade Django from 3.2 → 5.0                │
│                                                                              │
│  This action updates the Django version constraint in requirements.txt       │
│  and fixes 3 deprecated middleware import paths.                             │
│                                                                              │
│  Files: requirements.txt, myapp/settings.py, myapp/middleware.py            │
└─────────────────────────────────────────────────────────────────────────────┘

✅  Approve and apply all proposed changes? [y/N]:
```

- Type `y` to approve — all changes are applied automatically.
- Type `n` to reject — the pipeline skips the apply step and goes directly to reporting.

## Programmatic API

You can use the agent pipeline from Python:

```python
import uuid
from upgrade_agent.orchestrator import create_graph

graph = create_graph()
config = {"configurable": {"thread_id": str(uuid.uuid4())}}

initial_state = {
    "repo_path": "/path/to/my-project",
    "target_versions": {"python": "3.12"},
    "human_approved": False,
    "human_feedback": "",
    "errors": [],
    "messages": [],
}

# Stream until human review interrupt
for event in graph.stream(initial_state, config, stream_mode="values"):
    print(event.keys())

# Check if paused at human_review
state = graph.get_state(config)
if "human_review" in str(state.next):
    plan = state.values["refactor_plan"]
    print(plan.summary)

    # Inject approval decision
    graph.update_state(config, {"human_approved": True, "human_feedback": ""})

    # Resume
    for event in graph.stream(None, config, stream_mode="values"):
        print(event.keys())

# Get the final report
final_state = graph.get_state(config)
report = final_state.values["report"]
print(report.markdown_report)
```

## Dry Run Mode

Set `DRY_RUN=true` (or `dry_run=True` in `.env`) to run the full pipeline without writing any files:

```bash
DRY_RUN=true upgrade-agent run ./my-project
```

All analysis and planning still runs; the apply step skips file writes.

## Debugging

Enable debug logging to see detailed LLM prompts and scanner output:

```bash
upgrade-agent --log-level DEBUG run ./my-project
```

Or permanently in `.env`:

```
LOG_LEVEL=DEBUG
```

## LangSmith Tracing (Optional)

To trace LLM calls in [LangSmith](https://smith.langchain.com/):

```env
LANGSMITH_API_KEY=your-key
LANGSMITH_PROJECT=generic-upgrade-agent
LANGCHAIN_TRACING_V2=true
```
