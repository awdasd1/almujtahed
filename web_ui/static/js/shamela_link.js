// ربط المكتبة الشاملة المحلية: كشف، إحصاء، استيراد بخلفية وتقدّم.
let _shamelaPoll = null;

/* رسم حالة وظيفة الاستيراد وحدها — خفيف، يُستدعى من الاستطلاع السريع
   (/api/shamela/job) دون إعادة تعداد المكتبة الثقيل كل مرة. */
function _renderShamelaJob(job) {
  const prog = document.getElementById('shamelaImportProgress');
  const btn = document.getElementById('shamelaImportBtn');
  if (!prog) return;
  job = job || {};
  if (btn) btn.disabled = !!job.running;
  if (job.watching && !job.running) {
    prog.style.display = '';
    prog.textContent = '👀 نراقب تطبيق الشاملة: نزّل الكتب الناقصة هناك وستُستورد هنا تلقائيًا فور وصولها.';
    _startShamelaPoll();
  }
  if (job.running) {
    prog.style.display = '';
    const elapsed = job.started_at ? Math.max(0, Math.round(Date.now() / 1000 - job.started_at)) : 0;
    const el = elapsed >= 60 ? `${Math.floor(elapsed / 60)} د ${elapsed % 60} ث` : `${elapsed} ث`;
    let msg;
    if (job.stage === 'mirror') {
      msg = job.of
        ? `جارٍ الاستيراد (١ من ٢) — بناء مرآة الشاملة الداخلية: ملف ${Number(job.i).toLocaleString('ar')} من ${Number(job.of).toLocaleString('ar')} (${Math.min(100, Math.round(100 * job.i / job.of))}٪) · منذ ${el}`
        : `جارٍ الاستيراد (١ من ٢) — فحص ملفات الشاملة لبناء مرآتها الداخلية… · منذ ${el}`;
    } else if (job.stage === 'scan' && job.of) {
      const pct = Math.min(100, Math.round(100 * job.i / job.of));
      msg = `جارٍ الاستيراد — فحص فهرس الشاملة: ${Number(job.i).toLocaleString('ar')} من ${Number(job.of).toLocaleString('ar')} صفحة (${pct}٪) · منذ ${el}`;
    } else if (job.stage === 'book' && job.of) {
      msg = `جارٍ الاستيراد — تحويل كتاب ${job.i} من ${job.of}: ${job.title || ''} · منذ ${el}`;
    } else if (job.stage === 'register') {
      msg = job.of
        ? `جارٍ الاستيراد (٢ من ٢) — تسجيل كتب الشاملة في المكتبة: ${Number(job.i).toLocaleString('ar')} من ${Number(job.of).toLocaleString('ar')} كتابًا · منذ ${el}`
        : `جارٍ الاستيراد (٢ من ٢) — تسجيل كتب الشاملة الجديدة في المكتبة (بلا تحويل — تُستخرج عند أول لمس)… · منذ ${el}`;
    } else if (job.stage === 'install_jpype') {
      msg = 'جارٍ الاستيراد — تجهيز قارئ فهرس الشاملة (مرة واحدة)…';
    } else if (job.stage === 'indexed') {
      msg = 'جارٍ الاستيراد — اكتمل الفحص، يبدأ التحويل…';
    } else {
      msg = `جارٍ الاستيراد — يبدأ فحص فهرس الشاملة عندك… · منذ ${el}`;
    }
    prog.innerHTML = `<div>${msg}</div><div style="height:6px;background:var(--border-subtle,#ddd);border-radius:4px;margin-top:6px;overflow:hidden;"><div style="height:100%;width:${job.of ? Math.min(100, Math.round(100 * job.i / job.of)) : 4}%;background:#0e7a5f;transition:width .6s;"></div></div>`;
    _startShamelaPoll();
  } else if (job.stage === 'done' && job.report) {
    prog.style.display = '';
    const rep = job.report;
    prog.textContent = rep.registered !== undefined
      ? `✅ اكتمل الاستيراد: مرآة الشاملة الداخلية محدّثة (فُحص ${Number(rep.mirror_scanned || 0).toLocaleString('ar')} ملفًا${rep.mirror_copied ? `، نُسخ ${Number(rep.mirror_copied).toLocaleString('ar')} جديد/محدّث` : ''})، وسُجّل ${Number(rep.registered || 0).toLocaleString('ar')} كتابًا جديدًا — تُستخرج نصوصها تلقائيًا عند أول بحث أو قراءة فيها.`
      : `اكتمل آخر استيراد: ${rep.converted ? rep.converted.length : 0} كتابًا (${Number(rep.pages || 0).toLocaleString('ar')} صفحة).`;
  } else if (job.stage === 'error') {
    prog.style.display = '';
    prog.textContent = 'تعذّر الاستيراد: ' + (job.error || '');
  } else if (!job.watching) {
    prog.style.display = 'none';
  }
}

