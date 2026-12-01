let compareSlots = [];
let compareTurns = [];
let compareBusy = false;
let compareTimers = {};
let compareAboutCache = {};
let compareClock = null;
let compareGeneration = 0;
let compareAgentsRendering = false;
const compareFolded = new Set();

function compareModelCatalog() {
  // ‏gemini-2.5-flash مستبعد من المقارنة مطلقًا بقرار الباحث: لا يُعرض في
  // قوائمها ولا يُختار افتراضيًا ولا يسند إليه أي دور فيها.
  const noFlash25 = (model) => !/gemini-2\.5-flash/.test(String(model?.id || ''));
  const live = (window.openrouterModelsList || []).filter(model => model && model.id && model.id !== 'local-almojtahed-8b' && noFlash25(model) && (typeof modelOutputKind !== 'function' || modelOutputKind(model) === 'text'));
  const base = live.length ? live : (window.SUGGESTED_MODELS || [
    { id: 'google/gemini-3.8-flash', name: 'Gemini 3.8 Flash' },
    { id: 'google/gemini-4-argon', name: 'Gemini 4 Argon' },
    { id: '~anthropic/claude-opus-latest', name: 'Claude Opus Latest' },
    { id: '~anthropic/claude-sonnet-latest', name: 'Claude Sonnet Latest' },
    { id: '~anthropic/claude-fable-latest', name: 'Claude Fable Latest' },
    { id: '~openai/gpt-luna-latest', name: 'GPT Luna Latest' },
    { id: '~openai/gpt-sol-latest', name: 'GPT Sol Latest' },
    { id: 'openai/gpt-4o', name: 'GPT-4o' }
  ]);
  const merged = typeof modelsWithSuggestedFirst === 'function' ? modelsWithSuggestedFirst(base, true) : base;
  return (merged || []).filter(noFlash25);
}

function compareModelName(modelId) {
  const found = compareModelCatalog().find(model => model.id === modelId);
  return found ? (found.name || found.id) : (modelId || 'اختر نموذجاً');
}

function cmpThinkingOptions(value) {
  const opts = [['low', 'منخفض · سريع'], ['medium', 'متوسط · متزن'], ['high', 'عالي · أعمق']];
  return opts.map(([v, label]) => `<option value="${v}" ${value === v ? 'selected' : ''}>${label}</option>`).join('');
}

function cmpContextOptions(value) {
  const opts = [[262144, '264K'], [524288, '500K'], [1048576, '1M'], [2097152, '2M']];
  return opts.map(([v, label]) => `<option value="${v}" ${Number(value) === v ? 'selected' : ''}>${label}</option>`).join('');
}

function compareSlotDefaults(index) {
  return {
    thinking: localStorage.getItem(`almojtahed_cmp_p${index}_thinking`) || 'medium',
    context: parseInt(localStorage.getItem(`almojtahed_cmp_p${index}_context`) || '1048576', 10) || 1048576
  };
}

function initCompareTab() {
  if (!compareSlots.length) {
    const saved = localStorage.getItem('almojtahed_active_chat_model');
    const catalog = compareModelCatalog();
    const savedModel = catalog.find(model => model.id === saved);
    const savedIsImage = savedModel && /image|vision/i.test(`${savedModel.id} ${savedModel.name || ''}`);
    const preferred = catalog.find(model => /claude-sonnet/.test(model.id) && !/image/i.test(model.id));
    const first = (savedModel && !savedIsImage) ? savedModel.id : (preferred || catalog[0]).id;
    compareSlots = [{ id: first, query: '', open: false, ...compareSlotDefaults(0) }];
  }
  compareSlots.forEach((slot, i) => {
    if (!slot.thinking || !slot.context) Object.assign(slot, compareSlotDefaults(i));
  });
  if (typeof loadOpenRouterModelsList === 'function' && !(window.openrouterModelsList || []).length) {
    loadOpenRouterModelsList();
  }
  renderCompareTab();
  refreshComparePaths();
}

function refreshCompareModelLists() {
  if (!document.getElementById('paneCompare')?.classList.contains('active')) return;
  renderCompareTab();
}

function addCompareSlot() {
  if (compareSlots.length >= 2) return;
  const used = new Set(compareSlots.map(slot => slot.id));
  const next = compareModelCatalog().find(model => !used.has(model.id)) || compareModelCatalog()[0];
  compareSlots.push({ id: next.id, query: '', open: false, ...compareSlotDefaults(compareSlots.length) });
  renderCompareTab();
  refreshComparePaths();
}

function setCompareSlotThinking(index, value) {
  if (!compareSlots[index]) return;
  compareSlots[index].thinking = value || 'medium';
  localStorage.setItem(`almojtahed_cmp_p${index}_thinking`, compareSlots[index].thinking);
}

function setCompareSlotContext(index, value) {
  if (!compareSlots[index]) return;
  compareSlots[index].context = parseInt(value, 10) || 1048576;
  localStorage.setItem(`almojtahed_cmp_p${index}_context`, String(compareSlots[index].context));
}

function removeCompareSlot(index) {
  if (compareSlots.length < 2) return;
  compareSlots.splice(index, 1);
  renderCompareTab();
}

function toggleCompareMenu(index) {
  compareSlots.forEach((slot, slotIndex) => {
    slot.open = slotIndex === index ? !slot.open : false;
  });
  renderCompareTab();
  const input = document.querySelector(`#comparePickers [data-slot="${index}"] .compare-slot-search`);
  if (input) input.focus();
}

function filterCompareSlot(index, value) {
  compareSlots[index].query = value || '';
  const menu = document.querySelector(`#comparePickers [data-slot="${index}"] .compare-slot-items`);
  if (!menu) return;
  const query = compareSlots[index].query.trim().toLowerCase();
  menu.innerHTML = compareSlotItems(compareSlots[index], query);
}

function chooseCompareModel(index, modelId) {
  compareSlots[index].id = modelId;
  compareSlots[index].open = false;
  compareSlots[index].query = '';
  renderCompareTab();
}

function compareSlotItems(slot, query) {
  const suggestedIds = new Set((window.SUGGESTED_MODELS || []).map(model => model.id));
  const models = compareModelCatalog().filter(model => {
    const haystack = `${model.name || ''} ${model.id}`.toLowerCase();
    return !query || haystack.includes(query);
  });
  const suggested = models.filter(model => suggestedIds.has(model.id));
  const rest = models.filter(model => !suggestedIds.has(model.id)).slice(0, 80);
  const row = (model) => `
      <div class="compare-slot-item ${model.id === slot.id ? 'active' : ''}" data-id="${model.id}">
        ${escapeHtml(model.name || model.id)}
      </div>
    `;
  const title = suggested.length ? '<div class="model-group-title">النماذج المقترحة</div>' : '';
  return (title + suggested.map(row).join('') + rest.map(row).join(''))
    || '<div class="compare-slot-item">لا توجد نتائج</div>';
}

