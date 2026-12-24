# 02 · System Architecture Spec (SAD)

> Machine-readable spec mirrored from `docs/arch-overview.html` and `docs/arch-data-ui.html`.

## 1. Layered Dependency Graph (Strictly Acyclic, One-Way)

- **Level 0**: `apps.core` (depends only on Python stdlib + Django)
- **Level 1**: `apps.accounts`, `apps.ui` (depend on Level 0)
- **Level 2**: `apps.rbac`, `apps.sysconfig`, `apps.audit` (depend on Level 0–1; write services may call `apps.audit.services.record_audit`)
- **Level 3 (Business)**: `apps.demo`, future domain apps (may depend on Level 0–2; **Level 0–2 MUST NEVER import Level 3**)

Enforced by AST scan in `tests/test_architecture.py` (added in M2).

## 2. Internal App Layering

| File | Responsibility | Forbidden |
| :--- | :--- | :--- |
| `views.py` | Auth/perm check, request/form binding, call `selectors`/`services`, return HTML/partial + `HX-Trigger` | Complex write transactions, business invariants |
| `forms.py` | Input parsing, field/cross-field validation, DaisyUI widget styling | DB write side effects in `clean()` |
| `services.py` | Single write entrypoint, `@transaction.atomic`, `transaction.on_commit` cache invalidation, `record_audit()` | **NEVER accept `HttpRequest`** |
| `selectors.py` | QuerySet construction, filtering, sorting, `select_related`/`prefetch_related` | Write side effects |
| `models.py` | Schema, `UniqueConstraint`/`CheckConstraint`/`Index`, side-effect-free properties | Hidden I/O or audit calls in `save()` |

## 3. Pluggable Discovery Registries (`apps.core.registry`)

- `menu_registry`: `CoreConfig.ready()` calls `autodiscover_modules("menus")`. Apps register `MenuItem(key, group, group_label, label, url_name, icon, permission, order)`. Context processor filters items by `user.has_perm(item.permission)`.
- `dashboard_registry`: `CoreConfig.ready()` calls `autodiscover_modules("widgets")`. Apps register `DashboardWidget(key, title, permission, order, template_name, get_context)`.
- Optional demo URLs mounted in `config/urls.py` only when `apps.is_installed("apps.demo")`.

## 4. Core Entities & Database Rules (PostgreSQL 17)

- Default PK: `BigAutoField` (optimal PG B-Tree). Opt-in `PublicIDModel` adds unique indexed `public_id = UUIDField` for public URLs (IDOR mitigation).
- `USE_TZ = True`, `TIME_ZONE = "Asia/Shanghai"` -> PG stores UTC `timestamptz`.
- Tables:
  - `accounts_user`: `id`, `public_id`, `username`, `email` (unique), `phone` (PG partial unique when non-empty), `phone_verified_at`, `display_name`, `avatar`, `is_active`, `is_staff`, `is_superuser`, `last_login_ip`, timestamps.
  - `rbac_role`: `id`, `code` (unique), `name`, `description`, `is_active`, `is_builtin`, M2M `permissions -> auth.Permission`, M2M `users -> accounts.User`.
  - `sysconfig_dicttype`: `id`, `code` (unique), `name`, `description`, `is_active`.
  - `sysconfig_dictitem`: `id`, `dict_type` FK(CASCADE), `value`, `label`, `badge_style`, `sort_order`, `is_active`, unique `(dict_type, value)`.
  - `sysconfig_systemsetting`: `id`, `key` (unique), `value_type` (`str|int|bool|json`), `raw_value`, `is_secret`, `description`, `updated_at`.
  - `audit_auditlog`: `id`, `actor` FK(SET_NULL), `actor_username`, `action`, `target_model`, `target_id`, `target_repr`, `changes` (JSONB), `ip_address`, `user_agent`, `request_id`, `created_at` (indexed on `created_at`, `action`, `request_id`).

## 5. Redis 7 Key Namespaces (`KEY_PREFIX="cds"`, Django 5 Native `RedisCache`)

- Sessions: `SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"`
- Login rate-limit: `ratelimit:login:ip:{hash}`, `ratelimit:login:acct:{hash}` (TTL 5m; acct key cleared on login success via `on_commit`)
- Phone SMS OTP seam: `auth:otp:login:{phone}` (TTL 5m, single-use), `auth:otp:cooldown:{phone}` (TTL 60s), gated by `LOGIN_SMS_ENABLED` & `SMSProvider` protocol
- User effective perms: `rbac:user_perms:{user_id}` (TTL 15m; invalidated on commit when role perms / user roles / role status change)
- Dictionary cache: `sysconfig:dict:{code}` (TTL 30m; invalidated on commit on DictType/DictItem write)
- Setting cache: `sysconfig:setting:{key}` (TTL 30m; invalidated on commit on SystemSetting write)

## 6. RequestContext, Storage & HAT Protocol

- `RequestContextMiddleware` populates `contextvars` with `request_id` (from `X-Request-ID` or UUID4), `client_ip`, `user_agent`, and echoes `X-Request-ID` in response headers.
- `STORAGES` configured per Django 5 standard; `apps.core.storage` enforces extension allowlist, max size, and `hashed_upload_to` (UUID filename under date prefix).
- `HTMXTemplateMixin`: serves `partial_template_name` when `request.htmx and not request.htmx.boosted`.
- Global `HX-Trigger` events: `showToast` (`{level, message}`), `closeModal` (`true`), `refreshTable` (`{target}`).
- HTMX CSRF: `<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>`.
- HTMX Error Protocol: 401 -> `204 + HX-Redirect`; 403/500 -> `HX-Reswap: none + HX-Trigger: showToast`.
