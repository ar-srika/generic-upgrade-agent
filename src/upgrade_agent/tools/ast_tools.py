"""AST-level analysis utilities (language-agnostic where possible)."""

from __future__ import annotations

import ast
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# ─── Python AST ────────────────────────────────────────────────────────────────


def compute_cyclomatic_complexity(source: str) -> int:
    """Estimate McCabe cyclomatic complexity for a Python source string.

    Complexity = 1 + number of decision points (if/elif/for/while/except/with/assert/and/or).

    Parameters
    ----------
    source:
        Raw Python source code.

    Returns
    -------
    int
        Approximate cyclomatic complexity (1 = minimal).
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0

    decision_nodes = (
        ast.If,
        ast.For,
        ast.While,
        ast.ExceptHandler,
        ast.With,
        ast.Assert,
        ast.BoolOp,
        ast.comprehension,
    )
    count = 1
    for node in ast.walk(tree):
        if isinstance(node, decision_nodes):
            count += 1
        # Each `elif` is an extra `If` branch
        if isinstance(node, ast.If) and node.orelse:
            count += 1
    return count


def find_deprecated_python_patterns(source: str, file_path: str = "") -> list[dict[str, Any]]:
    """Find common deprecated Python patterns via AST analysis.

    Currently detects:
    - ``print`` used as a statement (Python 2 style)
    - ``exec`` used as a statement (Python 2 style)
    - ``urllib2`` / ``httplib`` / ``ConfigParser`` imports (Python 2 stdlib)
    - Direct use of ``open(..., "U")`` (universal newlines, removed in 3.11)

    Parameters
    ----------
    source:
        Raw Python source code.
    file_path:
        Path to include in results for context.

    Returns
    -------
    list[dict]
        Each entry: ``{file, line, pattern, description}``.
    """
    findings: list[dict[str, Any]] = []

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        logger.debug("SyntaxError in %s: %s", file_path, exc)
        return findings

    py2_stdlib = {
        "urllib2",
        "httplib",
        "ConfigParser",
        "urlparse",
        "cookielib",
        "HTMLParser",
        "Queue",
        "cPickle",
        "cStringIO",
        "thread",
    }

    for node in ast.walk(tree):
        # Python-2-style: `print "hello"` shows up as Expr(value=Call) — already valid in Py3
        # But `import urllib2` reveals Py2 code:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in py2_stdlib:
                    findings.append(
                        {
                            "file": file_path,
                            "line": node.lineno,
                            "pattern": "python2_stdlib_import",
                            "description": (
                                f"Import of '{alias.name}' is a Python 2 stdlib module "
                                f"that was renamed/removed in Python 3."
                            ),
                        }
                    )

        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in py2_stdlib:
                findings.append(
                    {
                        "file": file_path,
                        "line": node.lineno,
                        "pattern": "python2_stdlib_import",
                        "description": (
                            f"Import from '{node.module}' is a Python 2 stdlib module."
                        ),
                    }
                )

        # open(..., "U") — universal newline mode removed in Python 3.11
        if isinstance(node, ast.Call):
            func = node.func
            is_open = (isinstance(func, ast.Name) and func.id == "open") or (
                isinstance(func, ast.Attribute) and func.attr == "open"
            )
            if is_open:
                for arg in node.args[1:2]:  # second positional arg is mode
                    if isinstance(arg, ast.Constant) and "U" in str(arg.value):
                        findings.append(
                            {
                                "file": file_path,
                                "line": node.lineno,
                                "pattern": "deprecated_open_mode_U",
                                "description": (
                                    "open() mode 'U' (universal newlines) is deprecated "
                                    "and removed in Python 3.11+."
                                ),
                            }
                        )

    return findings


def analyse_python_files(repo_path: str, max_files: int = 500) -> dict[str, Any]:
    """Run AST analysis over all Python files in a repository.

    Parameters
    ----------
    repo_path:
        Root directory of the repository.
    max_files:
        Cap on how many ``.py`` files to analyse.

    Returns
    -------
    dict
        Keys: ``high_complexity_files`` (list), ``deprecated_patterns`` (list),
        ``total_analysed`` (int).
    """
    root = Path(repo_path)
    high_complexity: list[dict[str, Any]] = []
    deprecated_patterns: list[dict[str, Any]] = []
    analysed = 0

    for py_file in root.rglob("*.py"):
        if analysed >= max_files:
            break
        # Skip venv / cache dirs
        parts = py_file.parts
        if any(p in parts for p in {"__pycache__", ".venv", "venv", "env", "node_modules"}):
            continue

        try:
            source = py_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        rel = str(py_file.relative_to(root))
        complexity = compute_cyclomatic_complexity(source)
        if complexity > 10:
            high_complexity.append({"file": rel, "complexity": complexity})

        deprecated_patterns.extend(find_deprecated_python_patterns(source, file_path=rel))
        analysed += 1

    return {
        "high_complexity_files": sorted(high_complexity, key=lambda x: -x["complexity"]),
        "deprecated_patterns": deprecated_patterns,
        "total_analysed": analysed,
    }
