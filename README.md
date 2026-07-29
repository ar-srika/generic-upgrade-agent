# Generic Upgrade Agent

<div align="center">

[![CI](https://github.com/ar-srika/generic-upgrade-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ar-srika/generic-upgrade-agent/actions/workflows/ci.yml)
[![PyPI version](https://badge.fury.io/py/generic-upgrade-agent.svg)](https://badge.fury.io/py/generic-upgrade-agent)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

**AI-powered, multi-agent software repository modernisation tool powered by Google Gemini + LangGraph.**

[Installation](#installation) • [Quick Start](#quick-start) • [Features](#features) • [CLI Reference](#cli-reference) • [Documentation](#documentation) • [Contributing](#contributing)

</div>

---

## Overview

The **Generic Upgrade Agent** (v0.2.0) is a modular, multi-agent AI framework designed to automate analysis, technical debt detection, refactoring, regression testing, and report generation for modernizing legacy software repositories across any tech stack.

It combines a **Pluggable Stack Architecture**, a **Declarative Rules Engine**, **Git History Hotspot Analysis**, **Tree-sitter & Semgrep Static Analysis**, **NetworkX Dependency Graphs**, and **Automated Refactoring Integrations** (OpenRewrite, 2to3, ESLint) into a unified LangGraph pipeline with a **human-in-the-loop** approval gate.

```
┌─────────────┐   ┌────────────┐   ┌───────────────┐   ┌──────────────────┐   ┌──────────────┐   ┌──────────────┐
│  Analysis   │ → │   Debt     │ → │   Refactor    │ → │  👤 Human Review │ → │    Test      │ → │    Report    │
│   Agent     │   │   Agent    │   │  Agent (Plan) │   │   (Approval)     │   │    Agent     │   │    Agent     │
└─────────────┘   └────────────┘   └───────────────┘   └──────────────────┘   └──────────────┘   └──────────────┘
```

## Features

- 🔌 **Pluggable Stack Architecture** — Modular plugins (`StackPlugin` protocol) for Python, Java, Node.js, and more. Easily plug in new language stacks.
- 🎯 **Declarative Rules Engine** — 50+ built-in modernization rules (e.g. `Spring Boot 2.x → 3.x`, `Java 8/11 → 17`, `Log4j < 2.17`, `Python 3.8 → 3.12`, `Django 5`, `React 18`, `AngularJS EOL`).
- 🔥 **Git History Hotspot Detection** — Ranks high-risk files by calculating commit churn × cyclomatic complexity from Git history.
- 🌲 **Tree-sitter AST Parsing** — Language-agnostic code analysis to extract classes, functions, and imports.
- 🛡️ **Semgrep Integration** — Runs Semgrep static analysis for automated vulnerability and code smell detection.
- 🕸️ **Dependency Graph & Conflict Detection** — NetworkX-powered dependency graph builder with Graphviz DOT export and version conflict detection.
- ⚙️ **Automated Refactoring Tools** — Integrates OpenRewrite recipes (Java/Spring Boot), 2to3 (Python 2→3), ESLint `--fix` (JS/TS), and LLM patch generation.
- 👤 **Human-in-the-loop Approval** — Interactively review proposed code changes before applying them.
- 📊 **Dual Format Reporting** — Generates both self-contained Jinja2 HTML dashboards and rich Markdown reports with feasibility scores and action items.
- 🔒 **Dry-run Mode** — Preview all refactor plans without writing to disk.

## Installation

### From PyPI

```bash
pip install generic-upgrade-agent
```

### From source

```bash
git clone https://github.com/ar-srika/generic-upgrade-agent.git
cd generic-upgrade-agent
pip install -e ".[dev]"
```

### Prerequisites

- Python 3.11+
- A [Google Gemini API key](https://aistudio.google.com/app/apikey)

## Quick Start

### 1. Configure your API key

```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=your-key-here
```

### 2. Run the full upgrade pipeline

```bash
upgrade-agent run ./my-project --output report.html
```

### 3. Quick structural scan

```bash
upgrade-agent analyze ./my-project
```

### 4. Check Git churn & complexity hotspots

```bash
upgrade-agent hotspots ./my-project
```

### 5. Check modernization rules against repo

```bash
upgrade-agent rules check ./my-project
```

### 6. Export dependency graph (DOT format)

```bash
upgrade-agent graph ./my-project --output deps.dot
```

## How It Works

### Agent Pipeline

| # | Agent | Responsibility |
|---|-------|---------------|
| 1 | **Analysis Agent** | Runs stack plugins, extracts dependencies & framework versions, builds dependency graph, computes Git hotspots |
| 2 | **Debt Agent** | Evaluates Rules Engine matches, Semgrep static analysis findings, and AST complexity to score technical debt |
| 3 | **Refactor Agent** | Routes tasks to OpenRewrite, 2to3, ESLint, or generates LLM code patch proposals |
| — | **👤 Human Review** | Interactively presents the proposed refactor actions for human operator approval |
| 4 | **Test Agent** | Auto-detects and runs existing test suite (pytest/npm/mvn/gradle/go/cargo/rake), detecting post-refactor regressions |
| 5 | **Report Agent** | Computes feasibility score & effort estimate; renders self-contained HTML dashboard & Markdown report |

## Configuration

All configuration is handled via environment variables or a `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | *(required)* | Your Google Gemini API key |
| `GEMINI_MODEL` | `gemini-1.5-pro` | Model: `gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-2.0-flash-exp` |
| `MAX_REPO_SIZE_MB` | `100` | Maximum repo size the agent will scan |
| `DRY_RUN` | `false` | Preview changes without writing to disk |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

## CLI Reference

```
Usage: upgrade-agent [OPTIONS] COMMAND [ARGS]...

  🤖 Generic Upgrade Agent — AI-powered repository modernisation (v0.2.0).

Options:
  --version        Show the version and exit.
  --log-level TEXT Override log level (DEBUG/INFO/WARNING/ERROR).
  --help           Show this message and exit.

Commands:
  run       Run the full upgrade pipeline on REPO_PATH.
  analyze   Run structural scan and plugin detection on REPO_PATH.
  hotspots  Analyze Git history to detect complexity + churn hotspots.
  rules     Manage and evaluate modernization rules (list / check).
  graph     Build dependency graph and export as Graphviz DOT.
```

### Command Examples

```bash
# Run full upgrade pipeline and save HTML report
upgrade-agent run ./my-project --target python:3.12 --output report.html

# List all 50+ built-in modernization rules
upgrade-agent rules list

# Evaluate rules engine against target repository
upgrade-agent rules check ./my-project

# Analyze Git churn hotspots
upgrade-agent hotspots ./my-project

# Export dependency graph to Graphviz DOT
upgrade-agent graph ./my-project --output deps.dot
```

## Supported Tech Stacks & Plugins

| Stack Plugin | Ecosystem | Supported Frameworks & Tools |
|--------------|-----------|------------------------------|
| **Python** | `pip`, `poetry`, `hatch` | Django, Flask, FastAPI, Celery, Pydantic (2to3 refactoring) |
| **Java** | `maven`, `gradle` | Spring Boot, Jakarta EE, Log4j (OpenRewrite recipes) |
| **Node.js** | `npm`, `yarn`, `pnpm` | React, Express, Next.js, Vue, Angular (ESLint `--fix`) |
| **Generic** | `cargo`, `go`, `rubygems`, `composer`, `nuget` | Automatic stack indicator & test-command detection |

## Development

```bash
# Clone and install in editable mode with dev dependencies
git clone https://github.com/ar-srika/generic-upgrade-agent.git
cd generic-upgrade-agent
pip install -e ".[dev]"

# Run full test suite (67 passed)
python -m pytest tests/ -v

# Lint & type check
ruff check src/ tests/
black --check src/ tests/
mypy src/upgrade_agent/
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for full developer guidance.

## Documentation

- [Architecture Guide](docs/architecture.md) — System design & pipeline graph
- [Usage Guide](docs/usage.md) — Detailed CLI and API usage examples
- [Changelog](CHANGELOG.md) — Release notes & version history

## License

MIT — see [LICENSE](LICENSE) for details.
