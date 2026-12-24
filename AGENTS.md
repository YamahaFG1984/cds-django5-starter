# AGENTS.md — CDS Django 5.2 Starter

> Canonical AI agent guide (single source of truth for Codex CLI, Claude Code, and other coding/review agents).
> Human-facing documentation site lives in `docs/index.html` (GitHub Pages `/docs`).
> Machine-friendly Markdown specs live in `docs/spec/`.

## 1. Project Identity

- **Name**: `cds-django5-starter`
- **Goal**: Production-ready, **zero-invasion** general-purpose admin/backoffice starter scaffold built with **Django 5.2 LTS + PostgreSQL 17 + Redis 7 + HAT stack (HTMX 2 + Alpine.js 3 + Tailwind CSS v4 + DaisyUI v5)** following *Two Scoops of Django* principles.
- **Current Milestone**: `M4` (`v0.5.0-rbac` — Lightweight RBAC with `Role` -> native `auth.Permission`, `RBACPermissionBackend`, Redis perm cache with `on_commit` invalidation, dynamic sidebar menus, and User/Role HTMX CRUD complete; `apps.ui` CRUD kit + streaming CSV export starts in `M5`).

## 2. Non-Negotiable Architecture Red Lines

1. **Strict One-Way Dependency**: Platform apps (`apps.core`, `apps.ui`, `apps.accounts`, `apps.rbac`, `apps.sysconfig`, `apps.audit`) MUST NEVER import from business apps (e.g., `apps.demo` or future domain apps). Enforced via `tests/test_architecture.py` (AST check, starting M2).
2. **Zero-Invasion Business Extension**: Adding/removing a business app MUST NOT require modifying core templates, core menus, or core platform code. Business apps self-register via `menus.py` (`MenuRegistry`) and `widgets.py` (`DashboardWidgetRegistry`).
3. **Opt-In Model Mixins**: `TimeStampedModel`, `UUIDModel`, `PublicIDModel`, `SoftDeleteModel` are strictly opt-in. Never force a universal business base class.
4. **Pure Service Layer (Async/API Seam)**: All writes live in `services.py` wrapped in `@transaction.atomic`; complex reads live in `selectors.py` with `select_related`/`prefetch_related`. **`services.py` MUST NEVER accept `HttpRequest`** (accept `actor: User` + plain args only; request metadata like IP/UA/request_id comes from `contextvars`).
5. **Explicit Audit & Cache Invalidation**: Record audit logs explicitly via `record_audit()` in `services.py` (never global `post_save` signals). Invalidate Redis cache keys inside `transaction.on_commit(...)` using explicit keys (never `KEYS *`).
6. **HAT Boundaries**: HTMX owns all server state transitions; Alpine.js owns purely ephemeral client UI state (sidebar/drawer/theme/toast/modal open state) and MUST NOT build a parallel `fetch()` API client. HTMX error responses (401/403/500) MUST NOT inject full HTML error pages into partial DOM targets (`HX-Redirect` for 401, `HX-Reswap: none` + `HX-Trigger: showToast` for 403/500).
7. **Day-1 Guardrails**: `AUTH_USER_MODEL = "accounts.User"`, `USE_TZ = True` (UTC storage in PG), `USE_I18N = True`, Django 5 `STORAGES` abstraction, CSV export formula-injection sanitization, secret settings masked in UI and audit logs.

## 3. Repository Map

```text
config/settings/{base,local,test,production}.py   # Split Two Scoops settings (12-Factor)
apps/core/       # Level 0: Mixins, Menu/Widget Registry, RequestContext, Storage, Exports, start_module CLI
apps/ui/         # Level 1: Admin shell layout, DaisyUI+HTMX components, BaseCRUDMixin
apps/accounts/   # Level 1: Custom User, Argon2, login rate-limiting (Redis), profile
apps/rbac/       # Level 2: Role + native auth.Permission, cached perms, user/role CRUD
apps/sysconfig/  # Level 2: DictType/DictItem + dict_badge tag, typed SystemSetting + Redis cache
apps/audit/      # Level 2: AuditLog (JSON diff, read-only UI) + pluggable Dashboard
apps/demo/       # Level 3: Removable reference business app (must be cleanly deletable)
frontend/        # Tailwind CSS v4 + DaisyUI v5 CLI source (outputs static/css/app.css)
templates/       # Global layouts, 403/404/500, reusable UI component partials
static/          # Built app.css + vendored htmx.min.js / alpine.min.js (offline-safe)
tests/           # Cross-app integration tests, AST boundary tests, demo-removal tests
docs/spec/       # Machine-readable Markdown specs (01-prd, 02-architecture, 03-adrs, 04-roadmap)
```

## 4. Deep Context Index (Read Before Major Changes or Reviews)

- Product scope & acceptance criteria: `docs/spec/01-prd.md`
- Architecture, ER schema, Redis keys, HAT protocol: `docs/spec/02-architecture.md`
- **12 Decided ADRs (DO NOT re-litigate decided choices)**: `docs/spec/03-adrs.md`
- Milestone status, Git Tags & per-milestone review checklists: `docs/spec/04-roadmap.md`

## 5. Toolchain & Verification Commands (Active From M1+)

```bash
docker compose up -d                      # Start PostgreSQL 17 + Redis 7
uv sync                                   # Sync Python 3.12 + dependencies
uv run ruff check . && uv run ruff format --check .
uv run python manage.py check
uv run pytest --cov=apps                  # Full test suite (incl. architecture boundary tests)
make css                                  # Compile Tailwind v4 + DaisyUI v5 -> static/css/app.css
```

## 6. Cross-Review Checklist (For Codex / Claude Code Reviewers)

When reviewing a milestone (`git diff <prev-tag>..<curr-tag>`), prioritize real defects over style preferences:
- **Architecture**: Any platform -> business import? Any `HttpRequest` leaked into `services.py`?
- **Security**: Missing permission check on view/action? Missing CSRF on HTMX? Secret values leaked in templates or `AuditLog`? CSV formula injection? Open redirect on `next`?
- **Data & Cache**: N+1 queries in `selectors.py`? Cache invalidation outside `transaction.on_commit`? Missing DB index or `UniqueConstraint`?
- **HTMX UX**: Does 401/403/422/500 break partial swap targets? Are filter/sort/page params preserved?
- **Doc Closure**: Are `docs/m0X-*.html`, `docs/pm-roadmap.html`, and `docs/spec/04-roadmap.md` updated before tagging?
