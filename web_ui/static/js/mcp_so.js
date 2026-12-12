/* ============================================================================
 * mcp_so.js — دليل خوادم MCP الخارجية (https://mcp.so/) داخل «المغني»
 * - بحث بالعربية مع ترجمة تلقائية للاستعلام وللنتائج والأدوات
 * - تصنيف حسب المخرج (باوربوينت وعروض · فيديو وصوت · صور ومخططات · مستندات · بحث أكاديمي)
 * - تمييز المجاني / المجاني بحدود أو مفتاح API / المدفوع + سحابي مقابل محلي
 * - زيارة الموقع في نافذة جديدة قبل التطبيق + فحص وتطبيق فوري في المغني
 * ============================================================================ */

const mcpSoState = {
  category: 'all',
  source: 'all',
  pricing: 'all',
  remoteOnly: false,
  items: [],
  detailCache: {},
};

function _mcpSoEsc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function _mcpSoApiKey() {
  try {
    if (typeof readProviderKeys === 'function') {
      const pk = readProviderKeys() || {};
      if (pk.openrouter) return pk.openrouter;
    }
    if (typeof getActiveApiKey === 'function') return getActiveApiKey() || '';
  } catch (_) {}
  return '';
}

function _mcpSoToast(msg) {
  if (typeof showToast === 'function') showToast(msg, 3200);
}

function openMcpSoModal(initialCategory = 'all') {
  const modal = document.getElementById('mcpSoModal');
  if (!modal) return;
  modal.hidden = false;
  modal.classList.add('open');
  modal.style.display = 'flex';
  if (initialCategory) mcpSoState.category = initialCategory;
  _syncMcpSoCategoryPills();
  _syncMcpSoSourcePills();
  const inp = document.getElementById('mcpSoSearchInput');
  if (inp) inp.focus();
  searchMcpSoDirectory();
}
window.openMcpSoModal = openMcpSoModal;

function closeMcpSoModal() {
  const modal = document.getElementById('mcpSoModal');
  if (!modal) return;
  modal.classList.remove('open');
  modal.style.display = 'none';
  modal.hidden = true;
}
window.closeMcpSoModal = closeMcpSoModal;

function _syncMcpSoCategoryPills() {
  document.querySelectorAll('#mcpSoCategoryPills .simat-pill').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.cat === mcpSoState.category);
  });
}

function _syncMcpSoSourcePills() {
  document.querySelectorAll('#mcpSoSourcePills .simat-pill').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.src === mcpSoState.source);
  });
}

function selectMcpSoSource(srcId) {
  mcpSoState.source = srcId || 'all';
  _syncMcpSoSourcePills();
  searchMcpSoDirectory();
}
window.selectMcpSoSource = selectMcpSoSource;

function selectMcpSoCategory(catId) {
  mcpSoState.category = catId || 'all';
  _syncMcpSoCategoryPills();
  searchMcpSoDirectory();
}
window.selectMcpSoCategory = selectMcpSoCategory;

function _pricingBadgeHtml(pricing) {
  const p = pricing || { tier: 'freemium', label: '🟡 مجاني بحدود / مفتاح API' };
  const styleMap = {
    free: 'background:rgba(15,110,86,0.13);color:#0f6e56;border:1px solid rgba(15,110,86,0.28);',
    freemium: 'background:rgba(180,83,9,0.12);color:#b45309;border:1px solid rgba(180,83,9,0.26);',
    paid: 'background:rgba(185,28,28,0.12);color:#b91c1c;border:1px solid rgba(185,28,28,0.26);',
  };
  const st = styleMap[p.tier] || styleMap.freemium;
  return `<span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;${st}">${_mcpSoEsc(p.label)}</span>`;
}

