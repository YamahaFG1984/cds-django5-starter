# CDS Django 5 Starter

> 一套融合《Two Scoops of Django》工程原则与 Django 5 社区最佳实践的**零入侵通用后台管理系统脚手架**。
>
> **技术栈**：Django 5.2 LTS · Python 3.12 (`uv`) · PostgreSQL 17 · Redis 7 · HTMX 2 · Alpine.js 3 · Tailwind CSS v4 · DaisyUI v5

## 核心设计理念

- **对业务零入侵**：核心底座（`core / ui / accounts / rbac / sysconfig / audit`）严禁反向依赖业务模块（由 AST 架构边界测试强制守卫）；新业务通过 `menus.py` / `widgets.py` 声明式接入，内置 `apps.demo` 可一键删除。
- **现代 HAT 全栈架构**：服务端单一事实源渲染 HTML + HTMX 局部刷新/弹窗表单 + Alpine.js 轻量交互 + 本地化构建的 DaisyUI v5，无重型 SPA 包袱，内网离线 100% 可用。
- **Day-1 防返工护栏**：自定义 `User`、`USE_TZ=True`（PG UTC 存储）、`USE_I18N=True`、Django 5 `STORAGES` 安全上传、`contextvars` 请求上下文、HTMX 异常降级、安全流式 CSV 导出、`services.py` 无 `HttpRequest` 耦合（为未来 Celery 与 `/api/v1/` 留缝）。
- **文档先行 + Git Tag 闭环**：按 `M0–M9` 渐进式迭代，每步均配自动化测试、Annotated Git Tag 与学习导读文档。

## 文档站点（支持 GitHub Pages 直出）

本仓库 `docs/` 为零构建纯静态 HTML 站点（暖纸浅/深双主题）：

- 本地直接打开：`open docs/index.html`
- GitHub Pages 部署：仓库 **Settings → Pages → Source: Deploy from a branch → `main` / `/docs`**
- 核心阅读入口：
  - 产品经理（PRD）：`docs/prd-vision.html` · `docs/prd-features.html`
  - 架构师（SAD & 12 ADR）：`docs/arch-overview.html` · `docs/arch-data-ui.html` · `docs/arch-adr.html`
  - 项目经理（WBS & 闭环看板）：`docs/pm-roadmap.html`

## AI 交叉审查入口（Codex / Claude Code）

为方便后期使用 **Codex CLI** 或 **Claude Code** 进行增量交叉 Code Review，仓库内置了面向 AI 的精炼上下文层：

- 根目录入口：[AGENTS.md](AGENTS.md)（单一事实源）与 [CLAUDE.md](CLAUDE.md)（引用 `@AGENTS.md`）
- 高密度 Markdown 规格：[docs/spec/01-prd.md](docs/spec/01-prd.md) · [02-architecture.md](docs/spec/02-architecture.md) · [03-adrs.md](docs/spec/03-adrs.md) · [04-roadmap.md](docs/spec/04-roadmap.md)

## 快速启动

```bash
cp .env.example .env       # 可选：自定义本地环境变量
make up                    # 启动 PostgreSQL 17 + Redis 7 容器
make sync                  # uv 自动拉取 Python 3.12 并同步依赖
make migrate               # 执行数据库迁移（含自定义 accounts.User）
make css                   # 编译 Tailwind v4 + DaisyUI v5 并同步离线 HTMX/Alpine
make check && make deploy-check && make test && make docs-check
uv run python manage.py createsuperuser
make dev                   # 启动本地开发服务（http://127.0.0.1:8000/）
uv run python manage.py start_module orders --title "工单管理"  # 1 秒生成新业务模块
```

### 生产镜像构建与运行（Nginx + Gunicorn + PG17 + Redis7）

```bash
make docker-build
DJANGO_SECRET_KEY="$(openssl rand -hex 32)" \
DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1" \
NGINX_HTTP_PORT=8080 \
docker compose -f compose.yml -f compose.prod.yml up --build -d
```

- 入口经由 `deploy/nginx/default.conf`（Nginx 1.27）反向代理，`web` 仅在 Docker 内网暴露 `8000`，`/media/` 由 Nginx 直出，`/static/` 透传 WhiteNoise 哈希指纹资源。

## 当前进度（M0–M9 全部完成 · `v1.0.0`）

- [x] **M0** (`v0.1.0-docs`) — 文档先行、GitHub Pages 暖纸静态站与 AI 交叉审查上下文层
- [x] **M1** (`v0.2.0-bootstrap`) — Two Scoops 工程骨架与 PG17 / Redis7 容器基建
- [x] **M2** (`v0.3.0-core-ui`) — `apps.core` 零入侵内核、AST 架构守卫与 HAT 布局壳
- [x] **M3** (`v0.4.0-accounts`) — 自定义 `User`、Argon2、Redis 防爆破限流、个人中心与手机验证码登录预留
- [x] **M4** (`v0.5.0-rbac`) — 轻量 RBAC、Redis 权限缓存精准失效、动态菜单与用户/角色 CRUD
- [x] **M5** (`v0.6.0-crud-kit`) — 通用后台组件库、`BaseListViewMixin` 与安全流式 CSV 导出
- [x] **M6** (`v0.7.0-sysconfig`) — `apps.sysconfig` 数据字典、类型化系统配置与敏感脱敏
- [x] **M7** (`v0.8.0-audit-dashboard`) — `apps.audit` 只读操作审计（JSON Diff + 脱敏）与可插拔工作台
- [x] **M8** (`v0.9.0-demo-plugin`) — 可拔插示例业务 `apps.demo`、`start_module` CLI 与零入侵卸载验证
- [x] **M9** (`v1.0.0`) — 生产加固、结构化 JSON 日志、多阶段非 root Dockerfile、GitHub Actions CI 与终态发布
