"""Tests for Markdown and HTML report generation."""

from __future__ import annotations

from upgrade_agent.models.schemas import Severity, UpgradeComplexity, UpgradeReport
from upgrade_agent.report import generate_html_report, generate_markdown_report


class TestReportGenerators:
    def test_markdown_and_html_generation(self) -> None:
        report = UpgradeReport(
            repo_path="/fake/repo",
            complexity=UpgradeComplexity.MEDIUM,
            feasibility_score=8.5,
            total_effort_days=4.5,
            risk_level=Severity.MEDIUM,
            executive_summary="Modernization is feasible with low risk.",
            recommendations=["Upgrade Python to 3.12", "Upgrade Django to 5.0"],
        )

        md = generate_markdown_report(report)
        assert "# 🚀 Modernization & Upgrade Feasibility Report" in md
        assert "8.5 / 10" in md

        html = generate_html_report(report)
        assert "Modernization &amp; Upgrade Report" in html or "Modernization & Upgrade Report" in html or "Report for" in html
        assert "8.5" in html
