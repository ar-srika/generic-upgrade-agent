"""
Generic Upgrade Agent
~~~~~~~~~~~~~~~~~~~~~

A multi-agent AI system for automating software repository modernization
powered by Google Gemini and LangGraph.

Pipeline: Analysis → Debt → Refactor (Human Review) → Test → Report
"""

from importlib.metadata import version, PackageNotFoundError

try:
    __version__ = version("generic-upgrade-agent")
except PackageNotFoundError:
    __version__ = "0.0.0+dev"

__all__ = ["__version__"]