function renderCompareTab() {
  const pickers = document.getElementById('comparePickers');
  const columns = document.getElementById('compareColumns');
  if (!pickers || !columns) return;

  pickers.innerHTML = compareSlots.map((slot, index) => `
    <div class="compare-slot ${slot.open ? 'open' : ''}" data-slot="${index}">
      <button type="button" class="compare-slot-trigger" data-toggle="${index}">
        <span>${escapeHtml(compareModelName(slot.id))}</span>
        ${index > 0 ? '<span class="compare-remove-slot" data-remove="' + index + '" title="إزالة النموذج">×</span>' : '<span>▾</span>'}
      </button>
      <div class="compare-slot-menu">
        <input class="compare-slot-search" placeholder="ابحث عن النموذج" value="${escapeHtml(slot.query || '')}">
        <div class="compare-slot-items">${compareSlotItems(slot, (slot.query || '').toLowerCase())}</div>
      </div>
      <div class="compare-path-controls">
        <label class="cmp-ctl"><span>درجة التفكير</span>
          <select onchange="setCompareSlotThinking(${index}, this.value)">${cmpThinkingOptions(slot.thinking)}</select>
        </label>
        <label class="cmp-ctl"><span>السياق</span>
          <select onchange="setCompareSlotContext(${index}, this.value)">${cmpContextOptions(slot.context)}</select>
        </label>
        <label class="cmp-ctl cmp-group-toggle" title="تفعيل بحث مجموعة الوكلاء لهذا النموذج وحده">
          <input type="checkbox" id="cmpUseGroup${index}" onchange="cmpToggleUseGroup(${index}, this.checked)">
          <span>المجموعات:</span>
        </label>
        <button type="button" class="cmp-path-btn" id="cmpGrpBtn${index}" onclick="toggleCmpMenu(${index}, 'g', event)" title="مجموعة هذا النموذج">
          <span id="cmpGrpLabel${index}">جارٍ التحميل...</span><span class="cmp-chev">▾</span>
        </button>
        <button type="button" class="cmp-path-btn" id="cmpAgtBtn${index}" onclick="toggleCmpMenu(${index}, 'a', event)" title="وكلاء هذا النموذج وخيارات بحثه">
          <span id="cmpAgtLabel${index}">كل وكلاء المجموعة</span><span class="cmp-chev">▾</span>
        </button>
      </div>
    </div>
  `).join('') + (compareSlots.length < 2 ? '<button type="button" class="compare-add-btn" id="compareAddModel" title="إضافة النموذج الآخر">+</button>' : '');

  columns.classList.toggle('split', compareSlots.length > 1);
  columns.innerHTML = compareSlots.map(slot => {
    const folded = compareFolded.has(slot.id);
    return `
    <section class="compare-column ${folded ? 'is-folded' : ''}" data-column="${escapeHtml(slot.id)}">
      <div class="compare-column-head">
        <span class="compare-column-title">${escapeHtml(compareModelName(slot.id))}</span>
        <span class="compare-column-tools">
          <span class="compare-timer" data-timer="${escapeHtml(slot.id)}">${formatCompareElapsed(slot.id)}</span>
          <button type="button" class="compare-fold-btn" data-fold="${escapeHtml(slot.id)}" title="${folded ? 'عرض وصف النموذج والسعر والسياق' : 'طي وصف النموذج والسعر والسياق'}">${folded ? 'عرض' : 'طي'}</button>
        </span>
      </div>
      <div class="compare-model-meta">
        <div class="compare-about" data-about="${escapeHtml(slot.id)}">${compareAboutHtml(slot.id)}</div>
        ${compareSpecsHtml(slot.id)}
      </div>
      <div class="compare-column-body">${renderCompareMessages(slot.id)}</div>
    </section>
  `;
  }).join('');
  compareSlots.forEach(slot => loadCompareAbout(slot.id));
  if (typeof window.enhanceProjectCitationsWithBookReader === 'function') {
    try { window.enhanceProjectCitationsWithBookReader(columns); } catch (e) {}
  }
  if (typeof window.renderForce3dBlocks === 'function') {
    try { window.renderForce3dBlocks(columns); } catch (e) {}
  }

  columns.querySelectorAll('.compare-column-body').forEach(body => {
    body.scrollTop = body.scrollHeight;
  });
  refreshComparePaths();
}

function renderCompareMessages(modelId) {
  if (!compareTurns.length) {
    return '<div class="compare-msg">سيظهر جواب هذا النموذج هنا.</div>';
  }
  return compareTurns.map(turn => {
    if (turn.role === 'user') {
      return `<div class="compare-msg user">${escapeHtml(turn.display || turn.content)}</div>`;
    }
    const answer = turn.answers?.[modelId];
    if (!answer) {
      if (!compareBusy) return '';
      const pending = turn.searching ? 'جارٍ بحث الوكلاء في الشاملة ثم الإجابة...' : 'جارٍ الإجابة...';
      return `<div class="compare-msg">${pending}</div>`;
    }
    if (answer.error) return `<div class="compare-msg error">${escapeHtml(answer.error)}</div>`;
    if (answer.streaming) {
      const live = answer.reply ? escapeHtml(answer.reply) : 'يكتب الآن...';
      return `<div class="compare-msg assistant compare-streaming">${live}</div>`;
    }
    const reply = answer.reply || '';
    const html = (typeof formatMarkdown === 'function') ? formatMarkdown(reply) : ((typeof marked !== 'undefined' && marked.parse) ? marked.parse(reply) : escapeHtml(reply));
    return `<div class="compare-msg assistant">${html}</div>`;
  }).join('');
}

function historyForCompareModel(modelId) {
  const messages = [];
  compareTurns.forEach(turn => {
    if (turn.role === 'user') messages.push({ role: 'user', content: turn.content });
    const reply = turn.answers?.[modelId]?.reply;
    if (reply) messages.push({ role: 'assistant', content: reply });
  });
  return messages;
}

function formatCompareElapsed(modelId) {
  const timer = compareTimers[modelId];
  if (!timer) return '—';
  const ms = timer.running ? Date.now() - timer.startedAt : timer.elapsedMs;
  if (ms == null || ms < 0) return '—';
  if (ms < 1000) return `${Math.max(0, Math.round(ms / 100) / 10)} ث`;
  return `${(ms / 1000).toFixed(1)} ث`;
}

function paintCompareColumn(modelId, finalized) {
  const body = document.querySelector(`.compare-column[data-column="${CSS.escape(modelId)}"] .compare-column-body`);
  if (!body) {
    renderCompareTab();
    return;
  }
  body.innerHTML = renderCompareMessages(modelId);
  if (finalized && typeof window.enhanceProjectCitationsWithBookReader === 'function') {
    try { window.enhanceProjectCitationsWithBookReader(body); } catch (e) {}
  }
  if (finalized && typeof window.renderForce3dBlocks === 'function') {
    try { window.renderForce3dBlocks(body); } catch (e) {}
  }
  body.scrollTop = body.scrollHeight;
}

function refreshCompareTimers() {
  document.querySelectorAll('.compare-timer').forEach(node => {
    node.textContent = formatCompareElapsed(node.dataset.timer);
  });
}

