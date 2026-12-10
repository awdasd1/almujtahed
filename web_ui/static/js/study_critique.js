/* ============================================================================
 * تبويب «دراسة ونقد» للأبحاث والكتب (Study & Critique Studio — v1.15.73)
 * - الخطوة 1: اسم البحث/الكتاب + المصدر (الشاملة / الشبكة / تحميل)
 *             مع التحويل التلقائي بنموذج التحويل المحدد ثم التضمين بنموذج التضمين المحدد
 * - الخطوة 2: التعقب العلمي المحكّم على البحث/الكتاب المحوَّل (6 محاور كمية + فجوات + توصيات)
 * - الخطوة 3: التحقق والتحكيم عبر الشاملة (MCP الحي 3 جولات + فحص الحواشي والشواهد)
 * - النتيجة: لوحة بصرية متكاملة بـ 4 رسوم ECharts + تصدير PDF + جدول حفظ دائم في التبويب
 * ============================================================================ */

(function () {
  'use strict';

  const COLOR_TEAL = '#0f766e';
  const COLOR_TEAL_L = '#14b8a6';
  const COLOR_PURPLE = '#7c3aed';
  const COLOR_GOLD = '#d97706';
  const COLOR_RED = '#dc2626';
  const COLOR_BLUE = '#2563eb';
  const COLOR_SLATE = '#475569';

  const CAT_META = {
    source_error: { label: 'أخطاء مصادر ونسبة', color: '#dc2626' },
    weakest_link: { label: 'حلقات استدلالية ضعيفة', color: '#d97706' },
    hidden_assumption: { label: 'افتراضات مستترة', color: '#7c3aed' },
    discussion_question: { label: 'أسئلة مناقشة قاسية', color: '#2563eb' },
    reconstruction: { label: 'خطوات إعادة بناء', color: '#0f766e' },
  };

  const AXIS_LABELS = {
    methodology: 'المنهجية والبناء',
    reasoning: 'الاستدلال والحجاج',
    documentation: 'التوثيق والمصادر',
    coverage: 'الاستيعاب والشمول',
    attribution: 'النسبة ومحل النزاع',
    originality: 'الأصالة والإضافة',
  };

  const SOURCE_LABELS = {
    shamela: '📚 الشاملة',
    web: '🌐 الشبكة',
    upload: '📤 ملف محمّل',
  };

  let _scState = _freshState();
  let _scSavedList = [];
  let _scCharts = [];
  let _scShamelaTimer = null;
  let _scBusy = false;
  let _scInitialized = false;

  function _freshState() {
    return {
      id: null,
      title: '',
      sourceType: 'shamela',
      sourceLabel: '',
      sourceMeta: {},
      scopeMode: 'all',
      scopeLabel: 'البحث كاملًا',
      discipline: 'auto',
      text: '',
      words: 0,
      pages: 0,
      docId: null,
      shamelaBook: null,
      webResults: [],
      critique: null,
      referee: null,
      synthesis: null,
      overallScore: 0,
      grade: '',
      createdAt: null,
    };
  }

  function scScopeModeChanged() {
    const mode = document.querySelector('input[name="scScopeMode"]:checked')?.value || 'all';
    const wrap = document.getElementById('scScopeInputsWrap');
    const pInp = document.getElementById('scScopePageInput');
    const fInp = document.getElementById('scScopeFromInput');
    const tInp = document.getElementById('scScopeToInput');
    if (wrap) wrap.style.display = (mode === 'all') ? 'none' : 'inline-flex';
    if (pInp) pInp.style.display = (mode === 'page') ? 'inline-block' : 'none';
    if (fInp) fInp.style.display = (mode === 'range') ? 'inline-block' : 'none';
    if (tInp) tInp.style.display = (mode === 'range') ? 'inline-block' : 'none';
  }

  function _readScopePayload() {
    const mode = document.querySelector('input[name="scScopeMode"]:checked')?.value || 'all';
    const volRaw = (document.getElementById('scScopeVolumeInput')?.value || '').trim();
    const volNum = parseInt(volRaw, 10) || null;
    const volPfx = volRaw ? `ج${volRaw} · ` : '';
    if (mode === 'page') {
      const pg = parseInt(document.getElementById('scScopePageInput')?.value || '', 10) || null;
      if (!pg || pg < 1) {
        return { mode: 'all', scope_page: null, scope_from: null, scope_to: null, scope_volume: volNum, part: volRaw || null, label: 'البحث كاملًا', invalid: 'يرجى إدخال رقم الصفحة المطلوبة.' };
      }
      return { mode: 'page', scope_page: pg, scope_from: pg, scope_to: pg, scope_volume: volNum, part: volRaw || null, label: `${volPfx}ص ${pg}` };
    }
    if (mode === 'range') {
      const f = parseInt(document.getElementById('scScopeFromInput')?.value || '', 10) || null;
      const t = parseInt(document.getElementById('scScopeToInput')?.value || '', 10) || null;
      if (!f || f < 1) {
        return { mode: 'all', scope_page: null, scope_from: null, scope_to: null, scope_volume: volNum, part: volRaw || null, label: 'البحث كاملًا', invalid: 'يرجى إدخال رقم صفحة البداية (من ص).' };
      }
      const hi = (t && t >= f) ? t : f;
      const lbl = hi === f ? `${volPfx}ص ${f}` : `${volPfx}ص ${f}–${hi}`;
      return { mode: 'range', scope_page: null, scope_from: f, scope_to: hi, scope_volume: volNum, part: volRaw || null, label: lbl };
    }
    return { mode: 'all', scope_page: null, scope_from: null, scope_to: null, scope_volume: null, part: null, label: 'البحث كاملًا' };
  }

  function _renderStampedMarkdownSafe(md) {
    let src = String(md || '');
    if (!src.trim()) return '';
    // 1) فك backticks التي تلف وسوم cit-src أو cit-unresolved (يُصلح حتى التقارير المحفوظة قديمًا!)
    src = src.replace(/`([^`\n]*<span\b[^`\n]*)`/gi, '$1');
    // 2) تنظيف وسوم cit-unresolved المكسورة التي تحتوي بداخلها <span أخرى + إزالة الخط المتقطع أسفل التحذيرات (v1.15.86)
    src = src.replace(/<span\b[^>]*class="[^"]*cit-unresolved[^"]*"[^>]*>([\s\S]*?)<\/span>/gi, (m, inner) => {
      if (inner.includes('<span')) return inner;
      return m.replace(/;?\s*text-decoration\s*:\s*[^;"']*;?/gi, '');
    });
    // 3) حماية جميع وسوم <span class="cit-src"> و<span class="cit-unresolved"> قبل marked.parse
    const spans = [];
    src = src.replace(/<span\b[^>]*class="[^"]*(?:cit-src|cit-unresolved)[^"]*"[^>]*>[\s\S]*?<\/span>/gi, (m) => {
      const idx = spans.length;
      spans.push(m);
      return `@@SC_SPAN_${idx}@@`;
    });
    // 4) تنظيف أي بقايا وسوم span يتيمة أو مفتوحة بلا إغلاق
    src = src.replace(/<\/?span\b[^>]*>/gi, '');
    let out = '';
    try {
      if (typeof window.marked !== 'undefined' && typeof window.marked.parse === 'function') {
        out = window.marked.parse(src);
      }
    } catch (_) {}
    if (!out) {
      out = `<div style="white-space:pre-wrap;line-height:1.9;">${_esc(src)}</div>`;
    }
    return out.replace(/@@SC_SPAN_(\d+)@@/g, (_, i) => spans[Number(i)] || '');
  }

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function _arNum(n) {
    const s = String(n == null ? '' : n);
    if (typeof toArabicDigits === 'function') return toArabicDigits(s);
    return s;
  }

  function _fmtInt(n) {
    const num = Number(n || 0);
    try { return num.toLocaleString('ar-EG'); } catch (_) { return String(num); }
  }

  function _modelTitle(id) {
    if (!id) return 'غير محدد';
    if (typeof cleanModelDisplayName === 'function') return cleanModelDisplayName(id);
    return String(id).split('/').pop() || String(id);
  }

  function _toast(msg, ms) {
    if (typeof showToast === 'function') showToast(msg, ms || 3200);
  }

  function _themeTokens() {
    const cs = getComputedStyle(document.documentElement);
    const text = (cs.getPropertyValue('--text-main') || cs.getPropertyValue('--text-primary') || '').trim() || '#2b241d';
    const muted = (cs.getPropertyValue('--text-muted') || cs.getPropertyValue('--text-secondary') || '').trim() || '#6b5b4d';
    const border = (cs.getPropertyValue('--border-subtle') || '').trim() || 'rgba(150,130,100,0.28)';
    const surface = (cs.getPropertyValue('--bg-surface') || '').trim() || '#ffffff';
    const accent = (cs.getPropertyValue('--accent-clay') || '').trim() || '#B56A4C';
    const accent2 = (cs.getPropertyValue('--accent-emerald') || '').trim() || '#2F6F5E';
    const accentSubtle = (cs.getPropertyValue('--accent-subtle') || '').trim() || 'rgba(181,106,76,0.16)';
    const themeName = (document.documentElement.getAttribute('data-theme') || '').toLowerCase();
    const isDark = document.documentElement.classList.contains('dark-theme')
      || document.body.classList.contains('dark-theme')
      || themeName === 'dark' || themeName === 'charcoal' || themeName === 'marine';
    return { text, muted, border, surface, accent, accent2, accentSubtle, isDark };
  }

  function _disposeCharts() {
    _scCharts.forEach(ch => { try { if (ch && !ch.isDisposed()) ch.dispose(); } catch (_) {} });
    _scCharts = [];
  }

  function _getConversionConfig() {
    const sel = (typeof docOcrSelection === 'function')
      ? docOcrSelection()
      : {
          engine: localStorage.getItem('almojtahed_ocr_engine') || 'local',
          model: (typeof defaultModel === 'function' ? defaultModel('pageReader') : '') || '',
        };
    const embedModel = (typeof defaultModel === 'function' ? defaultModel('embedding') : '') || '';
    return {
      ocrEngine: sel.engine || 'local',
      ocrModel: sel.model || '',
      embedModel,
    };
  }

  function _refreshModelsInfoBadges() {
    const cfg = _getConversionConfig();
    const convEl = document.getElementById('scActiveConvModel');
    const embEl = document.getElementById('scActiveEmbedModel');
    if (convEl) {
      convEl.textContent = cfg.ocrEngine === 'openrouter' && cfg.ocrModel
        ? `نموذج التحويل: ${_modelTitle(cfg.ocrModel)}`
        : 'نموذج التحويل: المحرك المحلي (يمكن تغييره من الإعدادات ← النماذج الافتراضية)';
    }
    if (embEl) {
      embEl.textContent = cfg.embedModel
        ? `نموذج التضمين: ${_modelTitle(cfg.embedModel)}`
        : 'نموذج التضمين: الافتراضي (OpenRouter Embeddings)';
    }
  }

  const DEFAULT_SC_MODEL = 'google/gemini-4-neon';

  const SC_MODEL_DD_MAP = {
    critique: {
      wrapperId: 'scCritiqueModelWrapper',
      triggerTextId: 'scCritiqueModelTriggerText',
      searchInputId: 'scCritiqueModelSearchInput',
      searchClearId: 'scCritiqueModelSearchClear',
      optionsListId: 'scCritiqueModelOptionsList',
      selectId: 'scCritiqueModelSelect',
      storageKey: 'almojtahed_scCritiqueModelSelect',
    },
    referee: {
      wrapperId: 'scRefereeModelWrapper',
      triggerTextId: 'scRefereeModelTriggerText',
      searchInputId: 'scRefereeModelSearchInput',
      searchClearId: 'scRefereeModelSearchClear',
      optionsListId: 'scRefereeModelOptionsList',
      selectId: 'scRefereeModelSelect',
      storageKey: 'almojtahed_scRefereeModelSelect',
    },
  };

  function _buildScModelGroups() {
    const noFlash25 = (m) => !/gemini-2\.5-flash/.test(String(m && m.id || ''));
    const neonFallback = { id: DEFAULT_SC_MODEL, name: 'Gemini 4 Neon' };
    const defaultSuggested = (Array.isArray(window.SUGGESTED_MODELS) && window.SUGGESTED_MODELS.length)
      ? window.SUGGESTED_MODELS.filter(noFlash25)
      : [
          neonFallback,
          { id: 'google/gemini-3.8-flash', name: 'Gemini 3.8 Flash' },
          { id: 'anthropic/claude-opus-5.5', name: 'Claude Opus 5.5' },
          { id: 'anthropic/claude-sonnet-5.5', name: 'Claude Sonnet 5.5' },
          { id: 'openai/gpt-5.6-sol', name: 'GPT 5.6 Sol' },
        ];

    const ensureNeonFirst = (arr) => {
      const list = (arr || []).filter(m => m && m.id && noFlash25(m));
      const existing = list.find(m => m.id === DEFAULT_SC_MODEL);
      const rest = list.filter(m => m.id !== DEFAULT_SC_MODEL);
      return [existing || neonFallback, ...rest];
    };

    const groups = [];
    const activeProvider = localStorage.getItem('almojtahed_active_provider') || 'openrouter';
    const liveList = Array.isArray(window.openrouterModelsList) ? window.openrouterModelsList : [];

    if (activeProvider === 'openrouter') {
      if (liveList.length > 0) {
        const parts = (typeof partitionMediaModels === 'function')
          ? partitionMediaModels(liveList)
          : { text: liveList.filter(m => m && m.id) };
        const textModels = (parts.text || liveList).filter(noFlash25);
        const ordered = (typeof modelsWithSuggestedFirst === 'function')
          ? modelsWithSuggestedFirst(textModels, true)
          : textModels;
        const sugCount = Math.max(defaultSuggested.length, 1);
        const suggested = ensureNeonFirst(ordered.slice(0, sugCount));
        const sugIds = new Set(suggested.map(m => m.id));
        const otherModels = ordered.filter(m => m && m.id && !sugIds.has(m.id) && noFlash25(m));
        groups.push({ title: '⭐ النماذج المقترحة', models: suggested });
        if (otherModels.length > 0) {
          groups.push({ title: `📋 كافة نماذج OpenRouter المتاحة (${otherModels.length} نموذج)`, models: otherModels });
        }
      } else {
        groups.push({ title: '⭐ النماذج المقترحة', models: ensureNeonFirst(defaultSuggested) });
      }
    } else {
      const presets = (window.PROVIDER_MODELS_PRESETS && window.PROVIDER_MODELS_PRESETS[activeProvider]) || [];
      const providerTitle = (typeof getProviderLabel === 'function') ? getProviderLabel(activeProvider) : activeProvider;
      groups.push({ title: `نماذج ${providerTitle}`, models: ensureNeonFirst(presets.length ? presets : defaultSuggested) });
    }

    groups.push({
      title: 'المحلي (Offline)',
      models: [{ id: 'local-almojtahed-8b', name: 'Almoghni 8B (المحلي المكمم - بدون إنترنت)' }],
    });
    return groups;
  }

  function _renderSingleScModelPicker(kind, groups) {
    const cfg = SC_MODEL_DD_MAP[kind];
    if (!cfg) return;
    const sel = document.getElementById(cfg.selectId);
    const listEl = document.getElementById(cfg.optionsListId);
    const triggerTextEl = document.getElementById(cfg.triggerTextId);
    if (!sel) return;

    const allModels = [];
    groups.forEach(g => (g.models || []).forEach(m => allModels.push(m)));

    const saved = sel.value || localStorage.getItem(cfg.storageKey) || DEFAULT_SC_MODEL;
    let activeModel = allModels.find(m => m.id === saved)
      || allModels.find(m => m.id === DEFAULT_SC_MODEL)
      || allModels[0]
      || { id: DEFAULT_SC_MODEL, name: 'Gemini 4 Neon' };

    let htmlOptions = '';
    let customListHtml = '';
    groups.forEach(g => {
      if (!g.models || !g.models.length) return;
      htmlOptions += `<optgroup label="${_esc(g.title)}">`;
      customListHtml += `<div class="model-group-title">${_esc(g.title)}</div>`;
      g.models.forEach(m => {
        const isSelected = m.id === activeModel.id;
        const displayName = m.name || m.id;
        const tag = (typeof getModelTag === 'function') ? getModelTag(m.id) : '';
        const safeIdJs = String(m.id).replace(/\\/g, '\\\\').replace(/'/g, "\\'");
        const safeNameJs = String(displayName).replace(/\\/g, '\\\\').replace(/'/g, "\\'");
        htmlOptions += `<option value="${_esc(m.id)}" ${isSelected ? 'selected' : ''}>${_esc(displayName)}</option>`;
        customListHtml += `
          <div class="custom-model-item ${isSelected ? 'active' : ''}"
               data-model-id="${_esc(m.id)}"
               data-model-name="${_esc(displayName)}"
               data-model-tag="${_esc(tag)}"
               onclick="scSelectModel('${kind}', '${safeIdJs}', '${safeNameJs}')">
            <span class="custom-model-item-name" title="${_esc(m.id)}">${_esc(displayName)}</span>
            ${tag ? `<span class="custom-model-item-tag">${_esc(tag)}</span>` : ''}
          </div>
        `;
      });
      htmlOptions += '</optgroup>';
    });

    sel.innerHTML = htmlOptions;
    sel.value = activeModel.id;
    if (listEl) listEl.innerHTML = customListHtml;
    if (triggerTextEl) {
      triggerTextEl.textContent = activeModel.name || activeModel.id || 'Gemini 4 Neon';
      triggerTextEl.title = activeModel.id;
    }

    const searchInput = document.getElementById(cfg.searchInputId);
    if (searchInput && searchInput.value) {
      searchInput.value = '';
      scFilterModelDropdown(kind, '');
    }
  }

  function scPopulateModelSelects() {
    const groups = _buildScModelGroups();
    _renderSingleScModelPicker('critique', groups);
    _renderSingleScModelPicker('referee', groups);
    _refreshModelsInfoBadges();
  }

  function scCloseModelDropdowns(exceptKind) {
    Object.keys(SC_MODEL_DD_MAP).forEach(k => {
      if (k === exceptKind) return;
      const wrap = document.getElementById(SC_MODEL_DD_MAP[k].wrapperId);
      if (wrap) wrap.classList.remove('open');
    });
    if (!exceptKind && typeof hideModelHoverCard === 'function') {
      hideModelHoverCard(true);
    }
  }

  function scToggleModelDropdown(kind, event) {
    if (event) event.stopPropagation();
    const cfg = SC_MODEL_DD_MAP[kind];
    if (!cfg) return;
    const wrap = document.getElementById(cfg.wrapperId);
    if (!wrap) return;
    const wasOpen = wrap.classList.contains('open');
    scCloseModelDropdowns(wasOpen ? null : kind);
    if (wasOpen) {
      wrap.classList.remove('open');
      if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
      return;
    }
    wrap.classList.add('open');
    const inp = document.getElementById(cfg.searchInputId);
    if (inp) {
      setTimeout(() => { inp.focus(); inp.select(); }, 45);
    }
  }

  function scFilterModelDropdown(kind, query) {
    const cfg = SC_MODEL_DD_MAP[kind];
    if (!cfg) return;
    const container = document.getElementById(cfg.optionsListId);
    const clearBtn = document.getElementById(cfg.searchClearId);
    if (!container) return;

    const q = (query || '').trim().toLowerCase();
    if (clearBtn) clearBtn.style.display = q.length > 0 ? 'inline-block' : 'none';

    const items = container.querySelectorAll('.custom-model-item');
    const groups = container.querySelectorAll('.model-group-title');
    const oldEmpty = container.querySelector('.custom-model-empty-msg');
    if (oldEmpty) oldEmpty.remove();

    let visibleCount = 0;
    items.forEach(item => {
      const id = (item.getAttribute('data-model-id') || '').toLowerCase();
      const name = (item.getAttribute('data-model-name') || '').toLowerCase();
      const tag = (item.getAttribute('data-model-tag') || '').toLowerCase();
      const match = !q || id.includes(q) || name.includes(q) || tag.includes(q);
      item.style.display = match ? 'flex' : 'none';
      if (match) visibleCount++;
    });

    groups.forEach(group => {
      let nextEl = group.nextElementSibling;
      let hasVis = false;
      while (nextEl && !nextEl.classList.contains('model-group-title')) {
        if (nextEl.classList.contains('custom-model-item') && nextEl.style.display !== 'none') {
          hasVis = true;
          break;
        }
        nextEl = nextEl.nextElementSibling;
      }
      group.style.display = (!q || hasVis) ? 'block' : 'none';
    });

    if (visibleCount === 0) {
      const empty = document.createElement('div');
      empty.className = 'custom-model-empty-msg';
      empty.innerHTML = `لا يوجد نموذج مطابق للبحث "<strong>${_esc(query)}</strong>"`;
      container.appendChild(empty);
    }
  }

  function scClearModelSearch(kind) {
    const cfg = SC_MODEL_DD_MAP[kind];
    if (!cfg) return;
    const inp = document.getElementById(cfg.searchInputId);
    if (inp) {
      inp.value = '';
      scFilterModelDropdown(kind, '');
      inp.focus();
    }
  }

  function scHandleModelSearchKey(kind, event) {
    if (event.key === 'Escape') {
      scCloseModelDropdowns();
      event.preventDefault();
    } else if (event.key === 'Enter') {
      const cfg = SC_MODEL_DD_MAP[kind];
      const container = cfg && document.getElementById(cfg.optionsListId);
      if (!container) return;
      const firstVis = Array.from(container.querySelectorAll('.custom-model-item'))
        .find(el => el.style.display !== 'none');
      if (firstVis) {
        firstVis.click();
        event.preventDefault();
      }
    }
  }

  function scSelectModel(kind, modelId, modelName) {
    const cfg = SC_MODEL_DD_MAP[kind];
    if (!cfg || !modelId) return;
    const sel = document.getElementById(cfg.selectId);
    if (sel) sel.value = modelId;
    const triggerText = document.getElementById(cfg.triggerTextId);
    if (triggerText) {
      triggerText.textContent = modelName || modelId;
      triggerText.title = modelId;
    }
    const container = document.getElementById(cfg.optionsListId);
    if (container) {
      container.querySelectorAll('.custom-model-item').forEach(el => {
        el.classList.toggle('active', el.getAttribute('data-model-id') === modelId);
      });
    }
    try { localStorage.setItem(cfg.storageKey, modelId); } catch (_) {}
    scCloseModelDropdowns();
  }

  document.addEventListener('click', (event) => {
    if (!event.target || !event.target.closest || !event.target.closest('.sc-model-dd-wrapper')) {
      scCloseModelDropdowns();
    }
  });

  function _updateStepper() {
    const hasText = Boolean(_scState.text && _scState.text.length >= 80);
    const hasCrit = Boolean(_scState.critique);
    const hasRef = Boolean(_scState.referee);
    const map = [
      ['scStepBadge1', true, hasText],
      ['scStepBadge2', hasText, hasCrit],
      ['scStepBadge3', hasText, hasRef],
      ['scStepBadge4', hasCrit || hasRef, hasCrit && hasRef],
    ];
    map.forEach(([id, enabled, done]) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.classList.toggle('is-done', done);
      el.classList.toggle('is-ready', enabled && !done);
    });

    const btn2 = document.getElementById('scRunStep2Btn');
    const btn3 = document.getElementById('scRunStep3Btn');
    const btnAll = document.getElementById('scRunAllBtn');
    if (btn2) btn2.disabled = !hasText || _scBusy;
    if (btn3) btn3.disabled = !hasText || _scBusy;
    if (btnAll) btnAll.disabled = !hasText || _scBusy;

    const readyCard = document.getElementById('scSourceReadyCard');
    if (readyCard) {
      if (hasText) {
        readyCard.style.display = 'flex';
        const metaEl = document.getElementById('scSourceReadyMeta');
        if (metaEl) {
          const ragTxt = _scState.sourceMeta && _scState.sourceMeta.rag_status === 'done'
            ? ` · 🧠 مضمّن دلاليًا (${_fmtInt(_scState.sourceMeta.rag_chunks || 0)} مقطعًا)`
            : (_scState.sourceType === 'shamela' ? ' · 📚 مباشر من الشاملة' : '');
          metaEl.innerHTML = `<strong>${_esc(_scState.title || 'بدون عنوان')}</strong> · ${SOURCE_LABELS[_scState.sourceType] || ''} · <span class="sc-scope-pill">${_esc(_scState.scopeLabel || 'البحث كاملًا')}</span> · ${_fmtInt(_scState.words)} كلمة${_scState.pages ? ` · ${_fmtInt(_scState.pages)} صفحة` : ''}${ragTxt}`;
        }
      } else {
        readyCard.style.display = 'none';
      }
    }
  }

  function scGoToStep(stepNum) {
    const ids = { 1: 'scCardStep1', 2: 'scCardStep2', 3: 'scCardStep3', 4: 'scResultSection' };
    const el = document.getElementById(ids[stepNum]);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function scSelectSource(type) {
    _scState.sourceType = type;
    document.querySelectorAll('.sc-src-pill').forEach(btn => {
      btn.classList.toggle('is-active', btn.dataset.src === type);
    });
    ['shamela', 'web', 'upload'].forEach(k => {
      const box = document.getElementById('scSourceBox_' + k);
      if (box) box.style.display = (k === type) ? 'block' : 'none';
    });
    if (type === 'upload') _loadExistingDocsSelect();
    _refreshModelsInfoBadges();
  }

  // ===================== المصدر 1: الشاملة (بحث عن الكتاب) =====================
  function scSearchShamela(val) {
    clearTimeout(_scShamelaTimer);
    const q = String(val || '').trim();
    const listEl = document.getElementById('scShamelaResults');
    if (!listEl) return;
    if (q.length < 2) {
      listEl.innerHTML = '<div class="sc-muted-hint">اكتب اسم الكتاب أو المؤلف أو رقم الكتاب (#1462) للبحث الفوري في أمهات الشاملة…</div>';
      return;
    }
    _scShamelaTimer = setTimeout(async () => {
      listEl.innerHTML = '<div class="sc-muted-hint">⏳ جارٍ البحث في فهرس الشاملة…</div>';
      try {
        const res = await fetch(`/api/books/search?q=${encodeURIComponent(q)}&limit=18`);
        const data = await res.json();
        const books = data.books || [];
        if (!books.length) {
          listEl.innerHTML = '<div class="sc-muted-hint">لم يُعثر على كتاب مطابق في الفهرس.</div>';
          return;
        }
        listEl.innerHTML = books.map(b => {
          const bid = b.book_id || b.id;
          const title = b.title_ar || b.title || '';
          const author = b.main_author_name_ar || b.author || '';
          const death = b.main_author_death_hijri ? ` (ت ${b.main_author_death_hijri}هـ)` : '';
          const active = _scState.shamelaBook && Number(_scState.shamelaBook.book_id) === Number(bid);
          return `<button type="button" class="sc-book-item${active ? ' is-selected' : ''}" onclick="scPickShamelaBook(${Number(bid)}, '${_esc(title).replace(/'/g, "\\'")}', '${_esc(author + death).replace(/'/g, "\\'")}')">
            <span class="sc-book-title">${_esc(title)}</span>
            <span class="sc-book-meta">${_esc(author)}${_esc(death)} · #${bid}</span>
          </button>`;
        }).join('');
      } catch (err) {
        listEl.innerHTML = `<div class="sc-err-hint">تعذر البحث في الشاملة: ${_esc(err.message || err)}</div>`;
      }
    }, 280);
  }

  function scPickShamelaBook(bookId, title, authorMeta) {
    _scState.shamelaBook = { book_id: bookId, title, authorMeta };
    const titleInput = document.getElementById('scStudyTitleInput');
    if (titleInput && !titleInput.value.trim()) titleInput.value = title;
    const pickedEl = document.getElementById('scShamelaPicked');
    if (pickedEl) {
      pickedEl.style.display = 'flex';
      pickedEl.innerHTML = `<span>📚 المختار: <strong>${_esc(title)}</strong> <small>(${_esc(authorMeta)} · #${bookId})</small></span>`;
    }
    const btn = document.getElementById('scExtractShamelaBtn');
    if (btn) btn.disabled = false;
    document.querySelectorAll('#scShamelaResults .sc-book-item').forEach(el => {
      el.classList.toggle('is-selected', el.textContent.includes(`#${bookId}`));
    });
  }

  async function scExtractShamela() {
    if (!_scState.shamelaBook || !_scState.shamelaBook.book_id) {
      _toast('اختر كتابًا من نتائج بحث الشاملة أولًا.');
      return;
    }
    const sc = _readScopePayload();
    if (sc.invalid) { _toast(sc.invalid); return; }
    const btn = document.getElementById('scExtractShamelaBtn');
    const prog = document.getElementById('scStep1Progress');
    if (btn) btn.disabled = true;
    if (prog) {
      prog.style.display = 'block';
      prog.innerHTML = `⏳ جارٍ استحضار فهرس الكتاب وصفحاته (${_esc(sc.label)}) من المكتبة الشاملة…`;
    }
    try {
      const res = await fetch('/api/study-critique/extract-shamela', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          book_id: _scState.shamelaBook.book_id,
          title: _scState.shamelaBook.title,
          scope_mode: sc.mode,
          scope_page: sc.scope_page,
          scope_from: sc.scope_from,
          scope_to: sc.scope_to,
          part: sc.part,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'فشل الاستحضار من الشاملة');
      const customTitle = (document.getElementById('scStudyTitleInput')?.value || '').trim();
      _scState.title = customTitle || data.title || _scState.shamelaBook.title;
      _scState.sourceType = 'shamela';
      _scState.sourceLabel = `${data.title} (#${data.book_id})`;
      _scState.scopeMode = data.scope_mode || sc.mode;
      _scState.scopeLabel = data.scope_label || sc.label;
      _scState.sourceMeta = {
        book_id: data.book_id,
        author: data.author || '',
        death_hijri: data.death_hijri || null,
        pages_read: data.pages_read,
        total_pages: data.total_pages,
        toc_count: data.toc_count,
      };
      _scState.text = data.text || '';
      _scState.words = data.words || 0;
      _scState.pages = data.pages_read || 0;
      if (prog) {
        prog.innerHTML = `✅ تم استحضار <strong>${_esc(data.title)}</strong> · النطاق: <strong>${_esc(_scState.scopeLabel)}</strong> (${_fmtInt(data.pages_read)} صفحة · ${_fmtInt(data.words)} كلمة). جاهز للخطوة الثانية!`;
      }
      _updateStepper();
      _toast('📚 اكتمل استحضار الكتاب من الشاملة');
    } catch (err) {
      if (prog) prog.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`;
      _toast(err.message || 'تعذر استحضار الكتاب');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  // ===================== التحويل التلقائي + التضمين الدلالي (للشبكة والتحميل) =====================
  async function _pollConvertAndEmbed(docId, displayName, scopeOpt) {
    const prog = document.getElementById('scStep1Progress');
    const cfg = _getConversionConfig();
    const sc = scopeOpt || _readScopePayload();
    const setProg = (html) => {
      if (prog) { prog.style.display = 'block'; prog.innerHTML = html; }
    };

    // 1) متابعة التحويل إلى نص عبر نموذج التحويل المحدد
    setProg(`⏳ [1/2] جارٍ تحويل «${_esc(displayName)}» (${_esc(sc.label || 'البحث كاملًا')}) إلى نص (${cfg.ocrEngine === 'openrouter' && cfg.ocrModel ? _esc(_modelTitle(cfg.ocrModel)) : 'المحرك المحلي'})…`);
    let meta = null;
    for (let i = 0; i < 600; i++) {
      await new Promise(r => setTimeout(r, 1200));
      const pr = await fetch(`/api/documents/${encodeURIComponent(docId)}/progress`);
      if (!pr.ok) throw new Error('تعذر متابعة حالة التحويل');
      meta = await pr.json();
      if (meta.status === 'done') break;
      if (meta.status === 'error' || meta.status === 'cancelled') {
        throw new Error(meta.error || 'تعذر تحويل الملف إلى نص');
      }
      const pCur = meta.page || 0;
      const pTot = meta.pages || 0;
      const pct = pTot > 0 ? Math.min(99, Math.round((pCur / pTot) * 100)) : 0;
      setProg(`⏳ [1/2] التحويل إلى نص: صفحة ${_fmtInt(pCur)}${pTot ? ` / ${_fmtInt(pTot)} (${pct}%)` : ''} · ${_esc(meta.note || '')}`);
    }
    if (!meta || meta.status !== 'done') throw new Error('انتهت مهلة التحويل إلى نص');

    // 2) تشغيل التضمين الدلالي تلقائيًا بنموذج التضمين المحدد
    setProg(`🧠 [2/2] اكتمل التحويل (${_fmtInt(meta.pages)} صفحة · ${_fmtInt(meta.chars)} حرفًا) — جارٍ التضمين الدلالي بنموذج ${_esc(cfg.embedModel ? _modelTitle(cfg.embedModel) : 'التضمين الافتراضي')}…`);
    try {
      const ragRes = await fetch(`/api/documents/${encodeURIComponent(docId)}/rag/build`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: cfg.embedModel || '' }),
      });
      if (ragRes.ok) {
        for (let j = 0; j < 240; j++) {
          await new Promise(r => setTimeout(r, 1300));
          const pr2 = await fetch(`/api/documents/${encodeURIComponent(docId)}/progress`);
          if (!pr2.ok) break;
          const m2 = await pr2.json();
          if (m2.rag_status === 'done') {
            meta = m2;
            break;
          }
          if (m2.rag_status === 'error' || m2.rag_status === 'cancelled') {
            meta = m2;
            break;
          }
          const rd = m2.rag_done || 0, rt = m2.rag_total || 0;
          setProg(`🧠 [2/2] جارٍ التضمين الدلالي: ${_fmtInt(rd)}${rt ? ` / ${_fmtInt(rt)} مقطعًا` : ''}…`);
        }
      }
    } catch (_) {}

    // 3) قراءة النص المحوَّل النهائي (مقصوصًا بالنطاق إن كان محددًا)
    const qs = new URLSearchParams();
    if (sc && sc.mode && sc.mode !== 'all') {
      qs.set('scope_mode', sc.mode);
      if (sc.scope_from) qs.set('scope_from', String(sc.scope_from));
      if (sc.scope_to) qs.set('scope_to', String(sc.scope_to));
      if (sc.scope_volume) qs.set('scope_volume', String(sc.scope_volume));
    }
    const txtRes = await fetch(`/api/study-critique/doc-text/${encodeURIComponent(docId)}${qs.toString() ? '?' + qs.toString() : ''}`);
    const txtData = await txtRes.json();
    if (!txtRes.ok) throw new Error(txtData.detail || 'تعذر قراءة النص المحوَّل');

    const customTitle = (document.getElementById('scStudyTitleInput')?.value || '').trim();
    _scState.docId = docId;
    _scState.title = customTitle || txtData.name || displayName;
    _scState.scopeMode = txtData.scope_mode || sc.mode || 'all';
    _scState.scopeLabel = txtData.scope_label || sc.label || 'البحث كاملًا';
    _scState.text = txtData.text || '';
    _scState.words = txtData.words || 0;
    _scState.pages = txtData.pages || 0;
    _scState.sourceMeta = {
      doc_id: docId,
      ocr_engine: txtData.ocr_engine,
      ocr_model: txtData.ocr_model,
      rag_status: txtData.rag_status,
      rag_chunks: txtData.rag_chunks,
      rag_model: txtData.rag_model,
      truncated: txtData.truncated,
    };
    const ragSummary = txtData.rag_status === 'done'
      ? ` + تم التضمين الدلالي (${_fmtInt(txtData.rag_chunks)} مقطعًا)`
      : ' (النص المحوَّل جاهز)';
    setProg(`✅ اكتمل التحويل · النطاق: <strong>${_esc(_scState.scopeLabel)}</strong> (${_fmtInt(txtData.pages)} صفحة · ${_fmtInt(txtData.words)} كلمة)${ragSummary}. جاهز للخطوة الثانية!`);
    _updateStepper();
  }

  // ===================== المصدر 2: الشبكة (عنوان البحث أو الكتاب / رابط) =====================
  async function scWebSearchOrFetch() {
    const inp = document.getElementById('scWebQueryInput');
    const q = (inp?.value || '').trim();
    if (!q) {
      _toast('أدخل عنوان البحث أو الكتاب أو رابطه المباشر على الشبكة.');
      return;
    }
    const btn = document.getElementById('scWebGoBtn');
    const resBox = document.getElementById('scWebResults');
    const prog = document.getElementById('scStep1Progress');
    const cfg = _getConversionConfig();
    if (btn) btn.disabled = true;
    if (resBox) resBox.innerHTML = '';
    if (prog) {
      prog.style.display = 'block';
      prog.innerHTML = q.startsWith('http')
        ? '⏳ جارٍ سحب المصدر من الرابط الشبكي وتحويله…'
        : '🔎 جارٍ البحث في الشبكة عن البحث/الكتاب…';
    }
    try {
      const sc = _readScopePayload();
      if (sc.invalid) { _toast(sc.invalid); if (btn) btn.disabled = false; return; }
      const customName = (document.getElementById('scStudyTitleInput')?.value || '').trim();
      const res = await fetch('/api/study-critique/web-acquire', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query_or_url: q,
          name: customName,
          ocr_engine: cfg.ocrEngine,
          ocr_model: cfg.ocrModel,
          scope_mode: sc.mode,
          scope_from: sc.scope_from,
          scope_to: sc.scope_to,
          scope_volume: sc.scope_volume,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر الوصول للمصدر الشبكي');

      if (data.mode === 'doc' && data.id) {
        _scState.sourceType = 'web';
        _scState.sourceLabel = q.slice(0, 120);
        await _pollConvertAndEmbed(data.id, data.name || customName || 'مصدر شبكي', sc);
        _toast('🌐 اكتمل سحب المصدر الشبكي وتحويله وتضمينه');
      } else {
        const items = data.results || [];
        if (prog) prog.style.display = 'none';
        if (!items.length) {
          if (resBox) resBox.innerHTML = '<div class="sc-muted-hint">لم يُعثر على نتائج مطابقة؛ يمكنك لصق الرابط المباشر للبحث أو ملف PDF هنا.</div>';
          return;
        }
        _scState.webResults = items;
        if (resBox) {
          resBox.innerHTML = items.map((it, idx) => `
            <div class="sc-web-row">
              <div class="sc-web-info">
                <div class="sc-web-title">${it.is_pdf ? '<span class="sc-pdf-pill">PDF</span> ' : ''}${_esc(it.title)}</div>
                <div class="sc-web-url" dir="ltr">${_esc(it.url)}</div>
                ${it.snippet ? `<div class="sc-web-snip">${_esc(it.snippet)}</div>` : ''}
              </div>
              <button type="button" class="btn-flat-secondary sc-web-pick-btn" onclick="scWebPickResult(${idx})">⬇️ سحب وتحويل وتضمين</button>
            </div>
          `).join('');
        }
      }
    } catch (err) {
      if (prog) { prog.style.display = 'block'; prog.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`; }
      _toast(err.message || 'تعذر السحب من الشبكة');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function scWebPickResult(idx) {
    const it = (_scState.webResults || [])[idx];
    if (!it || !it.url) return;
    const titleInp = document.getElementById('scStudyTitleInput');
    if (titleInp && !titleInp.value.trim()) titleInp.value = it.title || '';
    const webInp = document.getElementById('scWebQueryInput');
    if (webInp) webInp.value = it.url;
    await scWebSearchOrFetch();
  }

  // ===================== المصدر 3: تحميل ملف (PDF/DOCX/TXT/صور) =====================
  async function _loadExistingDocsSelect() {
    const sel = document.getElementById('scExistingDocsSelect');
    if (!sel) return;
    try {
      const res = await fetch('/api/documents');
      const data = await res.json();
      const docs = (data.documents || []).filter(d => d && d.status === 'done' && !d.archived);
      if (!docs.length) {
        sel.innerHTML = '<option value="">— لا توجد وثائق محوّلة سابقًا —</option>';
        return;
      }
      sel.innerHTML = '<option value="">— أو اختر وثيقة سبق تحويلها وتضمينها —</option>'
        + docs.map(d => `<option value="${_esc(d.id)}">${_esc(d.name)} (${_fmtInt(d.pages || 0)} ص${d.rag_status === 'done' ? ' · 🧠 مضمّن' : ''})</option>`).join('');
    } catch (_) {}
  }

  async function scPickExistingDoc(docId) {
    if (!docId) return;
    const sc = _readScopePayload();
    if (sc.invalid) { _toast(sc.invalid); return; }
    const prog = document.getElementById('scStep1Progress');
    try {
      if (prog) { prog.style.display = 'block'; prog.innerHTML = `⏳ جارٍ تحميل النص المحوَّل للوثيقة (${_esc(sc.label)})…`; }
      const qs = new URLSearchParams();
      if (sc.mode !== 'all') {
        qs.set('scope_mode', sc.mode);
        if (sc.scope_from) qs.set('scope_from', String(sc.scope_from));
        if (sc.scope_to) qs.set('scope_to', String(sc.scope_to));
        if (sc.scope_volume) qs.set('scope_volume', String(sc.scope_volume));
      }
      const res = await fetch(`/api/study-critique/doc-text/${encodeURIComponent(docId)}${qs.toString() ? '?' + qs.toString() : ''}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر قراءة الوثيقة');
      const titleInp = document.getElementById('scStudyTitleInput');
      if (titleInp && !titleInp.value.trim()) titleInp.value = data.name || '';
      _scState.docId = docId;
      _scState.title = (titleInp?.value || '').trim() || data.name || 'وثيقة محفوظة';
      _scState.sourceType = 'upload';
      _scState.sourceLabel = data.name || 'وثيقة محفوظة';
      _scState.scopeMode = data.scope_mode || sc.mode;
      _scState.scopeLabel = data.scope_label || sc.label;
      _scState.text = data.text || '';
      _scState.words = data.words || 0;
      _scState.pages = data.pages || 0;
      _scState.sourceMeta = {
        doc_id: docId,
        ocr_engine: data.ocr_engine,
        ocr_model: data.ocr_model,
        rag_status: data.rag_status,
        rag_chunks: data.rag_chunks,
        rag_model: data.rag_model,
      };
      if (data.rag_status !== 'done') {
        await _pollConvertAndEmbed(docId, _scState.title, sc);
      } else {
        if (prog) prog.innerHTML = `✅ الوثيقة جاهزة · النطاق: <strong>${_esc(_scState.scopeLabel)}</strong> (${_fmtInt(data.pages)} صفحة · ${_fmtInt(data.words)} كلمة · 🧠 مضمّنة دلاليًا بـ ${_fmtInt(data.rag_chunks)} مقطعًا).`;
        _updateStepper();
      }
      _toast('📄 تم ربط الوثيقة بنجاح');
    } catch (err) {
      if (prog) prog.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`;
    }
  }

  async function scUploadSelectedFile() {
    const inp = document.getElementById('scUploadFileInput');
    const files = inp && inp.files ? Array.from(inp.files) : [];
    if (!files.length) {
      _toast('اختر ملفًا واحدًا على الأقل (PDF أو Word أو TXT أو صور).');
      return;
    }
    const sc = _readScopePayload();
    if (sc.invalid) { _toast(sc.invalid); return; }
    const btn = document.getElementById('scUploadGoBtn');
    const prog = document.getElementById('scStep1Progress');
    const cfg = _getConversionConfig();
    if (btn) btn.disabled = true;
    if (prog) { prog.style.display = 'block'; prog.innerHTML = `📤 جارٍ رفع الملف وبدء التحويل (${_esc(sc.label)})…`; }
    try {
      const form = new FormData();
      files.forEach(f => form.append('files', f));
      const customTitle = (document.getElementById('scStudyTitleInput')?.value || '').trim();
      form.append('name', customTitle || files[0].name.replace(/\.[^.]+$/, ''));
      form.append('dpi', '150');
      form.append('ocr_engine', cfg.ocrEngine);
      if (cfg.ocrModel) form.append('ocr_model', cfg.ocrModel);
      form.append('scope_mode', sc.mode);
      if (sc.scope_volume) form.append('scope_volume', String(sc.scope_volume));
      if (sc.scope_from) form.append('scope_from', String(sc.scope_from));
      if (sc.scope_to) form.append('scope_to', String(sc.scope_to));

      const res = await fetch('/api/study-critique/upload', { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'فشل رفع الملف');
      _scState.sourceType = 'upload';
      _scState.sourceLabel = files.map(f => f.name).join('، ');
      if (!customTitle && document.getElementById('scStudyTitleInput')) {
        document.getElementById('scStudyTitleInput').value = data.name || '';
      }
      await _pollConvertAndEmbed(data.id, data.name || files[0].name, sc);
      _loadExistingDocsSelect();
      _toast('✅ اكتمل الرفع والتحويل والتضمين الدلالي');
    } catch (err) {
      if (prog) prog.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`;
      _toast(err.message || 'تعذر رفع وتحويل الملف');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  // ===================== الخطوة 2: التعقب العلمي المحكّم =====================
  async function scRunStep2Critique() {
    if (!_scState.text || _scState.text.length < 80) {
      _toast('أكمل الخطوة الأولى (استحضار/تحويل النص) أولًا.');
      return false;
    }
    const titleInp = (document.getElementById('scStudyTitleInput')?.value || '').trim();
    if (titleInp) _scState.title = titleInp;
    _scState.discipline = document.getElementById('scDisciplineSelect')?.value || _scState.discipline || 'auto';
    const model = document.getElementById('scCritiqueModelSelect')?.value || 'google/gemini-4-neon';
    const statusEl = document.getElementById('scStep2Status');
    const previewEl = document.getElementById('scStep2Preview');

    _scBusy = true;
    _updateStepper();
    if (statusEl) {
      statusEl.classList.remove('is-done');
      statusEl.style.display = 'block';
      statusEl.innerHTML = `⏳ جارٍ تنفيذ <strong>التعقب العلمي المحكّم</strong> عبر ${_esc(_modelTitle(model))}…`;
    }
    try {
      const res = await fetch('/api/study-critique/step-critique', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: _scState.title,
          text: _scState.text,
          model,
          discipline: _scState.discipline,
          source_meta: `${SOURCE_LABELS[_scState.sourceType] || ''} · ${_scState.sourceLabel} · ${_fmtInt(_scState.words)} كلمة`,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'فشل التعقب العلمي');
      _scState.critique = data;
      _scState.synthesis = null;
      if (_scState.discipline === 'auto' && data.discipline_detected && data.discipline_detected !== 'auto') {
        _scState.discipline = data.discipline_detected;
        const dSel = document.getElementById('scDisciplineSelect');
        if (dSel) dSel.value = data.discipline_detected;
      }
      if (statusEl) {
        statusEl.classList.add('is-done');
        statusEl.innerHTML = `<span class="sc-done-check" aria-hidden="true">✓</span> <strong>اكتمل التعقب العلمي</strong> في ${_esc(data.elapsed_sec)}ث · الدرجة العلمية: <strong>${_arNum(data.scientific_score)}/١٠٠</strong> · نقاط القوة: ${_arNum((data.strengths || []).length)} · الفجوات: ${_arNum((data.gaps || []).length)}`;
      }
      if (previewEl) {
        previewEl.style.display = 'block';
        previewEl.innerHTML = `<div class="sc-step-mini-verdict"><strong>الحكم العلمي:</strong> ${_esc(data.verdict || '')}</div>`;
      }
      _renderResultDashboard();
      _toast('🧠 اكتملت الخطوة الثانية: التعقب العلمي');
      return true;
    } catch (err) {
      if (statusEl) {
        statusEl.classList.remove('is-done');
        statusEl.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`;
      }
      _toast(err.message || 'تعذر إتمام التعقب العلمي');
      return false;
    } finally {
      _scBusy = false;
      _updateStepper();
    }
  }

  // ===================== الخطوة 3: التحقق والتحكيم عبر الشاملة =====================
  async function scRunStep3Referee() {
    if (!_scState.text || _scState.text.length < 80) {
      _toast('أكمل الخطوة الأولى (استحضار/تحويل النص) أولًا.');
      return false;
    }
    const titleInp = (document.getElementById('scStudyTitleInput')?.value || '').trim();
    if (titleInp) _scState.title = titleInp;
    _scState.discipline = document.getElementById('scDisciplineSelect')?.value || _scState.discipline || 'auto';
    const model = document.getElementById('scRefereeModelSelect')?.value || 'google/gemini-4-neon';
    const liveMcp = document.getElementById('scRefereeLiveMcp')?.checked !== false;
    const statusEl = document.getElementById('scStep3Status');

    _scBusy = true;
    _updateStepper();
    const t0 = Date.now();
    let tickStopped = false;
    const stopTick = () => {
      tickStopped = true;
      clearInterval(tick);
    };
    const tick = setInterval(() => {
      if (tickStopped) return;
      if (statusEl) {
        const s = Math.floor((Date.now() - t0) / 1000);
        statusEl.innerHTML = `⏳ جارٍ <strong>التحقق والتحكيم عبر أمهات الشاملة</strong> (${liveMcp ? 'بجولات MCP حيّة' : 'فحص مباشر'}) عبر ${_esc(_modelTitle(model))}… (${s}ث)`;
      }
    }, 1000);
    if (statusEl) {
      statusEl.classList.remove('is-done');
      statusEl.style.display = 'block';
      statusEl.innerHTML = `⏳ جارٍ بدء التحقق والتحكيم عبر الشاملة…`;
    }
    try {
      const res = await fetch('/api/research/harsh-referee', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          draft_text: _scState.text.slice(0, 160000),
          topic: _scState.title,
          discipline: _scState.discipline,
          model,
          enable_live_mcp: liveMcp,
          stages: ['weakest_links', 'shamela_audit', 'hidden_assumptions'],
        }),
      });
      const data = await res.json();
      stopTick();
      if (!res.ok) throw new Error(data.detail || 'تعذر إتمام التحقق والتحكيم');
      _scState.referee = data;
      _scState.synthesis = null;
      const doneSummary = `في ${_esc(data.elapsed_sec)}ث · فُحصت ${_fmtInt(data.draft_citations_verified || 0)} صفحة محالة + ${_fmtInt(data.sources_checked || 0)} شاهدًا · ${_arNum(data.mcp_rounds || 0)} جولات MCP · ${_arNum((data.actionable_items || []).length)} بندًا نقديًا`;
      if (_scState.critique) {
        if (statusEl) {
          statusEl.classList.remove('is-done');
          statusEl.innerHTML = `<span class="sc-done-check" aria-hidden="true">✓</span> <strong>اكتمل التحقق والتحكيم</strong> ${doneSummary}<br>⚖️ جارٍ دمج التعقب العلمي والتحقق والتحكيم في النتيجة النهائية الموحدة…`;
        }
        await scRunStep4Synthesize(true);
        if (statusEl) {
          statusEl.classList.add('is-done');
          statusEl.innerHTML = `<span class="sc-done-check" aria-hidden="true">✓</span> <strong>اكتمل التحقق والتحكيم ودمج النتيجة النهائية</strong> ${doneSummary}`;
        }
      } else {
        if (statusEl) {
          statusEl.classList.add('is-done');
          statusEl.innerHTML = `<span class="sc-done-check" aria-hidden="true">✓</span> <strong>اكتمل التحقق والتحكيم</strong> ${doneSummary}`;
        }
        _renderResultDashboard();
        await scSaveCurrentStudy(true);
      }
      scGoToStep(4);
      _toast('⚔️ اكتمل التحقق والتحكيم وصيغت النتيجة النهائية المدمجة وحُفظت في الجدول!');
      return true;
    } catch (err) {
      stopTick();
      if (statusEl) {
        statusEl.classList.remove('is-done');
        statusEl.innerHTML = `<span class="sc-err-hint">❌ ${_esc(err.message || err)}</span>`;
      }
      _toast(err.message || 'تعذر إتمام التحقق والتحكيم');
      return false;
    } finally {
      stopTick();
      _scBusy = false;
      _updateStepper();
    }
  }

  async function scRunFullPipeline() {
    const ok2 = await scRunStep2Critique();
    if (!ok2) return;
    await scRunStep3Referee();
  }

  function _hasSynthesisResult() {
    const syn = _scState.synthesis;
    return Boolean(syn && (syn.integrated_summary || syn.final_decision || (Number.isFinite(Number(syn.final_score)) && Number(syn.final_score) > 0)));
  }

  function _syncSynthesizeBtn() {
    const btn = document.getElementById('scSynthesizeBtn');
    if (!btn) return;
    if (_hasSynthesisResult()) {
      btn.classList.add('is-merged');
      btn.innerHTML = '<span class="sc-done-check sc-btn-check" aria-hidden="true">✓</span> نتيجة مدمجة';
      btn.title = 'اكتمل دمج التعقب والتحكيم — اضغط لإعادة الدمج';
    } else {
      btn.classList.remove('is-merged');
      btn.innerHTML = '⚖️ دمج التعقب والتحكيم';
      btn.title = 'دمج التعقب العلمي والتحقق والتحكيم في نتيجة نهائية موحدة';
    }
  }

  async function scRunStep4Synthesize(silent) {
    if (!_scState.critique && !_scState.referee) {
      if (!silent) _toast('شغّل التعقب العلمي والتحقق والتحكيم أولًا.');
      return false;
    }
    const btn = document.getElementById('scSynthesizeBtn');
    if (btn) {
      btn.disabled = true;
      btn.classList.remove('is-merged');
      btn.innerHTML = '⏳ جارٍ دمج النتيجة النهائية…';
    }
    try {
      const model = document.getElementById('scRefereeModelSelect')?.value
        || document.getElementById('scCritiqueModelSelect')?.value
        || 'google/gemini-4-neon';
      const res = await fetch('/api/study-critique/synthesize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: _scState.title,
          scope_label: _scState.scopeLabel || 'البحث كاملًا',
          source_label: _scState.sourceLabel || '',
          critique: _scState.critique || {},
          referee: _scState.referee || {},
          model,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر دمج النتيجة النهائية');
      _scState.synthesis = data;
      _renderResultDashboard();
      await scSaveCurrentStudy(true);
      if (!silent) _toast('🏆 تم توليد النتيجة النهائية المدمجة وحفظها');
      return true;
    } catch (err) {
      if (!silent) _toast(err.message || 'تعذر دمج النتيجة النهائية');
      return false;
    } finally {
      if (btn) btn.disabled = false;
      _syncSynthesizeBtn();
    }
  }

  // ===================== حساب الدرجة المدمجة وبناء لوحة النتيجة البصرية =====================
  function _computeCombinedMetrics() {
    const crit = _scState.critique;
    const ref = _scState.referee;
    const syn = _scState.synthesis;
    const critScore = crit ? Number(crit.scientific_score || 0) : null;
    const items = (ref && Array.isArray(ref.actionable_items)) ? ref.actionable_items : [];
    const highCnt = items.filter(x => String(x.severity || '').includes('عالي')).length;
    const medCnt = items.filter(x => String(x.severity || '').includes('متوسط')).length;
    const lowCnt = Math.max(0, items.length - highCnt - medCnt);

    const highSrcCnt = items.filter(x => String(x.severity || '').includes('عالي') && x.category === 'source_error').length;
    const highOtherCnt = Math.max(0, highCnt - highSrcCnt);
    // ميزان منصف: 90% لجودة البحث العلمية والمنهجية، و10% لإشكالات الحواشي والشكل (v1.15.78)
    const refScore = ref
      ? Math.max(50, Math.min(100, Math.round(100 - Math.min(32, highSrcCnt * 6 + highOtherCnt * 3) - Math.min(14, medCnt * 1.5) - Math.min(4, lowCnt * 0.5))))
      : null;

    let overall = 0;
    if (syn && Number.isFinite(Number(syn.final_score)) && Number(syn.final_score) > 0) {
      overall = Math.round(Number(syn.final_score));
    } else if (critScore != null && refScore != null) {
      overall = Math.round(critScore * 0.90 + refScore * 0.10);
    } else if (critScore != null) {
      overall = critScore;
    } else if (refScore != null) {
      overall = refScore;
    }
    const grade = overall >= 90 ? 'ممتاز'
      : overall >= 80 ? 'جيد جدًا'
      : overall >= 68 ? 'جيد'
      : overall >= 55 ? 'متوسط'
      : 'يحتاج إعادة بناء';

    _scState.overallScore = overall;
    _scState.grade = grade;
    return { overall, grade, critScore, refScore, items, highCnt, medCnt, lowCnt };
  }

  function _renderResultDashboard() {
    const sec = document.getElementById('scResultSection');
    const body = document.getElementById('scResultBody');
    if (!sec || !body) return;
    if (!_scState.critique && !_scState.referee) {
      sec.style.display = 'none';
      _syncSynthesizeBtn();
      return;
    }
    sec.style.display = 'block';
    _syncSynthesizeBtn();
    _disposeCharts();

    const m = _computeCombinedMetrics();
    const crit = _scState.critique || {};
    const ref = _scState.referee || {};
    const gradeCls = m.overall >= 85 ? 'is-excellent' : (m.overall >= 70 ? 'is-good' : (m.overall >= 55 ? 'is-mid' : 'is-weak'));

    const bulletsHtml = (arr, cls) => (arr && arr.length)
      ? `<ul class="sc-bullet-list ${cls || ''}">${arr.map(x => `<li>${_esc(x)}</li>`).join('')}</ul>`
      : '<div class="sc-muted-hint">لا توجد عناصر مسجّلة في هذا المحور.</div>';

    // تقرير التحقق والتحكيم بالماركداون المختوم (مع حماية وسوم cit-src من marked.parse)
    const refHtml = ref.report_markdown ? _renderStampedMarkdownSafe(ref.report_markdown) : '';

    // لوحة النتيجة النهائية المدمجة (التعقب العلمي + التحقق والتحكيم)
    const syn = _scState.synthesis || null;
    let synthesisHtml = '';
    if (syn && (syn.integrated_summary || syn.final_decision)) {
      const decCls = m.overall >= 78 ? '' : (m.overall >= 60 ? 'is-mid' : 'is-weak');
      const fixRows = (syn.priority_fixes || []).map((fx, i) => {
        const scCls = String(fx.priority || '').includes('عالي') ? 'is-high' : (String(fx.priority || '').includes('متوسط') ? 'is-med' : 'is-low');
        return `<tr>
          <td>${_arNum(i + 1)}</td>
          <td><span class="sc-sev-chip ${scCls}">${_esc(fx.priority || 'عالي')}</span></td>
          <td><span class="sc-src-origin-chip">${_esc(fx.source_tag || 'التعقب + الشاملة')}</span></td>
          <td><strong>${_esc(fx.area || '')}:</strong> ${_esc(fx.action || '')}</td>
        </tr>`;
      }).join('');
      synthesisHtml = `
      <div class="sc-synthesis-box">
        <div class="sc-synthesis-head">
          <h4>🏆 النتيجة النهائية المدمجة (دمج التعقب العلمي + التحقق والتحكيم أمام الشاملة)</h4>
          ${syn.final_decision ? `<span class="sc-decision-pill ${decCls}">${_esc(syn.final_decision)}</span>` : ''}
        </div>
        ${syn.integrated_summary ? `<p class="sc-synthesis-summary">${_esc(syn.integrated_summary)}</p>` : ''}
        <div class="sc-detail-grid" style="margin-bottom:10px;">
          <div class="sc-detail-card is-attr">
            <h4>🤝 مواضع التوافق المؤكَّدة بين التعقب وفحص الشاملة</h4>
            ${bulletsHtml(syn.convergence_points)}
          </div>
          <div class="sc-detail-card is-strength">
            <h4>🌟 المزايا العلمية الثابتة بعد المحاكمة المزدوجة</h4>
            ${bulletsHtml(syn.preserved_merits)}
          </div>
        </div>
        ${fixRows ? `
        <div style="margin-top:8px;">
          <div style="font-weight:800;font-size:13px;margin-bottom:6px;">🎯 خارطة أولويات الإصلاح الموحّدة (مرتّبة بالأخطر أولًا بلا تكرار)</div>
          <div class="sc-table-wrap">
            <table class="sc-data-table">
              <thead>
                <tr>
                  <th style="width:40px;">#</th>
                  <th style="width:80px;">الأولوية</th>
                  <th style="width:140px;">المصدر</th>
                  <th>الإجراء التصويبي المطلوب</th>
                </tr>
              </thead>
              <tbody>${fixRows}</tbody>
            </table>
          </div>
        </div>` : ''}
        ${syn.verdict_for_reader ? `<div class="sc-reader-box"><strong>📌 التوصية النهائية للقارئ والباحث:</strong> ${_esc(syn.verdict_for_reader)}</div>` : ''}
      </div>`;
    }

    const itemsRows = (m.items || []).map((it, idx) => {
      const cm = CAT_META[it.category] || { label: it.category || 'ملاحظة', color: COLOR_SLATE };
      const sevCls = String(it.severity || '').includes('عالي') ? 'is-high' : (String(it.severity || '').includes('متوسط') ? 'is-med' : 'is-low');
      const cleanTitle = String(it.title || '').replace(/`/g, '').replace(/\*\*/g, '');
      const cleanDir = String(it.directive || '').replace(/`/g, '').replace(/\*\*/g, '');
      return `<tr>
        <td>${_arNum(idx + 1)}</td>
        <td><span class="sc-cat-chip" style="background:${cm.color}18;color:${cm.color};border-color:${cm.color}44;">${_esc(cm.label)}</span></td>
        <td><span class="sc-sev-chip ${sevCls}">${_esc(it.severity || 'متوسط')}</span></td>
        <td><strong>${_esc(cleanTitle)}</strong><div class="sc-item-dir">${_esc(cleanDir)}</div></td>
      </tr>`;
    }).join('');

    body.innerHTML = `
      <div class="sc-verdict-hero">
        <div class="sc-verdict-left">
          <div class="sc-verdict-kicker">${SOURCE_LABELS[_scState.sourceType] || '📚 دراسة'} · ${_esc(_scState.sourceLabel || '')} · <span class="sc-scope-pill">${_esc(_scState.scopeLabel || 'البحث كاملًا')}</span></div>
          <h3 class="sc-verdict-title">${_esc(_scState.title || 'دراسة ونقد')}</h3>
          <p class="sc-verdict-text">${_esc((syn && syn.verdict_for_reader) || crit.summary_executive || crit.verdict || 'اكتمل التحكيم النقدي والفحص أمام أمهات الشاملة.')}</p>
        </div>
        <div class="sc-verdict-score-box ${gradeCls}">
          <div class="sc-score-num">${_arNum(m.overall)}<span>/١٠٠</span></div>
          <div class="sc-score-grade">${_esc((syn && syn.final_decision) || m.grade)}</div>
        </div>
      </div>

      ${synthesisHtml}

      <div class="sc-kpi-grid">
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">🧠 التعقب العلمي</div>
          <div class="sc-kpi-val" style="color:${COLOR_TEAL};">${m.critScore != null ? _arNum(m.critScore) + '/١٠٠' : '—'}</div>
        </div>
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">⚔️ سلامة التحكيم</div>
          <div class="sc-kpi-val" style="color:${COLOR_PURPLE};">${m.refScore != null ? _arNum(m.refScore) + '/١٠٠' : '—'}</div>
        </div>
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">📚 شواهد الشاملة المفحوصة</div>
          <div class="sc-kpi-val" style="color:${COLOR_BLUE};">${_fmtInt(ref.sources_checked || 0)}</div>
        </div>
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">🔴 ملاحظات حرجة</div>
          <div class="sc-kpi-val" style="color:${COLOR_RED};">${_arNum(m.highCnt)} <small>/ ${_arNum(m.items.length)}</small></div>
        </div>
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">🔁 جولات الشاملة الحيّة</div>
          <div class="sc-kpi-val" style="color:${COLOR_GOLD};">${_arNum(ref.mcp_rounds || 0)}</div>
        </div>
        <div class="sc-kpi-card">
          <div class="sc-kpi-lbl">📝 حجم النص المدروس</div>
          <div class="sc-kpi-val">${_fmtInt(_scState.words || 0)} <small>كلمة</small></div>
        </div>
      </div>

      <div class="sc-charts-grid">
        <div class="sc-chart-card">
          <div class="sc-chart-head">🕸️ الرادار العلمي للمحاور الستة (التعقب العلمي)</div>
          <div class="sc-chart-canvas" id="scChartRadar"></div>
        </div>
        <div class="sc-chart-card">
          <div class="sc-chart-head">📊 تفصيل درجات المحاور والمستوى الكلي</div>
          <div class="sc-chart-canvas" id="scChartAxes"></div>
        </div>
        <div class="sc-chart-card">
          <div class="sc-chart-head">🍩 تصنيف ثغرات وملاحظات «التحقق والتحكيم»</div>
          <div class="sc-chart-canvas" id="scChartCats"></div>
        </div>
        <div class="sc-chart-card">
          <div class="sc-chart-head">⚖️ توزيع الشدّة والتغطية المرجعية في الشاملة</div>
          <div class="sc-chart-canvas" id="scChartSev"></div>
        </div>
      </div>

      ${_scState.critique ? `
      <div class="sc-detail-grid">
        <div class="sc-detail-card is-strength">
          <h4>✅ نقاط القوة العلمية والمنهجية</h4>
          ${bulletsHtml(crit.strengths, 'is-good')}
        </div>
        <div class="sc-detail-card is-gap">
          <h4>⚠️ الفجوات العلمية ومواضع القصور</h4>
          ${bulletsHtml(crit.gaps, 'is-warn')}
        </div>
        <div class="sc-detail-card is-attr">
          <h4>🔍 ملاحظات دقة النسبة وتحرير محل النزاع</h4>
          ${bulletsHtml(crit.attribution_notes, 'is-info')}
        </div>
        <div class="sc-detail-card is-act">
          <h4>🎯 توصيات الاستدراك والتصويب العملية</h4>
          ${bulletsHtml(crit.actionable_steps, 'is-act')}
        </div>
      </div>` : ''}

      ${m.items.length ? `
      <div class="sc-section-card">
        <h4>📋 جدول بنود «التحقق والتحكيم» المصنّفة (${_arNum(m.items.length)} بندًا)</h4>
        <div class="sc-table-wrap">
          <table class="sc-data-table">
            <thead>
              <tr>
                <th style="width:44px;">#</th>
                <th style="width:165px;">التصنيف</th>
                <th style="width:90px;">الشدّة</th>
                <th>الملاحظة العلمية والتوجيه التحقيقي</th>
              </tr>
            </thead>
            <tbody>${itemsRows}</tbody>
          </table>
        </div>
      </div>` : ''}

      ${refHtml ? `
      <div class="sc-section-card">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:10px;">
          <h4 style="margin:0;">⚔️ التقرير التفصيلي الكامل للتحقق والتحكيم أمام أمهات الشاملة</h4>
          <span class="sc-muted-pill">المحكّم: ${_esc(_modelTitle(ref.model_used || ''))} · ${_fmtInt(ref.draft_citations_verified || 0)} صفحة محقّقة · ${_esc(ref.elapsed_sec || 0)}ث</span>
        </div>
        <div class="sc-referee-md assistant-message-body" id="scRefereeMdBody">${refHtml}</div>
      </div>` : ''}
    `;

    // تفعيل أزرار تصفح الشاملة التفاعلية داخل تقرير التحكيم
    const mdEl = document.getElementById('scRefereeMdBody');
    if (mdEl && typeof attachCitationClickHandlers === 'function') {
      try { attachCitationClickHandlers(mdEl); } catch (_) {}
    }

    setTimeout(() => _renderAllCharts(m), 60);
  }

  function _renderAllCharts(m) {
    if (typeof window.echarts === 'undefined') return;
    const tk = _themeTokens();
    const crit = _scState.critique || {};
    const ref = _scState.referee || {};
    const axes = crit.axes_scores || {
      methodology: m.overall, reasoning: m.overall, documentation: m.overall,
      coverage: m.overall, attribution: m.overall, originality: m.overall,
    };

    const initChart = (id, option) => {
      const el = document.getElementById(id);
      if (!el) return null;
      // منع تداخل نصوص وسيلة الإيضاح مع الأيقونات في Canvas2D داخل صفحات RTL (v1.15.91)
      el.setAttribute('dir', 'ltr');
      const ch = window.echarts.init(el);
      // إيقاف الحركة التدريجية حتى يكتمل رسم الدائرة والأعمدة 100% فورًا ويظهر الشارت كاملًا في PDF (v1.15.91)
      ch.setOption(Object.assign({ animation: false }, option));
      _scCharts.push(ch);
      return ch;
    };

    const axisKeys = Object.keys(AXIS_LABELS);
    const axisNames = axisKeys.map(k => AXIS_LABELS[k]);
    const axisVals = axisKeys.map(k => Number(axes[k] || 0));

    // 1) Radar Chart
    initChart('scChartRadar', {
      tooltip: { trigger: 'item' },
      radar: {
        radius: '66%',
        indicator: axisNames.map(n => ({ name: n, max: 100 })),
        axisName: { color: tk.text, fontFamily: 'Tajawal, sans-serif', fontSize: 11.5, fontWeight: 700 },
        splitArea: { areaStyle: { color: tk.isDark ? ['rgba(255,255,255,0.03)', 'rgba(255,255,255,0.06)'] : ['#faf8f5', '#f1ece4'] } },
        splitLine: { lineStyle: { color: tk.border } },
      },
      series: [{
        type: 'radar',
        data: [{
          value: axisVals,
          name: 'تقييم الدراسة',
          areaStyle: { color: tk.accentSubtle },
          lineStyle: { color: tk.accent, width: 2.5 },
          itemStyle: { color: tk.accent },
        }],
      }],
    });

    // 2) Horizontal Axes Bar Chart
    initChart('scChartAxes', {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { top: 14, bottom: 24, left: 26, right: 120 },
      xAxis: { type: 'value', max: 100, axisLabel: { color: tk.muted }, splitLine: { lineStyle: { color: tk.border } } },
      yAxis: {
        type: 'category',
        inverse: true,
        data: ['الدرجة الكلية', ...axisNames],
        axisLabel: { color: tk.text, fontFamily: 'Tajawal, sans-serif', fontWeight: 600, fontSize: 11.5 },
      },
      series: [{
        type: 'bar',
        barWidth: 16,
        data: [
          { value: m.overall, itemStyle: { color: tk.accent, borderRadius: [4, 4, 4, 4] } },
          ...axisVals.map(v => ({
            value: v,
            itemStyle: {
              color: v >= 85 ? tk.accent : (v >= 70 ? tk.accent2 : (v >= 55 ? COLOR_GOLD : COLOR_RED)),
              borderRadius: [4, 4, 4, 4],
            },
          })),
        ],
        label: { show: true, position: 'left', color: tk.text, fontWeight: 700, formatter: '{c}%' },
      }],
    });

    // 3) Donut Chart of Referee Categories
    const catCounts = {};
    (m.items || []).forEach(it => {
      const k = it.category || 'weakest_link';
      catCounts[k] = (catCounts[k] || 0) + 1;
    });
    const pieData = Object.keys(CAT_META).map(k => ({
      name: CAT_META[k].label,
      value: catCounts[k] || 0,
      itemStyle: { color: CAT_META[k].color },
    })).filter(d => d.value > 0);
    if (!pieData.length) {
      pieData.push({ name: 'لا توجد ثغرات مرصودة', value: 1, itemStyle: { color: tk.accent } });
    }
    initChart('scChartCats', {
      animation: false,
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: {
        bottom: 0,
        itemWidth: 14,
        itemHeight: 10,
        itemGap: 14,
        textStyle: { color: tk.text, fontFamily: 'Tajawal, sans-serif', fontSize: 11 },
      },
      series: [{
        type: 'pie',
        animation: false,
        radius: ['40%', '64%'],
        center: ['50%', '40%'],
        label: { color: tk.text, fontFamily: 'Tajawal, sans-serif', fontSize: 11, formatter: '{c}' },
        data: pieData,
      }],
    });

    // 4) Severity & Verification Bar Chart
    initChart('scChartSev', {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { top: 22, bottom: 32, left: 36, right: 16 },
      xAxis: {
        type: 'category',
        data: ['حرجة (عالي)', 'متوسطة', 'منخفضة', 'صفحات محققة', 'شواهد الشاملة'],
        axisLabel: { color: tk.text, fontFamily: 'Tajawal, sans-serif', fontSize: 11 },
      },
      yAxis: { type: 'value', axisLabel: { color: tk.muted }, splitLine: { lineStyle: { color: tk.border } } },
      series: [{
        type: 'bar',
        barWidth: 28,
        data: [
          { value: m.highCnt, itemStyle: { color: COLOR_RED, borderRadius: [6, 6, 0, 0] } },
          { value: m.medCnt, itemStyle: { color: COLOR_GOLD, borderRadius: [6, 6, 0, 0] } },
          { value: m.lowCnt, itemStyle: { color: tk.accent2, borderRadius: [6, 6, 0, 0] } },
          { value: Number(ref.draft_citations_verified || 0), itemStyle: { color: tk.accent, borderRadius: [6, 6, 0, 0] } },
          { value: Number(ref.sources_checked || 0), itemStyle: { color: COLOR_PURPLE, borderRadius: [6, 6, 0, 0] } },
        ],
        label: { show: true, position: 'top', color: tk.text, fontWeight: 700 },
      }],
    });

    window.addEventListener('resize', _resizeCharts);
  }

  function _resizeCharts() {
    _scCharts.forEach(ch => { try { if (ch && !ch.isDisposed()) ch.resize(); } catch (_) {} });
  }

  // ===================== تصدير التقرير والشارتات بصيغة PDF =====================
  async function _loadBrandLogoDataUrl() {
    try {
      const domImg = document.querySelector('.brand-mark');
      const src = (domImg && (domImg.currentSrc || domImg.getAttribute('src'))) || '/static/brand-mark.png';
      if (src.startsWith('data:image/')) return src;
      const resp = await fetch(src, { cache: 'force-cache' });
      if (!resp.ok) throw new Error('logo fetch failed');
      const blob = await resp.blob();
      return await new Promise((resolve) => {
        const reader = new FileReader();
        reader.onloadend = () => resolve(typeof reader.result === 'string' ? reader.result : '');
        reader.onerror = () => resolve('');
        reader.readAsDataURL(blob);
      });
    } catch (_) {
      return '';
    }
  }

  function _buildPdfHtml(logoDataUrl) {
    const body = document.getElementById('scResultBody');
    if (!body) return '';
    const clone = body.cloneNode(true);
    // استبدال رسوم ECharts بصور PNG عالية الدقة
    const origCanvases = body.querySelectorAll('.sc-chart-canvas');
    const cloneCanvases = clone.querySelectorAll('.sc-chart-canvas');
    origCanvases.forEach((origEl, idx) => {
      const targetEl = cloneCanvases[idx];
      if (!targetEl) return;
      const inst = typeof window.echarts !== 'undefined' ? window.echarts.getInstanceByDom(origEl) : null;
      if (inst && !inst.isDisposed()) {
        try {
          inst.setOption({ animation: false });
          const dataUrl = inst.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#ffffff' });
          targetEl.innerHTML = `<img src="${dataUrl}" style="width:100%;height:auto;display:block;border-radius:8px;" />`;
          targetEl.style.height = 'auto';
        } catch (_) {}
      }
    });

    const tk = _themeTokens();
    const acc = tk.accent || '#B56A4C';
    const now = new Date();
    const dateStr = now.toLocaleDateString('ar-EG', { year: 'numeric', month: 'long', day: 'numeric' });
    let hijriStr = '';
    try {
      hijriStr = new Intl.DateTimeFormat('ar-SA-u-ca-islamic-umalqura', { day: 'numeric', month: 'long', year: 'numeric' }).format(now);
    } catch (_) {
      try {
        hijriStr = new Intl.DateTimeFormat('ar-SA-u-ca-islamic', { day: 'numeric', month: 'long', year: 'numeric' }).format(now);
      } catch (__) {}
    }
    const fullDateStr = hijriStr ? `${hijriStr} · الموافق ${dateStr}` : dateStr;
    const logoHtml = logoDataUrl
      ? `<div class="pdf-logo-wrap"><img class="pdf-brand-logo" src="${logoDataUrl}" alt="شعار المغني" /></div>`
      : '';
    return `<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
      <title>تقرير «دراسة ونقد» — ${_esc(_scState.title || '')}</title>
      <style>
        @page { size: A4; margin: 14mm; }
        body { font-family: 'Tajawal', 'Amiri', -apple-system, sans-serif; color: #1e293b; background: #fff; line-height: 1.75; font-size: 12.5px; direction: rtl; }
        .pdf-banner { display: flex; align-items: center; justify-content: flex-start; gap: 18px; border-bottom: 3px solid ${acc}; padding-bottom: 12px; margin-bottom: 16px; text-align: right; }
        .pdf-logo-wrap { display: flex; align-items: center; justify-content: flex-start; flex-shrink: 0; }
        .pdf-brand-logo { height: 76px; max-width: 260px; width: auto; object-fit: contain; display: block; }
        .pdf-banner-text { flex: 1; min-width: 0; text-align: right; }
        .pdf-banner h1 { margin: 0 0 5px; font-size: 20px; color: #0f172a; }
        .pdf-banner p { margin: 0; font-size: 11.5px; color: #475569; line-height: 1.7; }
        .sc-verdict-hero { display: flex; justify-content: space-between; align-items: center; gap: 16px; border: 1px solid #cbd5e1; border-radius: 12px; padding: 14px; background: #f8fafc; margin-bottom: 14px; }
        .sc-verdict-title { margin: 4px 0 6px; font-size: 16px; color: #0f172a; }
        .sc-verdict-score-box { min-width: 110px; text-align: center; padding: 10px 14px; border-radius: 12px; background: ${acc}; color: #fff; }
        .sc-score-num { font-size: 24px; font-weight: 800; }
        .sc-score-num span { font-size: 12px; opacity: 0.85; }
        .sc-kpi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 14px; }
        .sc-kpi-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 8px 10px; text-align: center; }
        .sc-kpi-lbl { font-size: 11px; color: #64748b; }
        .sc-kpi-val { font-size: 16px; font-weight: 800; color: #0f172a; }
        .sc-charts-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
        .sc-chart-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px; break-inside: avoid; }
        .sc-chart-head { font-weight: 700; font-size: 12px; margin-bottom: 6px; color: #0f172a; }
        .sc-detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }
        .sc-detail-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px 12px; break-inside: avoid; }
        .sc-detail-card h4 { margin: 0 0 6px; font-size: 13px; }
        .sc-bullet-list { margin: 0; padding-right: 18px; }
        .sc-bullet-list li { margin-bottom: 4px; }
        .sc-section-card { border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; margin-bottom: 14px; }
        .sc-data-table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
        .sc-data-table th, .sc-data-table td { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: right; vertical-align: top; }
        .sc-data-table th { background: #f1f5f9; }
        .sc-cat-chip, .sc-sev-chip, .sc-scope-pill, .sc-src-origin-chip { display: inline-block; padding: 2px 6px; border-radius: 6px; font-size: 10.5px; font-weight: 700; border: 1px solid #cbd5e1; }
        .sc-synthesis-box { border: 1.5px solid ${acc}; border-radius: 12px; padding: 12px 14px; background: #f8fafc; margin-bottom: 14px; break-inside: avoid; }
        .sc-synthesis-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
        .sc-synthesis-head h4 { margin: 0; font-size: 14px; color: ${acc}; }
        .sc-decision-pill { display: inline-block; padding: 3px 10px; border-radius: 999px; background: ${acc}; color: #fff; font-size: 11px; font-weight: 800; }
        .sc-reader-box { margin-top: 8px; padding: 8px 10px; border-right: 4px solid ${acc}; background: #f8fafc; font-size: 11.8px; }
        .cit-src { color: ${acc}; font-weight: 600; }
        .cit-unresolved { color: #b45309; text-decoration: none !important; border-bottom: none !important; }
      </style></head><body>
      <div class="pdf-banner">
        ${logoHtml}
        <div class="pdf-banner-text">
          <h1>تقرير «دراسة ونقد»</h1>
          <p>${_esc(_scState.title || '')} · النطاق: ${_esc(_scState.scopeLabel || 'البحث كاملًا')} · المصدر: ${_esc(SOURCE_LABELS[_scState.sourceType] || '')} · تاريخ التصدير: ${_esc(fullDateStr)}</p>
        </div>
      </div>
      ${clone.innerHTML}
    </body></html>`;
  }

  function _formatHijriGregorian(rawVal) {
    let dt = null;
    if (rawVal) {
      const s = String(rawVal).trim();
      dt = new Date(s.includes('T') ? s : s.replace(' ', 'T'));
    }
    if (!dt || Number.isNaN(dt.getTime())) {
      return { hijri: '—', greg: '' };
    }
    const greg = dt.toLocaleDateString('ar-EG', { year: 'numeric', month: 'short', day: 'numeric' });
    let hijri = '';
    try {
      hijri = new Intl.DateTimeFormat('ar-SA-u-ca-islamic-umalqura', { day: 'numeric', month: 'short', year: 'numeric' }).format(dt);
    } catch (_) {
      try {
        hijri = new Intl.DateTimeFormat('ar-SA-u-ca-islamic', { day: 'numeric', month: 'short', year: 'numeric' }).format(dt);
      } catch (__) {}
    }
    return { hijri: hijri || greg, greg: hijri ? greg : '' };
  }

  async function _generateStudyPdfBlob() {
    const logoDataUrl = await _loadBrandLogoDataUrl();
    const html = _buildPdfHtml(logoDataUrl);
    if (!html) throw new Error('لا يوجد تقرير جاهز للتصدير بعد.');
    const safeTitle = `دراسة_ونقد_${(_scState.title || 'بحث').replace(/[\s/\\:*?"<>|]+/g, '_').slice(0, 60)}`;
    const resp = await fetch('/api/projects/export-pdf', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: safeTitle, html }),
    });
    if (!resp.ok) throw new Error('PDF export failed');
    const blob = await resp.blob();
    if (!blob || blob.size < 500) throw new Error('Empty PDF');
    return { blob, html, safeTitle, filename: `${safeTitle}.pdf` };
  }

  async function scExportPdf() {
    const logoDataUrl = await _loadBrandLogoDataUrl();
    const html = _buildPdfHtml(logoDataUrl);
    if (!html) {
      _toast('لا يوجد تقرير جاهز للتصدير بعد.');
      return;
    }
    const btn = document.getElementById('scExportPdfBtn');
    const orig = btn ? btn.innerHTML : '';
    if (btn) { btn.disabled = true; btn.innerHTML = '⏳ جارٍ تصدير PDF…'; }
    const safeTitle = `دراسة_ونقد_${(_scState.title || 'بحث').replace(/[\s/\\:*?"<>|]+/g, '_').slice(0, 60)}`;
    try {
      const resp = await fetch('/api/projects/export-pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: safeTitle, html }),
      });
      if (!resp.ok) throw new Error('PDF export failed');
      const blob = await resp.blob();
      if (!blob || blob.size < 500) throw new Error('Empty PDF');
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${safeTitle}.pdf`;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { a.remove(); URL.revokeObjectURL(url); }, 1500);
      _toast('📄 تم تصدير تقرير الدراسة والنقد بصيغة PDF بنجاح');
    } catch (_) {
      const w = window.open('', '_blank', 'width=1050,height=850');
      if (w) {
        w.document.write(html.replace('</body>', '<script>setTimeout(() => window.print(), 350);</script></body>'));
        w.document.close();
      } else {
        _toast('تعذر تصدير ملف PDF — يرجى المحاولة مرة أخرى.');
      }
    } finally {
      if (btn) { btn.disabled = false; btn.innerHTML = orig || '📄 تصدير PDF'; }
    }
  }

  function _findScrollParent(el) {
    let node = el ? el.parentElement : null;
    while (node && node !== document.body && node !== document.documentElement) {
      const ov = getComputedStyle(node).overflowY;
      if ((ov === 'auto' || ov === 'scroll') && node.scrollHeight > node.clientHeight + 2) {
        return node;
      }
      node = node.parentElement;
    }
    return null;
  }

  function _preserveAnchorScroll(anchorEl, fn) {
    if (!anchorEl || typeof anchorEl.getBoundingClientRect !== 'function') {
      return fn();
    }
    const scroller = _findScrollParent(anchorEl);
    const beforeTop = anchorEl.getBoundingClientRect().top;
    const res = fn();
    const adjust = () => {
      try {
        const delta = anchorEl.getBoundingClientRect().top - beforeTop;
        if (Math.abs(delta) > 0.5) {
          if (scroller) scroller.scrollTop += delta;
          else window.scrollBy(0, delta);
        }
      } catch (_) {}
    };
    adjust();
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(adjust);
    }
    return res;
  }

  async function scExportSavedStudyPdf(studyId, triggerBtn) {
    const it = _scSavedList.find(x => String(x.id) === String(studyId));
    if (!it) return;
    const origHtml = triggerBtn ? triggerBtn.innerHTML : '';
    if (triggerBtn) {
      triggerBtn.disabled = true;
      triggerBtn.textContent = '⏳';
    }
    try {
      scLoadSavedStudy(studyId, false, { noScroll: true, anchorEl: triggerBtn });
      await new Promise(resolve => setTimeout(resolve, 550));
      const { blob, filename } = await _generateStudyPdfBlob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { a.remove(); URL.revokeObjectURL(url); }, 1500);
      _toast('تم تصدير تقرير الدراسة والنقد بصيغة PDF بنجاح');
    } catch (_) {
      _toast('تعذر تصدير ملف PDF — يرجى المحاولة مرة أخرى.');
    } finally {
      if (triggerBtn) {
        triggerBtn.disabled = false;
        triggerBtn.innerHTML = origHtml || 'PDF';
      }
    }
  }

  async function scShareSavedStudyPdf(studyId, triggerBtn) {
    const it = _scSavedList.find(x => String(x.id) === String(studyId));
    if (!it) return;
    const origHtml = triggerBtn ? triggerBtn.innerHTML : '';
    if (triggerBtn) {
      triggerBtn.disabled = true;
      triggerBtn.textContent = '⏳';
    }
    try {
      scLoadSavedStudy(studyId, false, { noScroll: true, anchorEl: triggerBtn });
      await new Promise(resolve => setTimeout(resolve, 550));
      const { blob, filename } = await _generateStudyPdfBlob();
      const pdfFile = new File([blob], filename, { type: 'application/pdf' });
      const shareTitle = `تقرير «دراسة ونقد» — ${_scState.title || 'بحث'}`;
      const shareText = `${shareTitle} (${_scState.scopeLabel || 'البحث كاملًا'})`;
      if (typeof window.presentSystemShareSheet === 'function') {
        await window.presentSystemShareSheet({ title: shareTitle, text: shareText, files: [pdfFile] });
      } else if (typeof navigator.share === 'function') {
        await navigator.share({ title: shareTitle, text: shareText, files: [pdfFile] });
      } else {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { a.remove(); URL.revokeObjectURL(url); }, 1500);
        _toast('تم تجهيز وتحميل ملف PDF للمشاركة');
      }
    } catch (err) {
      if (!err || err.name !== 'AbortError') {
        _toast('تعذر تجهيز ملف PDF للمشاركة — يرجى المحاولة مرة أخرى.');
      }
    } finally {
      if (triggerBtn) {
        triggerBtn.disabled = false;
        triggerBtn.innerHTML = origHtml || 'مشاركة';
      }
    }
  }

  // ===================== حفظ وعرض وإدارة جدول الدراسات المحفوظة =====================
  async function scSaveCurrentStudy(silent) {
    if (!_scState.critique && !_scState.referee) {
      if (!silent) _toast('أنجز التعقب العلمي أو التحقق والتحكيم قبل الحفظ.');
      return;
    }
    _computeCombinedMetrics();
    try {
      const res = await fetch('/api/study-critiques', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: _scState.id || undefined,
          title: _scState.title || 'دراسة بدون عنوان',
          source_type: _scState.sourceType,
          source_label: _scState.sourceLabel,
          source_meta: _scState.sourceMeta,
          scope_mode: _scState.scopeMode || 'all',
          scope_label: _scState.scopeLabel || 'البحث كاملًا',
          discipline: _scState.discipline,
          words: _scState.words,
          pages: _scState.pages,
          overall_score: _scState.overallScore,
          grade: _scState.grade,
          critique: _scState.critique,
          referee: _scState.referee,
          synthesis: _scState.synthesis,
          created_at: _scState.createdAt || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر الحفظ');
      if (data.item && data.item.id) {
        _scState.id = data.item.id;
        _scState.createdAt = data.item.created_at;
      }
      await _loadSavedStudiesTable();
      if (!silent) _toast('💾 تم حفظ الدراسة في جدول الدراسات المحفوظة');
    } catch (err) {
      if (!silent) _toast(err.message || 'تعذر حفظ الدراسة');
    }
  }

  async function _loadSavedStudiesTable() {
    try {
      const res = await fetch('/api/study-critiques');
      const data = await res.json();
      _scSavedList = Array.isArray(data.items) ? data.items : [];
      _renderSavedStudiesTable();
    } catch (_) {}
  }

  function _renderSavedStudiesTable() {
    const tbody = document.getElementById('scSavedTableBody');
    const countEl = document.getElementById('scSavedCountBadge');
    const q = (document.getElementById('scSavedSearchInput')?.value || '').trim().toLowerCase();
    if (!tbody) return;
    const rows = _scSavedList.filter(it => {
      if (!q) return true;
      return `${it.title || ''} ${it.source_label || ''} ${it.scope_label || ''} ${it.grade || ''}`.toLowerCase().includes(q);
    });
    if (countEl) countEl.textContent = _arNum(_scSavedList.length);
    if (!rows.length) {
      tbody.innerHTML = `<tr><td colspan="9" class="sc-empty-cell">${_scSavedList.length ? 'لا توجد دراسة مطابقة للبحث.' : 'لا توجد دراسات محفوظة بعد. ابدأ بدراسة بحث أو كتاب أعلاه وسيُحفظ هنا تلقائيًا للرجوع إليه.'}</td></tr>`;
      return;
    }
    tbody.innerHTML = rows.map((it, idx) => {
      const critSc = it.critique ? it.critique.scientific_score : null;
      const refItems = (it.referee && Array.isArray(it.referee.actionable_items)) ? it.referee.actionable_items : [];
      const highCnt = refItems.filter(x => String(x.severity || '').includes('عالي')).length;
      const dtFmt = _formatHijriGregorian(it.updated_at || it.created_at || '');
      const ov = Number(it.overall_score || 0);
      const ovCls = ov >= 85 ? 'is-excellent' : (ov >= 70 ? 'is-good' : (ov >= 55 ? 'is-mid' : 'is-weak'));
      const scopeLbl = it.scope_label || 'البحث كاملًا';
      const safeId = _esc(it.id).replace(/'/g, "\\'");
      const trashSvg = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>';
      return `<tr>
        <td>${_arNum(idx + 1)}</td>
        <td>
          <strong>${_esc(it.title || 'بدون عنوان')}</strong>
          <div class="sc-tbl-sub">${_esc(it.source_label || '')}${it.words ? ` · ${_fmtInt(it.words)} كلمة` : ''}</div>
        </td>
        <td><span class="sc-src-tag">${SOURCE_LABELS[it.source_type] || _esc(it.source_type || '')}</span></td>
        <td><span class="sc-scope-pill">${_esc(scopeLbl)}</span></td>
        <td><span class="sc-score-pill ${ovCls}">${_arNum(ov)}/١٠٠ · ${_esc(it.grade || '')}</span></td>
        <td>${critSc != null ? `${_arNum(critSc)}/١٠٠` : '—'}</td>
        <td>${refItems.length ? `<span style="color:${COLOR_RED};font-weight:700;">${_arNum(highCnt)} حرجة</span> / ${_arNum(refItems.length)}` : '—'}</td>
        <td class="sc-date-cell">
          <div class="sc-date-hijri">${_esc(dtFmt.hijri)}</div>
          ${dtFmt.greg ? `<div class="sc-date-greg">${_esc(dtFmt.greg)}</div>` : ''}
        </td>
        <td>
          <div class="sc-row-actions">
            <button type="button" class="btn-flat-secondary sc-mini-btn" onclick="scLoadSavedStudy('${safeId}', false)">عرض</button>
            <button type="button" class="btn-flat-secondary sc-mini-btn" onclick="scExportSavedStudyPdf('${safeId}', this)">PDF</button>
            <button type="button" class="btn-flat-secondary sc-mini-btn sc-share-btn" onclick="scShareSavedStudyPdf('${safeId}', this)" title="مشاركة التقرير بصيغة PDF">مشاركة</button>
            <button type="button" class="btn-flat-secondary sc-mini-btn is-danger sc-trash-btn" onclick="scDeleteSavedStudy('${safeId}')" title="حذف الدراسة" aria-label="حذف الدراسة">${trashSvg}</button>
          </div>
        </td>
      </tr>`;
    }).join('');
  }

  function scFilterSavedTable() {
    _renderSavedStudiesTable();
  }

  function scLoadSavedStudy(studyId, autoPdf, opts) {
    const it = _scSavedList.find(x => String(x.id) === String(studyId));
    if (!it) return;
    const options = opts || {};
    const noScroll = Boolean(options.noScroll || autoPdf);
    _scState = {
      id: it.id,
      title: it.title || '',
      sourceType: it.source_type || 'upload',
      sourceLabel: it.source_label || '',
      sourceMeta: it.source_meta || {},
      scopeMode: it.scope_mode || 'all',
      scopeLabel: it.scope_label || 'البحث كاملًا',
      discipline: it.discipline || 'auto',
      text: '',
      words: it.words || 0,
      pages: it.pages || 0,
      docId: (it.source_meta && it.source_meta.doc_id) || null,
      shamelaBook: null,
      webResults: [],
      critique: it.critique || null,
      referee: it.referee || null,
      synthesis: it.synthesis || null,
      overallScore: it.overall_score || 0,
      grade: it.grade || '',
      createdAt: it.created_at || null,
    };
    const tInp = document.getElementById('scStudyTitleInput');
    if (tInp) tInp.value = _scState.title;
    if (noScroll) {
      _preserveAnchorScroll(options.anchorEl, () => _renderResultDashboard());
    } else {
      _renderResultDashboard();
      scGoToStep(4);
    }
    if (autoPdf) {
      setTimeout(() => scExportPdf(), 550);
    }
  }

  async function scDeleteSavedStudy(studyId) {
    if (!confirm('هل تريد حذف هذه الدراسة من الجدول المحفوظ؟')) return;
    try {
      const res = await fetch(`/api/study-critiques/${encodeURIComponent(studyId)}`, { method: 'DELETE' });
      if (!res.ok) throw new Error('تعذر الحذف');
      if (_scState.id === studyId) _scState.id = null;
      await _loadSavedStudiesTable();
      _toast('🗑️ تم حذف الدراسة من الجدول');
    } catch (err) {
      _toast(err.message || 'تعذر حذف الدراسة');
    }
  }

  function scResetNewStudy() {
    _scState = _freshState();
    _disposeCharts();
    const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
    setVal('scStudyTitleInput', '');
    setVal('scShamelaSearchInput', '');
    setVal('scScopePageInput', '');
    setVal('scScopeFromInput', '');
    setVal('scScopeToInput', '');
    setVal('scScopeVolumeInput', '');
    const rAll = document.querySelector('input[name="scScopeMode"][value="all"]');
    if (rAll) rAll.checked = true;
    scScopeModeChanged();
    setVal('scWebQueryInput', '');
    setVal('scUploadFileInput', '');
    setVal('scDisciplineSelect', 'auto');
    ['scStep1Progress', 'scStep2Status', 'scStep2Preview', 'scStep3Status', 'scShamelaPicked', 'scResultSection'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.style.display = 'none';
    });
    const wr = document.getElementById('scWebResults');
    if (wr) wr.innerHTML = '';
    scSelectSource('shamela');
    _syncSynthesizeBtn();
    _updateStepper();
    scGoToStep(1);
  }

  function initStudyCritiqueTab() {
    scPopulateModelSelects();
    if (!_scInitialized) {
      _scInitialized = true;
      scSelectSource(_scState.sourceType || 'shamela');
      _updateStepper();
    }
    if (typeof loadOpenRouterModelsList === 'function' && !(window.openrouterModelsList || []).length) {
      loadOpenRouterModelsList();
    }
    _loadSavedStudiesTable();
    _refreshModelsInfoBadges();
    if (typeof lucide !== 'undefined' && typeof lucide.createIcons === 'function') {
      try { lucide.createIcons(); } catch (_) {}
    }
  }

  // إعادة رسم الشارتات تلقائيًا عند تبديل النمط اللوني
  if (typeof MutationObserver !== 'undefined') {
    const _scThemeObs = new MutationObserver(() => {
      if (_scCharts.length && (_scState.critique || _scState.referee)) {
        try { _renderResultDashboard(); } catch (_) {}
      }
    });
    _scThemeObs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'data-visual-lab'] });
  }

  // تصدير الواجهة العامة والتوافق مع app.js وproviders.js
  window.initStudyCritiqueTab = initStudyCritiqueTab;
  window.initCompareTab = initStudyCritiqueTab;
  window.refreshCompareModelLists = scPopulateModelSelects;
  window.scToggleModelDropdown = scToggleModelDropdown;
  window.scCloseModelDropdowns = scCloseModelDropdowns;
  window.scFilterModelDropdown = scFilterModelDropdown;
  window.scClearModelSearch = scClearModelSearch;
  window.scHandleModelSearchKey = scHandleModelSearchKey;
  window.scSelectModel = scSelectModel;
  window.scSelectSource = scSelectSource;
  window.scScopeModeChanged = scScopeModeChanged;
  window.scSearchShamela = scSearchShamela;
  window.scPickShamelaBook = scPickShamelaBook;
  window.scExtractShamela = scExtractShamela;
  window.scWebSearchOrFetch = scWebSearchOrFetch;
  window.scWebPickResult = scWebPickResult;
  window.scUploadSelectedFile = scUploadSelectedFile;
  window.scPickExistingDoc = scPickExistingDoc;
  window.scRunStep2Critique = scRunStep2Critique;
  window.scRunStep3Referee = scRunStep3Referee;
  window.scRunStep4Synthesize = scRunStep4Synthesize;
  window.scRunFullPipeline = scRunFullPipeline;
  window.scExportPdf = scExportPdf;
  window.scExportSavedStudyPdf = scExportSavedStudyPdf;
  window.scShareSavedStudyPdf = scShareSavedStudyPdf;
  window.scSaveCurrentStudy = scSaveCurrentStudy;
  window.scLoadSavedStudy = scLoadSavedStudy;
  window.scDeleteSavedStudy = scDeleteSavedStudy;
  window.scResetNewStudy = scResetNewStudy;
  window.scFilterSavedTable = scFilterSavedTable;
  window.scGoToStep = scGoToStep;
})();
