"""Tests for Pydantic schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from upgrade_agent.models.schemas import (
    AnalysisResult,
    Dependency,
    BuildTool,
    DebtItem,
    DebtResult,
    FileChange,
    RefactorAction,
    RefactorPlan,
    RefactorStatus,
    Severity,
    TestSuiteResult,
    TestSuiteRun,
    UpgradeComplexity,
    UpgradeReport,
)


class TestDependency:
    def test_basic_creation(self) -> None:
        dep = Dependency(name="django", current_version="3.2.0", ecosystem="pip")
        assert dep.name == "django"
        assert dep.is_outdated is False

    def test_outdated_flag(self) -> None:
        dep = Dependency(
            name="react",
            current_version="16.8.0",
            latest_version="18.3.0",
            is_outdated=True,
            ecosystem="npm",
        )
        assert dep.is_outdated is True


class TestAnalysisResult:
    def test_default_lists(self) -> None:
        result = AnalysisResult(repo_path="/some/path")
        assert result.languages == []
        assert result.dependencies == []
        assert result.total_files == 0

    def test_with_data(self) -> None:
        result = AnalysisResult(
            repo_path="/repo",
            languages=["Python"],
            frameworks=["Django"],
            total_files=100,
        )
        assert "Python" in result.languages


class TestDebtItem:
    def test_requires_id_title_description(self) -> None:
        item = DebtItem(
            id="debt-001",
            title="Outdated Django",
            description="Django 3.2 is EOL.",
            severity=Severity.HIGH,
            category="outdated_library",
        )
        assert item.id == "debt-001"
        assert item.severity == Severity.HIGH

    def test_effort_non_negative(self) -> None:
        with pytest.raises(ValidationError):
            DebtItem(
                id="d1",
                title="t",
                description="d",
                severity=Severity.LOW,
                category="other",
                effort_days=-1.0,
            )


class TestRefactorPlan:
    def test_empty_plan(self) -> None:
        plan = RefactorPlan()
        assert plan.actions == []
        assert plan.total_effort_days == 0.0

    def test_status_enum(self) -> None:
        assert RefactorStatus.PENDING.value == "pending"
        assert RefactorStatus.APPLIED.value == "applied"


class TestUpgradeReport:
    def test_feasibility_bounds(self) -> None:
        with pytest.raises(ValidationError):
            UpgradeReport(
                repo_path="/r",
                complexity=UpgradeComplexity.LOW,
                feasibility_score=11.0,  # > 10 — invalid
                total_effort_days=5.0,
                risk_level=Severity.LOW,
            )

    def test_valid_report(self) -> None:
        report = UpgradeReport(
            repo_path="/r",
            complexity=UpgradeComplexity.MEDIUM,
            feasibility_score=7.5,
            total_effort_days=10.0,
            risk_level=Severity.MEDIUM,
        )
        assert report.feasibility_score == 7.5


class TestSeverityEnum:
    def test_values(self) -> None:
        assert Severity.CRITICAL.value == "critical"
        assert Severity.HIGH.value == "high"
        assert Severity.MEDIUM.value == "medium"
        assert Severity.LOW.value == "low"
