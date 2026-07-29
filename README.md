# Generic Upgrade Agent

<div align="center">

[![CI](https://github.com/ar-srika/generic-upgrade-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/ar-srika/generic-upgrade-agent/actions/workflows/ci.yml)
[![PyPI version](https://badge.fury.io/py/generic-upgrade-agent.svg)](https://badge.fury.io/py/generic-upgrade-agent)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

**AI-powered, multi-agent software repository modernisation tool powered by Google Gemini + LangGraph.**

[Installation](#installation) • [Quick Start](#quick-start) • [How It Works](#how-it-works) • [Documentation](#documentation) • [Contributing](#contributing)

</div>

---

## Overview

The **Generic Upgrade Agent** is a multi-agent AI system that automates the analysis, planning, and execution of software upgrade tasks across any tech stack — Java, Python, JavaScript/TypeScript, Go, Rust, Ruby, PHP, Dart, .NET, and more.

It breaks the upgrade problem into five specialised AI agents, each with a focused responsibility, orchestrated by a LangGraph pipeline with a **human-in-the-loop** review gate before any code changes are applied.

```
┌─────────────┐   ┌────────────┐   ┌───────────────┐   ┌──────────────────┐   ┌──────────────┐   ┌──────────────┐
│  Analysis   │ → │   Debt     │ → │   Refactor    │ → │  👤 Human Review │ → │    Test      │ → │    Report    │
│   Agent     │   │   Agent    │   │  Agent (Plan) │   │   (Approval)     │   │    Agent     │   │    Agent     │
└─────────────┘   └────────────┘   └───────────────┘   └──────────────────┘   └──────────────┘   └──────────────┘
```

## Features

- 🔍 **Universal stack detection** — 20+ languages and ecosystems (Maven, npm, pip, Cargo, Go modules, Bundler, Composer, and more)
- 🏚 **Technical debt identification** — deprecated APIs, outdated libraries, security advisories, cyclomatic complexity hotspots
- 🔧 **AI-powered refactor planning** — concrete, file-level change proposals with risk estimates
- 👤 **Human-in-the-loop gate** — review and approve/reject the proposed changes interactively before any file is touched
- 🧪 **Automated test execution** — auto-detect and run your existing test suite, detect regressions
- 📊 **Rich upgrade report** — executive summary, feasibility score, effort estimates, and a full markdown report
- 🤖 **Powered by Google Gemini** — configurable model (1.5 Pro, 1.5 Flash, 2.0 Flash)
- 🔒 **Dry-run mode** — preview all changes without touching any files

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
upgrade-agent run ./my-project
```

### 3. Specify target versions

```bash
upgrade-agent run ./my-project \
  --target python:3.12 \
  --target django:5.0 \
  --output upgrade_report.md
```

### 4. Quick scan (no LLM required)

```bash
upgrade-agent analyze ./my-project
```

## How It Works

### Agent Pipeline

| # | Agent | Responsibility |
|---|-------|---------------|
| 1 | **Analysis Agent** | Scans the repo structure, detects languages/frameworks, extracts all dependency versions |
| 2 | **Debt Agent** | Identifies technical debt: deprecated APIs, outdated libs, high-complexity hotspots, security issues |
| 3 | **Refactor Agent** | Generates a concrete, file-level refactor plan with diffs and effort estimates |
| — | **👤 Human Review** | Presents the plan for your approval — no changes are applied until you say yes |
| 4 | **Test Agent** | Runs your existing test suite, detects regressions after changes are applied |
| 5 | **Report Agent** | Synthesises everything into an executive summary with feasibility score and recommendations |

### Human-in-the-Loop Review

After the Refactor Agent produces its plan, the pipeline **pauses** and presents:

```
┌─────────────────────────────────────────────────────────────────┐
│                  ⚠  HUMAN REVIEW REQUIRED                      │
│                                                                  │
│  The Refactor Agent has produced the plan above.                │
│  Review the proposed changes carefully before approving.         │
└─────────────────────────────────────────────────────────────────┘

✅  Approve and apply all proposed changes? [y/N]:
```

You can review each proposed change, then approve or reject. If rejected, the pipeline skips the apply step and goes directly to reporting.

## Configuration

All configuration is via environment variables or a `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `GEMINI_API_KEY` | *(required)* | Your Google Gemini API key |
| `GEMINI_MODEL` | `gemini-1.5-pro` | Model: `gemini-1.5-pro`, `gemini-1.5-flash`, `gemini-2.0-flash-exp` |
| `MAX_REPO_SIZE_MB` | `100` | Maximum repo size the agent will scan |
| `DRY_RUN` | `false` | Preview changes without writing to disk |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

See [`.env.example`](.env.example) for all options.

## CLI Reference

```
Usage: upgrade-agent [OPTIONS] COMMAND [ARGS]...

  🤖  Generic Upgrade Agent — AI-powered repository modernisation.

Options:
  --version        Show the version and exit.
  --log-level TEXT Override log level.
  --help           Show this message and exit.

Commands:
  run      Run the full upgrade pipeline on REPO_PATH.
  analyze  Run only the Analysis Agent (quick scan, no LLM required).
```

### `upgrade-agent run`

```
upgrade-agent run [OPTIONS] REPO_PATH

  --target, -t NAME:VERSION  Target version (repeatable)
  --output, -o FILE          Save markdown report to file
  --thread-id TEXT           Resume a specific LangGraph run
```

## Supported Tech Stacks

| Language / Stack | Build Tool | Ecosystem |
|-----------------|-----------|-----------|
| Java / Kotlin | Maven, Gradle | maven |
| Python | pip, poetry, hatch, pipenv | pip |
| JavaScript / TypeScript | npm, yarn, pnpm | npm |
| Rust | Cargo | cargo |
| Go | Go modules | go |
| Ruby | Bundler | rubygems |
| PHP | Composer | packagist |
| Dart / Flutter | pub | pub |
| C# / .NET | dotnet | nuget |
| Swift | Swift Package Manager | spm |
| Elixir | Mix | hex |
| Scala | sbt | maven |
| Haskell | Stack, Cabal | hackage |
| Clojure | Leiningen, tools.deps | clojars |
| Docker / IaC | Docker, Terraform | — |

## Development

```bash
# Clone and install in editable mode with dev dependencies
git clone https://github.com/ar-srika/generic-upgrade-agent.git
cd generic-upgrade-agent
pip install -e ".[dev]"

# Run tests
pytest tests/ -v --cov=src/upgrade_agent

# Lint
ruff check src/ tests/
black --check src/ tests/

# Type check
mypy src/upgrade_agent/
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full contribution guide.

## Architecture

See [docs/architecture.md](docs/architecture.md) for a detailed system diagram and design decisions.

## Roadmap

- [ ] OpenRewrite integration for Java (automated apply recipes)
- [ ] ESLint autofix integration for JavaScript/TypeScript
- [ ] `2to3` integration for Python 2→3 migration
- [ ] GitHub App for PR-based upgrade workflows
- [ ] Persistent SQLite checkpointer for long-running jobs
- [ ] Web UI for report viewing
- [ ] Slack/Teams notification integration

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) and open a PR.

## License

MIT — see [LICENSE](LICENSE) for details.