function ensureCompareClock() {
  if (compareClock) return;
  compareClock = setInterval(() => {
    if (!Object.values(compareTimers).some(timer => timer.running)) {
      clearInterval(compareClock);
      compareClock = null;
      return;
    }
    refreshCompareTimers();
  }, 100);
}

function compareModelRecord(modelId) {
  return (window.openrouterModelsList || []).find(model => model && model.id === modelId) || null;
}

function compareSpecsHtml(modelId) {
  const model = compareModelRecord(modelId);
  if (!model || !model.pricing) {
    return '<div class="compare-specs"><span class="compare-about-muted">جارٍ جلب السعر وطول السياق...</span></div>';
  }
  const prompt1m = Number(model.pricing.prompt_per_1m || 0);
  const comp1m = Number(model.pricing.completion_per_1m || 0);
  const promptPerToken = model.pricing.prompt_per_token ? `$${Number(model.pricing.prompt_per_token).toFixed(8)}` : '$0.00';
  const compPerToken = model.pricing.completion_per_token ? `$${Number(model.pricing.completion_per_token).toFixed(8)}` : '$0.00';
  const ctx = model.context_length ? Number(model.context_length).toLocaleString() : 'غير محدد';
  return `
    <div class="compare-specs specs-stats-grid">
      <div class="spec-stat-item">
        <span class="spec-stat-label">سعر الإدخال (Prompt)</span>
        <div class="spec-stat-val"><strong>$${prompt1m.toFixed(3)}</strong> / 1M توكن<span class="compare-spec-sub">(${promptPerToken} للتوكن)</span></div>
      </div>
      <div class="spec-stat-item">
        <span class="spec-stat-label">سعر الإخراج (Completion)</span>
        <div class="spec-stat-val"><strong>$${comp1m.toFixed(3)}</strong> / 1M توكن<span class="compare-spec-sub">(${compPerToken} للتوكن)</span></div>
      </div>
      <div class="spec-stat-item">
        <span class="spec-stat-label">سياق النموذج (Context)</span>
        <div class="spec-stat-val">${escapeHtml(ctx)} توكن</div>
      </div>
    </div>
  `;
}

function compareAboutHtml(modelId) {
  const cached = compareAboutCache[modelId];
  if (!cached || cached.loading) return '<span class="compare-about-muted">جارٍ جلب تعريف النموذج...</span>';
  if (cached.error) return `<span class="compare-about-muted">${escapeHtml(cached.error)}</span>`;
  return escapeHtml(cached.text);
}

function loadCompareAbout(modelId) {
  if (!modelId || Object.prototype.hasOwnProperty.call(compareAboutCache, modelId)) return;
  compareAboutCache[modelId] = { loading: true };
  fetch('/api/openrouter/model-about?model_id=' + encodeURIComponent(modelId))
    .then(res => res.ok ? res.json() : Promise.reject())
    .then(data => {
      compareAboutCache[modelId] = { text: data.description || '' };
      const node = document.querySelector(`.compare-about[data-about="${CSS.escape(modelId)}"]`);
      if (node) node.textContent = data.description || 'لا يوجد تعريف لهذا النموذج.';
    })
    .catch(() => {
      compareAboutCache[modelId] = { error: 'تعذر جلب تعريف هذا النموذج.' };
      const node = document.querySelector(`.compare-about[data-about="${CSS.escape(modelId)}"]`);
      if (node) node.textContent = 'تعذر جلب تعريف هذا النموذج.';
    });
}

async function submitCompareQuestion(event) {
  if (event && event.preventDefault) event.preventDefault();
  if (compareBusy) return;
  const input = document.getElementById('compareInput');
  const question = (input?.value || '').trim();
  if (compareAttachments.some(a => a.uploading)) {
    if (typeof showToast === 'function') showToast('يرجى الانتظار ثوانٍ حتى يكتمل حفظ الملف واستخراج محتواه...', 2500);
    return;
  }
  const validAttachments = compareAttachments.filter(a => !a.error && !a.uploading);
  if (!question && !validAttachments.length) return;
  if (!compareSlots.length || compareSlots.some(slot => !slot.id)) return;

  // المرفقات تذهب للنموذجين معًا بنصها المستخرج كما في المحادثة
  let fullQuestion = question;
  let displayQuestion = question;
  if (validAttachments.length) {
    const notices = validAttachments.map(a => `📁 [ملف مرفق محفوظ في المجلد: ${a.name} | مساره: ${a.path || a.url || ''}]`).join('\n');
    displayQuestion = (displayQuestion ? displayQuestion + '\n\n' : '') + notices;
    const texts = validAttachments
      .filter(a => (a.extractedText || '').trim())
      .map(a => `--- نص الملف المرفق «${a.name}» ---\n${String(a.extractedText).slice(0, 12000)}`)
      .join('\n\n');
    if (texts) fullQuestion = (fullQuestion ? fullQuestion + '\n\n' : '') + texts;
    compareAttachments = [];
    renderCompareAttachmentsPreview();
  }

  const generation = ++compareGeneration;
  refreshComparePaths();
  compareTurns.push({ role: 'user', content: fullQuestion, display: displayQuestion });
  const answerTurn = { role: 'assistant', answers: {}, searching: true };
  compareTurns.push(answerTurn);
  input.value = '';
  compareBusy = true;
  const button = document.getElementById('compareSendBtn');
  const stopButton = document.getElementById('compareStopBtn');
  if (button) button.disabled = true;
  if (stopButton) stopButton.disabled = false;
  compareSlots.forEach(slot => {
    compareTimers[slot.id] = { startedAt: Date.now(), elapsedMs: 0, running: true };
  });
  ensureCompareClock();
  renderCompareTab();

  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) { }

  // طريقة المحادثة كما هي لكل نموذج على حدة: طلب /api/chat كامل بمدير هو
  // النموذج نفسه وبمجموعة مساره ووكلائها وخيارات بحثه ودرجة تفكيره وسياقه،
  // فيتوازى المساران ويصل كل عمود جواب نموذجه النهائي كما في المحادثات.
  await Promise.all(compareSlots.map(async (slot, index) => {
    const finish = () => {
      compareTimers[slot.id] = {
        startedAt: compareTimers[slot.id]?.startedAt || Date.now(),
        elapsedMs: Date.now() - (compareTimers[slot.id]?.startedAt || Date.now()),
        running: false
      };
      refreshCompareTimers();
    };
    try {
      const agentPayload = buildCmpPathPayload(index);
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model: slot.id,
          provider: 'openrouter',
          api_key: savedKeys.openrouter || '',
          thinking_level: slot.thinking || 'medium',
          context_tokens: slot.context || 1048576,
          use_hybrid: true,
          messages: historyForCompareModel(slot.id),
          agent_group: agentPayload,
          mcp_servers: [],
          research_anchors: cmpOpt(index, 'anchors'),
          print_format: cmpOpt(index, 'print'),
          plan_indexes: cmpOpt(index, 'plan'),
          tools_manager: cmpOpt(index, 'tools'),
          agent_dispatch_mode: window.chatAgentDispatchMode || 'parallel'
        })
      });
      const data = await response.json().catch(() => ({}));
      if (generation !== compareGeneration) return;
      if (!response.ok) throw new Error(data.detail || 'تعذر الاتصال بالنموذج');
      answerTurn.answers[slot.id] = { reply: data.reply || 'عذرًا، لم أتلقَّ استجابة واضحة من الخادم.' };
    } catch (error) {
      if (generation !== compareGeneration) return;
      answerTurn.answers[slot.id] = { error: error.message || 'تعذر الجواب' };
    }
    finish();
    paintCompareColumn(slot.id, true);
  }));

  if (generation !== compareGeneration) return;
  compareBusy = false;
  if (button) button.disabled = false;
  if (stopButton) stopButton.disabled = true;
  refreshCompareTimers();
}

