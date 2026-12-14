/**
 * =============================================================================
 * simat.js — نظام «سمات» (Simat) لتطبيق المغني
 * =============================================================================
 * - إدارة السمات المدمجة والمخصصة والمستوردة (صيغة SKILL.md المتوافقة مع Claude/Cursor)
 * - مستورد وباحث مهارات GitHub مع الفاحص الأمني
 * - مختبر المعاينة الفورية وتطبيق السمات على أي نص أو بحث أو إجابة محادثة
 * - عارض HTML التفاعلي المعزول (Artifacts) + تحميل ملف HTML مستقل يعمل بلا إنترنت
 */

const simatState = {
  items: [],
  loaded: false,
  filter: 'all',
  activeChatIds: [],
  editingId: null,
  forkFromId: null,
  editingDerivedFrom: null,
  playgroundSimaId: null,
  applyChatMsgIdx: null,
  githubDraft: null,
};

function _simaEsc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function _simaToast(msg) {
  if (typeof showToast === 'function') showToast(msg);
  else console.log('[Simat]', msg);
}

function _simaCatLabel(cat) {
  return {
    interactive_html: 'إخراج تفاعلي HTML',
    prosody: 'عروض وأدب',
    research: 'بحث وتأصيل',
    study: 'مراجعة وتعليم',
    imported: 'مستوردة من GitHub',
    custom: 'سمة مخصّصة',
  }[cat] || 'سمة';
}

function _simaDefaultModel() {
  try {
    if (typeof defaultModel === 'function') {
      const m = defaultModel('chat');
      if (m) return m;
    }
    const sel = document.getElementById('chatModelSelect');
    if (sel && sel.value) return sel.value;
  } catch (e) {}
  return 'google/gemini-3.8-flash';
}

function _simaApiKey() {
  try {
    if (typeof getActiveApiKey === 'function') return getActiveApiKey() || '';
    if (typeof readProviderKeys === 'function') {
      const p = readProviderKeys() || {};
      return p.openrouter || '';
    }
  } catch (e) {}
  return '';
}

function _simaImageModel() {
  try {
    if (typeof defaultModel === 'function') {
      const im = defaultModel('image');
      if (im) return im;
    }
    const sel = document.getElementById('dmImageSelect');
    if (sel && sel.value) return sel.value;
  } catch (e) {}
  return 'openai/gpt-5.4-image-2';
}

function _simaModeLabel(mode) {
  return {
    interactive_html: 'صفحة HTML تفاعلية',
    pdf: 'ملف PDF طباعي',
    pptx: 'عرض تقديمي PPTX',
    png: 'صورة عالية الدقة PNG',
    prompt_guide: 'توجيه منهجي للنموذج',
  }[String(mode || 'interactive_html').toLowerCase()] || 'صفحة HTML تفاعلية';
}

function _simaModeBadgeHtml(mode) {
  const m = String(mode || 'interactive_html').toLowerCase();
  if (m === 'pdf') return '<span class="sima-badge is-pdf">📄 PDF</span>';
  if (m === 'pptx') return '<span class="sima-badge is-pptx">📊 PPTX</span>';
  if (m === 'png') return '<span class="sima-badge is-png">🖼️ PNG</span>';
  if (m === 'prompt_guide') return '<span class="sima-badge is-guide">توجيه منهجي</span>';
  return '<span class="sima-badge is-html">HTML تفاعلي</span>';
}

function _simaCollectImageModels() {
  const out = [];
  const seen = new Set();
  const add = (id, name) => {
    const clean = String(id || '').trim();
    if (!clean || seen.has(clean)) return;
    seen.add(clean);
    out.push({ id: clean, name: String(name || clean).trim() });
  };
  const defId = _simaImageModel();
  if (defId) add(defId, `${defId} — (نموذج الصور الافتراضي)`);

  // 1) من قائمة إعدادات النماذج الافتراضية dmImageSelect إن كانت معبّأة
  const dmSel = document.getElementById('dmImageSelect');
  if (dmSel && dmSel.options && dmSel.options.length) {
    Array.from(dmSel.options).forEach(o => {
      if (o.value) add(o.value, o.textContent || o.value);
    });
  }

  // 2) من كتالوج OpenRouter المحمّل (كل نموذج يدعم إخراج image)
  const catalog = Array.isArray(window.openrouterModelsList) ? window.openrouterModelsList : [];
  catalog.forEach(m => {
    if (!m || !m.id) return;
    const outs = Array.isArray(m.output_modalities) ? m.output_modalities : [];
    if (outs.includes('image')) {
      add(m.id, m.name || m.id);
    }
  });

  // 3) نماذج صور موثوقة احتياطية قبل اكتمال جلب الكتالوج
  [
    ['openai/gpt-5.4-image-2', 'GPT-5.4 Image 2'],
    ['google/gemini-3-pro-image-preview', 'Gemini 3 Pro Image'],
    ['openai/gpt-image-2.6-sunburst', 'GPT Image'],
    ['meta/muse-image', 'Meta Muse Image'],
    ['black-forest-labs/flux.2-pro', 'FLUX.2 Pro'],
    ['black-forest-labs/flux.2-flex', 'FLUX.2 Flex'],
  ].forEach(([id, label]) => add(id, label));

  return out;
}

let _simaImageCatalogPromise = null;
async function _simaPopulateImageModelSelect(selectId, preferredId = '') {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  const renderOpts = (targetVal) => {
    const models = _simaCollectImageModels();
    sel.innerHTML = models.map(m => `<option value="${_simaEsc(m.id)}">${_simaEsc(m.name)}</option>`).join('');
    const want = String(targetVal || sel.value || _simaImageModel() || '').trim();
    if (want && models.some(m => m.id === want)) {
      sel.value = want;
    } else if (want) {
      const opt = document.createElement('option');
      opt.value = want;
      opt.textContent = want;
      sel.insertBefore(opt, sel.firstChild);
      sel.value = want;
    }
  };
  renderOpts(preferredId);

  // جلب كتالوج OpenRouter تلقائيًا إن لم يكن محمّلًا بعد لعرض جميع نماذج توليد الصور المتاحة
  if (!Array.isArray(window.openrouterModelsList) || !window.openrouterModelsList.length) {
    if (!_simaImageCatalogPromise) {
      _simaImageCatalogPromise = (async () => {
        try {
          if (typeof ensureDefaultModelCatalog === 'function') {
            await ensureDefaultModelCatalog();
            return;
          }
          const key = _simaApiKey();
          const res = await fetch(`/api/openrouter/models${key ? '?api_key=' + encodeURIComponent(key) : ''}`);
          if (res.ok) {
            const data = await res.json();
            if (Array.isArray(data.models) && data.models.length) {
              window.openrouterModelsList = data.models;
            }
          }
        } catch (e) {}
      })().finally(() => { _simaImageCatalogPromise = null; });
    }
    await _simaImageCatalogPromise;
    renderOpts(preferredId || sel.value);
  }
}

const _simaBgState = {
  arch: { mode: 'none', uploadedUrl: '', uploadedName: '' },
  ed: { mode: 'none', uploadedUrl: '', uploadedName: '' },
};

function _simaBgEls(scope) {
  const p = scope === 'ed' ? 'simaEdBg' : 'simaArchBg';
  return {
    pillNone: document.getElementById(`${p}PillNone`),
    pillUpload: document.getElementById(`${p}PillUpload`),
    pillAi: document.getElementById(`${p}PillAi`),
    uploadPanel: document.getElementById(`${p}UploadPanel`),
    aiPanel: document.getElementById(`${p}AiPanel`),
    fileInput: document.getElementById(`${p}FileInput`),
    previewWrap: document.getElementById(`${p}PreviewWrap`),
    thumb: document.getElementById(`${p}Thumb`),
    fileName: document.getElementById(`${p}FileName`),
    status: document.getElementById(`${p}UploadStatus`),
    imageModelSelect: document.getElementById(`${p}ImageModelSelect`),
    aspectSelect: document.getElementById(`${p}AspectSelect`),
    promptInput: document.getElementById(`${p}PromptInput`),
  };
}

function setSimaBgMode(scope, mode, opts = {}) {
  const sc = scope === 'ed' ? 'ed' : 'arch';
  const m = ['none', 'upload', 'ai'].includes(mode) ? mode : 'none';
  _simaBgState[sc].mode = m;
  const els = _simaBgEls(sc);
  if (els.pillNone) els.pillNone.classList.toggle('is-active', m === 'none');
  if (els.pillUpload) els.pillUpload.classList.toggle('is-active', m === 'upload');
  if (els.pillAi) els.pillAi.classList.toggle('is-active', m === 'ai');
  if (els.uploadPanel) els.uploadPanel.hidden = m !== 'upload';
  if (els.aiPanel) els.aiPanel.hidden = m !== 'ai';
  if (m === 'ai' && els.imageModelSelect) {
    _simaPopulateImageModelSelect(els.imageModelSelect.id, opts.imageModel || els.imageModelSelect.value || '');
  }
}
window.setSimaBgMode = setSimaBgMode;

function _applySimaBgToScope(scope, src = {}) {
  const sc = scope === 'ed' ? 'ed' : 'arch';
  const mode = ['none', 'upload', 'ai'].includes(src.background_mode) ? src.background_mode : 'none';
  const url = String(src.background_image_url || '').trim();
  const els = _simaBgEls(sc);
  _simaBgState[sc].uploadedUrl = mode === 'upload' ? url : '';
  _simaBgState[sc].uploadedName = url ? (url.split('/').pop() || 'صورة خلفية') : '';
  if (els.previewWrap && els.thumb) {
    if (_simaBgState[sc].uploadedUrl) {
      els.thumb.src = _simaBgState[sc].uploadedUrl;
      if (els.fileName) els.fileName.textContent = _simaBgState[sc].uploadedName;
      els.previewWrap.hidden = false;
    } else {
      els.thumb.removeAttribute('src');
      if (els.fileName) els.fileName.textContent = '';
      els.previewWrap.hidden = true;
    }
  }
  if (els.status) els.status.textContent = '';
  if (els.aspectSelect) els.aspectSelect.value = src.background_aspect || 'auto';
  if (els.promptInput) els.promptInput.value = src.background_image_prompt || '';
  setSimaBgMode(sc, mode, { imageModel: src.background_image_model || '' });
}

