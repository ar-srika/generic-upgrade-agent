"""Markdown report generator for Generic Upgrade Agent."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.schemas import UpgradeReport


def generate_markdown_report(report: UpgradeReport) -> str:
    """Generate a rich, production-grade Markdown report from an UpgradeReport."""
    lines: list[str] = []

    lines.append(f"# 🚀 Modernization & Upgrade Feasibility Report")
    lines.append(f"**Repository:** `{report.repo_path}`  ")
    lines.append(f"**Overall Feasibility Score:** `{report.feasibility_score:.1f} / 10`  ")
    lines.append(f"**Estimated Complexity:** `{report.complexity.value.upper()}`  ")
    lines.append(f"**Estimated Total Effort:** `{report.total_effort_days:.1f} person-days`  ")
    lines.append(f"**Risk Level:** `{report.risk_level.value.upper()}`  ")
    lines.append("")

    lines.append("---")
    lines.append("## 📌 Executive Summary")
    lines.append(report.executive_summary or "No executive summary provided.")
    lines.append("")

    # ── Tech Stack Overview ───────────────────────────────────────────────────
    if report.analysis:
        an = report.analysis
        lines.append("---")
        lines.append("## 🔍 Technical Stack Analysis")
        lines.append(f"- **Languages:** {', '.join(an.languages) or 'None'}")
        lines.append(f"- **Frameworks:** {', '.join(an.frameworks) or 'None'}")
        if an.framework_versions:
            lines.append("  - **Detected Versions:** " + ", ".join(f"`{k}`: `{v}`" for k, v in an.framework_versions.items()))
        lines.append(f"- **Build Tools:** {', '.join(b.name for b in an.build_tools) or 'None'}")
        lines.append(f"- **Total Source Files:** `{an.total_files}`")
        lines.append(f"- **Total Lines of Code:** `{an.total_lines:,}`")
        lines.append(f"- **Dependencies Detected:** `{len(an.dependencies)}`")
        lines.append("")

        if an.git_hotspots:
            lines.append("### 🔥 High-Churn & Complexity Hotspots (Git Analysis)")
            lines.append("| File Path | Cyclomatic Complexity | Git Churn | Hotspot Score |")
            lines.append("|---|:---:|:---:|:---:|")
            for h in an.git_hotspots[:10]:
                lines.append(f"| `{h.file_path}` | {h.complexity} | {h.churn_count} | **{h.hotspot_score}** |")
            lines.append("")

        if an.dependency_conflicts:
            lines.append("### ⚠️ Dependency Conflicts & Version Duplications")
            for c in an.dependency_conflicts:
                lines.append(f"- {c}")
            lines.append("")

    # ── Technical Debt ────────────────────────────────────────────────────────
    if report.debt:
        db = report.debt
        lines.append("---")
        lines.append("## 🏚️ Technical Debt Analysis")
        lines.append(f"- **Total Debt Findings:** `{len(db.items)}`")
        lines.append(f"- **Rules Engine Matches:** `{len(db.rule_matches)}`")
        lines.append(f"- **Total Debt Effort:** `{db.total_effort_days:.1f} days`")
        lines.append("")

        if db.rule_matches:
            lines.append("### 🎯 Triggered Modernization Rules")
            lines.append("| Rule ID | Severity | Title | Recommendation | Target |")
            lines.append("|---|:---:|---|---|:---:|")
            for rm in db.rule_matches:
                lines.append(f"| `{rm.rule_id}` | **{rm.severity.value.upper()}** | {rm.title} | {rm.recommendation} | `{rm.target_version or 'N/A'}` |")
            lines.append("")

        if db.items:
            lines.append("### 📋 Identified Debt Items")
            for item in db.items[:15]:
                lines.append(f"#### [{item.severity.value.upper()}] {item.title} ({item.id})")
                lines.append(f"- **Category:** `{item.category}` | **Source:** `{item.source}` | **Effort:** `{item.effort_days}d`")
                lines.append(f"- **Description:** {item.description}")
                if item.suggested_fix:
                    lines.append(f"- **Suggested Fix:** {item.suggested_fix}")
                lines.append("")

    # ── Refactor Plan ─────────────────────────────────────────────────────────
    if report.refactor_plan:
        rp = report.refactor_plan
        lines.append("---")
        lines.append("## 🔧 Refactor & Modernization Plan")
        lines.append(f"- **Total Proposed Actions:** `{len(rp.actions)}`")
        lines.append(f"- **Files Affected:** `{rp.total_files_affected}`")
        lines.append(f"- **Summary:** {rp.summary}")
        lines.append("")

        for act in rp.actions:
            lines.append(f"### Action `{act.id}`: {act.title} [{act.risk.value.upper()} RISK]")
            lines.append(f"- **Description:** {act.description}")
            lines.append(f"- **Status:** `{act.status.value}` | **Tool:** `{act.refactoring_tool or 'LLM text substitution'}`")
            lines.append("- **File Changes:**")
            for fc in act.file_changes:
                lines.append(f"  - `{fc.change_type}` `{fc.file_path}` — {fc.explanation}")
            lines.append("")

    # ── Recommendations ───────────────────────────────────────────────────────
    if report.recommendations:
        lines.append("---")
        lines.append("## 🎯 Prioritized Actionable Recommendations")
        for idx, rec in enumerate(report.recommendations, 1):
            lines.append(f"{idx}. {rec}")
        lines.append("")

    return "\n".join(lines)
