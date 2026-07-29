# Contributing to Generic Upgrade Agent

Thank you for your interest in contributing! This document explains how to get started.

## Code of Conduct

This project adheres to our [Code of Conduct](CODE_OF_CONDUCT.md). By participating, you agree to uphold it.

## Getting Started

### 1. Fork and clone

```bash
git clone https://github.com/ar-srika/generic-upgrade-agent.git
cd generic-upgrade-agent
```

### 2. Set up your development environment

```bash
# Create a virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install in editable mode with dev extras
pip install -e ".[dev]"

# Copy env file and add your Gemini API key
cp .env.example .env
```

### 3. Verify your setup

```bash
pytest tests/ -v
ruff check src/ tests/
mypy src/upgrade_agent/
```

## Project Structure

```
src/upgrade_agent/
├── agents/         # The 5 specialised AI agents
├── models/         # Pydantic schemas (shared data contracts)
├── tools/          # Utility functions (scanner, AST, shell)
├── cli.py          # Click CLI entrypoint
├── config.py       # Pydantic settings
├── orchestrator.py # LangGraph graph wiring
└── state.py        # Shared state TypedDict
```

## Development Workflow

### Branch naming

- `feat/short-description` — new features
- `fix/short-description` — bug fixes
- `docs/short-description` — documentation updates
- `chore/short-description` — build, CI, tooling changes

### Commit style

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add Go module dependency parser
fix: handle empty requirements.txt gracefully
docs: update architecture diagram
chore: bump langchain to 0.3.0
```

### Before opening a PR

```bash
# 1. Run all tests
pytest tests/ -v --cov=src/upgrade_agent

# 2. Lint
ruff check src/ tests/

# 3. Format
black src/ tests/

# 4. Type check
mypy src/upgrade_agent/

# 5. Update CHANGELOG.md under [Unreleased]
```

## Adding a New Language / Tech Stack

To add support for a new language or build tool, edit [`src/upgrade_agent/tools/repo_scanner.py`](src/upgrade_agent/tools/repo_scanner.py):

1. Add an entry to `STACK_INDICATORS` with `filename → (language, build_tool, ecosystem)`.
2. Optionally add a `_parse_<ecosystem>` function to extract dependency versions from the config file.
3. Wire up the parser in `scan_repository()`.
4. Add a test fixture in `tests/conftest.py` and tests in `tests/test_repo_scanner.py`.

## Adding a New Agent

1. Create `src/upgrade_agent/agents/<name>_agent.py` with a `run(state) -> dict` function.
2. Add a Pydantic output schema in `src/upgrade_agent/models/schemas.py`.
3. Add the new field to `UpgradeState` in `src/upgrade_agent/state.py`.
4. Register the node in `src/upgrade_agent/orchestrator.py` and wire its edges.
5. Add tests in `tests/test_<name>_agent.py`.

## Reporting Bugs

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.yml). Please include:
- Agent version (`upgrade-agent --version`)
- Python version
- The full command you ran
- Debug output (`--log-level DEBUG`)

## Requesting Features

Use the [feature request template](.github/ISSUE_TEMPLATE/feature_request.yml).

## Code Review

All PRs require at least one approval before merging. CI must be green (lint + types + tests).
