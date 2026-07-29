"""Example: run only the analysis step programmatically."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow running from the repo root without installing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from upgrade_agent.tools.repo_scanner import scan_repository, get_repo_size_mb

# ── Configuration ─────────────────────────────────────────────────────────────
# Point this at any local repository
REPO_PATH = os.getenv("REPO_PATH", ".")

# ── Run ───────────────────────────────────────────────────────────────────────
print(f"Scanning: {REPO_PATH}")
print(f"Size: {get_repo_size_mb(REPO_PATH):.2f} MB\n")

scan = scan_repository(REPO_PATH)

print(f"Languages  : {scan['languages']}")
print(f"Frameworks : {scan['frameworks']}")
print(f"Build Tools: {[bt['name'] for bt in scan['build_tools']]}")
print(f"Total Files: {scan['total_files']}")
print(f"Total Lines: {scan['total_lines']:,}")
print(f"Dependencies ({len(scan['dependencies'])}):")
for dep in scan["dependencies"][:10]:
    print(f"  - {dep['name']} {dep.get('version', '')}")
if len(scan["dependencies"]) > 10:
    print(f"  … and {len(scan['dependencies']) - 10} more")
