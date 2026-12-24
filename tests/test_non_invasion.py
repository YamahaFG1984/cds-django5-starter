"""Non-invasion proof tests: start_module generator quality & true demo-removal verification."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from tests.test_architecture import _find_http_request_leaks

BASE_DIR = Path(__file__).resolve().parent.parent


def test_start_module_generates_ruff_clean_zero_invasion_skeleton(tmp_path: Path):
    # Invalid / reserved module names must be rejected cleanly
    for bad_name in ("core", "accounts", "BadName", "123invalid", "class"):
        with pytest.raises(CommandError):
            call_command("start_module", bad_name, target_dir=str(tmp_path))

    # Generate a real module skeleton
    call_command("start_module", "work_orders", title="工单管理", target_dir=str(tmp_path))
    mod_dir = tmp_path / "work_orders"
    expected_files = [
        "__init__.py",
        "apps.py",
        "models.py",
        "selectors.py",
        "services.py",
        "forms.py",
        "views.py",
        "urls.py",
        "menus.py",
        "widgets.py",
        "admin.py",
        "templates/work_orders/item_list.html",
        "templates/work_orders/partials/item_table.html",
        "templates/work_orders/partials/item_form_modal.html",
        "tests/__init__.py",
        "tests/test_work_orders.py",
    ]
    for rel in expected_files:
        assert (mod_dir / rel).exists(), f"Missing generated file: {rel}"

    # Duplicate target directory rejected
    with pytest.raises(CommandError, match="already exists"):
        call_command("start_module", "work_orders", target_dir=str(tmp_path))

    # Generated services.py strictly obeys zero-HttpRequest AST guardrail
    leaks = _find_http_request_leaks((mod_dir / "services.py").read_text(encoding="utf-8"))
    assert not leaks, f"Generated services.py violated AST rule: {leaks}"

    # Generated module passes ruff check & ruff format --check
    ruff_bin = Path(sys.executable).parent / "ruff"
    check_res = subprocess.run(
        [str(ruff_bin), "check", "--config", str(BASE_DIR / "pyproject.toml"), str(mod_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_res.returncode == 0, f"ruff check failed:\n{check_res.stdout}\n{check_res.stderr}"

    fmt_res = subprocess.run(
        [
            str(ruff_bin),
            "format",
            "--check",
            "--config",
            str(BASE_DIR / "pyproject.toml"),
            str(mod_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert fmt_res.returncode == 0, f"ruff format failed:\n{fmt_res.stdout}\n{fmt_res.stderr}"


def test_removing_demo_app_leaves_platform_100_percent_functional():
    """Boot Django with DJANGO_EXCLUDE_DEMO=1 and verify zero demo leakage & passing core tests."""
    env = {
        **os.environ,
        "DJANGO_EXCLUDE_DEMO": "1",
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
    }

    # 1. Verify Django boot, registries, and URL routing without apps.demo
    probe_script = "\n".join(
        [
            "import django",
            "django.setup()",
            "from django.apps import apps",
            "from django.urls import NoReverseMatch, reverse",
            "from apps.core.registry import dashboard_registry, menu_registry",
            "assert not apps.is_installed('apps.demo')",
            "assert not any(i.key.startswith('demo.') for i in menu_registry.all_items())",
            "assert not any(k.startswith('demo.') for k in dashboard_registry._widgets)",
            "try:",
            "    reverse('demo:announcement_list')",
            "    raise AssertionError('demo URL should not be mounted')",
            "except NoReverseMatch:",
            "    pass",
            "print('ZERO_DEMO_OK')",
        ]
    )
    probe = subprocess.run(
        [sys.executable, "-c", probe_script],
        cwd=str(BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert probe.returncode == 0, f"Zero-demo boot failed:\n{probe.stdout}\n{probe.stderr}"
    assert "ZERO_DEMO_OK" in probe.stdout

    # 2. Run core platform checks & tests with apps.demo completely absent
    check_cmd = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=str(BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_cmd.returncode == 0, f"manage.py check failed without demo:\n{check_cmd.stderr}"

    pytest_bin = Path(sys.executable).parent / "pytest"
    core_tests = subprocess.run(
        [
            str(pytest_bin),
            "-q",
            "tests/test_architecture.py",
            "tests/test_health.py",
            "apps/ui/tests/test_ui.py",
            "apps/audit/tests/test_audit_and_dashboard.py",
        ],
        cwd=str(BASE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert core_tests.returncode == 0, (
        f"Core platform tests failed without apps.demo:\n{core_tests.stdout}\n{core_tests.stderr}"
    )
