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
  const live = (window.openrouterModelsList || []).filter(model => model && model.id && model.id !== 'local-almojtahed-8b' && (typeof modelOutputKind !== 'function' || modelOutputKind(model) === 'text'));
  const base = live.length ? live : (window.SUGGESTED_MODELS || [
    { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash' },
    { id: 'google/gemini-3.8-flash', name: 'Gemini 3.8 Flash' },
    { id: 'google/gemini-4-argon', name: 'Gemini 4 Argon' },
    { id: '~anthropic/claude-opus-latest', name: 'Claude Opus Latest' },
    { id: '~anthropic/claude-sonnet-latest', name: 'Claude Sonnet Latest' },
    { id: '~anthropic/claude-fable-latest', name: 'Claude Fable Latest' },
    { id: '~openai/gpt-luna-latest', name: 'GPT Luna Latest' },
    { id: '~openai/gpt-sol-latest', name: 'GPT Sol Latest' },
    { id: 'openai/gpt-4o', name: 'GPT-4o' }
  ]);
  return typeof modelsWithSuggestedFirst === 'function' ? modelsWithSuggestedFirst(base, true) : base;
}

function compareModelName(modelId) {
  const found = compareModelCatalog().find(model => model.id === modelId);
  return found ? (found.name || found.id) : (modelId || 'اختر نموذجاً');
}

function initCompareTab() {
  if (!compareSlots.length) {
    const saved = localStorage.getItem('almojtahed_active_chat_model');
    const catalog = compareModelCatalog();
    const savedModel = catalog.find(model => model.id === saved);
    const savedIsImage = savedModel && /image|vision/i.test(`${savedModel.id} ${savedModel.name || ''}`);
    const preferred = catalog.find(model => /gemini-2\.5-flash/.test(model.id) && !/image/i.test(model.id));
    const first = (savedModel && !savedIsImage) ? savedModel.id : (preferred || catalog[0]).id;
    compareSlots = [{ id: first, query: '', open: false }];
  }
  if (typeof loadOpenRouterModelsList === 'function' && !(window.openrouterModelsList || []).length) {
    loadOpenRouterModelsList();
  }
  renderCompareTab();
  renderCompareAgents();
}

function refreshCompareModelLists() {
  if (!document.getElementById('paneCompare')?.classList.contains('active')) return;
  renderCompareTab();
}

