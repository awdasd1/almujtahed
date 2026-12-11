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
    const modeBadge = s.output_mode === 'interactive_html'
      ? '<span class="sima-badge is-html">HTML تفاعلي</span>'
      : '<span class="sima-badge is-guide">توجيه منهجي</span>';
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
                ${s.builtin ? '<span class="sima-builtin-pill">أساسية</span>' : '<span class="sima-custom-pill">مخصّصة</span>'}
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
// 2) نافذة إنشاء / تعديل سمة + استيراد ملف SKILL.md محلي
// =============================================================================
function openSimaEditorModal(simaId = null, prefill = null) {
  const modal = _simaToggleModal('simaEditorModal', true);
  if (!modal) return;
  simatState.editingId = simaId;
  const s = prefill || (simaId ? simatState.items.find(x => x.id === simaId) : null) || {};
  document.getElementById('simaEditorTitle').textContent = simaId ? `✏️ تعديل السمة: ${s.name || ''}` : '✨ إنشاء سمة جديدة (SKILL.md)';
  document.getElementById('simaEdName').value = s.name || '';
  document.getElementById('simaEdIcon').value = s.icon || '✨';
  document.getElementById('simaEdCategory').value = s.category || 'interactive_html';
  document.getElementById('simaEdMode').value = s.output_mode || 'interactive_html';
  document.getElementById('simaEdDesc').value = s.description || '';
  document.getElementById('simaEdTags').value = Array.isArray(s.tags) ? s.tags.join('، ') : (s.tags || '');
  document.getElementById('simaEdInstructions').value = s.instructions || '';
  document.getElementById('simaEdTemplate').value = s.template_html || '';
  document.getElementById('simaEdSourceUrl').value = s.source_url || '';
}
window.openSimaEditorModal = openSimaEditorModal;

function closeSimaEditorModal() {
  _simaToggleModal('simaEditorModal', false);
}
window.closeSimaEditorModal = closeSimaEditorModal;