async function searchMcpSoDirectory() {
  const q = (document.getElementById('mcpSoSearchInput')?.value || '').trim();
  const pricing = document.getElementById('mcpSoPricingFilter')?.value || 'all';
  const remoteOnly = !!document.getElementById('mcpSoRemoteOnly')?.checked;
  mcpSoState.pricing = pricing;
  mcpSoState.remoteOnly = remoteOnly;

  const box = document.getElementById('mcpSoResultsBox');
  const statusEl = document.getElementById('mcpSoStatus');
  if (statusEl) statusEl.innerHTML = '';
  if (box) {
    box.innerHTML = '<div style="padding:26px;text-align:center;color:var(--text-muted);">🌍 جارٍ البحث المتوازي في أدلة MCP (<strong>mcp.so · السجل الرسمي · Glama.ai · Smithery.ai</strong>) وتصفية النتائج وترجمتها للعربية...</div>';
  }

  try {
    const res = await fetch('/api/mcp-so/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query: q,
        category: mcpSoState.category,
        sources: mcpSoState.source === 'all' ? ['all'] : [mcpSoState.source],
        pricing,
        remote_only: remoteOnly,
        api_key: _mcpSoApiKey(),
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر البحث في أدلة MCP');

    const items = data.items || [];
    mcpSoState.items = items;
    if (statusEl) {
      const enInfo = data.en_query ? ` · كلمة البحث: <code style="direction:ltr;display:inline-block;">${_mcpSoEsc(data.en_query)}</code>` : '';
      const trBadge = data.translated ? ' · <span style="color:#0f6e56;font-weight:700;">🌐 مترجمة للعربية</span>' : '';
      const sc = data.source_counts || {};
      const srcLabels = { mcp_so: 'mcp.so', mcp_registry: 'السجل الرسمي', glama: 'Glama', smithery: 'Smithery' };
      const breakdown = Object.entries(sc)
        .filter(([, cnt]) => cnt > 0)
        .map(([k, cnt]) => `${srcLabels[k] || k}: <strong>${cnt}</strong>`)
        .join(' · ');
      const breakdownHtml = breakdown ? `<div style="margin-top:4px;font-size:11.5px;">المصادر: ${breakdown}</div>` : '';
      statusEl.innerHTML = `<span>عُثر على <strong>${items.length}</strong> خادم بعد توحيد النتائج وإزالة التكرار${enInfo}${trBadge}</span>${breakdownHtml}`;
    }

    if (!items.length) {
      if (box) {
        box.innerHTML = '<div style="padding:24px;text-align:center;color:var(--text-muted);">لم تظهر خوادم مطابقة لهذه التصفية — جرّب إلغاء فلتر «سحابي فقط» أو اختيار تصنيف آخر أو كتابة كلمة أبسط.</div>';
      }
      return;
    }

    if (box) {
      box.innerHTML = items.map((it, idx) => {
        const cat = it.category || { icon: '⚙️', label: 'أدوات وإنتاجية' };
        const isOpenRemote = it.is_remote && (!it.auth_type || it.auth_type === 'none');
        const connBadge = isOpenRemote
          ? '<span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(15,110,86,0.14);color:#0f6e56;border:1px solid rgba(15,110,86,0.3);">🌐 سحابي مفتوح (فوري)</span>'
          : (it.is_remote
            ? '<span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(37,99,235,0.11);color:#1d4ed8;border:1px solid rgba(37,99,235,0.25);">🔐 سحابي (يحتاج توثيق/OAuth)</span>'
            : '<span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:var(--bg-surface);color:var(--text-muted);border:1px solid var(--border-subtle);">💻 محلي (stdio / npx)</span>');
        const verifiedBadge = it.verified ? '<span style="font-size:11px;color:#0f6e56;font-weight:700;" title="موثّق">✓ موثّق</span>' : '';
        const healthBadge = it.healthy === true
          ? '<span style="font-size:11px;color:#0f6e56;font-weight:700;">● متصل</span>'
          : (it.healthy === false ? '<span style="font-size:11px;color:#b91c1c;font-weight:700;">● غير مستجيب حاليًا</span>' : '');
        const srcBadge = `<span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(124,58,237,0.10);color:#6d28d9;border:1px solid rgba(124,58,237,0.24);">${_mcpSoEsc(it.source_label || '🌐 mcp.so')}</span>`;
        const alsoBadge = (Array.isArray(it.also_in) && it.also_in.length)
          ? `<span style="font-size:10.5px;color:var(--text-muted);" title="موجود أيضًا في أدلة أخرى">+ ${it.also_in.map(_mcpSoEsc).join('، ')}</span>`
          : '';
        const starsTxt = it.stars ? `<span style="font-size:11px;color:var(--accent-clay);">★ ${it.stars}</span>`
          : (it.uses ? `<span style="font-size:11px;color:var(--accent-clay);">⚡ ${Number(it.uses).toLocaleString()}</span>` : '');
        return `
          <div class="sima-gh-item" style="flex-direction:column;align-items:stretch;gap:8px;">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;">
              <div style="flex:1;min-width:220px;">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                  <strong style="font-size:14px;">${_mcpSoEsc(it.name_ar || it.name)}</strong>
                  <span style="font-size:11px;color:var(--text-muted);direction:ltr;">(${_mcpSoEsc(it.name)})</span>
                  ${verifiedBadge} ${healthBadge} ${starsTxt}
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:5px;align-items:center;">
                  ${srcBadge}
                  <span style="font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:var(--accent-subtle);color:var(--accent-clay);">${_mcpSoEsc(cat.icon)} ${_mcpSoEsc(cat.label)}</span>
                  ${_pricingBadgeHtml(it.pricing)}
                  ${connBadge}
                  ${alsoBadge}
                </div>
                <div style="font-size:12.5px;color:var(--text-muted);margin-top:6px;line-height:1.6;">${_mcpSoEsc(it.description_ar || it.description || it.tagline || '')}</div>
              </div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;flex-shrink:0;">
                <a class="btn-secondary-action sima-btn-sm" href="${_mcpSoEsc(it.page_url || it.website_url || '#')}" target="_blank" rel="noopener" title="زيارة صفحة الخادم في نافذة جديدة قبل التطبيق">🔗 زيارة الموقع</a>
                <button type="button" class="btn-secondary-action sima-btn-sm" onclick="toggleMcpSoDetail(${idx})">🔍 التفاصيل والأدوات</button>
                <button type="button" class="btn-primary-gradient sima-btn-sm" onclick="applyMcpSoServer(${idx})">⚡ تطبيق الخادم</button>
              </div>
            </div>
            <div id="mcpSoDetailBox_${idx}" hidden style="border-top:1px dashed var(--border-subtle);padding-top:10px;font-size:12.5px;"></div>
          </div>
        `;
      }).join('');
    }
  } catch (err) {
    if (box) box.innerHTML = `<div style="padding:16px;color:#b91c1c;">❌ ${_mcpSoEsc(err.message)}</div>`;
  }
}
window.searchMcpSoDirectory = searchMcpSoDirectory;

async function _fetchMcpSoDetail(slug, source = 'mcp_so') {
  const cacheKey = `${source}:${slug}`;
  if (mcpSoState.detailCache[cacheKey]) return mcpSoState.detailCache[cacheKey];
  const res = await fetch('/api/mcp-so/detail', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ slug, source, api_key: _mcpSoApiKey() }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'تعذر جلب التفاصيل');
  mcpSoState.detailCache[cacheKey] = data.server;
  return data.server;
}