function addCompareSlot() {
  if (compareSlots.length >= 2) return;
  const used = new Set(compareSlots.map(slot => slot.id));
  const next = compareModelCatalog().find(model => !used.has(model.id)) || compareModelCatalog()[0];
  compareSlots.push({ id: next.id, query: '', open: false });
  renderCompareTab();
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
  // تحديث منتقي المجموعات لحظة الإرسال من الفهرس الحالي، حتى لا تحكم لقطة
  // قديمة رُسمت قبل وصول المجموعات إلى الواجهة فتتعطل المجموعة صامتة.
  renderCompareAgents();
  const agentPayload = buildCompareAgentPayload();
  compareTurns.push({ role: 'user', content: fullQuestion, display: displayQuestion });
  const answerTurn = { role: 'assistant', answers: {}, searching: !!agentPayload };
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

  let sharedSystem = '';
  if (agentPayload) {
    const prep = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        model: compareSlots[0].id,
        provider: 'openrouter',
        api_key: savedKeys.openrouter || '',
        messages: historyForCompareModel(compareSlots[0].id),
        use_hybrid: true,
        context_only: true,
        context_tokens: (typeof currentContextTokens === 'function') ? currentContextTokens() : parseInt(document.getElementById('compareContextSelect')?.value || '1048576', 10),
        research_anchors: compareResearchOption('anchors'),
        print_format: compareResearchOption('print'),
        plan_indexes: compareResearchOption('plan'),
        tools_manager: compareResearchOption('tools'),
        agent_group: agentPayload,
        agent_dispatch_mode: window.chatAgentDispatchMode || 'parallel'
      })
    });
    const prepData = await prep.json().catch(() => ({}));
    if (generation !== compareGeneration) return;
    if (!prep.ok || !prepData.system) {
      const message = prepData.detail || 'تعذر بحث الوكلاء في الشاملة';
      compareSlots.forEach(slot => {
        answerTurn.answers[slot.id] = { error: message };
        compareTimers[slot.id] = {
          startedAt: compareTimers[slot.id]?.startedAt || Date.now(),
          elapsedMs: Date.now() - (compareTimers[slot.id]?.startedAt || Date.now()),
          running: false
        };
      });
      renderCompareTab();
      compareBusy = false;
      if (button) button.disabled = false;
      if (stopButton) stopButton.disabled = true;
      return;
    }
    sharedSystem = prepData.system;
    compareSlots.forEach(slot => {
      answerTurn.answers[slot.id] = { reply: '', streaming: true };
    });
    answerTurn.searching = false;
    renderCompareTab();
  }

  await Promise.all(compareSlots.map(async slot => {
    const messages = historyForCompareModel(slot.id);
    const finish = (elapsedMs) => {
      compareTimers[slot.id] = {
        startedAt: compareTimers[slot.id]?.startedAt || Date.now(),
        elapsedMs,
        running: false
      };
      refreshCompareTimers();
    };
    try {
      const response = await fetch('/api/compare/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          api_key: savedKeys.openrouter || '',
          model: slot.id,
          messages,
          system: sharedSystem || undefined,
          thinking_level: (typeof currentThinkingLevel !== 'undefined' ? currentThinkingLevel : 'medium')
        })
      });
      if (!response.ok || !response.body) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || 'تعذر الاتصال بالنموذج');
      }
      answerTurn.answers[slot.id] = { reply: '', streaming: true };
      paintCompareColumn(slot.id, false);
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let reply = '';
      let reasoning = '';
      let paintQueued = false;
      const queuePaint = () => {
        if (paintQueued) return;
        paintQueued = true;
        requestAnimationFrame(() => {
          paintQueued = false;
          if (generation !== compareGeneration) return;
          answerTurn.answers[slot.id] = { reply, streaming: true };
          paintCompareColumn(slot.id, false);
        });
      };
      while (true) {
        const step = await reader.read();
        if (step.done || generation !== compareGeneration) break;
        buffer += decoder.decode(step.value, { stream: true });
        const pieces = buffer.split('\n\n');
        buffer = pieces.pop() || '';
        for (const piece of pieces) {
          const line = piece.split('\n').map(item => item.trim()).find(item => item.startsWith('data:'));
          if (!line) continue;
          let payload = null;
          try { payload = JSON.parse(line.slice(5).trim()); } catch (e) { continue; }
          if (payload.error) throw new Error(payload.error);
          if (payload.kind === 'reasoning') reasoning += payload.delta || '';
          if (payload.kind === 'content' && payload.delta) {
            reply += payload.delta;
            queuePaint();
          }
        }
      }
      if (generation !== compareGeneration) return;
      // لا يُعرض تفكير النموذج الداخلي جوابًا: إن استهلكت رموز التفكير
      // المخصص ولم يخرج جواب نهائي، فالتنبيه العربي الصريح أولى من نص
      // إنجليزي خام يبدو جوابًا أجنبيًا عن السؤال.
      answerTurn.answers[slot.id] = { reply: reply || '⚠️ استهلك النموذج مخصص التفكير ولم يُخرج جوابًا نهائيًا. أعد الإرسال أو اختر نموذجًا آخر.' };
      finish(Date.now() - (compareTimers[slot.id]?.startedAt || Date.now()));
      paintCompareColumn(slot.id, true);
    } catch (error) {
      if (generation !== compareGeneration) return;
      answerTurn.answers[slot.id] = { error: error.message || 'تعذر الجواب' };
      finish(Date.now() - (compareTimers[slot.id]?.startedAt || Date.now()));
      paintCompareColumn(slot.id, true);
    }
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

// ===== حالة اختيار مجموعات المقارنة ووكلائها: مستقلة تمامًا عن المحادثة =====
// القوائم مستنسخة من المحادثة شكلًا وسلوكًا (مجموعة واحدة فقط، وكلاء لكل
// مجموعة، فروع MCP، خيارات البحث الأربعة)، لكن كل اختيار هنا يُحفظ بمفاتيح
// مقارنة خاصة فلا يمسّ اختيار المحادثة ولا يتأثر به.
function readCompareSelectedGroupIds(groups) {
  const valid = new Set((groups || []).map(g => g.id));
  const raw = localStorage.getItem('almojtahed_compare_selected_group_ids');
  if (raw !== null) {
    try {
      const ids = JSON.parse(raw);
      if (Array.isArray(ids)) {
        const kept = ids.filter(id => valid.has(id));
        if (kept.length) return kept.slice(0, 1);
      }
    } catch (e) {}
  }
  const one = localStorage.getItem('almojtahed_compare_selected_group_id');
  if (one && valid.has(one)) return [one];
  if (!groups || !groups.length) return [];
  const def = groups.find(g => g && g.is_default) || groups[0];
  return def ? [def.id] : [];
}

function updateCompareSourceLabels() {
  const groups = compareAgentGroups();
  const ids = readCompareSelectedGroupIds(groups);
  const label = document.getElementById('compareGroupBtnLabel');
  if (label) {
    if (!groups.length) label.textContent = 'لا توجد مجموعات';
    else if (!ids.length) label.textContent = 'لم تُحدد أي مجموعة';
    else label.textContent = groups.find(group => group.id === ids[0])?.name || 'مجموعة';
  }
  const badge = document.getElementById('compareGroupCountBadge');
  if (badge) badge.textContent = ids.length
    ? `تم تحديد مجموعة واحدة من أصل ${groups.length} (اختيار واحد فقط)`
    : 'لم تُحدد أي مجموعة';
}

