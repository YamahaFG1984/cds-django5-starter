# 04 · Delivery Roadmap, Tag Ledger & Cross-Review Protocol

> Live milestone ledger mirrored from `docs/pm-roadmap.html`. Updated at every milestone closure before tagging.

## 1. Milestone Status Table

| Milestone | Status | Git Tag | Est. | Key Deliverables | Review Diff Command |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M0** | **DONE** | `v0.1.0-docs` | 1.0d | Static `docs/` site (PM/Arch/PjM + 12 ADRs) + `AGENTS.md` / `CLAUDE.md` / `docs/spec/` | `git show v0.1.0-docs --stat` |
| **M1** | **DONE** | `v0.2.0-bootstrap` | 1.0d | `uv` + Python 3.12 + Django 5.2.20, split settings, PG17/Redis7 Docker, `/healthz` & `/readyz`, `ruff` + `pytest` (9 passed, 0 warnings, `check --deploy` clean) | `git diff v0.1.0-docs..v0.2.0-bootstrap` |
| **M2** | **DONE** | `v0.3.0-core-ui` | 2.0d | `apps.core` (Mixins/Registry/RequestContext/Storage/HTMX error protocol), `tests/test_architecture.py`, Tailwind v4 + DaisyUI v5 shell (25 passed, 0 warnings) | `git diff v0.2.0-bootstrap..v0.3.0-core-ui` |
| **M3** | **DONE** | `v0.4.0-accounts` | 1.5d | Custom `User` (w/ PG partial-unique `phone` & SMS OTP login seam), Argon2, username/email/verified-phone login, Redis rate-limit, profile/password views (34 passed, 85% cov, 0 warnings) | `git diff v0.3.0-core-ui..v0.4.0-accounts` |
| **M4** | **DONE** | `v0.5.0-rbac` | 2.0d | `Role` + native `Permission`, `RBACPermissionBackend`, cached perms w/ `on_commit` invalidation, dynamic menus, User/Role HTMX CRUD, N+1 tests (40 passed, 88% apps cov) | `git diff v0.4.0-accounts..v0.5.0-rbac` |
| **M5** | **DONE** | `v0.6.0-crud-kit` | 2.0d | `apps.ui` components (`ui_field`/`ui_badge`/`ui_stat`/`ui_empty`/`ui_pagination`, DaisyUI Confirm dialog, HTMX 422 swap), `BaseListViewMixin`/`HTMXModalFormMixin`, safe streaming CSV export w/ OWASP formula neutralization (48 passed, 88% apps cov) | `git diff v0.5.0-rbac..v0.6.0-crud-kit` |
| **M6** | **DONE** | `v0.7.0-sysconfig` | 1.5d | `apps.sysconfig` (`DictType`/`DictItem` + `dict_badge`, typed `SystemSetting` w/ 4-layer secret masking & Redis cache invalidation, 53 passed, 87% apps cov) | `git diff v0.6.0-crud-kit..v0.7.0-sysconfig` |
| **M7** | **DONE** | `v0.8.0-audit-dashboard` | 1.5d | `apps.audit` (immutable `AuditLog`, secret-redacted JSON Diff drawer, explicit calls in RBAC/Sysconfig) + `DashboardWidgetRegistry` dynamic dashboard w/ 3 platform widgets (58 passed, 87% apps cov) | `git diff v0.7.0-sysconfig..v0.8.0-audit-dashboard` |
| **M8** | **DONE** | `v0.9.0-demo-plugin` | 1.5d | `apps.demo` self-contained reference app + `manage.py start_module <name>` (Ruff-verified output) + isolated subprocess `DJANGO_EXCLUDE_DEMO=1` removal test (61 passed, 88% apps cov) | `git diff v0.8.0-audit-dashboard..v0.9.0-demo-plugin` |
| **M9** | **DONE** | `v1.0.0` | 1.5d | Multi-stage non-root `Dockerfile` (320MB, smoke-tested), `compose.prod.yml`, structured JSON logging (`RequestContextLogFilter` + `JSONLogFormatter`), `check --deploy` clean, GitHub Actions CI, `scripts/check_docs.py` (64 passed, 88% apps cov, 16 HTML docs verified) | `git diff v0.9.0-demo-plugin..v1.0.0` |

## 2. Definition of Done (Every Milestone)

1. `uv run ruff check . && uv run ruff format --check .` passes with exit code 0.
2. `uv run python manage.py check` passes (and `--deploy` in M9).
3. `uv run pytest --cov=apps` passes 100% (including `tests/test_architecture.py` from M2+).
4. Docs closed: `docs/m0X-*.html` added & unlocked in `docs/assets/site.js`, `docs/pm-roadmap.html` updated, `docs/spec/04-roadmap.md` updated.
5. Annotated Git Tag created: `git tag -a v0.X.0-<slug> -m "..."`.

## 3. Milestone-Specific Review Focus (For Cross-Review)

- **M0**: Check zero broken links in `docs/`, alignment between HTML docs and `docs/spec/*.md`, clarity & completeness of ADRs and non-invasive rules.
- **M1**: Check 12-Factor secret handling, `USE_TZ`/`STORAGES`, `/readyz` PG+Redis probe timeout handling, `test.py` isolation.
- **M2**: Check AST architecture test coverage, `contextvars` cleanup in middleware `finally`, HTMX 401/403/500 protocol, offline static vendoring.
- **M3**: Check `next` URL open-redirect protection (`url_has_allowed_host_and_scheme`), Argon2 priority, Redis rate-limit atomicity/bypass edge cases, inactive user handling.
- **M4**: Check cache invalidation on `transaction.on_commit`, superuser protection against self-lockout/deletion, N+1 in user/role lists.
- **M5**: Check CSV formula injection neutralization, streaming memory profile, query param persistence across sort/filter/page.
- **M6**: Check secret setting masking in both UI and audit diff, type coercion validation on `SystemSetting`, dictionary cache invalidation.
- **M7**: Check `AuditLog` immutability in UI, JSON diff sanitization, widget permission filtering.
- **M8**: Check removing `apps.demo` leaves zero import/URL/template failures; verify generated output of `start_module` passes `ruff` and `pytest`.
- **M9**: Check non-root container user, minimal image layers, `check --deploy` zero warnings, CI reproducibility.
