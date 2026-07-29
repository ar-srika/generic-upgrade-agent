"""Tree-sitter language-agnostic AST parsing tool."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Check if tree-sitter is installed
try:
    import tree_sitter
    import tree_sitter_python
    import tree_sitter_javascript
    import tree_sitter_java

    TREESITTER_AVAILABLE = True
except ImportError:
    TREESITTER_AVAILABLE = False


def is_treesitter_available() -> bool:
    """Check if tree-sitter libraries are available."""
    return TREESITTER_AVAILABLE


def parse_code_symbols(file_path: str, language: str = "python") -> dict[str, Any]:
    """Extract AST symbols (functions, classes, imports) using Tree-sitter.

    Parameters
    ----------
    file_path:
        Path to source file.
    language:
        Target language name: python | javascript | java

    Returns
    -------
    dict
        Symbols extracted: ``classes``, ``functions``, ``imports``, ``treesitter_used``.
    """
    path = Path(file_path)
    if not path.exists():
        return {"classes": [], "functions": [], "imports": [], "treesitter_used": False}

    code = path.read_bytes()

    if not TREESITTER_AVAILABLE:
        # Regex fallback
        return _parse_symbols_regex(code.decode(errors="ignore"), language)

    try:
        lang_obj = None
        if language == "python":
            lang_obj = tree_sitter.Language(tree_sitter_python.language())
        elif language in ("javascript", "typescript"):
            lang_obj = tree_sitter.Language(tree_sitter_javascript.language())
        elif language == "java":
            lang_obj = tree_sitter.Language(tree_sitter_java.language())

        if lang_obj is None:
            return _parse_symbols_regex(code.decode(errors="ignore"), language)

        parser = tree_sitter.Parser(lang_obj)
        tree = parser.parse(code)
        root_node = tree.root_node

        classes: list[str] = []
        functions: list[str] = []
        imports: list[str] = []

        def traverse(node: tree_sitter.Node) -> None:
            if "class" in node.type:
                # Get child identifier
                for child in node.children:
                    if child.type in ("identifier", "type_identifier", "name"):
                        classes.append(code[child.start_byte:child.end_byte].decode(errors="ignore"))
            elif "function" in node.type or "method" in node.type:
                for child in node.children:
                    if child.type in ("identifier", "name", "property_identifier"):
                        functions.append(code[child.start_byte:child.end_byte].decode(errors="ignore"))
            elif "import" in node.type:
                imports.append(code[node.start_byte:node.end_byte].decode(errors="ignore").strip())

            for child in node.children:
                traverse(child)

        traverse(root_node)

        return {
            "classes": list(dict.fromkeys(classes)),
            "functions": list(dict.fromkeys(functions)),
            "imports": list(dict.fromkeys(imports))[:20],
            "treesitter_used": True,
        }

    except Exception as exc:
        logger.warning("Tree-sitter parsing failed for %s: %s", file_path, exc)
        return _parse_symbols_regex(code.decode(errors="ignore"), language)


def _parse_symbols_regex(source: str, language: str) -> dict[str, Any]:
    import re

    classes: list[str] = []
    functions: list[str] = []
    imports: list[str] = []

    if language == "python":
        classes = re.findall(r"class\s+([A-Za-z0-9_]+)", source)
        functions = re.findall(r"def\s+([A-Za-z0-9_]+)", source)
        imports = re.findall(r"(?:import|from)\s+([A-Za-z0-9_\.]+)", source)
    elif language in ("javascript", "typescript"):
        classes = re.findall(r"class\s+([A-Za-z0-9_]+)", source)
        functions = re.findall(r"function\s+([A-Za-z0-9_]+)", source)
        imports = re.findall(r"import\s+.*?from\s+['\"](.*?)['\"]", source)
    elif language == "java":
        classes = re.findall(r"class\s+([A-Za-z0-9_]+)", source)
        functions = re.findall(r"(?:public|protected|private|static|\s)+[\w<>\[\]]+\s+([A-Za-z0-9_]+)\s*\(", source)
        imports = re.findall(r"import\s+([A-Za-z0-9_\.]+);", source)

    return {
        "classes": list(dict.fromkeys(classes)),
        "functions": list(dict.fromkeys(functions)),
        "imports": list(dict.fromkeys(imports))[:20],
        "treesitter_used": False,
    }