function writeCompareSelectedGroupIds(ids) {
  const groups = compareAgentGroups();
  const valid = new Set(groups.map(g => g.id));
  ids = (Array.isArray(ids) ? ids : []).filter(id => valid.has(id)).slice(0, 1);
  localStorage.setItem('almojtahed_compare_selected_group_ids', JSON.stringify(ids));
  localStorage.setItem('almojtahed_compare_selected_group_id', ids[0] || '');
  const select = document.getElementById('compareAgentGroupSelect');
  if (select) {
    select.innerHTML = groups.map(g => `<option value="${escapeHtml(g.id)}" ${g.id === ids[0] ? 'selected' : ''}>${escapeHtml(g.name)}</option>`).join('')
      || '<option value="">لا توجد مجموعات</option>';
    select.value = ids[0] || '';
  }
  updateCompareSourceLabels();
  const items = document.getElementById('compareGroupChecklistItems');
  if (items) {
    items.querySelectorAll('input[data-group-id]').forEach(cb => {
      const on = ids.includes(cb.getAttribute('data-group-id'));
      cb.checked = on;
      const row = cb.closest('.chat-checklist-item');
      if (row) row.classList.toggle('is-selected', on);
    });
  }
  return ids;
}

function compareAgentsChosenInGroup(group) {
  const agents = (Array.isArray(group?.agents) ? group.agents : []).filter(agent => agent.kind !== 'mcp');
  const raw = localStorage.getItem('almojtahed_compare_selected_agents_' + group.id);
  if (raw === null) return agents.slice();
  let selectedIds = [];
  try { selectedIds = JSON.parse(raw); } catch (e) { return agents.slice(); }
  if (!Array.isArray(selectedIds)) return agents.slice();
  return agents.filter(a => selectedIds.includes(a.id));
}

function toolsChosenInCompareMcp(mcp) {
  const tools = Array.isArray(mcp?.tools) ? mcp.tools : [];
  const raw = localStorage.getItem('almojtahed_compare_selected_mcp_tools_' + mcp.id);
  if (raw === null) return tools.slice();
  let names = [];
  try { names = JSON.parse(raw); } catch (e) { return tools.slice(); }
  if (!Array.isArray(names)) return tools.slice();
  return tools.filter(tool => names.includes(tool.name));
}

// خيارات بحث المقارنة الأربعة: مفاتيح مستقلة عن خيارات المحادثة.
const COMPARE_RESEARCH_OPTION_KEYS = {
  anchors: 'almojtahed_compare_research_anchors',
  print: 'almojtahed_compare_research_print',
  plan: 'almojtahed_compare_research_plan',
  tools: 'almojtahed_compare_research_tools',
};
const COMPARE_RESEARCH_OPTION_BOXES = {
  anchors: 'compareAnchorsCheckbox',
  print: 'comparePrintFormatCheckbox',
  plan: 'comparePlanIndexesCheckbox',
  tools: 'compareToolsManagerCheckbox',
};

function compareResearchOption(name) {
  const key = COMPARE_RESEARCH_OPTION_KEYS[name];
  if (!key) return true;
  const raw = localStorage.getItem(key);
  return raw === null ? true : raw === '1';
}

function setCompareResearchOption(name, checked) {
  const key = COMPARE_RESEARCH_OPTION_KEYS[name];
  if (!key) return;
  localStorage.setItem(key, checked ? '1' : '0');
  syncCompareResearchOptions();
}
window.setCompareResearchOption = setCompareResearchOption;

function syncCompareResearchOptions() {
  Object.keys(COMPARE_RESEARCH_OPTION_BOXES).forEach((name) => {
    const box = document.getElementById(COMPARE_RESEARCH_OPTION_BOXES[name]);
    if (box) box.checked = compareResearchOption(name);
  });
}
window.syncCompareResearchOptions = syncCompareResearchOptions;

function compareChosenGroups() {
  const groups = compareAgentGroups();
  const ids = readCompareSelectedGroupIds(groups);
  const chosen = groups.filter(g => ids.includes(g.id));
  return chosen.length ? chosen : groups.slice(0, 1);
}

function compareMergedAgents() {
  const out = [];
  const seen = new Set();
  compareChosenGroups().forEach(group => {
    compareAgentsChosenInGroup(group).forEach(agent => {
      if (!agent || seen.has(agent.id)) return;
      seen.add(agent.id);
      out.push(agent);
    });
  });
  return out;
}

// وكلاء حمولة المقارنة الفعلية: المختارون من الباحثين، ومعهم وكيل MCP نفسه
// متى بقي له فرع مختار — فمجموعات كمجموعة «خزانة» وكيلها الوحيد من نوع MCP،
// وكان يُرسَل باحثًا فيعمل؛ تصفيته على طريقة المحادثة أفرغت الحمولة فلم يجرِ
// أي بحث وعادت النماذج تجيب من عندها.
function comparePayloadAgents() {
  const out = [];
  const seen = new Set();
  compareChosenGroups().forEach(group => {
    compareAgentsChosenInGroup(group).forEach(agent => {
      if (!agent || seen.has(agent.id)) return;
      seen.add(agent.id);
      out.push(agent);
    });
    (group.agents || []).filter(a => a && a.kind === 'mcp' && a.enabled !== false).forEach(agent => {
      if (seen.has(agent.id)) return;
      if (!toolsChosenInCompareMcp(agent).length) return;
      seen.add(agent.id);
      out.push(agent);
    });
  });
  return out;
}