function handleCompareInputKey(event) {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    submitCompareQuestion();
  }
}

function stopCompareGeneration() {
  compareGeneration += 1;
  compareBusy = false;
  compareTurns.forEach(turn => {
    if (!turn.answers) return;
    Object.keys(turn.answers).forEach(mid => {
      const a = turn.answers[mid];
      if (a && a.streaming) turn.answers[mid] = { reply: a.reply || '' };
    });
    turn.searching = false;
  });
  Object.keys(compareTimers).forEach(mid => {
    if (compareTimers[mid]) compareTimers[mid].running = false;
  });
  const button = document.getElementById('compareSendBtn');
  const stopButton = document.getElementById('compareStopBtn');
  if (button) button.disabled = false;
  if (stopButton) stopButton.disabled = true;
  renderCompareTab();
}

function clearCompareAnswers() {
  compareGeneration += 1;
  compareTurns = [];
  compareTimers = {};
  compareBusy = false;
  const button = document.getElementById('compareSendBtn');
  const stopButton = document.getElementById('compareStopBtn');
  if (button) button.disabled = false;
  if (stopButton) stopButton.disabled = true;
  renderCompareTab();
}

function compareAgentGroups() {
  // فهرس المجموعات نفسه الذي تقرؤه المحادثة: يُحفظ بمفتاح مخصّص للمالك
  // الحالي (almojtahed_agent_groups::<owner>)، فقراءة المفتاح العاري هنا
  // كانت تُرجع فراغًا عند الأعضاء فتبدو مجموعات المقارنة معطّلة ولا تعمل.
  if (typeof readChatAgentGroups === 'function') {
    const groups = readChatAgentGroups();
    if (groups.length) return groups;
  }
  let groups = [];
  try {
    const key = (typeof ownerStorageKey === 'function') ? ownerStorageKey('almojtahed_agent_groups') : 'almojtahed_agent_groups';
    const raw = localStorage.getItem(key) || localStorage.getItem('almojtahed_agent_groups');
    if (raw) groups = JSON.parse(raw);
  } catch (e) {}
  if ((!groups || !groups.length) && window.agentGroups) groups = window.agentGroups;
  return (Array.isArray(groups) ? groups : []).filter(g => g && g.id && g.name);
}

// ===== مسارات المقارنة: لكل نموذج مجموعته ووكلاؤه وخيارات بحثه =====
// طريقة المحادثة مستنسخة كما هي: كل نموذج يُرسَل عبر /api/chat كاملًا
// مديرًا لمساره بمجموعته المختارة له وحده ووكلائها وخيارات بحثها الأربعة
// ودرجة تفكيره وسياقه؛ وحالة كل مسار محفوظة بمفاتيحه الخاصة فلا يتداخل
// المساران ولا يمسّان اختيار المحادثة.
function cmpKey(slot, name) { return `almojtahed_cmp_p${slot}_${name}`; }

function cmpReadGroupIds(slot, groups) {
  const valid = new Set((groups || []).map(g => g.id));
  const raw = localStorage.getItem(cmpKey(slot, 'group_ids'));
  if (raw !== null) {
    try {
      const ids = JSON.parse(raw);
      if (Array.isArray(ids)) {
        const kept = ids.filter(id => valid.has(id));
        if (kept.length) return kept.slice(0, 1);
      }
    } catch (e) {}
  }
  const one = localStorage.getItem(cmpKey(slot, 'group_id'));
  if (one && valid.has(one)) return [one];
  if (!groups || !groups.length) return [];
  const def = groups.find(g => g && g.is_default) || groups[0];
  return def ? [def.id] : [];
}

function cmpWriteGroupIds(slot, ids) {
  const groups = compareAgentGroups();
  const valid = new Set(groups.map(g => g.id));
  ids = (Array.isArray(ids) ? ids : []).filter(id => valid.has(id)).slice(0, 1);
  localStorage.setItem(cmpKey(slot, 'group_ids'), JSON.stringify(ids));
  localStorage.setItem(cmpKey(slot, 'group_id'), ids[0] || '');
  return ids;
}

function cmpChosenGroup(slot) {
  const groups = compareAgentGroups();
  const ids = cmpReadGroupIds(slot, groups);
  return groups.find(g => ids.includes(g.id)) || null;
}

function cmpAgentsChosen(slot, group) {
  const agents = (Array.isArray(group?.agents) ? group.agents : []).filter(agent => agent.kind !== 'mcp');
  const raw = localStorage.getItem(cmpKey(slot, 'agents_' + group.id));
  if (raw === null) return agents.slice();
  let selectedIds = [];
  try { selectedIds = JSON.parse(raw); } catch (e) { return agents.slice(); }
  if (!Array.isArray(selectedIds)) return agents.slice();
  return agents.filter(a => selectedIds.includes(a.id));
}

function cmpMcpToolsChosen(slot, mcp) {
  const tools = Array.isArray(mcp?.tools) ? mcp.tools : [];
  const raw = localStorage.getItem(cmpKey(slot, 'mcp_tools_' + mcp.id));
  if (raw === null) return tools.slice();
  let names = [];
  try { names = JSON.parse(raw); } catch (e) { return tools.slice(); }
  if (!Array.isArray(names)) return tools.slice();
  return tools.filter(tool => names.includes(tool.name));
}

const CMP_RESEARCH_OPTIONS = [
  ['anchors', 'مراسي البحث والبحث الدلالي'],
  ['print', 'طباعة منسقة مع الحواشي'],
  ['plan', 'رسم خطة البحث وفهارسها'],
  ['tools', 'مدير الأدوات — جامع الشواهد الموثقة']
];

function cmpOpt(slot, name) {
  const raw = localStorage.getItem(cmpKey(slot, 'research_' + name));
  return raw === null ? true : raw === '1';
}

function cmpSetOpt(slot, name, checked) {
  localStorage.setItem(cmpKey(slot, 'research_' + name), checked ? '1' : '0');
  const box = document.getElementById(`cmpOpt${slot}_${name}`);
  if (box) box.checked = !!checked;
}

function cmpToggleUseGroup(slot, checked) {
  if (checked && !cmpReadGroupIds(slot, compareAgentGroups()).length) {
    const box = document.getElementById(`cmpUseGroup${slot}`);
    if (box) box.checked = false;
    if (typeof showToast === 'function') showToast('حدد مجموعة أولًا من قائمة مجموعات هذا النموذج', 2500);
    return;
  }
  localStorage.setItem(cmpKey(slot, 'use_group'), checked ? 'true' : 'false');
}