async function loadShamelaStatus() {
  const badge = document.getElementById('shamelaLinkBadge');
  const text = document.getElementById('shamelaLinkText');
  const btn = document.getElementById('shamelaImportBtn');
  const prog = document.getElementById('shamelaImportProgress');
  if (!badge) return;
  try {
    const r = await fetch('/api/shamela/status');
    const st = await r.json();
    _applyShamelaPathUi(st);
    if (!st.found) {
      badge.textContent = 'غير موجود';
      text.textContent = st.message || 'لم يُعثر على تطبيق المكتبة الشاملة الجديد على هذا الجهاز. تبقى مكتبة المغني المدمجة هي المصدر.';
      btn.style.display = 'none';
      return;
    }
    badge.textContent = 'موجود ✓';
    const lines = [
      st.shamela_root ? `<span dir="ltr" style="unicode-bidi: embed;">📂 ${st.shamela_root}</span>` : '',
      st.library_source === 'shamela'
        ? '📚 مصدر مكتبة البحث الحالي: <b>الشاملة المثبتة على جهازك</b> (النسخ المستوردة منها) — والنسخة المدمجة محفوظة احتياطًا للرجوع.'
        : '📚 مصدر مكتبة البحث الحالي: النسخة المدمجة في التطبيق.',
      `تطبيق الشاملة مثبّت: كتالوجه ${Number(st.catalog_total).toLocaleString('ar')} كتابًا، المنزّل منه فعليًا ${Number(st.downloaded).toLocaleString('ar')} كتابًا${st.downloaded < st.catalog_total ? ' (ينزّل الباقي عند الطلب)' : ''}.`,
      `من المنزّل: ${Number(st.downloaded_in_our_library).toLocaleString('ar')} موجود أصلًا في مكتبة المغني، و${Number(st.importable_new).toLocaleString('ar')} جديد قابل للاستيراد، والمستورَد سابقًا ${Number(st.imported).toLocaleString('ar')}.`
    ];
    if (st.downloaded < st.catalog_total) {
      lines.push(`المكتبة عندك في الشاملة ناقصة (${Number(st.missing_from_shamela_downloads).toLocaleString('ar')} كتاب غير منزّل): الأفضل إكمال تنزيل ما تحتاجه داخل تطبيق الشاملة ثم استيراده هنا، أو الاعتماد على مكتبة المغني المدمجة الكاملة.`);
    } else {
      lines.push('مكتبة الشاملة عندك مكتملة التنزيل — كل كتاب فيها متاح للاستيراد فورًا.');
    }
    if (st.advice) lines.push(st.advice);
    text.innerHTML = lines.map((s) => `<div>${s}</div>`).join('');
    btn.style.display = st.importable_new > 0 ? '' : 'none';
    const cbtn = document.getElementById('shamelaCompleteBtn');
    if (cbtn) cbtn.style.display = st.missing_from_shamela_downloads > 0 ? '' : 'none';
    _renderShamelaJob(st.job || {});
  } catch (e) {
    badge.textContent = 'تعذّر الفحص';
  }
}