function renderCompareAgents() {
  const checkbox = document.getElementById('compareUseAgentGroupCheckbox');
  const picker = document.getElementById('compareAgentGroupPicker');
  const items = document.getElementById('compareGroupChecklistItems');
  const label = document.getElementById('compareGroupBtnLabel');
  const groupBtn = document.getElementById('compareGroupDropdownBtn');
  const wrap = document.getElementById('compareGroupSelectWrap');
  if (!items || compareAgentsRendering) return;
  compareAgentsRendering = true;
  const groups = compareAgentGroups();
  if (!groups.length) {
    if (checkbox) checkbox.checked = false;
    if (picker) picker.classList.remove('active');
    if (wrap) wrap.dataset.empty = '1';
    if (groupBtn) groupBtn.disabled = true;
    if (label) label.textContent = 'لا توجد مجموعات';
    items.innerHTML = '';
    renderCompareSubAgents();
    compareAgentsRendering = false;
    return;
  }
  if (wrap) wrap.dataset.empty = '0';
  if (groupBtn) groupBtn.disabled = false;
  const savedEnabled = localStorage.getItem('almojtahed_compare_use_agent_group');
  const isEnabled = savedEnabled === null ? true : (savedEnabled === 'true');
  const ids = writeCompareSelectedGroupIds(readCompareSelectedGroupIds(groups));
  items.innerHTML = groups.map(g => {
    const on = ids.includes(g.id);
    const agentCount = g.agents ? g.agents.length : 0;
    return `
      <div class="chat-checklist-item ${on ? 'is-selected' : ''}" onclick="handleCompareGroupCheckItemClick(event, '${escapeHtml(g.id)}')">
        <input type="checkbox" class="chat-agent-item-checkbox" data-group-id="${escapeHtml(g.id)}" ${on ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleSingleCompareGroup('${escapeHtml(g.id)}', this.checked)">
        <div class="chat-agent-item-info">
          <div class="chat-agent-item-name">
            <span>${escapeHtml(g.name)}</span>
            <span class="chat-agent-scope-badge">${agentCount} وكلاء</span>
          </div>
          <div class="chat-agent-item-desc" title="${escapeHtml(g.desc || '')}">${escapeHtml(g.desc || 'مجموعة وكلاء مساعدين')}</div>
        </div>
      </div>`;
  }).join('');
  if (checkbox) checkbox.checked = isEnabled && ids.length > 0;
  if (picker) picker.classList.toggle('active', !!(checkbox && checkbox.checked));
  renderCompareSubAgents();
  updateCompareDispatchModeUI();
  compareAgentsRendering = false;
}

function handleCompareGroupCheckItemClick(event, groupId) {
  const items = document.getElementById('compareGroupChecklistItems');
  const cb = items?.querySelector(`input[data-group-id="${groupId}"]`);
  if (!cb) return;
  toggleSingleCompareGroup(groupId, !cb.checked);
}

function toggleSingleCompareGroup(groupId, isChecked) {
  const groups = compareAgentGroups();
  // اختيار مجموعة واحدة فقط في المقارنة أيضًا: تحديد مجموعة يلغي ما عداها
  let ids = isChecked ? [groupId] : readCompareSelectedGroupIds(groups).filter(id => id !== groupId);
  ids = writeCompareSelectedGroupIds(ids);
  const checkbox = document.getElementById('compareUseAgentGroupCheckbox');
  const picker = document.getElementById('compareAgentGroupPicker');
  if (ids.length && checkbox) {
    checkbox.checked = true;
    if (picker) picker.classList.add('active');
    localStorage.setItem('almojtahed_compare_use_agent_group', 'true');
  }
  renderCompareSubAgents();
}

// قوائم المقارنة تُفتح منقولة إلى body بوضع ثابت فوق الزر — كما في المحادثة —
// لأن بقاءها داخل .chat-input-left (overflow-x:auto) يقصّها إلى شريط الإدخال
// فلا تظهر المجموعات والوكلاء وإن امتلأت القائمة بعناصرها.
function placeCompareMenu(menu, btn) {
  if (!menu || !btn || menu.style.display === 'none') return;
  const rect = btn.getBoundingClientRect();
  const width = Math.min(420, window.innerWidth - 16);
  let left = rect.right - width;
  if (left < 8) left = 8;
  if (left + width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - width - 8);
  const spaceAbove = Math.max(160, rect.top - 12);
  menu.style.position = 'fixed';
  menu.style.left = `${Math.round(left)}px`;
  menu.style.right = 'auto';
  menu.style.top = 'auto';
  menu.style.bottom = `${Math.round(window.innerHeight - rect.top + 8)}px`;
  menu.style.width = `${Math.round(width)}px`;
  menu.style.maxHeight = `${Math.round(spaceAbove)}px`;
  menu.style.zIndex = '100050';
}

