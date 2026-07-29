"""Report package."""

from .html_report import generate_html_report
from .markdown_report import generate_markdown_report

__all__ = ["generate_markdown_report", "generate_html_report"]
