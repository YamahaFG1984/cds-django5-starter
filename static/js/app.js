/* ============================================================================
   CDS Django 5 Starter · Ephemeral Client UI State (Alpine.js + HTMX Bridge)
   Boundary rule (AGENTS.md): Alpine handles ONLY client UI state (sidebar,
   drawer, theme, toast lifecycle, command palette, modal/confirm open/close,
   bulk checkboxes, progressive enhancement widgets).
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

  window.commandPalette = function commandPalette() {
    let parsedItems = [];
    try {
      const el = document.getElementById('cds-command-items');
      if (el && el.textContent) parsedItems = JSON.parse(el.textContent);
    } catch {}

    return {
      open: false,
      query: '',
      selectedIndex: 0,
      items: parsedItems,

      get filtered() {
        const q = this.query.trim().toLowerCase();
        if (!q) return this.items;
        return this.items.filter((it) => (it.keywords || '').includes(q));
      },

      openPalette() {
        this.open = true;
        this.query = '';
        this.selectedIndex = 0;
        this.$nextTick(() => this.$refs.input && this.$refs.input.focus());
      },

      closePalette() {
        this.open = false;
      },

      handleGlobalKey(event) {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
          event.preventDefault();
          if (this.open) {
            this.closePalette();
          } else {
            this.openPalette();
          }
        } else if (event.key === 'Escape' && this.open) {
          this.closePalette();
        }
      },

      move(delta) {
        const len = this.filtered.length;
        if (!len) return;
        this.selectedIndex = (this.selectedIndex + delta + len) % len;
      },

      go(item) {
        if (!item || !item.url) return;
        this.closePalette();
        window.location.href = item.url;
      },

      goSelected() {
        const list = this.filtered;
        if (list.length && list[this.selectedIndex]) {
          this.go(list[this.selectedIndex]);
        }
      }
    };
  };

  /* --------------------------------------------------------------------------
     Global HTMX Top Progress Bar (zero external dependency)
     -------------------------------------------------------------------------- */
  let activeHtmxRequests = 0;
  let progressResetTimer = null;

  function progressStart() {
    const bar = document.getElementById('htmx-progress-bar');
    if (!bar) return;
    activeHtmxRequests += 1;
    if (progressResetTimer) {
      window.clearTimeout(progressResetTimer);
      progressResetTimer = null;
    }
    bar.classList.remove('is-finishing');
    bar.classList.add('is-loading');
  }

  function progressDone() {
    const bar = document.getElementById('htmx-progress-bar');
    if (!bar) return;
    activeHtmxRequests = Math.max(0, activeHtmxRequests - 1);
    if (activeHtmxRequests > 0) return;
    bar.classList.remove('is-loading');
    bar.classList.add('is-finishing');
    progressResetTimer = window.setTimeout(() => {
      bar.classList.remove('is-finishing');
    }, 360);
  }

  document.addEventListener('htmx:beforeRequest', progressStart);
  document.addEventListener('htmx:afterRequest', progressDone);
  document.addEventListener('htmx:responseError', progressDone);
  document.addEventListener('htmx:sendError', progressDone);

  /* --------------------------------------------------------------------------
     Progressive Enhancement Initializers (on-demand per page & HTMX swaps)
     -------------------------------------------------------------------------- */
  function initFlatpickr(root) {
    if (typeof window.flatpickr !== 'function') return;
    const scope = root && root.querySelectorAll ? root : document;
    const zhLocale =
      window.flatpickr.l10ns && (window.flatpickr.l10ns.zh || window.flatpickr.l10ns.default);
    scope.querySelectorAll('[data-datepicker]').forEach((input) => {
      if (input._flatpickr) return;
      window.flatpickr(input, {
        locale: zhLocale || 'default',
        dateFormat: 'Y-m-d',
        allowInput: true,
        disableMobile: true,
        onChange(_selectedDates, _dateStr, instance) {
          instance.element.dispatchEvent(new Event('change', { bubbles: true }));
        }
      });
    });
  }

  function initTomSelect(root) {
    if (typeof window.TomSelect !== 'function') return;
    const scope = root && root.querySelectorAll ? root : document;
    scope.querySelectorAll('select[data-tom-select]').forEach((selectEl) => {
      if (selectEl.tomselect) return;
      const mode = selectEl.getAttribute('data-tom-select');
      const isMulti = mode === 'multi' || selectEl.multiple;
      const plugins = isMulti ? ['remove_button'] : [];
      const parentDialog = selectEl.closest('dialog');
      const config = {
        plugins,
        allowEmptyOption: !isMulti,
        maxOptions: 200,
        placeholder: selectEl.getAttribute('placeholder') || (isMulti ? '搜索并选择...' : '请选择...'),
        render: {
          no_results(_data, escape) {
            return `<div class="no-results">未找到「${escape(_data.input)}」</div>`;
          }
        },
        onChange() {
          selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        }
      };
      if (parentDialog) {
        config.dropdownParent = parentDialog;
      }
      new window.TomSelect(selectEl, config);
    });
  }

  function initSortableTables(root) {
    if (typeof window.Sortable !== 'function') return;
    const scope = root && root.querySelectorAll ? root : document;
    scope.querySelectorAll('[data-sortable-url]').forEach((tbody) => {
      if (tbody._cdsSortable) return;
      const reorderUrl = tbody.getAttribute('data-sortable-url');
      if (!reorderUrl) return;
      tbody._cdsSortable = window.Sortable.create(tbody, {
        handle: '.drag-handle',
        animation: 150,
        ghostClass: 'sortable-ghost',
        chosenClass: 'sortable-chosen',
        onEnd() {
          const ids = Array.from(tbody.querySelectorAll('tr[data-item-id]'))
            .map((row) => row.getAttribute('data-item-id'))
            .filter(Boolean);
          if (!ids.length || typeof window.htmx === 'undefined') return;
          window.htmx.ajax('POST', reorderUrl, {
            values: { item_ids: ids },
            swap: 'none'
          });
        }
      });
    });
  }

  function initEnhancements(root) {
    initFlatpickr(root);
    initTomSelect(root);
    initSortableTables(root);
  }

  document.addEventListener('DOMContentLoaded', () => initEnhancements(document));

  /* HTMX 2.x: allow 422 Unprocessable Entity validation partials to swap in-place */
  document.addEventListener('htmx:beforeSwap', (event) => {
    const xhr = event.detail && event.detail.xhr;
    if (xhr && xhr.status === 422) {
      event.detail.shouldSwap = true;
      event.detail.isError = false;
    }
  });

  /* HTMX -> Global Modal lifecycle & progressive enhancement re-init */
  document.addEventListener('htmx:afterSwap', (event) => {
    const target = event.detail && event.detail.target;
    if (target) {
      initEnhancements(target);
    }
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

  /* HTMX -> Theme-aware SweetAlert2 Confirm (with DaisyUI native dialog fallback) */
  document.addEventListener('htmx:confirm', (event) => {
    if (!event.detail || !event.detail.question) return;
    const question = event.detail.question;
    const triggerEl = event.detail.elt;

    if (typeof window.Swal !== 'undefined' && typeof window.Swal.fire === 'function') {
      event.preventDefault();
      const customTitle = triggerEl && triggerEl.getAttribute('data-confirm-title');
      const customBtn = triggerEl && triggerEl.getAttribute('data-confirm-btn');
      const isDanger =
        (triggerEl && triggerEl.getAttribute('data-confirm-variant') === 'danger') ||
        /删除|移除|清空|停用|销毁/.test(question);

      const openDialog = document.getElementById('global-modal');
      window.Swal.fire({
        target: openDialog && openDialog.open ? openDialog : 'body',
        icon: isDanger ? 'warning' : 'question',
        title: customTitle || (isDanger ? '确认危险操作' : '请确认操作'),
        text: question,
        showCancelButton: true,
        confirmButtonText: customBtn || (isDanger ? '确认删除' : '确认执行'),
        cancelButtonText: '取消',
        reverseButtons: true,
        focusCancel: isDanger,
        buttonsStyling: false,
        customClass: {
          popup: 'cds-swal-popup',
          confirmButton: isDanger ? 'btn btn-error px-5' : 'btn btn-primary px-5',
          cancelButton: 'btn btn-ghost px-4'
        }
      }).then((result) => {
        if (result.isConfirmed) {
          event.detail.issueRequest(true);
        }
      });
      return;
    }

    const dialog = document.getElementById('global-confirm-modal');
    const msgEl = document.getElementById('global-confirm-message');
    const okBtn = document.getElementById('global-confirm-ok');
    const cancelBtn = document.getElementById('global-confirm-cancel');
    if (!dialog || !msgEl || !okBtn || !cancelBtn || typeof dialog.showModal !== 'function') {
      return;
    }

    event.preventDefault();
    msgEl.textContent = question;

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
