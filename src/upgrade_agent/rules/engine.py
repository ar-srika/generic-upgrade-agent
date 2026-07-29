"""Rules Engine for Generic Upgrade Agent."""

from __future__ import annotations

import logging
from typing import Callable

from ..models.schemas import AnalysisResult, RuleMatch, Severity

logger = logging.getLogger(__name__)


class Rule:
    """A declarative modernization / upgrade rule."""

    def __init__(
        self,
        id: str,
        title: str,
        description: str,
        severity: Severity,
        recommendation: str,
        condition: Callable[[AnalysisResult], bool | str | RuleMatch | None],
        target_version: str | None = None,
        effort_days: float = 1.0,
        references: list[str] | None = None,
        ecosystem: str = "any",
    ) -> None:
        self.id = id
        self.title = title
        self.description = description
        self.severity = severity
        self.recommendation = recommendation
        self.condition = condition
        self.target_version = target_version
        self.effort_days = effort_days
        self.references = references or []
        self.ecosystem = ecosystem

    def evaluate(self, analysis: AnalysisResult) -> RuleMatch | None:
        """Evaluate rule against AnalysisResult. Returns RuleMatch if triggered."""
        try:
            res = self.condition(analysis)
            if not res:
                return None

            curr_ver = None
            pkg_name = None
            if isinstance(res, str):
                curr_ver = res

            return RuleMatch(
                rule_id=self.id,
                title=self.title,
                description=self.description,
                severity=self.severity,
                recommendation=self.recommendation,
                target_version=self.target_version,
                affected_package=pkg_name,
                current_version=curr_ver,
                effort_days=self.effort_days,
                references=self.references,
                ecosystem=self.ecosystem,
            )
        except Exception as exc:
            logger.warning("Error evaluating rule %s: %s", self.id, exc)
            return None


class RulesEngine:
    """Evaluates set of rules against analysis data."""

    def __init__(self, rules: list[Rule] | None = None) -> None:
        self.rules: list[Rule] = rules or []

    def register(self, rule: Rule) -> None:
        self.rules.append(rule)

    def evaluate_all(self, analysis: AnalysisResult) -> list[RuleMatch]:
        matches: list[RuleMatch] = []
        for rule in self.rules:
            match = rule.evaluate(analysis)
            if match:
                matches.append(match)
        return matches