function ensureCmpMenus(slot) {
  if (document.getElementById(`cmpMenu${slot}G`)) return;
  const g = document.createElement('div');
  g.className = 'chat-subagent-checklist-dropdown cmp-path-menu';
  g.id = `cmpMenu${slot}G`;
  g.style.display = 'none';
  g.innerHTML = `
    <div class="chat-checklist-header">
      <div class="chat-checklist-title"><span>تحديد المجموعات</span></div>
      <div class="chat-checklist-actions">
        <button type="button" class="btn-checklist-action" onclick="cmpClearGroup(${slot})">إلغاء التحديد</button>
      </div>
    </div>
    <div class="chat-checklist-items" id="cmpGrpItems${slot}"></div>
    <div class="chat-checklist-footer">
      <span id="cmpGrpBadge${slot}" class="chat-checklist-count-badge">لم تُحدد أي مجموعة</span>
      <button type="button" class="btn-checklist-done" onclick="closeCmpMenus()">تم الاعتماد ✓</button>
    </div>`;
  document.body.appendChild(g);
  const a = document.createElement('div');
  a.className = 'chat-subagent-checklist-dropdown cmp-path-menu';
  a.id = `cmpMenu${slot}A`;
  a.style.display = 'none';
  a.innerHTML = `
    <div class="chat-checklist-header">
      <div class="chat-checklist-title"><span>👥</span><span>تحديد الوكلاء وفروع MCP</span></div>
      <div class="chat-checklist-actions">
        <button type="button" class="btn-checklist-action" onclick="cmpSelectAllAgents(${slot}, true)">تحديد الكل</button>
        <span class="checklist-sep">•</span>
        <button type="button" class="btn-checklist-action" onclick="cmpSelectAllAgents(${slot}, false)">إلغاء الكل</button>
      </div>
    </div>
    <div class="chat-checklist-items" id="cmpAgtItems${slot}"></div>
    ${CMP_RESEARCH_OPTIONS.map(([name, label]) => `
    <label class="chat-checklist-mcp-toggle">
      <input type="checkbox" id="cmpOpt${slot}_${name}" checked onchange="cmpSetOpt(${slot}, '${name}', this.checked)">
      <span>${label}</span>
    </label>`).join('')}
    <div class="chat-checklist-footer">
      <span id="cmpAgtBadge${slot}" class="chat-checklist-count-badge">تم تحديد 0 وكلاء و 0 فروع</span>
      <button type="button" class="btn-checklist-done" onclick="closeCmpMenus()">تم الاعتماد ✓</button>
    </div>`;
  document.body.appendChild(a);
}

function renderCmpPath(slot) {
  ensureCmpMenus(slot);
  const groups = compareAgentGroups();
  const ids = cmpWriteGroupIds(slot, cmpReadGroupIds(slot, groups));
  const useBox = document.getElementById(`cmpUseGroup${slot}`);
  const savedUse = localStorage.getItem(cmpKey(slot, 'use_group'));
  if (useBox) useBox.checked = (savedUse === null ? true : savedUse === 'true') && ids.length > 0;
  const grpLabel = document.getElementById(`cmpGrpLabel${slot}`);
  if (grpLabel) {
    grpLabel.textContent = !groups.length ? 'لا توجد مجموعات'
      : (!ids.length ? 'لم تُحدد أي مجموعة' : (groups.find(g => g.id === ids[0])?.name || 'مجموعة'));
  }
  const grpBadge = document.getElementById(`cmpGrpBadge${slot}`);
  if (grpBadge) grpBadge.textContent = ids.length
    ? `تم تحديد مجموعة واحدة من أصل ${groups.length} (اختيار واحد فقط)` : 'لم تُحدد أي مجموعة';
  const grpItems = document.getElementById(`cmpGrpItems${slot}`);
  if (grpItems) {
    grpItems.innerHTML = groups.map(gr => {
      const on = ids.includes(gr.id);
      const agentCount = gr.agents ? gr.agents.length : 0;
      return `
      <div class="chat-checklist-item ${on ? 'is-selected' : ''}" onclick="cmpGroupItemClick(${slot}, '${escapeHtml(gr.id)}')">
        <input type="checkbox" class="chat-agent-item-checkbox" data-group-id="${escapeHtml(gr.id)}" ${on ? 'checked' : ''} onclick="event.stopPropagation()" onchange="cmpToggleGroup(${slot}, '${escapeHtml(gr.id)}', this.checked)">
        <div class="chat-agent-item-info">
          <div class="chat-agent-item-name">
            <span>${escapeHtml(gr.name)}</span>
            <span class="chat-agent-scope-badge">${agentCount} وكلاء</span>
          </div>
          <div class="chat-agent-item-desc" title="${escapeHtml(gr.desc || '')}">${escapeHtml(gr.desc || 'مجموعة وكلاء مساعدين')}</div>
        </div>
      </div>`;
    }).join('');
  }

  CMP_RESEARCH_OPTIONS.forEach(([name]) => {
    const box = document.getElementById(`cmpOpt${slot}_${name}`);
    if (box) box.checked = cmpOpt(slot, name);
  });

  const group = groups.find(gr => ids.includes(gr.id)) || null;
  const agtBtn = document.getElementById(`cmpAgtBtn${slot}`);
  const agtLabel = document.getElementById(`cmpAgtLabel${slot}`);
  const agtItems = document.getElementById(`cmpAgtItems${slot}`);
  const agtBadge = document.getElementById(`cmpAgtBadge${slot}`);
  const mcpAgents = group ? (group.agents || []).filter(x => x.kind === 'mcp' && x.enabled !== false && (x.tools || []).length) : [];
  if (!group || (!(group.agents || []).length && !mcpAgents.length)) {
    if (agtBtn) agtBtn.style.display = 'none';
    return;
  }
  if (agtBtn) agtBtn.style.display = '';
  const chosenAgents = cmpAgentsChosen(slot, group);
  const chosenIds = new Set(chosenAgents.map(x => x.id));
  let toolTotal = 0;
  let toolCount = 0;
  mcpAgents.forEach(mcp => {
    toolTotal += (mcp.tools || []).length;
    toolCount += cmpMcpToolsChosen(slot, mcp).length;
  });
  const agentTotal = (group.agents || []).filter(x => x.kind !== 'mcp').length;
  if (agtLabel) {
    const parts = [];
    if (agentTotal) {
      if (!chosenIds.size) parts.push('لم يُحدد وكيل');
      else if (chosenIds.size === agentTotal) parts.push(`كل وكلاء المجموعة (${agentTotal})`);
      else parts.push(`${chosenIds.size} وكلاء من ${agentTotal}`);
    }
    if (toolTotal) parts.push(toolCount === toolTotal ? `كل فروع MCP (${toolTotal})` : `${toolCount} فروع MCP من ${toolTotal}`);
    agtLabel.textContent = parts.length ? parts.join(' + ') : 'لا توجد فروع';
  }
  if (agtBadge) agtBadge.textContent = `تم تحديد ${chosenIds.size} وكلاء و ${toolCount} فروع`;
  if (agtItems) {
    let html = '';
    (group.agents || []).forEach(x => {
      if (x.kind === 'mcp') return;
      const isChecked = chosenIds.has(x.id);
      const scopeCount = (x.booksScope && x.booksScope.length) ? x.booksScope.length : ((x.books && x.books.length) ? x.books.length : 0);
      const scopeText = scopeCount > 0 ? `${scopeCount} كتب` : 'شامل التراث';
      html += `
      <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}" onclick="cmpAgentItemClick(${slot}, '${escapeHtml(x.id)}')">
        <input type="checkbox" class="chat-agent-item-checkbox" data-agent-id="${escapeHtml(x.id)}" ${isChecked ? 'checked' : ''} onclick="event.stopPropagation()" onchange="cmpToggleAgent(${slot}, '${escapeHtml(x.id)}', this.checked)">
        <div class="chat-agent-item-info">
          <div class="chat-agent-item-name">
            <span>${escapeHtml(x.name)}</span>
            <span class="chat-agent-scope-badge">${escapeHtml(scopeText)}</span>
          </div>
          <div class="chat-agent-item-desc" title="${escapeHtml(x.desc || '')}">${escapeHtml(x.desc || 'وكيل مساعد متخصص')}</div>
        </div>
        <button type="button" class="btn-secondary-action" style="font-size: 11px; padding: 4px 10px; white-space: nowrap;" onclick="event.stopPropagation(); editAgentFromChat('${escapeHtml(group.id)}', '${escapeHtml(x.id)}')" title="تعديل بطاقة هذا الوكيل">تعديل</button>
      </div>`;
    });
    mcpAgents.forEach(mcp => {
      const selectedNames = cmpMcpToolsChosen(slot, mcp).map(tool => tool.name);
      html += `<div class="chat-checklist-group-label">${escapeHtml(mcp.name)}</div>`;
      (mcp.tools || []).forEach(tool => {
        const isChecked = selectedNames.includes(tool.name);
        html += `
      <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}">
        <input type="checkbox" class="chat-agent-item-checkbox" data-mcp-id="${escapeHtml(mcp.id)}" data-tool-name="${escapeHtml(tool.name)}" ${isChecked ? 'checked' : ''} onchange="cmpToggleMcpTool(${slot}, this)">
        <div class="chat-agent-item-info">
          <div class="chat-agent-item-name"><span>${escapeHtml(tool.name)}</span></div>
          <div class="chat-agent-item-desc" title="${escapeHtml(tool.description || '')}">${escapeHtml(tool.description || 'فرع من خادم MCP')}</div>
        </div>
      </div>`;
      });
    });
    agtItems.innerHTML = html;
  }
}