function placeCompareGroupsMenu() {
  placeCompareMenu(document.getElementById('compareGroupChecklistMenu'), document.getElementById('compareGroupDropdownBtn'));
}

function placeCompareSubAgentsMenu() {
  placeCompareMenu(document.getElementById('compareSubAgentChecklistMenu'), document.getElementById('compareSubAgentDropdownBtn'));
}

if (!window._compareMenusBound) {
  window._compareMenusBound = true;
  window.addEventListener('resize', placeCompareGroupsMenu);
  window.addEventListener('resize', placeCompareSubAgentsMenu);
  document.addEventListener('scroll', placeCompareGroupsMenu, true);
  document.addEventListener('scroll', placeCompareSubAgentsMenu, true);
}

function toggleCompareGroupsDropdown(event) {
  if (event) { event.preventDefault(); event.stopPropagation(); }
  const menu = document.getElementById('compareGroupChecklistMenu');
  const btn = document.getElementById('compareGroupDropdownBtn');
  if (!menu) return;
  if (menu.style.display !== 'none') { closeCompareGroupsDropdown(); return; }
  closeCompareSubAgentsDropdown();
  if (menu.parentElement !== document.body) document.body.appendChild(menu);
  menu.style.display = 'flex';
  menu.classList.add('is-portaled');
  placeCompareGroupsMenu();
}

function closeCompareGroupsDropdown() {
  const menu = document.getElementById('compareGroupChecklistMenu');
  const wrap = document.getElementById('compareGroupSelectWrap');
  if (menu) {
    menu.style.display = 'none';
    menu.classList.remove('is-portaled');
    if (wrap && menu.parentElement !== wrap) wrap.appendChild(menu);
  }
}

function selectAllCompareGroups(selectAll) {
  const groups = compareAgentGroups();
  // مجموعة واحدة فقط: «إلغاء التحديد» يفرّغ الاختيار، والتحديد يقع على الافتراضية
  const def = groups.find(g => g && g.is_default) || groups[0];
  const ids = writeCompareSelectedGroupIds(selectAll ? (def ? [def.id] : []) : []);
  const checkbox = document.getElementById('compareUseAgentGroupCheckbox');
  const picker = document.getElementById('compareAgentGroupPicker');
  if (checkbox) {
    checkbox.checked = ids.length > 0;
    if (picker) picker.classList.toggle('active', checkbox.checked);
    if (checkbox.checked) localStorage.setItem('almojtahed_compare_use_agent_group', 'true');
  }
  renderCompareAgents();
}

function renderCompareSubAgents() {
  const wrap = document.getElementById('compareSubAgentSelectWrap');
  const itemsContainer = document.getElementById('compareSubAgentChecklistItems');
  const subSelect = document.getElementById('compareSubAgentSelect');
  if (!wrap || !itemsContainer) return;
  syncCompareResearchOptions();

  const groups = compareAgentGroups();
  const ids = readCompareSelectedGroupIds(groups);
  const chosen = groups.filter(g => ids.includes(g.id) && g.agents && g.agents.length);
  const mcpChosen = [];
  chosen.forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp' && agent.enabled !== false && (agent.tools || []).length)
      .forEach(agent => mcpChosen.push(agent));
  });
  if (!chosen.length && !mcpChosen.length) {
    wrap.style.display = 'none';
    if (subSelect) subSelect.innerHTML = '<option value="">لا يوجد وكلاء</option>';
    return;
  }

  wrap.style.display = 'inline-flex';
  let itemsHtml = '';
  chosen.forEach(group => {
    const selectedIds = compareAgentsChosenInGroup(group).map(a => a.id);
    if (chosen.length > 1 || mcpChosen.length) {
      itemsHtml += `<div class="chat-checklist-group-label">${escapeHtml(group.name)}</div>`;
    }
    group.agents.forEach(a => {
      if (a.kind === 'mcp') return;
      const isChecked = selectedIds.includes(a.id);
      const scopeCount = (a.booksScope && a.booksScope.length) ? a.booksScope.length : ((a.books && a.books.length) ? a.books.length : 0);
      const scopeText = scopeCount > 0 ? `${scopeCount} كتب` : 'شامل التراث';
      itemsHtml += `
        <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}" onclick="handleCompareSubAgentCheckItemClick(event, '${escapeHtml(a.id)}', '${escapeHtml(group.id)}')">
          <input type="checkbox" class="chat-agent-item-checkbox" data-agent-id="${escapeHtml(a.id)}" data-group-id="${escapeHtml(group.id)}" ${isChecked ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleSingleCompareSubAgent('${escapeHtml(a.id)}', this.checked, '${escapeHtml(group.id)}')">
          <div class="chat-agent-item-info">
            <div class="chat-agent-item-name">
              <span>${escapeHtml(a.name)}</span>
              <span class="chat-agent-scope-badge">${escapeHtml(scopeText)}</span>
            </div>
            <div class="chat-agent-item-desc" title="${escapeHtml(a.desc || '')}">${escapeHtml(a.desc || 'وكيل مساعد متخصص')}</div>
          </div>
          <button type="button" class="btn-secondary-action" style="font-size: 11px; padding: 4px 10px; white-space: nowrap;" onclick="event.stopPropagation(); editAgentFromChat('${escapeHtml(group.id)}', '${escapeHtml(a.id)}')" title="تعديل بطاقة هذا الوكيل في نافذة الوكلاء الأساسية: النموذج والتفكير والشواهد والكتب والتوجيه والقيادة">تعديل</button>
        </div>`;
    });
  });
  mcpChosen.forEach(mcp => {
    const selectedNames = toolsChosenInCompareMcp(mcp).map(tool => tool.name);
    itemsHtml += `<div class="chat-checklist-group-label">${escapeHtml(mcp.name)}</div>`;
    (mcp.tools || []).forEach(tool => {
      const isChecked = selectedNames.includes(tool.name);
      itemsHtml += `
        <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}">
          <input type="checkbox" class="chat-agent-item-checkbox" data-mcp-id="${escapeHtml(mcp.id)}" data-tool-name="${escapeHtml(tool.name)}" ${isChecked ? 'checked' : ''} onchange="toggleCompareMcpTool(this)">
          <div class="chat-agent-item-info">
            <div class="chat-agent-item-name"><span>${escapeHtml(tool.name)}</span></div>
            <div class="chat-agent-item-desc" title="${escapeHtml(tool.description || '')}">${escapeHtml(tool.description || 'فرع من خادم MCP')}</div>
          </div>
        </div>`;
    });
  });
  itemsContainer.innerHTML = itemsHtml;
  updateCompareCombinedUI(chosen);
}