function _readSimaBgConfig(scope) {
  const sc = scope === 'ed' ? 'ed' : 'arch';
  const st = _simaBgState[sc];
  const els = _simaBgEls(sc);
  const mode = st.mode || 'none';
  if (mode === 'upload') {
    return {
      background_mode: st.uploadedUrl ? 'upload' : 'none',
      background_image_url: st.uploadedUrl || '',
      background_image_model: '',
      background_image_prompt: '',
      background_aspect: 'auto',
    };
  }
  if (mode === 'ai') {
    return {
      background_mode: 'ai',
      background_image_url: '',
      background_image_model: (els.imageModelSelect?.value || _simaImageModel() || '').trim(),
      background_image_prompt: (els.promptInput?.value || '').trim(),
      background_aspect: (els.aspectSelect?.value || 'auto').trim(),
    };
  }
  return {
    background_mode: 'none',
    background_image_url: '',
    background_image_model: '',
    background_image_prompt: '',
    background_aspect: 'auto',
  };
}

async function handleSimaBgFileUpload(event, scope) {
  const sc = scope === 'ed' ? 'ed' : 'arch';
  const file = event?.target?.files?.[0];
  if (!file) return;
  const els = _simaBgEls(sc);
  if (els.status) els.status.textContent = '⏳ جارٍ رفع صورة الخلفية...';
  try {
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch('/api/simat/upload-bg', { method: 'POST', body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر رفع الصورة');
    _simaBgState[sc].uploadedUrl = data.file_url || '';
    _simaBgState[sc].uploadedName = data.filename || file.name;
    if (els.thumb) els.thumb.src = _simaBgState[sc].uploadedUrl;
    if (els.fileName) els.fileName.textContent = _simaBgState[sc].uploadedName;
    if (els.previewWrap) els.previewWrap.hidden = false;
    if (els.status) els.status.textContent = '✅ جاهزة للتطبيق كخلفية للسمة';
    setSimaBgMode(sc, 'upload');
  } catch (err) {
    if (els.status) els.status.textContent = '❌ ' + err.message;
    _simaToast('تعذر رفع صورة الخلفية: ' + err.message);
  } finally {
    if (event?.target) event.target.value = '';
  }
}
window.handleSimaBgFileUpload = handleSimaBgFileUpload;

function clearSimaBgUpload(scope) {
  const sc = scope === 'ed' ? 'ed' : 'arch';
  const els = _simaBgEls(sc);
  _simaBgState[sc].uploadedUrl = '';
  _simaBgState[sc].uploadedName = '';
  if (els.thumb) els.thumb.removeAttribute('src');
  if (els.fileName) els.fileName.textContent = '';
  if (els.previewWrap) els.previewWrap.hidden = true;
  if (els.status) els.status.textContent = '';
}
window.clearSimaBgUpload = clearSimaBgUpload;

function _simaPopulateModelSelect(selectId) {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  const prev = sel.value || _simaDefaultModel();
  const seen = new Set();
  const opts = [];
  const addOpt = (id, label) => {
    const cleanId = String(id || '').trim();
    if (!cleanId || seen.has(cleanId)) return;
    seen.add(cleanId);
    opts.push({ id: cleanId, label: String(label || cleanId).trim() });
  };
  const chatSel = document.getElementById('chatModelSelect');
  if (chatSel && chatSel.options && chatSel.options.length) {
    Array.from(chatSel.options).forEach(o => {
      if (o.value) addOpt(o.value, o.textContent || o.value);
    });
  }
  if (!opts.length) {
    addOpt('google/gemini-3.8-flash', 'Gemini 3.8 Flash (سريع ومتوازن)');
    addOpt('google/gemini-2.5-flash', 'Gemini 2.5 Flash');
    addOpt('anthropic/claude-sonnet-4.5', 'Claude Sonnet 4.5');
    addOpt('openai/gpt-4.1', 'GPT-4.1');
  }
  sel.innerHTML = opts.map(o => `<option value="${_simaEsc(o.id)}">${_simaEsc(o.label)}</option>`).join('');
  if (seen.has(prev)) sel.value = prev;
  else if (seen.has(_simaDefaultModel())) sel.value = _simaDefaultModel();
}

// =============================================================================
// 1) تهيئة تبويب «✨ سمات» وتحميل القائمة
// =============================================================================
async function initSimatTab() {
  await loadSimatList();
}
window.initSimatTab = initSimatTab;

async function loadSimatList(force = false) {
  if (simatState.loaded && !force && simatState.items.length) {
    renderSimatGrid();
    renderChatSimatPicker();
    return simatState.items;
  }
  const grid = document.getElementById('simatCardsGrid');
  if (grid && !simatState.items.length) {
    grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:38px;color:var(--text-muted);">جارٍ تحميل سمات المغني...</div>';
  }
  try {
    const res = await fetch('/api/simat', { cache: 'no-store' });
    const data = await res.json();
    simatState.items = Array.isArray(data.simat) ? data.simat : [];
    simatState.loaded = true;
    renderSimatGrid();
    renderChatSimatPicker();
  } catch (err) {
    console.error('[Simat] load error:', err);
    if (grid) grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;padding:32px;color:#b91c1c;">تعذر تحميل السمات: ${_simaEsc(err.message)}</div>`;
  }
  return simatState.items;
}
window.loadSimatList = loadSimatList;

function filterSimat(cat, btn) {
  simatState.filter = cat || 'all';
  document.querySelectorAll('#simatFilterBar .simat-filter-pill').forEach(el => {
    el.classList.toggle('active', el === btn || el.dataset.cat === simatState.filter);
  });
  renderSimatGrid();
}
window.filterSimat = filterSimat;

function _simaPublishRights(s) {
  if (s && s.publish_rights && typeof s.publish_rights === 'object') {
    return s.publish_rights;
  }
  const item = s || {};
  if (item.builtin) {
    return {
      can_publish: false,
      status: 'builtin_original',
      requires_attribution: false,
      share_source_url: '',
      attribution: null,
      reason: 'هذه سمة أساسية مدمجة في تطبيق المغني ولا تُرفع كما هي؛ يمكنك الضغط على «تطوير نسخة» وتعديلها ثم نشرها مع إسناد آلي للأصل.',
    };
  }
  if (item.derived_from && typeof item.derived_from === 'object') {
    return {
      can_publish: true,
      status: 'user_derived',
      requires_attribution: true,
      share_source_url: item.derived_from.original_source_url || '',
      attribution: item.derived_from,
      reason: '',
    };
  }
  const cat = String(item.category || '').toLowerCase();
  const src = String(item.source_url || '').trim();
  if (cat === 'imported' || src) {
    return {
      can_publish: false,
      status: 'imported_original',
      requires_attribution: false,
      share_source_url: src,
      attribution: null,
      reason: 'حفظًا لحقوق المؤلف الأصلي، لا يمكن إعادة رفع سمة مستوردة كما هي؛ يمكنك مشاركة رابط المصدر الأصلي أو تطوير نسخة مشتقّة منها بإسناد آلي.',
    };
  }
  return {
    can_publish: true,
    status: 'user_original',
    requires_attribution: false,
    share_source_url: '',
    attribution: null,
    reason: '',
  };
}
window._simaPublishRights = _simaPublishRights;

async function shareSimaOriginalSource(id) {
  const s = simatState.items.find(x => x.id === id);
  const url = (s?.source_url || s?.publish_rights?.share_source_url || '').trim();
  if (!url) {
    _simaToast('لا يوجد رابط مصدر خارجي محفوظ لهذه السمة');
    return;
  }
  try {
    await navigator.clipboard.writeText(url);
    _simaToast('🔗 تم نسخ رابط المصدر الأصلي للمشاركة وحفظ حق المؤلف!');
  } catch (e) {
    window.open(url, '_blank', 'noopener,noreferrer');
  }
}
window.shareSimaOriginalSource = shareSimaOriginalSource;

function forkSimaForDevelopment(id) {
  const s = simatState.items.find(x => x.id === id);
  if (!s) return;
  const baseDerived = (s.derived_from && typeof s.derived_from === 'object')
    ? s.derived_from
    : {
        original_name: s.name || s.id,
        original_author: s.author || (s.builtin ? 'المغني' : 'المؤلف الأصلي'),
        original_source_url: s.source_url || '',
        origin_kind: s.builtin ? 'builtin' : (s.source_url || String(s.category || '').toLowerCase() === 'imported' ? 'imported' : 'custom'),
        origin_id: s.id,
      };
  const prefill = {
    ...s,
    id: undefined,
    slug: undefined,
    builtin: false,
    category: (String(s.category || '').toLowerCase() === 'imported') ? 'custom' : (s.category || 'custom'),
    name: `${s.name || 'سمة'} (نسخة مطوَّرة)`,
    source_url: '',
    derived_from: baseDerived,
    fork_from_id: s.id,
  };
  openSimaEditorModal(null, prefill);
  _simaToast('🔀 تم فتح نسخة مطوَّرة للتعديل — عدّل التعليمات أو القالب واحفظها ليُتاح نشرها بإسناد آلي للأصل');
}
window.forkSimaForDevelopment = forkSimaForDevelopment;

function _renderSimaCardGithubActions(s) {
  const r = _simaPublishRights(s);
  const sid = _simaEsc(s.id);
  if (r.can_publish) {
    const title = r.requires_attribution
      ? 'رفع نسختك المطوَّرة إلى GitHub (مع إسناد آلي إلزامي للمؤلف الأصلي)'
      : 'رفع السمة إلى حسابك في GitHub (عام أو خاص)';
    return `<button type="button" class="btn-secondary-action sima-btn-sm" onclick="publishSimaToGithub('${sid}')" title="${_simaEsc(title)}"><svg class="gh-logo-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="#alm-github-mark"></use></svg> GitHub</button>`;
  }
  if (r.status === 'imported_original') {
    const shareBtn = r.share_source_url
      ? `<button type="button" class="btn-secondary-action sima-btn-sm" onclick="shareSimaOriginalSource('${sid}')" title="مشاركة ونسخ رابط المصدر الأصلي حفظًا لحق مؤلفها">🔗 رابط الأصل</button>`
      : '';
    return `${shareBtn}<button type="button" class="btn-secondary-action sima-btn-sm" onclick="forkSimaForDevelopment('${sid}')" title="إنشاء نسخة مشتقّة للتطوير والتعديل ثم نشرها بإسناد آلي للمؤلف الأصلي">🔀 تطوير نسخة</button>`;
  }
  if (r.status === 'builtin_original') {
    return `<button type="button" class="btn-secondary-action sima-btn-sm" onclick="forkSimaForDevelopment('${sid}')" title="السمات المدمجة لا تُرفع كما هي — أنشئ نسخة مطوَّرة وعدّلها لنشرها بإسناد آلي">🔀 تطوير نسخة</button>`;
  }
  if (r.status === 'derived_unmodified') {
    return `<button type="button" class="btn-secondary-action sima-btn-sm" onclick="openSimaEditorModal('${sid}')" title="${_simaEsc(r.reason)}" style="opacity:0.78;">⚖️ عدّل للنشر</button>`;
  }
  return '';
}

function renderSimatGrid() {
  const grid = document.getElementById('simatCardsGrid');
  if (!grid) return;
  const searchVal = (document.getElementById('simatSearchBox')?.value || '').trim().toLowerCase();
  const filtered = simatState.items.filter(s => {
    if (simatState.filter !== 'all') {
      if (simatState.filter === 'custom') {
        if (s.builtin && s.category !== 'imported' && s.category !== 'custom') return false;
      } else if (s.category !== simatState.filter) {
        return false;
      }
    }
    if (searchVal) {
      const hay = `${s.name} ${s.description} ${(s.tags || []).join(' ')} ${s.slug}`.toLowerCase();
      if (!hay.includes(searchVal)) return false;
    }
    return true;
  });

  const countEl = document.getElementById('simatTotalCount');
  if (countEl) {
    const enabledN = simatState.items.filter(x => x.enabled !== false).length;
    countEl.textContent = `${simatState.items.length} سمة (${enabledN} مفعّلة)`;
  }

  if (!filtered.length) {
    grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;padding:42px;color:var(--text-muted);background:var(--bg-card);border:1px dashed var(--border-subtle);border-radius:14px;">لا توجد سمات مطابقة للفلتر الحالي. يمكنك إنشاء سمة جديدة أو استيراد مهارة جاهزة من GitHub.</div>`;
    return;
  }

  grid.innerHTML = filtered.map(s => {
    const isEnabled = s.enabled !== false;
    const tagsHtml = (s.tags || []).slice(0, 4).map(t => `<span class="sima-tag">#${_simaEsc(t)}</span>`).join('');
    const modeBadge = _simaModeBadgeHtml(s.output_mode);
    const rights = _simaPublishRights(s);
    const originPill = s.builtin
      ? '<span class="sima-builtin-pill">أساسية</span>'
      : (rights.status === 'imported_original'
          ? '<span class="sima-imported-pill" title="سمة مستوردة محفوظة الحقوق للمؤلف الأصلي">📥 مستوردة</span>'
          : (s.derived_from
              ? `<span class="sima-derived-pill" title="نسخة مطوَّرة عن: ${_simaEsc(s.derived_from.original_name || '')} (${_simaEsc(s.derived_from.original_author || '')})">🔀 مطوَّرة</span>`
              : '<span class="sima-custom-pill">من إنشائك</span>'));
    return `
      <div class="sima-card ${isEnabled ? '' : 'is-disabled'}" data-sima-id="${_simaEsc(s.id)}">
        <div class="sima-card-head">
          <div class="sima-card-title-wrap">
            <span class="sima-card-icon">${_simaEsc(s.icon || '✨')}</span>
            <div>
              <h3 class="sima-card-title">${_simaEsc(s.name)}</h3>
              <div class="sima-card-meta">
                ${modeBadge}
                <span class="sima-cat-pill">${_simaEsc(_simaCatLabel(s.category))}</span>
                ${originPill}
              </div>
            </div>
          </div>
          <label class="sima-switch" title="${isEnabled ? 'السمة مفعّلة' : 'السمة معطّلة'}">
            <input type="checkbox" ${isEnabled ? 'checked' : ''} onchange="toggleSimaEnabled('${_simaEsc(s.id)}', this.checked)">
            <span class="sima-switch-slider"></span>
          </label>
        </div>
        <p class="sima-card-desc">${_simaEsc(s.description || '')}</p>
        ${tagsHtml ? `<div class="sima-tags-row">${tagsHtml}</div>` : ''}
        <div class="sima-card-actions">
          <button type="button" class="btn-secondary-action sima-btn-sm" onclick="previewSimaDemo('${_simaEsc(s.id)}')" title="معاينة فورية للقالب التفاعلي بلا كلفة">👁️ معاينة فورية</button>
          <button type="button" class="btn-primary-gradient sima-btn-sm" onclick="openSimaPlayground('${_simaEsc(s.id)}')" title="تجربة تطبيق السمة بالذكاء الاصطناعي على نص تختاره">▶ تجربة على نصي</button>
          <button type="button" class="btn-secondary-action sima-btn-sm" onclick="openSimaEditorModal('${_simaEsc(s.id)}')" title="تعديل تعليمات SKILL.md والقالب">✏️ تعديل</button>
          <button type="button" class="btn-secondary-action sima-btn-sm" onclick="exportSimaSkillMd('${_simaEsc(s.id)}')" title="تصدير بصيغة SKILL.md المعيارية">📤 SKILL.md</button>
          ${_renderSimaCardGithubActions(s)}
          <button type="button" class="btn-secondary-action sima-btn-sm ${s.builtin ? '' : 'is-danger'}" onclick="deleteOrResetSima('${_simaEsc(s.id)}', ${!!s.builtin})" title="${s.builtin ? 'استعادة السمة الأصلية' : 'حذف السمة'}">${s.builtin ? '↺ استعادة' : '🗑️'}</button>
        </div>
      </div>
    `;
  }).join('');
}

async function toggleSimaEnabled(id, enabled) {
  try {
    await fetch(`/api/simat/${encodeURIComponent(id)}/toggle`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: !!enabled }),
    });
    const item = simatState.items.find(x => x.id === id);
    if (item) item.enabled = !!enabled;
    if (!enabled) simatState.activeChatIds = simatState.activeChatIds.filter(x => x !== id);
    renderSimatGrid();
    renderChatSimatPicker();
  } catch (e) {
    _simaToast('تعذر تغيير حالة السمة');
  }
}
window.toggleSimaEnabled = toggleSimaEnabled;

