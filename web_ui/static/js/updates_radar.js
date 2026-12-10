/* ============================================================================
   رادار تحديثات المغني + رادار النماذج الجديدة في OpenRouter (v1.15.82)
   ============================================================================ */
(function () {
  const TWO_HOURS_MS = 2 * 60 * 60 * 1000;
  let _appUpdateInfo = null;
  let _appUpdatePollTimer = null;
  let _newModelsState = {
    unseen_count: 0,
    unseen_models: [],
    recent_models: [],
    last_checked_at: 0,
  };
  let _newModelsDisplayBatch = [];
  const _arAboutCache = (typeof window !== 'undefined' && window.modelAboutArCache) ? window.modelAboutArCache : {};

  function _esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function _moneyPer1M(val) {
    const n = Number(val);
    if (!Number.isFinite(n)) return 'غير محدد';
    if (n === 0) return 'مجاني ($0.000 / 1M)';
    return `$${n.toFixed(3)} / 1M`;
  }

  function _formatCreatedDate(ts) {
    const num = Number(ts || 0);
    if (!num) return '';
    try {
      const d = new Date(num * 1000);
      return d.toLocaleDateString('ar-SA', { year: 'numeric', month: 'short', day: 'numeric' });
    } catch (_) {
      return '';
    }
  }

  function _formatTimeAgo(ts) {
    const num = Number(ts || 0);
    if (!num) return 'لم يُفحص بعد';
    try {
      const d = new Date(num * 1000);
      return d.toLocaleTimeString('ar-SA', { hour: '2-digit', minute: '2-digit' });
    } catch (_) {
      return '';
    }
  }

  // =========================================================================
  // 1) أيقونة تحديثات تطبيق المغني (#appUpdateHeaderBtn / #appUpdateModal)
  // =========================================================================
  function _paintAppUpdateHeaderBadge(info) {
    const btn = document.getElementById('appUpdateHeaderBtn');
    const badge = document.getElementById('appUpdateBadge');
    const hasUpd = !!(info && info.has_update);
    if (badge) {
      badge.hidden = !hasUpd;
      badge.textContent = hasUpd ? 'جديد' : '';
    }
    if (btn) {
      btn.classList.toggle('has-update-alert', hasUpd);
      btn.title = hasUpd
        ? `تحديث جديد متاح للمغني (${info.latest_version}) — انقر للتفاصيل والتنزيل`
        : `تحديثات المغني — أنت على النسخة (${(info && info.current_version) || 'الحالية'})`;
    }
  }

  function _renderAppUpdateModal(info) {
    const curEl = document.getElementById('appUpdateCurrentVer');
    const latEl = document.getElementById('appUpdateLatestVer');
    const statusPill = document.getElementById('appUpdateStatusPill');
    const metaEl = document.getElementById('appUpdateMetaLine');
    const dlBtn = document.getElementById('appUpdateDownloadBtn');

    if (!info) return;
    if (curEl) curEl.textContent = info.current_version || '—';
    if (latEl) latEl.textContent = info.latest_version || info.current_version || '—';

    if (statusPill) {
      if (info.has_update) {
        statusPill.textContent = 'تحديث جديد متاح للتنزيل ✨';
        statusPill.className = 'upd-status-pill is-available';
      } else if (info.ok === false) {
        statusPill.textContent = 'تعذر التحقق من السيرفر الآن ⚠️';
        statusPill.className = 'upd-status-pill is-warn';
      } else {
        statusPill.textContent = 'تستخدم أحدث نسخة من المغني ✅';
        statusPill.className = 'upd-status-pill is-current';
      }
    }

    if (metaEl) {
      const parts = [];
      if (info.platform_label) parts.push(`النظام المكتشف تلقائيًا: ${info.platform_label}`);
      if (info.installer_file) parts.push(`الملف: ${info.installer_file}`);
      if (info.size) parts.push(`الحجم: ${info.size}`);
      if (info.date) parts.push(`التاريخ: ${info.date}`);
      metaEl.textContent = parts.join(' · ');
    }

    if (dlBtn) {
      const platShort = info.platform === 'win' ? 'ويندوز' : 'ماك';
      dlBtn.innerHTML = `<i data-lucide="download" class="icon" style="width:16px;height:16px;"></i><span>تنزيل آخر نسخة (${platShort})</span>`;
      if (window.refreshLucideIcons) window.refreshLucideIcons();
    }

    if (info.download_job && info.download_job.status && info.download_job.status !== 'idle') {
      _paintDownloadProgress(info.download_job);
    }
  }

  function _paintDownloadProgress(job) {
    const wrap = document.getElementById('appUpdateProgressWrap');
    const bar = document.getElementById('appUpdateProgressBar');
    const textEl = document.getElementById('appUpdateProgressText');
    const speedEl = document.getElementById('appUpdateProgressSpeed');
    const restartBox = document.getElementById('appUpdateRestartBox');
    const dlBtn = document.getElementById('appUpdateDownloadBtn');

    if (!job || job.status === 'idle') {
      if (wrap) wrap.hidden = true;
      if (restartBox) restartBox.hidden = true;
      if (dlBtn) dlBtn.disabled = false;
      return;
    }

    if (wrap) wrap.hidden = false;
    const pct = Math.max(0, Math.min(100, Number(job.percent || 0)));
    if (bar) bar.style.width = `${pct}%`;

    if (job.status === 'downloading') {
      if (dlBtn) dlBtn.disabled = true;
      if (restartBox) restartBox.hidden = true;
      if (textEl) {
        const mbPart = job.total_mb > 0
          ? `${job.downloaded_mb} MB / ${job.total_mb} MB (${pct.toFixed(0)}%)`
          : `${job.downloaded_mb} MB…`;
        textEl.textContent = `⏳ جارٍ تنزيل النسخة ${job.version || ''} — ${mbPart}`;
      }
      if (speedEl) {
        speedEl.textContent = job.speed_mbps > 0 ? `${job.speed_mbps} MB/s` : '';
      }
    } else if (job.status === 'ready') {
      if (dlBtn) dlBtn.disabled = false;
      if (bar) bar.style.width = '100%';
      if (textEl) {
        textEl.textContent = `✅ اكتمل تنزيل النسخة ${job.version || ''} في مجلد التنزيلات (${job.filename || ''})`;
      }
      if (speedEl) speedEl.textContent = '100%';
      if (restartBox) restartBox.hidden = false;
    } else if (job.status === 'error') {
      if (dlBtn) dlBtn.disabled = false;
      if (restartBox) restartBox.hidden = true;
      if (textEl) textEl.textContent = `❌ ${job.error || 'تعذر تنزيل التحديث'}`;
      if (speedEl) speedEl.textContent = '';
    }
  }

  async function checkAppUpdate(force = false) {
    try {
      const res = await fetch(`/api/app-update/check?force=${force ? 1 : 0}`, { cache: 'no-store' });
      if (!res.ok) return null;
      const data = await res.json();
      _appUpdateInfo = data;
      _paintAppUpdateHeaderBadge(data);
      const modal = document.getElementById('appUpdateModal');
      if (modal && modal.classList.contains('open')) {
        _renderAppUpdateModal(data);
      }
      return data;
    } catch (_) {
      return null;
    }
  }

  async function openAppUpdateModal() {
    const modal = document.getElementById('appUpdateModal');
    if (!modal) return;
    modal.style.display = 'flex';
    modal.classList.add('active', 'open');
    if (window.refreshLucideIcons) window.refreshLucideIcons();
    if (_appUpdateInfo) _renderAppUpdateModal(_appUpdateInfo);
    const fresh = await checkAppUpdate(true);
    if (fresh) _renderAppUpdateModal(fresh);
  }

  function closeAppUpdateModal() {
    const modal = document.getElementById('appUpdateModal');
    if (!modal) return;
    modal.classList.remove('active', 'open');
    modal.style.display = 'none';
  }

  function openAppUpdateChangelogPage() {
    const url = (_appUpdateInfo && _appUpdateInfo.downloads_page_url) || 'https://almoghni.ai/#downloads';
    window.open(url, '_blank', 'noopener');
  }

  function _startAppUpdatePoll() {
    if (_appUpdatePollTimer) clearInterval(_appUpdatePollTimer);
    _appUpdatePollTimer = setInterval(async () => {
      try {
        const res = await fetch('/api/app-update/download-status', { cache: 'no-store' });
        if (!res.ok) return;
        const data = await res.json();
        const job = data && data.download;
        if (!job) return;
        _paintDownloadProgress(job);
        if (job.status === 'ready' || job.status === 'error' || job.status === 'idle') {
          clearInterval(_appUpdatePollTimer);
          _appUpdatePollTimer = null;
        }
      } catch (_) { /* ignore transient */ }
    }, 450);
  }

  async function startAppUpdateDownload() {
    const dlBtn = document.getElementById('appUpdateDownloadBtn');
    const wrap = document.getElementById('appUpdateProgressWrap');
    const textEl = document.getElementById('appUpdateProgressText');
    if (dlBtn) dlBtn.disabled = true;
    if (wrap) wrap.hidden = false;
    if (textEl) textEl.textContent = '⏳ جارٍ تجهيز تنزيل النسخة المتوافقة مع نظامك…';

    try {
      const res = await fetch('/api/app-update/download', { method: 'POST' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر بدء التنزيل');
      if (data.download) _paintDownloadProgress(data.download);
      _startAppUpdatePoll();
    } catch (err) {
      if (dlBtn) dlBtn.disabled = false;
      if (textEl) textEl.textContent = `❌ ${err.message || err}`;
    }
  }

  async function applyAppUpdateAndRestart() {
    const btn = document.getElementById('appUpdateRestartBtn');
    const msgEl = document.getElementById('appUpdateRestartMsg');
    const prevVer = (_appUpdateInfo && _appUpdateInfo.current_version) || '';
    if (btn) btn.disabled = true;
    if (msgEl) msgEl.textContent = '⏳ جارٍ تثبيت النسخة الجديدة وإعادة تشغيل تطبيق المغني…';
    try {
      const res = await fetch('/api/app-update/apply-restart', { method: 'POST' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر بدء إعادة التشغيل');
      if (msgEl) {
        msgEl.textContent = `✅ ${data.message || 'جارٍ إعادة تشغيل تطبيق المغني بالنسخة الجديدة…'}`;
      }
      // مراقبة عودة الخادم بالنسخة الجديدة وإعادة تحميل الصفحة تلقائيًا (في حال الفتح عبر المتصفح)
      let sawDown = false;
      let tries = 0;
      const pollReconnect = async () => {
        tries += 1;
        try {
          const chk = await fetch(`/api/app-update/check?force=0&_t=${Date.now()}`, { cache: 'no-store' });
          if (chk.ok) {
            const info = await chk.json();
            const cur = (info && info.current_version) || '';
            if (sawDown || (cur && prevVer && cur !== prevVer)) {
              window.location.replace(`${window.location.pathname}?updated=${Date.now()}`);
              return;
            }
          } else {
            sawDown = true;
          }
        } catch (_) {
          sawDown = true;
        }
        if (tries < 45) {
          setTimeout(pollReconnect, 1500);
        } else {
          window.location.reload();
        }
      };
      setTimeout(pollReconnect, 3000);
    } catch (err) {
      if (btn) btn.disabled = false;
      if (msgEl) msgEl.textContent = `❌ ${err.message || err}`;
    }
  }

  // =========================================================================
  // 2) أيقونة النماذج الجديدة في OpenRouter (#newModelsHeaderBtn / #newModelsModal)
  // =========================================================================
  function _paintNewModelsHeaderBadge(count) {
    const btn = document.getElementById('newModelsHeaderBtn');
    const badge = document.getElementById('newModelsBadge');
    const n = Math.max(0, Number(count || 0));
    if (badge) {
      badge.hidden = n <= 0;
      badge.textContent = n > 99 ? '99+' : String(n);
    }
    if (btn) {
      btn.classList.toggle('has-new-models', n > 0);
      btn.title = n > 0
        ? `نماذج جديدة في OpenRouter (${n}) — انقر لعرض بطاقاتها`
        : 'رادار النماذج الجديدة في OpenRouter (فحص تلقائي كل ساعتين)';
    }
  }

  function _buildNewModelCardHtml(m) {
    const id = String(m.id || '');
    const arName = m.arabic_name || m.name || id;
    const origName = m.name || id;
    const pricing = m.pricing || {};
    const prompt = _moneyPer1M(pricing.prompt_per_1m);
    const completion = _moneyPer1M(pricing.completion_per_1m);
    const ctx = m.context_length
      ? `${Number(m.context_length).toLocaleString('en-US')} توكن`
      : 'غير محدد';
    const cachedAbout = m.description_ar || _arAboutCache[id] || '';
    const dateStr = _formatCreatedDate(m.created);
    const isNew = !!m.is_new;

    return `
      <article class="new-model-work-card" data-new-model-id="${_esc(id)}">
        <div class="new-model-card-top">
          <div class="model-hover-kicker">بطاقة النموذج</div>
          <div class="new-model-card-tags">
            ${dateStr ? `<span class="new-model-date-tag">${_esc(dateStr)}</span>` : ''}
            ${isNew ? '<span class="new-model-fresh-tag">جديد ✨</span>' : '<span class="new-model-recent-tag">حديث الإضافة</span>'}
          </div>
        </div>
        <div class="model-hover-title">${_esc(arName)}</div>
        <div class="model-hover-id" dir="ltr">${_esc(id)}${origName && origName !== id ? ` · ${_esc(origName)}` : ''}</div>
        <div class="model-hover-about-label">ماذا يفعل هذا النموذج</div>
        <p class="model-hover-about" data-about-for="${_esc(id)}">${cachedAbout ? _esc(cachedAbout) : 'جارٍ جلب وصف النموذج بالعربية…'}</p>
        <div class="model-hover-stats">
          <div><span>سعر الإدخال</span><strong>${_esc(prompt)}</strong></div>
          <div><span>سعر الإخراج</span><strong>${_esc(completion)}</strong></div>
          <div><span>طول السياق</span><strong>${_esc(ctx)}</strong></div>
        </div>
      </article>
    `;
  }

  async function _hydrateNewModelsArabicAbout(models) {
    for (const m of models) {
      const id = String((m && m.id) || '');
      if (!id) continue;
      if (m.description_ar || _arAboutCache[id]) {
        _arAboutCache[id] = m.description_ar || _arAboutCache[id];
        continue;
      }
      try {
        const res = await fetch('/api/openrouter/model-about?model_id=' + encodeURIComponent(id));
        if (!res.ok) throw new Error('no-about');
        const data = await res.json();
        const desc = (data && data.description) ? String(data.description).trim() : '';
        if (desc) {
          _arAboutCache[id] = desc;
          if (typeof window !== 'undefined' && window.modelAboutArCache) {
            window.modelAboutArCache[id] = desc;
          }
          const node = document.querySelector(`[data-about-for="${CSS.escape(id)}"]`);
          if (node) node.textContent = desc;
        }
      } catch (_) {
        const node = document.querySelector(`[data-about-for="${CSS.escape(id)}"]`);
        if (node && node.textContent.includes('جارٍ جلب')) {
          node.textContent = 'نموذج حديث متاح عبر OpenRouter، لم يُنشر له وصف تفصيلي مترجم بعد.';
        }
      }
    }
  }

  function _renderNewModelsModal(models, hadUnseen) {
    const listEl = document.getElementById('newModelsScrollList');
    const subEl = document.getElementById('newModelsSubtitle');
    if (subEl) {
      const tStr = _formatTimeAgo(_newModelsState.last_checked_at);
      subEl.textContent = hadUnseen
        ? `تم اكتشاف ${models.length} نموذج جديد في OpenRouter · آخر فحص: ${tStr} (فحص تلقائي كل ساعتين)`
        : `لا توجد نماذج جديدة غير مقروءة — عرض أحدث النماذج المضافة على OpenRouter · آخر فحص: ${tStr}`;
    }
    if (!listEl) return;
    if (!models || !models.length) {
      listEl.innerHTML = '<div class="new-models-empty">لا توجد نماذج جديدة مرصودة حاليًا. اضغط «فحص الآن» لتحديث القائمة من OpenRouter.</div>';
      return;
    }
    listEl.innerHTML = models.map(_buildNewModelCardHtml).join('');
    _hydrateNewModelsArabicAbout(models);
  }

  async function checkNewOpenRouterModels(force = false) {
    try {
      const res = await fetch(`/api/openrouter/new-models?force=${force ? 1 : 0}`, { cache: 'no-store' });
      if (!res.ok) return null;
      const data = await res.json();
      _newModelsState = {
        unseen_count: Number(data.unseen_count || 0),
        unseen_models: Array.isArray(data.unseen_models) ? data.unseen_models : [],
        recent_models: Array.isArray(data.recent_models) ? data.recent_models : [],
        last_checked_at: Number(data.last_checked_at || 0),
      };
      _paintNewModelsHeaderBadge(_newModelsState.unseen_count);
      return _newModelsState;
    } catch (_) {
      return null;
    }
  }

  async function openNewModelsModal() {
    const modal = document.getElementById('newModelsModal');
    if (!modal) return;

    // 1. عند الضغط على الأيقونة يختفي الإشعار فورًا
    const unseenNow = Array.isArray(_newModelsState.unseen_models) ? _newModelsState.unseen_models.slice() : [];
    const hadUnseen = unseenNow.length > 0;
    _paintNewModelsHeaderBadge(0);

    modal.style.display = 'flex';
    modal.classList.add('active', 'open');
    if (window.refreshLucideIcons) window.refreshLucideIcons();

    if (hadUnseen) {
      _newModelsDisplayBatch = unseenNow;
      _renderNewModelsModal(_newModelsDisplayBatch, true);
      // تعليمها كمقروءة على السيرفر وإخفاء شارة العدد نهائيًا
      _newModelsState.unseen_count = 0;
      _newModelsState.unseen_models = [];
      fetch('/api/openrouter/new-models/mark-seen', { method: 'POST' }).catch(() => {});
    } else {
      const fallbackList = Array.isArray(_newModelsState.recent_models) && _newModelsState.recent_models.length
        ? _newModelsState.recent_models
        : [];
      if (fallbackList.length) {
        _newModelsDisplayBatch = fallbackList;
        _renderNewModelsModal(_newModelsDisplayBatch, false);
      } else {
        const listEl = document.getElementById('newModelsScrollList');
        if (listEl) listEl.innerHTML = '<div class="new-models-empty">⏳ جارٍ جلب أحدث النماذج من OpenRouter…</div>';
        const fresh = await checkNewOpenRouterModels(false);
        const items = (fresh && fresh.unseen_models && fresh.unseen_models.length)
          ? fresh.unseen_models
          : ((fresh && fresh.recent_models) || []);
        const freshHadUnseen = !!(fresh && fresh.unseen_models && fresh.unseen_models.length);
        if (freshHadUnseen) {
          _paintNewModelsHeaderBadge(0);
          _newModelsState.unseen_count = 0;
          _newModelsState.unseen_models = [];
          fetch('/api/openrouter/new-models/mark-seen', { method: 'POST' }).catch(() => {});
        }
        _newModelsDisplayBatch = items;
        _renderNewModelsModal(items, freshHadUnseen);
      }
    }
  }

  async function refreshNewModelsNow() {
    const icon = document.getElementById('newModelsRefreshIcon');
    if (icon) icon.style.animation = 'spin 0.8s linear infinite';
    try {
      const fresh = await checkNewOpenRouterModels(true);
      if (!fresh) return;
      const hadUnseen = fresh.unseen_models && fresh.unseen_models.length > 0;
      const items = hadUnseen ? fresh.unseen_models : (fresh.recent_models || []);
      if (hadUnseen) {
        _paintNewModelsHeaderBadge(0);
        _newModelsState.unseen_count = 0;
        _newModelsState.unseen_models = [];
        fetch('/api/openrouter/new-models/mark-seen', { method: 'POST' }).catch(() => {});
      }
      _newModelsDisplayBatch = items;
      _renderNewModelsModal(items, hadUnseen);
    } finally {
      if (icon) icon.style.animation = '';
    }
  }

  function closeNewModelsModal() {
    const modal = document.getElementById('newModelsModal');
    if (!modal) return;
    modal.classList.remove('active', 'open');
    modal.style.display = 'none';
  }

  // تصدير الدوال العامة للواجهة
  window.openAppUpdateModal = openAppUpdateModal;
  window.closeAppUpdateModal = closeAppUpdateModal;
  window.openAppUpdateChangelogPage = openAppUpdateChangelogPage;
  window.startAppUpdateDownload = startAppUpdateDownload;
  window.applyAppUpdateAndRestart = applyAppUpdateAndRestart;
  window.checkAppUpdate = checkAppUpdate;

  window.openNewModelsModal = openNewModelsModal;
  window.closeNewModelsModal = closeNewModelsModal;
  window.refreshNewModelsNow = refreshNewModelsNow;
  window.checkNewOpenRouterModels = checkNewOpenRouterModels;

  // فحص عند كل تشغيل لتطبيق المغني + كل ساعتين تلقائيًا
  document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
      checkAppUpdate(false);
      checkNewOpenRouterModels(false);
    }, 1500);
    setInterval(() => {
      checkAppUpdate(true);
      checkNewOpenRouterModels(true);
    }, TWO_HOURS_MS);
  });
})();