function _startShamelaPoll() {
  if (_shamelaPoll) return;
  _shamelaPoll = setInterval(async () => {
    try {
      const r = await fetch('/api/shamela/job');
      const st = await r.json();
      const job = st.job || {};
      _renderShamelaJob(job);
      if (!job.running) {
        clearInterval(_shamelaPoll);
        _shamelaPoll = null;
        loadShamelaStatus();
      }
    } catch (e) { /* نبقى نستطلع */ }
  }, 1500);
}

async function startShamelaImport() {
  const btn = document.getElementById('shamelaImportBtn');
  const prog = document.getElementById('shamelaImportProgress');
  btn.disabled = true;
  if (prog) {
    prog.style.display = '';
    prog.textContent = '⏳ بدأ الاستيراد — نبني مرآة الشاملة الداخلية ثم نسجّل كتبها، وسيظهر التقدم هنا…';
  }
  try {
    const r = await fetch('/api/shamela/import', { method: 'POST' });
    const st = await r.json();
    if (!st.ok && !(st.message || '').includes('جارٍ')) {
      alert(st.message || 'تعذّر بدء الاستيراد');
      if (prog) prog.style.display = 'none';
      btn.disabled = false;
      return;
    }
    _startShamelaPoll();
    loadShamelaStatus();
  } catch (e) {
    alert('تعذّر بدء الاستيراد');
    if (prog) prog.style.display = 'none';
    btn.disabled = false;
  }
}

async function startShamelaComplete() {
  try {
    const r = await fetch('/api/shamela/complete', { method: 'POST' });
    const st = await r.json();
    alert(st.message || 'فُتح تطبيق الشاملة.');
    _startShamelaPoll();
    loadShamelaStatus();
  } catch (e) {
    alert('تعذّر فتح الشاملة — افتحها يدويًا ونزّل ما تحتاجه، ثم اضغط «استيراد الكتب المنزّلة».');
  }
}

function _applyShamelaPathUi(st) {
  const input = document.getElementById('shamelaPathInput');
  const clearBtn = document.getElementById('shamelaPathClearBtn');
  if (!input) return;
  if (document.activeElement !== input) {
    input.value = st.custom_root || st.shamela_root || '';
  }
  if (clearBtn) clearBtn.style.display = st.custom_root ? '' : 'none';
}

function _pickFolderNative(promptText) {
  /* منتقي مجلد أصلي: جسر الماك الجاهز، أو جسر ويندوز (WebView2)،
     وnull إن فتح المستخدم الواجهة من متصفح عادي بلا جسر. */
  if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.almoghni
      && typeof chooseNativeFolder === 'function') {
    return chooseNativeFolder(promptText);
  }
  if (window.chrome && window.chrome.webview) {
    return new Promise((resolve) => {
      const handler = (e) => {
        try {
          const d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data;
          if (d && 'almoghniFolder' in d) {
            window.chrome.webview.removeEventListener('message', handler);
            resolve(d.almoghniFolder || '');
          }
        } catch (_) { /* رسائل أخرى */ }
      };
      window.chrome.webview.addEventListener('message', handler);
      window.chrome.webview.postMessage(JSON.stringify({ action: 'chooseFolder', prompt: promptText }));
      setTimeout(() => {
        window.chrome.webview.removeEventListener('message', handler);
        resolve('');
      }, 180000);
    });
  }
  return Promise.resolve(null);
}

async function browseShamelaPath() {
  const input = document.getElementById('shamelaPathInput');
  const picked = await _pickFolderNative('اختر مجلد المكتبة الشاملة — المجلد الذي يحتوي مجلد database');
  if (picked === null) {
    if (input) { input.focus(); input.select(); }
    if (typeof showToast === 'function') showToast('الاستعراض الأصلي متاح داخل التطبيق؛ هنا الصق المسار يدويًا');
    return;
  }
  if (!picked) return; // ألغي الاختيار
  if (input) input.value = picked;
  saveShamelaPath();
}

