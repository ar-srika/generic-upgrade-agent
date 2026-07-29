"""Click CLI entrypoint for Generic Upgrade Agent v0.2.0."""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any

import click
from rich import box
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .config import get_settings
from .models.schemas import Severity

try:
    from langgraph.types import Command
except ImportError:
    Command = None  # type: ignore[misc,assignment]

console = Console()


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    for noisy in ("httpx", "httpcore", "google", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


@click.group()
@click.version_option(version=__version__, prog_name="upgrade-agent")
@click.option("--log-level", default=None, help="Override log level.")
@click.pass_context
def main(ctx: click.Context, log_level: str | None) -> None:
    """🤖 Generic Upgrade Agent — AI-powered repository modernisation (v0.2.0)."""
    ctx.ensure_object(dict)
    settings = get_settings()
    level = log_level or settings.log_level
    _configure_logging(level)
    ctx.obj["settings"] = settings


@main.command()
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
@click.option("--target", "-t", "targets", multiple=True, help="Target version, e.g. -t python:3.12")
@click.option("--output", "-o", type=click.Path(), default=None, help="Save report to file (.md or .html).")
@click.option("--thread-id", default=None, help="LangGraph thread ID.")
@click.pass_context
def run(ctx: click.Context, repo_path: str, targets: tuple[str, ...], output: str | None, thread_id: str | None) -> None:
    """Run full upgrade pipeline on REPO_PATH."""
    from .orchestrator import create_graph

    target_versions: dict[str, str] = {}
    for t in targets:
        if ":" in t:
            n, v = t.split(":", 1)
            target_versions[n.strip()] = v.strip()

    tid = thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": tid}}

    console.print(
        Panel(
            f"[bold cyan]Generic Upgrade Agent[/bold cyan] [dim]v{__version__}[/dim]\n\n"
            f"📁 Repository : [bold]{repo_path}[/bold]\n"
            f"🎯 Targets    : {target_versions or 'auto-detect'}\n"
            f"🔑 Thread ID  : [dim]{tid}[/dim]",
            border_style="cyan",
        )
    )

    initial_state = {
        "repo_path": repo_path,
        "target_versions": target_versions,
        "human_approved": False,
        "human_feedback": "",
        "errors": [],
        "messages": [],
    }

    graph = create_graph()
    interrupted_state: Any = None

    try:
        for event in graph.stream(initial_state, config, stream_mode="values"):
            _handle_stream_event(event)

        graph_state = graph.get_state(config)
        if graph_state.next and "human_review" in str(graph_state.next):
            interrupted_state = graph_state
    except Exception as exc:
        console.print(f"\n[red]Pipeline error:[/red] {exc}")
        sys.exit(1)

    if interrupted_state is not None:
        current_state = graph.get_state(config)
        plan = current_state.values.get("refactor_plan")
        decision = {"approved": False, "feedback": ""}
        if plan:
            decision = _human_review_prompt(plan)

        resume_payload = {"approved": decision["approved"], "feedback": decision.get("feedback", "")}
        resume_input = Command(resume=resume_payload) if Command is not None else None

        try:
            for event in graph.stream(resume_input, config, stream_mode="values"):
                _handle_stream_event(event)
        except Exception as exc:
            console.print(f"\n[red]Pipeline error in phase 2:[/red] {exc}")
            sys.exit(1)

    final_state = graph.get_state(config)
    report = final_state.values.get("report")

    if report is None:
        console.print("[red]No report generated.[/red]")
        sys.exit(1)

    _print_final_report(report)

    if output:
        out_path = Path(output)
        if output.endswith(".html"):
            out_path.write_text(report.html_report, encoding="utf-8")
        else:
            out_path.write_text(report.markdown_report, encoding="utf-8")
        console.print(f"\n✅ Report saved to [bold]{out_path}[/bold]")


@main.command(name="analyze")
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
def analyze(repo_path: str) -> None:
    """Run structural scan and plugin detection on REPO_PATH."""
    from .tools.repo_scanner import get_repo_size_mb, scan_repository

    console.print(f"\n🔍 Scanning [bold]{repo_path}[/bold]…\n")
    size = get_repo_size_mb(repo_path)
    scan = scan_repository(repo_path)

    table = Table(box=box.ROUNDED, header_style="bold cyan")
    table.add_column("Property")
    table.add_column("Value")
    table.add_row("Size", f"{size:.1f} MB")
    table.add_row("Active Plugins", ", ".join(scan["active_plugins"]))
    table.add_row("Languages", ", ".join(scan["languages"]))
    table.add_row("Frameworks", ", ".join(scan["frameworks"]))
    table.add_row("Build Tools", ", ".join(bt["name"] for bt in scan["build_tools"]))
    table.add_row("Total Files", str(scan["total_files"]))
    table.add_row("Total Lines", f"{scan['total_lines']:,}")
    table.add_row("Dependencies", str(len(scan["dependencies"])))
    console.print(table)


@main.command(name="hotspots")
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
def hotspots(repo_path: str) -> None:
    """Analyze Git history to detect complexity + churn hotspots."""
    from .tools.git_tools import compute_git_hotspots

    console.print(f"\n🔥 Analyzing Git churn & hotspots for [bold]{repo_path}[/bold]…\n")
    results = compute_git_hotspots(repo_path)

    if not results:
        console.print("[yellow]No Git history found or no hotspots detected.[/yellow]")
        return

    table = Table(box=box.ROUNDED, header_style="bold yellow")
    table.add_column("File Path", style="cyan")
    table.add_column("Commits", justify="right")
    table.add_column("Complexity", justify="right")
    table.add_column("Hotspot Score", justify="right", style="bold yellow")
    table.add_column("Recent Authors")

    for h in results:
        table.add_row(h.file_path, str(h.churn_count), str(h.complexity), f"{h.hotspot_score:.1f}", ", ".join(h.last_authors[:2]))

    console.print(table)


@main.group(name="rules")
def rules_group() -> None:
    """Manage and evaluate modernization rules."""
    pass


@rules_group.command(name="list")
def rules_list() -> None:
    """List all built-in modernization rules."""
    from .rules import get_builtin_rules

    rules = get_builtin_rules()
    table = Table(box=box.ROUNDED, header_style="bold magenta")
    table.add_column("Rule ID", style="dim")
    table.add_column("Ecosystem", justify="center")
    table.add_column("Severity", justify="center")
    table.add_column("Title")
    table.add_column("Target")

    for r in rules:
        table.add_row(r.id, r.ecosystem, r.severity.value.upper(), r.title, r.target_version or "—")

    console.print(table)


@rules_group.command(name="check")
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
def rules_check(repo_path: str) -> None:
    """Evaluate rules engine against REPO_PATH."""
    from .models.schemas import AnalysisResult
    from .rules import get_default_engine
    from .tools.repo_scanner import scan_repository

    scan = scan_repository(repo_path)
    analysis = AnalysisResult(
        repo_path=repo_path,
        languages=scan["languages"],
        frameworks=scan["frameworks"],
        framework_versions=scan["framework_versions"],
        build_tools=[],
        dependencies=scan["dependencies"],
    )

    engine = get_default_engine()
    matches = engine.evaluate_all(analysis)

    console.print(f"\n🎯 Evaluated rules against [bold]{repo_path}[/bold]: [bold green]{len(matches)} matches found[/bold green]\n")

    table = Table(box=box.ROUNDED, header_style="bold red")
    table.add_column("Rule ID", style="dim")
    table.add_column("Severity")
    table.add_column("Title")
    table.add_column("Recommendation")

    for m in matches:
        table.add_row(m.rule_id, m.severity.value.upper(), m.title, m.recommendation)

    console.print(table)


@main.command(name="graph")
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
@click.option("--output", "-o", default="deps.dot", help="Output path for DOT graph file.")
def graph(repo_path: str, output: str) -> None:
    """Build dependency graph and export as Graphviz DOT."""
    from .tools.graph_tools import build_dependency_graph
    from .tools.repo_scanner import scan_repository

    scan = scan_repository(repo_path)
    _, dot_str, conflicts = build_dependency_graph(scan["dependencies"])

    out_p = Path(output)
    out_p.write_text(dot_str, encoding="utf-8")
    console.print(f"\n🕸 Dependency graph written to [bold]{out_p}[/bold]")
    if conflicts:
        console.print("[bold yellow]Conflicts detected:[/bold yellow]")
        for c in conflicts:
            console.print(f"  - {c}")


def _handle_stream_event(event: dict) -> None:
    node_labels = {
        "analysis": ("🔍", "Analysis complete"),
        "debt": ("🏚", "Debt analysis complete"),
        "refactor_plan": ("🔧", "Refactor plan ready"),
        "human_review": ("👤", "Human review"),
        "refactor_apply": ("⚙", "Changes applied"),
        "test": ("🧪", "Tests complete"),
        "report": ("📊", "Report generated"),
    }
    for node, (icon, label) in node_labels.items():
        if node in event:
            console.print(f"  {icon} [green]{label}[/green]")


def _human_review_prompt(plan: Any) -> dict:
    console.rule("[bold blue]Proposed Refactor Plan")
    console.print(Panel(plan.summary, title="Plan Summary", border_style="blue"))
    for action in plan.actions:
        console.print(f"• [bold]{action.id}[/bold]: {action.title} (Tool: {action.refactoring_tool or 'LLM'})")
    console.print()

    approved = click.confirm("\n✅ Approve and apply all proposed changes?", default=False)
    feedback = ""
    if not approved:
        feedback = click.prompt("💬 Optional feedback for report", default="", show_default=False)
    return {"approved": approved, "feedback": feedback}


def _print_final_report(report: Any) -> None:
    console.rule("[bold green]Final Upgrade Report")
    summary_table = Table(box=box.ROUNDED, header_style="bold green")
    summary_table.add_column("Metric")
    summary_table.add_column("Value")
    summary_table.add_row("Complexity", report.complexity.value.replace("_", " ").title())
    summary_table.add_row("Feasibility Score", f"{report.feasibility_score:.1f} / 10")
    summary_table.add_row("Total Effort", f"{report.total_effort_days:.1f} person-days")
    summary_table.add_row("Risk Level", report.risk_level.value.upper())
    console.print(summary_table)
    console.print(Panel(report.executive_summary, title="Executive Summary", border_style="green"))
