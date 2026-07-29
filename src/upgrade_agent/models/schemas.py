"""Pydantic schemas for all agent inputs and outputs — v0.2.0."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Enums ─────────────────────────────────────────────────────────────────────


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RefactorStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    FAILED = "failed"


class UpgradeComplexity(str, Enum):
    TRIVIAL = "trivial"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


# ─── Analysis Agent ────────────────────────────────────────────────────────────


class Dependency(BaseModel):
    name: str = Field(..., description="Dependency name.")
    current_version: str | None = Field(None, description="Detected version string.")
    latest_version: str | None = Field(None, description="Latest available version.")
    is_outdated: bool = Field(False, description="True when current < latest.")
    ecosystem: str = Field(..., description="Package ecosystem (pip, npm, maven, cargo …).")
    dev_dependency: bool = Field(False, description="True if this is a dev/test dependency.")


class BuildTool(BaseModel):
    name: str = Field(..., description="Tool name (Maven, Gradle, npm, pip, cargo …).")
    config_file: str = Field(..., description="Path to the primary config file.")
    version: str | None = Field(None, description="Detected tool version.")


class HotspotFile(BaseModel):
    """A file identified as a complexity + churn hotspot via git history analysis."""

    file_path: str = Field(..., description="Repository-relative file path.")
    churn_count: int = Field(0, description="Number of commits touching this file.")
    complexity: int = Field(0, description="Cyclomatic complexity score.")
    hotspot_score: float = Field(0.0, description="churn × complexity composite score.")
    last_authors: list[str] = Field(default_factory=list, description="Recent committers.")


class DebtScore(BaseModel):
    """Composite debt score for a single file."""

    file_path: str = Field(..., description="Repository-relative path.")
    score: float = Field(0.0, ge=0, le=100, description="Composite debt score 0–100.")
    band: Severity = Field(Severity.LOW, description="Severity band derived from score.")
    rule_hits: list[str] = Field(default_factory=list, description="Rule IDs triggered for this file.")
    hotspot_score: float = Field(0.0, description="Git churn × complexity score.")
    churn_count: int = Field(0, description="Number of commits in last 6 months.")
    complexity: int = Field(0, description="Cyclomatic complexity.")
    semgrep_findings: int = Field(0, description="Number of Semgrep findings in this file.")


class SemgrepFinding(BaseModel):
    """A single finding from Semgrep static analysis."""

    rule_id: str = Field(..., description="Semgrep rule identifier.")
    file_path: str = Field(..., description="File where the finding was detected.")
    line: int = Field(0, description="Line number.")
    message: str = Field(..., description="Human-readable finding message.")
    severity: Severity = Field(Severity.MEDIUM, description="Finding severity.")
    category: str = Field("", description="Category tag (security, correctness, performance …).")


class AnalysisResult(BaseModel):
    """Output of the Analysis Agent — v0.2.0."""

    repo_path: str = Field(..., description="Absolute path of the scanned repository.")
    languages: list[str] = Field(default_factory=list, description="Detected programming languages.")
    frameworks: list[str] = Field(default_factory=list, description="Detected frameworks.")
    framework_versions: dict[str, str] = Field(
        default_factory=dict,
        description='Exact detected versions per framework, e.g. {"django": "4.2.3"}.',
    )
    build_tools: list[BuildTool] = Field(default_factory=list, description="Detected build tools.")
    dependencies: list[Dependency] = Field(default_factory=list, description="All extracted dependencies.")
    total_files: int = Field(0, description="Total number of source files.")
    total_lines: int = Field(0, description="Approximate total lines of code.")
    # v0.2.0 additions
    git_hotspots: list[HotspotFile] = Field(
        default_factory=list, description="Top hotspot files ranked by churn × complexity."
    )
    debt_scores: list[DebtScore] = Field(
        default_factory=list, description="Per-file debt scores."
    )
    semgrep_findings: list[SemgrepFinding] = Field(
        default_factory=list, description="Findings from Semgrep static analysis."
    )
    dependency_graph_dot: str = Field(
        "", description="Dependency graph in DOT/Graphviz format."
    )
    dependency_conflicts: list[str] = Field(
        default_factory=list, description="Detected dependency version conflicts."
    )
    active_plugins: list[str] = Field(
        default_factory=list, description="Plugin names used for analysis."
    )
    summary: str = Field("", description="Human-readable summary of the analysis.")
    raw_metadata: dict[str, Any] = Field(default_factory=dict, description="Extra metadata.")


# ─── Rules Engine ──────────────────────────────────────────────────────────────


class RuleMatch(BaseModel):
    """A triggered upgrade rule match."""

    rule_id: str = Field(..., description="Unique rule identifier.")
    title: str = Field(..., description="Rule title.")
    description: str = Field(..., description="Detailed description.")
    severity: Severity = Field(..., description="Severity level.")
    recommendation: str = Field(..., description="Recommended action.")
    target_version: str | None = Field(None, description="Recommended target version.")
    affected_package: str | None = Field(None, description="Package that triggered the rule.")
    current_version: str | None = Field(None, description="Detected current version.")
    effort_days: float = Field(0.0, description="Estimated remediation effort.")
    references: list[str] = Field(default_factory=list, description="Links to migration guides.")
    ecosystem: str = Field("", description="Ecosystem (java, python, nodejs, any).")


# ─── Debt Agent ────────────────────────────────────────────────────────────────


class DebtItem(BaseModel):
    """A single technical debt finding."""

    id: str = Field(..., description="Unique identifier for this debt item.")
    title: str = Field(..., description="Short title.")
    description: str = Field(..., description="Detailed description.")
    file_path: str | None = Field(None, description="File where found.")
    line_number: int | None = Field(None, description="Line number (1-indexed).")
    severity: Severity = Field(..., description="Risk severity level.")
    category: str = Field(..., description="Category: deprecated_api | outdated_library | security | complexity | rule_violation | other")
    suggested_fix: str | None = Field(None, description="Brief suggestion.")
    effort_days: float = Field(0.0, ge=0, description="Estimated effort in person-days.")
    rule_id: str | None = Field(None, description="Rules engine rule ID if triggered by a rule.")
    source: str = Field("llm", description="Source: llm | rules_engine | semgrep | git_hotspot")


class DebtResult(BaseModel):
    """Output of the Debt Agent — v0.2.0."""

    items: list[DebtItem] = Field(default_factory=list, description="All identified debt items.")
    rule_matches: list[RuleMatch] = Field(
        default_factory=list, description="Triggered rules engine matches."
    )
    total_effort_days: float = Field(0.0, description="Total estimated effort.")
    hotspot_files: list[str] = Field(default_factory=list, description="Top hotspot file paths.")
    top_debt_scores: list[DebtScore] = Field(
        default_factory=list, description="Top 10 files by composite debt score."
    )
    summary: str = Field("", description="Human-readable debt summary.")


# ─── Refactor Agent ────────────────────────────────────────────────────────────


class FileChange(BaseModel):
    file_path: str = Field(..., description="Repository-relative path.")
    change_type: str = Field(..., description="modify | create | delete | rename")
    original_snippet: str | None = Field(None, description="Original code snippet.")
    new_snippet: str | None = Field(None, description="Replacement snippet.")
    explanation: str = Field(..., description="Why this change is needed.")
    automated: bool = Field(True, description="Can be applied automatically.")
    tool_applied: str | None = Field(None, description="Refactoring tool that applied this change (openrewrite/2to3/eslint/llm).")


class RefactorAction(BaseModel):
    id: str = Field(..., description="Unique identifier.")
    title: str = Field(..., description="Short title.")
    description: str = Field(..., description="Full description.")
    debt_item_ids: list[str] = Field(default_factory=list)
    rule_ids: list[str] = Field(default_factory=list, description="Rules engine rule IDs addressed.")
    file_changes: list[FileChange] = Field(default_factory=list)
    status: RefactorStatus = Field(RefactorStatus.PENDING)
    effort_days: float = Field(0.0, ge=0)
    risk: Severity = Field(Severity.LOW)
    refactoring_tool: str | None = Field(None, description="Tool to use: openrewrite | 2to3 | eslint | llm")


class RefactorPlan(BaseModel):
    actions: list[RefactorAction] = Field(default_factory=list)
    total_files_affected: int = Field(0)
    total_effort_days: float = Field(0.0)
    summary: str = Field("")
    tool_availability: dict[str, bool] = Field(
        default_factory=dict, description="Which refactoring tools are available on this host."
    )


# ─── Test Agent ────────────────────────────────────────────────────────────────


class TestSuiteRun(BaseModel):
    command: str = Field(...)
    exit_code: int = Field(...)
    passed: int = Field(0)
    failed: int = Field(0)
    skipped: int = Field(0)
    duration_seconds: float = Field(0.0)
    output: str = Field("")


class TestSuiteResult(BaseModel):
    baseline_run: TestSuiteRun | None = Field(None)
    post_run: TestSuiteRun | None = Field(None)
    coverage_before: float | None = Field(None, ge=0, le=100)
    coverage_after: float | None = Field(None, ge=0, le=100)
    regressions: list[str] = Field(default_factory=list)
    summary: str = Field("")


# ─── Report Agent ──────────────────────────────────────────────────────────────


class UpgradeReport(BaseModel):
    repo_path: str = Field(...)
    complexity: UpgradeComplexity = Field(...)
    feasibility_score: float = Field(..., ge=0, le=10)
    total_effort_days: float = Field(...)
    risk_level: Severity = Field(...)
    analysis: AnalysisResult | None = None
    debt: DebtResult | None = None
    refactor_plan: RefactorPlan | None = None
    test_results: TestSuiteResult | None = None
    executive_summary: str = Field("")
    recommendations: list[str] = Field(default_factory=list)
    markdown_report: str = Field("", description="Full markdown report.")
    html_report: str = Field("", description="Self-contained HTML report.")
