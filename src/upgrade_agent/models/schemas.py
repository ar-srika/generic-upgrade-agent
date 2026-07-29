"""Pydantic schemas for all agent inputs and outputs."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ─── Enums ─────────────────────────────────────────────────────────────────────


class Severity(str, Enum):
    """Risk / severity level used across multiple schemas."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RefactorStatus(str, Enum):
    """Lifecycle status of a refactor action."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPLIED = "applied"
    FAILED = "failed"


class UpgradeComplexity(str, Enum):
    """Overall estimated upgrade complexity."""

    TRIVIAL = "trivial"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


# ─── Analysis Agent ────────────────────────────────────────────────────────────


class Dependency(BaseModel):
    """A single project dependency."""

    name: str = Field(..., description="Dependency name (e.g. 'django', 'spring-boot').")
    current_version: str | None = Field(None, description="Detected version string.")
    latest_version: str | None = Field(None, description="Latest available version (if known).")
    is_outdated: bool = Field(False, description="True when current < latest.")
    ecosystem: str = Field(..., description="Package ecosystem (pip, npm, maven, cargo …).")


class BuildTool(BaseModel):
    """Detected build / package manager tool."""

    name: str = Field(..., description="Tool name (Maven, Gradle, npm, pip, cargo …).")
    config_file: str = Field(..., description="Path to the primary config file.")
    version: str | None = Field(None, description="Detected tool version.")


class AnalysisResult(BaseModel):
    """Output of the Analysis Agent."""

    repo_path: str = Field(..., description="Absolute path of the scanned repository.")
    languages: list[str] = Field(default_factory=list, description="Detected programming languages.")
    frameworks: list[str] = Field(default_factory=list, description="Detected frameworks.")
    build_tools: list[BuildTool] = Field(default_factory=list, description="Detected build tools.")
    dependencies: list[Dependency] = Field(
        default_factory=list, description="All extracted dependencies."
    )
    total_files: int = Field(0, description="Total number of source files.")
    total_lines: int = Field(0, description="Approximate total lines of code.")
    summary: str = Field("", description="Human-readable summary of the analysis.")
    raw_metadata: dict[str, Any] = Field(
        default_factory=dict, description="Extra metadata from the scanner."
    )


# ─── Debt Agent ────────────────────────────────────────────────────────────────


class DebtItem(BaseModel):
    """A single technical debt finding."""

    id: str = Field(..., description="Unique identifier for this debt item.")
    title: str = Field(..., description="Short title of the debt item.")
    description: str = Field(..., description="Detailed description of the problem.")
    file_path: str | None = Field(None, description="File where the debt was found.")
    line_number: int | None = Field(None, description="Line number (1-indexed).")
    severity: Severity = Field(..., description="Risk severity level.")
    category: str = Field(
        ...,
        description="Category: deprecated_api | outdated_library | security | complexity | other",
    )
    suggested_fix: str | None = Field(None, description="Brief suggestion on how to fix.")
    effort_days: float = Field(0.0, ge=0, description="Estimated effort in person-days.")


class DebtResult(BaseModel):
    """Output of the Debt Agent."""

    items: list[DebtItem] = Field(default_factory=list, description="All identified debt items.")
    total_effort_days: float = Field(
        0.0, description="Total estimated effort across all debt items."
    )
    hotspot_files: list[str] = Field(
        default_factory=list, description="Files with the most concentrated debt."
    )
    summary: str = Field("", description="Human-readable debt summary.")


# ─── Refactor Agent ────────────────────────────────────────────────────────────


class FileChange(BaseModel):
    """A proposed change to a single file."""

    file_path: str = Field(..., description="Repository-relative path to the file.")
    change_type: str = Field(
        ..., description="Type of change: modify | create | delete | rename"
    )
    original_snippet: str | None = Field(
        None, description="Original code snippet (for context / diff display)."
    )
    new_snippet: str | None = Field(None, description="Replacement code snippet.")
    explanation: str = Field(..., description="Why this change is necessary.")
    automated: bool = Field(
        True,
        description="True if the agent can apply this automatically; False if manual intervention needed.",
    )


class RefactorAction(BaseModel):
    """A grouped refactor action (may touch multiple files)."""

    id: str = Field(..., description="Unique identifier for this action.")
    title: str = Field(..., description="Short title.")
    description: str = Field(..., description="Full description of what will change and why.")
    debt_item_ids: list[str] = Field(
        default_factory=list, description="IDs of DebtItems this resolves."
    )
    file_changes: list[FileChange] = Field(default_factory=list, description="File-level changes.")
    status: RefactorStatus = Field(RefactorStatus.PENDING, description="Approval / execution status.")
    effort_days: float = Field(0.0, ge=0, description="Estimated effort.")
    risk: Severity = Field(Severity.LOW, description="Risk of this change breaking things.")


class RefactorPlan(BaseModel):
    """Output of the Refactor Agent planning phase."""

    actions: list[RefactorAction] = Field(
        default_factory=list, description="Proposed refactor actions."
    )
    total_files_affected: int = Field(0, description="Total number of files that will change.")
    total_effort_days: float = Field(0.0, description="Total effort estimate.")
    summary: str = Field("", description="Human-readable plan summary for review.")


# ─── Test Agent ────────────────────────────────────────────────────────────────


class TestSuiteRun(BaseModel):
    """Result of a single test execution."""

    command: str = Field(..., description="The command that was executed.")
    exit_code: int = Field(..., description="Process exit code (0 = success).")
    passed: int = Field(0, description="Number of tests passed.")
    failed: int = Field(0, description="Number of tests failed.")
    skipped: int = Field(0, description="Number of tests skipped.")
    duration_seconds: float = Field(0.0, description="Execution duration.")
    output: str = Field("", description="Captured stdout/stderr (truncated).")


class TestSuiteResult(BaseModel):
    """Output of the Test Agent."""

    baseline_run: TestSuiteRun | None = Field(None, description="Tests run BEFORE refactoring.")
    post_run: TestSuiteRun | None = Field(None, description="Tests run AFTER refactoring.")
    coverage_before: float | None = Field(None, ge=0, le=100, description="Coverage % before.")
    coverage_after: float | None = Field(None, ge=0, le=100, description="Coverage % after.")
    regressions: list[str] = Field(
        default_factory=list, description="Test names that newly failed after refactor."
    )
    summary: str = Field("", description="Human-readable test result summary.")


# ─── Report Agent ──────────────────────────────────────────────────────────────


class UpgradeReport(BaseModel):
    """Final output of the full upgrade pipeline."""

    repo_path: str = Field(..., description="Repository that was analysed.")
    complexity: UpgradeComplexity = Field(..., description="Overall upgrade complexity estimate.")
    feasibility_score: float = Field(
        ..., ge=0, le=10, description="Upgrade feasibility score (0 = impossible, 10 = trivial)."
    )
    total_effort_days: float = Field(..., description="Total estimated effort in person-days.")
    risk_level: Severity = Field(..., description="Overall risk level.")
    # Sub-results
    analysis: AnalysisResult | None = None
    debt: DebtResult | None = None
    refactor_plan: RefactorPlan | None = None
    test_results: TestSuiteResult | None = None
    # Content
    executive_summary: str = Field("", description="Short executive summary.")
    recommendations: list[str] = Field(
        default_factory=list, description="Prioritised action items."
    )
    markdown_report: str = Field("", description="Full markdown report (ready to save as .md).")
