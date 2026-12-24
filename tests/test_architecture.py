"""AST-based executable architecture boundary tests (ADR-010).

Enforces the non-negotiable rules from AGENTS.md:
1. Platform apps MUST NEVER import from business apps (e.g., apps.demo).
2. Level 0 (apps.core) MUST NEVER import from higher platform layers.
3. services.py MUST NEVER accept HttpRequest (keeps Celery/API seam pure).
"""

import ast
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APPS_DIR = BASE_DIR / "apps"

PLATFORM_APPS = frozenset({"core", "ui", "accounts", "rbac", "sysconfig", "audit"})
LEVEL_0_APPS = frozenset({"core"})


def _extract_app_imports(source: str) -> set[str]:
    """Return all top-level local app names imported via `apps.<name>`."""
    tree = ast.parse(source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if len(parts) >= 2 and parts[0] == "apps":
                    imported.add(parts[1])
        elif isinstance(node, ast.ImportFrom) and node.module:
            parts = node.module.split(".")
            if len(parts) >= 2 and parts[0] == "apps":
                imported.add(parts[1])
    return imported


def _find_http_request_leaks(source: str) -> list[str]:
    """Detect HttpRequest imports or request parameters in a services module."""
    tree = ast.parse(source)
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "django.http":
            for alias in node.names:
                if alias.name == "HttpRequest":
                    violations.append("imports HttpRequest from django.http")
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            all_args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
            for arg in all_args:
                if arg.arg == "request":
                    violations.append(f"function `{node.name}` accepts parameter named `request`")
                if arg.annotation and "HttpRequest" in ast.unparse(arg.annotation):
                    violations.append(
                        f"function `{node.name}` annotates parameter `{arg.arg}` with HttpRequest"
                    )
    return violations


def _iter_app_python_files(app_name: str) -> list[Path]:
    app_path = APPS_DIR / app_name
    if not app_path.exists():
        return []
    return [
        p
        for p in app_path.rglob("*.py")
        if "tests" not in p.parts and "migrations" not in p.parts and "__pycache__" not in p.parts
    ]


def test_platform_apps_never_import_business_apps():
    violations: list[str] = []
    for app_name in sorted(PLATFORM_APPS):
        for py_file in _iter_app_python_files(app_name):
            imported = _extract_app_imports(py_file.read_text(encoding="utf-8"))
            forbidden = imported - PLATFORM_APPS
            if forbidden:
                rel = py_file.relative_to(BASE_DIR)
                violations.append(f"{rel} imports non-platform app(s): {sorted(forbidden)}")

    assert not violations, "Platform -> Business import violation:\n" + "\n".join(violations)


def test_core_level0_never_imports_higher_platform_apps():
    violations: list[str] = []
    for app_name in sorted(LEVEL_0_APPS):
        for py_file in _iter_app_python_files(app_name):
            imported = _extract_app_imports(py_file.read_text(encoding="utf-8"))
            forbidden = imported - LEVEL_0_APPS
            if forbidden:
                rel = py_file.relative_to(BASE_DIR)
                violations.append(f"{rel} imports higher-layer app(s): {sorted(forbidden)}")

    assert not violations, "Level 0 boundary violation:\n" + "\n".join(violations)


def test_services_never_accept_http_request():
    violations: list[str] = []
    for py_file in APPS_DIR.rglob("services.py"):
        if "tests" in py_file.parts:
            continue
        leaks = _find_http_request_leaks(py_file.read_text(encoding="utf-8"))
        for leak in leaks:
            violations.append(f"{py_file.relative_to(BASE_DIR)}: {leak}")

    assert not violations, "HttpRequest leaked into services.py:\n" + "\n".join(violations)


def test_ast_guard_helpers_detect_synthetic_violations():
    """Self-test ensuring the AST scanners catch real violations instead of silent no-ops."""
    assert _extract_app_imports("from apps.demo.models import Notice") == {"demo"}
    leaks = _find_http_request_leaks(
        "from django.http import HttpRequest\ndef create_item(request: HttpRequest): pass\n"
    )
    assert len(leaks) >= 2