function refreshComparePaths() {
  compareSlots.forEach((_, i) => renderCmpPath(i));
}
window.refreshComparePaths = refreshComparePaths;
window.renderCompareAgents = refreshComparePaths;

function placeCmpMenu(slot, kind) {
  kind = String(kind || 'G').toUpperCase();
  const menu = document.getElementById(`cmpMenu${slot}${kind}`);
  const btn = document.getElementById(kind === 'G' ? `cmpGrpBtn${slot}` : `cmpAgtBtn${slot}`);
  if (!menu || !btn || menu.style.display === 'none') return;
  const rect = btn.getBoundingClientRect();
  const width = Math.min(420, window.innerWidth - 16);
  let left = rect.right - width;
  if (left < 8) left = 8;
  if (left + width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - width - 8);
  const spaceBelow = window.innerHeight - rect.bottom - 12;
  const spaceAbove = rect.top - 12;
  menu.style.position = 'fixed';
  menu.style.left = `${Math.round(left)}px`;
  menu.style.right = 'auto';
  menu.style.width = `${Math.round(width)}px`;
  menu.style.zIndex = '500300';
  if (spaceBelow >= 240 || spaceBelow >= spaceAbove) {
    menu.style.top = `${Math.round(rect.bottom + 8)}px`;
    menu.style.bottom = 'auto';
    menu.style.maxHeight = `${Math.round(Math.max(180, spaceBelow))}px`;
  } else {
    menu.style.top = 'auto';
    menu.style.bottom = `${Math.round(window.innerHeight - rect.top + 8)}px`;
    menu.style.maxHeight = `${Math.round(Math.max(180, spaceAbove))}px`;
  }
}

function toggleCmpMenu(slot, kind, event) {
  if (event) { event.preventDefault(); event.stopPropagation(); }
  // الأزرار تنادي بحرف صغير ('g'/'a') والقوائم معرفاتها كبيرة ('G'/'A'):
  // التوحيد هنا حتى لا يبحث الفتح عن معرف غير موجود فيصمت النقر كليًا.
  kind = String(kind || 'G').toUpperCase();
  ensureCmpMenus(slot);
  renderCmpPath(slot);
  const menu = document.getElementById(`cmpMenu${slot}${kind}`);
  if (!menu) return;
  const isOpen = menu.style.display !== 'none';
  closeCmpMenus();
  if (isOpen) return;
  menu.style.display = 'flex';
  placeCmpMenu(slot, kind);
}

function closeCmpMenus() {
  document.querySelectorAll('.cmp-path-menu').forEach(menu => { menu.style.display = 'none'; });
}

if (!window._cmpMenusBound) {
  window._cmpMenusBound = true;
  window.addEventListener('resize', () => document.querySelectorAll('.cmp-path-menu').forEach(m => { if (m.style.display !== 'none') { const id = m.id; placeCmpMenu(Number(id.replace('cmpMenu', '').slice(0, 1)), id.slice(-1)); } }));
  document.addEventListener('scroll', () => document.querySelectorAll('.cmp-path-menu').forEach(m => { if (m.style.display !== 'none') { const id = m.id; placeCmpMenu(Number(id.replace('cmpMenu', '').slice(0, 1)), id.slice(-1)); } }), true);
  document.addEventListener('click', (e) => {
    if (e.target.closest('.cmp-path-menu') || e.target.closest('.compare-path-controls')) return;
    closeCmpMenus();
  });
}

function cmpGroupItemClick(slot, groupId) {
  const items = document.getElementById(`cmpGrpItems${slot}`);
  const cb = items?.querySelector(`input[data-group-id="${groupId}"]`);
  if (!cb) return;
  cmpToggleGroup(slot, groupId, !cb.checked);
}

function cmpToggleGroup(slot, groupId, isChecked) {
  let ids = isChecked ? [groupId] : cmpReadGroupIds(slot, compareAgentGroups()).filter(id => id !== groupId);
  ids = cmpWriteGroupIds(slot, ids);
  if (ids.length) localStorage.setItem(cmpKey(slot, 'use_group'), 'true');
  renderCmpPath(slot);
}

function cmpClearGroup(slot) {
  cmpWriteGroupIds(slot, []);
  renderCmpPath(slot);
}

