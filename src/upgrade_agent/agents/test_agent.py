"""Test Agent — run existing tests and detect regressions after refactoring."""

from __future__ import annotations

import logging
import re
import time
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..models.schemas import TestSuiteResult, TestSuiteRun
from ..state import UpgradeState
from ..tools.shell_tools import detect_test_command, run_command

logger = logging.getLogger(__name__)

_MAX_OUTPUT_CHARS = 4000  # truncate captured output before sending to LLM


def _run_tests(repo_path: str) -> TestRun | None:
    """Auto-detect and execute the test suite for the given repository.

    Returns ``None`` if no test command could be detected.
    """
    cmd = detect_test_command(repo_path)
    if cmd is None:
        logger.warning("[TestAgent] No test command detected for %s", repo_path)
        return None

    logger.info("[TestAgent] Running: %s", " ".join(cmd))
    start = time.monotonic()

    result = run_command(cmd, cwd=repo_path, timeout=300)
    duration = time.monotonic() - start

    stdout = (result.stdout or "")[:_MAX_OUTPUT_CHARS]
    stderr = (result.stderr or "")[:_MAX_OUTPUT_CHARS]
    combined = f"{stdout}\n{stderr}".strip()

    # Parse pytest-style output  e.g. "5 passed, 2 failed, 1 skipped"
    passed = failed = skipped = 0
    if m := re.search(r"(\d+) passed", combined):
        passed = int(m.group(1))
    if m := re.search(r"(\d+) failed", combined):
        failed = int(m.group(1))
    if m := re.search(r"(\d+) skipped", combined):
        skipped = int(m.group(1))

    return TestSuiteRun(
        command=" ".join(cmd),
        exit_code=result.returncode,
        passed=passed,
        failed=failed,
        skipped=skipped,
        duration_seconds=round(duration, 2),
        output=combined,
    )


def _parse_coverage(output: str) -> float | None:
    """Extract overall coverage % from pytest-cov output."""
    match = re.search(r"TOTAL\s+\d+\s+\d+\s+(\d+)%", output)
    if match:
        return float(match.group(1))
    return None


def _build_llm() -> ChatGoogleGenerativeAI:
    cfg = get_settings()
    return ChatGoogleGenerativeAI(
        model=cfg.gemini_model,
        google_api_key=cfg.gemini_api_key,
        temperature=0.1,
    )


def run(state: UpgradeState) -> dict[str, Any]:
    """Test Agent node.

    Runs the repository's test suite (before and after refactoring if applicable)
    and uses Gemini to produce a :class:`~upgrade_agent.models.schemas.TestSuiteResult`.

    Parameters
    ----------
    state:
        Current pipeline state.

    Returns
    -------
    dict
        Partial state update with ``test_result`` and appended ``messages``.
    """
    repo_path = state["repo_path"]
    logger.info("[TestAgent] Running test suite for: %s", repo_path)

    settings = get_settings()

    post_run: TestRun | None = None
    if not settings.dry_run:
        post_run = _run_tests(repo_path)
    else:
        logger.info("[TestAgent] Dry-run mode — skipping live test execution.")

    coverage_after = _parse_coverage(post_run.output) if post_run else None

    # ── LLM analysis ──────────────────────────────────────────────────────────
    llm = _build_llm()
    structured_llm = llm.with_structured_output(TestSuiteResult)

    refactor_plan = state.get("refactor_plan")
    applied_actions = []
    if refactor_plan:
        from ..models.schemas import RefactorStatus
        applied_actions = [a for a in refactor_plan.actions if a.status == RefactorStatus.APPLIED]

    prompt_content = f"""You are the Test Agent of the Generic Upgrade Agent.

Analyse the test execution results below and produce a TestResult.

## Repository: {repo_path}
## Dry Run: {settings.dry_run}
## Applied Refactor Actions: {len(applied_actions)}

## Post-Refactor Test Run
{"(skipped — dry run or no test command detected)" if post_run is None else f"""
- Command: {post_run.command}
- Exit Code: {post_run.exit_code}
- Passed: {post_run.passed}
- Failed: {post_run.failed}
- Skipped: {post_run.skipped}
- Duration: {post_run.duration_seconds}s
- Coverage: {coverage_after}%
- Output (truncated):
```
{post_run.output[:2000]}
```
"""}

## Applied Changes
{chr(10).join(f"  - {a.title}: {[c.file_path for c in a.file_changes]}" for a in applied_actions)}

Produce a TestResult with:
- The post_run data above
- Any regressions you can identify from the output
- A `summary` explaining what passed, what failed, and whether the refactor is safe.
"""

    user_message = HumanMessage(content=prompt_content)
    logger.info("[TestAgent] Invoking Gemini for test analysis…")

    result: TestSuiteResult = structured_llm.invoke([user_message])

    # Ensure actual run data is preserved
    if post_run:
        result = result.model_copy(
            update={
                "post_run": post_run,
                "coverage_after": coverage_after,
            }
        )

    logger.info(
        "[TestAgent] Done — %d regressions found",
        len(result.regressions),
    )

    return {
        "test_result": result,
        "messages": [user_message],
    }