function updateCompareCombinedUI(chosen) {
  const groups = chosen || compareChosenGroups();
  let total = 0;
  let count = 0;
  groups.forEach(group => {
    total += (group.agents || []).filter(a => a.kind !== 'mcp').length;
    count += compareAgentsChosenInGroup(group).length;
  });
  const mcpChosen = [];
  groups.forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp' && agent.enabled !== false).forEach(agent => mcpChosen.push(agent));
  });
  let toolTotal = 0;
  let toolCount = 0;
  mcpChosen.forEach(mcp => {
    toolTotal += (mcp.tools || []).length;
    toolCount += toolsChosenInCompareMcp(mcp).length;
  });
  const btnLabel = document.getElementById('compareSubAgentBtnLabel');
  const countBadge = document.getElementById('compareChecklistCountBadge');
  const subSelect = document.getElementById('compareSubAgentSelect');
  const parts = [];
  if (total) {
    if (count === 0) parts.push('لم يُحدد وكيل');
    else if (count === total) parts.push(groups.length > 1 ? `كل الوكلاء (${total})` : `كل وكلاء المجموعة (${total})`);
    else parts.push(`${count} وكلاء من ${total}`);
  }
  if (toolTotal) {
    if (toolCount === toolTotal) parts.push(`كل فروع MCP (${toolTotal})`);
    else parts.push(`${toolCount} فروع MCP من ${toolTotal}`);
  }
  const labelText = parts.length ? parts.join(' + ') : 'لا توجد فروع';
  if (btnLabel) btnLabel.textContent = labelText;
  if (countBadge) countBadge.textContent = `تم تحديد ${count} وكلاء و ${toolCount} فروع`;
  if (subSelect) {
    subSelect.innerHTML = `<option value="all" selected>${escapeHtml(labelText)}</option>`;
    subSelect.value = 'all';
  }
}

function handleCompareSubAgentCheckItemClick(event, agentId, groupId) {
  const itemsContainer = document.getElementById('compareSubAgentChecklistItems');
  if (!itemsContainer) return;
  const cb = groupId
    ? itemsContainer.querySelector(`input[data-agent-id="${agentId}"][data-group-id="${groupId}"]`)
    : itemsContainer.querySelector(`input[data-agent-id="${agentId}"]`);
  if (!cb) return;
  toggleSingleCompareSubAgent(agentId, !cb.checked, groupId || cb.getAttribute('data-group-id'));
}