async function saveShamelaPath() {
  const input = document.getElementById('shamelaPathInput');
  const note = document.getElementById('shamelaPathNote');
  const path = (input?.value || '').trim();
  if (!path) { alert('الصق مسار مجلد الشاملة أولًا.'); return; }
  try {
    const r = await fetch('/api/shamela/path', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path })
    });
    const res = await r.json();
    if (!res.ok) { alert(res.message || 'المسار غير صالح.'); return; }
    if (note) note.textContent = `✅ ${res.message} — أعدنا الفحص والمزامنة على هذا الأساس.`;
    if (typeof showToast === 'function') showToast('تم حفظ مسار الشاملة والتحقق منه');
    loadShamelaStatus();
  } catch (e) {
    alert('تعذّر حفظ المسار.');
  }
}

async function clearShamelaPath() {
  try {
    await fetch('/api/shamela/path', { method: 'DELETE' });
    const input = document.getElementById('shamelaPathInput');
    if (input) input.value = '';
    if (typeof showToast === 'function') showToast('أُلغي المسار اليدوي — عاد الكشف الافتراضي');
    loadShamelaStatus();
  } catch (e) { /* تجاهل */ }
}

// ── بطاقة المكتبة الشاملة السحابية (Remote Shamela MCP — عنوان مدمج ومخفي) ──
let _lastRemoteShamelaMode = 'off';

function _formatRemoteModeShort(mode) {
  if (mode === 'remote_only') return 'سحابي نشط';
  if (mode === 'hybrid') return 'هجين نشط';
  return 'محلي فقط';
}

function _applyRemoteShamelaConnectionUI(connected, { mode, latency_ms, books_indexed, error } = {}) {
  const badge = document.getElementById('remoteShamelaBadge');
  const noteEl = document.getElementById('remoteShamelaStatusNote');
  const curMode = mode || document.getElementById('remoteShamelaMode')?.value || _lastRemoteShamelaMode || 'off';
  _lastRemoteShamelaMode = curMode;

  if (badge) {
    if (connected) {
      const modeTag = _formatRemoteModeShort(curMode);
      badge.textContent = `متصل ⚡ · ${modeTag}`;
      badge.style.background = '#e6f6ee';
      badge.style.color = '#0b6b43';
    } else {
      badge.textContent = 'انقطع الاتصال ⚠️';
      badge.style.background = '#fee2e2';
      badge.style.color = '#b42318';
    }
  }

  if (noteEl && (latency_ms !== undefined || error !== undefined)) {
    if (connected) {
      const bks = Number(books_indexed || 0);
      const bksText = bks > 0 ? ` · ${bks.toLocaleString('en-US')} كتاب مفهرس` : '';
      const msText = latency_ms ? ` (${latency_ms} مللي ثانية)` : '';
      noteEl.style.color = '#0b6b43';
      noteEl.textContent = `✅ اتصال سليم ومشفّر بسيرفر المغني السحابي${msText}${bksText} · قراءة فقط بلا تسجيل استعلامات.`;
    } else {
      noteEl.style.color = '#b42318';
      noteEl.textContent = `⚠️ تعذر الاتصال بسيرفر المغني السحابي: ${error || 'تحقق من اتصال الإنترنت ثم أعد المحاولة'}${latency_ms ? ` (${latency_ms}ms)` : ''}.`;
    }
  }
}

window._syncRemoteShamelaCloudStatus = function (cloud) {
  if (!cloud || typeof cloud !== 'object') return;
  _applyRemoteShamelaConnectionUI(!!cloud.connected, {
    mode: cloud.mode,
    latency_ms: cloud.latency_ms,
    books_indexed: cloud.books_indexed,
    error: cloud.connected ? undefined : (cloud.error || 'فقد الاتصال بالسيرفر'),
  });
};

