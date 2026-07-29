"""Click CLI entrypoint for the Generic Upgrade Agent."""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich import box

from . import __version__
from .config import get_settings
from .models.schemas import RefactorStatus, Severity

try:
    from langgraph.types import Command
except ImportError:
    Command = None  # type: ignore[misc,assignment]

console = Console()


# ─── Logging Setup ─────────────────────────────────────────────────────────────


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    # Quieten noisy third-party loggers
    for noisy in ("httpx", "httpcore", "google", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


# ─── Rich Helpers ──────────────────────────────────────────────────────────────


def _severity_color(sev: str) -> str:
    return {
        "critical": "red",
        "high": "orange3",
        "medium": "yellow",
        "low": "green",
    }.get(sev.lower(), "white")


def _print_analysis(result: Any) -> None:
    console.rule("[bold cyan]Analysis Results")
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold magenta")
    table.add_column("Field", style="cyan")
    table.add_column("Value")
    table.add_row("Languages", ", ".join(result.languages) or "—")
    table.add_row("Frameworks", ", ".join(result.frameworks) or "—")
    table.add_row("Build Tools", ", ".join(bt.name for bt in result.build_tools) or "—")
    table.add_row("Total Files", str(result.total_files))
    table.add_row("Total Lines", f"{result.total_lines:,}")
    table.add_row("Dependencies", str(len(result.dependencies)))
    console.print(table)
    console.print(Panel(result.summary, title="Summary", border_style="cyan"))


def _print_debt(result: Any) -> None:
    console.rule("[bold yellow]Debt Analysis")
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold yellow")
    table.add_column("ID", style="dim")
    table.add_column("Severity", justify="center")
    table.add_column("Title")
    table.add_column("Effort (days)", justify="right")
    for item in result.items:
        color = _severity_color(item.severity.value)
        table.add_row(
            item.id,
            f"[{color}]{item.severity.value.upper()}[/{color}]",
            item.title,
            f"{item.effort_days:.1f}",
        )
    console.print(table)
    console.print(
        Panel(
            f"Total effort: [bold]{result.total_effort_days:.1f} days[/bold]\n"
            f"Hotspot files: {', '.join(result.hotspot_files[:5]) or 'none'}\n\n"
            + result.summary,
            title="Debt Summary",
            border_style="yellow",
        )
    )


def _print_refactor_plan(plan: Any) -> None:
    console.rule("[bold blue]Proposed Refactor Plan")
    console.print(Panel(plan.summary, title="Plan Summary", border_style="blue"))
    for action in plan.actions:
        color = _severity_color(action.risk.value)
        console.print(
            Panel(
                f"[bold]{action.title}[/bold]\n"
                f"Risk: [{color}]{action.risk.value.upper()}[/{color}]  |  "
                f"Effort: {action.effort_days:.1f}d  |  "
                f"Files: {len(action.file_changes)}\n\n"
                + action.description,
                title=f"[blue]{action.id}[/blue]",
                border_style="blue",
            )
        )
        for change in action.file_changes[:3]:
            console.print(f"  [dim]  → {change.change_type} {change.file_path}[/dim]")
        if len(action.file_changes) > 3:
            console.print(f"  [dim]  … and {len(action.file_changes) - 3} more[/dim]")


def _human_review_prompt(plan: Any) -> dict:
    """Interactive CLI human-in-the-loop review."""
    _print_refactor_plan(plan)
    console.print()
    console.print(
        Panel(
            "[bold yellow]⚠  HUMAN REVIEW REQUIRED[/bold yellow]\n\n"
            "The Refactor Agent has produced the plan above.\n"
            "Review the proposed changes carefully before approving.",
            border_style="yellow",
        )
    )

    approved = click.confirm(
        "\n✅  Approve and apply all proposed changes?", default=False
    )
    feedback = ""
    if not approved:
        feedback = click.prompt("💬  Optional feedback for the report", default="", show_default=False)

    return {"approved": approved, "feedback": feedback}


# ─── CLI Group ─────────────────────────────────────────────────────────────────


@click.group()
@click.version_option(version=__version__, prog_name="upgrade-agent")
@click.option("--log-level", default=None, help="Override log level (DEBUG/INFO/WARNING/ERROR).")
@click.pass_context
def main(ctx: click.Context, log_level: str | None) -> None:
    """🤖  Generic Upgrade Agent — AI-powered repository modernisation.

    Powered by Google Gemini + LangGraph.
    """
    ctx.ensure_object(dict)
    settings = get_settings()
    level = log_level or settings.log_level
    _configure_logging(level)
    ctx.obj["settings"] = settings


# ─── `run` command ─────────────────────────────────────────────────────────────


@main.command()
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
@click.option(
    "--target",
    "-t",
    "targets",
    multiple=True,
    metavar="NAME:VERSION",
    help="Target version, e.g. --target python:3.12 --target django:5.0",
)
@click.option("--output", "-o", type=click.Path(), default=None, help="Save markdown report to file.")
@click.option("--thread-id", default=None, help="LangGraph thread ID (for resuming a run).")
@click.pass_context
def run(
    ctx: click.Context,
    repo_path: str,
    targets: tuple[str, ...],
    output: str | None,
    thread_id: str | None,
) -> None:
    """Run the full upgrade pipeline on REPO_PATH.

    \b
    Examples:
        upgrade-agent run ./my-project
        upgrade-agent run ./my-project --target python:3.12 --target django:5.0
        upgrade-agent run ./my-project --output report.md
    """
    from .orchestrator import create_graph

    target_versions: dict[str, str] = {}
    for t in targets:
        if ":" in t:
            name, version = t.split(":", 1)
            target_versions[name.strip()] = version.strip()
        else:
            console.print(f"[yellow]Warning:[/yellow] Ignoring malformed target '{t}' (expected NAME:VERSION)")

    tid = thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": tid}}

    console.print(
        Panel(
            f"[bold cyan]Generic Upgrade Agent[/bold cyan] [dim]v{__version__}[/dim]\n\n"
            f"📁  Repository : [bold]{repo_path}[/bold]\n"
            f"🎯  Targets    : {target_versions or 'auto-detect'}\n"
            f"🔑  Thread ID  : [dim]{tid}[/dim]",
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

    # ── Phase 1: Run until human review interrupt ────────────────────────────
    console.print("\n[bold]Phase 1/2:[/bold] Running Analysis → Debt → Refactor Plan…\n")

    interrupted_state: Any = None

    try:
        for event in graph.stream(initial_state, config, stream_mode="values"):
            _handle_stream_event(event)

        # Check if interrupted
        graph_state = graph.get_state(config)
        if graph_state.next and "human_review" in str(graph_state.next):
            interrupted_state = graph_state
    except Exception as exc:
        console.print(f"\n[red]Pipeline error:[/red] {exc}")
        logging.exception("Pipeline error during phase 1")
        sys.exit(1)

    # ── Phase 2: Human review ────────────────────────────────────────────────
    if interrupted_state is not None:
        current_state = graph.get_state(config)
        plan = current_state.values.get("refactor_plan")
        decision = {"approved": False, "feedback": ""}
        if plan:
            decision = _human_review_prompt(plan)
        else:
            console.print("[yellow]No refactor plan found — skipping review.[/yellow]")

        console.print(
            f"\n[bold]Phase 2/2:[/bold] "
            f"{'Applying changes → Test → Report…' if decision.get('approved') else 'Skipping apply → Test → Report…'}\n"
        )

        # Use Command(resume=...) — the modern LangGraph resume pattern
        resume_payload = {
            "approved": decision["approved"],
            "feedback": decision.get("feedback", ""),
        }
        resume_input = Command(resume=resume_payload) if Command is not None else None

        try:
            for event in graph.stream(resume_input, config, stream_mode="values"):
                _handle_stream_event(event)
        except Exception as exc:
            console.print(f"\n[red]Pipeline error in phase 2:[/red] {exc}")
            logging.exception("Pipeline error during phase 2")
            sys.exit(1)

    # ── Final report ─────────────────────────────────────────────────────────
    final_state = graph.get_state(config)
    report = final_state.values.get("report")

    if report is None:
        console.print("[red]No report was generated.[/red]")
        sys.exit(1)

    _print_final_report(report)

    if output:
        out_path = Path(output)
        out_path.write_text(report.markdown_report, encoding="utf-8")
        console.print(f"\n✅  Report saved to [bold]{out_path}[/bold]")


# ─── `analyze` command ─────────────────────────────────────────────────────────


@main.command(name="analyze")
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False, resolve_path=True))
@click.pass_context
def analyze(ctx: click.Context, repo_path: str) -> None:
    """Run only the Analysis Agent on REPO_PATH (quick scan, no LLM required for structure)."""
    from .tools.repo_scanner import scan_repository, get_repo_size_mb

    console.print(f"\n🔍  Scanning [bold]{repo_path}[/bold]…\n")
    size = get_repo_size_mb(repo_path)
    scan = scan_repository(repo_path)

    table = Table(box=box.ROUNDED, header_style="bold cyan")
    table.add_column("Property")
    table.add_column("Value")
    table.add_row("Size", f"{size:.1f} MB")
    table.add_row("Languages", ", ".join(scan["languages"]) or "—")
    table.add_row("Frameworks", ", ".join(scan["frameworks"]) or "—")
    table.add_row("Build Tools", ", ".join(bt["name"] for bt in scan["build_tools"]) or "—")
    table.add_row("Total Files", str(scan["total_files"]))
    table.add_row("Total Lines", f"{scan['total_lines']:,}")
    table.add_row("Dependencies", str(len(scan["dependencies"])))
    console.print(table)


# ─── Stream event handler ──────────────────────────────────────────────────────


def _handle_stream_event(event: dict) -> None:  # noqa: C901
    """Print a lightweight progress indicator for each completed agent node."""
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
            console.print(f"  {icon}  [green]{label}[/green]")


def _print_final_report(report: Any) -> None:
    """Render the final report in the terminal."""
    console.rule("[bold green]Final Upgrade Report")
    summary_table = Table(box=box.ROUNDED, header_style="bold green")
    summary_table.add_column("Metric")
    summary_table.add_column("Value")
    summary_table.add_row("Complexity", report.complexity.value.replace("_", " ").title())
    summary_table.add_row("Feasibility Score", f"{report.feasibility_score:.1f} / 10")
    summary_table.add_row("Total Effort", f"{report.total_effort_days:.1f} person-days")
    risk_color = _severity_color(report.risk_level.value)
    summary_table.add_row(
        "Risk Level",
        f"[{risk_color}]{report.risk_level.value.upper()}[/{risk_color}]",
    )
    console.print(summary_table)
    console.print(Panel(report.executive_summary, title="Executive Summary", border_style="green"))
    if report.recommendations:
        console.print("\n[bold]Recommendations:[/bold]")
        for i, rec in enumerate(report.recommendations, 1):
            console.print(f"  {i}. {rec}")
