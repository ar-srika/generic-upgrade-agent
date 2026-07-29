# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- (Next changes go here)

## [0.1.0] — 2024-07-29

### Added
- Initial release of the Generic Upgrade Agent
- Five-agent LangGraph pipeline: Analysis → Debt → Refactor → Test → Report
- Human-in-the-loop review gate before any file changes are applied
- Support for 15+ tech stacks: Java/Kotlin (Maven/Gradle), Python (pip/poetry/hatch), JavaScript/TypeScript (npm), Rust (Cargo), Go, Ruby, PHP, Dart/Flutter, C#/.NET, Swift, Elixir, Scala, Haskell, Clojure
- Repository scanner with language/framework/dependency detection
- Python AST analysis for cyclomatic complexity and deprecated API detection
- Safe subprocess execution with command blocklist
- Auto test-command detection across 8+ ecosystems (pytest, npm test, mvn, gradle, go test, cargo test, rake)
- Dry-run mode (no file writes)
- Rich terminal UI with progress indicators and formatted tables
- `upgrade-agent run` and `upgrade-agent analyze` CLI commands
- Pydantic v2 schemas for all agent I/O
- Google Gemini API integration via `langchain-google-genai`
- GitHub Actions CI (lint, type check, test matrix, security scan)
- GitHub Actions release workflow (PyPI OIDC trusted publishing)
- MIT License

[Unreleased]: https://github.com/ar-srika/generic-upgrade-agent/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/ar-srika/generic-upgrade-agent/releases/tag/v0.1.0
