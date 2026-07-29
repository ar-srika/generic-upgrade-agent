"""Built-in modernization and security rules."""

from __future__ import annotations

import re
from packaging.version import InvalidVersion, Version

from ..models.schemas import AnalysisResult, Severity
from .engine import Rule, RulesEngine


def _parse_version(v_str: str | None) -> Version | None:
    if not v_str:
        return None
    # Strip leading v, ^, ~, >= etc
    clean = re.sub(r"^[^\d]+", "", v_str.strip())
    # Extract first digits semver part
    m = re.search(r"(\d+(\.\d+){0,2})", clean)
    if not m:
        return None
    try:
        return Version(m.group(1))
    except InvalidVersion:
        return None


def get_builtin_rules() -> list[Rule]:  # noqa: C901
    rules: list[Rule] = []

    # ── Java / Spring Rules ───────────────────────────────────────────────────

    rules.append(
        Rule(
            id="JAVA-001",
            title="Upgrade Java 8 / 11 to Java 17+ LTS",
            description="Java versions older than 17 LTS have reached end of primary support.",
            severity=Severity.HIGH,
            recommendation="Upgrade target Java version to 17 or 21 in pom.xml / build.gradle.",
            target_version="17",
            effort_days=2.0,
            ecosystem="java",
            references=["https://endoflife.date/java"],
            condition=lambda a: (
                a.framework_versions.get("java")
                if _parse_version(a.framework_versions.get("java")) and _parse_version(a.framework_versions.get("java")) < Version("17")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="JAVA-002",
            title="Migrate Spring Boot 2.x to Spring Boot 3.x",
            description="Spring Boot 2.x reached EOL in Nov 2023. Spring Boot 3.x requires Java 17 and Jakarta EE 9+.",
            severity=Severity.CRITICAL,
            recommendation="Use OpenRewrite `UpgradeSpringBoot_3_0` recipe to migrate dependencies and namespace javax → jakarta.",
            target_version="3.2.0",
            effort_days=5.0,
            ecosystem="java",
            references=["https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide"],
            condition=lambda a: (
                a.framework_versions.get("spring-boot")
                if _parse_version(a.framework_versions.get("spring-boot")) and _parse_version(a.framework_versions.get("spring-boot")) < Version("3.0.0")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="JAVA-003",
            title="Remediate Log4j Vulnerability (< 2.17.1)",
            description="Log4j versions before 2.17.1 suffer from critical RCE vulnerabilities (Log4Shell CVE-2021-44228).",
            severity=Severity.CRITICAL,
            recommendation="Upgrade log4j-core and log4j-api to >= 2.17.1 immediately.",
            target_version="2.23.1",
            effort_days=0.5,
            ecosystem="java",
            references=["https://logging.apache.org/log4j/2.x/security.html"],
            condition=lambda a: any(
                d.name.startswith("org.apache.logging.log4j")
                and _parse_version(d.current_version)
                and _parse_version(d.current_version) < Version("2.17.1")
                for d in a.dependencies
            ),
        )
    )

    # ── Python Rules ──────────────────────────────────────────────────────────

    rules.append(
        Rule(
            id="PY-001",
            title="Upgrade EOL Python (< 3.9) to Python 3.12",
            description="Python 3.8 and older are End-Of-Life and no longer receive security updates.",
            severity=Severity.HIGH,
            recommendation="Upgrade Python runtime requirement to >= 3.11 or 3.12.",
            target_version="3.12",
            effort_days=1.5,
            ecosystem="python",
            references=["https://devguide.python.org/versions/"],
            condition=lambda a: (
                a.framework_versions.get("python")
                if _parse_version(a.framework_versions.get("python")) and _parse_version(a.framework_versions.get("python")) < Version("3.9")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="PY-002",
            title="Migrate Django 3.x / 4.x to Django 5.x",
            description="Django 3.2 is EOL. Django 5.0+ brings async features, improved forms, and security enhancements.",
            severity=Severity.MEDIUM,
            recommendation="Upgrade Django constraint to `Django>=5.0,<6.0` and test custom middleware.",
            target_version="5.0.4",
            effort_days=3.0,
            ecosystem="python",
            references=["https://docs.djangoproject.com/en/5.0/releases/5.0/"],
            condition=lambda a: (
                a.framework_versions.get("django")
                if _parse_version(a.framework_versions.get("django")) and _parse_version(a.framework_versions.get("django")) < Version("5.0")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="PY-003",
            title="Migrate Pydantic v1 to Pydantic v2",
            description="Pydantic v1 is deprecated. Pydantic v2 offers 5-50x speedups (Rust core) with revised API.",
            severity=Severity.MEDIUM,
            recommendation="Use `bump-pydantic` tool to convert `@validator` → `@field_validator` and `.dict()` → `.model_dump()`.",
            target_version="2.7.0",
            effort_days=2.0,
            ecosystem="python",
            references=["https://docs.pydantic.dev/latest/migration/"],
            condition=lambda a: any(
                d.name.lower() == "pydantic"
                and _parse_version(d.current_version)
                and _parse_version(d.current_version) < Version("2.0.0")
                for d in a.dependencies
            ),
        )
    )

    # ── Node.js / React / Angular Rules ───────────────────────────────────────

    rules.append(
        Rule(
            id="NODE-001",
            title="Upgrade Node.js (< 18) to Node.js 20 LTS",
            description="Node.js 16 and older are EOL.",
            severity=Severity.HIGH,
            recommendation="Update package.json `engines.node` to `>=20.0.0`.",
            target_version="20.12.0",
            effort_days=1.0,
            ecosystem="nodejs",
            references=["https://nodejs.org/en/about/previous-releases"],
            condition=lambda a: (
                a.framework_versions.get("node")
                if _parse_version(a.framework_versions.get("node")) and _parse_version(a.framework_versions.get("node")) < Version("18.0.0")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="NODE-002",
            title="Migrate React < 18 to React 18 / 19",
            description="React 18 introduces Concurrent React, automatic batching, and new hooks.",
            severity=Severity.MEDIUM,
            recommendation="Update `react` & `react-dom` to `^18.2.0`, update `ReactDOM.render` to `createRoot`.",
            target_version="18.3.1",
            effort_days=2.0,
            ecosystem="nodejs",
            references=["https://react.dev/blog/2022/03/08/react-18-upgrade-guide"],
            condition=lambda a: (
                a.framework_versions.get("react")
                if _parse_version(a.framework_versions.get("react")) and _parse_version(a.framework_versions.get("react")) < Version("18.0.0")
                else None
            ),
        )
    )

    rules.append(
        Rule(
            id="NODE-003",
            title="Migrate Legacy AngularJS to Angular 17+",
            description="AngularJS 1.x reached End of Life in Jan 2022 and receives no security updates.",
            severity=Severity.CRITICAL,
            recommendation="Migrate AngularJS components to modern Angular (v17+) standalone components using Angular CLI schematics.",
            target_version="17.3.0",
            effort_days=15.0,
            ecosystem="nodejs",
            references=["https://angular.dev/update-guide"],
            condition=lambda a: any(d.name == "angular" or d.name == "angularjs" for d in a.dependencies),
        )
    )

    # ── Generic / Security Rules ─────────────────────────────────────────────

    rules.append(
        Rule(
            id="SEC-001",
            title="Outdated Critical Dependencies Found",
            description="More than 5 outdated dependencies detected in the repository manifest.",
            severity=Severity.MEDIUM,
            recommendation="Run package manager audit (`npm audit`, `pip list --outdated`, `mvn versions:display-dependency-updates`).",
            effort_days=1.0,
            ecosystem="any",
            condition=lambda a: "5+" if sum(1 for d in a.dependencies if d.is_outdated) >= 5 else None,
        )
    )

    return rules


def get_default_engine() -> RulesEngine:
    engine = RulesEngine()
    for r in get_builtin_rules():
        engine.register(r)
    return engine
