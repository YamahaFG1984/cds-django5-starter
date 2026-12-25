/* ============================================================================
   CDS Django 5 Starter · Ephemeral Client UI State (Alpine.js + HTMX Bridge)
   Boundary rule (AGENTS.md): Alpine handles ONLY client UI state (sidebar,
   drawer, theme, toast lifecycle, modal/confirm open/close, bulk checkboxes).
   Never build a parallel fetch() API client.
   ============================================================================ */
(() => {
  'use strict';

  const THEME_STORAGE_KEY = 'cds-ui-theme-v2';
  const SIDEBAR_STORAGE_KEY = 'cds-ui-sidebar-collapsed';

  window.adminShell = function adminShell() {
    return {
      mobileOpen: false,
      collapsed: false,
      theme: 'cds-light',

      init() {
        try {
          const savedTheme = localStorage.getItem(THEME_STORAGE_KEY);
          if (savedTheme) {
            this.theme = savedTheme;
          } else {
            this.theme = document.documentElement.getAttribute('data-theme') || 'cds-light';
          }
          document.documentElement.setAttribute('data-theme', this.theme);
          this.collapsed = localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1';
        } catch {
          this.theme = 'cds-light';
        }
      },

      setTheme(nextTheme) {
        this.theme = nextTheme;
        document.documentElement.setAttribute('data-theme', nextTheme);
        try {
          localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
        } catch {}
      },

      toggleSidebar() {
        this.collapsed = !this.collapsed;
        try {
          localStorage.setItem(SIDEBAR_STORAGE_KEY, this.collapsed ? '1' : '0');
        } catch {}
      }
    };
  };

  window.toastStore = function toastStore() {
    return {
      items: [],
      nextId: 1,

      push(detail) {
        if (!detail) return;
        const level = detail.level || 'info';
        const message = typeof detail === 'string' ? detail : (detail.message || '');
        if (!message) return;

        const id = this.nextId++;
        this.items.push({ id, level, message });
        window.setTimeout(() => this.dismiss(id), 3800);
      },

      dismiss(id) {
        this.items = this.items.filter((item) => item.id !== id);
      },

      alertClass(level) {
        switch (level) {
          case 'success': return 'alert-success';
          case 'warning': return 'alert-warning';
          case 'error':   return 'alert-error';
          default:        return 'alert-info';
        }
      }
    };
  };

  window.bulkSelect = function bulkSelect(allIds) {
    return {
      selected: [],
      allIds: Array.isArray(allIds) ? allIds.map(String) : [],

      get allChecked() {
        return this.allIds.length > 0 && this.selected.length === this.allIds.length;
      },

      toggleAll(checked) {
        this.selected = checked ? [...this.allIds] : [];
      },

      clear() {
        this.selected = [];
      }
    };
  };

  /* HTMX 2.x: allow 422 Unprocessable Entity validation partials to swap in-place */
  document.addEventListener('htmx:beforeSwap', (event) => {
    const xhr = event.detail && event.detail.xhr;
    if (xhr && xhr.status === 422) {
      event.detail.shouldSwap = true;
      event.detail.isError = false;
    }
  });

  /* HTMX -> Global Modal lifecycle */
  document.addEventListener('htmx:afterSwap', (event) => {
    const target = event.detail && event.detail.target;
    if (target && target.id === 'global-modal-body') {
      const dialog = document.getElementById('global-modal');
      if (dialog && typeof dialog.showModal === 'function' && !dialog.open) {
        dialog.showModal();
      }
    }
  });

  document.addEventListener('closeModal', () => {
    const dialog = document.getElementById('global-modal');
    if (dialog && dialog.open) {
      dialog.close();
    }
    const body = document.getElementById('global-modal-body');
    if (body) body.innerHTML = '';
  });

  /* HTMX -> DaisyUI Confirm Dialog (replaces native window.confirm on hx-confirm) */
  document.addEventListener('htmx:confirm', (event) => {
    if (!event.detail || !event.detail.question) return;
    const dialog = document.getElementById('global-confirm-modal');
    const msgEl = document.getElementById('global-confirm-message');
    const okBtn = document.getElementById('global-confirm-ok');
    const cancelBtn = document.getElementById('global-confirm-cancel');
    if (!dialog || !msgEl || !okBtn || !cancelBtn || typeof dialog.showModal !== 'function') {
      return;
    }

    event.preventDefault();
    msgEl.textContent = event.detail.question;

    const cleanup = () => {
      okBtn.onclick = null;
      cancelBtn.onclick = null;
      if (dialog.open) dialog.close();
    };

    okBtn.onclick = () => {
      cleanup();
      event.detail.issueRequest(true);
    };
    cancelBtn.onclick = cleanup;
    dialog.showModal();
  });

  document.addEventListener('htmx:sendError', () => {
    window.dispatchEvent(new CustomEvent('showToast', {
      detail: { level: 'error', message: '网络连接异常，请检查服务是否可达' }
    }));
  });
})();
