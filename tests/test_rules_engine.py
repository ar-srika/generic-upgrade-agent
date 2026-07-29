"""Tests for Rules Engine and built-in rules."""

from __future__ import annotations

from upgrade_agent.models.schemas import AnalysisResult, Dependency
from upgrade_agent.rules import get_builtin_rules, get_default_engine


class TestRulesEngine:
    def test_builtin_rules_count(self) -> None:
        rules = get_builtin_rules()
        assert len(rules) >= 10

    def test_java_spring_boot_rule_triggered(self) -> None:
        engine = get_default_engine()
        analysis = AnalysisResult(
            repo_path="/fake",
            languages=["Java"],
            frameworks=["Spring Boot"],
            framework_versions={"spring-boot": "2.7.5", "java": "11"},
            build_tools=[],
            dependencies=[],
        )
        matches = engine.evaluate_all(analysis)
        rule_ids = [m.rule_id for m in matches]
        assert "JAVA-001" in rule_ids
        assert "JAVA-002" in rule_ids

    def test_python_django_rule_triggered(self) -> None:
        engine = get_default_engine()
        analysis = AnalysisResult(
            repo_path="/fake",
            languages=["Python"],
            frameworks=["Django"],
            framework_versions={"django": "3.2.18", "python": "3.8"},
            build_tools=[],
            dependencies=[],
        )
        matches = engine.evaluate_all(analysis)
        rule_ids = [m.rule_id for m in matches]
        assert "PY-001" in rule_ids
        assert "PY-002" in rule_ids

    def test_node_react_rule_triggered(self) -> None:
        engine = get_default_engine()
        analysis = AnalysisResult(
            repo_path="/fake",
            languages=["JavaScript"],
            frameworks=["React"],
            framework_versions={"react": "16.8.0", "node": "16.0.0"},
            build_tools=[],
            dependencies=[],
        )
        matches = engine.evaluate_all(analysis)
        rule_ids = [m.rule_id for m in matches]
        assert "NODE-001" in rule_ids
        assert "NODE-002" in rule_ids
