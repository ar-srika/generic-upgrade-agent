"""HTML report generator using Jinja2."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, FileSystemLoader

if TYPE_CHECKING:
    from ..models.schemas import UpgradeReport

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent / "templates"


def generate_html_report(report: UpgradeReport) -> str:
    """Render self-contained HTML report from UpgradeReport."""
    try:
        env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)
        template = env.get_template("report.html.j2")
        return template.render(report=report)
    except Exception as exc:
        logger.error("Error rendering HTML report with Jinja2: %s", exc)
        # Fallback minimal HTML
        return f"<html><body><h1>Report for {report.repo_path}</h1><p>Feasibility: {report.feasibility_score}</p></body></html>"