function cmpAgentItemClick(slot, agentId) {
  const items = document.getElementById(`cmpAgtItems${slot}`);
  const cb = items?.querySelector(`input[data-agent-id="${agentId}"]`);
  if (!cb) return;
  cmpToggleAgent(slot, agentId, !cb.checked);
}

function cmpToggleAgent(slot, agentId, isChecked) {
  const group = cmpChosenGroup(slot);
  if (!group) return;
  let selectedIds = cmpAgentsChosen(slot, group).map(x => x.id);
  if (isChecked) { if (!selectedIds.includes(agentId)) selectedIds.push(agentId); }
  else selectedIds = selectedIds.filter(id => id !== agentId);
  localStorage.setItem(cmpKey(slot, 'agents_' + group.id), JSON.stringify(selectedIds));
  renderCmpPath(slot);
}

function cmpToggleMcpTool(slot, el) {
  const group = cmpChosenGroup(slot);
  if (!group) return;
  const mcp = (group.agents || []).find(x => x.id === el.getAttribute('data-mcp-id'));
  if (!mcp) return;
  const toolName = el.getAttribute('data-tool-name');
  let names = cmpMcpToolsChosen(slot, mcp).map(tool => tool.name);
  if (el.checked) { if (!names.includes(toolName)) names.push(toolName); }
  else names = names.filter(n => n !== toolName);
  localStorage.setItem(cmpKey(slot, 'mcp_tools_' + mcp.id), JSON.stringify(names));
  el.closest('.chat-checklist-item')?.classList.toggle('is-selected', el.checked);
  renderCmpPath(slot);
}

function cmpSelectAllAgents(slot, selectAll) {
  const group = cmpChosenGroup(slot);
  if (!group) return;
  const ids = selectAll ? (group.agents || []).filter(x => x.kind !== 'mcp').map(x => x.id) : [];
  localStorage.setItem(cmpKey(slot, 'agents_' + group.id), JSON.stringify(ids));
  (group.agents || []).filter(x => x.kind === 'mcp').forEach(mcp => {
    localStorage.setItem(cmpKey(slot, 'mcp_tools_' + mcp.id), JSON.stringify(selectAll ? (mcp.tools || []).map(t => t.name) : []));
  });
  renderCmpPath(slot);
}

// حمولة مجموعة مسار واحد، ببنية حمولة المحادثة نفسها: الوكلاء المختارون،
// ووكلاء MCP أنفسهم باحثين متى بقي لهم فرع مختار (مجموعات كمجموعة خزانة
// وكيلها الوحيد MCP)، ومن لا نموذج في بطاقته فنموذج هذا المسار نموذجه —
// فلا يدخل ‏gemini-2.5-flash المقارنة من أي باب.
function buildCmpPathPayload(slot) {
  if (localStorage.getItem(cmpKey(slot, 'use_group')) === 'false') return null;
  const group = cmpChosenGroup(slot);
  if (!group) return null;
  const fallbackModel = compareSlots[slot]?.id || '';
  const bundles = [];
  cmpAgentsChosen(slot, group).forEach(agent => bundles.push(agent));
  (group.agents || []).filter(x => x && x.kind === 'mcp' && x.enabled !== false).forEach(agent => {
    if (!cmpMcpToolsChosen(slot, agent).length) return;
    if (!bundles.some(b => b.id === agent.id)) bundles.push(agent);
  });
  if (!bundles.length) return null;
  const chosenIds = new Set(cmpAgentsChosen(slot, group).map(x => x.id));
  const booksSet = new Set();
  bundles.forEach(agent => {
    const bList = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
    bList.forEach(b => { if (b && String(b).trim()) booksSet.add(String(b).trim()); });
  });
  const activeAgent = bundles[0];
  const isMulti = bundles.length > 1;
  const mapAgent = (agent) => {
    const booksList = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
    return {
      id: agent.id,
      name: agent.name,
      desc: agent.desc || '',
      system_prompt: agent.systemPrompt || agent.system_prompt || '',
      systemPrompt: agent.systemPrompt || agent.system_prompt || '',
      model: agent.model || fallbackModel,
      thinking: agent.thinking || 'medium',
      books: booksList,
      booksScope: booksList,
      death_max: agent.death_max != null ? Number(agent.death_max) : null,
      is_director: !!(agent.is_director || agent.role === 'director' || agent.kind === 'director'),
      role: agent.role || '',
      kind: agent.kind || '',
      search_mode: agent.search_mode || ((agent.use_hybrid === false) ? 'semantic' : 'hybrid'),
      use_hybrid: agent.use_hybrid !== false,
      context_tokens: agent.context_tokens || agent.contextTokens || 1048576,
      extract_count: agent.extract_count || agent.topK || agent.top_k || 80,
      pool_size: parseInt(agent.poolSize) || 250,
      top_k: parseInt(agent.topK || agent.top_k || agent.topRerank) || 40,
      temp: agent.temp !== undefined ? agent.temp : 0.2,
      scope_summary: booksList.length > 0 ? `${booksList.length} كتاب محدد` : 'شامل المخزن التراثي'
    };
  };
  return {
    id: group.id,
    name: group.name,
    desc: group.desc || '',
    death_max: group.death_max != null ? Number(group.death_max)
      : (activeAgent.death_max != null ? Number(activeAgent.death_max) : null),
    research_profile: group.research_profile || null,
    active_agent: {
      id: activeAgent.id,
      name: isMulti ? `فريق الوكلاء المختارين (${bundles.length}): ${bundles.map(b => b.name).join(' + ')}` : activeAgent.name,
      desc: isMulti ? bundles.map(b => `[${b.name}]: ${b.desc || ''}`).join(' | ') : (activeAgent.desc || ''),
      model: activeAgent.model || fallbackModel,
      thinking: activeAgent.thinking || 'medium',
      system_prompt: isMulti
        ? bundles.map(b => `### اختصاص وتوجيه الوكيل «${b.name}» من مجموعة «${group.name}»:\n${b.systemPrompt || b.desc || ''}`).join('\n\n')
        : (activeAgent.systemPrompt || ''),
      books: Array.from(booksSet),
      death_max: activeAgent.death_max != null ? Number(activeAgent.death_max) : null,
      pool_size: parseInt(activeAgent.poolSize) || 250,
      top_k: parseInt(activeAgent.topK || activeAgent.top_k || activeAgent.topRerank) || 40,
      temp: activeAgent.temp !== undefined ? activeAgent.temp : 0.2
    },
    disabled_agents: (group.agents || [])
      .filter(a => a && a.kind !== 'mcp' && !chosenIds.has(a.id))
      .map(a => ({ name: a.name, desc: a.desc || '' })),
    agents: bundles.map(mapAgent)
  };
}

