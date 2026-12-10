/* ============================================================================
 * مقارنة الأبحاث والتحكيم العلمي البصري بين إجابتين كاملتين (v1.15.35)
 * - خيار «مقارنة» تحت كل بحث كامل (يُستبعد: الاستدراك، التعليق المختصر، المشجرات، الجدولة، الوسائط)
 * - لا يظهر زر «قارن الآن» عند تفعيل إجابة واحدة، ويظهر فور تفعيل إجابة كاملة ثانية
 * - نافذة اختيار نموذج التحكيم بقائمة منسدلة وفلتر وبطاقة تعريف مثل تبويب المحادثات
 * - نافذة مقارنة متكاملة: قسم الإحصاءات + رسوم ECharts + قسم النقد المفصّل + النتيجة النهائية
 * ============================================================================ */

(function () {
  'use strict';

  const STORAGE_KEY = 'almoghni_research_compare_sel_v1';
  const REPORTS_STORAGE_KEY = 'almoghni_rc_saved_reports_v1';
  const COLOR_A = '#0f766e';       // زمردي داكن للبحث «أ»
  const COLOR_A_LIGHT = '#14b8a6';
  const COLOR_B = '#7c3aed';       // بنفسجي ملكي للبحث «ب»
  const COLOR_B_LIGHT = '#a78bfa';
  const COLOR_GOLD = '#d97706';

  let _rcSelection = _loadSelection();
  let _rcSavedReports = _loadSavedReports();
  let _rcCharts = [];
  let _rcPickerModel = '';
  let _rcPickerProvider = 'all';
  let _rcPickerQuery = '';
  let _rcLastReport = null;
  let _rcLastPairKeys = null;
  let _rcMergeModel = 'anthropic/claude-opus-5.5';
  let _rcMergeProvider = 'all';
  let _rcMergeQuery = '';

  function _loadSavedReports() {
    try {
      const raw = localStorage.getItem(REPORTS_STORAGE_KEY);
      const obj = raw ? JSON.parse(raw) : {};
      return (obj && typeof obj === 'object' && !Array.isArray(obj)) ? obj : {};
    } catch (_) {
      return {};
    }
  }

  function _persistSavedReports() {
    try {
      // نحتفظ بآخر 12 مقارنة محفوظة لعدم تضخم التخزين المحلي
      const entries = Object.entries(_rcSavedReports)
        .sort((a, b) => String((b[1] && b[1].savedAt) || '').localeCompare(String((a[1] && a[1].savedAt) || '')))
        .slice(0, 12);
      const trimmed = {};
      entries.forEach(([k, v]) => { trimmed[k] = v; });
      _rcSavedReports = trimmed;
      localStorage.setItem(REPORTS_STORAGE_KEY, JSON.stringify(_rcSavedReports));
    } catch (_) {}
  }

  function _makePairKey(keyA, keyB) {
    return [String(keyA || ''), String(keyB || '')].sort().join('||');
  }

  function _saveCompareReport(recA, recB, reportData) {
    const kA = String((recA && recA.key) || '');
    const kB = String((recB && recB.key) || '');
    const pk = _makePairKey(kA, kB);
    const entry = {
      pairKey: pk,
      keyA: kA,
      keyB: kB,
      savedAt: new Date().toISOString(),
      data: reportData,
    };
    _rcSavedReports[pk] = entry;
    _persistSavedReports();

    // حفظ نسخة داخل الجلسة الحالية في قاعدة البيانات كذلك لتبقى بعد إعادة تشغيل التطبيق
    try {
      const sess = _getCurrentSession((recA && recA.chatId) || (recB && recB.chatId));
      if (sess) {
        if (!sess.research_comparisons || typeof sess.research_comparisons !== 'object') {
          sess.research_comparisons = {};
        }
        sess.research_comparisons[pk] = entry;
        if (typeof saveChatSessions === 'function') saveChatSessions();
        if (typeof buildChatTimeline === 'function') buildChatTimeline(sess);
      }
    } catch (_) {}
    return entry;
  }

  function _getAllSavedEntries(session) {
    const merged = Object.assign({}, _rcSavedReports);
    if (session && session.research_comparisons && typeof session.research_comparisons === 'object') {
      Object.entries(session.research_comparisons).forEach(([k, v]) => {
        if (v && v.data) merged[k] = v;
      });
    }
    return merged;
  }

  function _findSavedReportForButton(msgKey, session, isSel, count) {
    const all = _getAllSavedEntries(session);
    if (isSel && count === 2 && _rcSelection[0] && _rcSelection[1]) {
      const exactPk = _makePairKey(_rcSelection[0].key, _rcSelection[1].key);
      if (all[exactPk] && all[exactPk].data) return all[exactPk];
    }
    // البحث عن أحدث مقارنة محفوظة تشمل هذه الإجابة
    let best = null;
    Object.values(all).forEach(entry => {
      if (!entry || !entry.data) return;
      if (entry.keyA === msgKey || entry.keyB === msgKey) {
        if (!best || String(entry.savedAt || '') > String(best.savedAt || '')) {
          best = entry;
        }
      }
    });
    return best;
  }

  function _loadSelection() {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      const arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr.slice(0, 2) : [];
    } catch (_) {
      return [];
    }
  }

  function _saveSelection() {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(_rcSelection.slice(0, 2)));
    } catch (_) {
      // في حال تجاوز الحجم بسبب طول النصوص نحفظ النسخة المختصرة دون فقدان الحالة في الذاكرة
      try {
        const slim = _rcSelection.slice(0, 2).map(x => Object.assign({}, x, {
          content: String(x.content || '').slice(0, 120000),
        }));
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(slim));
      } catch (__) {}
    }
  }

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function _arNum(n) {
    if (typeof _formatArabicInt === 'function' && Number.isInteger(Number(n))) {
      return _formatArabicInt(n);
    }
    const s = String(n == null ? '' : n);
    if (typeof toArabicDigits === 'function') return toArabicDigits(s);
    return s;
  }

  function _modelTitle(id) {
    if (!id) return 'غير محدد';
    if (typeof cleanModelDisplayName === 'function') return cleanModelDisplayName(id);
    return String(id).split('/').pop() || String(id);
  }

  function _getThemeTokens() {
    const cs = getComputedStyle(document.documentElement);
    const text = (cs.getPropertyValue('--text-primary') || '').trim() || '#2b241d';
    const muted = (cs.getPropertyValue('--text-muted') || cs.getPropertyValue('--text-secondary') || '').trim() || '#6b5b4d';
    const border = (cs.getPropertyValue('--border-subtle') || '').trim() || 'rgba(150,130,100,0.28)';
    const surface = (cs.getPropertyValue('--bg-surface') || '').trim() || '#ffffff';
    const isDark = document.documentElement.classList.contains('dark-theme')
      || document.body.classList.contains('dark-theme')
      || (document.documentElement.getAttribute('data-theme') || '').toLowerCase().includes('dark');
    return { text, muted, border, surface, isDark };
  }

  function _disposeCharts() {
    _rcCharts.forEach(ch => {
      try { if (ch && !ch.isDisposed()) ch.dispose(); } catch (_) {}
    });
    _rcCharts = [];
  }

  function _initEChart(elId) {
    const el = document.getElementById(elId);
    if (!el || !window.echarts) return null;
    const old = window.echarts.getInstanceByDom(el);
    if (old) old.dispose();
    const inst = window.echarts.init(el);
    _rcCharts.push(inst);
    return inst;
  }

  // -------------------------------------------------------------------------
  // 1) تحديد أهلية الإجابة للمقارنة (بحوث وإجابات كاملة فقط)
  // -------------------------------------------------------------------------
  function isEligibleForResearchCompare(msg, idx, session) {
    if (!msg || msg.role !== 'assistant') return false;
    if (idx === 0 && typeof isStoredOpening === 'function' && isStoredOpening(msg)) return false;

    const text = String(msg.content || '').trim();
    if (!text) return false;
    if (text.startsWith('⚠️ تعذر')) return false;

    // استبعاد المناقشات (المقارنة فقط بين البحث الأصلي والإجابات المعاد توليدها — v1.15.36)
    if (msg.stage === 'discussion' && !msg.regenerated) return false;
    if (session && typeof chatAnswerStages === 'function') {
      const stages = chatAnswerStages(session) || [];
      const primary = stages.find(s => s && s.idx === idx && !s.anchor);
      if (primary && !['draft', 'final', 'regenerated', 'merge'].includes(primary.kind)) {
        return false;
      }
    } else if (session && Array.isArray(session.messages) && !msg.regenerated) {
      // احتياطي عند غياب chatAnswerStages: إذا سبقت إجابة بحثية رئيسة وسؤال مستخدم لاحق فهي مناقشة لا تُقارن
      let sawFirstAssistant = false;
      let sawLaterUser = false;
      for (let j = 0; j < idx; j++) {
        const pm = session.messages[j];
        if (!pm) continue;
        if (pm.role === 'assistant' && String(pm.content || '').trim() && !pm.selection_research && !pm.is_amendment_reply) {
          sawFirstAssistant = true;
        } else if (pm.role === 'user' && sawFirstAssistant) {
          sawLaterUser = true;
        }
      }
      if (sawFirstAssistant && sawLaterUser && msg.stage !== 'final') return false;
    }

    // استبعاد الاستدراك
    if (msg.is_amendment_reply) return false;
    if (session && Array.isArray(session.messages) && idx > 0) {
      for (let j = idx - 1; j >= 0; j--) {
        const pm = session.messages[j];
        if (pm && pm.role === 'user') {
          const ut = String(pm.content || '').trim();
          if (ut.startsWith('🧠 استدراك ومعالجة') || ut.startsWith('⚖️ استدراك ومعالجة')) {
            return false;
          }
          break;
        }
      }
    }

    // استبعاد الشرح والتعليق المختصر
    if (msg.selection_research) return false;

    // استبعاد المشجرات، الجدولة، الرسوم البيانية، الخرائط، والوسائط المستقلة
    const gk = String(msg.graph_kind || '');
    if (gk.startsWith('smart:') || gk.startsWith('graph_')) return false;
    if (msg.table_request || msg.chart_kind || msg.map_kind || msg.tool_applied) return false;
    if (msg.tool_figure || msg.tool_html || msg.tool_web) return false;
    if (msg.media && msg.media.url) return false;

    // استبعاد الإجابات التي هي مشجر أو رسم بياني خالص داخل سياج كود
    const strippedCode = text
      .replace(/```(?:force3d|echarts|markmap|mermaid|islamap|json)[\s\S]*?```/gi, '')
      .trim();
    if (!strippedCode) return false;

    // استبعاد الإجابات التي هي جدول ماركداون خالص (جدولة)
    const lines = strippedCode.split('\n').map(l => l.trim()).filter(Boolean);
    if (lines.length >= 3) {
      const tableLines = lines.filter(l => /^\|.*\|$/.test(l) || /^[\|\-\s:]+$/.test(l));
      if (tableLines.length / lines.length >= 0.72 && strippedCode.length < 3500) {
        return false;
      }
    }

    // استبعاد الردود القصيرة جدًا غير البحثية (أقل من 45 كلمة بلا حواشٍ)
    const plain = strippedCode.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    const wordCount = plain ? plain.split(' ').filter(w => w.length > 0).length : 0;
    const hasFootnotes = /id="fn\d+"/i.test(text) || /cit-src/.test(text);
    if (wordCount < 45 && !hasFootnotes) return false;

    return true;
  }

  function _msgKey(chatId, idx) {
    return `${String(chatId || 'cur')}::${Number(idx)}`;
  }

  function _findSelectedIndex(chatId, idx) {
    const k = _msgKey(chatId, idx);
    return _rcSelection.findIndex(item => item && item.key === k);
  }

  function _currentChatId() {
    if (typeof activeSessionId !== 'undefined' && activeSessionId) return String(activeSessionId);
    if (typeof currentChatId !== 'undefined' && currentChatId) return String(currentChatId);
    if (typeof activeChatId !== 'undefined' && activeChatId) return String(activeChatId);
    return 'active';
  }

  function _getCurrentSession(explicitChatId) {
    const cid = explicitChatId ? String(explicitChatId) : _currentChatId();
    if (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions)) {
      return chatSessions.find(s => String(s.id) === cid) || null;
    }
    return null;
  }

  // -------------------------------------------------------------------------
  // 2) توليد أزرار «مقارنة» و«قارن الآن» داخل شريط أزرار كل إجابة
  // -------------------------------------------------------------------------
  function renderResearchCompareButtons(msg, idx, session) {
    if (!isEligibleForResearchCompare(msg, idx, session)) return '';
    const cid = (session && session.id) ? String(session.id) : _currentChatId();
    const selPos = _findSelectedIndex(cid, idx);
    const isSel = selPos !== -1;
    const count = _rcSelection.length;
    const slotAr = selPos === 0 ? '١' : (selPos === 1 ? '٢' : '');

    const toggleLabel = isSel
      ? `✓ مختار للمقارنة (${slotAr}/٢)`
      : '⚖️ مقارنة';
    const toggleTitle = isSel
      ? 'إلغاء اختيار هذه الإجابة من المقارنة'
      : (count === 0
        ? 'تفعيل اختيار هذه الإجابة للمقارنة مع بحث كامل آخر'
        : (count === 1
          ? 'تفعيل اختيار هذه الإجابة كطرف ثانٍ ليظهر زر «قارن الآن»'
          : 'استبدال الطرف الثاني بهذه الإجابة للمقارنة'));

    // لا يظهر زر «قارن الآن» مطلقًا عند اختيار إجابة واحدة فقط!
    // ويظهر بعد تفعيل إجابة كاملة ثانية.
    const compareNowBtn = (isSel && count === 2)
      ? `<button type="button" class="btn-msg-export btn-msg-compare-now" data-rc-now="1" onclick="openResearchComparePickerModal()" title="بدء المقارنة التحكيمية بين الإجابتين المختارتين واختيار نموذج التحكيم">⚡ قارن الآن</button>`
      : '';

    const msgKey = _msgKey(cid, idx);
    const savedEntry = _findSavedReportForButton(msgKey, session, isSel, count);
    const prevCompareBtn = savedEntry
      ? `<button type="button" class="btn-msg-export btn-msg-compare-prev" data-rc-prev="1" onclick="openSavedResearchComparison('${_esc(savedEntry.pairKey).replace(/'/g, "\\'")}', '${_esc(cid).replace(/'/g, "\\'")}')" title="عرض نتيجة المقارنة المحفوظة سابقًا دون إعادة التحكيم">📜 مقارنة سابقة</button>`
      : '';

    return `<span class="rc-inline-wrap" data-rc-chat="${_esc(cid)}" data-rc-idx="${idx}">`
      + `<button type="button" class="btn-msg-export btn-msg-compare${isSel ? ' is-selected' : ''}" onclick="toggleResearchCompareSelection(${idx}, '${_esc(cid).replace(/'/g, "\\'")}')" title="${_esc(toggleTitle)}">${toggleLabel}</button>`
      + compareNowBtn
      + prevCompareBtn
      + `</span>`;
  }

  function _refreshVisibleCompareButtons(explicitChatId) {
    const session = _getCurrentSession(explicitChatId);
    if (!session || !Array.isArray(session.messages)) return;
    document.querySelectorAll('.rc-inline-wrap[data-rc-idx]').forEach(wrap => {
      const idx = Number(wrap.getAttribute('data-rc-idx'));
      const msg = session.messages[idx];
      if (!msg) return;
      const html = renderResearchCompareButtons(msg, idx, session);
      if (html) {
        const tmp = document.createElement('div');
        tmp.innerHTML = html;
        const fresh = tmp.firstElementChild;
        if (fresh) wrap.replaceWith(fresh);
      }
    });
  }

  function _extractQuestionForMsg(session, idx) {
    if (!session || !Array.isArray(session.messages)) return '';
    for (let j = idx - 1; j >= 0; j--) {
      const m = session.messages[j];
      if (m && m.role === 'user' && String(m.content || '').trim()) {
        return String(m.content).trim().slice(0, 1200);
      }
    }
    return String(session.title || '').trim();
  }

  function _buildSelectionRecord(session, idx) {
    const msg = session.messages[idx];
    const cid = String(session.id || _currentChatId());
    const words = (typeof _computeMessageWordCounts === 'function')
      ? _computeMessageWordCounts(msg)
      : { total: 0, prose: 0 };
    const costInfo = (typeof _computeMessageCostInfo === 'function')
      ? _computeMessageCostInfo(msg)
      : null;
    const rawText = String(msg.content || '');
    const plainHead = rawText.replace(/<[^>]+>/g, ' ').replace(/[#>*`_]/g, ' ').replace(/\s+/g, ' ').trim();
    const headingMatch = rawText.match(/^#{1,3}\s+([^\n]+)/m) || rawText.match(/<h[1-3][^>]*>([\s\S]*?)<\/h[1-3]>/i);
    const title = headingMatch
      ? String(headingMatch[1]).replace(/<[^>]+>/g, '').trim().slice(0, 110)
      : (plainHead.slice(0, 90) || String(session.title || 'بحث علمي'));
    const au = msg.research_audit || null;
    const overall = (au && au.scores && typeof au.scores.overall === 'number') ? au.scores.overall : null;

    return {
      key: _msgKey(cid, idx),
      chatId: cid,
      chatTitle: String(session.title || '').slice(0, 80),
      msgIdx: idx,
      title,
      question: _extractQuestionForMsg(session, idx),
      model: String(msg.model || ''),
      model_display: _modelTitle(msg.model || ''),
      agent_group: String(msg.agent_group || ''),
      thinking_label: String(msg.thinking_label || ''),
      duration_ms: Number(msg.duration_ms || 0),
      cost_usd: costInfo && Number.isFinite(Number(costInfo.usd)) ? Number(costInfo.usd) : 0,
      total_words: Number(words.total || 0),
      prose_words: Number(words.prose || 0),
      overall_score: overall,
      research_audit: au,
      content: rawText,
    };
  }

  function toggleResearchCompareSelection(idx, explicitChatId) {
    const session = _getCurrentSession(explicitChatId);
    if (!session || !Array.isArray(session.messages) || !session.messages[idx]) return;
    const msg = session.messages[idx];
    if (!isEligibleForResearchCompare(msg, idx, session)) {
      if (typeof showToast === 'function') {
        showToast('المقارنة مخصصة للإجابات البحثية الكاملة فقط (تُستثنى المناقشات والاستدراكات والتعليقات المختصرة والمشجرات والجدولة).', 3800);
      }
      return;
    }

    const cid = String(session.id || _currentChatId());
    const pos = _findSelectedIndex(cid, idx);
    if (pos !== -1) {
      _rcSelection.splice(pos, 1);
      _saveSelection();
      _refreshVisibleCompareButtons(cid);
      if (typeof showToast === 'function') {
        showToast(_rcSelection.length === 1
          ? 'تم إلغاء اختيار هذه الإجابة (بقيت إجابة واحدة مختارة — اختر إجابة كاملة ثانية ليظهر زر «قارن الآن»).'
          : 'تم إلغاء اختيار المقارنة.', 2800);
      }
      return;
    }

    const rec = _buildSelectionRecord(session, idx);
    if (_rcSelection.length < 2) {
      _rcSelection.push(rec);
    } else {
      // استبدال الطرف الثاني تلقائيًا بمرونة
      _rcSelection[1] = rec;
    }
    _saveSelection();
    _refreshVisibleCompareButtons(cid);

    if (typeof showToast === 'function') {
      if (_rcSelection.length === 1) {
        showToast('✓ تم اختيار البحث الأول للمقارنة (١/٢) — فعّل «مقارنة» تحت بحث كامل آخر ليظهر زر «قارن الآن».', 3600);
      } else {
        showToast('✓ تم تحديد البحثين للمقارنة (٢/٢) — اضغط «⚡ قارن الآن» لاختيار نموذج التحكيم.', 3600);
      }
    }
  }

  function clearResearchCompareSelection() {
    _rcSelection = [];
    _saveSelection();
    _refreshVisibleCompareButtons();
  }

  function swapResearchCompareSelection() {
    if (_rcSelection.length !== 2) return;
    _rcSelection = [_rcSelection[1], _rcSelection[0]];
    _saveSelection();
    _renderPickerSummary();
    _refreshVisibleCompareButtons();
  }

  // -------------------------------------------------------------------------
  // 3) نافذة اختيار نموذج المقارنة (قائمة منسدلة + فلتر + نافذة تعريف مثل المحادثات)
  // -------------------------------------------------------------------------
  async function _getAllAvailableModels() {
    const out = [];
    const seen = new Set();

    // 1) قائمة OpenRouter المحملة في التطبيق
    let orList = (typeof openrouterModelsList !== 'undefined' && Array.isArray(openrouterModelsList) && openrouterModelsList.length)
      ? openrouterModelsList
      : (Array.isArray(window.openrouterModelsList) ? window.openrouterModelsList : []);

    if (!orList.length) {
      try {
        const resp = await fetch('/api/openrouter/models');
        if (resp.ok) {
          const d = await resp.json();
          if (Array.isArray(d.models) && d.models.length) {
            orList = d.models;
            window.openrouterModelsList = d.models;
          }
        }
      } catch (_) {}
    }

    // 2) قراءة قائمة المحادثات chatModelSelect للحفاظ على الترتيب والنماذج المحلية والمفضلة
    const sel = document.getElementById('chatModelSelect');
    const byId = new Map();
    orList.forEach(m => { if (m && m.id) byId.set(m.id, m); });

    if (sel && sel.options && sel.options.length > 0) {
      Array.from(sel.options).forEach(opt => {
        const id = String(opt.value || '').trim();
        if (!id || seen.has(id)) return;
        const meta = byId.get(id);
        if (meta && typeof modelOutputKind === 'function' && modelOutputKind(meta) !== 'text') return;
        seen.add(id);
        const groupLabel = (opt.parentElement && opt.parentElement.tagName === 'OPTGROUP')
          ? (opt.parentElement.label || '')
          : (id.includes('/') ? id.split('/')[0] : 'نماذج محلية');
        out.push({
          id,
          name: (meta && meta.name) ? meta.name : (opt.textContent.trim() || id),
          group: groupLabel,
          pricing: meta ? meta.pricing : null,
          context_length: meta ? meta.context_length : null,
          isLocal: !id.includes('/'),
        });
      });
    }

    // 3) استكمال باقي النماذج النصية من OpenRouter
    orList.forEach(m => {
      if (!m || !m.id || seen.has(m.id)) return;
      if (typeof modelOutputKind === 'function' && modelOutputKind(m) !== 'text') return;
      seen.add(m.id);
      out.push({
        id: m.id,
        name: m.name || m.id,
        group: m.id.includes('/') ? m.id.split('/')[0] : 'أخرى',
        pricing: m.pricing || null,
        context_length: m.context_length || null,
        isLocal: !m.id.includes('/'),
      });
    });

    if (!out.length) {
      return [
        { id: 'google/gemini-4-neon', name: 'Gemini 4 Neon', group: 'google', isLocal: false },
        { id: 'anthropic/claude-sonnet-5.5', name: 'Claude Sonnet 5.5', group: 'anthropic', isLocal: false },
        { id: 'openai/gpt-6.1-terra', name: 'GPT-6.1 Terra', group: 'openai', isLocal: false },
      ];
    }
    return out;
  }

  function _ensurePickerModalEl() {
    let overlay = document.getElementById('rcPickerModalOverlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'rcPickerModalOverlay';
    overlay.className = 'modal-overlay rc-modal-overlay';
    overlay.style.display = 'none';
    overlay.innerHTML = `
      <div class="rc-picker-box" role="dialog" aria-modal="true" aria-label="اختيار نموذج المقارنة">
        <div class="rc-modal-head">
          <div class="rc-head-title-wrap">
            <span class="rc-head-icon">⚖️</span>
            <div>
              <h3>مقارنة الأبحاث — اختيار نموذج التحكيم</h3>
              <p>اختر النموذج الذي سيتولّى قراءة البحثين ونقدهما وإصدار التحكيم العلمي والرسوم البيانية</p>
            </div>
          </div>
          <button type="button" class="rc-close-btn" onclick="closeResearchComparePickerModal()" aria-label="إغلاق" title="إغلاق">✕</button>
        </div>

        <div class="rc-picker-body">
          <div class="rc-pair-preview" id="rcPairPreview"></div>

          <div class="rc-picker-grid">
            <!-- عمود القائمة المنسدلة والفلتر -->
            <div class="rc-picker-col">
              <label class="rc-field-label">نموذج المقارنة والتحكيم:</label>
              <div class="custom-model-dropdown-wrapper rc-model-dd-wrapper" id="rcCustomModelWrapper">
                <button type="button" class="custom-model-dropdown-trigger rc-model-trigger" id="rcModelTriggerBtn" onclick="rcToggleModelDropdown(event)">
                  <span class="custom-model-trigger-text" id="rcModelTriggerText">اختر نموذج التحكيم...</span>
                  <svg class="custom-model-trigger-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <path d="m6 9 6 6 6-6" />
                  </svg>
                </button>

                <div class="custom-model-dropdown-menu rc-model-menu" id="rcModelMenu">
                  <div class="model-dropdown-search-box">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                      <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
                    </svg>
                    <input type="text" id="rcModelSearchInput" class="model-dropdown-search-input"
                      placeholder="تصفية سريعة: اكتب اسم النموذج أو المزوّد (claude, gemini, gpt...)"
                      autocomplete="off" spellcheck="false">
                    <button type="button" class="model-dropdown-search-clear" id="rcModelSearchClear" title="مسح">×</button>
                  </div>
                  <div class="mcpe-mp-chips rc-mp-chips" id="rcModelProviderChips">
                    <button type="button" class="mcpe-mp-chip is-active" data-prov="all">الكل</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="anthropic">Anthropic</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="google">Google</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="openai">OpenAI</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="deepseek">DeepSeek</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="x-ai">xAI</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="qwen">Qwen</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="free">مجاني</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="local">محلي</button>
                  </div>
                  <div class="custom-model-options-list rc-model-options-list" id="rcModelOptionsList"></div>
                </div>
              </div>
            </div>

            <!-- عمود نافذة تعريف النموذج المختار -->
            <div class="rc-picker-col">
              <label class="rc-field-label">نافذة تعريف النموذج المختار:</label>
              <div class="rc-model-def-card" id="rcModelDefCard">
                <div class="rc-def-empty">اختر نموذجًا من القائمة لعرض بطاقة تعريفه وتسعيره وسعته.</div>
              </div>
            </div>
          </div>
        </div>

        <div class="rc-picker-footer">
          <button type="button" class="rc-btn-primary" id="rcStartCompareBtn" onclick="runResearchComparison()">
            <span>⚖️ مقارنة</span>
          </button>
          <button type="button" class="rc-btn-secondary" onclick="closeResearchComparePickerModal()">إلغاء</button>
        </div>
      </div>
    `;
    overlay.addEventListener('click', (ev) => {
      if (ev.target === overlay) closeResearchComparePickerModal();
    });
    document.body.appendChild(overlay);

    // ربط البحث والفلاتر
    const inp = overlay.querySelector('#rcModelSearchInput');
    const clr = overlay.querySelector('#rcModelSearchClear');
    inp.addEventListener('input', () => {
      _rcPickerQuery = inp.value || '';
      clr.style.display = _rcPickerQuery.trim() ? 'inline-block' : 'none';
      _renderPickerModelsList();
    });
    inp.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        _closePickerDropdown();
      } else if (ev.key === 'Enter') {
        ev.preventDefault();
        const first = overlay.querySelector('#rcModelOptionsList .custom-model-item');
        if (first) first.click();
      }
    });
    clr.addEventListener('click', () => {
      inp.value = '';
      _rcPickerQuery = '';
      clr.style.display = 'none';
      _renderPickerModelsList();
      inp.focus();
    });
    overlay.querySelectorAll('#rcModelProviderChips .mcpe-mp-chip').forEach(btn => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        _rcPickerProvider = btn.dataset.prov || 'all';
        overlay.querySelectorAll('#rcModelProviderChips .mcpe-mp-chip').forEach(b => b.classList.toggle('is-active', b === btn));
        _renderPickerModelsList();
      });
    });

    // إغلاق القائمة المنسدلة عند النقر خارجها داخل النافذة
    overlay.querySelector('.rc-picker-box').addEventListener('click', (ev) => {
      const wrap = document.getElementById('rcCustomModelWrapper');
      if (wrap && wrap.classList.contains('open') && !wrap.contains(ev.target)) {
        _closePickerDropdown();
      }
    });

    return overlay;
  }

  function _closePickerDropdown() {
    const wrap = document.getElementById('rcCustomModelWrapper');
    if (wrap) wrap.classList.remove('open');
    if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
  }

  function rcToggleModelDropdown(event) {
    if (event) event.stopPropagation();
    const wrap = document.getElementById('rcCustomModelWrapper');
    if (!wrap) return;
    const isOpen = wrap.classList.toggle('open');
    if (isOpen) {
      _renderPickerModelsList();
      const inp = document.getElementById('rcModelSearchInput');
      if (inp) setTimeout(() => { inp.focus(); inp.select(); }, 40);
    } else if (typeof hideModelHoverCard === 'function') {
      hideModelHoverCard(true);
    }
  }

  function _renderPickerSummary() {
    const box = document.getElementById('rcPairPreview');
    if (!box || _rcSelection.length < 2) return;
    const [a, b] = _rcSelection;
    const cardHtml = (item, tag, color) => `
      <div class="rc-pair-card" style="--rc-accent:${color};">
        <div class="rc-pair-badge">البحث «${tag}»</div>
        <div class="rc-pair-model">${_esc(item.model_display || _modelTitle(item.model))}</div>
        <div class="rc-pair-title">${_esc(item.title || item.chatTitle || 'إجابة بحثية كاملة')}</div>
        <div class="rc-pair-meta">
          ${item.total_words ? `<span>📝 ${_arNum(item.total_words)} كلمة</span>` : ''}
          ${item.overall_score != null ? `<span>🧭 جودة ${_arNum(item.overall_score)}%</span>` : ''}
          ${item.duration_ms ? `<span>⏱️ ${typeof arabicDuration === 'function' ? arabicDuration(item.duration_ms) : Math.round(item.duration_ms / 1000) + 'ث'}</span>` : ''}
        </div>
      </div>
    `;
    box.innerHTML = `
      ${cardHtml(a, 'أ', COLOR_A)}
      <button type="button" class="rc-pair-swap-btn" onclick="swapResearchCompareSelection()" title="تبديل موضعي البحث أ و ب">⇄</button>
      ${cardHtml(b, 'ب', COLOR_B)}
    `;
  }

  let _rcModelsCache = null;

  async function _renderPickerModelsList() {
    const listEl = document.getElementById('rcModelOptionsList');
    if (!listEl) return;
    if (!_rcModelsCache) _rcModelsCache = await _getAllAvailableModels();
    const q = (_rcPickerQuery || '').trim().toLowerCase();
    const prov = _rcPickerProvider || 'all';

    const filtered = _rcModelsCache.filter(m => {
      const idLow = String(m.id || '').toLowerCase();
      const nameLow = String(m.name || '').toLowerCase();
      if (prov === 'free') {
        const pIn = Number(m.pricing && m.pricing.prompt_per_1m);
        const pOut = Number(m.pricing && m.pricing.completion_per_1m);
        if (!(idLow.includes(':free') || (pIn === 0 && pOut === 0))) return false;
      } else if (prov === 'local') {
        if (!m.isLocal) return false;
      } else if (prov !== 'all') {
        if (!idLow.startsWith(prov + '/') && !idLow.includes(prov)) return false;
      }
      if (q && !idLow.includes(q) && !nameLow.includes(q)) return false;
      return true;
    });

    if (!filtered.length) {
      listEl.innerHTML = `<div class="custom-model-empty-msg">لا يوجد نموذج مطابق للبحث "${_esc(_rcPickerQuery)}"</div>`;
      return;
    }

    // تجميع حسب المزود كما في تبويب المحادثات
    const groups = new Map();
    filtered.slice(0, 140).forEach(m => {
      const g = m.isLocal ? 'نماذج محلية' : (m.id.includes('/') ? m.id.split('/')[0].toUpperCase() : 'نماذج');
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(m);
    });

    let html = '';
    groups.forEach((items, gName) => {
      html += `<div class="model-group-title">${_esc(gName)}</div>`;
      items.forEach(m => {
        const active = m.id === _rcPickerModel;
        const pIn = m.pricing && Number.isFinite(Number(m.pricing.prompt_per_1m))
          ? `$${Number(m.pricing.prompt_per_1m).toFixed(2)}`
          : (m.isLocal ? 'محلي' : '');
        html += `
          <div class="custom-model-item${active ? ' active' : ''}"
               data-model-id="${_esc(m.id)}"
               data-model-name="${_esc(m.name)}"
               onclick="rcSelectJudgeModel('${_esc(m.id).replace(/'/g, "\\'")}')">
            <span class="custom-model-item-name">${_esc(m.name)}</span>
            ${pIn ? `<span class="custom-model-item-tag">${_esc(pIn)}</span>` : ''}
          </div>
        `;
      });
    });
    listEl.innerHTML = html;
  }

  function _updateSelectedModelDefCard(modelId) {
    const card = document.getElementById('rcModelDefCard');
    const trig = document.getElementById('rcModelTriggerText');
    if (!modelId) return;

    const found = (_rcModelsCache || []).find(m => m.id === modelId)
      || (typeof lookupOpenRouterModel === 'function' ? lookupOpenRouterModel(modelId) : null);
    const dispName = (found && found.name) ? found.name : _modelTitle(modelId);
    if (trig) trig.textContent = dispName;

    if (!card) return;
    const isLocal = !modelId.includes('/');
    const promptStr = found && found.pricing && typeof moneyPerMillion === 'function'
      ? moneyPerMillion(found.pricing.prompt_per_1m)
      : (isLocal ? 'محلي (مجاني)' : 'غير محدد');
    const compStr = found && found.pricing && typeof moneyPerMillion === 'function'
      ? moneyPerMillion(found.pricing.completion_per_1m)
      : (isLocal ? 'محلي (مجاني)' : 'غير محدد');
    const ctxStr = found && found.context_length
      ? `${Number(found.context_length).toLocaleString('en-US')} توكن`
      : (isLocal ? 'على الجهاز' : 'غير محدد');

    const cachedAbout = (typeof modelAboutArCache !== 'undefined' && modelAboutArCache[modelId])
      ? modelAboutArCache[modelId]
      : '';

    card.innerHTML = `
      <div class="rc-def-kicker">بطاقة تعريف النموذج</div>
      <div class="rc-def-title">${_esc(dispName)}</div>
      <div class="rc-def-id" dir="ltr">${_esc(modelId)}</div>
      <p class="rc-def-about" id="rcModelDefAbout">${isLocal
        ? 'نموذج محلي يعمل مباشرةً على جهازك دون استهلاك رصيد سحابي.'
        : (cachedAbout ? _esc(cachedAbout) : 'جارٍ جلب التعريف العربي للنموذج…')}</p>
      <div class="rc-def-stats">
        <div><span>سعر الإدخال</span><strong>${_esc(promptStr)}</strong></div>
        <div><span>سعر الإخراج</span><strong>${_esc(compStr)}</strong></div>
        <div><span>طول السياق</span><strong>${_esc(ctxStr)}</strong></div>
      </div>
    `;

    if (!isLocal && !cachedAbout) {
      fetch('/api/openrouter/model-about?model_id=' + encodeURIComponent(modelId))
        .then(r => r.ok ? r.json() : null)
        .then(d => {
          if (!d || !d.description) {
            const p = document.getElementById('rcModelDefAbout');
            if (p && _rcPickerModel === modelId) p.textContent = 'نموذج متقدم جاهز للتحكيم والمقارنة العلمية بين الأبحاث.';
            return;
          }
          if (typeof modelAboutArCache !== 'undefined') modelAboutArCache[modelId] = d.description;
          const p = document.getElementById('rcModelDefAbout');
          if (p && _rcPickerModel === modelId) p.textContent = d.description;
        })
        .catch(() => {
          const p = document.getElementById('rcModelDefAbout');
          if (p && _rcPickerModel === modelId) p.textContent = 'نموذج جاهز للمقارنة والتحكيم العلمي.';
        });
    }
  }

  function rcSelectJudgeModel(modelId) {
    _rcPickerModel = String(modelId || '').trim();
    try { localStorage.setItem('almoghni_rc_judge_model', _rcPickerModel); } catch (_) {}
    _updateSelectedModelDefCard(_rcPickerModel);
    _closePickerDropdown();
    _renderPickerModelsList();
  }

  async function openResearchComparePickerModal() {
    if (_rcSelection.length < 2) {
      if (typeof showToast === 'function') {
        showToast('يلزم تفعيل خيار «مقارنة» تحت بحثين كاملين أولًا.', 3000);
      }
      return;
    }
    const overlay = _ensurePickerModalEl();
    _renderPickerSummary();
    _rcModelsCache = await _getAllAvailableModels();

    const saved = (() => { try { return localStorage.getItem('almoghni_rc_judge_model') || ''; } catch (_) { return ''; } })();
    const chatSel = document.getElementById('chatModelSelect')?.value || '';
    _rcPickerModel = saved || chatSel || (_rcModelsCache[0] && _rcModelsCache[0].id) || 'google/gemini-4-neon';
    _rcPickerProvider = 'all';
    _rcPickerQuery = '';

    const inp = document.getElementById('rcModelSearchInput');
    const clr = document.getElementById('rcModelSearchClear');
    if (inp) inp.value = '';
    if (clr) clr.style.display = 'none';
    overlay.querySelectorAll('#rcModelProviderChips .mcpe-mp-chip').forEach(b => {
      b.classList.toggle('is-active', b.dataset.prov === 'all');
    });

    _updateSelectedModelDefCard(_rcPickerModel);
    await _renderPickerModelsList();

    // فتح القائمة المنسدلة تلقائيًا عند فتح النافذة لتسهيل التصفية والاختيار المباشر
    overlay.style.display = 'flex';
    const wrap = document.getElementById('rcCustomModelWrapper');
    if (wrap) wrap.classList.remove('open');
  }

  function closeResearchComparePickerModal() {
    _closePickerDropdown();
    const overlay = document.getElementById('rcPickerModalOverlay');
    if (overlay) overlay.style.display = 'none';
  }

  // -------------------------------------------------------------------------
  // 4) نافذة نتائج المقارنة والتحليل التحكيمي والرسوم البيانية البصرية
  // -------------------------------------------------------------------------
  function _ensureResultsModalEl() {
    let overlay = document.getElementById('rcResultsModalOverlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'rcResultsModalOverlay';
    overlay.className = 'modal-overlay rc-modal-overlay';
    overlay.style.display = 'none';
    overlay.innerHTML = `
      <div class="rc-results-box" role="dialog" aria-modal="true" aria-label="نافذة مقارنة الأبحاث">
        <div class="rc-results-head">
          <div class="rc-head-title-wrap">
            <span class="rc-head-icon">⚖️</span>
            <div>
              <h3>تقرير المقارنة والتحكيم العلمي بين البحثين</h3>
              <p id="rcResultsSubtitle">تحليل إحصائي وبصري ونقدي شامل</p>
            </div>
          </div>
          <div class="rc-head-actions">
            <button type="button" class="rc-head-btn rc-head-btn-merge" id="rcOpenMergeBtn" onclick="openResearchMergeModal()" title="دمج البحثين وفق توصية التحكيم وإنتاج نسخة محكمة موثّقة في المحادثة">✨ دمج البحثين</button>
            <button type="button" class="rc-head-btn" id="rcCopyReportBtn" onclick="copyResearchCompareReport()" title="نسخ ملخص التقرير التحكيمي">📋 نسخ</button>
            <button type="button" class="rc-head-btn rc-head-btn-pdf" id="rcExportPdfBtn" onclick="exportResearchComparePdf()" title="تصدير تقرير المقارنة الكامل ورسومه البيانية بصيغة PDF">📄 تصدير PDF</button>
            <button type="button" class="rc-close-btn" onclick="closeResearchCompareResultsModal()" aria-label="إغلاق" title="إغلاق">✕</button>
          </div>
        </div>
        <div class="rc-results-tabs" id="rcResultsTabs" style="display:none;">
          <button type="button" class="rc-tab-btn is-active" data-tab="all" onclick="rcSwitchReportTab('all')">📑 التقرير الكامل</button>
          <button type="button" class="rc-tab-btn" data-tab="stats" onclick="rcSwitchReportTab('stats')">📊 الإحصاءات والرسوم</button>
          <button type="button" class="rc-tab-btn" data-tab="critique" onclick="rcSwitchReportTab('critique')">🔬 النقد والمقارنة</button>
          <button type="button" class="rc-tab-btn" data-tab="verdict" onclick="rcSwitchReportTab('verdict')">🏆 النتيجة النهائية</button>
        </div>
        <div class="rc-results-body" id="rcResultsBody"></div>
      </div>
    `;
    overlay.addEventListener('click', (ev) => {
      if (ev.target === overlay) closeResearchCompareResultsModal();
    });
    document.body.appendChild(overlay);
    return overlay;
  }

  function closeResearchCompareResultsModal() {
    _disposeCharts();
    const overlay = document.getElementById('rcResultsModalOverlay');
    if (overlay) overlay.style.display = 'none';
  }

  function rcSwitchReportTab(tab) {
    const tabs = document.querySelectorAll('#rcResultsTabs .rc-tab-btn');
    tabs.forEach(b => b.classList.toggle('is-active', b.dataset.tab === tab));
    document.querySelectorAll('#rcResultsBody .rc-section').forEach(sec => {
      const k = sec.getAttribute('data-sec');
      sec.style.display = (tab === 'all' || tab === k) ? '' : 'none';
    });
    setTimeout(() => {
      _rcCharts.forEach(ch => { try { if (ch && !ch.isDisposed()) ch.resize(); } catch (_) {} });
    }, 60);
  }

  async function runResearchComparison() {
    if (_rcSelection.length < 2) return;
    const judgeModel = _rcPickerModel || document.getElementById('chatModelSelect')?.value || 'google/gemini-4-neon';
    closeResearchComparePickerModal();

    const overlay = _ensureResultsModalEl();
    const body = document.getElementById('rcResultsBody');
    const sub = document.getElementById('rcResultsSubtitle');
    const tabs = document.getElementById('rcResultsTabs');
    if (tabs) tabs.style.display = 'none';
    if (sub) sub.textContent = `نموذج التحكيم المختار: ${_modelTitle(judgeModel)}`;
    overlay.style.display = 'flex';

    const [a, b] = _rcSelection;
    body.innerHTML = `
      <div class="rc-loading-state">
        <div class="rc-spinner"></div>
        <h4>جارٍ إجراء المقارنة والتحكيم العلمي الشامل…</h4>
        <p>يقوم نموذج <strong>${_esc(_modelTitle(judgeModel))}</strong> الآن بقراءة البحثين بالكامل، ومقارنة إحصاءاتهما وتوثيقهما، ورصد الإيجابيات والسلبيات والفجوات والانحرافات والعلل وإعداد النتيجة النهائية.</p>
        <div class="rc-loading-pair">
          <span style="color:${COLOR_A};">● البحث «أ»: ${_esc(a.model_display)}</span>
          <span class="rc-vs-chip">VS</span>
          <span style="color:${COLOR_B};">● البحث «ب»: ${_esc(b.model_display)}</span>
        </div>
      </div>
    `;

    try {
      const resp = await fetch('/api/research/compare', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          judge_model: judgeModel,
          answer_a: a,
          answer_b: b,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || data.status !== 'ok') {
        throw new Error(data.detail || 'تعذر إتمام المقارنة بين البحثين.');
      }
      _rcLastReport = data;
      _rcLastPairKeys = { keyA: a.key, keyB: b.key };
      _saveCompareReport(a, b, data);
      _refreshVisibleCompareButtons(a && a.chatId);
      _renderCompareReport(data);
    } catch (err) {
      body.innerHTML = `
        <div class="rc-error-state">
          <div style="font-size:36px;">⚠️</div>
          <h4>تعذر إتمام المقارنة</h4>
          <p>${_esc(err.message || 'حدث خطأ غير متوقع أثناء التحكيم.')}</p>
          <div style="display:flex;gap:10px;justify-content:center;margin-top:14px;">
            <button type="button" class="rc-btn-primary" onclick="openResearchComparePickerModal()">تغيير النموذج وإعادة المحاولة</button>
            <button type="button" class="rc-btn-secondary" onclick="closeResearchCompareResultsModal()">إغلاق</button>
          </div>
        </div>
      `;
    }
  }

  function _fmtDur(sec) {
    const s = Number(sec || 0);
    if (!s) return '—';
    if (typeof arabicDuration === 'function') return arabicDuration(s * 1000);
    if (s < 60) return `${s.toFixed(1)} ث`;
    const m = Math.floor(s / 60);
    const r = Math.round(s % 60);
    return `${m} د ${r} ث`;
  }

  function _fmtCost(usd, sar) {
    const u = Number(usd || 0);
    if (!u) return '—';
    const r = Number(sar || u * 3.75);
    return `$${u.toFixed(3)} (${r.toFixed(2)} ر.س)`;
  }

  function _winnerCell(va, vb, lowerIsBetter, unit) {
    const a = Number(va), b = Number(vb);
    if (!Number.isFinite(a) || !Number.isFinite(b) || (a === 0 && b === 0)) {
      return '<span class="rc-win-tie">متكافئ</span>';
    }
    if (Math.abs(a - b) < 1e-6) return '<span class="rc-win-tie">تعادل</span>';
    const aWins = lowerIsBetter ? (a < b) : (a > b);
    const diff = Math.abs(a - b);
    const diffStr = unit === '%' ? `${Math.round(diff)}%`
      : unit === 'sec' ? `${diff.toFixed(1)}ث`
      : unit === '$' ? `$${diff.toFixed(3)}`
      : Number.isInteger(diff) ? _arNum(diff) : diff.toFixed(1);
    return aWins
      ? `<span class="rc-win-a">أفضل: «أ» (${lowerIsBetter ? '-' : '+'}${diffStr})</span>`
      : `<span class="rc-win-b">أفضل: «ب» (${lowerIsBetter ? '-' : '+'}${diffStr})</span>`;
  }

  function _bulletListHtml(items, emptyText) {
    const arr = Array.isArray(items) ? items.filter(Boolean) : [];
    if (!arr.length) return `<p class="rc-muted-note">${_esc(emptyText || 'لا توجد ملاحظات مسجلة.')}</p>`;
    return `<ul class="rc-crit-list">${arr.map(x => `<li>${_esc(x)}</li>`).join('')}</ul>`;
  }

  function _renderCompareReport(data) {
    _disposeCharts();
    const body = document.getElementById('rcResultsBody');
    const sub = document.getElementById('rcResultsSubtitle');
    const tabs = document.getElementById('rcResultsTabs');
    const sa = data.stats_a || {};
    const sb = data.stats_b || {};
    const an = data.analysis || {};
    const ca = an.critique_a || {};
    const cb = an.critique_b || {};

    if (tabs) {
      tabs.style.display = 'flex';
      tabs.querySelectorAll('.rc-tab-btn').forEach(b => b.classList.toggle('is-active', b.dataset.tab === 'all'));
    }
    if (sub) {
      sub.textContent = `الحكم: ${_modelTitle(data.judge_model)} · زمن التحكيم: ${data.elapsed_sec || 0} ث · البحث «أ» (${sa.model_display}) مقابل البحث «ب» (${sb.model_display})`;
    }

    const nameA = sa.model_display || 'النموذج أ';
    const nameB = sb.model_display || 'النموذج ب';
    const winCode = String(an.overall_winner || 'TIE').toUpperCase();
    const winName = winCode === 'A' ? `البحث «أ» — ${nameA}` : (winCode === 'B' ? `البحث «ب» — ${nameB}` : 'تعادل علمي متقارب بين البحثين');
    const winColor = winCode === 'A' ? COLOR_A : (winCode === 'B' ? COLOR_B : COLOR_GOLD);
    const scoreA = Number(an.winner_score_a || 0);
    const scoreB = Number(an.winner_score_b || 0);
    const issuesA = (sa.unstamped || 0) + (sa.unresolved || 0) + (sa.mismatches || 0);
    const issuesB = (sb.unstamped || 0) + (sb.unresolved || 0) + (sb.mismatches || 0);

    // صفوف جدول الإحصاءات الشامل
    const statRows = [
      ['اسم النموذج', `<strong>${_esc(nameA)}</strong>${sa.thinking_label ? `<br><small>${_esc(sa.thinking_label)}</small>` : ''}${sa.agent_group ? `<br><small>${_esc(sa.agent_group)}</small>` : ''}`, `<strong>${_esc(nameB)}</strong>${sb.thinking_label ? `<br><small>${_esc(sb.thinking_label)}</small>` : ''}${sb.agent_group ? `<br><small>${_esc(sb.agent_group)}</small>` : ''}`, '<span class="rc-win-tie">المقارَنان</span>'],
      ['النسبة المئوية لجودة البحث (الإجمالية)', `<strong class="rc-kpi-num">${_arNum(sa.overall_score)}%</strong> ${sa.grade ? `<span class="rc-grade-chip">${_esc(sa.grade)}</span>` : ''}`, `<strong class="rc-kpi-num">${_arNum(sb.overall_score)}%</strong> ${sb.grade ? `<span class="rc-grade-chip">${_esc(sb.grade)}</span>` : ''}`, _winnerCell(sa.overall_score, sb.overall_score, false, '%')],
      ['نسبة التوثيق / دقة التحقق / التنوع', `${_arNum(sa.documentation_score)}% · ${_arNum(sa.verification_score)}% · ${_arNum(sa.diversity_score)}%`, `${_arNum(sb.documentation_score)}% · ${_arNum(sb.verification_score)}% · ${_arNum(sb.diversity_score)}%`, _winnerCell((sa.documentation_score + sa.verification_score) / 2, (sb.documentation_score + sb.verification_score) / 2, false, '%')],
      ['زمن الإجابة', _fmtDur(sa.duration_sec), _fmtDur(sb.duration_sec), _winnerCell(sa.duration_sec, sb.duration_sec, true, 'sec')],
      ['كلفة الإجابة', _fmtCost(sa.cost_usd, sa.cost_sar), _fmtCost(sb.cost_usd, sb.cost_sar), _winnerCell(sa.cost_usd, sb.cost_usd, true, '$')],
      ['عدد الكلمات (الإجمالي / المتن / الحواشي)', `<strong>${_arNum(sa.total_words)}</strong> كلمة<br><small>المتن: ${_arNum(sa.prose_words)} · الحواشي: ${_arNum(sa.footnote_words)}</small>`, `<strong>${_arNum(sb.total_words)}</strong> كلمة<br><small>المتن: ${_arNum(sb.prose_words)} · الحواشي: ${_arNum(sb.footnote_words)}</small>`, _winnerCell(sa.prose_words, sb.prose_words, false, '')],
      ['عدد الحواشي والأختام الموثقة', `${_arNum(sa.footnotes)} حاشية · <strong>${_arNum(sa.stamps)}</strong> ختم`, `${_arNum(sb.footnotes)} حاشية · <strong>${_arNum(sb.stamps)}</strong> ختم`, _winnerCell(sa.stamps, sb.stamps, false, '')],
      ['عدد الكتب والمصادر الفريدة', `${_arNum(sa.unique_books)} كتابًا فريدًا`, `${_arNum(sb.unique_books)} كتابًا فريدًا`, _winnerCell(sa.unique_books, sb.unique_books, false, '')],
      ['ملاحظات التوثيق (بلا ختم / يحتاج مراجعة)', `${_arNum((sa.unstamped || 0) + (sa.unresolved || 0))} بلا ختم · ${_arNum(sa.mismatches || 0)} مراجعة`, `${_arNum((sb.unstamped || 0) + (sb.unresolved || 0))} بلا ختم · ${_arNum(sb.mismatches || 0)} مراجعة`, _winnerCell(issuesA, issuesB, true, '')],
      ['كثافة التوثيق وسلامة الأختام', `${sa.stamps_per_1k || 0} ختم/١٠٠٠ كلمة · سلامة ${sa.stamp_clean_pct || 0}%`, `${sb.stamps_per_1k || 0} ختم/١٠٠٠ كلمة · سلامة ${sb.stamp_clean_pct || 0}%`, _winnerCell(sa.stamp_clean_pct, sb.stamp_clean_pct, false, '%')],
      ['الاقتباسات الحرفية والمباحث', `${_arNum(sa.quotes_count)} شاهدًا · ${_arNum(sa.sections_count)} محورًا`, `${_arNum(sb.quotes_count)} شاهدًا · ${_arNum(sb.sections_count)} محورًا`, _winnerCell(sa.quotes_count, sb.quotes_count, false, '')],
      ['سرعة الإنتاج وكلفة كل ١٠٠٠ كلمة', `${sa.words_per_sec || 0} كلمة/ث · ${sa.cost_per_1k_usd ? '$' + sa.cost_per_1k_usd.toFixed(4) : '—'}`, `${sb.words_per_sec || 0} كلمة/ث · ${sb.cost_per_1k_usd ? '$' + sb.cost_per_1k_usd.toFixed(4) : '—'}`, _winnerCell(sa.words_per_sec, sb.words_per_sec, false, '')],
    ];

    const matrixHtml = (Array.isArray(an.head_to_head_matrix) && an.head_to_head_matrix.length) ? `
      <div class="rc-card">
        <div class="rc-card-title">⚖️ جدول التحكيم المحوري بين البحثين</div>
        <div class="rc-table-wrap">
          <table class="rc-table rc-matrix-table">
            <thead>
              <tr>
                <th style="width:18%;">محور التحكيم</th>
                <th style="width:32%;color:${COLOR_A};">البحث «أ» (${_esc(nameA)})</th>
                <th style="width:32%;color:${COLOR_B};">البحث «ب» (${_esc(nameB)})</th>
                <th style="width:18%;">الأرجح</th>
              </tr>
            </thead>
            <tbody>
              ${an.head_to_head_matrix.map(r => {
                const badge = r.winner === 'A'
                  ? `<span class="rc-win-a">🏆 البحث «أ»</span>`
                  : (r.winner === 'B' ? `<span class="rc-win-b">🏆 البحث «ب»</span>` : `<span class="rc-win-tie">⚖️ متقارب</span>`);
                return `<tr>
                  <td><strong>${_esc(r.axis)}</strong></td>
                  <td>${_esc(r.verdict_a)}</td>
                  <td>${_esc(r.verdict_b)}</td>
                  <td>${badge}${r.note ? `<div class="rc-matrix-note">${_esc(r.note)}</div>` : ''}</td>
                </tr>`;
              }).join('')}
            </tbody>
          </table>
        </div>
      </div>
    ` : '';

    const renderCritiqueColumn = (crit, label, modelDisp, accent) => `
      <div class="rc-crit-col" style="--rc-accent:${accent};">
        <div class="rc-crit-col-head">
          <span class="rc-pair-badge">البحث «${label}»</span>
          <strong>${_esc(modelDisp)}</strong>
        </div>

        <div class="rc-crit-block">
          <h5>🏛️ جودة البحث ومنهجه العام</h5>
          <p>${_esc(crit.quality_summary || '—')}</p>
        </div>

        <div class="rc-crit-block">
          <h5>🎯 الاستغراق والشمول للمطلوب</h5>
          <p>${_esc(crit.coverage_assessment || '—')}</p>
        </div>

        <div class="rc-crit-block">
          <h5>🔬 الضبط والدقة العلمية واللغوية</h5>
          <p>${_esc(crit.precision_assessment || '—')}</p>
        </div>

        <div class="rc-crit-block is-good">
          <h5>✅ الإيجابيات ومواطن القوة</h5>
          ${_bulletListHtml(crit.positives, 'لم تُسجّل إيجابيات إضافية.')}
        </div>

        <div class="rc-crit-block is-star">
          <h5>✨ المزايا الفريدة ونقاط التميّز</h5>
          ${_bulletListHtml(crit.distinctions, 'لم تُسجّل مزايا منفردة إضافية.')}
        </div>

        <div class="rc-crit-block is-warn">
          <h5>⚠️ السلبيات والمآخذ</h5>
          ${_bulletListHtml(crit.negatives, 'لم تُسجّل سلبيات جوهرية.')}
        </div>

        <div class="rc-crit-block is-gap">
          <h5>🕳️ الفجوات العلمية</h5>
          ${_bulletListHtml(crit.gaps, 'لا توجد فجوات علمية مؤثرة.')}
        </div>

        <div class="rc-crit-block is-dev">
          <h5>↪️ الانحرافات والاستطرادات</h5>
          ${_bulletListHtml(crit.deviations, 'ملتزم بصلب المطلوب بلا انحراف.')}
        </div>

        <div class="rc-crit-block is-defect">
          <h5>⚖️ القصور والعلل المؤثرة في التحكيم</h5>
          ${_bulletListHtml(crit.defects_for_arbitration, 'لا توجد علل تحكيمية قادحة.')}
        </div>
      </div>
    `;

    body.innerHTML = `
      <!-- ===================== القسم 1: الإحصاءات والرسوم البيانية ===================== -->
      <section class="rc-section" data-sec="stats">
        <div class="rc-sec-header">
          <span class="rc-sec-num">١</span>
          <div>
            <h4>قسم الإحصاءات والمؤشرات البصرية</h4>
            <p>مقارنة رقمية حتمية بين النموذجين في الجودة والزمن والكلفة والحجم والتوثيق والأصالة</p>
          </div>
        </div>

        <div class="rc-card">
          <div class="rc-table-wrap">
            <table class="rc-table">
              <thead>
                <tr>
                  <th style="width:24%;">المعيار الإحصائي</th>
                  <th style="width:28%;color:${COLOR_A};">البحث «أ» (${_esc(nameA)})</th>
                  <th style="width:28%;color:${COLOR_B};">البحث «ب» (${_esc(nameB)})</th>
                  <th style="width:20%;">الأفضل / الفارق</th>
                </tr>
              </thead>
              <tbody>
                ${statRows.map(r => `
                  <tr>
                    <td><strong>${r[0]}</strong></td>
                    <td>${r[1]}</td>
                    <td>${r[2]}</td>
                    <td>${r[3]}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>
        </div>

        <div class="rc-charts-grid-3">
          <div class="rc-chart-card">
            <div class="rc-chart-title">📈 مؤشرات الدقة وجودة التوثيق (%)</div>
            <div id="rcChartQualityBars" class="rc-chart-canvas"></div>
          </div>
          <div class="rc-chart-card">
            <div class="rc-chart-title">📚 الثراء العلمي والكثافة المرجعية</div>
            <div id="rcChartVolume" class="rc-chart-canvas"></div>
          </div>
          <div class="rc-chart-card">
            <div class="rc-chart-title">⚡ كفاءة الزمن والكلفة وسرعة الإنتاج</div>
            <div id="rcChartEfficiency" class="rc-chart-canvas"></div>
          </div>
        </div>
      </section>

      <!-- ===================== القسم 2: النقد والمقارنة العلمية ===================== -->
      <section class="rc-section" data-sec="critique">
        <div class="rc-sec-header">
          <span class="rc-sec-num">٢</span>
          <div>
            <h4>قسم النقد والمقارنة العلمية التحكيمية</h4>
            <p>تشريح علمي لجودة البحث وإيجابياته وسلبياته وفجواته وانحرافاته واستغراقه وضبطه وتميّزه وعلل التحكيم</p>
          </div>
        </div>

        ${an.executive_summary ? `
          <div class="rc-exec-summary">
            <div class="rc-exec-label">🧭 الخلاصة التحكيمية</div>
            <p>${_esc(an.executive_summary)}</p>
          </div>
        ` : ''}

        ${matrixHtml}

        <div class="rc-crit-columns">
          ${renderCritiqueColumn(ca, 'أ', nameA, COLOR_A)}
          ${renderCritiqueColumn(cb, 'ب', nameB, COLOR_B)}
        </div>
      </section>

      <!-- ===================== القسم 3: النتيجة النهائية مع الرسوم البصرية ===================== -->
      <section class="rc-section" data-sec="verdict">
        <div class="rc-sec-header">
          <span class="rc-sec-num">٣</span>
          <div>
            <h4>قسم النتيجة النهائية: من الأفضل؟</h4>
            <p>الحكم التحكيمي النهائي الموزون مع الرسوم البيانية المقارنة عبر جميع المعايير السبعة</p>
          </div>
        </div>

        <div class="rc-verdict-hero" style="--rc-win:${winColor};">
          <div class="rc-verdict-trophy">🏆</div>
          <div class="rc-verdict-main">
            <div class="rc-verdict-kicker">الحكم النهائي للتحكيم العلمي</div>
            <h3 class="rc-verdict-winner">${_esc(an.winner_title || winName)}</h3>
            <p class="rc-verdict-rationale">${_esc(an.winner_rationale || '')}</p>
            <div class="rc-verdict-pills">
              <span class="rc-vp-a">البحث «أ» (${_esc(nameA)}): <strong>${_arNum(scoreA)} / ١٠٠</strong></span>
              <span class="rc-vp-b">البحث «ب» (${_esc(nameB)}): <strong>${_arNum(scoreB)} / ١٠٠</strong></span>
              <span class="rc-vp-gap">فارق التحكيم: <strong>${_arNum(Math.abs(scoreA - scoreB))} نقطة</strong></span>
            </div>
          </div>
        </div>

        <div class="rc-verdict-charts-grid">
          <div class="rc-chart-card rc-chart-tall">
            <div class="rc-chart-title">🕸️ رادار التحكيم العلمي السباعي (البحث «أ» مقابل البحث «ب»)</div>
            <div id="rcChartRadar" class="rc-chart-canvas-lg"></div>
          </div>
          <div class="rc-chart-card rc-chart-tall">
            <div class="rc-chart-title">🎯 مقياسا النتيجة النهائية الموزونة</div>
            <div class="rc-dual-gauges">
              <div id="rcChartGaugeA" class="rc-gauge-slot"></div>
              <div id="rcChartGaugeB" class="rc-gauge-slot"></div>
            </div>
            <div class="rc-chart-title" style="margin-top:8px;">⚖️ هامش التفوق في كل معيار (+ لصالح أ / ب)</div>
            <div id="rcChartDelta" class="rc-chart-canvas-sm"></div>
          </div>
        </div>

        <div class="rc-when-grid">
          <div class="rc-when-card" style="--rc-accent:${COLOR_A};">
            <h5>متى تختار البحث «أ» (${_esc(nameA)})؟</h5>
            <p>${_esc(an.when_choose_a || 'عند الحاجة إلى المزايا المنهجية والتوثيقية البارزة في البحث «أ».')}</p>
          </div>
          <div class="rc-when-card" style="--rc-accent:${COLOR_B};">
            <h5>متى تختار البحث «ب» (${_esc(nameB)})؟</h5>
            <p>${_esc(an.when_choose_b || 'عند الحاجة إلى المزايا المنهجية والتوثيقية البارزة في البحث «ب».')}</p>
          </div>
        </div>

        ${Array.isArray(an.arbitration_recommendations) && an.arbitration_recommendations.length ? `
          <div class="rc-card rc-rec-card" style="margin-top:14px;">
            <div class="rc-card-title">💡 توصيات التحكيم للاستفادة القصوى من البحثين</div>
            ${_bulletListHtml(an.arbitration_recommendations, '')}
            <div class="rc-rec-action-bar">
              <button type="button" class="rc-btn-merge-cta" onclick="openResearchMergeModal()">
                <span>✨ تطبيق التوصية ودمج البحثين الآن</span>
              </button>
              <span class="rc-rec-action-hint">يدمج البحثين بنموذج تحريري متقدم (يُوصى بـ Claude Opus 5.5) مع استعادة جميع أختام الشاملة وتدقيقها آليًا دون اختلاق أي إحالة</span>
            </div>
          </div>
        ` : `
          <div class="rc-rec-action-bar" style="margin-top:14px;">
            <button type="button" class="rc-btn-merge-cta" onclick="openResearchMergeModal()">
              <span>✨ دمج البحثين وإنتاج النسخة المحكمة الآن</span>
            </button>
          </div>
        `}
      </section>
    `;

    // رسم جميع شارتات ECharts بعد استقرار DOM
    setTimeout(() => _renderAllECharts(data), 45);
  }

  // -------------------------------------------------------------------------
  // 5) رسوم ECharts البصرية (مكتبة الشارتات المميزة لدينا)
  // -------------------------------------------------------------------------
  function _renderAllECharts(data) {
    if (!window.echarts) return;
    const th = _getThemeTokens();
    const sa = data.stats_a || {};
    const sb = data.stats_b || {};
    const an = data.analysis || {};
    const scA = an.scores_a || {};
    const scB = an.scores_b || {};
    const nA = `أ: ${sa.model_display || 'النموذج أ'}`;
    const nB = `ب: ${sb.model_display || 'النموذج ب'}`;
    const gridLine = th.isDark ? 'rgba(255,255,255,0.09)' : 'rgba(130,110,85,0.14)';

    // (1) شارت مؤشرات الجودة المئوية
    const c1 = _initEChart('rcChartQualityBars');
    if (c1) {
      c1.setOption({
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { top: 2, textStyle: { color: th.text, fontSize: 11 } },
        grid: { left: 36, right: 14, top: 38, bottom: 38 },
        xAxis: {
          type: 'category',
          data: ['الجودة', 'التوثيق', 'التحقق', 'التنوع', 'سلامة الأختام'],
          axisLabel: { color: th.muted, fontSize: 11 },
          axisLine: { lineStyle: { color: gridLine } },
        },
        yAxis: {
          type: 'value', max: 100,
          axisLabel: { color: th.muted, formatter: '{value}%', fontSize: 10 },
          splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
        },
        series: [
          {
            name: nA, type: 'bar', barMaxWidth: 20,
            itemStyle: {
              borderRadius: [6, 6, 0, 0],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: COLOR_A_LIGHT }, { offset: 1, color: COLOR_A }
              ]),
            },
            label: { show: true, position: 'top', formatter: '{c}%', fontSize: 10, color: th.text },
            data: [sa.overall_score || 0, sa.documentation_score || 0, sa.verification_score || 0, sa.diversity_score || 0, Math.round(sa.stamp_clean_pct || 0)],
          },
          {
            name: nB, type: 'bar', barMaxWidth: 20,
            itemStyle: {
              borderRadius: [6, 6, 0, 0],
              color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: COLOR_B_LIGHT }, { offset: 1, color: COLOR_B }
              ]),
            },
            label: { show: true, position: 'top', formatter: '{c}%', fontSize: 10, color: th.text },
            data: [sb.overall_score || 0, sb.documentation_score || 0, sb.verification_score || 0, sb.diversity_score || 0, Math.round(sb.stamp_clean_pct || 0)],
          },
        ],
      });
    }

    // (2) شارت الثراء العلمي والكثافة المرجعية
    const c2 = _initEChart('rcChartVolume');
    if (c2) {
      c2.setOption({
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { top: 2, textStyle: { color: th.text, fontSize: 11 } },
        grid: { left: 78, right: 26, top: 34, bottom: 20 },
        xAxis: {
          type: 'value',
          axisLabel: { color: th.muted, fontSize: 10 },
          splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
        },
        yAxis: {
          type: 'category',
          data: ['الشواهد', 'الكتب الفريدة', 'الحواشي', 'الأختام', 'كلمات المتن (÷100)'],
          axisLabel: { color: th.text, fontSize: 11 },
          axisLine: { lineStyle: { color: gridLine } },
        },
        series: [
          {
            name: nA, type: 'bar', barMaxWidth: 14,
            itemStyle: { borderRadius: [0, 6, 6, 0], color: COLOR_A },
            label: { show: true, position: 'right', fontSize: 10, color: th.text },
            data: [sa.quotes_count || 0, sa.unique_books || 0, sa.footnotes || 0, sa.stamps || 0, Math.round((sa.prose_words || 0) / 100)],
          },
          {
            name: nB, type: 'bar', barMaxWidth: 14,
            itemStyle: { borderRadius: [0, 6, 6, 0], color: COLOR_B },
            label: { show: true, position: 'right', fontSize: 10, color: th.text },
            data: [sb.quotes_count || 0, sb.unique_books || 0, sb.footnotes || 0, sb.stamps || 0, Math.round((sb.prose_words || 0) / 100)],
          },
        ],
      });
    }

    // (3) شارت الكفاءة (الزمن، الكلفة، السرعة)
    const c3 = _initEChart('rcChartEfficiency');
    if (c3) {
      c3.setOption({
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { top: 2, textStyle: { color: th.text, fontSize: 11 } },
        grid: { left: 38, right: 16, top: 38, bottom: 38 },
        xAxis: {
          type: 'category',
          data: ['الزمن (ث)', 'الكلفة (هللة)', 'السرعة (كلمة/ث)', 'ختم/١٠٠٠ كلمة'],
          axisLabel: { color: th.muted, fontSize: 10.5 },
          axisLine: { lineStyle: { color: gridLine } },
        },
        yAxis: {
          type: 'value',
          axisLabel: { color: th.muted, fontSize: 10 },
          splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
        },
        series: [
          {
            name: nA, type: 'bar', barMaxWidth: 20,
            itemStyle: { borderRadius: [6, 6, 0, 0], color: COLOR_A_LIGHT },
            label: { show: true, position: 'top', fontSize: 10, color: th.text },
            data: [Math.round(sa.duration_sec || 0), Math.round((sa.cost_sar || 0) * 100), Number(sa.words_per_sec || 0), Number(sa.stamps_per_1k || 0)],
          },
          {
            name: nB, type: 'bar', barMaxWidth: 20,
            itemStyle: { borderRadius: [6, 6, 0, 0], color: COLOR_B_LIGHT },
            label: { show: true, position: 'top', fontSize: 10, color: th.text },
            data: [Math.round(sb.duration_sec || 0), Math.round((sb.cost_sar || 0) * 100), Number(sb.words_per_sec || 0), Number(sb.stamps_per_1k || 0)],
          },
        ],
      });
    }

    // (4) رادار التحكيم العلمي السباعي
    const c4 = _initEChart('rcChartRadar');
    if (c4) {
      const dims = [
        { key: 'research_quality', name: 'جودة البحث', max: 100 },
        { key: 'coverage', name: 'الاستغراق والشمول', max: 100 },
        { key: 'precision', name: 'الضبط والدقة', max: 100 },
        { key: 'documentation', name: 'التوثيق والأصالة', max: 100 },
        { key: 'discipline', name: 'سلامة المنهج', max: 100 },
        { key: 'distinction', name: 'التميّز والإضافة', max: 100 },
        { key: 'efficiency', name: 'الكفاءة والقيمة', max: 100 },
      ];
      c4.setOption({
        backgroundColor: 'transparent',
        tooltip: { trigger: 'item' },
        legend: { bottom: 4, textStyle: { color: th.text, fontSize: 12, fontWeight: 600 } },
        radar: {
          radius: '64%',
          center: ['50%', '46%'],
          indicator: dims.map(d => ({ name: d.name, max: d.max })),
          axisName: { color: th.text, fontSize: 11.5, fontWeight: 600 },
          splitArea: { areaStyle: { color: th.isDark ? ['rgba(255,255,255,0.03)', 'rgba(255,255,255,0.06)'] : ['rgba(180,150,110,0.04)', 'rgba(180,150,110,0.09)'] } },
          splitLine: { lineStyle: { color: gridLine } },
          axisLine: { lineStyle: { color: gridLine } },
        },
        series: [{
          type: 'radar',
          symbolSize: 7,
          data: [
            {
              value: dims.map(d => Number(scA[d.key] || 0)),
              name: nA,
              lineStyle: { color: COLOR_A, width: 2.6 },
              itemStyle: { color: COLOR_A },
              areaStyle: { color: 'rgba(15, 118, 110, 0.22)' },
            },
            {
              value: dims.map(d => Number(scB[d.key] || 0)),
              name: nB,
              lineStyle: { color: COLOR_B, width: 2.6 },
              itemStyle: { color: COLOR_B },
              areaStyle: { color: 'rgba(124, 58, 237, 0.20)' },
            },
          ],
        }],
      });
    }

    // (5) مقياسا النتيجة النهائية (Gauge A & Gauge B)
    const renderMiniGauge = (elId, val, label, color) => {
      const g = _initEChart(elId);
      if (!g) return;
      g.setOption({
        backgroundColor: 'transparent',
        series: [{
          type: 'gauge',
          startAngle: 205, endAngle: -25,
          min: 0, max: 100,
          radius: '92%', center: ['50%', '62%'],
          progress: { show: true, roundCap: true, width: 13, itemStyle: { color } },
          pointer: { show: false },
          axisLine: { roundCap: true, lineStyle: { width: 13, color: [[1, th.isDark ? 'rgba(255,255,255,0.12)' : 'rgba(150,130,95,0.18)']] } },
          axisTick: { show: false }, splitLine: { show: false }, axisLabel: { show: false },
          title: { show: true, offsetCenter: [0, '38%'], fontSize: 11.5, fontWeight: 700, color: th.text, width: 130, overflow: 'truncate' },
          detail: { valueAnimation: true, fontSize: 26, fontWeight: 800, color, offsetCenter: [0, '4%'], formatter: '{value}' },
          data: [{ value: Math.round(Number(val || 0)), name: label }],
        }],
      });
    };
    renderMiniGauge('rcChartGaugeA', an.winner_score_a, `أ: ${sa.model_display || 'أ'}`, COLOR_A);
    renderMiniGauge('rcChartGaugeB', an.winner_score_b, `ب: ${sb.model_display || 'ب'}`, COLOR_B);

    // (6) مخطط هامش التفوق في كل معيار (Diverging Bar Chart)
    const c6 = _initEChart('rcChartDelta');
    if (c6) {
      const axes = [
        ['جودة البحث', 'research_quality'],
        ['الاستغراق', 'coverage'],
        ['الضبط والدقة', 'precision'],
        ['التوثيق', 'documentation'],
        ['سلامة المنهج', 'discipline'],
        ['التميّز', 'distinction'],
        ['الكفاءة', 'efficiency'],
      ];
      const deltas = axes.map(([lbl, k]) => {
        const d = Number(scA[k] || 0) - Number(scB[k] || 0);
        return {
          value: d,
          itemStyle: {
            color: d > 0 ? COLOR_A : (d < 0 ? COLOR_B : '#94a3b8'),
            borderRadius: d >= 0 ? [0, 5, 5, 0] : [5, 0, 0, 5],
          },
        };
      });
      const maxAbs = Math.max(10, ...deltas.map(x => Math.abs(x.value)));
      c6.setOption({
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'axis', axisPointer: { type: 'shadow' },
          formatter: (params) => {
            const p = params[0];
            if (!p) return '';
            const v = Number(p.value || 0);
            if (v > 0) return `${p.name}: تفوّق البحث «أ» بـ +${v} نقطة`;
            if (v < 0) return `${p.name}: تفوّق البحث «ب» بـ +${Math.abs(v)} نقطة`;
            return `${p.name}: تعادل تام`;
          },
        },
        grid: { left: 82, right: 24, top: 10, bottom: 22 },
        xAxis: {
          type: 'value', min: -maxAbs, max: maxAbs,
          axisLabel: { color: th.muted, fontSize: 10, formatter: (v) => v > 0 ? `أ +${v}` : (v < 0 ? `ب +${Math.abs(v)}` : '0') },
          splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
        },
        yAxis: {
          type: 'category',
          data: axes.map(x => x[0]),
          axisLabel: { color: th.text, fontSize: 11 },
          axisLine: { lineStyle: { color: gridLine } },
        },
        series: [{
          type: 'bar', barMaxWidth: 14,
          label: {
            show: true,
            position: 'inside',
            color: '#fff',
            fontSize: 10,
            formatter: (p) => p.value === 0 ? '' : (p.value > 0 ? `+${p.value}` : `+${Math.abs(p.value)}`),
          },
          data: deltas,
        }],
      });
    }
  }

  window.addEventListener('resize', () => {
    _rcCharts.forEach(ch => { try { if (ch && !ch.isDisposed()) ch.resize(); } catch (_) {} });
  });

  // -------------------------------------------------------------------------
  // 6) نسخ وطباعة تقرير المقارنة
  // -------------------------------------------------------------------------
  function copyResearchCompareReport() {
    if (!_rcLastReport) return;
    const sa = _rcLastReport.stats_a || {};
    const sb = _rcLastReport.stats_b || {};
    const an = _rcLastReport.analysis || {};
    const lines = [
      `تقرير المقارنة والتحكيم العلمي — نموذج التحكيم: ${_modelTitle(_rcLastReport.judge_model)}`,
      `==================================================`,
      `البحث «أ»: ${sa.model_display} | الجودة: ${sa.overall_score}% | الكلمات: ${sa.total_words} | الحواشي: ${sa.footnotes} | الأختام: ${sa.stamps} | الزمن: ${_fmtDur(sa.duration_sec)} | الكلفة: ${_fmtCost(sa.cost_usd, sa.cost_sar)}`,
      `البحث «ب»: ${sb.model_display} | الجودة: ${sb.overall_score}% | الكلمات: ${sb.total_words} | الحواشي: ${sb.footnotes} | الأختام: ${sb.stamps} | الزمن: ${_fmtDur(sb.duration_sec)} | الكلفة: ${_fmtCost(sb.cost_usd, sb.cost_sar)}`,
      ``,
      `الخلاصة التحكيمية: ${an.executive_summary || ''}`,
      `الحكم النهائي: ${an.winner_title || an.overall_winner} (أ: ${an.winner_score_a}/100 | ب: ${an.winner_score_b}/100)`,
      `تعليل الحكم: ${an.winner_rationale || ''}`,
    ];
    navigator.clipboard.writeText(lines.join('\n')).then(() => {
      if (typeof showToast === 'function') showToast('📋 تم نسخ ملخص تقرير المقارنة بنجاح');
    }).catch(() => {});
  }

  function _buildCompareReportPdfHtml() {
    const body = document.getElementById('rcResultsBody');
    if (!body) return null;
    const sub = document.getElementById('rcResultsSubtitle')?.textContent || '';
    const clone = body.cloneNode(true);
    // إظهار جميع الأقسام الثلاثة في ملف PDF حتى لو كان المستخدم يطالع تبويبًا واحدًا
    clone.querySelectorAll('.rc-section').forEach(sec => { sec.style.display = ''; });
    // تحويل جميع شارتات ECharts إلى صور PNG عالية الدقة (2x) بخلفية بيضاء نظيفة
    _rcCharts.forEach(ch => {
      try {
        const dom = ch.getDom();
        if (!dom || !dom.id) return;
        const target = clone.querySelector('#' + CSS.escape(dom.id));
        if (!target) return;
        const url = ch.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: '#ffffff' });
        target.innerHTML = `<img src="${url}" style="width:100%;height:auto;display:block;border-radius:8px;">`;
        target.style.height = 'auto';
      } catch (_) {}
    });

    const dateStr = new Date().toLocaleDateString('ar-SA', { year: 'numeric', month: 'long', day: 'numeric' });
    return `<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
      <title>تقرير المقارنة والتحكيم العلمي — المغني</title>
      <style>
        @page { size: A4 portrait; margin: 13mm 11mm; }
        * { box-sizing: border-box; }
        body {
          font-family: 'Geeza Pro', 'Amiri', 'Cairo', 'Segoe UI', Tahoma, sans-serif;
          color: #1f2937;
          margin: 0;
          padding: 0;
          line-height: 1.72;
          background: #ffffff;
          font-size: 12.5px;
        }
        .pdf-banner {
          border-radius: 14px;
          padding: 14px 18px;
          margin-bottom: 16px;
          background: linear-gradient(135deg, #f0fdfa, #f5f3ff);
          border: 1.5px solid #cbd5e1;
        }
        .pdf-banner h1 { margin: 0 0 4px; font-size: 18px; color: #0f172a; }
        .pdf-banner p { margin: 0; font-size: 11.8px; color: #475569; }
        .rc-section { margin-bottom: 18px; }
        .rc-sec-header { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; border-bottom: 1.5px solid #e2e8f0; padding-bottom: 6px; break-after: avoid; }
        .rc-sec-num { width: 26px; height: 26px; border-radius: 8px; background: #0f766e; color: #fff; font-weight: 800; font-size: 13px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
        .rc-sec-header h4 { margin: 0; font-size: 15px; color: #0f172a; }
        .rc-sec-header p { margin: 2px 0 0; font-size: 11px; color: #64748b; }
        .rc-card, .rc-chart-card, .rc-crit-col, .rc-verdict-hero, .rc-when-card, .rc-exec-summary {
          border: 1px solid #e2e8f0;
          border-radius: 12px;
          padding: 11px 13px;
          background: #ffffff;
          margin-bottom: 11px;
        }
        .rc-chart-card, .rc-verdict-hero, .rc-when-card, .rc-crit-block { break-inside: avoid; page-break-inside: avoid; }
        .rc-card-title, .rc-chart-title { font-size: 13px; font-weight: 800; color: #0f172a; margin-bottom: 7px; }
        table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
        th, td { border: 1px solid #e2e8f0; padding: 7px 8px; text-align: right; vertical-align: top; }
        th { background: #f8fafc; font-weight: 800; color: #0f172a; }
        .rc-kpi-num { font-size: 13.5px; font-weight: 800; }
        .rc-grade-chip { display: inline-block; padding: 1px 6px; border-radius: 999px; font-size: 10px; background: #ccfbf1; color: #0f766e; font-weight: 700; }
        .rc-win-a { display: inline-block; padding: 2px 7px; border-radius: 999px; background: #ccfbf1; color: #0f766e; font-weight: 700; font-size: 10.5px; }
        .rc-win-b { display: inline-block; padding: 2px 7px; border-radius: 999px; background: #ede9fe; color: #6d28d9; font-weight: 700; font-size: 10.5px; }
        .rc-win-tie { display: inline-block; padding: 2px 7px; border-radius: 999px; background: #f1f5f9; color: #475569; font-weight: 600; font-size: 10.5px; }
        .rc-charts-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
        .rc-crit-columns, .rc-verdict-charts-grid, .rc-when-grid, .rc-dual-gauges { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 11px; }
        .rc-pair-badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 700; color: #fff; background: #0f766e; margin-left: 6px; }
        .rc-crit-col-head { font-size: 13.5px; font-weight: 800; padding-bottom: 7px; margin-bottom: 8px; border-bottom: 1px dashed #cbd5e1; }
        .rc-crit-block { padding: 8px 10px; border-radius: 9px; margin-bottom: 8px; background: #f8fafc; border-right: 3px solid #0f766e; }
        .rc-crit-block.is-good { border-right-color: #16a34a; background: #f0fdf4; }
        .rc-crit-block.is-star { border-right-color: #0284c7; background: #f0f9ff; }
        .rc-crit-block.is-warn { border-right-color: #d97706; background: #fffbeb; }
        .rc-crit-block.is-gap  { border-right-color: #dc2626; background: #fef2f2; }
        .rc-crit-block.is-dev  { border-right-color: #9333ea; background: #faf5ff; }
        .rc-crit-block.is-defect { border-right-color: #991b1b; background: #fef2f2; }
        .rc-crit-block h5 { margin: 0 0 4px; font-size: 12px; color: #0f172a; }
        .rc-crit-block p { margin: 0; font-size: 11.8px; }
        .rc-crit-list { margin: 3px 0 0; padding-right: 16px; font-size: 11.5px; }
        .rc-crit-list li { margin-bottom: 3px; }
        .rc-exec-summary { background: #f8fafc; border-right: 4px solid #7c3aed; }
        .rc-exec-label { font-weight: 800; color: #0f766e; margin-bottom: 4px; }
        .rc-verdict-hero { display: flex; gap: 12px; align-items: flex-start; background: linear-gradient(135deg, #f0fdfa, #fffbeb); border: 2px solid #0f766e; }
        .rc-verdict-trophy { font-size: 32px; line-height: 1; }
        .rc-verdict-kicker { font-size: 11px; font-weight: 800; color: #0f766e; }
        .rc-verdict-winner { margin: 2px 0 6px; font-size: 16px; color: #0f172a; }
        .rc-verdict-rationale { margin: 0 0 8px; font-size: 12px; }
        .rc-verdict-pills { display: flex; flex-wrap: wrap; gap: 6px; font-size: 11.2px; }
        .rc-vp-a { padding: 3px 9px; border-radius: 999px; background: #ccfbf1; color: #0f766e; }
        .rc-vp-b { padding: 3px 9px; border-radius: 999px; background: #ede9fe; color: #6d28d9; }
        .rc-vp-gap { padding: 3px 9px; border-radius: 999px; background: #fef3c7; color: #b45309; }
        .rc-when-card h5 { margin: 0 0 4px; font-size: 12.5px; color: #0f172a; }
        .rc-when-card p { margin: 0; font-size: 11.8px; }
        .rc-matrix-note { font-size: 10.5px; color: #64748b; margin-top: 3px; }
        .rc-rec-action-bar { display: none !important; }
      </style></head><body>
      <div class="pdf-banner">
        <h1>⚖️ تقرير المقارنة والتحكيم العلمي بين البحثين — المغني</h1>
        <p>${_esc(sub)} · تاريخ التصدير: ${_esc(dateStr)}</p>
      </div>
      ${clone.innerHTML}
    </body></html>`;
  }

  async function exportResearchComparePdf() {
    const html = _buildCompareReportPdfHtml();
    if (!html) return;
    const btn = document.getElementById('rcExportPdfBtn');
    const origText = btn ? btn.innerHTML : '';
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '⏳ جارٍ تصدير PDF…';
    }
    const sa = (_rcLastReport && _rcLastReport.stats_a) || {};
    const sb = (_rcLastReport && _rcLastReport.stats_b) || {};
    const safeTitle = `مقارنة_${(sa.model_display || 'أ')}_ضد_${(sb.model_display || 'ب')}`.replace(/[\s/\\:*?"<>|]+/g, '_').slice(0, 70);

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
      setTimeout(() => {
        a.remove();
        URL.revokeObjectURL(url);
      }, 1500);
      if (typeof showToast === 'function') showToast('📄 تم تصدير تقرير المقارنة بصيغة PDF بنجاح');
    } catch (_) {
      // خط رجعة في حال عدم توفر متصفح Playwright/Chrome للتوليد الخادمي
      const w = window.open('', '_blank', 'width=1050,height=850');
      if (w) {
        w.document.write(html.replace('</body>', '<script>setTimeout(() => window.print(), 350);</script></body>'));
        w.document.close();
      } else if (typeof showToast === 'function') {
        showToast('تعذر تصدير ملف PDF — يرجى المحاولة مرة أخرى.', 3500);
      }
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origText || '📄 تصدير PDF';
      }
    }
  }

  function _findLatestSavedEntryForSession(session) {
    if (!session) return null;
    const all = _getAllSavedEntries(session);
    const prefix = `${session.id}::`;
    let best = null;
    Object.values(all).forEach(entry => {
      if (!entry || !entry.data) return;
      const belongs = (
        (session.research_comparisons && session.research_comparisons[entry.pairKey])
        || String(entry.keyA || '').startsWith(prefix)
        || String(entry.keyB || '').startsWith(prefix)
      );
      if (belongs && (!best || String(entry.savedAt || '') > String(best.savedAt || ''))) {
        best = entry;
      }
    });
    return best;
  }

  function hasSavedResearchComparison(session) {
    return !!_findLatestSavedEntryForSession(session);
  }

  function openLatestSessionComparison(explicitChatId) {
    const sess = _getCurrentSession(explicitChatId);
    const best = _findLatestSavedEntryForSession(sess);
    if (!best || !best.pairKey) {
      if (typeof showToast === 'function') showToast('لا توجد مقارنة محفوظة لهذه المحادثة بعد.', 3000);
      return;
    }
    openSavedResearchComparison(best.pairKey, explicitChatId || (sess && sess.id));
  }

  function openSavedResearchComparison(pairKey, explicitChatId) {
    const sess = _getCurrentSession(explicitChatId);
    const all = _getAllSavedEntries(sess);
    const entry = all[String(pairKey || '')];
    if (!entry || !entry.data) {
      if (typeof showToast === 'function') showToast('لم يُعثر على المقارنة السابقة المحفوظة.', 3000);
      return;
    }
    const overlay = _ensureResultsModalEl();
    overlay.style.display = 'flex';
    _rcLastReport = entry.data;
    _rcLastPairKeys = { keyA: entry.keyA, keyB: entry.keyB };
    _renderCompareReport(entry.data);
  }

  // -------------------------------------------------------------------------
  // 7) دمج البحثين وفق توصية التحكيم وإنتاج النسخة المحكمة (v1.15.40)
  // -------------------------------------------------------------------------
  function _resolveAnswerRecordByKey(msgKey) {
    if (!msgKey) return null;
    const fromSel = _rcSelection.find(x => x && x.key === msgKey);
    if (fromSel && fromSel.content) return fromSel;
    const parts = String(msgKey).split('::');
    if (parts.length < 2) return null;
    const cid = parts[0];
    const idx = Number(parts[1]);
    if (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions)) {
      const sess = chatSessions.find(s => String(s.id) === cid);
      if (sess && Array.isArray(sess.messages) && sess.messages[idx]) {
        return _buildSelectionRecord(sess, idx);
      }
    }
    return null;
  }

  function _resolveCurrentComparePair() {
    if (_rcLastPairKeys && _rcLastPairKeys.keyA && _rcLastPairKeys.keyB) {
      const a = _resolveAnswerRecordByKey(_rcLastPairKeys.keyA);
      const b = _resolveAnswerRecordByKey(_rcLastPairKeys.keyB);
      if (a && b) return [a, b];
    }
    if (_rcSelection.length >= 2) return [_rcSelection[0], _rcSelection[1]];
    return null;
  }

  const MERGE_PRESET_MODELS = [
    { id: 'anthropic/claude-opus-5.5', badge: '🏆 موصى به #١', label: 'Claude Opus 5.5', note: 'الأدق تحريرًا وضبطًا لغويًا وتوثيقيًا' },
    { id: 'google/gemini-4-carbon', badge: '📚 سعة 200K', label: 'Gemini 4 Carbon', note: 'الأضخم استيعابًا للبحوث المطوّلة جدًا' },
    { id: 'openai/gpt-6.2-astra-pro', badge: '🧠 هيكلة صارمة', label: 'GPT-6.2 Astra Pro', note: 'أقوى تركيب منطقي وهيكلة تحكيمية' },
    { id: 'anthropic/claude-sonnet-5.5', badge: '⚡ متوازن', label: 'Claude Sonnet 5.5', note: 'توازن ممتاز بين الجودة والكلفة' },
  ];

  function _ensureMergeModalEl() {
    let overlay = document.getElementById('rcMergeModalOverlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'rcMergeModalOverlay';
    overlay.className = 'modal-overlay rc-modal-overlay';
    overlay.style.display = 'none';
    overlay.style.zIndex = '104000';
    overlay.innerHTML = `
      <div class="rc-picker-box rc-merge-box" role="dialog" aria-modal="true" aria-label="دمج البحثين وفق توصية التحكيم">
        <div class="rc-modal-head">
          <div class="rc-head-title-wrap">
            <span class="rc-head-icon">✨</span>
            <div>
              <h3>دمج البحثين وفق توصية التحكيم</h3>
              <p>يُنتج بحثًا واحدًا محكمًا يجمع مزايا البحثين ويسدّ فجواتهما، مع استعادة أختام الشاملة وتدقيقها آليًا دون اختلاق</p>
            </div>
          </div>
          <button type="button" class="rc-close-btn" onclick="closeResearchMergeModal()" aria-label="إغلاق" title="إغلاق">✕</button>
        </div>

        <div class="rc-picker-body" id="rcMergeModalBody">
          <div class="rc-merge-presets-wrap">
            <label class="rc-field-label">النماذج الموصى بها للدمج والتحرير المحكم (اختيار سريع):</label>
            <div class="rc-merge-presets" id="rcMergePresetChips">
              ${MERGE_PRESET_MODELS.map(m => `
                <button type="button" class="rc-preset-chip" data-mid="${_esc(m.id)}" onclick="rcSelectMergeModel('${_esc(m.id)}')">
                  <span class="rc-preset-badge">${_esc(m.badge)}</span>
                  <strong>${_esc(m.label)}</strong>
                  <small>${_esc(m.note)}</small>
                </button>
              `).join('')}
            </div>
          </div>

          <div class="rc-picker-grid" style="margin-top:14px;">
            <div class="rc-picker-col">
              <label class="rc-field-label">أو اختر أي نموذج آخر من القائمة:</label>
              <div class="custom-model-dropdown-wrapper rc-model-dd-wrapper" id="rcMergeModelWrapper">
                <button type="button" class="custom-model-dropdown-trigger rc-model-trigger" onclick="rcToggleMergeModelDropdown(event)">
                  <span class="custom-model-trigger-text" id="rcMergeModelTriggerText">Claude Opus 5.5</span>
                  <svg class="custom-model-trigger-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <path d="m6 9 6 6 6-6" />
                  </svg>
                </button>
                <div class="custom-model-dropdown-menu rc-model-menu" id="rcMergeModelMenu">
                  <div class="model-dropdown-search-box">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                      <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
                    </svg>
                    <input type="text" id="rcMergeModelSearchInput" class="model-dropdown-search-input"
                      placeholder="تصفية سريعة باسم النموذج أو المزود..." autocomplete="off" spellcheck="false">
                    <button type="button" class="model-dropdown-search-clear" id="rcMergeModelSearchClear" title="مسح">×</button>
                  </div>
                  <div class="mcpe-mp-chips rc-mp-chips" id="rcMergeProviderChips">
                    <button type="button" class="mcpe-mp-chip is-active" data-prov="all">الكل</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="anthropic">Anthropic</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="google">Google</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="openai">OpenAI</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="deepseek">DeepSeek</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="x-ai">xAI</button>
                    <button type="button" class="mcpe-mp-chip" data-prov="qwen">Qwen</button>
                  </div>
                  <div class="custom-model-options-list rc-model-options-list" id="rcMergeModelOptionsList"></div>
                </div>
              </div>
            </div>

            <div class="rc-picker-col">
              <label class="rc-field-label">توصيات وتوجيهات الدمج (قابلة للتعديل أو الإضافة):</label>
              <textarea id="rcMergeCustomNote" class="rc-merge-textarea" rows="4"
                placeholder="تُدرج توصية التحكيم تلقائيًا ويمكنك إضافة أي توجيه خاص هنا..."></textarea>
            </div>
          </div>

          <div id="rcMergeProgressBox" style="display:none;margin-top:16px;"></div>
        </div>

        <div class="rc-picker-footer" id="rcMergeModalFooter">
          <button type="button" class="rc-btn-primary" id="rcRunMergeBtn" onclick="runResearchMerge()">
            <span>✨ ابدأ الدمج المحكم الآن</span>
          </button>
          <button type="button" class="rc-btn-secondary" onclick="closeResearchMergeModal()">إلغاء</button>
        </div>
      </div>
    `;
    overlay.addEventListener('click', (ev) => {
      if (ev.target === overlay && !document.getElementById('rcRunMergeBtn')?.disabled) {
        closeResearchMergeModal();
      }
    });
    document.body.appendChild(overlay);

    const inp = overlay.querySelector('#rcMergeModelSearchInput');
    const clr = overlay.querySelector('#rcMergeModelSearchClear');
    inp.addEventListener('input', () => {
      _rcMergeQuery = inp.value || '';
      clr.style.display = _rcMergeQuery.trim() ? 'inline-block' : 'none';
      _renderMergeModelsList();
    });
    clr.addEventListener('click', () => {
      inp.value = '';
      _rcMergeQuery = '';
      clr.style.display = 'none';
      _renderMergeModelsList();
      inp.focus();
    });
    overlay.querySelectorAll('#rcMergeProviderChips .mcpe-mp-chip').forEach(btn => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        _rcMergeProvider = btn.dataset.prov || 'all';
        overlay.querySelectorAll('#rcMergeProviderChips .mcpe-mp-chip').forEach(b => b.classList.toggle('is-active', b === btn));
        _renderMergeModelsList();
      });
    });
    overlay.querySelector('.rc-merge-box').addEventListener('click', (ev) => {
      const wrap = document.getElementById('rcMergeModelWrapper');
      if (wrap && wrap.classList.contains('open') && !wrap.contains(ev.target)) {
        wrap.classList.remove('open');
        if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
      }
    });
    return overlay;
  }

  function rcToggleMergeModelDropdown(event) {
    if (event) event.stopPropagation();
    const wrap = document.getElementById('rcMergeModelWrapper');
    if (!wrap) return;
    const isOpen = wrap.classList.toggle('open');
    if (isOpen) {
      _renderMergeModelsList();
      const inp = document.getElementById('rcMergeModelSearchInput');
      if (inp) setTimeout(() => { inp.focus(); inp.select(); }, 40);
    } else if (typeof hideModelHoverCard === 'function') {
      hideModelHoverCard(true);
    }
  }

  async function _renderMergeModelsList() {
    const listEl = document.getElementById('rcMergeModelOptionsList');
    if (!listEl) return;
    if (!_rcModelsCache) _rcModelsCache = await _getAllAvailableModels();
    const q = (_rcMergeQuery || '').trim().toLowerCase();
    const prov = _rcMergeProvider || 'all';
    const filtered = _rcModelsCache.filter(m => {
      const idLow = String(m.id || '').toLowerCase();
      const nameLow = String(m.name || '').toLowerCase();
      if (prov !== 'all' && !idLow.startsWith(prov + '/') && !idLow.includes(prov)) return false;
      if (q && !idLow.includes(q) && !nameLow.includes(q)) return false;
      return true;
    });
    if (!filtered.length) {
      listEl.innerHTML = `<div class="custom-model-empty-msg">لا يوجد نموذج مطابق للبحث "${_esc(_rcMergeQuery)}"</div>`;
      return;
    }
    const groups = new Map();
    filtered.slice(0, 120).forEach(m => {
      const g = m.isLocal ? 'نماذج محلية' : (m.id.includes('/') ? m.id.split('/')[0].toUpperCase() : 'نماذج');
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(m);
    });
    let html = '';
    groups.forEach((items, gName) => {
      html += `<div class="model-group-title">${_esc(gName)}</div>`;
      items.forEach(m => {
        const active = m.id === _rcMergeModel;
        html += `<div class="custom-model-item${active ? ' active' : ''}" data-model-id="${_esc(m.id)}" data-model-name="${_esc(m.name)}" onclick="rcSelectMergeModel('${_esc(m.id).replace(/'/g, "\\'")}')"><span class="custom-model-item-name">${_esc(m.name)}</span></div>`;
      });
    });
    listEl.innerHTML = html;
  }

  function rcSelectMergeModel(modelId) {
    _rcMergeModel = String(modelId || 'anthropic/claude-opus-5.5').trim();
    try { localStorage.setItem('almoghni_rc_merge_model', _rcMergeModel); } catch (_) {}
    const trig = document.getElementById('rcMergeModelTriggerText');
    if (trig) trig.textContent = _modelTitle(_rcMergeModel);
    document.querySelectorAll('#rcMergePresetChips .rc-preset-chip').forEach(ch => {
      ch.classList.toggle('is-active', ch.getAttribute('data-mid') === _rcMergeModel);
    });
    const wrap = document.getElementById('rcMergeModelWrapper');
    if (wrap) wrap.classList.remove('open');
    if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
    _renderMergeModelsList();
  }

  async function openResearchMergeModal() {
    const pair = _resolveCurrentComparePair();
    if (!pair) {
      if (typeof showToast === 'function') showToast('تعذر العثور على نصّي البحثين لإجراء الدمج — أعد تحديدهما من المحادثة.', 3500);
      return;
    }
    const overlay = _ensureMergeModalEl();
    _rcModelsCache = await _getAllAvailableModels();
    const savedM = (() => { try { return localStorage.getItem('almoghni_rc_merge_model') || ''; } catch (_) { return ''; } })();
    _rcMergeModel = savedM || 'anthropic/claude-opus-5.5';
    rcSelectMergeModel(_rcMergeModel);

    const an = (_rcLastReport && _rcLastReport.analysis) || {};
    const recs = Array.isArray(an.arbitration_recommendations) ? an.arbitration_recommendations : [];
    const noteEl = document.getElementById('rcMergeCustomNote');
    if (noteEl) {
      noteEl.value = recs.length ? recs.map(r => `- ${r}`).join('\n') : '';
    }
    const prog = document.getElementById('rcMergeProgressBox');
    if (prog) { prog.style.display = 'none'; prog.innerHTML = ''; }
    const btn = document.getElementById('rcRunMergeBtn');
    if (btn) { btn.disabled = false; btn.innerHTML = '<span>✨ ابدأ الدمج المحكم الآن</span>'; }
    overlay.style.display = 'flex';
  }

  let _rcMergePollTimer = null;
  let _rcMergeTickTimer = null;

  function _stopMergeProgressTimers() {
    if (_rcMergePollTimer) { clearInterval(_rcMergePollTimer); _rcMergePollTimer = null; }
    if (_rcMergeTickTimer) { clearInterval(_rcMergeTickTimer); _rcMergeTickTimer = null; }
  }

  function _fmtMergeClock(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    const mm = String(Math.floor(s / 60)).padStart(2, '0');
    const ss = String(s % 60).padStart(2, '0');
    return `${mm}:${ss}`;
  }

  function _renderMergeProgressCard(progEl, state) {
    if (!progEl) return;
    const pct = Math.max(0, Math.min(100, Math.round(state.percent || 0)));
    const step = Math.max(1, Math.min(5, Number(state.stepIndex || 1)));
    const phases = [
      { id: 1, title: 'تجهيز' },
      { id: 2, title: 'الدمج والتحرير' },
      { id: 3, title: 'الأختام' },
      { id: 4, title: 'التدقيق الحتمي' },
      { id: 5, title: 'الحفظ' },
    ];
    const doneAll = state.stage === 'done' || pct >= 100;
    const phasesHtml = phases.map(ph => {
      const cls = (doneAll || ph.id < step) ? 'is-done' : (ph.id === step ? 'is-active' : '');
      const icon = (doneAll || ph.id < step) ? '✓' : (ph.id === step ? '●' : String(ph.id));
      return `<span class="rc-mp-step ${cls}"><span class="rc-mp-dot">${icon}</span><span>${ph.title}</span></span>`;
    }).join('');

    progEl.style.display = 'block';
    progEl.innerHTML = `
      <div class="rc-merge-progress${doneAll ? ' is-complete' : ''}">
        <div class="rc-mp-head">
          <div class="rc-mp-title-wrap">
            ${doneAll
              ? '<span class="rc-mp-check-icon">✅</span>'
              : '<div class="rc-spinner" style="width:20px;height:20px;margin:0;border-width:2.5px;flex-shrink:0;"></div>'}
            <strong class="rc-mp-label">${_esc(state.label || 'جارٍ دمج البحثين…')}</strong>
          </div>
          <div class="rc-mp-meta">
            <span class="rc-mp-timer">⏱ ${_fmtMergeClock(state.elapsedSec)}</span>
            <span class="rc-mp-pct">${pct}%</span>
          </div>
        </div>
        <div class="rc-mp-bar-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
          <div class="rc-mp-bar-fill${doneAll ? ' is-done' : ''}" style="width:${pct}%;"></div>
        </div>
        <div class="rc-mp-steps">${phasesHtml}</div>
        ${state.detail ? `<p class="rc-mp-detail">${_esc(state.detail)}</p>` : ''}
      </div>
    `;
  }

  function closeResearchMergeModal() {
    _stopMergeProgressTimers();
    const overlay = document.getElementById('rcMergeModalOverlay');
    if (overlay) overlay.style.display = 'none';
    if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
  }

  async function runResearchMerge() {
    const pair = _resolveCurrentComparePair();
    if (!pair) return;
    const [a, b] = pair;
    const btn = document.getElementById('rcRunMergeBtn');
    const prog = document.getElementById('rcMergeProgressBox');
    const customNote = (document.getElementById('rcMergeCustomNote')?.value || '').trim();
    const modelId = _rcMergeModel || 'anthropic/claude-opus-5.5';
    const jobId = `rcm_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;

    _stopMergeProgressTimers();
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '<span>⏳ جارٍ الدمج والتدقيق الحتمي…</span>';
    }

    const startedAt = Date.now();
    const pState = {
      stage: 'prepare',
      stepIndex: 1,
      percent: 6,
      serverPercent: 6,
      label: `جارٍ دمج البحثين بنموذج ${_modelTitle(modelId)}…`,
      detail: 'تجهيز البحثين وتوصيات التحكيم وبدء التوليد المحكم…',
      elapsedSec: 0,
    };
    _renderMergeProgressCard(prog, pState);

    // تحديث عداد الزمن وانسياب الشريط بسلاسة خلال انتظار استجابة النموذج
    _rcMergeTickTimer = setInterval(() => {
      pState.elapsedSec = (Date.now() - startedAt) / 1000;
      let ceiling = 72;
      if (pState.stage === 'prepare') ceiling = 16;
      else if (pState.stage === 'llm_generate') ceiling = 70;
      else if (pState.stage === 'continuation') ceiling = 74;
      else if (pState.stage === 'restore_stamps') ceiling = 83;
      else if (pState.stage === 'print_finalize') ceiling = 93;
      else if (pState.stage === 'audit') ceiling = 98;
      if (pState.percent < pState.serverPercent) {
        pState.percent = pState.serverPercent;
      } else if (pState.percent < ceiling) {
        // تقدم تدريجي متباطئ يقترب من سقف المرحلة دون أن يتجمد الشريط
        const gap = ceiling - pState.percent;
        const stepInc = pState.stage === 'llm_generate' ? Math.max(0.35, gap * 0.025) : Math.max(0.6, gap * 0.08);
        pState.percent = Math.min(ceiling, pState.percent + stepInc);
      }
      _renderMergeProgressCard(prog, pState);
    }, 650);

    // استعلام حي كل ثانية عن المرحلة الحقيقية في الخادم
    _rcMergePollTimer = setInterval(async () => {
      try {
        const sr = await fetch(`/api/research/merge/status/${encodeURIComponent(jobId)}`, { cache: 'no-store' });
        if (!sr.ok) return;
        const st = await sr.json();
        if (!st || !st.stage) return;
        pState.stage = st.stage;
        pState.stepIndex = Number(st.step_index || pState.stepIndex);
        pState.serverPercent = Math.max(pState.serverPercent, Number(st.percent || 0));
        if (pState.percent < pState.serverPercent) pState.percent = pState.serverPercent;
        if (st.label) pState.label = st.label;
        if (st.detail) pState.detail = st.detail;
        _renderMergeProgressCard(prog, pState);
      } catch (_) {}
    }, 950);

    try {
      const resp = await fetch('/api/research/merge', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          job_id: jobId,
          merge_model: modelId,
          answer_a: a,
          answer_b: b,
          analysis: (_rcLastReport && _rcLastReport.analysis) || {},
          custom_note: customNote,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || data.status !== 'ok' || !data.reply) {
        throw new Error(data.detail || 'تعذر إتمام دمج البحثين.');
      }

      _stopMergeProgressTimers();
      pState.stage = 'done';
      pState.stepIndex = 5;
      pState.percent = 100;
      pState.elapsedSec = (Date.now() - startedAt) / 1000;
      pState.label = 'اكتمل الدمج والتدقيق الحتمي بنجاح!';
      pState.detail = `تم الحفظ في المحادثة عبر ${_modelTitle(data.model || modelId)}.`;
      _renderMergeProgressCard(prog, pState);

      // إدراج النسخة المدمجة المحكمة مباشرة في الجلسة النشطة
      const session = _getCurrentSession(a.chatId) || _getCurrentSession();
      if (session && Array.isArray(session.messages)) {
        const mergedMsg = {
          role: 'assistant',
          content: data.reply,
          model: data.model || modelId,
          provider: (data.model || modelId).includes('/') ? 'openrouter' : 'local',
          agent_group: '✨ دمج البحثين وفق توصية التحكيم',
          duration_ms: Number(data.duration_ms || 0),
          stage: 'final',
          merged_from_compare: true,
          merged_from: data.merged_from || { a: a.model_display, b: b.model_display },
          research_audit: data.research_audit || undefined,
          merge_integrity: data.merge_integrity || undefined,
        };
        session.messages.push(mergedMsg);
        const newIdx = session.messages.length - 1;
        if (typeof saveChatSessions === 'function') saveChatSessions();
        if (typeof renderSessionMessages === 'function') renderSessionMessages(session.id);

        await new Promise(r => setTimeout(r, 550));
        closeResearchMergeModal();
        closeResearchCompareResultsModal();

        setTimeout(() => {
          if (typeof scrollToChatAnswer === 'function') scrollToChatAnswer(newIdx);
        }, 120);

        const au = data.research_audit || {};
        const sc = (au.scores && au.scores.overall != null) ? ` · جودة التدقيق: ${au.scores.overall}%` : '';
        const fns = (au.metrics && au.metrics.footnotes != null) ? ` · ${au.metrics.footnotes} حاشية` : '';
        if (typeof showToast === 'function') {
          showToast(`✨ تم دمج البحثين بنجاح عبر ${_modelTitle(data.model || modelId)}${fns}${sc}`, 5500);
        }
      } else {
        throw new Error('تم الدمج لكن تعذر العثور على الجلسة النشطة لحفظ النتيجة.');
      }
    } catch (err) {
      _stopMergeProgressTimers();
      if (prog) {
        prog.style.display = 'block';
        prog.innerHTML = `<div class="rc-merge-error">⚠️ ${_esc(err.message || 'تعذر إتمام الدمج — جرّب نموذجًا آخر مثل Claude Opus 5.5 أو Gemini 4 Carbon.')}</div>`;
      }
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<span>✨ إعادة محاولة الدمج</span>';
      }
    }
  }

  // تعريض الدوال عالميًا للاستدعاء من chat.js والواجهة
  window.isEligibleForResearchCompare = isEligibleForResearchCompare;
  window.renderResearchCompareButtons = renderResearchCompareButtons;
  window.toggleResearchCompareSelection = toggleResearchCompareSelection;
  window.clearResearchCompareSelection = clearResearchCompareSelection;
  window.swapResearchCompareSelection = swapResearchCompareSelection;
  window.openResearchComparePickerModal = openResearchComparePickerModal;
  window.closeResearchComparePickerModal = closeResearchComparePickerModal;
  window.rcToggleModelDropdown = rcToggleModelDropdown;
  window.rcSelectJudgeModel = rcSelectJudgeModel;
  window.runResearchComparison = runResearchComparison;
  window.openSavedResearchComparison = openSavedResearchComparison;
  window.hasSavedResearchComparison = hasSavedResearchComparison;
  window.openLatestSessionComparison = openLatestSessionComparison;
  window.openResearchMergeModal = openResearchMergeModal;
  window.closeResearchMergeModal = closeResearchMergeModal;
  window.rcToggleMergeModelDropdown = rcToggleMergeModelDropdown;
  window.rcSelectMergeModel = rcSelectMergeModel;
  window.runResearchMerge = runResearchMerge;
  window.closeResearchCompareResultsModal = closeResearchCompareResultsModal;
  window.rcSwitchReportTab = rcSwitchReportTab;
  window.copyResearchCompareReport = copyResearchCompareReport;
  window.exportResearchComparePdf = exportResearchComparePdf;
})();