async function saveSimaFromEditor() {
  const payload = {
    id: simatState.editingId || undefined,
    name: document.getElementById('simaEdName').value.trim(),
    icon: document.getElementById('simaEdIcon').value.trim() || '✨',
    category: document.getElementById('simaEdCategory').value,
    output_mode: document.getElementById('simaEdMode').value,
    description: document.getElementById('simaEdDesc').value.trim(),
    tags: document.getElementById('simaEdTags').value.trim(),
    instructions: document.getElementById('simaEdInstructions').value.trim(),
    template_html: document.getElementById('simaEdTemplate').value.trim(),
    source_url: document.getElementById('simaEdSourceUrl').value.trim(),
    enabled: true,
  };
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
// 3) مستورد وباحث مهارات GitHub (Claude / Cursor Agent Skills)
// =============================================================================
async function openSimatGithubModal() {
  const modal = _simaToggleModal('simaGithubModal', true);
  if (!modal) return;
  await searchSimatOnGithub();
}
window.openSimatGithubModal = openSimatGithubModal;

function closeSimatGithubModal() {
  _simaToggleModal('simaGithubModal', false);
}
window.closeSimatGithubModal = closeSimatGithubModal;

async function searchSimatOnGithub() {
  const q = (document.getElementById('simaGithubSearchInput')?.value || '').trim();
  const box = document.getElementById('simaGithubResultsBox');
  if (box) box.innerHTML = '<div style="padding:20px;text-align:center;color:var(--text-muted);">جارٍ البحث في مستودعات مهارات GitHub (SKILL.md)...</div>';
  try {
    const res = await fetch('/api/simat/search-github', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: q }),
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
            <strong>${_simaEsc(c.name)}</strong>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(c.description)}</div>
          </div>
          <button type="button" class="btn-primary-gradient sima-btn-sm" onclick="importSimaFromGithubUrl('${_simaEsc(c.url)}')">استيراد وفحص 📥</button>
        </div>
      `).join('');
    }
    if (live.length) {
      html += '<div class="sima-gh-section-title" style="margin-top:14px;">🐙 نتائج البحث الحي في GitHub (Claude & Cursor Skills)</div>';
      html += live.map(r => `
        <div class="sima-gh-item">
          <div>
            <strong>${_simaEsc(r.name)}</strong> <span style="font-size:11.5px;color:var(--accent-color);">★ ${r.stars || 0}</span>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:3px;">${_simaEsc(r.description)}</div>
          </div>
          <button type="button" class="btn-secondary-action sima-btn-sm" onclick="importSimaFromGithubUrl('${_simaEsc(r.url)}')">استيراد وفحص 📥</button>
        </div>
      `).join('');
    }
    if (box) box.innerHTML = html || '<div style="padding:20px;text-align:center;color:var(--text-muted);">لم تظهر نتائج — يمكنك لصق رابط أي ملف SKILL.md مباشرةً في الأعلى.</div>';
  } catch (e) {
    if (box) box.innerHTML = `<div style="padding:16px;color:#b91c1c;">تعذر البحث: ${_simaEsc(e.message)}</div>`;
  }
}
window.searchSimatOnGithub = searchSimatOnGithub;

async function importSimaFromGithubUrl(directUrl = '') {
  const url = (directUrl || document.getElementById('simaGithubUrlInput')?.value || '').trim();
  if (!url) {
    _simaToast('أدخل رابط المهارة على GitHub أولًا');
    return;
  }
  const statusEl = document.getElementById('simaGithubStatus');
  if (statusEl) statusEl.innerHTML = '<span style="color:var(--accent-color);">⏳ جارٍ جلب SKILL.md وإجراء الفحص الأمني...</span>';
  try {
    const res = await fetch('/api/simat/import-github', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر الجلب');
    const safe = data.safety?.safe !== false;
    if (statusEl) {
      statusEl.innerHTML = safe
        ? '<span style="color:#0f6e56;font-weight:700;">✅ اجتازت المهارة الفحص الأمني بنجاح — فُتحت في المحرر للمراجعة والحفظ.</span>'
        : `<span style="color:#b91c1c;font-weight:700;">⚠️ رُصدت مخاطر أمنية: ${_simaEsc((data.safety?.blocked_reasons || []).join('؛ '))}</span>`;
    }
    closeSimatGithubModal();
    openSimaEditorModal(null, data.draft);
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
      body: JSON.stringify({ sima_id: simaId }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر العرض');
    openSimaArtifactViewer(data.html_url, data.sima_name || 'معاينة سمة');
  } catch (e) {
    _simaToast('تعذرت المعاينة: ' + e.message);
  }
}
window.previewSimaDemo = previewSimaDemo;

function openSimaArtifactViewer(htmlUrl, title = 'مخرج سمة تفاعلي') {
  const modal = _simaToggleModal('simaViewerModal', true);
  if (!modal) return;
  document.getElementById('simaViewerTitle').textContent = `✨ ${title}`;
  const frame = document.getElementById('simaViewerFrame');
  frame.src = htmlUrl;
  const fullLink = document.getElementById('simaViewerFullLink');
  const dlLink = document.getElementById('simaViewerDownloadLink');
  if (fullLink) fullLink.href = htmlUrl;
  if (dlLink) {
    dlLink.href = htmlUrl;
    dlLink.download = `${String(title || 'sima').replace(/[\\/:*?"<>|\s]+/g, '-')}.html`;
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
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر التطبيق');
    if (statusEl) statusEl.textContent = `✅ اكتمل الإخراج في ${data.seconds || 0} ثانية`;
    if (data.html_url) {
      document.getElementById('simaPgResultWrap').hidden = false;
      document.getElementById('simaPgFrame').src = data.html_url;
      document.getElementById('simaPgFullLink').href = data.html_url;
      document.getElementById('simaPgDlLink').href = data.html_url;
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
        api_key: _simaApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر تطبيق السمة');
    msg.sima_artifact = {
      html_url: data.html_url || '',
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
    _simaToast(`تم إخراج الصفحة التفاعلية بسمة «${data.sima_name}» ✨`);
  } catch (err) {
    if (statusEl) statusEl.textContent = '❌ ' + err.message;
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.confirmApplySimaToChat = confirmApplySimaToChat;

function renderSimaArtifactCard(msg, idx) {
  if (!msg || !msg.sima_artifact || !msg.sima_artifact.html_url) return '';
  const a = msg.sima_artifact;
  const dlName = `${String(a.title || 'مخرج-سمات-المغني').replace(/[\\/:*?"<>|\s]+/g, '-')}.html`;
  return `
    <div class="chat-audio-summary chat-sima-artifact" style="border:1.5px solid rgba(15,110,86,0.42);border-radius:14px;padding:12px;margin-top:12px;background:rgba(15,110,86,0.04);">
      <div class="chat-audio-summary-head" style="margin-bottom:8px;">
        <span>${_simaEsc(a.sima_icon || '✨')} سمة المغني: ${_simaEsc(a.sima_name || 'إخراج تفاعلي')}</span>
        <span class="chat-audio-voice">HTML تفاعلي مستقل${a.seconds ? ` · ${a.seconds} ث` : ''}</span>
      </div>
      <div style="border-radius:10px;overflow:hidden;border:1px solid var(--border-subtle);background:#fff;">
        <iframe src="${_simaEsc(a.html_url)}" sandbox="allow-scripts allow-same-origin allow-modals" title="مخرج سمة المغني التفاعلي" style="width:100%;height:520px;border:0;display:block;"></iframe>
      </div>
      <div class="chat-audio-summary-actions" style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
        <button type="button" class="btn-msg-export" onclick="openSimaArtifactViewer('${_simaEsc(a.html_url)}','${_simaEsc(a.sima_name || a.title)}')">🔍 ملء الشاشة</button>
        <a class="btn-msg-export" href="${_simaEsc(a.html_url)}" download="${_simaEsc(dlName)}" title="حفظ الصفحة كملف HTML واحد يعمل بلا إنترنت">⬇️ حفظ HTML مستقل</a>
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

document.addEventListener('DOMContentLoaded', () => {
  loadSimatList().catch(() => {});
});