function toggleSingleCompareSubAgent(agentId, isChecked, groupId) {
  if (!groupId) return;
  const currentGroup = compareAgentGroups().find(g => g.id === groupId);
  if (!currentGroup) return;
  let selectedIds = [];
  const rawSel = localStorage.getItem('almojtahed_compare_selected_agents_' + groupId);
  if (rawSel === null) {
    selectedIds = (currentGroup.agents || []).filter(a => a.kind !== 'mcp').map(a => a.id);
  } else {
    try { selectedIds = JSON.parse(rawSel); } catch (e) { selectedIds = []; }
    if (!Array.isArray(selectedIds)) selectedIds = [];
  }
  if (isChecked) {
    if (!selectedIds.includes(agentId)) selectedIds.push(agentId);
  } else {
    selectedIds = selectedIds.filter(id => id !== agentId);
  }
  localStorage.setItem('almojtahed_compare_selected_agents_' + groupId, JSON.stringify(selectedIds));
  const itemsContainer = document.getElementById('compareSubAgentChecklistItems');
  if (itemsContainer) {
    const cb = itemsContainer.querySelector(`input[data-agent-id="${agentId}"][data-group-id="${groupId}"]`)
      || itemsContainer.querySelector(`input[data-agent-id="${agentId}"]`);
    if (cb) {
      cb.checked = isChecked;
      const row = cb.closest('.chat-checklist-item');
      if (row) row.classList.toggle('is-selected', isChecked);
    }
  }
  updateCompareCombinedUI();
}

function toggleCompareMcpTool(el) {
  const mcpId = el.getAttribute('data-mcp-id');
  const toolName = el.getAttribute('data-tool-name');
  let mcp = null;
  compareAgentGroups().forEach(group => {
    (group.agents || []).forEach(agent => { if (agent.id === mcpId) mcp = agent; });
  });
  if (!mcp) return;
  let names = toolsChosenInCompareMcp(mcp).map(tool => tool.name);
  if (el.checked) {
    if (!names.includes(toolName)) names.push(toolName);
  } else {
    names = names.filter(name => name !== toolName);
  }
  localStorage.setItem('almojtahed_compare_selected_mcp_tools_' + mcpId, JSON.stringify(names));
  el.closest('.chat-checklist-item')?.classList.toggle('is-selected', el.checked);
  updateCompareCombinedUI();
}

function selectAllCompareSubAgents(selectAll) {
  const groups = compareAgentGroups();
  const ids = readCompareSelectedGroupIds(groups);
  const chosen = groups.filter(g => ids.includes(g.id));
  chosen.forEach(group => {
    const selectedIds = selectAll ? (group.agents || []).filter(a => a.kind !== 'mcp').map(a => a.id) : [];
    localStorage.setItem('almojtahed_compare_selected_agents_' + group.id, JSON.stringify(selectedIds));
    (group.agents || []).filter(agent => agent.kind === 'mcp').forEach(agent => {
      const names = selectAll ? (agent.tools || []).map(tool => tool.name) : [];
      localStorage.setItem('almojtahed_compare_selected_mcp_tools_' + agent.id, JSON.stringify(names));
    });
  });
  const itemsContainer = document.getElementById('compareSubAgentChecklistItems');
  if (itemsContainer) {
    itemsContainer.querySelectorAll('.chat-agent-item-checkbox').forEach(cb => {
      cb.checked = selectAll;
      const row = cb.closest('.chat-checklist-item');
      if (row) row.classList.toggle('is-selected', selectAll);
    });
  }
  updateCompareCombinedUI(chosen);
}

function handleCompareAgentToggle() {
  const checkbox = document.getElementById('compareUseAgentGroupCheckbox');
  const picker = document.getElementById('compareAgentGroupPicker');
  const isChecked = !!checkbox?.checked;
  if (isChecked && !readCompareSelectedGroupIds(compareAgentGroups()).length) {
    checkbox.checked = false;
    if (picker) picker.classList.remove('active');
    const empty = document.getElementById('compareGroupSelectWrap')?.dataset.empty === '1';
    if (typeof showToast === 'function') {
      showToast(empty ? 'لا توجد مجموعات وكلاء' : 'حدد مجموعة أولًا من قائمة المجموعات', 2500);
    }
    return;
  }
  localStorage.setItem('almojtahed_compare_use_agent_group', isChecked ? 'true' : 'false');
  if (picker) picker.classList.toggle('active', isChecked);
  renderCompareAgents();
}

function handleCompareAgentGroupChange() {
  renderCompareAgents();
}

function toggleCompareSubAgentsDropdown(event) {
  event.preventDefault();
  event.stopPropagation();
  const menu = document.getElementById('compareSubAgentChecklistMenu');
  const btn = document.getElementById('compareSubAgentDropdownBtn');
  if (!menu) return;
  if (menu.style.display !== 'none') { closeCompareSubAgentsDropdown(); return; }
  closeCompareGroupsDropdown();
  if (menu.parentElement !== document.body) document.body.appendChild(menu);
  menu.style.display = 'flex';
  menu.classList.add('is-portaled');
  placeCompareSubAgentsMenu();
}

function closeCompareSubAgentsDropdown() {
  const menu = document.getElementById('compareSubAgentChecklistMenu');
  const wrap = document.getElementById('compareSubAgentSelectWrap');
  if (menu) {
    menu.style.display = 'none';
    menu.classList.remove('is-portaled');
    if (wrap && menu.parentElement !== wrap) wrap.appendChild(menu);
  }
}

