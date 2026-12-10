// =============================================================================
// ⚔️ التحكيم القاسي أمام الشاملة (مختبر نقد المسودة المدمج في لوحة تدقيق البحث — v1.15.68)
// يعمل كالتبويب الرابع داخل #researchAuditModal مباشرةً بعد «🧠 التعقب العلمي المحكّم»
// بلا نافذة مكررة، مع حفظ التقرير على الرسالة وربط البنود رسميًا بالاستدراك وإغلاق البحث.
// =============================================================================

(function () {
  'use strict';

  const _REFEREE_MODELS = [
    ['google/gemini-4-neon', 'Gemini 4 Neon (محكّم استدلالي عميق)'],
    ['anthropic/claude-sonnet-5.5', 'Claude Sonnet 5.5 (ناقد منهجي صارم)'],
    ['openai/gpt-5', 'GPT-5 (تحكيم منطقي وأصولي)'],
    ['meta/muse-wonder', 'Muse Wonder (نقد لغوي وأدبي)'],
    ['google/gemini-3.8-flash', 'Gemini 3.8 Flash (تحكيم سريع)'],
  ];

  const _CAT_LABELS = {
    source_error: { icon: '📚', label: 'مصدر/سياق', cls: 'is-source' },
    weakest_link: { icon: '⚔️', label: 'حلقة ضعيفة', cls: 'is-weak' },
    hidden_assumption: { icon: '🧠', label: 'افتراض مستتر', cls: 'is-assump' },
    discussion_question: { icon: '❓', label: 'سؤال مناقشة', cls: 'is-question' },
    reconstruction: { icon: '🎯', label: 'إعادة بناء', cls: 'is-recon' },
  };

  const _state = {
    busy: false,
    mode: 'current', // 'current' (تحكيم هذا البحث) | 'custom' (مسودة خارجية)
    lastReportMd: '',
    lastMeta: null,
    actionableItems: [],
    selectedItemIds: new Set(),
    sourceMsgIdx: null,
    sourceSessionId: null,
    sourceRawHtml: '',
    sourceReadableText: '',
    sourceTopic: '',
    sourceModel: '',
  };

  function _esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function _renderMarkdownSafe(md) {
    let src = String(md || '');
    // فك backticks حول وسوم cit-src / cit-unresolved وحماية الـ spans قبل marked.parse (v1.15.74)
    src = src.replace(/`([^`\n]*<span\b[^`\n]*)`/gi, '$1');
    src = src.replace(/<span\b[^>]*class="[^"]*cit-unresolved[^"]*"[^>]*>([\s\S]*?)<\/span>/gi, (m, inner) => {
      return inner.includes('<span') ? inner : m;
    });
    const spans = [];
    src = src.replace(/<span\b[^>]*class="[^"]*(?:cit-src|cit-unresolved)[^"]*"[^>]*>[\s\S]*?<\/span>/gi, (m) => {
      const idx = spans.length;
      spans.push(m);
      return `@@HRL_SPAN_${idx}@@`;
    });
    // تنظيف أي بقايا span مفتوحة أو مغلقة يتيمة
    src = src.replace(/<\/?span\b[^>]*>/gi, '');
    let htmlOut = '';
    try {
      if (typeof window.renderChatMarkdown === 'function') {
        htmlOut = window.renderChatMarkdown(src);
      } else if (typeof window.marked !== 'undefined' && typeof window.marked.parse === 'function') {
        htmlOut = window.marked.parse(src);
      }
    } catch (e) {}
    if (!htmlOut) {
      htmlOut = '<div style="white-space:pre-wrap;line-height:1.9;">' + _esc(src) + '</div>';
    }
    return htmlOut.replace(/@@HRL_SPAN_(\d+)@@/g, (_, i) => spans[Number(i)] || '');
  }

  function _htmlToReadableText(raw) {
    const s = String(raw || '');
    if (!s.trim()) return '';
    if (!/<[a-z][\s\S]*>/i.test(s)) return s.trim();
    try {
      const box = document.createElement('div');
      box.innerHTML = s
        .replace(/<br\s*\/?>/gi, '\n')
        .replace(/<\/(p|div|li|h[1-6]|tr)>/gi, '</$1>\n');
      box.querySelectorAll('.chat-msg-actions-bar, button.cit-open-btn, script, style').forEach((n) => n.remove());
      return (box.innerText || box.textContent || '').replace(/\n{3,}/g, '\n\n').trim();
    } catch (e) {
      return s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
    }
  }

  function _populateModels(producerModel) {
    const sel = document.getElementById('hrlModelSelect');
    if (!sel) return;
    if (!sel.options.length) {
      sel.innerHTML = _REFEREE_MODELS
        .map(([id, lbl]) => `<option value="${_esc(id)}">${_esc(lbl)}</option>`)
        .join('');
    }
    const prod = String(producerModel || '').toLowerCase();
    if (!prod) return;
    if (prod.includes('gemini-4-neon') || prod.includes('gemini')) {
      sel.value = 'anthropic/claude-sonnet-5.5';
    } else if (prod.includes('claude')) {
      sel.value = 'google/gemini-4-neon';
    } else if (prod.includes('gpt-5')) {
      sel.value = 'anthropic/claude-sonnet-5.5';
    } else {
      sel.value = 'google/gemini-4-neon';
    }
  }

  function _updateLinkBadge() {
    const badge = document.getElementById('hrlLinkBadge');
    if (!badge) return;
    if (_state.mode === 'current' && typeof _state.sourceMsgIdx === 'number' && _state.sourceSessionId) {
      const mInfo = _state.sourceModel ? ` · النموذج المنتج: <code>${_esc(_state.sourceModel)}</code>` : '';
      const citCount = (_state.sourceRawHtml.match(/class="[^"]*cit-src[^"]*"/gi) || []).length;
      const citInfo = citCount ? ` · <strong>${citCount}</strong> إحالة مختومة جاهزة للفتح والتحقق` : '';
      badge.style.display = 'inline-flex';
      badge.innerHTML = `🔗 مرتبط تلقائيًا بهذا البحث${mInfo}${citInfo} — ستُرسَل الملاحظات المحددة رسميًا للاستدراك وإغلاق البحث`;
    } else if (_state.mode === 'custom') {
      badge.style.display = 'inline-flex';
      badge.innerHTML = '✍️ وضع نقد المسودة الشخصية/الخارجية — ألصق نصك أدناه ليُحاكم أمام أمهات الشاملة';
    } else {
      badge.style.display = 'none';
      badge.innerHTML = '';
    }
  }

  function hrlSetSourceMode(mode) {
    _state.mode = (mode === 'custom') ? 'custom' : 'current';
    const curBtn = document.getElementById('hrlModeCurrentBtn');
    const cusBtn = document.getElementById('hrlModeCustomBtn');
    const cusBox = document.getElementById('hrlCustomDraftBox');
    if (curBtn) curBtn.classList.toggle('is-active', _state.mode === 'current');
    if (cusBtn) cusBtn.classList.toggle('is-active', _state.mode === 'custom');
    if (cusBox) cusBox.style.display = (_state.mode === 'custom') ? 'flex' : 'none';
    _updateLinkBadge();
  }

  function _updateTabBadge(data) {
    const badge = document.getElementById('raTabHrlBadge');
    if (!badge) return;
    if (data && Array.isArray(data.actionable_items) && data.actionable_items.length) {
      badge.textContent = `${data.actionable_items.length}`;
    } else {
      badge.textContent = '';
    }
  }

  function _renderSavedResult(data) {
    const resultWrap = document.getElementById('hrlResultWrap');
    const resultBody = document.getElementById('hrlResultBody');
    const resultMeta = document.getElementById('hrlResultMeta');
    const emptyHint = document.getElementById('hrlEmptyHint');
    const btn = document.getElementById('hrlRunBtn');
    const statusEl = document.getElementById('hrlStatusText');
    if (statusEl) statusEl.style.display = 'none';

    if (!data || !data.report_markdown) {
      _state.lastReportMd = '';
      _state.lastMeta = null;
      _state.actionableItems = [];
      _state.selectedItemIds.clear();
      if (resultWrap) resultWrap.style.display = 'none';
      const cw = document.getElementById('hrlChecklistWrap');
      if (cw) cw.style.display = 'none';
      if (emptyHint) emptyHint.style.display = '';
      if (btn) btn.textContent = '⚔️ بدء التحقق والتحكيم';
      _updateTabBadge(null);
      return;
    }

    _state.lastReportMd = data.report_markdown || '';
    _state.lastMeta = data;
    if (btn) btn.textContent = '🔄 إعادة التحقق والتحكيم';
    if (emptyHint) emptyHint.style.display = 'none';
    if (resultMeta) {
      const draftCitN = Number(data.draft_citations_verified || 0);
      const mcpRoundsN = Number(data.mcp_rounds || 0);
      const modelUsed = _esc(data.model_used || '');
      resultMeta.innerHTML =
        `✅ فُحصت <strong>${draftCitN}</strong> صفحة من إحالات المسودة + <strong>${data.sources_checked || 0}</strong> شاهدًا إجمالًا`
        + (mcpRoundsN ? ` · <strong>${mcpRoundsN}</strong> جولات MCP حيّة` : '')
        + (modelUsed ? ` · المحكّم: <code>${modelUsed}</code>` : '')
        + ` · <strong>${data.elapsed_sec || 0} ث</strong>`;
    }
    if (resultBody) {
      resultBody.innerHTML = _renderMarkdownSafe(_state.lastReportMd);
    }
    if (resultWrap) resultWrap.style.display = 'block';
    _renderChecklist(data.actionable_items || []);
    _updateTabBadge(data);
  }

  // تُستدعى تلقائيًا من _raRenderAuditData في chat.js عند فتح لوحة تقرير وتدقيق البحث
  function _raInitHarshRefereeTab(msg, audit) {
    const sess = (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined')
      ? chatSessions.find((s) => s && s.id === activeSessionId)
      : null;
    const msgIdx = (typeof _raState !== 'undefined' && typeof _raState.msgIdx === 'number') ? _raState.msgIdx : null;
    const rawHtml = String((msg && (msg.content || msg.text)) || '');
    const readable = _htmlToReadableText(rawHtml);

    let topic = '';
    if (sess && Array.isArray(sess.messages) && typeof msgIdx === 'number') {
      for (let j = msgIdx - 1; j >= 0; j--) {
        if (sess.messages[j] && sess.messages[j].role === 'user') {
          topic = _htmlToReadableText(sess.messages[j].content || sess.messages[j].text || '').slice(0, 180);
          break;
        }
      }
      if (!topic && sess.title) topic = String(sess.title).slice(0, 180);
    }

    _state.sourceMsgIdx = msgIdx;
    _state.sourceSessionId = sess ? sess.id : null;
    _state.sourceRawHtml = rawHtml;
    _state.sourceReadableText = readable;
    _state.sourceTopic = topic;
    _state.sourceModel = String((msg && msg.model) || '');

    _populateModels(_state.sourceModel);
    hrlSetSourceMode(readable.length >= 20 ? 'current' : 'custom');

    const saved = (audit && audit.harsh_referee) || (msg && msg.harsh_referee) || null;
    _renderSavedResult(saved);
  }

  // زر شريط الأدوات ⚔️ يفتح الآن لوحة تدقيق البحث مباشرةً على تبويب «⚔️ التحكيم القاسي أمام الشاملة»
  function openHarshRefereeLab(prefillText) {
    const hasCustomPrefill = (typeof prefillText === 'string' && prefillText.trim().length > 0);
    let lastAssistantIdx = null;
    try {
      if (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined') {
        const sess = chatSessions.find((s) => s && s.id === activeSessionId);
        const msgs = (sess && Array.isArray(sess.messages)) ? sess.messages : [];
        for (let i = msgs.length - 1; i >= 0; i--) {
          if (msgs[i] && msgs[i].role === 'assistant' && _htmlToReadableText(msgs[i].content || '').length >= 20) {
            lastAssistantIdx = i;
            break;
          }
        }
      }
    } catch (e) {}

    if (typeof lastAssistantIdx === 'number' && !hasCustomPrefill && typeof window.openResearchAuditDashboard === 'function') {
      window.openResearchAuditDashboard(lastAssistantIdx, false, 'harsh_referee');
      return;
    }

    // حالة فتح اللوحة لنقد مسودّة خارجية قبل وجود أي إجابة في المحادثة
    const modal = document.getElementById('researchAuditModal');
    const loading = document.getElementById('raLoadingBox');
    const wrap = document.getElementById('raContentWrap');
    if (modal) {
      modal.style.display = 'flex';
      if (loading) loading.style.display = 'none';
      if (wrap) wrap.style.display = '';
      if (typeof window.switchResearchAuditTab === 'function') {
        window.switchResearchAuditTab('harsh_referee', true);
      }
      _populateModels('');
      _state.sourceMsgIdx = lastAssistantIdx;
      _state.sourceSessionId = (typeof activeSessionId !== 'undefined') ? activeSessionId : null;
      _state.sourceRawHtml = '';
      _state.sourceReadableText = '';
      hrlSetSourceMode('custom');
      const ta = document.getElementById('hrlDraftTextarea');
      if (ta && hasCustomPrefill) ta.value = prefillText.trim();
      setTimeout(() => { try { if (ta) ta.focus(); } catch (e) {} }, 60);
    }
  }

  function closeHarshRefereeLab() {
    if (typeof window.closeResearchAuditModal === 'function') {
      window.closeResearchAuditModal();
    } else {
      const modal = document.getElementById('researchAuditModal');
      if (modal) modal.style.display = 'none';
    }
  }

  function hrlClearDraft() {
    const ta = document.getElementById('hrlDraftTextarea');
    if (ta) ta.value = '';
    const ti = document.getElementById('hrlTopicInput');
    if (ti) ti.value = '';
    _renderSavedResult(null);
  }

  function _updateSelectionSummary() {
    const cnt = _state.selectedItemIds.size;
    const critExtra = (typeof document !== 'undefined')
      ? document.querySelectorAll('.ra-crit-gov-check:checked').length
      : 0;
    const total = cnt + critExtra;
    const el = document.getElementById('hrlSelectedCount');
    if (el) {
      if (cnt && critExtra) {
        el.textContent = `${cnt} من التحقق والتحكيم + ${critExtra} من التعقب العلمي (${total} إجمالًا)`;
      } else {
        el.textContent = cnt ? `${cnt} ملاحظة محددة للاستدراك` : 'لم تُحدد ملاحظات بعد';
      }
    }
    const btn = document.getElementById('hrlOfficialAmendBtn');
    if (btn) {
      btn.disabled = total === 0;
      btn.textContent = total
        ? `🧠 إرسال المحدّد (${total}) للاستدراك الرسمي إلى النموذج المنتج`
        : '🧠 إرسال المحدّد للاستدراك الرسمي إلى النموذج المنتج';
    }
  }

  function _renderChecklist(items) {
    const wrap = document.getElementById('hrlChecklistWrap');
    const body = document.getElementById('hrlChecklistBody');
    if (!wrap || !body) return;
    _state.actionableItems = Array.isArray(items) ? items : [];
    _state.selectedItemIds.clear();
    if (!_state.actionableItems.length) {
      wrap.style.display = 'none';
      return;
    }
    const html = _state.actionableItems.map((it, idx) => {
      const id = String(it.id || (idx + 1));
      const cat = _CAT_LABELS[it.category] || _CAT_LABELS.weakest_link;
      const sev = String(it.severity || 'عالي');
      const isHigh = sev.includes('عالي') || it.category === 'source_error' || it.category === 'weakest_link';
      if (isHigh) _state.selectedItemIds.add(id);
      return `
        <label class="hrl-check-item ${isHigh ? 'is-checked' : ''}" data-item-id="${_esc(id)}">
          <input type="checkbox" ${isHigh ? 'checked' : ''} onchange="hrlToggleItem('${_esc(id)}', this.checked)">
          <div class="hrl-check-content">
            <div class="hrl-check-top">
              <span class="hrl-cat-badge ${_esc(cat.cls)}">${cat.icon} ${_esc(cat.label)}</span>
              <span class="hrl-sev-badge ${sev.includes('عالي') ? 'is-high' : 'is-med'}">${_esc(sev)}</span>
              <strong class="hrl-check-title">${_esc(it.title || '')}</strong>
            </div>
            <div class="hrl-check-dir">${_esc(it.directive || '')}</div>
          </div>
        </label>
      `;
    }).join('');
    body.innerHTML = html;
    wrap.style.display = 'flex';
    _updateSelectionSummary();
  }

  function hrlToggleItem(id, checked) {
    const key = String(id);
    if (checked) _state.selectedItemIds.add(key);
    else _state.selectedItemIds.delete(key);
    const card = document.querySelector(`#hrlChecklistBody .hrl-check-item[data-item-id="${CSS.escape(key)}"]`);
    if (card) card.classList.toggle('is-checked', !!checked);
    _updateSelectionSummary();
  }

  function hrlToggleAllItems(checked) {
    _state.selectedItemIds.clear();
    document.querySelectorAll('#hrlChecklistBody .hrl-check-item').forEach((card) => {
      const id = card.getAttribute('data-item-id') || '';
      const cb = card.querySelector('input[type="checkbox"]');
      if (cb) cb.checked = !!checked;
      card.classList.toggle('is-checked', !!checked);
      if (checked && id) _state.selectedItemIds.add(id);
    });
    _updateSelectionSummary();
  }

  function _collectSelectedDirectives(includeCritiqueTab) {
    const out = [];
    for (let i = 0; i < _state.actionableItems.length; i++) {
      const it = _state.actionableItems[i];
      const id = String(it.id || (i + 1));
      if (_state.selectedItemIds.has(id)) {
        const cat = (_CAT_LABELS[it.category] || _CAT_LABELS.weakest_link).label;
        const t = String(it.title || '').trim();
        const d = String(it.directive || '').trim();
        out.push(t && d && !d.startsWith(t) ? `[تحقق وتحكيم · ${cat}] ${t}: ${d}` : `[تحقق وتحكيم · ${cat}] ${d || t}`);
      }
    }
    if (includeCritiqueTab) {
      document.querySelectorAll('.ra-crit-gov-check:checked').forEach((el) => {
        const txt = String(el.getAttribute('data-crit-text') || '').trim();
        if (txt) out.push(txt);
      });
    }
    return out;
  }

  async function runHarshRefereeLab() {
    if (_state.busy) return;
    const isCurrent = (_state.mode === 'current' && _state.sourceReadableText.length >= 30);
    const draft = isCurrent
      ? _state.sourceReadableText.slice(0, 160000)
      : (document.getElementById('hrlDraftTextarea')?.value || '').trim();
    if (draft.length < 30) {
      if (typeof showToast === 'function') showToast('أدخل نص مسودة لا يقل عن 30 حرفًا أو انتقل لوضع «تحكيم هذا البحث».', 2800);
      return;
    }
    const topic = isCurrent
      ? (_state.sourceTopic || '')
      : (document.getElementById('hrlTopicInput')?.value || '').trim();
    const discipline = document.getElementById('hrlDisciplineSelect')?.value || 'auto';
    const model = document.getElementById('hrlModelSelect')?.value || 'google/gemini-4-neon';
    const deathMaxVal = (document.getElementById('hrlDeathMaxInput')?.value || '').trim();
    const enableLiveMcp = !!document.getElementById('hrlLiveMcpToggle')?.checked;
    const stages = [];
    if (document.getElementById('hrlStageWeak')?.checked) stages.push('weakest_links');
    if (document.getElementById('hrlStageSources')?.checked) stages.push('source_audit');
    if (document.getElementById('hrlStageAssumptions')?.checked) stages.push('hidden_assumptions');
    if (!stages.length) stages.push('weakest_links', 'source_audit', 'hidden_assumptions');

    const btn = document.getElementById('hrlRunBtn');
    const statusEl = document.getElementById('hrlStatusText');
    const checkWrap = document.getElementById('hrlChecklistWrap');
    const emptyHint = document.getElementById('hrlEmptyHint');

    _state.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ فتح إحالات الشاملة والتحكيم…'; }
    if (statusEl) {
      statusEl.style.display = 'block';
      statusEl.textContent = enableLiveMcp
        ? '⚔️ يفتح المغني صفحات إحالات البحث في الشاملة (read_pages_batch) ويشغّل المحكّم القاسي بجولات MCP حيّة…'
        : '⚔️ يفتح المغني صفحات إحالات البحث في الشاملة ويجري المراحل الثلاث القاسية…';
    }
    if (checkWrap) checkWrap.style.display = 'none';
    if (emptyHint) emptyHint.style.display = 'none';

    try {
      const resp = await fetch('/api/research/harsh-referee', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          draft_text: draft,
          draft_html: isCurrent ? (_state.sourceRawHtml || '') : '',
          topic,
          discipline,
          model,
          enable_live_mcp: enableLiveMcp,
          stages,
          death_max: deathMaxVal ? Number(deathMaxVal) : null,
        }),
      });
      const data = await resp.json();
      if (!resp.ok || data.status !== 'ok') {
        throw new Error(data.detail || data.message || 'تعذر إتمام التحقق والتحكيم');
      }

      // حفظ التقرير داخل msg.research_audit.harsh_referee إذا كنا في وضع تحكيم هذا البحث
      if (isCurrent && typeof _state.sourceMsgIdx === 'number' && typeof chatSessions !== 'undefined') {
        const sess = chatSessions.find((s) => s && s.id === _state.sourceSessionId);
        const msg = sess && sess.messages && sess.messages[_state.sourceMsgIdx];
        if (msg) {
          if (!msg.research_audit) msg.research_audit = {};
          msg.research_audit.harsh_referee = data;
          if (typeof saveChatSessions === 'function') saveChatSessions();
        }
      }

      _renderSavedResult(data);
    } catch (err) {
      if (statusEl) {
        statusEl.style.display = 'block';
        statusEl.textContent = '⚠️ ' + (err.message || err);
      }
      if (typeof showToast === 'function') showToast('⚠️ ' + (err.message || err), 3500);
    } finally {
      _state.busy = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = _state.lastReportMd ? '🔄 إعادة التحقق والتحكيم' : '⚔️ بدء التحقق والتحكيم';
      }
    }
  }

  async function hrlSendOfficialAmendment() {
    const selected = _collectSelectedDirectives(true);
    if (!selected.length) {
      if (typeof showToast === 'function') showToast('حدّد ملاحظة واحدة على الأقل قبل الإرسال للاستدراك.', 2800);
      return;
    }
    const session = (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined')
      ? chatSessions.find((s) => s && s.id === activeSessionId)
      : null;
    if (!session || typeof triggerChatCompletion !== 'function') {
      hrlSendReportToChat();
      return;
    }

    let parentIdx = (typeof _state.sourceMsgIdx === 'number' && _state.sourceSessionId === session.id)
      ? _state.sourceMsgIdx
      : undefined;
    if (typeof parentIdx !== 'number') {
      for (let i = (session.messages || []).length - 1; i >= 0; i--) {
        const m = session.messages[i];
        if (m && m.role === 'assistant' && !m.is_amendment_reply && (m.content || '').trim()) {
          parentIdx = i;
          break;
        }
      }
    }

    const listTxt = selected.map((it, idx) => `${idx + 1}. ${it}`).join('\n');
    session.messages.push({
      role: 'user',
      content: `🧠 استدراك ومعالجة (${selected.length}) ملاحظة مختارة من «التحقق والتحكيم»:\n${listTxt}`,
    });
    closeHarshRefereeLab();
    if (typeof renderSessionMessages === 'function') renderSessionMessages(activeSessionId);
    if (typeof saveChatSessions === 'function') saveChatSessions();
    if (typeof showToast === 'function') {
      showToast(`🧠 أُرسلت (${selected.length}) ملاحظة رسميًا للنموذج المنتج للاستدراك عبر الشاملة MCP…`, 3800);
    }
    await triggerChatCompletion(session, [], {
      discussionMode: 'open',
      riskControl: { items: [], audit_items: selected },
      isAmendment: true,
      amendmentParentIdx: parentIdx,
    });
    if (typeof showToast === 'function') {
      showToast('✅ اكتمل الاستدراك الموثّق — يمكنك الآن دمجه في النسخة النهائية عبر زر «✅ إغلاق البحث»', 4500);
    }
  }

  async function hrlSendFullReportAmendment() {
    if (!_state.lastReportMd) {
      if (typeof showToast === 'function') showToast('لا يوجد تقرير جاهز للإرسال بعد.', 2500);
      return;
    }
    const session = (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined')
      ? chatSessions.find((s) => s && s.id === activeSessionId)
      : null;
    if (!session || typeof triggerChatCompletion !== 'function') {
      hrlSendReportToChat();
      return;
    }
    let parentIdx = (typeof _state.sourceMsgIdx === 'number' && _state.sourceSessionId === session.id)
      ? _state.sourceMsgIdx
      : undefined;
    if (typeof parentIdx !== 'number') {
      for (let i = (session.messages || []).length - 1; i >= 0; i--) {
        const m = session.messages[i];
        if (m && m.role === 'assistant' && !m.is_amendment_reply && (m.content || '').trim()) {
          parentIdx = i;
          break;
        }
      }
    }
    // استخلاص نص التقرير الصافي كاملًا مقسّمًا إلى بنود رئيسة قابلة للمعالجة في محرك الاستدراك
    const plainReport = _htmlToReadableText(_state.lastReportMd);
    const sections = plainReport.split(/\n(?=##\s|###\s)/).map((s) => s.trim()).filter((s) => s.length >= 25);
    const auditItems = sections.length
      ? sections.slice(0, 16).map((s) => s.slice(0, 680))
      : [plainReport.slice(0, 680)];

    session.messages.push({
      role: 'user',
      content: `🧠 استدراك ومعالجة كامل تقرير «التحقق والتحكيم» (${auditItems.length} محورًا وملاحظة):\n\n${plainReport.slice(0, 14000)}`,
    });
    closeHarshRefereeLab();
    if (typeof renderSessionMessages === 'function') renderSessionMessages(activeSessionId);
    if (typeof saveChatSessions === 'function') saveChatSessions();
    if (typeof showToast === 'function') {
      showToast('🧠 أُرسل كامل تقرير «التحقق والتحكيم» رسميًا للنموذج المنتج للاستدراك عبر الشاملة MCP…', 4000);
    }
    await triggerChatCompletion(session, [], {
      discussionMode: 'open',
      riskControl: { items: [], audit_items: auditItems },
      isAmendment: true,
      amendmentParentIdx: parentIdx,
    });
    if (typeof showToast === 'function') {
      showToast('✅ اكتمل استدراك كامل التقرير — يمكنك دمجه في النسخة النهائية عبر زر «✅ إغلاق البحث»', 4500);
    }
  }

  function hrlCopyReport() {
    if (!_state.lastReportMd) return;
    navigator.clipboard?.writeText(_state.lastReportMd).then(() => {
      if (typeof showToast === 'function') showToast('📋 نُسخ تقرير التحقق والتحكيم.', 2200);
    }).catch(() => {});
  }

  function hrlSendReportToChat() {
    const selected = _collectSelectedDirectives(true);
    if (!selected.length && !_state.lastReportMd) return;
    const inp = document.getElementById('chatInputText');
    if (!inp) return;

    try {
      if (typeof _raState !== 'undefined' && typeof _state.sourceMsgIdx === 'number' && typeof activeSessionId !== 'undefined') {
        _raState.pendingAmendment = {
          parentIdx: _state.sourceMsgIdx,
          sessionId: activeSessionId,
        };
      }
    } catch (e) {}

    if (selected.length) {
      const listTxt = selected.map((it, idx) => `${idx + 1}. ${it}`).join('\n');
      inp.value = `🧠 استدراك ومعالجة (${selected.length}) ملاحظة مختارة من «التحقق والتحكيم»:\n${listTxt}`;
    } else {
      inp.value = '🧠 استدراك ومعالجة ملاحظات «التحقق والتحكيم»:\n\n' + _state.lastReportMd;
    }
    inp.dispatchEvent(new Event('input', { bubbles: true }));
    closeHarshRefereeLab();
    inp.focus();
    if (typeof showToast === 'function') {
      showToast('تم إدراج الملاحظات بصيغة الاستدراك — بعد الإرسال سيظهر زر «✅ إغلاق البحث» في الجواب.', 3500);
    }
  }

  window._raInitHarshRefereeTab = _raInitHarshRefereeTab;
  window.openHarshRefereeLab = openHarshRefereeLab;
  window.closeHarshRefereeLab = closeHarshRefereeLab;
  window.hrlSetSourceMode = hrlSetSourceMode;
  window.hrlClearDraft = hrlClearDraft;
  window.hrlToggleItem = hrlToggleItem;
  window.hrlToggleAllItems = hrlToggleAllItems;
  window.runHarshRefereeLab = runHarshRefereeLab;
  window.hrlSendOfficialAmendment = hrlSendOfficialAmendment;
  window.hrlSendFullReportAmendment = hrlSendFullReportAmendment;
  window.hrlCopyReport = hrlCopyReport;
  window.hrlSendReportToChat = hrlSendReportToChat;
})();
