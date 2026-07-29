"""Tests for the AST analysis tools."""

from __future__ import annotations

import pytest

from upgrade_agent.tools.ast_tools import (
    compute_cyclomatic_complexity,
    find_deprecated_python_patterns,
    analyse_python_files,
)


class TestComputeCyclomaticComplexity:
    def test_simple_function(self) -> None:
        source = "def foo():\n    return 1\n"
        assert compute_cyclomatic_complexity(source) == 1

    def test_single_if(self) -> None:
        source = "def foo(x):\n    if x:\n        return 1\n    return 0\n"
        # 1 base + 1 if + 1 orelse = 3
        cc = compute_cyclomatic_complexity(source)
        assert cc >= 2

    def test_high_complexity(self) -> None:
        # Lots of if/elif/for/while
        source = """
def complex(x, y, z):
    if x > 0:
        if y > 0:
            for i in range(10):
                if z > 0:
                    while z:
                        if x and y:
                            pass
                        elif z:
                            pass
    return x
"""
        assert compute_cyclomatic_complexity(source) >= 10

    def test_syntax_error_returns_zero(self) -> None:
        assert compute_cyclomatic_complexity("def foo(:\n    pass") == 0

    def test_empty_string(self) -> None:
        assert compute_cyclomatic_complexity("") == 1


class TestFindDeprecatedPythonPatterns:
    def test_detects_urllib2_import(self) -> None:
        source = "import urllib2\n\ndata = urllib2.urlopen('http://x.com')\n"
        findings = find_deprecated_python_patterns(source, "test.py")
        assert len(findings) > 0
        assert any("urllib2" in f["description"] for f in findings)

    def test_detects_httplib_import(self) -> None:
        source = "import httplib\nconn = httplib.HTTPConnection('localhost')\n"
        findings = find_deprecated_python_patterns(source)
        assert any("httplib" in f["description"] for f in findings)

    def test_detects_from_import(self) -> None:
        source = "from ConfigParser import SafeConfigParser\n"
        findings = find_deprecated_python_patterns(source)
        assert len(findings) > 0

    def test_no_false_positives_modern_code(self) -> None:
        source = (
            "import os\nimport sys\nfrom pathlib import Path\n\n"
            "def main() -> None:\n    print('hello')\n"
        )
        findings = find_deprecated_python_patterns(source)
        assert findings == []

    def test_detects_open_U_mode(self) -> None:
        source = "f = open('file.txt', 'rU')\n"
        findings = find_deprecated_python_patterns(source)
        assert any("universal newlines" in f["description"] for f in findings)

    def test_includes_file_path(self) -> None:
        source = "import urllib2\n"
        findings = find_deprecated_python_patterns(source, file_path="src/legacy.py")
        assert findings[0]["file"] == "src/legacy.py"

    def test_syntax_error_returns_empty(self) -> None:
        findings = find_deprecated_python_patterns("def foo(:\n    pass")
        assert findings == []


class TestAnalysePythonFiles:
    def test_analyses_python_repo(self, sample_python_repo: str) -> None:
        result = analyse_python_files(sample_python_repo)
        assert result["total_analysed"] > 0

    def test_finds_deprecated_in_sample(self, sample_python_repo: str) -> None:
        # sample_python_repo has `import urllib2`
        result = analyse_python_files(sample_python_repo)
        assert len(result["deprecated_patterns"]) > 0

    def test_empty_repo(self, empty_repo: str) -> None:
        result = analyse_python_files(empty_repo)
        assert result["total_analysed"] == 0
        assert result["deprecated_patterns"] == []
        assert result["high_complexity_files"] == []