function toggleCompareDispatchMode() {
  if (typeof window.toggleChatDispatchMode === 'function') window.toggleChatDispatchMode();
  updateCompareDispatchModeUI();
}

function updateCompareDispatchModeUI() {
  const icon = document.getElementById('compareDispatchModeIcon');
  const text = document.getElementById('compareDispatchModeText');
  const direct = (window.chatAgentDispatchMode || localStorage.getItem('almojtahed_chat_dispatch_mode')) === 'direct';
  if (icon) icon.textContent = direct ? '🎯' : '⚡';
  if (text) text.textContent = direct ? 'موحد مباشر' : 'توزيع متوازي';
}

function buildCompareAgentPayload() {
  // قرار التفعيل من مفتاح المقارنة المحفوظ لا من حالة خانة قديمة في الواجهة:
  // تعطيل صريح من الباحث وحده يوقف المجموعة.
  if (localStorage.getItem('almojtahed_compare_use_agent_group') === 'false') return null;
  const groups = compareChosenGroups();
  if (!groups.length) return null;
  const agents = comparePayloadAgents();
  if (!agents.length) return null;
  const books = [];
  agents.forEach(agent => {
    const list = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
    list.forEach(book => {
      const name = String(book || '').trim();
      if (name && !books.includes(name)) books.push(name);
    });
  });
  const first = agents[0];
  const many = agents.length > 1;
  const groupNames = groups.map(g => g.name).join(' + ');
  return {
    id: groups.map(g => g.id).join(','),
    name: groupNames,
    desc: groups.map(g => g.desc || '').filter(Boolean).join(' | '),
    active_agent: {
      id: first.id,
      name: many ? `فريق الوكلاء المختارين (${agents.length})` : first.name,
      desc: many ? agents.map(agent => `[${agent.name}]: ${agent.desc || ''}`).join(' | ') : (first.desc || ''),
      model: first.model || 'google/gemini-2.5-flash',
      thinking: 'low',
      max_tokens: 8192,
      system_prompt: many ? agents.map(agent => `### اختصاص وتوجيه الوكيل المساعد «${agent.name}»:\n${agent.systemPrompt || agent.desc || ''}`).join('\n\n') : (first.systemPrompt || ''),
      books,
      death_max: first.death_max != null ? Number(first.death_max) : null,
      pool_size: parseInt(first.poolSize) || 250,
      top_k: parseInt(first.topK || first.top_k || first.topRerank) || 40,
      temp: first.temp !== undefined ? first.temp : 0.2
    },
    agents: agents.map(agent => {
      const list = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
      return {
        id: agent.id,
        name: agent.name,
        desc: agent.desc || '',
        system_prompt: agent.systemPrompt || '',
        model: agent.model || 'google/gemini-2.5-flash',
        // تجهيز المقارنة جمعُ شواهد لا صياغة نهائية: تفكير منخفض وسقف
        // إخراج محمي، فلا يلتهم عامل واحد دقائق في تقرير مطوّل (362 ثانية
        // لوكيل وحيد بسقف 65536) قبل أن يبدأ النموذجان المقارَنان.
        thinking: 'low',
        max_tokens: 8192,
        books: list,
        death_max: agent.death_max != null ? Number(agent.death_max) : null,
        pool_size: parseInt(agent.poolSize) || 250,
        top_k: parseInt(agent.topK || agent.top_k || agent.topRerank) || 40,
        temp: agent.temp !== undefined ? agent.temp : 0.2,
        scope_summary: list.length ? `${list.length} كتاب محدد` : 'شامل المخزن التراثي'
      };
    })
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
  if (!event.target.closest('#compareSubAgentSelectWrap, #compareSubAgentChecklistMenu')) closeCompareSubAgentsDropdown();
  if (!event.target.closest('#compareGroupSelectWrap, #compareGroupChecklistMenu')) closeCompareGroupsDropdown();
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
window.handleCompareAgentToggle = handleCompareAgentToggle;
window.handleCompareAgentGroupChange = handleCompareAgentGroupChange;
window.selectAllCompareSubAgents = selectAllCompareSubAgents;
window.toggleCompareSubAgentsDropdown = toggleCompareSubAgentsDropdown;
window.closeCompareSubAgentsDropdown = closeCompareSubAgentsDropdown;
window.toggleCompareDispatchMode = toggleCompareDispatchMode;
window.renderCompareAgents = renderCompareAgents;
window.toggleCompareGroupsDropdown = toggleCompareGroupsDropdown;
window.closeCompareGroupsDropdown = closeCompareGroupsDropdown;
window.handleCompareGroupCheckItemClick = handleCompareGroupCheckItemClick;
window.toggleSingleCompareGroup = toggleSingleCompareGroup;
window.handleCompareSubAgentCheckItemClick = handleCompareSubAgentCheckItemClick;
window.toggleSingleCompareSubAgent = toggleSingleCompareSubAgent;
window.toggleCompareMcpTool = toggleCompareMcpTool;
window.selectAllCompareGroups = selectAllCompareGroups;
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
