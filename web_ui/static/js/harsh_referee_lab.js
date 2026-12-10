// =============================================================================
// ⚔️ مختبر نقد مسودّتك — التحكيم القاسي أمام المكتبة الشاملة (v1.15.60)
// لا يكتب المقالة نيابة عن الباحث؛ بل يختبر فكره ومسودته بالمراحل الثلاث القاسية
// مربوطةً بنصوص أمهات المكتبة الشاملة.
// =============================================================================

(function () {
  'use strict';

  const _state = {
    busy: false,
    lastReportMd: '',
    lastMeta: null,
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

  function _ensureModal() {
    let modal = document.getElementById('harshRefereeLabModal');
    if (modal) return modal;
    modal = document.createElement('div');
    modal.id = 'harshRefereeLabModal';
    modal.className = 'modal-overlay';
    modal.style.display = 'none';
    modal.innerHTML = `
      <div class="modal-card hrl-modal-card" dir="rtl" onclick="event.stopPropagation()">
        <div class="hrl-header">
          <div>
            <h3>⚔️ مختبر نقد مسودّتك (التحكيم القاسي أمام الشاملة)</h3>
            <p class="hrl-sub">لا يكتب المغني المقالة نيابةً عنك — بل يختبر حجتك بقسوة علمية أمام نصوص أمهات الشاملة لكشف أضعف 3 حلقات، وسوء فهم السياق، والافتراضات المستترة.</p>
          </div>
          <button type="button" class="mcpe-close-btn" onclick="closeHarshRefereeLab()" title="إغلاق">✕</button>
        </div>

        <div class="hrl-body">
          <div class="hrl-row-top">
            <div class="hrl-field" style="flex:2;">
              <label for="hrlTopicInput">عنوان المسألة أو المقالة (اختياري):</label>
              <input type="text" id="hrlTopicInput" placeholder="مثال: حكم بيع العينة عند المذاهب الأربعة، أو دلالة بيت طرفة…">
            </div>
            <div class="hrl-field" style="flex:1;">
              <label for="hrlDisciplineSelect">الفن العلمي (لتوجيه أداة الشاملة):</label>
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
            <div class="hrl-field" style="width:130px;">
              <label for="hrlDeathMaxInput">سقف الوفاة (هـ):</label>
              <input type="number" id="hrlDeathMaxInput" min="1" max="1500" placeholder="اختياري">
            </div>
          </div>

          <div class="hrl-field">
            <div class="hrl-label-bar">
              <label for="hrlDraftTextarea">مسودّتك أو فكرتك وحجتك الأولية:</label>
              <div class="hrl-mini-actions">
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlPullLastAssistantReply()">📋 جلب آخر إجابة من المحادثة</button>
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlClearDraft()">مسح</button>
              </div>
            </div>
            <textarea id="hrlDraftTextarea" rows="7" placeholder="ضع هنا فكرتك غير الناضجة، أو مسودة مقالتك/بحثك، أو خلاصة حجتك واستدلالاتك ليحاكمها المغني أمام نصوص الشاملة…"></textarea>
          </div>

          <div class="hrl-stages-bar">
            <span class="hrl-stages-title">مراحل التحكيم القاسي:</span>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageWeak" checked> <span>⚔️ أضعف 3 حلقات استدلالية</span></label>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageSources" checked> <span>📚 المحاكمة أمام نصوص الشاملة</span></label>
            <label class="hrl-stage-pill"><input type="checkbox" id="hrlStageAssumptions" checked> <span>🧠 الافتراضات المستترة وأسئلة المناقشة</span></label>
          </div>

          <div class="hrl-actions-row">
            <button type="button" id="hrlRunBtn" class="btn-flat-primary" onclick="runHarshRefereeLab()">⚔️ ابدأ التحكيم القاسي أمام الشاملة</button>
            <span id="hrlStatusText" class="hrl-status"></span>
          </div>

          <div id="hrlResultWrap" class="hrl-result-wrap" style="display:none;">
            <div class="hrl-result-head">
              <div id="hrlResultMeta" class="hrl-result-meta"></div>
              <div class="hrl-mini-actions">
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlCopyReport()">📋 نسخ التقرير</button>
                <button type="button" class="btn-flat-secondary hrl-mini-btn" onclick="hrlSendReportToChat()">📩 إدراج في حقل المحادثة</button>
              </div>
            </div>
            <div id="hrlResultBody" class="hrl-result-body markdown-body"></div>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    return modal;
  }

  function openHarshRefereeLab(prefillText) {
    const modal = _ensureModal();
    modal.style.display = 'flex';
    const ta = document.getElementById('hrlDraftTextarea');
    if (ta && typeof prefillText === 'string' && prefillText.trim()) {
      ta.value = prefillText.trim();
    }
    setTimeout(() => { try { if (ta && !ta.value.trim()) ta.focus(); } catch (e) {} }, 60);
  }

  function closeHarshRefereeLab() {
    const modal = document.getElementById('harshRefereeLabModal');
    if (modal) modal.style.display = 'none';
  }

  function hrlClearDraft() {
    const ta = document.getElementById('hrlDraftTextarea');
    if (ta) ta.value = '';
    const rw = document.getElementById('hrlResultWrap');
    if (rw) rw.style.display = 'none';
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
    try {
      // 1) المصدر الأدق: الجلسة النشطة في chatSessions (متغير النطاق العام في chat.js)
      if (typeof chatSessions !== 'undefined' && Array.isArray(chatSessions) && typeof activeSessionId !== 'undefined') {
        const sess = chatSessions.find((s) => s && s.id === activeSessionId);
        const msgs = (sess && Array.isArray(sess.messages)) ? sess.messages : [];
        for (let i = msgs.length - 1; i >= 0; i--) {
          const m = msgs[i];
          if (m && m.role === 'assistant') {
            const candidate = _htmlToReadableText(m.content || m.text || '');
            if (candidate.length >= 20) {
              txt = candidate;
              // استخلاص سؤال المستخدم السابق كعنوان تلقائي إن كان حقل العنوان فارغًا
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

    // 2) احتياطي من الـ DOM بأسماء الفئات الحقيقية في chat.js
    if (!txt) {
      try {
        const bubbles = document.querySelectorAll('#chatMessagesContainer .message-bubble.assistant .message-content, .message-bubble.assistant .message-content, .chat-message.assistant .message-content');
        for (let i = bubbles.length - 1; i >= 0; i--) {
          const clone = bubbles[i].cloneNode(true);
          clone.querySelectorAll('.chat-msg-actions-bar, button').forEach((n) => n.remove());
          const cand = (clone.innerText || clone.textContent || '').trim();
          if (cand.length >= 20) {
            txt = cand;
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
    const topicInp = document.getElementById('hrlTopicInput');
    if (topicInp && !topicInp.value.trim() && autoTopic) {
      topicInp.value = autoTopic;
    }
    if (typeof showToast === 'function') showToast('✅ تم جلب آخر إجابة لتحكيمها قاسيًا أمام الشاملة.', 2500);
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
    const deathMaxVal = (document.getElementById('hrlDeathMaxInput')?.value || '').trim();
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

    _state.busy = true;
    if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ التحكيم القاسي وفحص نصوص الشاملة…'; }
    if (statusEl) statusEl.textContent = 'يستخرج المغني شواهد الشاملة المتصلة بمسودّتك ثم يجري المراحل الثلاث القاسية…';

    try {
      const resp = await fetch('/api/research/harsh-referee', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          draft_text: draft,
          topic,
          discipline,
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
        resultMeta.innerHTML = `✅ فُحصت <strong>${data.sources_checked || 0}</strong> نصوص محقّقة من المكتبة الشاملة في <strong>${data.elapsed_sec || 0} ث</strong>`;
      }
      if (resultBody) {
        resultBody.innerHTML = _renderMarkdownSafe(_state.lastReportMd);
      }
      if (resultWrap) resultWrap.style.display = 'block';
      if (statusEl) statusEl.textContent = 'اكتمل تقرير المحكّم القاسي.';
    } catch (err) {
      if (statusEl) statusEl.textContent = '⚠️ ' + (err.message || err);
      if (typeof showToast === 'function') showToast('⚠️ ' + (err.message || err), 3500);
    } finally {
      _state.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = '⚔️ ابدأ التحكيم القاسي أمام الشاملة'; }
    }
  }

  function hrlCopyReport() {
    if (!_state.lastReportMd) return;
    navigator.clipboard?.writeText(_state.lastReportMd).then(() => {
      if (typeof showToast === 'function') showToast('📋 نُسخ تقرير التحكيم القاسي.', 2200);
    }).catch(() => {});
  }

  function hrlSendReportToChat() {
    if (!_state.lastReportMd) return;
    const inp = document.getElementById('chatInputText');
    if (inp) {
      inp.value = 'تقرير المحكّم القاسي على مسودّتي — أرغب في مناقشة النقاط التالية وتحصينها:\n\n' + _state.lastReportMd.slice(0, 6000);
      inp.dispatchEvent(new Event('input'));
      closeHarshRefereeLab();
      inp.focus();
    }
  }

  window.openHarshRefereeLab = openHarshRefereeLab;
  window.closeHarshRefereeLab = closeHarshRefereeLab;
  window.hrlClearDraft = hrlClearDraft;
  window.hrlPullLastAssistantReply = hrlPullLastAssistantReply;
  window.runHarshRefereeLab = runHarshRefereeLab;
  window.hrlCopyReport = hrlCopyReport;
  window.hrlSendReportToChat = hrlSendReportToChat;
})();