async function deleteOrResetSima(id, isBuiltin) {
  const msg = isBuiltin ? 'هل تريد استعادة هذه السمة الأساسية إلى إعداداتها الأصلية؟' : 'هل تريد حذف هذه السمة نهائيًا؟';
  if (!confirm(msg)) return;
  try {
    await fetch(`/api/simat/${encodeURIComponent(id)}`, { method: 'DELETE' });
    simatState.activeChatIds = simatState.activeChatIds.filter(x => x !== id);
    await loadSimatList(true);
    _simaToast(isBuiltin ? 'تمت استعادة السمة الأساسية ✅' : 'تم حذف السمة ✅');
  } catch (e) {
    _simaToast('تعذر تنفيذ العملية');
  }
}
window.deleteOrResetSima = deleteOrResetSima;

async function exportSimaSkillMd(id) {
  try {
    const res = await fetch(`/api/simat/${encodeURIComponent(id)}/export`);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر التصدير');
    const blob = new Blob([data.skill_md || ''], { type: 'text/markdown;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = data.filename || `${id}.SKILL.md`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    _simaToast('تم تصدير ملف SKILL.md المعياري 📤');
  } catch (e) {
    _simaToast('تعذر التصدير: ' + e.message);
  }
}
window.exportSimaSkillMd = exportSimaSkillMd;

function _simaToggleModal(id, show) {
  const modal = document.getElementById(id);
  if (!modal) return null;
  if (show && modal.parentElement !== document.body) document.body.appendChild(modal);
  modal.hidden = !show;
  modal.classList.toggle('open', !!show);
  return modal;
}

// =============================================================================
// 2) نافذة إنشاء / تعديل سمة + المساعد الذكي + مهندس السمات 🧠 + استيراد SKILL.md
// =============================================================================
function _readSimaEditorDraft() {
  const bg = _readSimaBgConfig('ed');
  const existing = simatState.editingId ? simatState.items.find(x => x.id === simatState.editingId) : null;
  const draft = {
    id: simatState.editingId || undefined,
    name: document.getElementById('simaEdName')?.value.trim() || '',
    icon: document.getElementById('simaEdIcon')?.value.trim() || '✨',
    category: document.getElementById('simaEdCategory')?.value || 'interactive_html',
    output_mode: document.getElementById('simaEdMode')?.value || 'interactive_html',
    description: document.getElementById('simaEdDesc')?.value.trim() || '',
    tags: document.getElementById('simaEdTags')?.value.trim() || '',
    instructions: document.getElementById('simaEdInstructions')?.value.trim() || '',
    template_html: document.getElementById('simaEdTemplate')?.value.trim() || '',
    demo_sample: document.getElementById('simaEdDemoSample')?.value.trim() || '',
    source_url: document.getElementById('simaEdSourceUrl')?.value.trim() || '',
    background_mode: bg.background_mode,
    background_image_url: bg.background_image_url,
    background_image_model: bg.background_image_model,
    background_image_prompt: bg.background_image_prompt,
    background_aspect: bg.background_aspect,
    enabled: true,
  };
  if (existing?.builtin) draft.builtin = true;
  if (simatState.forkFromId) draft.fork_from_id = simatState.forkFromId;
  if (simatState.editingDerivedFrom) draft.derived_from = simatState.editingDerivedFrom;
  return draft;
}

function _fillSimaEditorFields(s = {}) {
  document.getElementById('simaEdName').value = s.name || '';
  document.getElementById('simaEdIcon').value = s.icon || '✨';
  document.getElementById('simaEdCategory').value = s.category || 'interactive_html';
  document.getElementById('simaEdMode').value = s.output_mode || 'interactive_html';
  document.getElementById('simaEdDesc').value = s.description || '';
  document.getElementById('simaEdTags').value = Array.isArray(s.tags) ? s.tags.join('، ') : (s.tags || '');
  document.getElementById('simaEdInstructions').value = s.instructions || '';
  document.getElementById('simaEdTemplate').value = s.template_html || '';
  const demoEl = document.getElementById('simaEdDemoSample');
  if (demoEl) demoEl.value = s.demo_sample || '';
  document.getElementById('simaEdSourceUrl').value = s.source_url || '';
  _applySimaBgToScope('ed', s);
}

function openSimaEditorModal(simaId = null, prefill = null) {
  const modal = _simaToggleModal('simaEditorModal', true);
  if (!modal) return;
  simatState.editingId = simaId;
  const s = prefill || (simaId ? simatState.items.find(x => x.id === simaId) : null) || {};
  simatState.forkFromId = prefill?.fork_from_id || null;
  simatState.editingDerivedFrom = (s.derived_from && typeof s.derived_from === 'object') ? s.derived_from : null;
  document.getElementById('simaEditorTitle').textContent = simaId
    ? `✏️ تعديل السمة: ${s.name || ''}`
    : (simatState.forkFromId ? `🔀 تطوير نسخة مشتقّة: ${s.derived_from?.original_name || ''}` : '✨ إنشاء سمة جديدة (SKILL.md)');
  _fillSimaEditorFields(s);

  const rightsBanner = document.getElementById('simaEdRightsBanner');
  const ghBtn = document.getElementById('simaEdGithubBtn');
  const rights = _simaPublishRights(s);
  if (rightsBanner) {
    if (simatState.editingDerivedFrom) {
      const d = simatState.editingDerivedFrom;
      rightsBanner.hidden = false;
      rightsBanner.innerHTML = `⚖️ <strong>نسخة مطوَّرة محفوظة الإسناد:</strong> مبنية على «${_simaEsc(d.original_name || '')}» للمؤلف <strong>${_simaEsc(d.original_author || '')}</strong>${d.original_source_url ? ` (<a href="${_simaEsc(d.original_source_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--accent-clay);text-decoration:underline;">رابط الأصل ↗</a>)` : ''}. عند الرفع إلى GitHub سيُدرج الإسناد آليًا في <code>SKILL.md</code> و<code>README.md</code> و<code>sima.json</code>.`;
    } else if (!rights.can_publish && (simaId || s.source_url || s.builtin)) {
      rightsBanner.hidden = false;
      rightsBanner.innerHTML = `⚖️ <strong>حفظ حقوق المؤلف:</strong> ${_simaEsc(rights.reason)}`;
    } else {
      rightsBanner.hidden = true;
      rightsBanner.innerHTML = '';
    }
  }
  if (ghBtn) {
    const blockedOriginal = !rights.can_publish && !simatState.forkFromId && (!!simaId || !!s.source_url || !!s.builtin);
    ghBtn.disabled = blockedOriginal;
    ghBtn.style.opacity = blockedOriginal ? '0.5' : '1';
    ghBtn.title = blockedOriginal
      ? rights.reason
      : (simatState.editingDerivedFrom ? 'رفع النسخة المطوَّرة إلى GitHub مع إسناد آلي للأصل' : 'رفع هذه السمة إلى مستودعك في GitHub (عام أو خاص)');
  }
  _simaPopulateModelSelect('simaEdAiModelSelect');
  const promptEl = document.getElementById('simaEdAiPrompt');
  if (promptEl) promptEl.value = '';
  const stEl = document.getElementById('simaEdAiStatus');
  if (stEl) {
    const compat = prefill && prefill.compatibility;
    if (compat && compat.level === 'partial') {
      const reasons = (compat.reasons || []).map(r => _simaEsc(r)).join(' • ');
      stEl.innerHTML = `<span style="color:#b45309;font-weight:700;">${_simaEsc(compat.label)}${reasons ? ' — ' + reasons : ''}. (يمكنك الطلب من الشريط أعلاه «كيّف هذه المهارة لتعمل كبطاقة HTML تفاعلية في المغني»!)</span>`;
    } else if (compat && compat.level === 'full') {
      stEl.innerHTML = `<span style="color:#0f6e56;font-weight:700;">${_simaEsc(compat.label)}${prefill.translated ? ' · 🌐 مترجمة للعربية' : ''}</span>`;
    } else {
      stEl.textContent = '';
    }
  }
}
window.openSimaEditorModal = openSimaEditorModal;

function closeSimaEditorModal() {
  _simaToggleModal('simaEditorModal', false);
}
window.closeSimaEditorModal = closeSimaEditorModal;

async function generateSimaFieldsWithAi() {
  const promptEl = document.getElementById('simaEdAiPrompt');
  const statusEl = document.getElementById('simaEdAiStatus');
  const btn = document.getElementById('simaEdAiBtn');
  const prompt = (promptEl?.value || '').trim();
  if (!prompt) {
    _simaToast('اكتب وصفًا مختصرًا للسمة أو التعديل الذي تريده أولًا');
    promptEl?.focus();
    return;
  }
  const model = document.getElementById('simaEdAiModelSelect')?.value || _simaDefaultModel();
  const currentDraft = _readSimaEditorDraft();
  if (btn) btn.disabled = true;
  if (statusEl) statusEl.innerHTML = '<span style="color:var(--accent-clay);">⏳ جارٍ صياغة تعليمات SKILL.md والقالب وعينة المعاينة بالذكاء الاصطناعي...</span>';
  try {
    const res = await fetch('/api/simat/architect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        prompt,
        current_draft: (currentDraft.name || currentDraft.instructions) ? currentDraft : null,
        mode_hint: currentDraft.output_mode || '',
        background: _readSimaBgConfig('ed'),
        model,
        image_model: _readSimaBgConfig('ed').background_image_model || _simaImageModel(),
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر التوليد');
    if (data.draft) _fillSimaEditorFields(data.draft);
    const safe = data.safety?.safe !== false;
    if (statusEl) {
      statusEl.innerHTML = safe
        ? `<span style="color:#0f6e56;font-weight:700;">✅ اكتمل التوليد في ${data.seconds || 0} ث — ${_simaEsc(data.reply || 'يمكنك المعاينة قبل الحفظ أو تعديل أي حقل.')}</span>`
        : `<span style="color:#b91c1c;font-weight:700;">⚠️ تنبيه الفاحص الأمني: ${_simaEsc((data.safety?.blocked_reasons || []).join('؛ '))}</span>`;
    }
    _simaToast('تم تعبئة حقول السمة بالذكاء الاصطناعي ✨');
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span style="color:#b91c1c;">❌ ${_simaEsc(err.message)}</span>`;
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.generateSimaFieldsWithAi = generateSimaFieldsWithAi;

async function previewSimaEditorDraft() {
  const draft = _readSimaEditorDraft();
  if (!draft.name && !draft.instructions && !draft.demo_sample) {
    _simaToast('أدخل اسمًا أو تعليمات أو استخدم المساعد الذكي أولًا');
    return;
  }
  const stEl = document.getElementById('simaEdAiStatus');
  const model = document.getElementById('simaEdAiModelSelect')?.value || _simaDefaultModel();
  try {
    if (stEl) stEl.innerHTML = '<span style="color:var(--accent-clay);">⏳ جارٍ تطبيق السمة فعليًا على نص تجريبي لعرض معاينة حيّة للسمة نفسها...</span>';
    _simaToast('جارٍ تجهيز معاينة حيّة للسمة نفسها...');
    const res = await fetch('/api/simat/preview-draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ draft, model, image_model: draft.background_image_model || _simaImageModel(), api_key: _simaApiKey() }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذرت المعاينة');
    if (stEl) stEl.innerHTML = '<span style="color:#0f6e56;font-weight:700;">✅ اكتملت المعاينة الحية للسمة.</span>';
    openSimaArtifactViewer(data.html_url, draft.name || 'معاينة مسودة سمة', data.artifact_url || '', data.artifact_format || '');
  } catch (err) {
    if (stEl) stEl.innerHTML = `<span style="color:#b91c1c;">❌ ${_simaEsc(err.message)}</span>`;
    _simaToast('خطأ في المعاينة: ' + err.message);
  }
}
window.previewSimaEditorDraft = previewSimaEditorDraft;

async function saveSimaFromEditor() {
  const payload = _readSimaEditorDraft();
  if (!payload.name || !payload.instructions) {
    _simaToast('يرجى إدخال اسم السمة وتعليماتها المنهجية');
    return;
  }
  try {
    const res = await fetch('/api/simat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر الحفظ');
    closeSimaEditorModal();
    await loadSimatList(true);
    _simaToast(`تم حفظ السمة «${payload.name}» بنجاح ✨`);
  } catch (err) {
    _simaToast('خطأ: ' + err.message);
  }
}
window.saveSimaFromEditor = saveSimaFromEditor;

// نافذة «مهندس السمات 🧠» الحواري
const simaArchitectState = {
  history: [],
  draft: null,
  previewUrl: '',
  artifactUrl: '',
  artifactFormat: '',
  safety: null,
  busy: false,
};

function _simaArchitectWelcome() {
  return 'أهلًا بك في «مهندس السمات 🧠»! صف لي السمة التي تريدها بكلام عربي عادي (أو اختر نمط الإخراج المفضّل وخيار صورة الخلفية أعلاه)، وسأصوغ لك تعليمات SKILL.md المنهجية والقالب وعينة المعاينة الحية تلقائيًا، ثم نعدّلها سويًا حتى ترضيك تمامًا.';
}

function openSimaArchitectModal() {
  const modal = _simaToggleModal('simaArchitectModal', true);
  if (!modal) return;
  _simaPopulateModelSelect('simaArchitectModelSelect');
  if (_simaBgState.arch.mode === 'ai') {
    _simaPopulateImageModelSelect('simaArchBgImageModelSelect');
  }
  if (!simaArchitectState.history.length) {
    simaArchitectState.history.push({ role: 'assistant', content: _simaArchitectWelcome() });
  }
  renderSimaArchitectChat();
  renderSimaArchitectDraft();
}
window.openSimaArchitectModal = openSimaArchitectModal;

function closeSimaArchitectModal() {
  _simaToggleModal('simaArchitectModal', false);
}
window.closeSimaArchitectModal = closeSimaArchitectModal;

function resetSimaArchitect() {
  simaArchitectState.history = [{ role: 'assistant', content: _simaArchitectWelcome() }];
  simaArchitectState.draft = null;
  simaArchitectState.previewUrl = '';
  simaArchitectState.artifactUrl = '';
  simaArchitectState.artifactFormat = '';
  simaArchitectState.safety = null;
  const inp = document.getElementById('simaArchitectInput');
  if (inp) inp.value = '';
  const modeSel = document.getElementById('simaArchitectModeHint');
  if (modeSel) modeSel.value = '';
  _applySimaBgToScope('arch', { background_mode: 'none' });
  renderSimaArchitectChat();
  renderSimaArchitectDraft();
}
window.resetSimaArchitect = resetSimaArchitect;

function useSimaArchitectSuggestion(promptText) {
  const inp = document.getElementById('simaArchitectInput');
  if (!inp) return;
  inp.value = promptText || '';
  inp.focus();
  sendSimaArchitectMessage();
}
window.useSimaArchitectSuggestion = useSimaArchitectSuggestion;

function renderSimaArchitectChat() {
  const log = document.getElementById('simaArchitectChatLog');
  if (!log) return;
  log.innerHTML = simaArchitectState.history.map(m => {
    const cls = m.role === 'user' ? 'user' : 'assistant';
    const prefix = m.role === 'user' ? '👤 أنت: ' : '🧠 مهندس السمات: ';
    return `<div class="sima-arch-msg ${cls}"><strong>${prefix}</strong>${_simaEsc(m.content || '')}</div>`;
  }).join('');
  log.scrollTop = log.scrollHeight;
}

function renderSimaArchitectDraft() {
  const panel = document.getElementById('simaArchitectDraftPanel');
  const summary = document.getElementById('simaArchitectDraftSummary');
  const skillPre = document.getElementById('simaArchitectSkillPreview');
  const previewWrap = document.getElementById('simaArchitectPreviewWrap');
  const frame = document.getElementById('simaArchitectPreviewFrame');
  const fullBtn = document.getElementById('simaArchitectFullPreviewBtn');
  const artLink = document.getElementById('simaArchitectArtifactDownloadLink');
  const saveBtn = document.getElementById('simaArchitectSaveBtn');
  if (!panel) return;
  const d = simaArchitectState.draft;
  if (!d || !d.name || !d.instructions) {
    panel.hidden = true;
    return;
  }
  panel.hidden = false;
  const safe = simaArchitectState.safety?.safe !== false;
  const modeLabel = _simaModeLabel(d.output_mode);
  const tplBadge = d.template_html ? 'قالب مخصّص' : 'قالب المغني القياسي';
  const bgInfo = d.background_mode === 'upload'
    ? ' · 🖼️ خلفية مرفوعة'
    : (d.background_mode === 'ai' ? ` · 🎨 خلفية AI (${d.background_image_model || _simaImageModel()})` : '');
  if (summary) {
    summary.innerHTML = `
      <div style="font-weight:800;font-size:14.5px;">${_simaEsc(d.icon || '✨')} ${_simaEsc(d.name)}</div>
      <div style="font-size:12px;color:var(--text-muted);margin-top:3px;">
        ${_simaEsc(modeLabel)} · ${_simaEsc(tplBadge)}${_simaEsc(bgInfo)} · ${safe ? '<span style="color:#0f6e56;font-weight:700;">✅ آمنة ومفحوصة</span>' : `<span style="color:#b91c1c;font-weight:700;">⚠️ ${_simaEsc((simaArchitectState.safety?.blocked_reasons || []).join('؛ '))}</span>`}
      </div>
    `;
  }
  if (skillPre) skillPre.textContent = d.instructions || '';
  if (saveBtn) saveBtn.disabled = !safe;
  if (artLink) {
    if (simaArchitectState.artifactUrl && simaArchitectState.artifactFormat && safe) {
      const ext = simaArchitectState.artifactFormat.toLowerCase();
      artLink.href = simaArchitectState.artifactUrl;
      artLink.download = `${String(d.name || 'sima').replace(/[\\/:*?"<>|\s]+/g, '-')}.${ext}`;
      artLink.textContent = `⬇️ تحميل ${ext.toUpperCase()}`;
      artLink.hidden = false;
    } else {
      artLink.hidden = true;
    }
  }
  if (simaArchitectState.previewUrl && safe) {
    if (previewWrap) previewWrap.hidden = false;
    if (frame) frame.src = simaArchitectState.previewUrl;
    if (fullBtn) fullBtn.hidden = false;
  } else {
    if (previewWrap) previewWrap.hidden = true;
    if (fullBtn) fullBtn.hidden = true;
  }
}

async function sendSimaArchitectMessage() {
  if (simaArchitectState.busy) return;
  const inp = document.getElementById('simaArchitectInput');
  const btn = document.getElementById('simaArchitectSendBtn');
  const text = (inp?.value || '').trim();
  if (!text) return;

  const model = document.getElementById('simaArchitectModelSelect')?.value || _simaDefaultModel();
  const modeHint = document.getElementById('simaArchitectModeHint')?.value || '';
  const bgConfig = _readSimaBgConfig('arch');
  const chosenImageModel = bgConfig.background_image_model || _simaImageModel();
  const priorHistory = simaArchitectState.history.slice(-12);

  simaArchitectState.history.push({ role: 'user', content: text });
  simaArchitectState.history.push({ role: 'assistant', content: '⏳ جارٍ تصميم السمة وكتابة تعليمات SKILL.md وتجهيز المعاينة...' });
  if (inp) inp.value = '';
  simaArchitectState.busy = true;
  if (btn) btn.disabled = true;
  renderSimaArchitectChat();

  try {
    const res = await fetch('/api/simat/architect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        prompt: text,
        history: priorHistory,
        current_draft: simaArchitectState.draft,
        mode_hint: modeHint,
        background: bgConfig,
        model,
        image_model: chosenImageModel,
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر توليد السمة');
    const imgs = Array.isArray(data.generated_images) ? data.generated_images : [];
    const imgBadge = imgs.length ? ` · 🎨 وُلّدت صورة تلقائيًا بـ ${imgs[0].model || chosenImageModel}` : '';
    const artBadge = data.artifact_format ? ` · 📎 جُهّز ملف ${String(data.artifact_format).toUpperCase()}` : '';
    simaArchitectState.history[simaArchitectState.history.length - 1] = {
      role: 'assistant',
      content: `${data.reply || 'تم تحديث مسودة السمة بنجاح.'}${data.seconds ? ` (${data.seconds} ث${imgBadge}${artBadge})` : ''}`,
    };
    if (data.draft) simaArchitectState.draft = data.draft;
    simaArchitectState.safety = data.safety || { safe: true, blocked_reasons: [], warnings: [] };
    simaArchitectState.previewUrl = data.preview_url || '';
    simaArchitectState.artifactUrl = data.artifact_url || '';
    simaArchitectState.artifactFormat = data.artifact_format || '';
  } catch (err) {
    simaArchitectState.history[simaArchitectState.history.length - 1] = {
      role: 'assistant',
      content: `❌ ${err.message}`,
    };
  } finally {
    simaArchitectState.busy = false;
    if (btn) btn.disabled = false;
    renderSimaArchitectChat();
    renderSimaArchitectDraft();
  }
}
window.sendSimaArchitectMessage = sendSimaArchitectMessage;

function openArchitectDraftInEditor() {
  if (!simaArchitectState.draft) return;
  closeSimaArchitectModal();
  openSimaEditorModal(null, simaArchitectState.draft);
}
window.openArchitectDraftInEditor = openArchitectDraftInEditor;

function publishArchitectDraftToGithub() {
  if (!simaArchitectState.draft) return;
  if (typeof publishDraftSimaToGithub === 'function') {
    publishDraftSimaToGithub(simaArchitectState.draft);
  }
}
window.publishArchitectDraftToGithub = publishArchitectDraftToGithub;

function publishEditorDraftToGithub() {
  const draft = _readSimaEditorDraft();
  const rights = _simaPublishRights(draft);
  if (!rights.can_publish) {
    _simaToast('⚖️ ' + (rights.reason || 'لا يمكن رفع هذه السمة كما هي حفظًا للحقوق'));
    return;
  }
  if (typeof publishDraftSimaToGithub === 'function') {
    publishDraftSimaToGithub(draft);
  }
}
window.publishEditorDraftToGithub = publishEditorDraftToGithub;

function openArchitectPreviewFullscreen() {
  if (!simaArchitectState.previewUrl) return;
  openSimaArtifactViewer(
    simaArchitectState.previewUrl,
    simaArchitectState.draft?.name || 'معاينة مهندس السمات',
    simaArchitectState.artifactUrl || '',
    simaArchitectState.artifactFormat || ''
  );
}
window.openArchitectPreviewFullscreen = openArchitectPreviewFullscreen;

async function saveSimaFromArchitect() {
  const d = simaArchitectState.draft;
  if (!d || !d.name || !d.instructions) return;
  const btn = document.getElementById('simaArchitectSaveBtn');
  if (btn) btn.disabled = true;
  try {
    const res = await fetch('/api/simat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(d),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر الحفظ');
    closeSimaArchitectModal();
    await loadSimatList(true);
    _simaToast(`تم اعتماد وحفظ السمة «${d.name}» بنجاح ✨`);
  } catch (err) {
    _simaToast('خطأ في الحفظ: ' + err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.saveSimaFromArchitect = saveSimaFromArchitect;

async function handleImportSimaFile(ev) {
  const file = ev?.target?.files?.[0];
  if (!file) return;
  try {
    const text = await file.text();
    if (file.name.toLowerCase().endsWith('.json')) {
      const obj = JSON.parse(text);
      const draft = obj.sima || obj;
      openSimaEditorModal(null, draft);
    } else {
      const res = await fetch('/api/simat/import-skill-md', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ skill_md: text, slug: file.name.replace(/\.md$/i, '') }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر تحليل الملف');
      if (data.safety && !data.safety.safe) {
        _simaToast('⚠️ تنبيه أمني: ' + data.safety.blocked_reasons.join('؛ '));
      }
      openSimaEditorModal(null, data.draft);
    }
  } catch (e) {
    _simaToast('تعذر قراءة الملف: ' + e.message);
  } finally {
    ev.target.value = '';
  }
}
window.handleImportSimaFile = handleImportSimaFile;

// =============================================================================
// 3) مستورد وباحث مهارات GitHub + البحث في الويب عبر Tavily
// =============================================================================
let _simaSearchMode = 'github';
let _simaTavilyLastItems = [];

function _simaTavilyKey() {
  try {
    if (typeof readTavilyKey === 'function') {
      const k = readTavilyKey();
      if (k) return k;
    }
    if (typeof readProviderKeys === 'function') {
      const pk = readProviderKeys() || {};
      if (pk.tavily) return pk.tavily;
    }
  } catch (_) {}
  return '';
}

function _setSimaSearchMode(mode) {
  _simaSearchMode = mode === 'tavily' ? 'tavily' : 'github';
  const tavBtn = document.getElementById('simaTavilySearchBtn');
  const ghBtn = document.getElementById('simaGhSearchBtn');
  if (tavBtn) {
    tavBtn.className = _simaSearchMode === 'tavily' ? 'btn-primary-gradient' : 'btn-secondary-action';
  }
  if (ghBtn) {
    ghBtn.className = _simaSearchMode === 'github' ? 'btn-primary-gradient' : 'btn-secondary-action';
  }
}

function _runActiveSimaWebSearch() {
  if (_simaSearchMode === 'tavily') return searchSimatOnTavily();
  return searchSimatOnGithub();
}
window._runActiveSimaWebSearch = _runActiveSimaWebSearch;

async function openSimatGithubModal(mode = 'github') {
  const modal = _simaToggleModal('simaGithubModal', true);
  if (!modal) return;
  _setSimaSearchMode(mode);
  const statusEl = document.getElementById('simaGithubStatus');
  if (statusEl) statusEl.innerHTML = '';
  const inp = document.getElementById('simaGithubSearchInput');
  if (mode === 'tavily') {
    if (inp) inp.focus();
    await searchSimatOnTavily();
  } else {
    await searchSimatOnGithub();
  }
}
window.openSimatGithubModal = openSimatGithubModal;

function closeSimatGithubModal() {
  _simaToggleModal('simaGithubModal', false);
}
window.closeSimatGithubModal = closeSimatGithubModal;

let _simaGhHistoryStack = [];

function _simaGhGoBack() {
  const box = document.getElementById('simaGithubResultsBox');
  const statusEl = document.getElementById('simaGithubStatus');
  if (box && _simaGhHistoryStack.length) {
    box.innerHTML = _simaGhHistoryStack.pop();
    if (statusEl) statusEl.innerHTML = '';
  } else if (_simaSearchMode === 'tavily') {
    searchSimatOnTavily();
  } else {
    searchSimatOnGithub();
  }
}
window._simaGhGoBack = _simaGhGoBack;

async function searchSimatOnTavily() {
  _setSimaSearchMode('tavily');
  _simaGhHistoryStack = [];
  const q = (document.getElementById('simaGithubSearchInput')?.value || '').trim();
  const box = document.getElementById('simaGithubResultsBox');
  const statusEl = document.getElementById('simaGithubStatus');
  if (statusEl) statusEl.innerHTML = '';
  if (box) box.innerHTML = '<div style="padding:20px;text-align:center;color:var(--text-muted);">🌐 جارٍ البحث في الويب عن السمات ومهارات SKILL.md عبر محرك Tavily وترجمة النتائج إلى العربية...</div>';
  try {
    const res = await fetch('/api/simat/search-tavily', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q, api_key: _simaApiKey(), tavily_key: _simaTavilyKey() }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر البحث عبر Tavily');
    const items = data.results || [];
    _simaTavilyLastItems = items;
    const trBadge = data.translated ? ' <span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(15,110,86,0.12);color:#0f6e56;margin-right:6px;">🌐 مترجمة للعربية</span>' : '';
    let html = `<div class="sima-gh-section-title">🌐 نتائج البحث في الويب عبر Tavily (${items.length})${trBadge}</div>`;
    if (data.answer) {
      html += `<div style="font-size:12.5px;padding:10px 12px;border-radius:10px;background:rgba(184,93,59,0.08);border:1px solid rgba(184,93,59,0.2);margin-bottom:10px;color:var(--text-primary);"><strong>ملخص Tavily:</strong> ${_simaEsc(data.answer)}</div>`;
    }
    if (items.length) {
      html += items.map((r, idx) => `
        <div class="sima-gh-item">
          <div>
            <strong>${_simaEsc(r.name_ar || r.name)}</strong>
            <span style="font-size:11px;padding:1px 7px;border-radius:999px;background:var(--bg-surface);border:1px solid var(--border-subtle);color:var(--text-muted);margin-right:6px;direction:ltr;display:inline-block;">${r.is_github ? '<svg class="gh-logo-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="#alm-github-mark"></use></svg> ' : '🌐 '}${_simaEsc(r.domain || r.repo || '')}</span>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(r.description_ar || r.description || '')}</div>
          </div>
          <div style="display:flex;gap:6px;flex-shrink:0;align-items:center;">
            <a class="btn-secondary-action sima-btn-sm" href="${_simaEsc(r.url)}" target="_blank" rel="noopener" title="فتح الصفحة الأصلية">🔗</a>
            <button type="button" class="btn-primary-gradient sima-btn-sm" onclick="importSimaFromTavilyIndex(${idx})">فحص واستيراد 📥</button>
          </div>
        </div>
      `).join('');
    } else {
      html += '<div style="padding:20px;text-align:center;color:var(--text-muted);">لم تظهر نتائج — جرّب كلمات بحث أخرى أو الصق رابط الصفحة مباشرةً في الأعلى.</div>';
    }
    if (box) box.innerHTML = html;
  } catch (e) {
    if (box) box.innerHTML = `<div style="padding:16px;color:#b91c1c;">❌ ${_simaEsc(e.message)}</div>`;
  }
}
window.searchSimatOnTavily = searchSimatOnTavily;

function importSimaFromTavilyIndex(idx) {
  const item = _simaTavilyLastItems[idx];
  if (!item || !item.url) return;
  importSimaFromGithubUrl(item.url, { title: item.name_ar || item.name || '', snippet: item.description_ar || item.description || '' });
}
window.importSimaFromTavilyIndex = importSimaFromTavilyIndex;

async function searchSimatOnGithub() {
  _setSimaSearchMode('github');
  _simaGhHistoryStack = [];
  const q = (document.getElementById('simaGithubSearchInput')?.value || '').trim();
  const box = document.getElementById('simaGithubResultsBox');
  if (box) box.innerHTML = '<div style="padding:20px;text-align:center;color:var(--text-muted);">⏳ جارٍ البحث في مستودعات مهارات GitHub (SKILL.md) وترجمة البطاقات إلى العربية...</div>';
  try {
    const res = await fetch('/api/simat/search-github', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q, api_key: _simaApiKey() }),
    });
    const data = await res.json();
    const curated = data.curated || [];
    const live = data.github_results || [];
    let html = '';
    if (curated.length) {
      html += '<div class="sima-gh-section-title">⭐ مهارات منتقاة ومعتمدة من مستودع Anthropic الرسمي</div>';
      html += curated.map(c => `
        <div class="sima-gh-item">
          <div>
            <strong>${_simaEsc(c.name_ar || c.name)}</strong>
            <span style="font-size:11px;color:var(--text-muted);margin-right:6px;direction:ltr;display:inline-block;">(${_simaEsc(c.name)})</span>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(c.description_ar || c.description)}</div>
          </div>
          <button type="button" class="btn-primary-gradient sima-btn-sm" onclick="importSimaFromGithubUrl('${_simaEsc(c.url)}')">استيراد وفحص 📥</button>
        </div>
      `).join('');
    }
    if (live.length) {
      const trBadge = data.translated ? ' <span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(15,110,86,0.12);color:#0f6e56;margin-right:6px;">🌐 مترجمة للعربية</span>' : '';
      html += `<div class="sima-gh-section-title" style="margin-top:14px;"><svg class="gh-logo-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="#alm-github-mark"></use></svg> نتائج البحث الحي في GitHub (Claude & Cursor Skills)${trBadge}</div>`;
      html += live.map(r => `
        <div class="sima-gh-item">
          <div>
            <strong>${_simaEsc(r.name_ar || r.name)}</strong>
            <span style="font-size:11px;color:var(--text-muted);margin-right:6px;direction:ltr;display:inline-block;">${_simaEsc(r.repo || r.name)}</span>
            <span style="font-size:11.5px;color:var(--accent-color);margin-right:6px;">★ ${r.stars || 0}</span>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(r.description_ar || r.description)}</div>
          </div>
          <button type="button" class="btn-secondary-action sima-btn-sm" onclick="importSimaFromGithubUrl('${_simaEsc(r.url)}')">فحص واستيراد 📥</button>
        </div>
      `).join('');
    }
    if (box) box.innerHTML = html || '<div style="padding:20px;text-align:center;color:var(--text-muted);">لم تظهر نتائج — يمكنك لصق رابط أي ملف SKILL.md مباشرةً في الأعلى.</div>';
  } catch (e) {
    if (box) box.innerHTML = `<div style="padding:16px;color:#b91c1c;">تعذر البحث: ${_simaEsc(e.message)}</div>`;
  }
}
window.searchSimatOnGithub = searchSimatOnGithub;

function _renderMultiSkillDiscovery(data) {
  const box = document.getElementById('simaGithubResultsBox');
  if (!box) return;
  if (box.innerHTML.trim()) _simaGhHistoryStack.push(box.innerHTML);
  const skills = data.skills || [];
  const isMarketplace = data.kind === 'marketplace';
  const bannerTitle = isMarketplace
    ? `📦 المستودع (${_simaEsc(data.repo)}) عبارة عن فهرس يضم ${skills.length} حزم مهارات — اختر حزمة لاستكشاف مهاراتها:`
    : `📚 المستودع (${_simaEsc(data.repo)}) يحتوي على ${skills.length} مهارات SKILL.md منفصلة — اختر المهارة التي تريد استيرادها:`;
  const trBadge = data.translated ? ' <span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(15,110,86,0.12);color:#0f6e56;margin-right:6px;">🌐 مترجمة للعربية</span>' : '';

  let html = `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;padding:10px 12px;border-radius:10px;background:rgba(15,110,86,0.08);border:1px solid rgba(15,110,86,0.22);">
      <div style="font-size:12.5px;font-weight:700;color:var(--text-primary);">${bannerTitle}${trBadge}</div>
      <button type="button" class="btn-secondary-action sima-btn-sm" onclick="_simaGhGoBack()" style="white-space:nowrap;">← رجوع</button>
    </div>
  `;
  html += skills.map(sk => {
    const targetUrl = sk.raw_url || sk.url || '';
    const btnLabel = sk.is_repo ? 'استكشاف المهارات 📂' : 'استيراد هذه المهارة 📥';
    const btnCls = sk.is_repo ? 'btn-secondary-action' : 'btn-primary-gradient';
    return `
      <div class="sima-gh-item">
        <div>
          <strong>${_simaEsc(sk.name_ar || sk.name)}</strong>
          <span style="font-size:11px;color:var(--text-muted);margin-right:6px;direction:ltr;display:inline-block;">${_simaEsc(sk.path || sk.repo || sk.name)}</span>
          <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(sk.description_ar || sk.description || '')}</div>
        </div>
        <button type="button" class="${btnCls} sima-btn-sm" onclick="importSimaFromGithubUrl('${_simaEsc(targetUrl)}')">${btnLabel}</button>
      </div>
    `;
  }).join('');
  box.innerHTML = html;
}

async function importSimaFromGithubUrl(directUrl = '', meta = null) {
  const url = (directUrl || document.getElementById('simaGithubUrlInput')?.value || '').trim();
  if (!url) {
    _simaToast('أدخل رابط المهارة على GitHub أو الويب أولًا');
    return;
  }
  const statusEl = document.getElementById('simaGithubStatus');
  if (statusEl) statusEl.innerHTML = '<span style="color:var(--accent-color);">⏳ جارٍ فحص الرابط واستخلاص المهارة وفحصها أمنيًا وترجمتها إلى العربية...</span>';
  try {
    const res = await fetch('/api/simat/import-github', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        url,
        title: meta?.title || '',
        snippet: meta?.snippet || '',
        api_key: _simaApiKey(),
        translate: true,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر الجلب');

    // إذا كان المستودع يحتوي على عدة مهارات أو فهرس حزم، نعرضها للمستخدم ليختار المهارة المطلوبة
    if (data.multi_skill) {
      _renderMultiSkillDiscovery(data);
      if (statusEl) {
        statusEl.innerHTML = `<span style="color:#0f6e56;font-weight:700;">📂 تم اكتشاف ${data.count || (data.skills || []).length} ${data.kind === 'marketplace' ? 'حزم مهارات داخل الفهرس' : 'مهارات SKILL.md داخل المستودع'} — اختر واحدة من القائمة أدناه.</span>`;
      }
      return;
    }

    const safe = data.safety?.safe !== false;
    const compat = data.compatibility || { level: 'full', label: '✅ متوافقة بالكامل مع المغني', reasons: [] };
    if (statusEl) {
      statusEl.innerHTML = safe
        ? `<span style="color:#0f6e56;font-weight:700;">✅ اجتازت المهارة الفحص الأمني${data.translated ? ' وتُرجمت إلى العربية' : ''} بنجاح — فُتحت في المحرر للمراجعة والحفظ.</span>`
        : `<span style="color:#b91c1c;font-weight:700;">⚠️ رُصدت مخاطر أمنية: ${_simaEsc((data.safety?.blocked_reasons || []).join('؛ '))}</span>`;
    }
    closeSimatGithubModal();
    openSimaEditorModal(null, data.draft);
    if (compat.level === 'partial') {
      const reasonTxt = (compat.reasons || []).join(' • ');
      _simaToast(`⚠️ توافق جزئي مع المغني: ${reasonTxt || 'تعمل كتوجيه نصي فقط'}`);
    } else if (data.translated) {
      _simaToast('✅ تم استيراد المهارة وترجمتها وفحص توافقها مع المغني');
    }
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span style="color:#b91c1c;">❌ ${_simaEsc(err.message)}</span>`;
  }
}
window.importSimaFromGithubUrl = importSimaFromGithubUrl;

// =============================================================================
// 4) المعاينة الفورية ومختبر التجربة (Playground & Sandboxed Artifact Viewer)
// =============================================================================
async function previewSimaDemo(simaId) {
  try {
    _simaToast('جارٍ تجهيز المعاينة التفاعلية الفورية...');
    const res = await fetch('/api/simat/preview-demo', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sima_id: simaId, model: _simaDefaultModel(), image_model: _simaImageModel(), api_key: _simaApiKey() }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر العرض');
    openSimaArtifactViewer(data.html_url, data.sima_name || 'معاينة سمة', data.artifact_url || '', data.artifact_format || '');
  } catch (e) {
    _simaToast('تعذرت المعاينة: ' + e.message);
  }
}
window.previewSimaDemo = previewSimaDemo;

function openSimaArtifactViewer(htmlUrl, title = 'مخرج سمة تفاعلي', artifactUrl = '', artifactFormat = '') {
  const modal = _simaToggleModal('simaViewerModal', true);
  if (!modal) return;
  document.getElementById('simaViewerTitle').textContent = `✨ ${title}`;
  const frame = document.getElementById('simaViewerFrame');
  frame.src = htmlUrl;
  const fullLink = document.getElementById('simaViewerFullLink');
  const dlLink = document.getElementById('simaViewerDownloadLink');
  const artLink = document.getElementById('simaViewerArtifactDownloadLink');
  if (fullLink) fullLink.href = htmlUrl;
  const baseName = String(title || 'sima').replace(/[\\/:*?"<>|\s]+/g, '-');
  if (dlLink) {
    dlLink.href = htmlUrl;
    dlLink.download = `${baseName}.html`;
  }
  if (artLink) {
    if (artifactUrl && artifactFormat) {
      const ext = String(artifactFormat).toLowerCase();
      artLink.href = artifactUrl;
      artLink.download = `${baseName}.${ext}`;
      artLink.textContent = `⬇️ تحميل ${ext.toUpperCase()}`;
      artLink.hidden = false;
    } else {
      artLink.hidden = true;
    }
  }
}
window.openSimaArtifactViewer = openSimaArtifactViewer;

function closeSimaArtifactViewer() {
  _simaToggleModal('simaViewerModal', false);
}
window.closeSimaArtifactViewer = closeSimaArtifactViewer;

function openSimaPlayground(simaId) {
  const modal = _simaToggleModal('simaPlaygroundModal', true);
  if (!modal) return;
  simatState.playgroundSimaId = simaId;
  const s = simatState.items.find(x => x.id === simaId);
  document.getElementById('simaPgTitle').textContent = `▶ تجربة السمة: ${s ? `${s.icon || '✨'} ${s.name}` : simaId}`;
  document.getElementById('simaPgStatus').textContent = '';
  const frameWrap = document.getElementById('simaPgResultWrap');
  if (frameWrap) frameWrap.hidden = true;
}
window.openSimaPlayground = openSimaPlayground;

function closeSimaPlayground() {
  _simaToggleModal('simaPlaygroundModal', false);
}
window.closeSimaPlayground = closeSimaPlayground;

async function runSimaPlayground() {
  const simaId = simatState.playgroundSimaId;
  const text = (document.getElementById('simaPgText')?.value || '').trim();
  const title = (document.getElementById('simaPgDocTitle')?.value || '').trim();
  const statusEl = document.getElementById('simaPgStatus');
  if (!text) {
    _simaToast('أدخل نصًا أو بيت شعر أو فقرة بحثية للتجربة');
    return;
  }
  if (statusEl) statusEl.textContent = '⏳ جارٍ تطبيق السمة وتوليد الصفحة التفاعلية...';
  try {
    const res = await fetch('/api/simat/apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        sima_id: simaId,
        text,
        title,
        model: _simaDefaultModel(),
        image_model: _simaImageModel(),
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر التطبيق');
    const imgs = Array.isArray(data.generated_images) ? data.generated_images : [];
    const imgInfo = imgs.length ? ` · 🎨 تم توليد ${imgs.length} صورة بنموذج ${imgs[0].model || _simaImageModel()}` : '';
    if (statusEl) statusEl.textContent = `✅ اكتمل الإخراج في ${data.seconds || 0} ثانية${imgInfo}`;
    if (data.html_url) {
      document.getElementById('simaPgResultWrap').hidden = false;
      document.getElementById('simaPgFrame').src = data.html_url;
      document.getElementById('simaPgFullLink').href = data.html_url;
      document.getElementById('simaPgDlLink').href = data.html_url;
      const artLink = document.getElementById('simaPgArtifactDlLink');
      if (artLink) {
        if (data.artifact_url && data.artifact_format) {
          const ext = String(data.artifact_format).toLowerCase();
          artLink.href = data.artifact_url;
          artLink.download = `${String(data.title || 'sima-output').replace(/[\\/:*?"<>|\s]+/g, '-')}.${ext}`;
          artLink.textContent = `⬇️ تحميل ${ext.toUpperCase()}`;
          artLink.hidden = false;
        } else {
          artLink.hidden = true;
        }
      }
    }
  } catch (err) {
    if (statusEl) statusEl.textContent = '❌ ' + err.message;
  }
}
window.runSimaPlayground = runSimaPlayground;

// =============================================================================
// 5) دمج «سمات» في شريط المحادثة وتطبيقها على أي إجابة أو بحث (Artifacts)
// =============================================================================
function renderChatSimatPicker() {
  const list = document.getElementById('chatSimatDropdownList');
  const label = document.getElementById('chatSimatBtnLabel');
  const btn = document.getElementById('chatSimatDropdownBtn');
  if (!list || !label) return;
  const enabled = simatState.items.filter(s => s.enabled !== false);
  const activeCount = simatState.activeChatIds.filter(id => enabled.some(s => s.id === id)).length;
  label.textContent = activeCount ? `سمات (${activeCount})` : 'سمات';
  if (btn) btn.classList.toggle('is-active', activeCount > 0);
  if (!enabled.length) {
    list.innerHTML = '<div style="padding:10px;font-size:12px;color:var(--text-muted);">لا توجد سمات مفعّلة</div>';
    return;
  }
  list.innerHTML = enabled.map(s => {
    const checked = simatState.activeChatIds.includes(s.id);
    return `
      <label class="chat-sima-option">
        <input type="checkbox" ${checked ? 'checked' : ''} onchange="toggleChatSimaSelection('${_simaEsc(s.id)}', this.checked)">
        <span>${_simaEsc(s.icon || '✨')} ${_simaEsc(s.name)}</span>
      </label>
    `;
  }).join('') + `
    <div style="border-top:1px solid var(--border-subtle);margin-top:6px;padding-top:6px;display:flex;justify-content:space-between;gap:6px;">
      <button type="button" class="btn-secondary-action sima-btn-sm" onclick="clearChatSimatSelection()">مسح الكل</button>
      <button type="button" class="btn-secondary-action sima-btn-sm" onclick="closeChatSimatDropdown();switchMainTab('simat');">إدارة السمات ✨</button>
    </div>
  `;
}

function placeChatSimatMenu() {
  const menu = document.getElementById('chatSimatDropdownMenu');
  const btn = document.getElementById('chatSimatDropdownBtn');
  if (!menu || !btn || menu.hidden) return;
  const rect = btn.getBoundingClientRect();
  const width = Math.min(320, window.innerWidth - 16);
  let left = rect.right - width;
  if (left < 8) left = 8;
  if (left + width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - width - 8);
  const spaceAbove = Math.max(180, Math.min(360, rect.top - 16));
  menu.style.position = 'fixed';
  menu.style.left = `${Math.round(left)}px`;
  menu.style.right = 'auto';
  menu.style.top = 'auto';
  menu.style.bottom = `${Math.round(window.innerHeight - rect.top + 8)}px`;
  menu.style.width = `${Math.round(width)}px`;
  menu.style.maxHeight = `${Math.round(spaceAbove)}px`;
  menu.style.zIndex = '100060';
}

async function toggleChatSimatDropdown(ev) {
  if (ev) {
    ev.preventDefault();
    ev.stopPropagation();
  }
  const menu = document.getElementById('chatSimatDropdownMenu');
  const btn = document.getElementById('chatSimatDropdownBtn');
  if (!menu) return;
  const willOpen = menu.hidden;
  if (!willOpen) {
    closeChatSimatDropdown();
    return;
  }
  if (typeof closeChatGroupsDropdown === 'function') closeChatGroupsDropdown();
  if (typeof closeSubAgentsDropdown === 'function') closeSubAgentsDropdown();
  if (!simatState.loaded) await loadSimatList();
  renderChatSimatPicker();
  if (menu.parentElement !== document.body) document.body.appendChild(menu);
  menu.hidden = false;
  menu.classList.add('is-portaled');
  if (btn) btn.classList.add('is-open');
  placeChatSimatMenu();
}
window.toggleChatSimatDropdown = toggleChatSimatDropdown;

function closeChatSimatDropdown() {
  const menu = document.getElementById('chatSimatDropdownMenu');
  const btn = document.getElementById('chatSimatDropdownBtn');
  const wrap = document.getElementById('chatSimatPickerWrap');
  if (menu) {
    menu.hidden = true;
    menu.classList.remove('is-portaled');
    if (wrap && menu.parentElement !== wrap) wrap.appendChild(menu);
  }
  if (btn) btn.classList.remove('is-open');
}
window.closeChatSimatDropdown = closeChatSimatDropdown;

function toggleChatSimaSelection(id, checked) {
  if (checked) {
    if (!simatState.activeChatIds.includes(id)) simatState.activeChatIds.push(id);
  } else {
    simatState.activeChatIds = simatState.activeChatIds.filter(x => x !== id);
  }
  renderChatSimatPicker();
}
window.toggleChatSimaSelection = toggleChatSimaSelection;

function clearChatSimatSelection() {
  simatState.activeChatIds = [];
  renderChatSimatPicker();
}
window.clearChatSimatSelection = clearChatSimatSelection;

function getActiveChatSimatIds() {
  return [...simatState.activeChatIds];
}
window.getActiveChatSimatIds = getActiveChatSimatIds;

// تطبيق سمة على رسالة/بحث من المحادثة وتضمين الـ Artifact داخل البطاقة
async function openApplySimaToChatModal(msgIdx) {
  await loadSimatList();
  simatState.applyChatMsgIdx = msgIdx;
  const modal = _simaToggleModal('applySimaChatModal', true);
  if (!modal) return;
  const sel = document.getElementById('applySimaSelect');
  const enabled = simatState.items.filter(s => s.enabled !== false);
  sel.innerHTML = enabled.map(s => `<option value="${_simaEsc(s.id)}">${_simaEsc(s.icon || '✨')} ${_simaEsc(s.name)}</option>`).join('');
  document.getElementById('applySimaNote').value = '';
  document.getElementById('applySimaStatus').textContent = '';
}
window.openApplySimaToChatModal = openApplySimaToChatModal;

function closeApplySimaToChatModal() {
  _simaToggleModal('applySimaChatModal', false);
}
window.closeApplySimaToChatModal = closeApplySimaToChatModal;

async function confirmApplySimaToChat() {
  const idx = simatState.applyChatMsgIdx;
  const simaId = document.getElementById('applySimaSelect')?.value;
  const note = (document.getElementById('applySimaNote')?.value || '').trim();
  const statusEl = document.getElementById('applySimaStatus');
  const btn = document.getElementById('applySimaConfirmBtn');
  if (idx === null || !simaId) return;
  const session = typeof getActiveChatSession === 'function' ? getActiveChatSession() : null;
  const msg = session?.messages?.[idx];
  if (!msg || !msg.content) {
    _simaToast('لم يُعثر على نص الرسالة');
    return;
  }
  if (btn) btn.disabled = true;
  if (statusEl) statusEl.textContent = '⏳ جارٍ تطبيق السمة وتجهيز الصفحة التفاعلية...';
  try {
    const res = await fetch('/api/simat/apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        sima_id: simaId,
        text: msg.content,
        title: session.title || 'بحث تفاعلي من المغني',
        note,
        model: _simaDefaultModel(),
        image_model: _simaImageModel(),
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر تطبيق السمة');
    msg.sima_artifact = {
      html_url: data.html_url || '',
      artifact_url: data.artifact_url || '',
      artifact_format: data.artifact_format || '',
      output_mode: data.output_mode || 'interactive_html',
      title: data.title || session.title || 'مخرج تفاعلي',
      sima_id: data.sima_id,
      sima_name: data.sima_name,
      sima_icon: data.sima_icon || '✨',
      seconds: data.seconds || 0,
      model: data.model || '',
    };
    if (typeof saveChatSessions === 'function') saveChatSessions();
    if (typeof renderChatMessages === 'function') renderChatMessages();
    closeApplySimaToChatModal();
    _simaToast(`تم الإخراج بسمة «${data.sima_name}» ✨`);
  } catch (err) {
    if (statusEl) statusEl.textContent = '❌ ' + err.message;
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.confirmApplySimaToChat = confirmApplySimaToChat;

async function exportSimaCardAs(htmlUrl, format, title, btnEl) {
  if (!htmlUrl || !format) return;
  const orig = btnEl ? btnEl.textContent : '';
  if (btnEl) { btnEl.disabled = true; btnEl.textContent = `⏳ ${format.toUpperCase()}...`; }
  try {
    const res = await fetch('/api/simat/export-artifact', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ html_url: htmlUrl, format, title: title || 'مخرج-سمات-المغني' }),
    });
    const data = await res.json();
    if (!res.ok || !data.artifact_url) throw new Error(data.detail || 'تعذر التصدير');
    const a = document.createElement('a');
    a.href = data.artifact_url;
    a.download = `${String(title || 'مخرج-سمات-المغني').replace(/[\\/:*?"<>|\s]+/g, '-')}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    _simaToast(`تم تصدير الملف بصيغة ${format.toUpperCase()} ✅`);
  } catch (err) {
    _simaToast('تعذر التصدير: ' + err.message);
  } finally {
    if (btnEl) { btnEl.disabled = false; btnEl.textContent = orig; }
  }
}
window.exportSimaCardAs = exportSimaCardAs;

function renderSimaArtifactCard(msg, idx) {
  if (!msg || !msg.sima_artifact || !msg.sima_artifact.html_url) return '';
  const a = msg.sima_artifact;
  const baseName = String(a.title || 'مخرج-سمات-المغني').replace(/[\\/:*?"<>|\s]+/g, '-');
  const dlName = `${baseName}.html`;
  const fmt = String(a.artifact_format || '').toLowerCase();
  const modeLabel = _simaModeLabel(a.output_mode || (fmt || 'interactive_html'));
  const primaryArtifactBtn = (a.artifact_url && fmt)
    ? `<a class="btn-msg-export" style="background:#0f6e56;color:#fff;border-color:#0f6e56;font-weight:700;" href="${_simaEsc(a.artifact_url)}" download="${_simaEsc(baseName + '.' + fmt)}">⬇️ تحميل ${fmt.toUpperCase()}</a>`
    : '';
  return `
    <div class="chat-audio-summary chat-sima-artifact" style="border:1.5px solid rgba(15,110,86,0.42);border-radius:14px;padding:12px;margin-top:12px;background:rgba(15,110,86,0.04);">
      <div class="chat-audio-summary-head" style="margin-bottom:8px;">
        <span>${_simaEsc(a.sima_icon || '✨')} سمة المغني: ${_simaEsc(a.sima_name || 'إخراج تفاعلي')}</span>
        <span class="chat-audio-voice">${_simaEsc(modeLabel)}${a.seconds ? ` · ${a.seconds} ث` : ''}</span>
      </div>
      <div style="border-radius:10px;overflow:hidden;border:1px solid var(--border-subtle);background:#fff;">
        <iframe src="${_simaEsc(a.html_url)}" sandbox="allow-scripts allow-same-origin allow-modals" title="مخرج سمة المغني التفاعلي" style="width:100%;height:520px;border:0;display:block;"></iframe>
      </div>
      <div class="chat-audio-summary-actions" style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        ${primaryArtifactBtn}
        <button type="button" class="btn-msg-export" onclick="openSimaArtifactViewer('${_simaEsc(a.html_url)}','${_simaEsc(a.sima_name || a.title)}','${_simaEsc(a.artifact_url || '')}','${_simaEsc(fmt)}')">🔍 ملء الشاشة</button>
        <a class="btn-msg-export" href="${_simaEsc(a.html_url)}" download="${_simaEsc(dlName)}" title="حفظ الصفحة كملف HTML واحد يعمل بلا إنترنت">⬇️ حفظ HTML</a>
        ${fmt !== 'pdf' ? `<button type="button" class="btn-msg-export" onclick="exportSimaCardAs('${_simaEsc(a.html_url)}','pdf','${_simaEsc(baseName)}',this)">📄 PDF</button>` : ''}
        ${fmt !== 'pptx' ? `<button type="button" class="btn-msg-export" onclick="exportSimaCardAs('${_simaEsc(a.html_url)}','pptx','${_simaEsc(baseName)}',this)">📊 PPTX</button>` : ''}
        ${fmt !== 'png' ? `<button type="button" class="btn-msg-export" onclick="exportSimaCardAs('${_simaEsc(a.html_url)}','png','${_simaEsc(baseName)}',this)">🖼️ PNG</button>` : ''}
        <button type="button" class="btn-msg-export" onclick="openApplySimaToChatModal(${idx})">✨ تطبيق سمة أخرى</button>
      </div>
    </div>
  `;
}
window.renderSimaArtifactCard = renderSimaArtifactCard;

document.addEventListener('click', (e) => {
  const wrap = document.getElementById('chatSimatPickerWrap');
  const menu = document.getElementById('chatSimatDropdownMenu');
  const inWrap = wrap && wrap.contains(e.target);
  const inMenu = menu && menu.contains(e.target);
  if (!inWrap && !inMenu) closeChatSimatDropdown();
});

window.addEventListener('resize', () => {
  const menu = document.getElementById('chatSimatDropdownMenu');
  if (menu && !menu.hidden) placeChatSimatMenu();
});

window.addEventListener('message', (ev) => {
  try {
    const d = ev && ev.data;
    if (!d || d.type !== 'almoghni-seecode-prompt' || !d.prompt) return;
    // تفعيل سمة مشجّر الأسانيد تلقائيًا وإرسال طلب تشجير اللفظ البديل مباشرةً
    if (typeof window.selectedChatSimatIds !== 'undefined' && Array.isArray(window.selectedChatSimatIds)) {
      if (!window.selectedChatSimatIds.includes('seecode-isnad-tree')) {
        window.selectedChatSimatIds = ['seecode-isnad-tree'];
        if (typeof renderChatSimatPills === 'function') renderChatSimatPills();
      }
    }
    const modal = document.getElementById('simaViewerModal');
    if (modal && modal.classList.contains('active')) modal.classList.remove('active');
    const inp = document.getElementById('chatInput') || document.querySelector('textarea[name="message"], #messageInput');
    if (inp) {
      inp.value = String(d.prompt);
      inp.dispatchEvent(new Event('input', { bubbles: true }));
      inp.focus();
      const sendBtn = document.getElementById('sendBtn') || document.querySelector('.send-btn, button[type="submit"]');
      if (sendBtn && !sendBtn.disabled) sendBtn.click();
    }
  } catch (_) {}
});

document.addEventListener('DOMContentLoaded', () => {
  loadSimatList().catch(() => {});
});
