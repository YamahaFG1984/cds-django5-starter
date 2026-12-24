/* ================================================================
   CDS Django 5.2 脚手架文档站 · 共享脚本
   保持经典 <script> 而非 type="module"，确保双击 file:// 与 GitHub Pages 均可正常运行
   ================================================================ */
(() => {
  'use strict';

  const PAGES = [
    /* 第一部分 · 产品经理（PRD） */
    {
      id: 'prd-vision', code: 'P1', file: 'prd-vision.html',
      t: '产品愿景与零入侵红线',
      d: '定位、用户画像、痛点拆解、零入侵五大红线与 In/Out of Scope 边界',
      part: '产品经理 · PRD'
    },
    {
      id: 'prd-features', code: 'P2', file: 'prd-features.html',
      t: '核心模块规格与验收标准',
      d: '7 大平台底座模块功能矩阵、用户旅程与可测试验收标准（AC）'
    },

    /* 第二部分 · 架构师（SAD & ADR） */
    {
      id: 'arch-overview', code: 'A1', file: 'arch-overview.html',
      t: '总体架构、分层与插件机制',
      d: 'Two Scoops 目录规范、AST 依赖守卫、Registry 自动发现与异步/API 扩展缝',
      part: '架构师 · SAD & ADR'
    },
    {
      id: 'arch-data-ui', code: 'A2', file: 'arch-data-ui.html',
      t: '数据模型、缓存与 HAT 协议',
      d: 'ER 关系图、PostgreSQL 17 规范、Redis 7 Key 策略与 HTMX/Alpine 协作协议'
    },
    {
      id: 'arch-adr', code: 'A3', file: 'arch-adr.html',
      t: '架构决策记录（12 篇 ADR）',
      d: '核心选型对照卡片：为什么这样选、放弃了什么、边界与代价'
    },

    /* 第三部分 · 项目经理（WBS & 闭环看板） */
    {
      id: 'pm-roadmap', code: 'PM', file: 'pm-roadmap.html',
      t: 'WBS、工期排期与闭环看板',
      d: 'M0–M9 里程碑工期、Git Tag 规范、风险登记册与实时闭环状态',
      part: '项目经理 · WBS & 排期'
    },

    /* 第四部分 · 实战迭代与学习手册（每完成一个 Milestone 解锁一篇） */
    {
      id: 'm01-bootstrap', code: 'M1', file: 'm01-bootstrap.html', pending: true,
      t: '工程骨架与容器基建',
      d: 'v0.2.0-bootstrap · uv + Django 5.2 + PG17/Redis7 + 健康探针',
      part: '实战闭环 · 学习手册'
    },
    {
      id: 'm02-core-ui', code: 'M2', file: 'm02-core-ui.html', pending: true,
      t: '零入侵内核与 HAT 布局壳',
      d: 'v0.3.0-core-ui · Registry、RequestContext、AST 边界测试与 DaisyUI 壳'
    },
    {
      id: 'm03-accounts', code: 'M3', file: 'm03-accounts.html', pending: true,
      t: '自定义用户与安全认证',
      d: 'v0.4.0-accounts · Custom User、Argon2、Redis Session 与登录限流'
    },
    {
      id: 'm04-rbac', code: 'M4', file: 'm04-rbac.html', pending: true,
      t: '轻量 RBAC 与动态权限菜单',
      d: 'v0.5.0-rbac · Role + 原生 Permission、权限缓存失效与授权管理'
    },
    {
      id: 'm05-crud-kit', code: 'M5', file: 'm05-crud-kit.html', pending: true,
      t: '通用 CRUD 组件与流式导出',
      d: 'v0.6.0-crud-kit · DataTable、Modal Form、BaseCRUDMixin 与安全 CSV 导出'
    },
    {
      id: 'm06-sysconfig', code: 'M6', file: 'm06-sysconfig.html', pending: true,
      t: '数据字典与系统配置中心',
      d: 'v0.7.0-sysconfig · DictType/DictItem、SystemSetting 与 Redis 缓存'
    },
    {
      id: 'm07-audit-dashboard', code: 'M7', file: 'm07-audit-dashboard.html', pending: true,
      t: '操作审计日志与可插拔工作台',
      d: 'v0.8.0-audit-dashboard · AuditLog JSON Diff 与 DashboardWidgetRegistry'
    },
    {
      id: 'm08-demo-plugin', code: 'M8', file: 'm08-demo-plugin.html', pending: true,
      t: '可拔插示例业务与脚手架 CLI',
      d: 'v0.9.0-demo-plugin · apps.demo、start_module 生成器与卸载验证'
    },
    {
      id: 'm09-release', code: 'M9', file: 'm09-release.html', pending: true,
      t: '生产加固、Docker 与 CI 闭环',
      d: 'v1.0.0 · 多阶段 Dockerfile、check --deploy 与 GitHub Actions CI'
    }
  ];

  const curId = document.body.dataset.page || 'index';

  /* ---------- 侧边栏 ---------- */
  const side = document.getElementById('sidebar');
  if (side) {
    const brand =
      '<a class="brand" href="index.html"><span class="mark">D5</span>' +
      '<span>CDS Django 5 Starter<small>零入侵通用后台脚手架</small></span></a>';
    const links = PAGES.map((p) => {
      const partHtml = p.part ? `<div class="part">${p.part}</div>` : '';
      if (p.pending) {
        return partHtml +
          `<span class="ch planned" title="待里程碑完成后闭环发布"><span class="n">${p.code}</span><span>${p.t}</span></span>`;
      }
      const cls = p.id === curId ? ' active' : '';
      return partHtml +
        `<a class="ch${cls}" href="${p.file}"><span class="n">${p.code}</span><span>${p.t}</span></a>`;
    });
    side.innerHTML = brand + links.join('');
    const active = side.querySelector('a.ch.active');
    if (active) setTimeout(() => active.scrollIntoView({ block: 'center' }), 0);
  }

  /* ---------- 移动端菜单 ---------- */
  const btn = Object.assign(document.createElement('button'), {
    id: 'menu-btn',
    type: 'button',
    innerHTML: '&#9776;',
    onclick: () => document.body.classList.toggle('nav-open')
  });
  btn.setAttribute('aria-label', '打开文档目录');
  document.body.appendChild(btn);
  document.addEventListener('click', (e) => {
    if (document.body.classList.contains('nav-open') &&
        side && !side.contains(e.target) && e.target !== btn) {
      document.body.classList.remove('nav-open');
    }
  });

  /* ---------- 深浅色主题切换 ---------- */
  const THEME_KEY = 'cds-django5-doc-theme';
  const tbtn = Object.assign(document.createElement('button'), {
    id: 'theme-btn',
    type: 'button',
    innerHTML: '&#9789;',
    title: '切换浅色 / 深色主题',
    onclick: () => {
      const root = document.documentElement;
      const now = root.getAttribute('data-theme');
      const dark = now ? now === 'dark'
        : window.matchMedia('(prefers-color-scheme: dark)').matches;
      const next = dark ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem(THEME_KEY, next); } catch {}
    }
  });
  tbtn.setAttribute('aria-label', '切换深浅色');
  document.body.appendChild(tbtn);
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved) document.documentElement.setAttribute('data-theme', saved);
  } catch {}

  /* ---------- 全局 SVG 箭头 marker ---------- */
  const defs = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  defs.setAttribute('width', '0');
  defs.setAttribute('height', '0');
  defs.setAttribute('style', 'position:absolute');
  const marker = (id, fill) =>
    `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">` +
    `<path d="M0,0 L10,5 L0,10 z" fill="${fill}"/></marker>`;
  defs.innerHTML =
    `<defs>${marker('ar', 'var(--fg-faint)')}${marker('ar-a', 'var(--accent)')}${marker('ar-b', 'var(--blue)')}${marker('ar-g', 'var(--green)')}</defs>`;
  document.body.appendChild(defs);

  /* ---------- 页内目录自动生成 ---------- */
  const main = document.querySelector('main');
  const slot = document.getElementById('chapter-toc');
  if (slot && main) {
    const hs = [...main.querySelectorAll('h2')];
    if (hs.length > 1) {
      const items = hs.map((h, i) => {
        if (!h.id) h.id = `sec-${i + 1}`;
        return `<li><a href="#${h.id}">${h.textContent}</a></li>`;
      });
      slot.className = 'toc';
      slot.innerHTML = `<div class="h">本页目录</div><ol>${items.join('')}</ol>`;
    }
  }

  /* ---------- 代码块：文件名标签 + 一键复制 + 多语言语法高亮 ---------- */
  const PY_KW = ('False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|' +
    'finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|match|case');
  const RE_PY = new RegExp([
    /(#[^\n]*)/.source,
    /("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\[\s\S]|[^\\"\n])*"|'(?:\\[\s\S]|[^\\'\n])*')/.source,
    /(@[A-Za-z_][\w.]*)/.source,
    String.raw`\b(${PY_KW})\b`,
    /\b([A-Z][A-Za-z0-9_]*)\b/.source,
    /\b(\d+(?:\.\d+)?)\b/.source,
    /\b([a-z_][\w]*)(?=\()/.source
  ].join('|'), 'g');
  const PY_CLASSES = ['tk-cm', 'tk-st', 'tk-dc', 'tk-kw', 'tk-tp', 'tk-nm', 'tk-fn'];

  const JS_KW = ('const|let|var|function|return|if|else|await|async|import|from|export|default|new|class|' +
    'extends|for|while|of|in|try|catch|finally|throw|switch|case|break|continue|null|undefined|true|false|this');
  const RE_JS = new RegExp([
    /(\/\*[\s\S]*?\*\/|\/\/[^\n]*)/.source,
    /(`(?:\\[\s\S]|[^\\`])*`|'(?:\\[\s\S]|[^\\'])*'|"(?:\\[\s\S]|[^\\"])*")/.source,
    String.raw`\b(${JS_KW})\b`,
    /\b([A-Z][A-Za-z0-9_]*)\b/.source,
    /\b(\d+(?:\.\d+)?)\b/.source,
    /\b([a-zA-Z_$][\w$]*)(?=\()/.source
  ].join('|'), 'g');
  const JS_CLASSES = ['tk-cm', 'tk-st', 'tk-kw', 'tk-tp', 'tk-nm', 'tk-fn'];

  const RE_HTML = new RegExp([
    /(<!--[\s\S]*?-->|\{#[\s\S]*?#\})/.source,
    /(\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\})/.source,
    /("(?:\\[\s\S]|[^\\"])*"|'(?:\\[\s\S]|[^\\'])*')/.source,
    /(<\/?[a-zA-Z][\w:-]*|\/?>)/.source,
    /\b(hx-[a-z-]+|x-[a-z.:-]+|@[a-z.:-]+)(?==)/.source
  ].join('|'), 'g');
  const HTML_CLASSES = ['tk-cm', 'tk-dc', 'tk-st', 'tk-kw', 'tk-fn'];

  const RE_SQL = new RegExp([
    /(--[^\n]*)/.source,
    /('(?:''|[^'])*')/.source,
    /\b(SELECT|FROM|WHERE|JOIN|LEFT|INNER|ON|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|INDEX|UNIQUE|PRIMARY|KEY|REFERENCES|NOT|NULL|DEFAULT|ORDER|BY|GROUP|LIMIT|OFFSET|AND|OR|AS|BEGIN|COMMIT|FOR|UPDATE)\b/i.source,
    /\b(\d+(?:\.\d+)?)\b/.source
  ].join('|'), 'g');
  const SQL_CLASSES = ['tk-cm', 'tk-st', 'tk-kw', 'tk-nm'];

  const RE_SH = /(#[^\n]*)|('(?:\\[\s\S]|[^\\'])*'|"(?:\\[\s\S]|[^\\"])*")|\b(uv|python|pytest|ruff|docker|compose|make|git|npm|npx|brew|curl|export|cd|mkdir|psql|redis-cli)\b/g;
  const SH_CLASSES = ['tk-cm', 'tk-st', 'tk-kw'];

  const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  function paint(src, re, classes) {
    let out = '';
    let last = 0;
    for (const m of src.matchAll(re)) {
      out += esc(src.slice(last, m.index));
      const g = m.findIndex((v, i) => i > 0 && v !== undefined);
      out += `<span class="${classes[g - 1]}">${esc(m[g])}</span>`;
      last = m.index + m[0].length;
    }
    return out + esc(src.slice(last));
  }

  function highlight(lang, code) {
    const l = (lang || '').toLowerCase();
    if (l === 'py' || l === 'python') return paint(code, RE_PY, PY_CLASSES);
    if (l === 'html' || l === 'django' || l === 'jinja') return paint(code, RE_HTML, HTML_CLASSES);
    if (l === 'sql') return paint(code, RE_SQL, SQL_CLASSES);
    if (l === 'js' || l === 'ts' || l === 'json') return paint(code, RE_JS, JS_CLASSES);
    if (l === 'text' || l === 'tree') return esc(code);
    return paint(code, RE_SH, SH_CLASSES);
  }

  document.querySelectorAll('.code').forEach((box) => {
    const pre = box.querySelector('pre');
    if (!pre) return;
    const { lang = '', file = '' } = box.dataset;

    const bar = document.createElement('div');
    bar.className = 'bar';
    bar.innerHTML = `<span class="tag">${esc(file || lang || 'code')}</span>`;
    const cp = Object.assign(document.createElement('button'), {
      className: 'copy',
      type: 'button',
      textContent: '复制'
    });
    cp.onclick = () => {
      navigator.clipboard?.writeText(pre.textContent);
      cp.textContent = '已复制';
      setTimeout(() => { cp.textContent = '复制'; }, 1400);
    };
    bar.appendChild(cp);
    box.insertBefore(bar, pre);

    const code = pre.textContent.replace(/^\n/, '').replace(/\s+$/, '');
    pre.innerHTML = highlight(lang, code);
  });

  /* ---------- 上一篇 / 下一篇 ---------- */
  const pager = document.getElementById('pager');
  if (pager && curId !== 'index') {
    const ready = PAGES.filter((p) => !p.pending);
    const idx = ready.findIndex((p) => p.id === curId);
    if (idx !== -1) {
      const prev = ready[idx - 1];
      const next = ready[idx + 1];
      const prevLink = prev
        ? `<a class="prev" href="${prev.file}"><span>&larr; 上一篇</span>${prev.code} · ${prev.t}</a>`
        : '<a class="prev" href="index.html"><span>&larr; 返回</span>文档总览首页</a>';
      const nextLink = next
        ? `<a class="next" href="${next.file}"><span>下一篇 &rarr;</span>${next.code} · ${next.t}</a>`
        : '<a class="next" href="index.html"><span>返回 &rarr;</span>文档总览首页</a>';
      pager.className = 'pager';
      pager.innerHTML = prevLink + nextLink;
    }
  }

  /* ---------- 首页文档卡片网格 ---------- */
  const grid = document.getElementById('toc-grid');
  if (grid) {
    grid.className = 'toc-grid';
    grid.innerHTML = PAGES.map((p) => {
      if (p.pending) {
        return `<div class="toc-card planned">` +
          `<div class="n">${p.code} · 待实施</div>` +
          `<div class="t">${p.t}</div>` +
          `<div class="d">${p.d}</div></div>`;
      }
      return `<a class="toc-card" href="${p.file}">` +
        `<div class="n">${p.code} · 已发布</div>` +
        `<div class="t">${p.t}</div>` +
        `<div class="d">${p.d}</div></a>`;
    }).join('');
  }
})();