async function loadRemoteShamelaConfig() {
  const card = document.getElementById('remoteShamelaCard');
  if (!card) return;
  const modeEl = document.getElementById('remoteShamelaMode');
  try {
    const r = await fetch('/api/remote-shamela/config');
    if (!r.ok) return;
    const cfg = await r.json();
    _lastRemoteShamelaMode = cfg.mode || 'off';
    if (modeEl && cfg.mode) modeEl.value = cfg.mode;
    await testRemoteShamelaConnection(true);
  } catch (e) {
    _applyRemoteShamelaConnectionUI(false, { error: 'تعذر قراءة حالة الاتصال' });
  }
}

async function saveRemoteShamelaConfig() {
  const mode = (document.getElementById('remoteShamelaMode')?.value || 'off').trim();
  const noteEl = document.getElementById('remoteShamelaStatusNote');
  try {
    const r = await fetch('/api/remote-shamela/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode }),
    });
    const res = await r.json();
    if (!r.ok) {
      if (noteEl) {
        noteEl.style.color = '#b42318';
        noteEl.textContent = `❌ تعذّر الحفظ: ${res.detail || 'خطأ غير معروف'}`;
      }
      return;
    }
    _lastRemoteShamelaMode = res.mode || mode;
    if (typeof showToast === 'function') showToast('تم حفظ وتفعيل وضع الاتصال السحابي بنجاح');
    await testRemoteShamelaConnection(false);
    if (typeof window.fetchServerHealth === 'function') window.fetchServerHealth(false);
  } catch (e) {
    if (noteEl) {
      noteEl.style.color = '#b42318';
      noteEl.textContent = '❌ تعذّر الاتصال بالخادم المحلي لحفظ الإعدادات.';
    }
  }
}

async function testRemoteShamelaConnection(silent = false) {
  const noteEl = document.getElementById('remoteShamelaStatusNote');
  if (!silent && noteEl) {
    noteEl.style.color = 'var(--text-muted)';
    noteEl.textContent = '⏳ جارٍ فحص الاتصال بسيرفر المغني السحابي…';
  }
  try {
    const r = await fetch('/api/remote-shamela/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    const res = await r.json();
    const ok = !!res.ok;
    const h = res.health || {};
    _applyRemoteShamelaConnectionUI(ok, {
      mode: res.mode || _lastRemoteShamelaMode,
      latency_ms: res.latency_ms,
      books_indexed: h.books_indexed,
      error: ok ? undefined : (res.error || res.auth_error || 'انقطع الاتصال بسيرفر المغني السحابي'),
    });
    // مزامنة الأيقونة العلوية وبطاقة صحة الموارد فورًا
    if (typeof window._applyCloudServerHealthIndicators === 'function') {
      window._applyCloudServerHealthIndicators({
        connected: ok,
        color: ok ? 'green' : 'red',
        label: ok ? 'متصل بسيرفر المغني السحابي' : 'انقطع الاتصال بسيرفر المغني السحابي',
        latency_ms: res.latency_ms || 0,
        books_indexed: h.books_indexed || 0,
        mode: res.mode || _lastRemoteShamelaMode,
        mode_label: res.mode_label || _formatRemoteModeShort(res.mode || _lastRemoteShamelaMode),
        error: ok ? '' : (res.error || res.auth_error || 'تعذر الوصول إلى السيرفر'),
      });
    }
  } catch (e) {
    _applyRemoteShamelaConnectionUI(false, { error: 'فشل فحص الاتصال بسيرفر المغني السحابي' });
    if (typeof window._applyCloudServerHealthIndicators === 'function') {
      window._applyCloudServerHealthIndicators({
        connected: false,
        color: 'red',
        label: 'انقطع الاتصال بسيرفر المغني السحابي',
        latency_ms: 0,
        books_indexed: 0,
        mode: _lastRemoteShamelaMode,
        mode_label: _formatRemoteModeShort(_lastRemoteShamelaMode),
        error: 'فشل فحص الاتصال بالخادم',
      });
    }
  }
}

document.addEventListener('DOMContentLoaded', () => {
  loadShamelaStatus();
  loadRemoteShamelaConfig();
});