function toggleCompareFold(modelId) {
  if (!modelId) return;
  if (compareFolded.has(modelId)) compareFolded.delete(modelId);
  else compareFolded.add(modelId);
  const column = document.querySelector(`.compare-column[data-column="${CSS.escape(modelId)}"]`);
  if (!column) return;
  const folded = compareFolded.has(modelId);
  column.classList.toggle('is-folded', folded);
  const button = column.querySelector('[data-fold]');
  if (button) {
    button.textContent = folded ? 'عرض' : 'طي';
    button.title = folded ? 'عرض وصف النموذج والسعر والسياق' : 'طي وصف النموذج والسعر والسياق';
  }
}

document.addEventListener('click', (event) => {
  const fold = event.target.closest('[data-fold]');
  if (fold) {
    event.preventDefault();
    event.stopPropagation();
    toggleCompareFold(fold.dataset.fold);
    return;
  }
  const add = event.target.closest('#compareAddModel');
  if (add) {
    addCompareSlot();
    return;
  }
  const remove = event.target.closest('[data-remove]');
  if (remove) {
    event.stopPropagation();
    removeCompareSlot(Number(remove.dataset.remove));
    return;
  }
  const toggle = event.target.closest('[data-toggle]');
  if (toggle) {
    toggleCompareMenu(Number(toggle.dataset.toggle));
    return;
  }
  const item = event.target.closest('.compare-slot-item[data-id]');
  if (item) {
    const slot = item.closest('[data-slot]');
    chooseCompareModel(Number(slot.dataset.slot), item.dataset.id);
    return;
  }
  if (!event.target.closest('.cmp-path-menu, .compare-path-controls')) closeCmpMenus();
  if (!event.target.closest('.compare-slot')) {
    if (compareSlots.some(slot => slot.open)) {
      compareSlots.forEach(slot => { slot.slotOpen = false; slot.open = false; });
      renderCompareTab();
    }
  }
});

document.addEventListener('input', (event) => {
  if (!event.target.classList?.contains('compare-slot-search')) return;
  const slot = event.target.closest('[data-slot]');
  filterCompareSlot(Number(slot.dataset.slot), event.target.value);
});


// مرفقات المقارنة: الرفع نفسه في المحادثة، وتذهب للنموذجين معًا
let compareAttachments = [];

async function handleCompareFileSelected(e) {
  const files = Array.from(e.target.files || []);
  if (!files.length) return;
  const preview = document.getElementById('compareAttachmentsPreview');
  if (preview) preview.style.display = 'flex';
  for (const file of files) {
    const item = {
      id: 'upload_' + Date.now() + '_' + Math.random().toString(36).substr(2, 5),
      name: file.name, uploading: true, error: null
    };
    compareAttachments.push(item);
    renderCompareAttachmentsPreview();
    try {
      const formData = new FormData();
      formData.append('file', file);
      const resp = await fetch('/api/chat/upload', { method: 'POST', body: formData });
      const data = await resp.json().catch(() => ({}));
      if (data.success) {
        item.uploading = false;
        item.safeName = data.safe_filename;
        item.url = data.file_url;
        item.path = data.file_path;
        item.size = data.file_size;
        item.type = data.file_type;
        item.extractedText = data.extracted_text;
        item.hasImage = data.has_image;
        item.base64Data = data.base64_data;
        renderCompareAttachmentsPreview();
        if (typeof showToast === 'function') showToast(`📁 تم حفظ «${data.filename}» واستخراج نصوصه بنجاح!`, 2500);
      } else {
        item.uploading = false;
        item.error = data.detail || data.error || 'فشل الرفع';
        renderCompareAttachmentsPreview();
        if (typeof showToast === 'function') showToast(`❌ فشل حفظ «${file.name}»: ${item.error}`, 3500);
      }
    } catch (err) {
      item.uploading = false;
      item.error = err.message || 'خطأ في الشبكة';
      renderCompareAttachmentsPreview();
    }
  }
  e.target.value = '';
}

function renderCompareAttachmentsPreview() {
  const preview = document.getElementById('compareAttachmentsPreview');
  if (!preview) return;
  preview.innerHTML = compareAttachments.map((att, i) => {
    if (att.uploading) {
      return `<span style="font-size: 11.5px; background: rgba(184, 115, 51, 0.08); border: 1px dashed var(--accent-clay); color: var(--accent-clay); padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px;"><span style="display: inline-block; animation: spin 1s linear infinite;">⏳</span> جارٍ حفظ <strong>${escapeHtml(att.name)}</strong> واستخراج محتواه...</span>`;
    }
    if (att.error) {
      return `<span style="font-size: 11.5px; background: rgba(220, 53, 69, 0.1); border: 1px solid #dc3545; color: #dc3545; padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px;">❌ ${escapeHtml(att.name)} (${escapeHtml(att.error)}) <button onclick="removeCompareAttachment(${i})" style="background: none; border: none; cursor: pointer; color: #dc3545; font-size: 14px;">&times;</button></span>`;
    }
    const icon = att.hasImage ? '🖼️' : (att.name.endsWith('.pdf') ? '📕' : (att.name.endsWith('.docx') ? '📝' : '📄'));
    return `<span style="font-size: 11.5px; background: var(--bg-surface); border: 1px solid var(--border-subtle); padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);" title="مسار الملف على القرص: ${escapeHtml(att.path || '')}"><span>${icon}</span><span style="font-weight: 600; color: var(--text-main);">${escapeHtml(att.name)}</span><span style="color: var(--accent-clay); font-size: 10px; font-weight: 700;">(محفوظ بالبوكت)</span><button onclick="removeCompareAttachment(${i})" style="background: none; border: none; cursor: pointer; color: var(--text-light); font-size: 15px; line-height: 1;" title="حذف المرفق">&times;</button></span>`;
  }).join('');
  preview.style.display = compareAttachments.length ? 'flex' : 'none';
}

function removeCompareAttachment(idx) {
  compareAttachments.splice(idx, 1);
  renderCompareAttachmentsPreview();
}
window.handleCompareFileSelected = handleCompareFileSelected;
window.removeCompareAttachment = removeCompareAttachment;

window.clearCompareAnswers = clearCompareAnswers;
window.setCompareSlotThinking = setCompareSlotThinking;
window.setCompareSlotContext = setCompareSlotContext;
window.cmpToggleUseGroup = cmpToggleUseGroup;
window.toggleCmpMenu = toggleCmpMenu;
window.closeCmpMenus = closeCmpMenus;
window.cmpGroupItemClick = cmpGroupItemClick;
window.cmpToggleGroup = cmpToggleGroup;
window.cmpClearGroup = cmpClearGroup;
window.cmpAgentItemClick = cmpAgentItemClick;
window.cmpToggleAgent = cmpToggleAgent;
window.cmpToggleMcpTool = cmpToggleMcpTool;
window.cmpSelectAllAgents = cmpSelectAllAgents;
window.cmpSetOpt = cmpSetOpt;
window.handleCompareInputKey = handleCompareInputKey;
window.stopCompareGeneration = stopCompareGeneration;
window.submitCompareQuestion = submitCompareQuestion;

document.addEventListener('keydown', (event) => {
  const input = document.getElementById('compareInput');
  if (event.key === 'Enter' && document.activeElement === input && !event.shiftKey) {
    event.preventDefault();
    submitCompareQuestion();
  }
});
