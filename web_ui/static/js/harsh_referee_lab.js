// =============================================================================
// ⚔️ مختبر نقد مسودّتك — التحكيم القاسي أمام المكتبة الشاملة (v1.15.67)
// يحاكم فكر الباحث ومسودته أمام الصفحات الحقيقية للمكتبة الشاملة (read_pages_batch + MCP حي)،
// ويتيح انتقاء الملاحظات (Checkboxes) وإرسالها رسميًا للاستدراك إلى النموذج المنتج مع تفعيل «إغلاق البحث».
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
    reconstruction: { icon: '🎯', label: 'إعادة بناء', cls: 'is-recon' },
  };

  const _state = {
    busy: false,
    lastReportMd: '',
    lastMeta: null,
    actionableItems: [],
    selectedItemIds: new Set(),
    sourceMsgIdx: null,
    sourceSessionId: null,
    sourceRawHtml: '',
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
    try {
      if (typeof window.renderChatMarkdown === 'function') {
        return window.renderChatMarkdown(md);
      }
      if (typeof window.marked !== 'undefined' && typeof window.marked.parse === 'function') {
        return window.marked.parse(md);
      }
    } catch (e) {}
    return '<div style="white-space:pre-wrap;line-height:1.9;">' + _esc(md) + '</div>';
  }

  function _updateLinkBadge() {
    const badge = document.getElementById('hrlLinkBadge');
    if (!badge) return;
    if (typeof _state.sourceMsgIdx === 'number' && _state.sourceSessionId) {
      const mInfo = _state.sourceModel ? ` (${_esc(_state.sourceModel)})` : '';
      badge.style.display = 'inline-flex';
      badge.innerHTML = `🔗 مربوط بالإجابة الأخيرة في المحادثة${mInfo} — سيُفحص نص إحالاتها مباشرةً ويُنبَّه النموذج المنتج للاستدراك <button type="button" class="hrl-unlink-btn" onclick="hrlUnlinkSource()" title="فك الربط عن المحادثة">✕</button>`;
    } else {
      badge.style.display = 'none';
      badge.innerHTML = '';
    }
  }

  function _pickDifferentRefereeModel(producerModel) {
    const sel = document.getElementById('hrlModelSelect');
    if (!sel) return;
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

  function _ensureModal() {
    let modal = document.getElementById('harshRefereeLabModal');
    if (modal) return modal;
    modal = document.createElement('div');
    modal.id = 'harshRefereeLabModal';
    modal.className = 'modal-overlay';
    modal.style.display = 'none';

    const modelOpts = _REFEREE_MODELS
      .map(([id, lbl]) => `<option value="${_esc(id)}">${_esc(lbl)}</option>`)
      .join('');

    modal.innerHTML = `
      <div class="modal-card hrl-modal-card" dir="rtl" onclick="event.stopPropagation()">
        <div class="hrl-header">
          <div>
            <h3>⚔️ مختبر نقد مسودّتك (التحكيم القاسي أمام الشاملة)</h3>
            <p class="hrl-sub">يفتح الصفحات الفعلية لإحالات مسودّتك في الشاملة (read_pages_batch + MCP حي)، ويكشف أضعف 3 حلقات وأخطاء النسبة والافتراضات المستترة، ثم يتيح تنبيه النموذج المنتج رسميًا للاستدراك وإغلاق البحث.</p>
          </div>
          <button type="button" class="mcpe-close-btn" onclick="closeHarshRefereeLab()" title="إغلاق">✕</button>
        </div>

        <div class="hrl-body">
          <div class="hrl-row-top">
            <div class="hrl-field" style="flex:2;min-width:210px;">
              <label for="hrlTopicInput">عنوان المسألة أو المقالة (اختياري):</label>
              <input type="text" id="hrlTopicInput" placeholder="مثال: حكم بيع العينة عند المذاهب الأربعة، أو دلالة بيت طرفة…">
            </div>
            <div class="hrl-field" style="flex:1.2;min-width:170px;">
              <label for="hrlDisciplineSelect">الفن العلمي:</label>
              <select id="hrlDisciplineSelect">
                <option value="auto">تلقائي عابر للفنون (رادار التقاطع)</option>
                <option value="fiqh">الفقه المقارن والمذاهب</option>
                <option value="hadith">الحديث والعلل والرجال</option>
                <option value="tafsir">التفسير وعلوم القرآن</option>
                <option value="aqidah">العقيدة والفرق</option>
                <option value="usul">أصول الفقه والقواعد والمقاصد</option>
                <option value="lugha">اللغة والأدب والشعر</option>
                <option value="tarikh">التاريخ والسيرة والحوليات</option>
              </select>
            </div>
            <div class="hrl-field" style="flex:1.3;min-width:190px;">
              <label for="hrlModelSelect">نموذج المحكّم (يفضّل مغايرته للمنتج):</label>
              <select id="hrlModelSelect">${modelOpts}</select>
            </div>
            <div class="hrl-field" style="width:115px;">
              <label for="hrlDeathMaxInput">سقف الوفاة (هـ):</label>
              <input type="number" id="hrlDeathMaxInput" min="1" max="1500" placeholder="اختياري">
            </div>
          </div>

          <div class="hrl-field">
            <div class="hrl-label-bar">
              <label for="hrlDraftTextarea">مسودّتك أو إجابة المحادثة المراد تحكيمها:</label>
              <div class="hrl-mini-actions">
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlPullLastAssistantReply()">📋 جلب آخر إجابة من المحادثة</button>
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlClearDraft()">مسح</button>
              </div>
            </div>
            <div id="hrlLinkBadge" class="hrl-link-badge" style="display:none;"></div>
            <textarea id="hrlDraftTextarea" rows="7" placeholder="ضع هنا فكرتك غير الناضجة، أو مسودة مقالتك/بحثك، أو اضغط «جلب آخر إجابة من المحادثة» لتحكيمها أمام نصوص الشاملة الحقيقية…"></textarea>
          </div>

          <div class="hrl-stages-bar">
            <span class="hrl-stages-title">مراحل التحكيم:</span>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageWeak" checked> <span>⚔️ أضعف 3 حلقات استدلالية</span></label>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageSources" checked> <span>📚 المحاكمة أمام نصوص الشاملة</span></label>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageAssumptions" checked> <span>🧠 الافتراضات المستترة وأسئلة المناقشة</span></label>
            <label class="hrl-stage-pill hrl-stage-mcp"><input type="checkbox" id="hrlLiveMcpToggle" checked> <span>🔍 فحص حيّ عبر الشاملة (MCP)</span></label>
          </div>

          <div class="hrl-actions-row">
            <button type="button" id="hrlRunBtn" class="btn-flat-primary" onclick="runHarshRefereeLab()">⚔️ ابدأ التحكيم القاسي أمام الشاملة</button>
            <span id="hrlStatusText" class="hrl-status"></span>
          </div>

          <div id="hrlChecklistWrap" class="hrl-checklist-wrap" style="display:none;">
            <div class="hrl-checklist-head">
              <div>
                <strong>🎯 بنود الاستدراك القابلة للإرسال إلى النموذج المنتج</strong>
                <span class="hrl-checklist-sub">حدّد الملاحظات التي توافق عليها فقط ليُجري النموذج المنتج جولة استدراك موثّقة عبر MCP (مع حق الرد الموثّق) ويظهر زر «✅ إغلاق البحث» للدمج النهائي.</span>
              </div>
              <div class="hrl-mini-actions">
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlToggleAllItems(true)">تحديد الكل</button>
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlToggleAllItems(false)">إلغاء التحديد</button>
              </div>
            </div>
            <div id="hrlChecklistBody" class="hrl-checklist-body"></div>
            <div class="hrl-amend-bar">
              <span id="hrlSelectedCount" class="hrl-sel-count">0 ملاحظة محددة</span>
              <div class="hrl-mini-actions">
                <button type="button" id="hrlOfficialAmendBtn" class="btn-flat-primary hrl-amend-btn" onclick="hrlSendOfficialAmendment()">🧠 إرسال المحدّد للاستدراك الرسمي إلى النموذج المنتج</button>
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlSendReportToChat()">📩 إدراج في حقل المحادثة للتعديل</button>
              </div>
            </div>
          </div>

          <div id="hrlResultWrap" class="hrl-result-wrap" style="display:none;">
            <div class="hrl-result-head">
              <div id="hrlResultMeta" class="hrl-result-meta"></div>
              <div class="hrl-mini-actions">
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlCopyReport()">📋 نسخ التقرير كاملًا</button>
              </div>
            </div>
            <div id="hrlResultBody" class="hrl-result-body markdown-body"></div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    // إذا ألصق المستخدم مسودة خارجية يدويًا، نفصل الربط القديم تلقائيًا إن تغيّر النص جذريًا
    const ta = modal.querySelector('#hrlDraftTextarea');
    if (ta) {
      ta.addEventListener('paste', () => {
        setTimeout(() => {
          if (_state.sourceRawHtml && ta.value.trim().length > 0 && ta.value.trim().length < 80) {
            hrlUnlinkSource();
          }
        }, 30);
      });
    }
    return modal;
  }

  function openHarshRefereeLab(prefillText) {
    const modal = _ensureModal();
    modal.style.display = 'flex';
    const ta = document.getElementById('hrlDraftTextarea');
    if (ta && typeof prefillText === 'string' && prefillText.trim()) {
      ta.value = prefillText.trim();
      hrlUnlinkSource();
    }
    _updateLinkBadge();
    setTimeout(() => { try { if (ta && !ta.value.trim()) ta.focus(); } catch (e) {} }, 60);
  }

  function closeHarshRefereeLab() {
    const modal = document.getElementById('harshRefereeLabModal');
    if (modal) modal.style.display = 'none';
  }

  function hrlUnlinkSource() {
    _state.sourceMsgIdx = null;
    _state.sourceSessionId = null;
    _state.sourceRawHtml = '';
    _state.sourceModel = '';
    _updateLinkBadge();
  }

  function hrlClearDraft() {
    const ta = document.getElementById('hrlDraftTextarea');
    if (ta) ta.value = '';
    hrlUnlinkSource();
    _state.lastReportMd = '';
    _state.lastMeta = null;
    _state.actionableItems = [];
    _state.selectedItemIds.clear();
    const rw = document.getElementById('hrlResultWrap');
    if (rw) rw.style.display = 'none';
    const cw = document.getElementById('hrlChecklistWrap');
    if (cw) cw.style.display = 'none';
    const st = document.getElementById('hrlStatusText');
    if (st) st.textContent = '';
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

  function hrlPullLastAssistantReply() {
    const ta = document.getElementById('hrlDraftTextarea');
    if (!ta) return;
    let txt = '';
    let autoTopic = '';
    let foundIdx = null;
    let foundSessId = null;
    let foundRawHtml = '';
    let foundModel = '';
    try {
      // 1) المصدر الأدق: الجلسة النشطة في chatSessions
      if (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined') {
        const sess = chatSessions.find((s) => s && s.id === activeSessionId);
        const msgs = (sess && Array.isArray(sess.messages)) ? sess.messages : [];
        for (let i = msgs.length - 1; i >= 0; i--) {
          const m = msgs[i];
          if (m && m.role === 'assistant') {
            const rawContent = String(m.content || m.text || '');
            const candidate = _htmlToReadableText(rawContent);
            if (candidate.length >= 20) {
              txt = candidate;
              foundIdx = i;
              foundSessId = sess.id;
              foundRawHtml = rawContent;
              foundModel = String(m.model || '');
              for (let j = i - 1; j >= 0; j--) {
                if (msgs[j] && msgs[j].role === 'user') {
                  autoTopic = _htmlToReadableText(msgs[j].content || msgs[j].text || '').slice(0, 180);
                  break;
                }
              }
              break;
            }
          }
        }
        if (!autoTopic && sess && sess.title) {
          autoTopic = String(sess.title).slice(0, 180);
        }
      }
    } catch (e) {}

    // 2) احتياطي من الـ DOM
    if (!txt) {
      try {
        const bubbles = document.querySelectorAll('#chatMessagesContainer .message-bubble.assistant .message-content, .message-bubble.assistant .message-content, .chat-message.assistant .message-content');
        for (let i = bubbles.length - 1; i >= 0; i--) {
          const clone = bubbles[i].cloneNode(true);
          clone.querySelectorAll('.chat-msg-actions-bar, button').forEach((n) => n.remove());
          const cand = (clone.innerText || clone.textContent || '').trim();
          if (cand.length >= 20) {
            txt = cand;
            foundRawHtml = bubbles[i].innerHTML || '';
            break;
          }
        }
      } catch (e) {}
    }

    if (!txt) {
      if (typeof showToast === 'function') showToast('لا توجد إجابة حديثة في المحادثة الحالية.', 2500);
      return;
    }
    ta.value = txt.slice(0, 42000);
    _state.sourceMsgIdx = foundIdx;
    _state.sourceSessionId = foundSessId;
    _state.sourceRawHtml = foundRawHtml;
    _state.sourceModel = foundModel;
    _updateLinkBadge();
    if (foundModel) {
      _pickDifferentRefereeModel(foundModel);
    }

    const topicInp = document.getElementById('hrlTopicInput');
    if (topicInp && !topicInp.value.trim() && autoTopic) {
      topicInp.value = autoTopic;
    }
    if (typeof showToast === 'function') {
      showToast('✅ تم جلب آخر إجابة وإحالاتها وربطها بدورة الاستدراك الرسمية.', 2800);
    }
  }

  function _updateSelectionSummary() {
    const cnt = _state.selectedItemIds.size;
    const el = document.getElementById('hrlSelectedCount');
    if (el) el.textContent = cnt ? `${cnt} ملاحظة محددة للاستدراك` : 'لم تُحدد ملاحظات بعد';
    const btn = document.getElementById('hrlOfficialAmendBtn');
    if (btn) {
      btn.disabled = cnt === 0;
      btn.textContent = cnt
        ? `🧠 إرسال المحدّد (${cnt}) للاستدراك الرسمي إلى النموذج المنتج`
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
    wrap.style.display = 'block';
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

  function _collectSelectedDirectives() {
    const out = [];
    for (let i = 0; i < _state.actionableItems.length; i++) {
      const it = _state.actionableItems[i];
      const id = String(it.id || (i + 1));
      if (_state.selectedItemIds.has(id)) {
        const cat = (_CAT_LABELS[it.category] || _CAT_LABELS.weakest_link).label;
        const t = String(it.title || '').trim();
        const d = String(it.directive || '').trim();
        out.push(t && d && !d.startsWith(t) ? `[${cat}] ${t}: ${d}` : `[${cat}] ${d || t}`);
      }
    }
    return out;
  }

  async function runHarshRefereeLab() {
    if (_state.busy) return;
    const draft = (document.getElementById('hrlDraftTextarea')?.value || '').trim();
    if (draft.length < 30) {
      if (typeof showToast === 'function') showToast('أدخل نص مسودة أو فكرة لا تقل عن 30 حرفًا.', 2800);
      return;
    }
    const topic = (document.getElementById('hrlTopicInput')?.value || '').trim();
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
    const resultWrap = document.getElementById('hrlResultWrap');
    const resultBody = document.getElementById('hrlResultBody');
    const resultMeta = document.getElementById('hrlResultMeta');
    const checkWrap = document.getElementById('hrlChecklistWrap');

    _state.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ فتح إحالات المسودة والتحكيم القاسي…'; }
    if (statusEl) statusEl.textContent = enableLiveMcp
      ? 'يفتح المغني صفحات إحالات المسودة في الشاملة (read_pages_batch) ويشغّل المحكّم القاسي بجولات MCP حيّة…'
      : 'يفتح المغني صفحات إحالات المسودة في الشاملة ويجري المراحل الثلاث القاسية…';
    if (checkWrap) checkWrap.style.display = 'none';

    try {
      const resp = await fetch('/api/research/harsh-referee', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          draft_text: draft,
          draft_html: _state.sourceRawHtml || '',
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
        throw new Error(data.detail || data.message || 'تعذر إتمام التحكيم القاسي');
      }
      _state.lastReportMd = data.report_markdown || '';
      _state.lastMeta = data;
      if (resultMeta) {
        const draftCitN = Number(data.draft_citations_verified || 0);
        const mcpRoundsN = Number(data.mcp_rounds || 0);
        const modelUsed = _esc(data.model_used || model);
        resultMeta.innerHTML =
          `✅ فُحصت <strong>${draftCitN}</strong> صفحة من إحالات المسودة + <strong>${data.sources_checked || 0}</strong> شاهدًا إجمالًا`
          + (mcpRoundsN ? ` · <strong>${mcpRoundsN}</strong> جولات MCP حيّة` : '')
          + ` · النموذج: <code>${modelUsed}</code> · <strong>${data.elapsed_sec || 0} ث</strong>`;
      }
      if (resultBody) {
        resultBody.innerHTML = _renderMarkdownSafe(_state.lastReportMd);
      }
      if (resultWrap) resultWrap.style.display = 'block';
      _renderChecklist(data.actionable_items || []);
      if (statusEl) statusEl.textContent = 'اكتمل تقرير المحكّم القاسي — اختر الملاحظات وأرسلها للاستدراك الرسمي.';
    } catch (err) {
      if (statusEl) statusEl.textContent = '⚠️ ' + (err.message || err);
      if (typeof showToast === 'function') showToast('⚠️ ' + (err.message || err), 3500);
    } finally {
      _state.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = '⚔️ ابدأ التحكيم القاسي أمام الشاملة'; }
    }
  }

  async function hrlSendOfficialAmendment() {
    const selected = _collectSelectedDirectives();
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

    // تحديد رقم الإجابة الأصلية المرتبطة للاستدراك و«إغلاق البحث»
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
      content: `🧠 استدراك ومعالجة (${selected.length}) ملاحظة مختارة من «مختبر نقد مسودّتك»:\n${listTxt}`,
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

  function hrlCopyReport() {
    if (!_state.lastReportMd) return;
    navigator.clipboard?.writeText(_state.lastReportMd).then(() => {
      if (typeof showToast === 'function') showToast('📋 نُسخ تقرير التحكيم القاسي.', 2200);
    }).catch(() => {});
  }

  function hrlSendReportToChat() {
    const selected = _collectSelectedDirectives();
    if (!selected.length && !_state.lastReportMd) return;
    const inp = document.getElementById('chatInputText');
    if (!inp) return;

    // ربط الإرسال القادم بالإجابة الأصلية ليظهر زر «✅ إغلاق البحث» حتى عند التعديل اليدوي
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
      inp.value = `🧠 استدراك ومعالجة (${selected.length}) ملاحظة مختارة من «مختبر نقد مسودّتك»:\n${listTxt}`;
    } else {
      inp.value = '🧠 استدراك ومعالجة ملاحظات «مختبر نقد مسودّتك»:\n\n' + _state.lastReportMd;
    }
    inp.dispatchEvent(new Event('input', { bubbles: true }));
    closeHarshRefereeLab();
    inp.focus();
    if (typeof showToast === 'function') {
      showToast('تم إدراج الملاحظات بصيغة الاستدراك — يمكنك تعديلها ثم إرسالها وسيظهر زر «✅ إغلاق البحث» في الجواب.', 3500);
    }
  }

  window.openHarshRefereeLab = openHarshRefereeLab;
  window.closeHarshRefereeLab = closeHarshRefereeLab;
  window.hrlUnlinkSource = hrlUnlinkSource;
  window.hrlClearDraft = hrlClearDraft;
  window.hrlPullLastAssistantReply = hrlPullLastAssistantReply;
  window.hrlToggleItem = hrlToggleItem;
  window.hrlToggleAllItems = hrlToggleAllItems;
  window.runHarshRefereeLab = runHarshRefereeLab;
  window.hrlSendOfficialAmendment = hrlSendOfficialAmendment;
  window.hrlCopyReport = hrlCopyReport;
  window.hrlSendReportToChat = hrlSendReportToChat;
})();
