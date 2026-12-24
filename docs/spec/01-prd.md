# 01 · Product Requirements Spec (PRD)

> Machine-readable spec mirrored from `docs/prd-vision.html` and `docs/prd-features.html`.

## 1. Product Positioning

`cds-django5-starter` is a production-ready, **non-invasive** general-purpose admin/backoffice scaffold built on **Django 5.2 LTS + PostgreSQL 17 + Redis 7 + HAT (HTMX 2 + Alpine.js 3 + Tailwind v4 + DaisyUI v5)**.

## 2. Five Non-Invasive Red Lines

1. **Zero-Edit Business Onboarding**: Adding a new domain app requires only `INSTALLED_APPS`, URL mounting, and local `menus.py` / `widgets.py` — zero edits to core layout or platform code.
2. **Removable Reference Module**: Deleting `apps.demo` and removing it from `INSTALLED_APPS` leaves 100% of platform tests and UI functional.
3. **Opt-In Model Mixins**: `TimeStampedModel`, `UUIDModel`, `PublicIDModel`, `SoftDeleteModel` are optional; business models may inherit plain `models.Model`.
4. **Explicit Audit & Config**: No hidden global `post_save` signals hijacking models; `record_audit()`, `get_setting()`, `get_dict_items()` are explicit opt-in calls.
5. **Evolution Seams**: `services.py` never takes `HttpRequest`, keeping future Celery/task queues and `/api/v1/` (Django Ninja / DRF) zero-refactor.

## 3. Scope Boundaries

- **In-Scope**: Two Scoops split settings + `uv` + PG17/Redis7 Docker + health probes; `apps.core` (Mixins, Registries, `RequestContext`, safe `STORAGES` upload, CSV streaming export, `start_module` CLI); `apps.ui` (DaisyUI shell, themes, DataTable, Modal Form, Confirm Dialog, Toast, `BaseCRUDMixin`); `apps.accounts` (Custom User, Argon2, Redis Session, Redis login rate-limit, profile); `apps.rbac` (Role + native `auth.Permission`, cached perms, dynamic menus, User/Role CRUD); `apps.sysconfig` (`DictType`/`DictItem` + `dict_badge`, typed `SystemSetting` with secret masking); `apps.audit` (read-only `AuditLog` + JSON Diff drawer + pluggable Dashboard); `apps.demo` reference module; production Dockerfile & CI.
- **Explicit Out-of-Scope**: Mandatory multi-tenancy (`tenant_id` in core tables), workflow/approval engine, low-code form builder, mandatory Celery/RabbitMQ, third-party OAuth/payment gateways, Vue/React SPA frontend.

## 4. Module Acceptance Criteria (Summary)

- **AC-AUTH**: Unauthenticated full request -> 302 login; HTMX request -> `204 + HX-Redirect`. Inactive user cannot log in and existing session is invalidated. Repeated login failures trigger Redis rate-limit lock; success resets counter.
- **AC-RBAC**: Revoking a role permission immediately hides menu item and blocks view (403 page for full request; `403 + HX-Reswap: none + HX-Trigger: showToast` for HTMX). Zero stale permission cache after role/user change.
- **AC-UI**: Search/filter/sort/paginate update only table partial and sync URL (`hx-push-url`). Modal form validation errors re-render in-place; success closes modal, refreshes table, shows toast. CSV export streams via `StreamingHttpResponse` (UTF-8 BOM) and neutralizes formula prefixes (`=`, `+`, `-`, `@`).
- **AC-SYSCFG**: Dictionary updates immediately reflect in `{% dict_badge %}`. `is_secret=True` settings are masked (`••••••`) in list UI and never logged in plaintext inside `AuditLog`.
- **AC-AUDIT**: Audit records are read-only in UI, store `actor_username` snapshot + JSON Diff + `ip`/`ua`/`request_id`, and render diff drawer.
- **AC-NONINVASIVE**: Removing `apps.demo` passes 100% of core tests; AST boundary tests pass; `manage.py start_module <name>` generates a valid domain app skeleton.