function _renderMcpSoDetailHtml(s, idx) {
  const links = [];
  if (s.page_url) links.push(`<a href="${_mcpSoEsc(s.page_url)}" target="_blank" rel="noopener" class="btn-secondary-action sima-btn-sm">${_mcpSoEsc(s.source_label || '🌐 صفحة الدليل')} ↗</a>`);
  if (s.website_url && s.website_url !== s.page_url) links.push(`<a href="${_mcpSoEsc(s.website_url)}" target="_blank" rel="noopener" class="btn-secondary-action sima-btn-sm">🏠 الموقع الرسمي ↗</a>`);
  if (s.repo_url) links.push(`<a href="${_mcpSoEsc(s.repo_url)}" target="_blank" rel="noopener" class="btn-secondary-action sima-btn-sm"><svg class="gh-logo-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="#alm-github-mark"></use></svg> GitHub ↗</a>`);
  if (s.docs_url) links.push(`<a href="${_mcpSoEsc(s.docs_url)}" target="_blank" rel="noopener" class="btn-secondary-action sima-btn-sm">📖 التوثيق ↗</a>`);

  const tools = s.tools || [];
  const toolsHtml = tools.length
    ? `<div style="margin-top:8px;"><strong>🧰 الأدوات المتاحة (${tools.length}) — مترجمة:</strong>
        <div style="display:flex;flex-direction:column;gap:4px;margin-top:5px;max-height:180px;overflow-y:auto;padding:6px;border-radius:8px;background:var(--bg-surface);border:1px solid var(--border-subtle);">
          ${tools.map(t => `<div><code style="font-size:11.5px;direction:ltr;display:inline-block;">${_mcpSoEsc(t.name)}</code> — <span style="color:var(--text-muted);">${_mcpSoEsc(t.description_ar || t.description || '')}</span></div>`).join('')}
        </div>
       </div>`
    : '<div style="margin-top:6px;color:var(--text-muted);">ستُجلب قائمة الأدوات وتُترجم تلقائيًا لحظة التحقق من رابط الخادم.</div>';

  const reasonNoteMap = {
    placeholder: '🔧 هذا الخادم يعتمد على رابط مخصّص لكل مستخدم (Self-hosted مثل <code>https://&lt;your-server&gt;/mcp</code>) وليس رابطًا عامًا جاهزًا — زر الموقع الرسمي أو GitHub أعلاه لتثبيته أولًا.',
    local_stdio: '💻 هذا الخادم يعمل محليًا عبر الطرفية (<code>stdio / npx / docker</code>) ولا يوفّر رابط HTTP سحابيًا مباشرًا.',
    missing: 'ℹ️ لم يعلن هذا الخادم رابط HTTP/SSE مباشرًا في صفحة mcp.so — افتح «الموقع الرسمي» أعلاه للحصول على رابط MCP أو مفتاح الوصول الخاص بحسابك.',
  };
  const cfgPreview = s.config_json
    ? `<details style="margin-top:6px;"><summary style="cursor:pointer;color:var(--accent-clay);font-weight:700;">عرض إعدادات التشغيل (JSON)</summary><pre style="direction:ltr;text-align:left;background:var(--bg-surface);padding:8px;border-radius:8px;overflow:auto;font-size:11.5px;margin-top:4px;">${_mcpSoEsc(s.config_json)}</pre></details>`
    : '';
  const endpointHtml = s.remote_mcp_url
    ? `<div style="margin-top:8px;padding:8px 10px;border-radius:8px;background:rgba(15,110,86,0.08);border:1px solid rgba(15,110,86,0.22);">
         <strong style="color:#0f6e56;">🌐 رابط MCP السحابي المكتشف:</strong>
         <code style="direction:ltr;display:inline-block;margin-right:6px;">${_mcpSoEsc(s.remote_mcp_url)}</code>
         ${s.auth_type && s.auth_type !== 'none' ? `<div style="margin-top:4px;font-size:12px;color:#b45309;">🔐 ملاحظة: يتطلب هذا الخادم توثيقًا (${_mcpSoEsc(s.auth_type)}) — قد تحتاج إلى إدخال مفتاح API / Bearer Token بعد فتح نافذة الإضافة.</div>` : ''}
       </div>`
    : `<div style="margin-top:8px;padding:8px 10px;border-radius:8px;background:rgba(180,83,9,0.08);border:1px solid rgba(180,83,9,0.22);color:#92400e;">
         ${reasonNoteMap[s.remote_url_reason] || reasonNoteMap.missing}
         ${cfgPreview}
       </div>`;

  return `
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">${links.join('')}</div>
    <div style="margin-bottom:6px;">${_pricingBadgeHtml(s.pricing)} <span style="color:var(--text-muted);margin-right:6px;">${_mcpSoEsc(s.pricing?.note || '')}</span></div>
    <div style="line-height:1.7;color:var(--text-primary);">${_mcpSoEsc(s.description_ar || s.description || s.tagline || '')}</div>
    ${endpointHtml}
    ${toolsHtml}
  `;
}

async function toggleMcpSoDetail(idx) {
  const item = mcpSoState.items[idx];
  const box = document.getElementById(`mcpSoDetailBox_${idx}`);
  if (!item || !box) return;
  if (!box.hidden && box.dataset.loaded === '1') {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  box.innerHTML = `<div style="color:var(--accent-clay);">⏳ جارٍ جلب تفاصيل الخادم والأدوات من ${_mcpSoEsc(item.source_label || 'الدليل')} وترجمتها للعربية...</div>`;
  try {
    const detail = (item.source === 'mcp_registry' && item.remote_mcp_url)
      ? item
      : await _fetchMcpSoDetail(item.slug, item.source || 'mcp_so');
    box.innerHTML = _renderMcpSoDetailHtml(detail, idx);
    box.dataset.loaded = '1';
  } catch (err) {
    box.innerHTML = `<div style="color:#b91c1c;">❌ ${_mcpSoEsc(err.message)}</div>`;
  }
}
window.toggleMcpSoDetail = toggleMcpSoDetail;

async function applyMcpSoServer(idx) {
  const item = mcpSoState.items[idx];
  if (!item) return;
  const statusEl = document.getElementById('mcpSoStatus');
  if (statusEl) statusEl.innerHTML = `<span style="color:var(--accent-clay);">⏳ جارٍ فحص الخادم «${_mcpSoEsc(item.name_ar || item.name)}» واستخراج رابطه السحابي...</span>`;
  try {
    const detail = item.remote_mcp_url
      ? item
      : await _fetchMcpSoDetail(item.slug, item.source || 'mcp_so');
    if (!detail.remote_mcp_url) {
      // عرض لوحة التفاصيل مع رابط الموقع ليعرف المستخدم كيفية تشغيله أو جلب رابطه
      const box = document.getElementById(`mcpSoDetailBox_${idx}`);
      if (box) {
        box.hidden = false;
        box.innerHTML = _renderMcpSoDetailHtml(detail, idx);
        box.dataset.loaded = '1';
      }
      if (statusEl) {
        const msgMap = {
          placeholder: '⚠️ هذا الخادم يطلب تثبيتًا ذاتيًا على خادمك الخاص (رابطه في mcp.so مجرد نموذج مثل &lt;your-server&gt;) وليس خادمًا سحابيًا عامًا.',
          local_stdio: '💻 هذا الخادم محلي (stdio / npx / docker) ولا يملك رابط HTTP سحابيًا مباشرًا — اختر خادمًا يحمل شارة «🌐 سحابي مفتوح (فوري)».',
          missing: '⚠️ هذا الخادم لا يعلن رابط HTTP/SSE مباشرًا في صفحته — زر الموقع الرسمي أعلاه أو الصق رابطه يدويًا في نافذة إضافة MCP.',
        };
        statusEl.innerHTML = `<span style="color:#b45309;font-weight:700;">${msgMap[detail.remote_url_reason] || msgMap.missing}</span>`;
      }
      return;
    }

    // إغلاق دليل mcp.so وفتح نافذة إضافة MCP المعبّأة مسبقًا بالرابط والاسم العربي وبدء الفحص المترجم فورًا
    closeMcpSoModal();
    if (typeof openAddMcpModal === 'function') {
      openAddMcpModal();
    } else if (typeof openMcpModal === 'function') {
      openMcpModal();
    } else {
      document.getElementById('mcpModalOverlay')?.classList.add('open');
      if (typeof populateMcpModelDropdown === 'function') populateMcpModelDropdown('');
    }
    const urlInp = document.getElementById('mcpUrlInput');
    const nameInp = document.getElementById('mcpNameInput');
    const authInp = document.getElementById('mcpAuthTokenInput');
    if (urlInp) urlInp.value = detail.remote_mcp_url;
    if (nameInp) nameInp.value = detail.name_ar || item.name_ar || detail.name || item.name;
    if (authInp) authInp.value = '';
    _mcpSoToast(`تم تجهيز الخادم «${detail.name_ar || detail.name}» — جارٍ فحص أدواته وترجمتها...`);
    if (typeof verifyMcpUrl === 'function') {
      verifyMcpUrl();
    }
  } catch (err) {
    if (statusEl) statusEl.innerHTML = `<span style="color:#b91c1c;">❌ ${_mcpSoEsc(err.message)}</span>`;
  }
}
window.applyMcpSoServer = applyMcpSoServer;
