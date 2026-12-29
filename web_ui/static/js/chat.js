// =============================================================================
// منظومة المغني - واجهة الشات الذكي (chat.js)
// إدارة المحادثات، عمق التفكير، رفع المرفقات، والتواصل مع النماذج
// =============================================================================

const CHAT_STORAGE_KEY = 'almojtahed_chat_sessions';

let chatSessions = [];
let activeSessionId = null;

// =============================================================================
// سيناريوهات البحوث — الأول: البحث الحر (الافتراضي): دردشة عامة من ذاكرة
// النموذج بلا كتب ولا استرجاع ولا توجيه خفي، وتُخفى فيه ضوابط البحث التراثي
// =============================================================================
const CHAT_SCENARIOS = ['free', 'custom', 'expanded'];
// سيناريو كل محادثة على حدة: الجديدة حرة افتراضيًا، والباك سلاش يرفع سيناريو محادثته
let chatScenario = 'free';
try { localStorage.removeItem('almujtahed_chat_scenario_v1'); } catch (e) {}

function syncChatScenarioFromSession(session) {
  chatScenario = session && CHAT_SCENARIOS.includes(session.scenario) ? session.scenario : 'free';
  applyChatScenarioUI();
}

function isFreeChatScenario() { return chatScenario === 'free'; }

const CHAT_SCENARIO_TOASTS = {
  free: '💬 سيناريو البحث الحر: محادثة عامة من ذاكرة النموذج، بلا كتب ولا استرجاع ولا توجيه خفي',
  custom: '🔎 سيناريو البحث المخصص: حدّد نموذجك وكتبك وحدودك الزمانية والموضوعية وطول بحثك',
  expanded: '🌐 سيناريو البحث الموسع: السيناريو المعهود الكامل — المجموعات وكل ضوابط البحث ظاهرة'
};

function setChatScenario(value) {
  chatScenario = CHAT_SCENARIOS.includes(value) ? value : 'free';
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (session) {
    session.scenario = chatScenario;
    saveChatSessions();
  }
  applyChatScenarioUI();
  if (typeof showToast === 'function') showToast(CHAT_SCENARIO_TOASTS[chatScenario]);
  if (chatScenario === 'custom') openCustomResearchPanel();
}

function applyChatScenarioUI() {
  const full = chatScenario === 'expanded';
  const free = chatScenario === 'free';
  const custom = chatScenario === 'custom';
  ['chatContextSelect', 'intentSelect', 'deathMaxSelect', 'witnessDdBtn'].forEach(id => {
    const el = document.getElementById(id);
    const wrap = el ? el.closest('.thinking-control') : null;
    if (wrap) wrap.style.display = 'none';
  });
  const groupsPicker = document.getElementById('chatAgentGroupPicker');
  if (groupsPicker) groupsPicker.style.display = full ? '' : 'none';
  // خيارات النموذج العلوية كلها (المزود والنموذج والتفكير والسياق ونوع البحث وسقف
  // الوفاة والشواهد) لا تظهر إلا في البحث الحر: ففي المخصص تقوم لوحة التخصيص
  // مقامها، وفي الموسع تختفي فور اختيار السيناريو نفسه — لا عند تحديد مجموعة —
  // لأن قيادته للمجموعات ومديريها وتوجيهاتهم الخفية، وتبقى قيمها الافتراضية
  // احتياطيًا صامتًا حيث لا مدير. فالشريط العلوي كله إذن للحر وحده.
  const modelBar = document.getElementById('chatModelControlsBar');
  if (modelBar) modelBar.style.display = free ? '' : 'none';
  const providerSelector = document.getElementById('chatProviderModelSelector');
  if (providerSelector) providerSelector.style.display = free ? '' : 'none';
  const modelWrap = document.getElementById('chatCustomModelWrapper');
  if (modelWrap) modelWrap.style.display = free ? '' : 'none';
  const modelLabel = document.getElementById('chatModelBarLabel');
  if (modelLabel) modelLabel.style.display = free ? '' : 'none';
  const modelSep = document.getElementById('chatModelBarSep');
  if (modelSep) modelSep.style.display = free ? '' : 'none';
  const thinkEl = document.getElementById('chatThinkingSelect');
  const thinkWrap = thinkEl ? thinkEl.closest('.thinking-control') : null;
  if (thinkWrap) thinkWrap.style.display = free ? '' : 'none';
  // تثبيت حاسم بفئات CSS على الحاوية العلوية: إخفاء فوري لا يلغيه أي تحديث لاحق
  // (تحديد مجموعة أو مزامنة نماذج أو غيرها) — في الموسع تختفي حاوية النموذج
  // سواء حدّد الباحث مجموعة أم لا، وفي الحر تعود نظيفة كما في الافتراضي
  const topControl = document.querySelector('.chat-top-control');
  if (topControl) {
    topControl.classList.toggle('scenario-free', free);
    topControl.classList.toggle('scenario-custom', custom);
    topControl.classList.toggle('scenario-expanded', full);
    // الشريط العلوي كله خيارات نموذج: يختفي بتمامه في المخصص والموسع فلا يبقى شريط فارغ
    topControl.style.display = free ? '' : 'none';
  }
  if (typeof refreshDirectorAuthorityUI === 'function') refreshDirectorAuthorityUI();
  // أيقونة بحث الويب بجانب المرفقات للبحث الحر وحده؛ المخصص مفتاحه في لوحته، والموسع عبر مشاريعه
  const webBtn = document.getElementById('chatWebSearchBtn');
  if (webBtn) webBtn.style.display = free ? '' : 'none';
}

// =============================================================================
// أداة بحث الويب (Tavily) في الحر والمخصص — قرار الباحث: مفعّلة يستدعيها
// النموذج متى لم تسعفه ذاكرته، ومعطّلة يعتذر عند العجز ويطلب تفعيلها.
// حالتها واحدة مشتركة: أيقونة الكرة في الحر وقسم «بحث في الويب» في اللوحة.
// =============================================================================
// الافتراضي: الأداة معطّلة، ولا تعمل إلا بتفعيل صريح من الباحث (مفتاح تخزين
// جديد حتى لا يرث تفعيلًا تلقائيًا سُجّل من إصدار سابق جعل الافتراضي تفعيلًا)
let chatWebSearchOn = false;
try { chatWebSearchOn = localStorage.getItem('almujtahed_web_search_v2') === '1'; } catch (e) {}

function setChatWebSearch(on, silent) {
  chatWebSearchOn = !!on;
  try { localStorage.setItem('almujtahed_web_search_v2', chatWebSearchOn ? '1' : '0'); } catch (e) {}
  const btn = document.getElementById('chatWebSearchBtn');
  if (btn) {
    btn.classList.toggle('is-off', !chatWebSearchOn);
    btn.title = chatWebSearchOn
      ? 'بحث الويب (Tavily) مفعّل: يستدعيه النموذج متى لم تسعفه ذاكرته — انقر للتعطيل'
      : 'بحث الويب (Tavily) معطّل: يجيب النموذج من ذاكرته فقط ويعتذر إن عجز — انقر للتفعيل';
  }
  const chk = document.getElementById('crWebToggle');
  if (chk) chk.checked = chatWebSearchOn;
  const sum = document.getElementById('crWebSummary');
  if (sum) sum.textContent = chatWebSearchOn ? 'مفعّل' : 'معطّل';
  if (!silent && typeof showToast === 'function') {
    showToast(chatWebSearchOn
      ? '🌐 فُعّل بحث الويب (Tavily): يستدعيه النموذج متى لم تسعفه ذاكرته'
      : '🌐 عُطّل بحث الويب: يجيب النموذج من ذاكرته فقط');
  }
}
function toggleChatWebSearch() { setChatWebSearch(!chatWebSearchOn); }
window.toggleChatWebSearch = toggleChatWebSearch;
window.setChatWebSearch = setChatWebSearch;
document.addEventListener('DOMContentLoaded', () => setChatWebSearch(chatWebSearchOn, true));

// =============================================================================
// النوع الثاني (أ): البحث المخصص — حدود الباحث: نموذج وكتب وزمان وموضوع وطول.
// يُغذَّى بها مسار البحث المعهود نفسه وتوجيهه الخفي، فلا يتغير إلا نطاق الحدود.
// =============================================================================
const CUSTOM_RESEARCH_KEY = 'almujtahed_custom_research_v1';
const CUSTOM_LENGTH_WITNESSES = { short: 50, mid: 150, long: 300 };
const CUSTOM_TOPIC_GENRES = {
  tafsir: 'تفسير', fiqh: 'فقه', aqeeda: 'عقيدة', hadith: 'حديث', takhrij: 'حديث',
  usul: 'فقه', language: 'لغة', tarikh: 'تاريخ', sira: 'تاريخ', mudun: 'تاريخ', fatawa: 'فقه'
};
let customResearch = { books: [], categories: [], topics: [], topicsOther: '', topicsOtherOn: false, yearFrom: '', yearTo: '', yearAny: true, length: 'mid' };
try {
  const parsed = JSON.parse(localStorage.getItem(CUSTOM_RESEARCH_KEY) || 'null');
  if (parsed && typeof parsed === 'object') {
    customResearch = {
      books: Array.isArray(parsed.books) ? parsed.books.filter(b => typeof b === 'string') : [],
      categories: Array.isArray(parsed.categories) ? parsed.categories.filter(c => typeof c === 'string') : [],
      topics: Array.isArray(parsed.topics) ? parsed.topics.filter(t => typeof t === 'string') : [],
      topicsOther: typeof parsed.topicsOther === 'string' ? parsed.topicsOther : '',
      topicsOtherOn: !!parsed.topicsOtherOn,
      yearFrom: parsed.yearFrom || '', yearTo: parsed.yearTo || '',
      yearAny: parsed.yearAny !== false,
      length: ['short', 'mid', 'long'].includes(parsed.length) ? parsed.length : 'mid'
    };
  }
} catch (e) {}

function saveCustomResearch() {
  try { localStorage.setItem(CUSTOM_RESEARCH_KEY, JSON.stringify(customResearch)); } catch (e) {}
}

function customApprovedBooks() {
  try { return [...new Set((SELECTION_RESEARCH_KINDS || []).flatMap(k => k.books || []))]; } catch (e) { return []; }
}

function customTopicGenres() {
  const genres = [...new Set(customResearch.topics.map(id => CUSTOM_TOPIC_GENRES[id]).filter(Boolean))];
  return genres.length ? genres : null;
}

function ensureCustomResearchPanel() {
  let overlay = document.getElementById('customResearchOverlay');
  if (overlay) return overlay;
  overlay = document.createElement('div');
  overlay.id = 'customResearchOverlay';
  overlay.className = 'custom-research-overlay';
  overlay.hidden = true;
  overlay.innerHTML = `
  <div class="custom-research-panel" role="dialog" aria-modal="true" aria-label="تخصيص البحث">
    <div class="custom-research-head">
      <h3>🔎 تخصيص البحث</h3>
      <button type="button" class="custom-research-close" id="crClose" aria-label="إغلاق">×</button>
    </div>
    <div class="custom-research-sec">
      <h4>🧠 النموذج والتفكير</h4>
      <div class="custom-research-row">
        <div class="custom-model-dropdown-wrapper" id="crModelWrapper">
          <button type="button" class="custom-model-dropdown-trigger" id="crModelTrigger" title="انقر لاختيار النموذج أو البحث فيه">
            <span class="custom-model-trigger-text" id="crModelTriggerText">اختر النموذج</span>
            <svg class="custom-model-trigger-arrow" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="m6 9 6 6 6-6"/></svg>
          </button>
          <div class="custom-model-dropdown-menu" id="crModelMenu">
            <div class="model-dropdown-search-box">
              <input type="text" id="crModelSearch" class="model-dropdown-search-input" placeholder="تصفية سريعة: اكتب للبحث في النماذج..." autocomplete="off" spellcheck="false">
            </div>
            <div class="custom-model-options-list" id="crModelList"></div>
          </div>
        </div>
        <select id="crThinkingSelect" title="مستوى التفكير">
          <option value="low">تفكير منخفض · سريع</option>
          <option value="medium">تفكير متوسط · متزن</option>
          <option value="high">تفكير عالٍ · أعمق</option>
          <option value="max">تفكير أقصى · الأبطأ</option>
        </select>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>📚 الكتب — حدّد وانتقِ (فارغ = المكتبة كلها ضمن حدودك الأخرى)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crBooksBody" title="طي/فتح قائمة الكتب">▾</button>
      </div>
      <div id="crBooksBody" hidden>
        <input type="search" class="custom-research-search" id="crBookSearch" placeholder="🔎 ابحث عن كتاب في مكتبة الشاملة وحدّده...">
        <div class="custom-research-row" style="margin-bottom:8px;">
          <button type="button" class="design-mini-btn" id="crBooksNone">🚫 إلغاء تحديد كل الكتب</button>
          <span style="font-size:12.5px; color:var(--text-muted);">المحدد: <b id="crBooksCount">0</b></span>
        </div>
        <div class="custom-research-chips" id="crBookChips"></div>
        <div class="custom-research-list" id="crBookLibrary"></div>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>🗂️ تحديد كتب أقسام معينة (<span id="crCatCount">0</span> محددًا)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crTopicsBody" title="فتح/طي تحديد كتب أقسام معينة">▾</button>
      </div>
      <div id="crTopicsBody" hidden>
        <div class="custom-research-row" style="margin-bottom:8px;">
          <button type="button" class="design-mini-btn" id="crCatsAll">✔️ تحديد الكل</button>
          <button type="button" class="design-mini-btn" id="crCatsNone">🚫 إلغاء الكل</button>
        </div>
        <div class="custom-research-list" id="crCategoryList">جارٍ جلب التصنيفات...</div>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>🗓️ الحدود الزمانية (<span id="crYearSummary">دون تحديد — كل القرون</span>)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crYearsBody" title="فتح/طي الحدود الزمانية">▾</button>
      </div>
      <div id="crYearsBody" hidden>
        <div class="custom-research-row">
          <label style="font-size:13px;"><input type="checkbox" id="crYearAny"> دون تحديد — كل القرون</label>
          <span style="font-size:13px;">وفاة المؤلف من عام <input type="number" id="crYearFrom" min="1" max="1500" style="width:90px;" placeholder="—"></span>
          <span style="font-size:13px;">إلى عام <input type="number" id="crYearTo" min="1" max="1500" style="width:90px;" placeholder="—"></span>
        </div>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>🧭 الحدود الموضوعية (<span id="crTopicsSummary">كل الموضوعات</span>)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crGenresBody" title="فتح/طي الحدود الموضوعية">▾</button>
      </div>
      <div id="crGenresBody" hidden>
        <div class="design-kind-grid" id="crTopics"></div>
        <input type="text" class="custom-research-search" id="crTopicOtherText" placeholder="مثال: البلاغة والبيان — سيُركّز البحث عليها ضمن موضوعاتك المحددة، أو عليها وحدها إن انفردت" hidden>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>📏 طول البحث (<span id="crLengthSummary">متوسط — ١٥٠ شاهدًا</span>)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crLengthBody" title="فتح/طي طول البحث">▾</button>
      </div>
      <div id="crLengthBody" hidden>
        <div class="custom-research-row">
          <label style="font-size:13.5px;"><input type="radio" name="crLength" value="short"> مختصر — ٥٠ شاهدًا</label>
          <label style="font-size:13.5px;"><input type="radio" name="crLength" value="mid"> متوسط — ١٥٠ شاهدًا</label>
          <label style="font-size:13.5px;"><input type="radio" name="crLength" value="long"> طويل — ٣٠٠ شاهد</label>
        </div>
      </div>
    </div>
    <div class="custom-research-sec">
      <div class="cr-fold-head">
        <h4>🌐 بحث في الويب (<span id="crWebSummary">معطّل</span>)</h4>
        <button type="button" class="cr-fold-btn is-folded" data-cr-fold="crWebBody" title="فتح/طي بحث في الويب">▾</button>
      </div>
      <div id="crWebBody" hidden>
        <label style="font-size:13.5px; display:flex; gap:8px; align-items:center;"><input type="checkbox" id="crWebToggle"> تفعيل أداة Tavily للبحث في الويب</label>
        <div style="font-size:12px; color:var(--text-muted); line-height:1.9; margin-top:6px;">مفعّلة: يبحث النموذج في الويب متى لم تسعفه ذاكرته ولا الشواهد. معطّلة: يعتذر إن عجزت ذاكرته ويطلب منك تفعيلها.</div>
      </div>
    </div>
    <div class="custom-research-actions">
      <button type="button" class="design-send-btn" id="crApply">✓ اعتماد التخصيص</button>
      <button type="button" class="design-mini-btn" id="crCancel">✕ إلغاء</button>
    </div>
  </div>`;
  document.body.appendChild(overlay);
  overlay.addEventListener('click', (event) => { if (event.target === overlay) overlay.hidden = true; });
  overlay.querySelector('#crApply').addEventListener('click', () => {
    overlay.hidden = true;
    if (typeof showToast === 'function') showToast('✓ اعتُمد تخصيصك — أرسل سؤالك ليُبحث في حدودك');
    const input = document.getElementById('chatInputText');
    if (input) input.focus();
  });
  // الإلغاء — وزر الإغلاق العلوي يأخذ حدثه نفسه — يعيد المحادثة إلى الوضع الحر
  // الأصلي وتظهر حاوية تحديد النموذج العلوية من جديد
  const cancelCustomResearch = () => {
    overlay.hidden = true;
    setChatScenario('free');
    const input = document.getElementById('chatInputText');
    if (input) input.focus();
  };
  overlay.querySelector('#crCancel').addEventListener('click', cancelCustomResearch);
  overlay.querySelector('#crClose').addEventListener('click', cancelCustomResearch);
  const crModelWrapper = overlay.querySelector('#crModelWrapper');
  const crModelTriggerText = overlay.querySelector('#crModelTriggerText');
  overlay.querySelector('#crModelList').addEventListener('click', (event) => {
    const item = event.target.closest('.custom-model-item');
    if (!item) return;
    const id = item.getAttribute('data-model-id');
    const name = item.getAttribute('data-model-name') || id;
    if (typeof selectCustomChatModel === 'function') selectCustomChatModel(id, name);
    else {
      const main = document.getElementById('chatModelSelect');
      if (main) { main.value = id; if (typeof handleChatModelChange === 'function') handleChatModelChange(id); }
    }
    overlay.querySelectorAll('#crModelList .custom-model-item').forEach(el => el.classList.toggle('active', el === item));
    if (crModelTriggerText) { crModelTriggerText.textContent = name; crModelTriggerText.title = id; }
    if (crModelWrapper) crModelWrapper.classList.remove('open');
  });
  const crModelTrigger = overlay.querySelector('#crModelTrigger');
  if (crModelTrigger && crModelWrapper) {
    crModelTrigger.addEventListener('click', (event) => {
      event.stopPropagation();
      const opened = crModelWrapper.classList.toggle('open');
      if (opened) {
        const search = overlay.querySelector('#crModelSearch');
        if (search) setTimeout(() => { search.focus(); search.select(); }, 40);
      }
    });
  }
  const crModelSearch = overlay.querySelector('#crModelSearch');
  if (crModelSearch) {
    crModelSearch.addEventListener('input', () => {
      const q = crModelSearch.value.trim().toLowerCase();
      overlay.querySelectorAll('#crModelList .custom-model-item').forEach(el => {
        const hay = `${el.getAttribute('data-model-id') || ''} ${el.getAttribute('data-model-name') || ''}`.toLowerCase();
        el.style.display = !q || hay.includes(q) ? 'flex' : 'none';
      });
    });
    crModelSearch.addEventListener('click', (event) => event.stopPropagation());
  }
  document.addEventListener('click', (event) => {
    if (crModelWrapper && crModelWrapper.classList.contains('open') && !crModelWrapper.contains(event.target)) {
      crModelWrapper.classList.remove('open');
    }
  });
  overlay.querySelectorAll('[data-cr-fold]').forEach(btn => {
    btn.addEventListener('click', () => {
      const body = overlay.querySelector('#' + btn.getAttribute('data-cr-fold'));
      if (!body) return;
      body.hidden = !body.hidden;
      btn.classList.toggle('is-folded', body.hidden);
    });
  });
  overlay.querySelector('#crCategoryList').addEventListener('change', (event) => {
    const box = event.target.closest('input[data-cr-cat]');
    if (!box) return;
    const name = box.getAttribute('data-cr-cat');
    if (box.checked) {
      if (!customResearch.categories.includes(name)) customResearch.categories.push(name);
    } else {
      customResearch.categories = customResearch.categories.filter(c => c !== name);
    }
    const cnt = overlay.querySelector('#crCatCount');
    if (cnt) cnt.textContent = customResearch.categories.length;
    saveCustomResearch();
  });
  // تحديد كل تصنيفات الشاملة أو إلغاؤها دفعة واحدة
  const setAllCustomCategories = (on) => {
    const boxes = [...overlay.querySelectorAll('#crCategoryList input[data-cr-cat]')];
    boxes.forEach(b => { b.checked = on; });
    customResearch.categories = on ? boxes.map(b => b.getAttribute('data-cr-cat')) : [];
    const cnt = overlay.querySelector('#crCatCount');
    if (cnt) cnt.textContent = customResearch.categories.length;
    saveCustomResearch();
  };
  overlay.querySelector('#crCatsAll')?.addEventListener('click', () => setAllCustomCategories(true));
  overlay.querySelector('#crCatsNone')?.addEventListener('click', () => setAllCustomCategories(false));
  const thinkSel = overlay.querySelector('#crThinkingSelect');
  thinkSel.addEventListener('change', () => { if (typeof setThinkingLevel === 'function') setThinkingLevel(thinkSel.value); });
  const yearAny = overlay.querySelector('#crYearAny');
  const syncYears = () => {
    customResearch.yearAny = yearAny.checked;
    customResearch.yearFrom = overlay.querySelector('#crYearFrom').value;
    customResearch.yearTo = overlay.querySelector('#crYearTo').value;
    overlay.querySelector('#crYearFrom').disabled = yearAny.checked;
    overlay.querySelector('#crYearTo').disabled = yearAny.checked;
    const sum = overlay.querySelector('#crYearSummary');
    if (sum) sum.textContent = customResearch.yearAny
      ? 'دون تحديد — كل القرون'
      : `وفاة المؤلف من ${customResearch.yearFrom || '؟'} إلى ${customResearch.yearTo || '؟'} هـ`;
    saveCustomResearch();
  };
  yearAny.addEventListener('change', syncYears);
  overlay.querySelector('#crYearFrom').addEventListener('input', syncYears);
  overlay.querySelector('#crYearTo').addEventListener('input', syncYears);
  const updateCrTopicsSummary = () => {
    const sum = overlay.querySelector('#crTopicsSummary');
    if (!sum) return;
    const other = customResearch.topicsOtherOn && (customResearch.topicsOther || '').trim();
    const parts = [];
    if (customResearch.topics.length) parts.push(customResearch.topics.length + ' محددًا');
    if (other) parts.push('أخرى: ' + other);
    sum.textContent = parts.length ? parts.join(' + ') : 'كل الموضوعات';
  };
  overlay._updateCrTopicsSummary = updateCrTopicsSummary;
  const otherText = overlay.querySelector('#crTopicOtherText');
  overlay.querySelector('#crTopics').addEventListener('change', (event) => {
    // «أخرى» عنصر أخير في شبكة الموضوعات نفسها (في صف فتاوى) لا عنصر خارجي مشوّه
    if (event.target.id === 'crTopicOtherChk') {
      customResearch.topicsOtherOn = event.target.checked;
      otherText.hidden = !event.target.checked;
      if (event.target.checked) otherText.focus();
      updateCrTopicsSummary();
      saveCustomResearch();
      return;
    }
    customResearch.topics = [...overlay.querySelectorAll('#crTopics input[type="checkbox"]:checked')].filter(b => b.id !== 'crTopicOtherChk').map(b => b.value);
    updateCrTopicsSummary();
    saveCustomResearch();
  });
  otherText.addEventListener('input', () => {
    customResearch.topicsOther = otherText.value;
    updateCrTopicsSummary();
    saveCustomResearch();
  });
  overlay.querySelector('#crWebToggle').addEventListener('change', (event) => setChatWebSearch(event.target.checked));
  overlay.querySelectorAll('input[name="crLength"]').forEach(radio => {
    radio.addEventListener('change', () => {
      customResearch.length = radio.value;
      const sum = overlay.querySelector('#crLengthSummary');
      if (sum) sum.textContent = { short: 'مختصر — ٥٠ شاهدًا', mid: 'متوسط — ١٥٠ شاهدًا', long: 'طويل — ٣٠٠ شاهد' }[radio.value] || '';
      saveCustomResearch();
    });
  });
  const chips = overlay.querySelector('#crBookChips');
  chips.addEventListener('click', (event) => {
    const rm = event.target.closest('[data-cr-remove]');
    if (rm) setCustomBookSelected(rm.getAttribute('data-cr-remove'), false);
  });
  const lib = overlay.querySelector('#crBookLibrary');
  lib.addEventListener('change', (event) => {
    const box = event.target.closest('input[data-cr-book]');
    if (box) setCustomBookSelected(box.getAttribute('data-cr-book'), box.checked);
  });
  lib.addEventListener('click', (event) => {
    if (event.target.closest('[data-cr-lib-all]')) {
      [...lib.querySelectorAll('input[data-cr-book]')].forEach(b => setCustomBookSelected(b.getAttribute('data-cr-book'), true));
    }
  });
  let libTimer = null;
  overlay.querySelector('#crBookSearch').addEventListener('input', () => {
    renderCustomBooks();
    if (libTimer) clearTimeout(libTimer);
    libTimer = setTimeout(renderCustomLibrary, 280);
  });
  overlay.querySelector('#crBooksNone').addEventListener('click', () => {
    customResearch.books = [];
    saveCustomResearch(); renderCustomBooks();
  });
  return overlay;
}

function setCustomBookSelected(book, selected) {
  if (!book) return;
  if (selected) {
    if (!customResearch.books.includes(book)) customResearch.books.push(book);
  } else {
    customResearch.books = customResearch.books.filter(b => b !== book);
  }
  saveCustomResearch();
  renderCustomBooks();
}

function renderCustomBooks() {
  const overlay = document.getElementById('customResearchOverlay');
  if (!overlay) return;
  const query = (overlay.querySelector('#crBookSearch')?.value || '').trim();
  const words = query.split(/\s+/).filter(Boolean).map(w => w.toLowerCase());
  const match = (t) => !words.length || words.every(w => String(t).toLowerCase().includes(w));
  const count = overlay.querySelector('#crBooksCount');
  if (count) count.textContent = customResearch.books.length;
  const chips = overlay.querySelector('#crBookChips');
  chips.innerHTML = customResearch.books.length
    ? customResearch.books.map(b => `<span class="design-book-sel-chip">${escapeHtml(b)}<button type="button" data-cr-remove="${escapeHtml(b)}" title="حذف" aria-label="حذف ${escapeHtml(b)}">×</button></span>`).join('')
    : '<span class="design-books-chips-empty">لا كتب محددة — البحث في المكتبة كلها ضمن حدودك</span>';
}

let _crCategoriesCache = null;
async function renderCustomCategories() {
  const overlay = document.getElementById('customResearchOverlay');
  if (!overlay) return;
  const list = overlay.querySelector('#crCategoryList');
  if (!list) return;
  if (!_crCategoriesCache) {
    try {
      const resp = await fetch('/api/categories');
      const data = await resp.json().catch(() => []);
      _crCategoriesCache = Array.isArray(data) ? data : [];
    } catch (e) { _crCategoriesCache = []; }
  }
  if (!_crCategoriesCache.length) {
    list.innerHTML = '<div class="design-books-chips-empty">تعذر جلب تصنيفات الشاملة الآن</div>';
    return;
  }
  list.innerHTML = _crCategoriesCache.map(c =>
    `<label class="design-kind-item"><input type="checkbox" data-cr-cat="${escapeHtml(c.name)}" ${customResearch.categories.includes(c.name) ? 'checked' : ''}><span>${escapeHtml(c.name)}</span></label>`
  ).join('');
  const cnt = overlay.querySelector('#crCatCount');
  if (cnt) cnt.textContent = customResearch.categories.length;
}

async function renderCustomLibrary() {
  const overlay = document.getElementById('customResearchOverlay');
  if (!overlay) return;
  const box = overlay.querySelector('#crBookLibrary');
  const query = (overlay.querySelector('#crBookSearch')?.value || '').trim();
  if (query.length < 2) { box.innerHTML = ''; return; }
  box.innerHTML = '<div class="design-books-chips-empty">جارٍ البحث في المكتبة...</div>';
  try {
    const resp = await fetch(`/api/books/search?q=${encodeURIComponent(query)}&limit=30`);
    const data = await resp.json().catch(() => ({}));
    const books = Array.isArray(data.books) ? data.books : [];
    if (!books.length) {
      box.innerHTML = '<div class="design-books-chips-empty">لا نتائج في مكتبة الشاملة لهذا البحث</div>';
      return;
    }
    box.innerHTML = '<div class="design-books-kind-head">📚 نتائج مكتبة الشاملة <button type="button" class="design-mini-btn" data-cr-lib-all>☑️ تحديد الكل</button></div>' + books.map(b => {
      const meta = [b.author, (b.death && b.death !== '—') ? `ت ${b.death}` : '', b.category_name].filter(Boolean).join(' — ');
      return `<label class="design-kind-item"><input type="checkbox" data-cr-book="${escapeHtml(b.title)}" ${customResearch.books.includes(b.title) ? 'checked' : ''}><span>${escapeHtml(b.title)}${meta ? ` <small style="color:var(--text-muted)">${escapeHtml(meta)}</small>` : ''}</span></label>`;
    }).join('');
  } catch (e) {
    box.innerHTML = '<div class="design-books-chips-empty">تعذر البحث في المكتبة الآن</div>';
  }
}

function openCustomResearchPanel() {
  const overlay = ensureCustomResearchPanel();
  const mainModel = document.getElementById('chatModelSelect');
  const modelList = overlay.querySelector('#crModelList');
  if (mainModel && modelList) {
    const current = mainModel.value;
    const options = [...mainModel.querySelectorAll('option')].filter(o => o.value);
    modelList.innerHTML = options.length
      ? options.map(o => `<div class="custom-model-item ${o.value === current ? 'active' : ''}" data-model-id="${escapeHtml(o.value)}" data-model-name="${escapeHtml(o.textContent.trim())}"><span class="custom-model-item-name" title="${escapeHtml(o.value)}">${escapeHtml(o.textContent.trim())}</span></div>`).join('')
      : '<div class="design-books-chips-empty">جارٍ جلب النماذج...</div>';
    const triggerText = overlay.querySelector('#crModelTriggerText');
    if (triggerText) {
      const topText = document.getElementById('chatCustomModelTriggerText');
      const selected = options.find(o => o.value === current);
      triggerText.textContent = (topText && topText.textContent.trim()) || (selected ? selected.textContent.trim() : 'اختر النموذج');
      triggerText.title = current || '';
    }
  }
  const modelWrapper = overlay.querySelector('#crModelWrapper');
  if (modelWrapper) modelWrapper.classList.remove('open');
  const modelSearch = overlay.querySelector('#crModelSearch');
  if (modelSearch) modelSearch.value = '';
  const thinkSel = overlay.querySelector('#crThinkingSelect');
  if (thinkSel) thinkSel.value = (typeof currentThinkingLevel !== 'undefined' ? currentThinkingLevel : 'medium');
  overlay.querySelector('#crTopics').innerHTML = (SELECTION_RESEARCH_KINDS || []).map(kind =>
    `<label class="design-kind-item"><input type="checkbox" value="${kind.id}" ${customResearch.topics.includes(kind.id) ? 'checked' : ''}><span>${kind.icon} ${kind.label}</span></label>`
  ).join('') + `<label class="design-kind-item"><input type="checkbox" id="crTopicOtherChk" ${customResearch.topicsOtherOn ? 'checked' : ''}><span>✍️ أخرى — موضوعات أحدّدها بنفسي</span></label>`;
  const otherText = overlay.querySelector('#crTopicOtherText');
  if (otherText) { otherText.value = customResearch.topicsOther || ''; otherText.hidden = !customResearch.topicsOtherOn; }
  if (typeof overlay._updateCrTopicsSummary === 'function') overlay._updateCrTopicsSummary();
  // الأصل عند فتح لوحة التخصيص: كل أقسامها مطوية، يفتح الباحث ما يحتاجه بسهمه
  overlay.querySelectorAll('[data-cr-fold]').forEach(btn => {
    const body = overlay.querySelector('#' + btn.getAttribute('data-cr-fold'));
    if (body) body.hidden = true;
    btn.classList.add('is-folded');
  });
  overlay.querySelector('#crYearAny').checked = customResearch.yearAny;
  overlay.querySelector('#crYearFrom').value = customResearch.yearFrom;
  overlay.querySelector('#crYearTo').value = customResearch.yearTo;
  overlay.querySelector('#crYearFrom').disabled = customResearch.yearAny;
  overlay.querySelector('#crYearTo').disabled = customResearch.yearAny;
  const yearSum = overlay.querySelector('#crYearSummary');
  if (yearSum) yearSum.textContent = customResearch.yearAny
    ? 'دون تحديد — كل القرون'
    : `وفاة المؤلف من ${customResearch.yearFrom || '؟'} إلى ${customResearch.yearTo || '؟'} هـ`;
  overlay.querySelectorAll('input[name="crLength"]').forEach(r => { r.checked = r.value === customResearch.length; });
  const lenSum = overlay.querySelector('#crLengthSummary');
  if (lenSum) lenSum.textContent = { short: 'مختصر — ٥٠ شاهدًا', mid: 'متوسط — ١٥٠ شاهدًا', long: 'طويل — ٣٠٠ شاهد' }[customResearch.length] || '';
  setChatWebSearch(chatWebSearchOn, true);
  renderCustomBooks();
  renderCustomLibrary();
  renderCustomCategories();
  overlay.hidden = false;
}
window.openCustomResearchPanel = openCustomResearchPanel;

// =============================================================================
// النوع الثاني (ب): قائمة الباك سلاش في حقل المحادثة — أربعة خيارات:
// بحث حر (الأصل الافتراضي، وتعود به قائمة النماذج العلوية) وبحث مخصص
// (يفتح لوحة التخصيص) وبحث موسع (السيناريو المعهود الكامل) ونقد ومقارنة
// (يفتح نافذة إعداد جلسة نقد وثيقة مرفوعة بنطاق شاملة محدد)
// =============================================================================
const SCENARIO_SLASH_ITEMS = [
  { id: 'free', label: 'بحث حر', icon: '💬', desc: 'الأصل الافتراضي: محادثة عامة من ذاكرة النموذج، وتعود قائمة النماذج إلى الأعلى' },
  { id: 'custom', label: 'بحث مخصص', icon: '🔎', desc: 'تخصيص النموذج والكتب والحدود الزمانية والموضوعية وطول البحث' },
  { id: 'expanded', label: 'بحث موسع', icon: '🌐', desc: 'السيناريو المعهود الكامل: المجموعات وكل ضوابط البحث التراثي' },
  { id: 'critique', label: 'نقد ومقارنة', icon: '⚖️', desc: 'نقد وثيقتك المرفوعة أو مقارنتها بنطاق تحدّده من الشاملة (والويب اختياريًا)، بضبط صارم يمنع ذاكرة النموذج ويفرض التوثيق' }
];
let _scenarioSlashIdx = 0;

function scenarioSlashEl() {
  let el = document.getElementById('scenarioSlashMenu');
  if (!el) {
    el = document.createElement('div');
    el.id = 'scenarioSlashMenu';
    el.className = 'slash-menu';
    el.hidden = true;
    const area = document.querySelector('.chat-input-area');
    if (area) area.insertBefore(el, area.firstChild);
  }
  return el;
}

function closeScenarioSlash() {
  const el = document.getElementById('scenarioSlashMenu');
  if (el) el.hidden = true;
}

function renderScenarioSlash(filter) {
  const el = scenarioSlashEl();
  const f = (filter || '').trim();
  const items = SCENARIO_SLASH_ITEMS.filter(c => !f || c.label.includes(f) || c.desc.includes(f));
  if (!items.length) { el.hidden = true; return; }
  _scenarioSlashIdx = Math.min(_scenarioSlashIdx, items.length - 1);
  el.innerHTML = items.map((c, i) =>
    `<button type="button" class="slash-item${i === _scenarioSlashIdx ? ' active' : ''}" data-scenario-pick="${c.id}">
       <span class="slash-item-label">${c.icon} ${c.label}</span>
       <span class="slash-item-desc">${c.desc}</span>
     </button>`).join('');
  el.querySelectorAll('[data-scenario-pick]').forEach(btn => {
    btn.addEventListener('mousedown', (ev) => { ev.preventDefault(); pickScenarioSlash(btn.getAttribute('data-scenario-pick')); });
  });
  el.hidden = false;
}

function pickScenarioSlash(id) {
  const input = document.getElementById('chatInputText');
  if (input) input.value = input.value.replace(/^\s*[/\\]\S*\s*/, '');
  closeScenarioSlash();
  if (id === 'critique') {
    // نقد ومقارنة ليست سيناريو بحث: تفتح نافذة إعداد جلستها الخاصة
    if (typeof openCritiqueModal === 'function') openCritiqueModal();
    if (input) input.focus();
    return;
  }
  setChatScenario(id);
  if (input) input.focus();
}

function initScenarioSlash() {
  const input = document.getElementById('chatInputText');
  if (!input || input._scenarioSlashReady) return;
  input._scenarioSlashReady = true;
  input.addEventListener('input', () => {
    const m = input.value.match(/^\s*[/\\](\S*)$/);
    if (m) renderScenarioSlash(m[1]); else closeScenarioSlash();
  });
  input.addEventListener('blur', () => setTimeout(closeScenarioSlash, 180));
}
document.addEventListener('DOMContentLoaded', initScenarioSlash);
let currentThinkingLevel = 'medium'; // 'low' | 'medium' | 'high'
let currentAttachments = [];
let isChatHybridSearchEnabled = true;
let isSemanticEnhancedEnabled = false;

// =============================================================================
// خيار معزّز: قناة البحث الدلالي في مخزن المتجهات — قرار الباحث، تُعلن حالته
// في تقرير كل بحث (مفعّلة وباحثة / معطّلة بقراره / مفعّلة وغير متوفرة)
// =============================================================================
function initSemanticEnhancedState() {
  // لا قناة دلالية في التطبيق (أُزيل مخزن المتجهات ونموذج التضمين في 1.10.553):
  // البحث لفظي دائمًا، وأي تفعيل محفوظ قديمًا يُلغى.
  isSemanticEnhancedEnabled = false;
  updateSemanticEnhancedUI();
}

function toggleSemanticEnhanced() {
  isSemanticEnhancedEnabled = !isSemanticEnhancedEnabled;
  localStorage.setItem('almojtahed_semantic_enhanced_v2', isSemanticEnhancedEnabled);
  updateSemanticEnhancedUI();
  if (typeof showToast === 'function') {
    showToast('البحث لفظي فقط في فهرس المكتبة — لا قناة دلالية في التطبيق');
  }
}

function updateSemanticEnhancedUI() {
  const btn = document.getElementById('btnToggleSemanticEnhanced');
  if (!btn) return;
  btn.classList.toggle('is-active', isSemanticEnhancedEnabled);
  btn.classList.toggle('is-disabled', !isSemanticEnhancedEnabled);
  btn.setAttribute('aria-pressed', isSemanticEnhancedEnabled ? 'true' : 'false');
}

// =============================================================================
// إدارة وتفعيل / تعطيل نمط استرجاع نصوص الشات (البحث الهجين: Dense + BM25)
// =============================================================================
function initChatHybridToggleState() {
  const saved = localStorage.getItem('almojtahed_chat_hybrid_search');
  if (saved !== null) {
    isChatHybridSearchEnabled = saved === 'true';
  } else {
    const globalHybrid = localStorage.getItem('almojtahed_hybrid_search');
    if (globalHybrid !== null) {
      isChatHybridSearchEnabled = globalHybrid === 'true';
    }
  }
  updateChatHybridToggleUI();
}

function toggleChatHybridSearchMode() {
  isChatHybridSearchEnabled = true;
  localStorage.setItem('almojtahed_chat_hybrid_search', 'true');
  updateChatHybridToggleUI();
  if (typeof showToast === 'function') {
    showToast('استرجاع الشواهد يعمل بالبحث النصي المضبوط في فهرس المكتبة');
  }
}

function updateChatHybridToggleUI() {
  const btn = document.getElementById('btnToggleChatHybridSearch');
  const label = document.getElementById('labelChatHybridToggle');
  if (!btn || !label) return;

  btn.classList.add('is-active');
  btn.classList.remove('is-disabled');
  btn.setAttribute('aria-pressed', 'true');
  btn.title = 'البحث النصي المضبوط في فهرس المكتبة الشاملة مفعّل.';
  label.textContent = 'بحث نصي';
}

document.addEventListener('DOMContentLoaded', () => {
  initChatHistory();
  applyChatScenarioUI();
  initChatHybridToggleState();
  initSemanticEnhancedState();
  populateChatAgentGroupsDropdown();
  renderChatMcpList();
  setTimeout(() => {
    if (typeof syncChatModelDropdown === 'function') {
      syncChatModelDropdown();
    }
    populateChatAgentGroupsDropdown();
    updateChatHybridToggleUI();
  }, 80);
  setTimeout(() => {
    populateChatAgentGroupsDropdown();
    updateChatHybridToggleUI();
  }, 400);
});

let chatSaveTimer = null;

function normalizeChatSessions(list) {
  return (Array.isArray(list) ? list : []).filter(s => {
    if (!s || !s.id) return false;
    return !s.messages?.some(m => m.content && m.content.includes("أجوبة التسولي عن مسائل الأمير عبد القادر") && !m.content.includes("ذخيرة العقبى"));
  });
}

// تهيئة سجل المحادثات من قاعدة الخادم، مع نقل ما تبقى في المتصفح مرة واحدة
async function initChatHistory() {
  await (window.almoghniIdentity || Promise.resolve());
  const chatStorageKey = ownerStorageKey(CHAT_STORAGE_KEY);
  let localSessions = [];
  try {
    localSessions = normalizeChatSessions(JSON.parse(localStorage.getItem(chatStorageKey) || '[]'));
  } catch (e) {
    localSessions = [];
  }

  let remoteSessions = [];
  try {
    const res = await fetch('/api/chats');
    if (res.ok) {
      const data = await res.json();
      remoteSessions = normalizeChatSessions(data.sessions);
    }
  } catch (e) {
    console.error('Error loading chats from server:', e);
  }

  const known = new Set(remoteSessions.map(s => s.id));
  let imported = 0;
  localSessions.forEach(session => {
    if (!known.has(session.id)) {
      remoteSessions.push(session);
      known.add(session.id);
      imported += 1;
    }
  });

  chatSessions = remoteSessions;
  if (imported > 0) {
    await persistChatSessionsNow();
  }
  if (localSessions.length > 0) {
    localStorage.removeItem(chatStorageKey);
  }

  if (chatSessions.length === 0) {
    createNewChatSession(true);
  } else {
    activeSessionId = chatSessions[0].id;
    renderChatHistorySidebar();
    renderSessionMessages(activeSessionId);
  }
}

// إنشاء جلسة محادثة جديدة
function createNewChatSession(save = true, customTitle = null) {
  const newSession = {
    id: 'chat_' + Date.now(),
    title: customTitle || 'محادثة تراثية جديدة',
    createdAt: new Date().toISOString(),
    messages: []
  };

  chatSessions.unshift(newSession);
  activeSessionId = newSession.id;

  if (save) saveChatSessions();
  renderChatHistorySidebar();
  renderSessionMessages(activeSessionId);

  const input = document.getElementById('chatInputText');
  if (input) {
    input.value = '';
    input.focus();
  }
  return newSession;
}

// فتح جلسة محادثة جديدة مخصصة، أو استغلال الجلسة الحالية فقط إذا كانت عذراء وفارغة تماماً
function openOrReuseChatSession(customTitle = null) {
  const currentSession = chatSessions.find(s => s.id === activeSessionId);
  const isCompletelyEmpty = currentSession && 
    (!currentSession.messages || currentSession.messages.filter(m => m.role === 'user').length === 0) &&
    (!currentSession.title || currentSession.title === 'محادثة تراثية جديدة' || currentSession.title === 'محادثة جديدة');

  if (isCompletelyEmpty) {
    if (customTitle) {
      currentSession.title = customTitle;
      saveChatSessions();
      renderChatHistorySidebar();
    }
    renderSessionMessages(currentSession.id);
    return currentSession;
  }

  return createNewChatSession(true, customTitle);
}

// بدء محادثة جديدة في الشات مع نص وعنوان مخصص (تمنع تراكم وتداخل النقاشات السابقة)
function startNewChatWithPrompt(promptText, customTitle = null) {
  if (typeof switchMainTab === 'function') {
    switchMainTab('chat');
  }
  const sess = openOrReuseChatSession(customTitle);
  const input = document.getElementById('chatInputText');
  if (input) {
    input.value = promptText;
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 220)}px`;
    input.focus();
    input.scrollTop = input.scrollHeight;
  }
  return sess;
}

// تبديل عمق التفكير
function setThinkingLevel(level) {
  currentThinkingLevel = level;
  
  // تحديث القائمة المنسدلة لعمق التفكير
  const selectEl = document.getElementById('chatThinkingSelect');
  if (selectEl && selectEl.value !== level) {
    selectEl.value = level;
  }

  // التوافق في حال وجود أزرار قديمة
  ['thinkLow', 'thinkMed', 'thinkHigh'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove('active');
  });

  if (level === 'low') document.getElementById('thinkLow')?.classList.add('active');
  if (level === 'medium') document.getElementById('thinkMed')?.classList.add('active');
  if (level === 'high') document.getElementById('thinkHigh')?.classList.add('active');

  const names = {
    low: 'منخفض · سريع · أقل تكلفة',
    medium: 'متوسط · متزن · متوسط التكلفة',
    high: 'عالي · أعمق · أعلى تكلفة',
    max: 'أقصى · أبطأ · التكلفة القصوى',
    none: 'بدون تفكير · بلا تكلفة إضافية'
  };
  showToast(`تم ضبط التفكير على: ${names[level] || level}`);
  if (typeof syncThinkingControls === 'function') syncThinkingControls();
}

const THINKING_EFFORT_LABELS = {
  none: 'بدون تفكير · بلا تكلفة إضافية',
  minimal: 'أدنى · سريع · أقل تكلفة',
  low: 'منخفض · سريع · أقل تكلفة',
  medium: 'متوسط · متزن · متوسط التكلفة',
  high: 'عالي · أعمق · أعلى تكلفة',
  xhigh: 'أقصى · أبطأ · التكلفة القصوى',
  max: 'أقصى · أبطأ · التكلفة القصوى'
};
const THINKING_LADDER = ['none', 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'];

function thinkingEffortLabel(effort) {
  return THINKING_EFFORT_LABELS[effort] || '';
}

function modelReasoningRecord(modelId) {
  if (!modelId || String(modelId).startsWith('local:') || String(modelId).startsWith('local-')) return { local: true };
  const lists = [];
  if (typeof openrouterModelsList !== 'undefined') lists.push(openrouterModelsList);
  if (window.openrouterModelsList) lists.push(window.openrouterModelsList);
  for (const list of lists) {
    const found = (list || []).find(model => model && (model.id === modelId || model.canonical_slug === modelId));
    if (found) return found;
  }
  return null;
}

function resolveThinkingEffort(modelId, level) {
  const record = modelReasoningRecord(modelId);
  if (!record || record.local) return record && record.local ? '' : '';
  const spec = record.reasoning;
  if (!spec) return '';
  let wanted = level === 'max' ? 'max' : (level || 'medium');
  const supported = spec.supported_efforts;
  if (wanted === 'none') {
    if (spec.mandatory) wanted = spec.default_effort && spec.default_effort !== 'none' ? spec.default_effort : 'low';
    else return 'none';
  }
  if (wanted === 'max') {
    const ceiling = ['max', 'xhigh', 'high'].find(item => !supported || supported.includes(item));
    return ceiling || 'high';
  }
  if (!supported) return wanted;
  if (supported.includes(wanted)) return wanted;
  const index = THINKING_LADDER.indexOf(wanted);
  if (index < 0) return supported.includes('medium') ? 'medium' : supported[0];
  for (let step = 1; step < THINKING_LADDER.length; step++) {
    const lower = THINKING_LADDER[index - step];
    const higher = THINKING_LADDER[index + step];
    if (lower && supported.includes(lower) && !(lower === 'none' && spec.mandatory)) return lower;
    if (higher && supported.includes(higher)) return higher;
  }
  return '';
}

function describeThinking(modelId, level) {
  const record = modelReasoningRecord(modelId);
  if (record && record.local) return 'بلا تفكير داخلي';
  if (record && !record.reasoning) return 'بلا تفكير داخلي';
  const effort = resolveThinkingEffort(modelId, level);
  return thinkingEffortLabel(effort) || thinkingEffortLabel(level) || 'متوسط · متزن · متوسط التكلفة';
}

function syncOneThinking(selectId, modelId) {
  const select = document.getElementById(selectId);
  if (!select) return;
  const record = modelReasoningRecord(modelId);
  const unsupported = record && (record.local || record.reasoning === null);
  select.disabled = !!unsupported;
  select.title = unsupported ? 'هذا النموذج بلا تفكير داخلي' : 'جهد التفكير الداخلي وسرعته وتكلفته';
  Array.from(select.options).forEach(option => {
    if (option.value === 'none') {
      option.disabled = false;
      return;
    }
    if (!record || record.local || !record.reasoning || !record.reasoning.supported_efforts) {
      option.disabled = false;
      return;
    }
    const supported = record.reasoning.supported_efforts;
    option.disabled = option.value === 'max'
      ? !supported.some(item => item === 'max' || item === 'xhigh' || item === 'high')
      : !supported.includes(option.value);
  });
  if (select.selectedOptions[0] && select.selectedOptions[0].disabled) {
    const fallback = Array.from(select.options).find(option => !option.disabled);
    if (fallback) select.value = fallback.value;
  }
}

function syncThinkingControls() {
  syncOneThinking('chatThinkingSelect', document.getElementById('chatModelSelect')?.value);
  syncOneThinking('agentThinkingSelect', document.getElementById('agentSelectedModelId')?.value);
  syncOneThinking('pDirectorThinking', document.getElementById('pDirectorModel')?.value);
  syncOneThinking('p2cThinkingSelect', document.getElementById('p2cModelSelect')?.value);
  syncOneThinking('architectThinkingSelect', document.getElementById('architectModelSelect')?.value);
}
window.syncThinkingControls = syncThinkingControls;
window.describeThinking = describeThinking;
window.thinkingEffortLabel = thinkingEffortLabel;

document.addEventListener('change', (event) => {
  const id = event.target && event.target.id;
  if (['pDirectorModel', 'p2cModelSelect', 'pDirectorThinking', 'p2cThinkingSelect', 'agentThinkingSelect', 'architectModelSelect', 'architectThinkingSelect'].includes(id)) {
    syncThinkingControls();
  }
});

let _chatHistoryFilterQuery = '';

function _normChatFilterText(s) {
  return String(s || '')
    .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
    .replace(/[أإآٱ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .toLowerCase()
    .trim();
}

function _isGenericResearchHeading(rawTitle) {
  const t = String(rawTitle || '').replace(/<[^>]+>/g, '').replace(/[*_`#]/g, '').replace(/\s+/g, ' ').trim();
  if (!t || t.length < 4) return true;
  if (/^(?:محادثة تراثية جديدة|محادثة جديدة|المقدمة|التمهيد|الخاتمة|النتيجة|الخلاصة|الإجابة|الجواب|بحث|دراسة|الفقه|أصول الفقه|العقيدة|الحديث|التفسير|اللغة العربية|الأدب|التاريخ|السيرة|التراجم|النحو|البلاغة|علوم القرآن|مصطلح الحديث)$/.test(t)) {
    return true;
  }
  if (/^(?:[٠-٩0-9]+\s*[.\-–—)\]]|أولًا|أولا|ثانيًا|ثانيا|ثالثًا|ثالثا|رابعًا|رابعا|خامسًا|خامسا|القسم الأول|القسم الثاني|المبحث الأول|الفصل الأول|المحور الأول|المطلب الأول|تمهيد|مقدمة|الإطار المنهجي|البناء المنهجي|تحرير محل|تحرير المسألة|تحرير صيغة|سياق الرحلة|المسار والمراكز|بيان المراد|توثيق النص)(?:\s|[:：\-–—]|$)/.test(t)) {
    return true;
  }
  return false;
}

function _extractUserTopicTitle(session) {
  const msgs = (session && Array.isArray(session.messages)) ? session.messages : [];
  const firstUser = msgs.find((m) => m && m.role === 'user' && String(m.content || '').trim() && !String(m.content).trim().startsWith('🔒 أقفل جلسة المناقشة'));
  if (!firstUser) return '';
  let txt = String(firstUser.content || '')
    .replace(/📁\s*\[ملف مرفق[\s\S]*?\]/g, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[*_`#>]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!txt) return '';
  if (txt.length > 72) {
    const cut = txt.slice(0, 72);
    const sp = cut.lastIndexOf(' ');
    txt = (sp > 40 ? cut.slice(0, sp) : cut) + '…';
  }
  return txt;
}

function resolveChatDisplayTitle(session) {
  if (!session) return 'محادثة جديدة';
  const stored = String(session.title || '').trim();
  const storedIsGeneric = _isGenericResearchHeading(stored);

  // إن كان للعنوان المخزّن موضوع واضح غير عام وليس مسودة مؤقتة من أول 35 حرفًا
  if (stored && !storedIsGeneric && !session.titleAuto) return stored;

  // 1) استخراج عنوان البحث الحقيقي (<h1> أو # عنوان رئيسي غير هيكلي) من أول إجابة رئيسة
  const msgs = Array.isArray(session.messages) ? session.messages : [];
  const firstMainAsst = msgs.find((m) => m && m.role === 'assistant'
    && !m.selection_research && m.stage !== 'discussion' && (m.stage !== 'final' || m.approved_as_final)
    && String(m.content || '').trim() && !String(m.content).startsWith('⚠️ تعذر'));
  if (firstMainAsst) {
    const draftTitle = extractDraftTitle(firstMainAsst.content);
    if (draftTitle && !_isGenericResearchHeading(draftTitle)) {
      return draftTitle;
    }
  }

  // إن كان العنوان المخزّن واضحًا (حتى لو وُسم titleAuto سابقًا) نبقيه
  if (stored && !storedIsGeneric) return stored;

  // 2) موضوع سؤال الباحث الأول (واضح ومباشر للباحث)
  const userTopic = _extractUserTopicTitle(session);
  if (userTopic) return userTopic;

  return stored || 'محادثة تراثية جديدة';
}

function filterChatHistorySidebar(query) {
  _chatHistoryFilterQuery = String(query || '');
  const clearBtn = document.getElementById('chatHistoryFilterClear');
  if (clearBtn) clearBtn.style.display = _chatHistoryFilterQuery.trim() ? 'inline-block' : 'none';
  renderChatHistorySidebar();
}

function clearChatHistoryFilter() {
  _chatHistoryFilterQuery = '';
  const inp = document.getElementById('chatHistoryFilterInput');
  if (inp) { inp.value = ''; inp.focus(); }
  const clearBtn = document.getElementById('chatHistoryFilterClear');
  if (clearBtn) clearBtn.style.display = 'none';
  renderChatHistorySidebar();
}

// عرض قائمة المحادثات في الشريط الجانبي
function renderChatHistorySidebar() {
  const container = document.getElementById('chatHistoryList');
  const countBadge = document.getElementById('chatSessionsCountBadge');
  const qNorm = _normChatFilterText(_chatHistoryFilterQuery);

  const visibleSessions = qNorm
    ? chatSessions.filter((sess) => {
        const displayTitle = resolveChatDisplayTitle(sess);
        const userTopic = _extractUserTopicTitle(sess);
        const hay = _normChatFilterText(`${displayTitle} ${sess.title || ''} ${userTopic}`);
        return hay.includes(qNorm);
      })
    : chatSessions;

  if (countBadge) {
    countBadge.textContent = qNorm ? `${visibleSessions.length}/${chatSessions.length}` : String(chatSessions.length);
  }

  if (!container) return;

  if (!visibleSessions.length && qNorm) {
    container.innerHTML = `<div class="chat-history-empty-filter">لا توجد محادثة مطابقة لـ «${escapeHtml(_chatHistoryFilterQuery.trim())}»</div>`;
    return;
  }

  container.innerHTML = visibleSessions.map(sess => {
    const isActive = sess.id === activeSessionId;
    const displayTitle = resolveChatDisplayTitle(sess);
    return `
      <div class="history-item ${isActive ? 'active' : ''}" onclick="selectChatSession('${sess.id}')" title="${escapeHtml(displayTitle)}">
        <span style="overflow: hidden; text-overflow: ellipsis;">${escapeHtml(displayTitle)}</span>
        <span class="history-item-actions">
          <button type="button" class="history-share-btn" data-share-kind="chat" data-share-id="${escapeHtml(sess.id)}" data-share-label="${escapeHtml(displayTitle)}" title="مشاركة">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>
          </button>
          <button onclick="deleteChatSession(event, '${sess.id}')" style="background: transparent; border: none; color: var(--text-light); cursor: pointer; padding: 2px 4px;" title="حذف">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>
          </button>
        </span>
      </div>
    `;
  }).join('');
}

// اختيار جلسة من الشريط الجانبي
async function revealSharedChat(itemId) {
  switchMainTab('chat');
  try {
    const res = await fetch('/api/chats');
    if (res.ok) {
      const data = await res.json();
      chatSessions = normalizeChatSessions(data.sessions);
    }
  } catch (err) {
    console.error(err);
  }
  if (!chatSessions.some(item => item.id === itemId)) return;
  selectChatSession(itemId);
}

function chatShareSafeName(title, fallback) {
  const raw = String(title || fallback || 'محادثة').replace(/[\\/:*?"<>|]/g, ' ').replace(/\s+/g, ' ').trim();
  return (raw || fallback || 'محادثة').slice(0, 80);
}

function buildChatSharePayload(sessionId, messageIndex, label) {
  const session = chatSessions.find(item => item.id === sessionId);
  if (!session) return null;
  let chat = session;
  let title = label || session.title || 'المحادثة';
  if (Number.isInteger(messageIndex) && session.messages[messageIndex]) {
    const message = session.messages[messageIndex];
    title = label || (typeof chatMessagePaperTitle === 'function' ? chatMessagePaperTitle(message, session) : session.title) || 'إجابة';
    chat = {
      id: session.id,
      title,
      createdAt: new Date().toISOString(),
      messages: [message],
      shared_answer: true
    };
  }
  const lines = [title, ''];
  (chat.messages || []).forEach((msg) => {
    if (!msg || typeof msg.content !== 'string') return;
    lines.push(msg.role === 'user' ? 'السائل:' : 'المغني:');
    lines.push(msg.content);
    lines.push('');
  });
  const payload = {
    export_version: '1.0',
    exported_at: new Date().toISOString(),
    type: 'almojtahed_chat',
    chat
  };
  const prefix = chat.shared_answer ? 'answer' : 'chat';
  const file = new File(
    [JSON.stringify(payload, null, 2)],
    `${chatShareSafeName(title, prefix)}.json`,
    { type: 'application/json' }
  );
  return { title, text: lines.join('\n').trim(), files: [file] };
}
window.buildChatSharePayload = buildChatSharePayload;

function exportChatSessionFile(sessionId, messageIndex) {
  const session = chatSessions.find(item => item.id === sessionId);
  if (!session) {
    showToast('المحادثة غير موجودة لحفظها', true);
    return false;
  }
  let chat = session;
  if (Number.isInteger(messageIndex) && session.messages[messageIndex]) {
    const message = session.messages[messageIndex];
    chat = {
      id: session.id,
      title: chatMessagePaperTitle(message, session),
      createdAt: new Date().toISOString(),
      messages: [message],
      shared_answer: true,
      research_register: session.research_register || undefined
    };
  }
  const payload = {
    export_version: '1.0',
    exported_at: new Date().toISOString(),
    type: 'almojtahed_chat',
    chat: chat
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const link = document.createElement('a');
  const safeId = String(session.id || 'chat').replace(/[^a-zA-Z0-9_-]/g, '_');
  link.href = URL.createObjectURL(blob);
  link.download = `${chat.shared_answer ? 'answer' : 'chat'}_${safeId}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 120000);
  showToast(chat.shared_answer ? 'تم حفظ الإجابة في جهازك' : 'تم حفظ المحادثة في جهازك');
  return true;
}

function importedChatSessions(data) {
  if (!data || typeof data !== 'object') return [];
  if (data.type === 'almojtahed_chat' && data.chat) return [data.chat];
  if (Array.isArray(data.sessions)) return data.sessions;
  if (Array.isArray(data)) return data;
  if (Array.isArray(data.messages)) return [data];
  return [];
}

function importChatSessionFile(input) {
  const file = input && input.files && input.files[0];
  if (input) input.value = '';
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    let data;
    try {
      data = JSON.parse(String(reader.result || ''));
    } catch (err) {
      showToast('الملف ليس محادثة صالحة');
      return;
    }
    const found = importedChatSessions(data).map(session => {
      const messages = Array.isArray(session.messages)
        ? session.messages.filter(message => message && (message.role === 'user' || message.role === 'assistant') && typeof message.content === 'string')
        : [];
      return {
        title: String(session.title || '').trim(),
        createdAt: session.createdAt || new Date().toISOString(),
        messages,
        research_register: (session.research_register && typeof session.research_register === 'object')
          ? session.research_register : null
      };
    }).filter(session => session.messages.length);
    if (!found.length) {
      showToast('لم يُعثر على محادثة في الملف');
      return;
    }
    found.forEach(session => {
      const imported = {
        id: 'chat_' + Date.now() + '_' + Math.floor(Math.random() * 1000),
        title: session.title || 'محادثة مستوردة',
        createdAt: session.createdAt,
        messages: session.messages
      };
      if (session.research_register) {
        imported.research_register = Object.assign({}, session.research_register, { chat_id: imported.id });
      }
      chatSessions.unshift(imported);
      activeSessionId = imported.id;
    });
    saveChatSessions();
    renderChatHistorySidebar();
    renderSessionMessages(activeSessionId);
    if (typeof switchMainTab === 'function') switchMainTab('chat');
    showToast(found.length > 1 ? `تم استيراد ${found.length} محادثات` : 'تم استيراد المحادثة');
  };
  reader.readAsText(file);
}

function shareActiveChat() {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session) {
    showToast('اختر محادثة أولاً');
    return;
  }
  openSharePicker('chat', session.id, session.title || 'المحادثة');
}

function selectChatSession(id) {
  if (activeSessionId !== id && typeof closeRiskRegisterOverlay === 'function') closeRiskRegisterOverlay();
  activeSessionId = id;
  renderChatHistorySidebar();
  renderSessionMessages(id);
}

// حذف جلسة محادثة
async function deleteChatSession(e, id) {
  if (e) e.stopPropagation();
  const session = chatSessions.find(s => s.id === id);
  const title = session ? session.title : 'هذه الجلسة';

  const confirmed = await showConfirmDialog({
    title: 'حذف جلسة المحادثة',
    message: `هل تود حذف محادثة «${title}» نهائياً؟`,
    confirmText: 'نعم، احذف',
    cancelText: 'إلغاء',
    danger: true,
    icon: 'trash-2'
  });
  if (!confirmed) return;

  chatSessions = chatSessions.filter(s => s.id !== id);
  if (chatSessions.length === 0) {
    createNewChatSession();
  } else {
    if (activeSessionId === id) {
      activeSessionId = chatSessions[0].id;
    }
    saveChatSessions();
    renderChatHistorySidebar();
    renderSessionMessages(activeSessionId);
  }
}

function persistChatSessionsNow() {
  return fetch('/api/chats', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sessions: chatSessions })
  }).then(res => {
    if (!res.ok) throw new Error('تعذر حفظ المحادثات');
  }).catch(err => {
    console.error('Failed to save chats:', err);
  });
}

function saveChatSessions() {
  clearTimeout(chatSaveTimer);
  chatSaveTimer = setTimeout(persistChatSessionsNow, 250);
}

window.addEventListener('pagehide', () => {
  if (chatSaveTimer) {
    clearTimeout(chatSaveTimer);
    chatSaveTimer = null;
    try {
      fetch('/api/chats', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sessions: chatSessions }),
        keepalive: true
      });
    } catch (e) {}
  }
});

function arabicDuration(ms) {
  const digits = '٠١٢٣٤٥٦٧٨٩';
  const toArabic = (value) => String(value).replace(/\d/g, (digit) => digits[digit]);
  const total = Math.max(1, Math.round((ms || 0) / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  if (minutes > 0) return `${toArabic(minutes)} د ${toArabic(seconds)} ث`;
  return `${toArabic(seconds)} ث`;
}

function _formatArabicInt(n) {
  const num = Math.max(0, Math.round(Number(n) || 0));
  try {
    return num.toLocaleString('ar-EG');
  } catch (_) {
    const digits = '٠١٢٣٤٥٦٧٨٩';
    return String(num).replace(/\d/g, (d) => digits[d]);
  }
}

function _stripToCleanWords(raw) {
  const txt = String(raw || '')
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<sup\b[^>]*>[\s\S]*?<\/sup>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;|&#160;/gi, ' ')
    .replace(/&[a-z#0-9]+;/gi, ' ')
    .replace(/[#*_`~|>[\](){}«»"“”'‘’؛،,:;.!?؟\-–—\/\\=+]+/g, ' ')
    .trim();
  if (!txt) return 0;
  return txt.split(/\s+/).filter((w) => w && !/^[\d٠-٩۰-۹]+$/.test(w)).length;
}

function _computeMessageWordCounts(msg) {
  if (!msg || !msg.content) return { total: 0, prose: 0 };
  const raw = String(msg.content || '');
  const total = _stripToCleanWords(raw);
  const auditProse = Number(msg.research_audit && msg.research_audit.metrics && msg.research_audit.metrics.prose_words);
  if (auditProse > 0) {
    return { total: Math.max(total, auditProse), prose: auditProse };
  }
  const hasFnList = /<li[^>]*\bid=["']fn\d+["']/i.test(raw);
  if (hasFnList) {
    const bodyOnly = raw.replace(/<ol\b[^>]*>[\s\S]*?<li[^>]*\bid=["']fn\d+["'][\s\S]*?<\/ol>/gi, ' ');
    const prose = _stripToCleanWords(bodyOnly);
    return { total, prose: prose > 0 ? prose : total };
  }
  return { total, prose: total };
}

function _computeMessageCostInfo(msg) {
  if (!msg) return null;
  if (typeof msg.cost_usd === 'number' && msg.cost_usd > 0) {
    const tots = (msg.request_trace && msg.request_trace.totals) || {};
    return {
      usd: msg.cost_usd,
      estimated: !!(tots && tots.cost_estimated),
      tokens: Number(tots.total_tokens) || 0,
    };
  }
  if (msg.request_trace && typeof _ltComputeTraceCost === 'function') {
    const info = _ltComputeTraceCost(msg.request_trace);
    const tots = msg.request_trace.totals || {};
    const toks = Number(tots.total_tokens) || 0;
    if (info && (info.usd > 0 || toks > 0)) {
      return {
        usd: Number(info.usd) || 0,
        estimated: !!info.estimated,
        tokens: toks,
      };
    }
  }
  return null;
}

function _formatResearchCostPill(costInfo) {
  if (!costInfo) return null;
  const usd = Number(costInfo.usd) || 0;
  const sar = usd * 3.75;
  const usdShort = usd >= 0.01 ? `$${usd.toFixed(2)}` : (usd >= 0.0001 ? `$${usd.toFixed(4)}` : (usd > 0 ? '< $0.0001' : '$0.00'));
  const sarShort = sar >= 0.01 ? `${sar.toFixed(2)} ر.س` : (sar > 0 ? `${sar.toFixed(4)} ر.س` : '0.00 ر.س');
  const estSuffix = costInfo.estimated ? ' (تقديري)' : '';
  const usdFull = usd > 0 ? `$${usd.toFixed(4)}` : '$0.0000';
  const tokPart = costInfo.tokens > 0 ? ` · ${_formatArabicInt(costInfo.tokens)} توكن` : '';
  return {
    text: `${usdShort} (${sarShort})${estSuffix}`,
    title: `${costInfo.estimated ? 'كلفة تقديرية' : 'الكلفة الفعلية للبحث'}: ${usdFull} · ${sarShort}${tokPart}`,
  };
}

function startChatAnswerClock(bubble) {
  const started = Date.now();
  let stopped = false;
  const slot = document.createElement('div');
  slot.className = 'chat-answer-clock';
  slot.textContent = arabicDuration(0);
  const host = bubble && bubble.querySelector('.message-content');
  if (host) host.appendChild(slot);
  const timer = setInterval(() => {
    slot.textContent = arabicDuration(Date.now() - started);
  }, 1000);
  return () => {
    if (stopped) return Date.now() - started;
    stopped = true;
    clearInterval(timer);
    return Date.now() - started;
  };
}

function chatMessagePaperTitle(msg, session) {
  const heading = String(msg && msg.content || '').match(/^#{1,3}\s+([^\n]+)/);
  const made = heading && heading[1].replace(/[*_`]/g, '').trim();
  if (msg && msg.selection_research) return made || 'تعليق وشرح مختصر';
  return (session && session.title) || 'دراسة وتحقيق بحثي - منظومة المغني';
}

function scrollChatMessageTop(idx) {
  const message = document.getElementById(`chatMsg${idx}`);
  const scroller = document.getElementById('chatMessagesContainer');
  if (!message || !scroller) return;
  scroller.scrollTo({ top: message.offsetTop, behavior: 'smooth' });
}

// =============================================================================
// 🧵 خط زمني لإجابات الشات على يمين منطقة الرسائل: خط طولي عليه نقطة
// عند رأس كل إجابة، وبجوار كل نقطة مستطيل صغير وسطه عنوان يدل على نوع
// هذه الإجابة بعينه لا رقمها: أول إجابة بحثية «مسودة»، والحوار النصي
// اللاحق مع النموذج «مناقشة»، وإقفال المناقشة «إجابة معتمدة»، وكل
// منتج مطلوب بذاته له عنوانه: بودكاست، عرض شرائح، تلخيص صوتي، تعليق
// صوتي، تشجير مصوّر، تشجير نصي، جدول، رسم بياني، خارطة... والمنتجات
// الملحقة بالإجابة المعتمدة (ملخصها الصوتي وبودكاستها وعرضها) لها
// نقاطها الخاصة تنقل إلى بطاقة المنتج داخل الإجابة نفسها.
// الإقفال مختوم على الرسالة عند توليده (stage)، وللجلسات القديمة
// يُستنتج: الجواب التالي لرسالة الإقفال 🔒 إجابة معتمدة حتمًا.
// =============================================================================
function chatAnswerStages(session) {
  const out = [];
  if (!session || !Array.isArray(session.messages)) return out;
  const shortLine = (s, n) => String(s || '').replace(/[#>*`_]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, n || 70);
  let mainSeen = false;
  let prevFinalize = false;
  let lastUserText = '';
  session.messages.forEach((msg, idx) => {
    if (!msg) return;
    if (msg.role === 'user') {
      if (String(msg.content || '').startsWith('🔒 أقفل جلسة المناقشة')) prevFinalize = true;
      else lastUserText = String(msg.content || '');
      return;
    }
    if (msg.role !== 'assistant') return;
    if (idx === 0 && typeof isStoredOpening === 'function' && isStoredOpening(msg)) return;
    const text = String(msg.content || '');
    const gk = String(msg.graph_kind || '');
    const hasAudio = !!(msg.audio_summary && msg.audio_summary.url);
    const hasPodcast = !!(msg.podcast && msg.podcast.url);
    const hasPres = !!(msg.presentation && msg.presentation.url);
    const hasTreeSet = Array.isArray(msg.tree_set) && msg.tree_set.length > 0;
    const hasTreeImgs = Array.isArray(msg.tree_images) && msg.tree_images.length > 0;
    if (!text.trim() && !hasAudio && !hasPodcast && !hasPres && !hasTreeSet && !hasTreeImgs) { prevFinalize = false; return; }
    if (text.startsWith('⚠️ تعذر')) { prevFinalize = false; return; }
    // رسالة منتج مستقلة بذاتها (من «تشجير ووسائط» أو أزرار الجدولة
    // والرسم والخرائط أو تشجير مباشر): عنوانها هو نوع المنتج المطلوب
    const isDedicated = gk.startsWith('smart:') || gk.startsWith('graph_')
      || !!msg.table_request || !!msg.chart_kind || !!msg.map_kind || !!msg.tool_applied;
    if (isDedicated) {
      if (hasTreeImgs || gk === 'smart:imaged') {
        const titles = (msg.tree_images || []).map((t) => t.title).filter(Boolean).join('، ');
        out.push({ idx, kind: 'treeimg', label: 'تشجير مصوّر', detail: titles, anchor: '.smart-trees-grid' });
      } else if (gk === 'smart:slides' || (hasPres && gk.startsWith('smart:'))) {
        out.push({ idx, kind: 'slides', label: 'عرض شرائح', detail: (msg.presentation && msg.presentation.title) || '', anchor: '.chat-presentation' });
      } else if (gk === 'smart:voice' || (hasAudio && gk.startsWith('smart:'))) {
        out.push({ idx, kind: 'voice', label: 'تعليق صوتي', detail: (msg.audio_summary && msg.audio_summary.title) || '', anchor: '.chat-audio-summary' });
      } else if (hasTreeSet || gk === 'smart:multi' || gk.startsWith('graph_') || gk.startsWith('smart:')) {
        const titles = (msg.tree_set || []).map((t) => t.title).filter(Boolean).join('، ');
        out.push({ idx, kind: 'treetext', label: 'تشجير نصي', detail: titles, anchor: '.smart-trees-grid' });
      } else if (msg.table_request) {
        out.push({ idx, kind: 'table', label: 'جدول' });
      } else if (msg.chart_kind === 'smart3d') {
        out.push({ idx, kind: 'chart', label: 'رسم ثلاثي الأبعاد' });
      } else if (msg.chart_kind) {
        out.push({ idx, kind: 'chart', label: 'رسم بياني' });
      } else if (msg.map_kind) {
        out.push({ idx, kind: 'map', label: 'خارطة' });
      } else if (msg.tool_applied) {
        out.push({ idx, kind: 'tool', label: 'ناتج أداة' });
      }
      prevFinalize = false;
      return;
    }
    // إجابة نصية رئيسة: مرحلتها في سير البحث والحوار
    const heading = shortLine((text.match(/^#{1,3}\s+([^\n]+)/) || [])[1] || text.split('\n')[0], 70);
    if (msg.merged_from_compare) {
      mainSeen = true;
      out.push({ idx, kind: 'merge', label: 'دمج', detail: heading });
    } else if (msg.research_closed) {
      mainSeen = true;
      out.push({ idx, kind: 'final', label: 'إغلاق البحث', detail: heading });
    } else if (msg.stage === 'final' || prevFinalize) {
      mainSeen = true;
      out.push({ idx, kind: 'final', label: msg.approved_as_final ? 'النسخة النهائية' : 'إجابة معتمدة', detail: heading });
    } else if (msg.selection_research) {
      const kind = (typeof SELECTION_RESEARCH_KINDS !== 'undefined')
        ? SELECTION_RESEARCH_KINDS.find((k) => k.id === msg.selection_research) : null;
      out.push({ idx, kind: 'brief', label: 'تعليق مختصر', detail: kind ? kind.label : '' });
    } else if (msg.is_amendment_reply) {
      out.push({ idx, kind: 'amendment', label: 'استدراك', detail: heading });
    } else if (msg.is_comparison_reply || (msg.critical_comparison && msg.critical_comparison.status === 'ok' && /^مقارن/.test(heading))) {
      out.push({ idx, kind: 'compare', label: 'مقارنة', detail: heading });
    } else if (msg.regenerated) {
      out.push({ idx, kind: 'regenerated', label: 'إعادة توليد', detail: heading });
    } else if (!mainSeen) {
      // أول إجابة في الجلسة هي المسودة، وما بعدها حوار نصي مع النموذج
      mainSeen = true;
      out.push({ idx, kind: 'draft', label: 'مسودة', detail: heading });
    } else {
      out.push({ idx, kind: 'discussion', label: 'مناقشة', detail: shortLine(lastUserText, 70) || heading });
    }
    // منتجات ملحقة بهذه الإجابة: نقطة لكل منتج بعنوانه تنقل إلى بطاقته
    if (hasAudio) out.push({ idx, kind: 'audio', label: 'تلخيص صوتي', detail: (msg.audio_summary && msg.audio_summary.title) || '', anchor: '.chat-audio-summary:not(.chat-podcast):not(.chat-presentation)' });
    if (hasPodcast) out.push({ idx, kind: 'podcast', label: 'بودكاست', detail: (msg.podcast && msg.podcast.title) || '', anchor: '.chat-podcast' });
    if (hasPres) out.push({ idx, kind: 'slides', label: 'عرض شرائح', detail: (msg.presentation && msg.presentation.title) || '', anchor: '.chat-presentation' });
    if (hasTreeSet) out.push({ idx, kind: 'treetext', label: 'تشجير نصي', detail: (msg.tree_set || []).map((t) => t.title).filter(Boolean).join('، '), anchor: '.smart-trees-grid' });
    if (hasTreeImgs) out.push({ idx, kind: 'treeimg', label: 'تشجير مصوّر', detail: (msg.tree_images || []).map((t) => t.title).filter(Boolean).join('، '), anchor: '.smart-trees-grid' });
    prevFinalize = false;
  });
  return out;
}

/* الإجابة المعتمدة أو المدمجة المحكمة — طباعتها بلا وسم،
   وما عداها يُطبع «طباعة مسودة» موسومًا مسودة في الورقة نفسها */
function isFinalApprovedAnswer(session, idx) {
  return chatAnswerStages(session).some((s) => s.idx === idx && (s.kind === 'final' || s.kind === 'merge'));
}

/* هل تصلح هذه الرسالة لاعتمادها مباشرةً كنسخة نهائية من تبويب المحادثات؟ */
function canApproveDraftAsFinal(msg, stageKind) {
  if (!msg || msg.role !== 'assistant') return false;
  if (stageKind === 'final' || stageKind === 'merge') return false;
  if (msg.research_closed || msg.merged_from_compare || msg.approved_as_final) return false;
  if (msg.is_amendment_reply || msg.selection_research) return false;
  const txt = String(msg.content || '').trim();
  if (!txt || txt.startsWith('⚠️ تعذر')) return false;
  if (stageKind === 'draft' || stageKind === 'regenerated') return true;
  if (stageKind === 'discussion' && txt.length >= 250) return true;
  return false;
}

/* اعتماد مسودة البحث في تبويب المحادثات وجعلها النسخة النهائية مباشرةً */
function approveDraftAsFinal(idx) {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session || !Array.isArray(session.messages) || !session.messages[idx]) return;
  const msg = session.messages[idx];
  if (msg.role !== 'assistant') return;
  if (msg.prev_stage === undefined) {
    msg.prev_stage = (typeof msg.stage === 'string') ? msg.stage : '';
  }
  msg.stage = 'final';
  msg.approved_as_final = true;
  msg.approved_at = new Date().toISOString();
  if (typeof discussionState === 'function' && typeof setDiscussionState === 'function' && discussionState(session.id) === 'open') {
    setDiscussionState(session.id, 'closed');
  }
  if (typeof saveChatSessions === 'function') saveChatSessions();
  if (typeof persistChatSessionsNow === 'function') persistChatSessionsNow();
  renderSessionMessages(activeSessionId);
  if (typeof renderChatHistorySidebar === 'function') renderChatHistorySidebar();
  if (typeof showToast === 'function') {
    showToast('✅ تم اعتماد المسودة كنسخة نهائية — أصبحت الطباعة بلا وسم مسودة، وتوفّر الملخص الصوتي والبودكاست', 4500);
  }
}

/* إلغاء الاعتماد وإرجاع النسخة المعتمدة يدويًا إلى حالة المسودة */
function unapproveFinalDraft(idx) {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session || !Array.isArray(session.messages) || !session.messages[idx]) return;
  const msg = session.messages[idx];
  if (msg.role !== 'assistant') return;
  if (msg.prev_stage) {
    msg.stage = msg.prev_stage;
  } else {
    delete msg.stage;
  }
  delete msg.approved_as_final;
  delete msg.approved_at;
  delete msg.prev_stage;
  if (typeof saveChatSessions === 'function') saveChatSessions();
  if (typeof persistChatSessionsNow === 'function') persistChatSessionsNow();
  renderSessionMessages(activeSessionId);
  if (typeof renderChatHistorySidebar === 'function') renderChatHistorySidebar();
  if (typeof showToast === 'function') {
    showToast('↩️ تم إلغاء الاعتماد وإرجاع الإجابة إلى حالة المسودة', 3000);
  }
}
window.canApproveDraftAsFinal = canApproveDraftAsFinal;
window.approveDraftAsFinal = approveDraftAsFinal;
window.unapproveFinalDraft = unapproveFinalDraft;

function scrollToChatAnswer(idx, anchor) {
  const scroller = document.getElementById('chatMessagesContainer');
  const msg = document.getElementById(`chatMsg${idx}`);
  if (!scroller || !msg) return;
  // نقطة منتج ملحق تنقل إلى بطاقة المنتج داخل الإجابة، ونقطة الإجابة
  // نفسها تنقل إلى رأسها
  const target = (anchor && msg.querySelector(anchor)) || msg;
  const cRect = scroller.getBoundingClientRect();
  const top = scroller.scrollTop + target.getBoundingClientRect().top - cRect.top - 8;
  scroller.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
  msg.classList.remove('chat-timeline-flash');
  void msg.offsetWidth;
  msg.classList.add('chat-timeline-flash');
  setTimeout(() => msg.classList.remove('chat-timeline-flash'), 1700);
}

let _chatTlRaf = 0;
function scheduleChatTimeline() {
  if (_chatTlRaf) return;
  _chatTlRaf = requestAnimationFrame(() => { _chatTlRaf = 0; positionChatTimeline(); });
}

function buildChatTimeline(sessionArg) {
  const container = document.getElementById('chatMessagesContainer');
  const main = container && container.closest('.chat-main');
  if (!container || !main) return;
  let rail = document.getElementById('chatTimeline');
  if (!rail) {
    rail = document.createElement('div');
    rail.id = 'chatTimeline';
    rail.className = 'chat-timeline';
    rail.innerHTML = '<div class="chat-timeline-hotzone" title="مراحل الإجابات"></div>'
      + '<div class="chat-timeline-hint"></div>'
      + '<div class="chat-timeline-panel"><div class="chat-timeline-line"></div></div>';
    main.appendChild(rail);
    container.addEventListener('scroll', scheduleChatTimeline, { passive: true });
    window.addEventListener('resize', scheduleChatTimeline);
    // منطقة التمرير اليمنى لا تحجب عجلة الفأرة عن الرسائل، ولمسها
    // ينقر فيفتح اللوحة (للأجهزة اللمسية بلا تمرير فأرة)
    const hot = rail.querySelector('.chat-timeline-hotzone');
    hot.addEventListener('wheel', (e) => { container.scrollTop += e.deltaY; }, { passive: true });
    hot.addEventListener('click', () => rail.classList.toggle('is-open'));
  }
  const panel = rail.querySelector('.chat-timeline-panel');
  const session = sessionArg
    || ((typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null);
  const stages = chatAnswerStages(session);
  // إضافة نقطة «مقارنة» في قائمة الانتقال السريع عند وجود مقارنة تحكيمية محفوظة لهذه الجلسة (v1.15.44)
  let hasSavedCompare = false;
  if (session) {
    if (typeof hasSavedResearchComparison === 'function') {
      hasSavedCompare = hasSavedResearchComparison(session);
    } else if (session.research_comparisons && typeof session.research_comparisons === 'object') {
      hasSavedCompare = Object.keys(session.research_comparisons).length > 0;
    }
  }
  if (hasSavedCompare && !stages.some((st) => st.kind === 'compare')) {
    const mergePos = stages.findIndex((st) => st.kind === 'merge');
    const cmpItem = { idx: -1, kind: 'compare', label: 'مقارنة', detail: 'عرض تقرير المقارنة التحكيمية المحفوظ', action: 'open_compare', chatId: session.id };
    if (mergePos >= 0) stages.splice(mergePos, 0, cmpItem);
    else stages.push(cmpItem);
  }
  // تلميح خافت دائم: نقاط صغيرة بألوان المراحل تنبّه لوجود اللوحة
  const hint = rail.querySelector('.chat-timeline-hint');
  if (hint) {
    hint.innerHTML = '';
    stages.forEach((st) => {
      const i = document.createElement('i');
      i.className = `is-${st.kind}`;
      hint.appendChild(i);
    });
  }
  rail.querySelectorAll('.chat-timeline-item').forEach((n) => n.remove());
  if (!stages.length) { rail.style.display = 'none'; return; }
  rail.style.display = '';
  stages.forEach((st) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `chat-timeline-item is-${st.kind}`;
    btn.dataset.msgIdx = String(st.idx);
    if (st.action) btn.dataset.action = st.action;
    if (st.chatId) btn.dataset.chatId = st.chatId;
    if (st.anchor) btn.dataset.anchor = st.anchor;
    btn.title = `الانتقال إلى: ${st.label}${st.detail ? ` — ${st.detail}` : ''}`;
    const dot = document.createElement('span');
    dot.className = 'chat-timeline-dot';
    const chip = document.createElement('span');
    chip.className = 'chat-timeline-chip';
    chip.textContent = st.label;
    btn.appendChild(dot);
    btn.appendChild(chip);
    if (st.action === 'open_compare') {
      btn.addEventListener('click', () => {
        if (typeof openLatestSessionComparison === 'function') openLatestSessionComparison(st.chatId || '');
      });
    } else {
      btn.addEventListener('click', () => scrollToChatAnswer(st.idx, st.anchor || ''));
    }
    (panel || rail).appendChild(btn);
  });
  rail.dataset.activeIdx = '';
  positionChatTimeline();
}

function positionChatTimeline() {
  const container = document.getElementById('chatMessagesContainer');
  const rail = document.getElementById('chatTimeline');
  if (!container || !rail || rail.style.display === 'none') return;
  // اللوحة عائمة متمركزة عموديًا في منتصف منطقة الرسائل دائمًا
  rail.style.top = `${container.offsetTop}px`;
  rail.style.height = `${container.clientHeight}px`;
  const cRect = container.getBoundingClientRect();
  let activeItem = null;
  rail.querySelectorAll('.chat-timeline-item').forEach((item) => {
    if (item.dataset.action === 'open_compare') {
      item.style.display = '';
      return;
    }
    const msg = document.getElementById(`chatMsg${item.dataset.msgIdx}`);
    if (!msg) { item.style.display = 'none'; return; }
    item.style.display = '';
    // موضع النقطة بحسب بطاقة منتجها إن وجدت، وإلا رأس إجابتها
    const target = (item.dataset.anchor && msg.querySelector(item.dataset.anchor)) || msg;
    if (target.getBoundingClientRect().top - cRect.top <= 110) activeItem = item;
  });
  rail.querySelectorAll('.chat-timeline-item').forEach((item) => {
    item.classList.toggle('is-active', item === activeItem);
  });
  // عند كثرة المراحل تمرّر اللوحة داخليًا حتى يبقى الفعّال في وسطها
  const activeKey = activeItem ? `${activeItem.dataset.msgIdx}|${activeItem.dataset.anchor || ''}` : '';
  if (activeItem && rail.dataset.activeIdx !== activeKey) {
    rail.dataset.activeIdx = activeKey;
    const panel = rail.querySelector('.chat-timeline-panel');
    if (panel && panel.scrollHeight > panel.clientHeight) {
      const target = activeItem.offsetTop - panel.clientHeight / 2 + activeItem.clientHeight / 2;
      panel.scrollTop = Math.max(0, target);
    }
  }
}

function deleteChatMessage(idx) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session || !session.messages[idx]) return;
  let overlay = document.getElementById('chatDeleteOverlay');
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'chatDeleteOverlay';
    overlay.className = 'chat-delete-overlay';
    overlay.hidden = true;
    overlay.innerHTML = `
      <div class="chat-delete-panel" role="dialog" aria-modal="true" aria-labelledby="chatDeleteTitle">
        <div class="chat-delete-icon" aria-hidden="true">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/></svg>
        </div>
        <h3 id="chatDeleteTitle">حذف الإجابة</h3>
        <p>هل تريد حذف هذه الإجابة؟ لن تبقى في المحادثة بعد التأكيد.</p>
        <div class="chat-delete-actions">
          <button type="button" class="chat-delete-cancel" id="chatDeleteCancel">إلغاء</button>
          <button type="button" class="chat-delete-confirm" id="chatDeleteConfirm">حذف</button>
        </div>
      </div>
    `;
    overlay.addEventListener('click', (event) => {
      if (event.target.id === 'chatDeleteOverlay' || event.target.id === 'chatDeleteCancel') {
        overlay.hidden = true;
        return;
      }
      if (event.target.id !== 'chatDeleteConfirm') return;
      const target = Number(overlay.dataset.idx);
      overlay.hidden = true;
      const current = chatSessions.find(item => item.id === activeSessionId);
      if (!current || !current.messages[target]) return;
      current.messages.splice(target, 1);
      saveChatSessions();
      renderSessionMessages(activeSessionId, { keepPosition: true });
    });
    document.body.appendChild(overlay);
  }
  overlay.dataset.idx = String(idx);
  overlay.hidden = false;
}

function shareChatMessage(idx) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session || !session.messages[idx]) return;
  if (typeof openSharePicker !== 'function') return;
  openSharePicker('chat', session.id, chatMessagePaperTitle(session.messages[idx], session), { messageIndex: idx });
}

function toggleChatMessageTashkeel(idx) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  const msg = session && session.messages[idx];
  if (!msg) return;
  const marks = /[\u064B-\u065F\u0670\u06D6-\u06ED]/;
  if (msg.tashkeel_hidden && msg.vocalized_content) {
    msg.content = msg.vocalized_content;
    msg.tashkeel_hidden = false;
  } else {
    if (!marks.test(msg.content || '')) {
      if (typeof showToast === 'function') showToast('لا تشكيل في هذه الإجابة');
      return;
    }
    msg.vocalized_content = msg.content;
    msg.content = msg.content.replace(/[\u064B-\u065F\u0670\u06D6-\u06ED]/g, '');
    msg.tashkeel_hidden = true;
  }
  saveChatSessions();
  renderSessionMessages(activeSessionId, { keepPosition: true });
}

window.scrollChatMessageTop = scrollChatMessageTop;
window.deleteChatMessage = deleteChatMessage;
window.shareChatMessage = shareChatMessage;

const CHAT_REWRITE_LANGUAGES = [
  ['الإنجليزية', 'english'],
  ['الفرنسية', 'french'],
  ['الألمانية', 'german'],
  ['الإسبانية', 'spanish'],
  ['الإيطالية', 'italian'],
  ['البرتغالية', 'portuguese'],
  ['الروسية', 'russian'],
  ['التركية', 'turkish'],
  ['الفارسية', 'persian'],
  ['الأردية', 'urdu'],
  ['الهندية', 'hindi'],
  ['البنغالية', 'bengali'],
  ['الصينية', 'chinese'],
  ['اليابانية', 'japanese'],
  ['الكورية', 'korean'],
  ['الإندونيسية', 'indonesian'],
  ['الملايو', 'malay'],
  ['الهولندية', 'dutch'],
  ['السويدية', 'swedish'],
  ['النرويجية', 'norwegian'],
  ['الدنماركية', 'danish'],
  ['الفنلندية', 'finnish'],
  ['البولندية', 'polish'],
  ['التشيكية', 'czech'],
  ['المجرية', 'hungarian'],
  ['الرومانية', 'romanian'],
  ['اليونانية', 'greek'],
  ['اللاتينية', 'latin'],
  ['العبرية', 'hebrew'],
  ['الكردية', 'kurdish'],
  ['الأذربيجانية', 'azerbaijani'],
  ['الأوزبكية', 'uzbek'],
  ['البشتوية', 'pashto'],
  ['السواحيلية', 'swahili'],
  ['الهوسا', 'hausa'],
  ['الأمازيغية', 'tamazight'],
  ['التاميلية', 'tamil'],
  ['التايلندية', 'thai'],
  ['الفيتنامية', 'vietnamese'],
  ['الأوكرانية', 'ukrainian'],
  ['الصربية', 'serbian'],
  ['البوسنية', 'bosnian'],
  ['الألبانية', 'albanian']
];

let chatRewriteBusy = false;

function chatAnswerSourceText(msg) {
  if (!msg) return '';
  if (msg.tashkeel_hidden && msg.vocalized_content) return msg.vocalized_content;
  return msg.content || '';
}

async function rewriteChatAnswer(idx, mode, language) {
  if (chatRewriteBusy) {
    showToast('جارٍ معالجة إجابة حالياً');
    return;
  }
  const session = chatSessions.find(item => item.id === activeSessionId);
  const msg = session && session.messages[idx];
  if (!msg || msg.role === 'user') return;
  const source = chatAnswerSourceText(msg).trim();
  if (!source) {
    showToast('لا يوجد نص لاختصاره');
    return;
  }
  let keys = {};
  try { keys = readProviderKeys(); } catch (e) {}
  chatRewriteBusy = true;
  msg.rewriting = mode === 'translate' ? 'الترجمة' : 'الاختصار';
  renderSessionMessages(activeSessionId, { keepPosition: true });
  try {
    const res = await fetch('/api/chat/rewrite', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: source,
        mode,
        language: language || '',
        api_key: keys.openrouter || ''
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'تعذر الاختصار');
    msg.content = data.content;
    msg.vocalized_content = '';
    msg.tashkeel_hidden = false;
    if (data.model) msg.model = data.model;
    delete msg.rewriting;
    saveChatSessions();
    showToast(mode === 'translate' ? 'تمت الترجمة' : 'تم الاختصار');
  } catch (err) {
    showToast(err.message || 'تعذر الاختصار');
  } finally {
    chatRewriteBusy = false;
    delete msg.rewriting;
    renderSessionMessages(activeSessionId, { keepPosition: true });
  }
}

function abbreviateChatMessage(idx) {
  rewriteChatAnswer(idx, 'abbreviate', '');
}

function fillChatTranslateLanguages(query) {
  const select = document.getElementById('chatTranslateLanguage');
  if (!select) return;
  const q = String(query || '').trim().toLowerCase();
  const current = select.value;
  const rows = CHAT_REWRITE_LANGUAGES.filter(([ar, en]) => !q || ar.includes(q) || en.includes(q));
  select.innerHTML = rows.map(([ar]) => `<option value="${ar}">${ar}</option>`).join('');
  if (rows.some(([ar]) => ar === current)) select.value = current;
  else if (rows.length) select.selectedIndex = 0;
}

function openChatTranslatePicker(idx) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session || !session.messages[idx] || session.messages[idx].role === 'user') return;
  let overlay = document.getElementById('chatTranslateOverlay');
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'chatTranslateOverlay';
    overlay.className = 'chat-delete-overlay';
    overlay.hidden = true;
    overlay.innerHTML = `
      <div class="chat-delete-panel chat-translate-panel" role="dialog" aria-modal="true" aria-labelledby="chatTranslateTitle">
        <h3 id="chatTranslateTitle">ترجمة الإجابة</h3>
        <p>يُختصر النص ثم يُترجم إلى اللغة التي تختارها، من النص ومراجعه فقط.</p>
        <label class="chat-translate-label" for="chatTranslateFilter">تصفية اللغات</label>
        <input id="chatTranslateFilter" class="chat-translate-filter" type="text" placeholder="اكتب اسم اللغة" autocomplete="off">
        <label class="chat-translate-label" for="chatTranslateLanguage">اللغة</label>
        <select id="chatTranslateLanguage" class="chat-translate-select"></select>
        <div class="chat-delete-actions">
          <button type="button" class="chat-delete-cancel" id="chatTranslateCancel">إلغاء</button>
          <button type="button" class="chat-translate-confirm" id="chatTranslateConfirm">ترجمة</button>
        </div>
      </div>`;
    overlay.addEventListener('click', (event) => {
      if (event.target.id === 'chatTranslateOverlay' || event.target.id === 'chatTranslateCancel') {
        overlay.hidden = true;
      }
    });
    overlay.querySelector('#chatTranslateFilter').addEventListener('input', (event) => {
      fillChatTranslateLanguages(event.target.value);
    });
    overlay.querySelector('#chatTranslateConfirm').addEventListener('click', () => {
      const target = Number(overlay.dataset.idx);
      const language = overlay.querySelector('#chatTranslateLanguage').value;
      overlay.hidden = true;
      if (!language) {
        showToast('اختر لغة الترجمة');
        return;
      }
      rewriteChatAnswer(target, 'translate', language);
    });
    document.body.appendChild(overlay);
  }
  overlay.dataset.idx = String(idx);
  const filter = overlay.querySelector('#chatTranslateFilter');
  if (filter) filter.value = '';
  fillChatTranslateLanguages('');
  const select = overlay.querySelector('#chatTranslateLanguage');
  if (select && select.options.length) select.value = 'الإنجليزية';
  overlay.hidden = false;
  if (filter) filter.focus();
}

window.abbreviateChatMessage = abbreviateChatMessage;
window.openChatTranslatePicker = openChatTranslatePicker;
window.toggleChatMessageTashkeel = toggleChatMessageTashkeel;

// عرض رسائل الجلسة الحالية
function chatSourceBibliography(row, places) {
  const bits = [];
  if (row.title) bits.push(row.title);
  if (row.author) bits.push(row.death_year ? `${row.author} (ت: ${row.death_year} هـ)` : row.author);
  if (row.editor) bits.push(`المحقق: ${row.editor}`);
  if (row.edition) bits.push(`الطبعة: ${row.edition}`);
  if (row.publisher) bits.push(`الناشر: ${row.publisher}`);
  if (row.city) bits.push(`مدينة النشر: ${row.city}`);
  if (row.print_year) bits.push(`سنة الطبع: ${row.print_year}`);
  if (places && places.length) bits.push(places.join('؛ '));
  return bits.join('، ');
}

/* مفتاح الفرز الأبجدي العربي لعناوين المراجع: بلا تشكيل، وبتوحيد
   الهمزات والألف المقصورة والتاء المربوطة، وبتجاهل «ال» التعريف */
function biblioTitleSortKey(title) {
  return String(title || '').trim()
    .replace(/[ً-ٰٟ]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ى/g, 'ي')
    .replace(/ة/g, 'ه')
    .replace(/^[^ء-يA-Za-z0-9]+/, '')
    .replace(/^ال/, '')
    .trim();
}
function compareBiblioTitles(a, b) {
  return biblioTitleSortKey(a).localeCompare(biblioTitleSortKey(b), 'ar')
    || String(a || '').localeCompare(String(b || ''), 'ar');
}

function chatWitnessesHtml(msg, idx) {
  const rows = Array.isArray(msg.witnesses) ? msg.witnesses : [];
  if (!rows.length || msg.role === 'user') return '';
  // «تعليق وشرح مختصر»: لا قائمة مراجع تحت النتيجة — أرقام وبطاقة شاهد فقط
  if (msg.selection_research) return '';
  const groups = [];
  const index = new Map();
  rows.forEach((row, n) => {
    const key = String(row.book_id || row.rel_path || row.title || n);
    if (!index.has(key)) {
      index.set(key, groups.length);
      groups.push({ row, n, places: [] });
    }
    const place = [row.part ? `جـ ${row.part}` : '', row.page ? `ص ${row.page}` : ''].filter(Boolean).join(' ');
    const group = groups[index.get(key)];
    if (place && !group.places.includes(place)) group.places.push(place);
  });
  // ترتيب القائمة على الحروف الأبجدية بعناوين الكتب
  groups.sort((a, b) => compareBiblioTitles(a.row.title || a.row.author, b.row.title || b.row.author));
  const items = groups.map(({ row, n, places }) => `
      <li class="chat-source-item">
        <div class="chat-source-row">
          <span class="chat-source-text">${escapeHtml(chatSourceBibliography(row, places))}</span>
        </div>
      </li>`).join('');
  return `
    <section class="chat-source-list">
      <h3 class="chat-source-heading">قائمة المصادر والمراجع</h3>
      <ol>${items}</ol>
    </section>`;
}

function openChatWitness(msgIdx, rowIdx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const row = session && session.messages[msgIdx] && session.messages[msgIdx].witnesses
    ? session.messages[msgIdx].witnesses[rowIdx]
    : null;
  if (!row || typeof openBookReader !== 'function') return;
  openBookReader({
    rel_path: row.rel_path || '',
    book_id: row.book_id || '',
    book_title: row.title || '',
    part: row.part || '',
    page_num: parseInt(row.page, 10) || null,
    highlight: row.text || ''
  });
}

function verifyChatWitness(msgIdx, rowIdx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const row = session && session.messages[msgIdx] && session.messages[msgIdx].witnesses
    ? session.messages[msgIdx].witnesses[rowIdx]
    : null;
  if (!row || typeof openMcpLiteralVerify !== 'function') return;
  openMcpLiteralVerify({
    book: row.book_id ? `#${row.book_id}` : (row.title || ''),
    rel_path: row.rel_path || '',
    part: row.part || '',
    page: row.page || '',
    quote: row.text || ''
  });
}
window.verifyChatWitness = verifyChatWitness;

function citationNameWords(value) {
  return String(value || '')
    .replace(/[\u064B-\u065F\u0670\u0640]/g, '')
    .replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
    .split(/[^\u0600-\u06FF]+/)
    .filter(word => word.length >= 4 && !['ينظر', 'انظر', 'راجع', 'كتاب', 'المصدر', 'المرجع'].includes(word));
}

function attachStoredWitnesses(container) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !container) return;
  const western = (value) => String(value || '')
    .replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
    .replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d));
  const bindButton = (button, rows) => {
    // ختم خادمي موثّق (وسم cit-src قبل الزر يحمل رقم كتابه وموضعه):
    // مرجع التصفح هو الخادم وبوابة توثيقه لا قائمة الشواهد المستخرجة،
    // فلا يُحذف زرّه لغيابه عنها — بهذا الحذف كانت تُصمَت أختام الإغناءة
    // من الكتالوج (أغلب حواشي البحوث) وتبقى الحاشية بلا أيقونة تحقق.
    const prevSpan = button.previousElementSibling;
    if (prevSpan && (prevSpan.classList.contains('cit-src') || prevSpan.classList.contains('cit-unresolved'))
        && (prevSpan.getAttribute('data-book-id') || prevSpan.getAttribute('data-rel-path'))) return;
    const page = parseInt(western(button.getAttribute('data-page')), 10);
    const part = western(button.getAttribute('data-part') || '');
    const stampedId = button.getAttribute('data-book-id') || '';
    const stampedRel = button.getAttribute('data-rel-path') || '';
    if (stampedId || stampedRel) {
      // ختم قديم لا يطابق قائمة التوثيق الموثوقة يُلغى ويُعاد ربطه من نص الحاشية نفسه.
      const trusted = rows.some((item) => {
        const sameBook = (stampedId && String(item.book_id || '') === stampedId)
          || (stampedRel && String(item.rel_path || '') === stampedRel);
        if (!sameBook) return false;
        if (page && parseInt(item.page, 10) !== page) return false;
        if (part && item.part && String(parseInt(part, 10) || part) !== String(item.part)) return false;
        return true;
      });
      if (trusted) return;
      button.removeAttribute('data-book-id');
      button.removeAttribute('data-rel-path');
    }
    const stampedSpan = button.previousElementSibling && button.previousElementSibling.classList.contains('cit-src')
      ? button.previousElementSibling.textContent
      : '';
    // ربط يقيني فقط: العنوان كاملاً، أو بدايته المميزة. كلمة واحدة مشتركة
    // مثل «الرسالة» لا تربط، وما لم يُربط يقيناً يُزال زرّه فلا يفتح كتاباً مخمّناً.
    const generic = new Set(['التفسير', 'الحديث', 'الفقه', 'الشرح', 'الكتاب', 'الصحيح', 'السنن', 'التاريخ', 'الرساله', 'رساله', 'طبعه', 'الطبعه', 'ط', 'ت', 'تحقيق']);
    const buttonKey = citationNameWords(stampedSpan || button.getAttribute('data-book')).join(' ');
    const contentWords = buttonKey.split(' ').filter(word => word.length >= 3 && !generic.has(word));
    let best = null;
    let bestScore = 0;
    let tied = false;
    rows.forEach((item) => {
      if (page && parseInt(item.page, 10) !== page) return;
      if (part && item.part && String(parseInt(part, 10) || part) !== String(item.part)) return;
      const rowKey = citationNameWords(item.title).join(' ');
      if (!buttonKey || !rowKey) return;
      let score = 0;
      if (buttonKey === rowKey) score = 1000 + rowKey.length;
      else if (` ${buttonKey} `.includes(` ${rowKey} `)) score = 900 + rowKey.length;
      else if (rowKey.startsWith(buttonKey + ' ') && contentWords.length >= 2) score = 700 + buttonKey.length;
      else if (buttonKey.startsWith(rowKey + ' ')) score = 650 + rowKey.length;
      if (!score) return;
      if (score > bestScore) {
        best = item;
        bestScore = score;
        tied = false;
      } else if (score === bestScore && best && best !== item) {
        tied = true;
      }
    });
    if (tied || !best || !best.rel_path) {
      button.remove();
      return;
    }
    button.setAttribute('data-rel-path', best.rel_path);
    button.setAttribute('data-book-id', best.book_id || '');
    if (best.title) button.setAttribute('data-book', best.title);
    if (best.text && !button.getAttribute('data-quote')) {
      button.setAttribute('data-quote', String(best.text).slice(0, 180));
    }
  };
  container.querySelectorAll('.message-bubble.assistant').forEach((bubble) => {
    const idx = parseInt(String(bubble.id || '').replace('chatMsg', ''), 10);
    const rows = session.messages[idx] && session.messages[idx].witnesses;
    if (!Array.isArray(rows) || !rows.length) return;
    bubble.querySelectorAll('.btn-verify-citation, .btn-mcp-verify').forEach((button) => bindButton(button, rows));
  });
}
window.openChatWitness = openChatWitness;

// بطاقة الشاهد المنبثقة: تمرير الفأرة على رقم الحاشية في المتن يُظهر
// شاهدها المنقول (اسم الكتاب وجزؤه وصفحته وأول نص الصفحة) من ختم
// الحاشية نفسه، مع زر فتح الموضع في الكتاب — تحقق بلا نزول إلى آخر
// البحث ولا فتح للكتاب إلا عند القصد.
function attachFootnoteHover(container) {
  if (!container) return;
  // في نتائج «تعليق وشرح مختصر» قد يأتي رقم الإحالة نصًا عاديًا (١)
  // لا عنصر إحالة: يُغلَّف بعنصر مرتفع ليمرَّر عليه وتنبثق بطاقة
  // شاهده كما في سائر الإجابات
  container.querySelectorAll('.message-bubble.brief-comment .message-content').forEach((content) => {
    if (content.dataset.fnPlainWrapped === '1') return;
    content.dataset.fnPlainWrapped = '1';
    // حذف أي قسم مراجع/حواشٍ ختامي صاغه النموذج بنفسه مهما كانت
    // وسومه: العنوان وكل ما يليه حتى آخر النتيجة
    const refHeads = [];
    content.querySelectorAll('h1, h2, h3, h4, h5, h6, p, strong, b').forEach((h) => {
      const t = (h.textContent || '').trim();
      if (/^(?:📚\s*)?(?:قائمة\s+)?(?:المصادر والمراجع|المصادر|المراجع|الحواشي|ثبت المصادر والمراجع)\s*[:：]?$/.test(t)
        || /^(?:📚\s*)?(?:قائمة\s+)?(?:المصادر والمراجع|المصادر|المراجع|الحواشي)\s*[:：]\s*\S/.test(t)) {
        refHeads.push(h.closest('h1, h2, h3, h4, h5, h6, p') || h);
      }
    });
    refHeads.forEach((head) => {
      let node = head;
      while (node.parentElement && node.parentElement !== content
        && !(node.parentElement.classList && node.parentElement.classList.contains('chat-academic'))) {
        node = node.parentElement;
      }
      if (!node.parentElement) return;
      let n = node;
      while (n) {
        const nx = n.nextSibling;
        // توقف عند شريط أزرار الرسالة أو أي أداة مركّبة فلا يُبتلع
        if (n.nodeType === 1 && (n.classList.contains('applied-tool-mount')
          || n.querySelector('.btn-msg-export, .btn-user-msg-action, .applied-tool-mount'))) break;
        n.remove();
        n = nx;
      }
    });
    // وقائمة ختامية بلا عنوان إن كانت بنودها إحالات كتب صريحة —
    // أما قوائم تعريف الحواشي المختومة فتبقى مخفية لتعمل بطاقتها
    const tail = [...content.querySelectorAll('.chat-academic > ol, .chat-academic > ul, :scope > ol, :scope > ul')]
      .filter((list) => !list.classList.contains('chat-fn-list'));
    tail.forEach((list) => {
      const items = [...list.querySelectorAll(':scope > li')];
      if (items.length < 2) return;
      if (list.querySelector('.cit-src, .cit-unresolved, [id*="fn"]')) return;
      const cites = items.filter((li) => /\(\s*[\d٠-٩]+\s*[-/]\s*[\d٠-٩]+\s*\)|#\d{2,}/.test(li.textContent || '')).length;
      if (cites >= Math.ceil(items.length * 0.7)) list.remove();
    });
    // وكل أشكال تعريفات الحواشي الأخرى تُخفى ولا تُحذف — منها سطور
    // «(ن) انظر: …» العادية في آخر الجواب — فتبقى في البنية مصدرًا
    // لبطاقة الشاهد عند تمرير المؤشر على رقمها في المتن
    content.querySelectorAll('.chat-fn-list, .footnote-list, .footnote-line, .footnotes').forEach((el) => {
      el.style.display = 'none';
      el.dataset.fnHidden = '1';
    });
    content.querySelectorAll('p, li').forEach((el) => {
      if (el.closest('.chat-fn-list, .footnote-list')) return;
      const t = (el.textContent || '').trim();
      if (/^\(\s*[\d٠-٩]+\s*\)/.test(t)
        && /(انظر|ينظر|يُنظر|راجع|#\d|\(\s*[\d٠-٩]+\s*[-/]\s*[\d٠-٩]+\s*\)|ص\s*\(?\s*[\d٠-٩]+)/.test(t)) {
        el.style.display = 'none';
        el.dataset.fnHidden = '1';
      }
    });
    // وفواصل أفقية لم يبقَ بعدها إلا مخفيّ فلا معنى لبقائها ظاهرة
    content.querySelectorAll('hr').forEach((hr) => {
      let n = hr.nextElementSibling;
      let onlyHidden = true;
      while (n) {
        if (n.dataset.fnHidden !== '1' && n.style.display !== 'none') { onlyHidden = false; break; }
        n = n.nextElementSibling;
      }
      if (onlyHidden) hr.style.display = 'none';
    });
    const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT, {
      acceptNode: (node) => {
        if (!node.nodeValue || !/\(\s*[٠-٩\d]+\s*\)/.test(node.nodeValue)) return NodeFilter.FILTER_REJECT;
        if (node.parentElement.closest('.chat-fn-list, .footnote-list, .footnote-line, a, sup, button')) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    const textNodes = [];
    while (walker.nextNode()) textNodes.push(walker.currentNode);
    textNodes.forEach((node) => {
      const frag = document.createDocumentFragment();
      node.nodeValue.split(/(\(\s*[٠-٩\d]+\s*\))/g).forEach((part) => {
        if (/^\(\s*[٠-٩\d]+\s*\)$/.test(part)) {
          const sup = document.createElement('sup');
          sup.className = 'fn-plain-ref';
          sup.textContent = part;
          frag.appendChild(sup);
        } else {
          frag.appendChild(document.createTextNode(part));
        }
      });
      node.replaceWith(frag);
    });
  });
  if (container.dataset.fnHoverBound === '1') return;
  container.dataset.fnHoverBound = '1';
  let card = document.getElementById('fnHoverCard');
  if (!card) {
    card = document.createElement('div');
    card.id = 'fnHoverCard';
    card.className = 'fn-hover-card';
    card.hidden = true;
    document.body.appendChild(card);
  }
  const western = (v) => String(v || '')
    .replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
    .replace(/[۰-۹]/g, (d) => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
    .replace(/\D/g, '');
  const arabic = (v) => String(v || '').replace(/\d/g, (d) => '٠١٢٣٤٥٦٧٨٩'[+d]);
  let hideTimer = 0;
  let currentMarker = null;

  const hide = () => { card.hidden = true; currentMarker = null; };
  const scheduleHide = () => { clearTimeout(hideTimer); hideTimer = setTimeout(hide, 260); };

  function markerOf(node) {
    const el = node && node.closest ? node.closest('sup, a.chat-fn-ref') : null;
    if (!el || el.classList.contains('chat-fn-back')) return null;
    if (!/^\(\s*[\d٠-٩۰-۹]+\s*\)$/.test((el.textContent || '').trim())) return null;
    // رقم تعريف الحاشية في ذيل البحث ليس علامة متن: أول عنصر في سطر تعريفها
    const host = el.closest('li, p');
    if (host && (host.querySelector('.cit-src') || host.querySelector('.cit-unresolved'))
        && (host.textContent || '').trim().startsWith((el.textContent || '').trim())) return null;
    return el;
  }

  function findDef(bubble, n) {
    const byId = bubble.querySelector(`[id="fn${n}"], [id="paper-fn${n}"], [id$="-fn${n}"]`);
    if (byId) return byId;
    const ar = arabic(n);
    const candidates = bubble.querySelectorAll('.footnote-item, .footnote-line, li, p');
    for (const c of candidates) {
      const t = (c.textContent || '').trim();
      if (t.startsWith(`(${n})`) || t.startsWith(`(${ar})`)) return c;
    }
    return null;
  }

  function showCard(marker) {
    const bubble = marker.closest('.message-bubble') || container;
    const n = western(marker.textContent);
    if (!n) return;
    const def = findDef(bubble, n);
    let html = `<div class="fn-hover-head">حاشية (${arabic(n)}) — الشاهد المنقول</div>`;
    const entries = [];
    const seenKeys = new Map();
    if (def) {
      def.querySelectorAll('.cit-src').forEach((span) => {
        const entry = {
          book: span.getAttribute('data-book') || span.textContent || '',
          part: span.getAttribute('data-part') || '',
          page: span.getAttribute('data-page') || '',
          quote: span.getAttribute('data-quote') || '',
          bookId: span.getAttribute('data-book-id') || '',
          rel: span.getAttribute('data-rel-path') || '',
          verifyMismatch: span.getAttribute('data-verify') === 'mismatch',
        };
        const dedupKey = `${entry.bookId || entry.book.trim()}|${entry.part.trim()}|${entry.page.trim()}`;
        if (seenKeys.has(dedupKey)) {
          const prev = seenKeys.get(dedupKey);
          if (entry.quote && (!prev.quote || entry.quote.length > prev.quote.length)) {
            prev.quote = entry.quote;
          }
          if (!entry.verifyMismatch && prev.verifyMismatch) {
            prev.verifyMismatch = false;
          }
          return;
        }
        if (entries.length >= 3) return;
        seenKeys.set(dedupKey, entry);
        entries.push(entry);
      });
      if (!entries.length) {
        const un = def.querySelector('.cit-unresolved');
        if (un) {
          entries.push({
            book: (un.textContent || '').replace('⚠', '').trim().slice(0, 90),
            part: un.getAttribute('data-part') || '', page: un.getAttribute('data-page') || '',
            quote: '', bookId: un.getAttribute('data-book-id') || '',
            rel: un.getAttribute('data-rel-path') || '', unverified: true,
          });
        }
      }
    }
    if (!entries.length) {
      // بلا تعريف حاشية في النص (كتعليقات «شرح مختصر»): الشاهد برقم
      // إحالته من شواهد الرسالة نفسها بترتيب ورودها
      const idxm = (bubble.id || '').match(/chatMsg(\d+)/);
      const sess = (typeof chatSessions !== 'undefined' && typeof activeSessionId !== 'undefined')
        ? chatSessions.find((s) => s.id === activeSessionId) : null;
      const msgw = (idxm && sess && sess.messages[+idxm[1]]) ? sess.messages[+idxm[1]].witnesses : null;
      const w = Array.isArray(msgw) ? msgw[parseInt(n, 10) - 1] : null;
      if (w) {
        entries.push({
          book: w.title || '', part: w.part || '', page: w.page || '',
          quote: String(w.text || '').slice(0, 320),
          bookId: w.book_id || '', rel: w.rel_path || '',
        });
      }
    }
    if (entries.length) {
      html += entries.map((e) => {
        const loc = [e.part ? `ج ${arabic(e.part)}` : '', e.page ? `ص ${arabic(e.page)}` : ''].filter(Boolean).join('، ');
        return `<div class="fn-hover-entry">
          <div class="fn-hover-book">📖 ${escapeHtml(e.book)}${loc ? ` <span class="fn-hover-loc">(${loc})</span>` : ''}</div>
          ${e.quote ? `<blockquote class="fn-hover-quote">${escapeHtml(e.quote)}…</blockquote>` : ''}
          ${e.unverified ? '<div class="fn-hover-warn">⚠ موضع لم يتحقق منه النظام آليًا — على ذمة النموذج</div>' : ''}
          ${e.verifyMismatch ? '<div class="fn-hover-warn">⚠ لم يثبت لفظ الاقتباس حرفيًا في هذه الصفحة — يُرجى مراجعة الموضع</div>' : ''}
          ${e.bookId ? `<button type="button" class="fn-hover-open" data-book-id="${escapeHtml(e.bookId)}" data-rel-path="${escapeHtml(e.rel)}" data-book="${escapeHtml(e.book)}" data-part="${escapeHtml(e.part)}" data-page="${escapeHtml(e.page)}" data-quote="${escapeHtml(e.quote)}">تصفح الموضع في الكتاب</button>` : ''}
        </div>`;
      }).join('');
    } else if (def) {
      html += `<div class="fn-hover-entry"><div class="fn-hover-quote">${escapeHtml((def.textContent || '').trim().slice(0, 420))}</div></div>`;
    } else {
      html += '<div class="fn-hover-warn">لم يُعثر على نص هذه الحاشية في الجواب</div>';
    }
    card.innerHTML = html;
    card.querySelectorAll('.fn-hover-open').forEach((btn) => {
      btn.addEventListener('click', () => {
        hide();
        if (typeof openBookReader === 'function') {
          openBookReader({
            rel_path: btn.getAttribute('data-rel-path') || '',
            book_id: btn.getAttribute('data-book-id') || '',
            book_title: btn.getAttribute('data-book') || '',
            part: btn.getAttribute('data-part') || '',
            page_num: parseInt(btn.getAttribute('data-page'), 10) || null,
            highlight: btn.getAttribute('data-quote') || '',
          });
        }
      });
    });
    card.hidden = false;
    const rect = marker.getBoundingClientRect();
    const cardW = card.offsetWidth;
    const cardH = card.offsetHeight;
    let left = Math.min(Math.max(8, rect.left + rect.width / 2 - cardW / 2), window.innerWidth - cardW - 8);
    let top = rect.bottom + 8;
    if (top + cardH > window.innerHeight - 6) top = Math.max(6, rect.top - cardH - 8);
    card.style.left = `${left}px`;
    card.style.top = `${top}px`;
  }

  container.addEventListener('mouseover', (e) => {
    const m = markerOf(e.target);
    if (m) {
      clearTimeout(hideTimer);
      if (m !== currentMarker) { currentMarker = m; showCard(m); }
    } else if (!e.target.closest || !e.target.closest('#fnHoverCard')) {
      scheduleHide();
    }
  });
  container.addEventListener('mouseout', (e) => {
    if (markerOf(e.target)) scheduleHide();
  });
  card.addEventListener('mouseenter', () => clearTimeout(hideTimer));
  card.addEventListener('mouseleave', scheduleHide);
  container.addEventListener('scroll', hide, { passive: true });
}

function chatOpeningHtml() {
  return '<div class="chat-opening"><p>مرحبا بك ...</p><p>كيف يمكنني خدمتك؟</p></div>';
}

function sessionIsOpening(session) {
  return !session.messages || !session.messages.some(m => m.role === 'user');
}

function isStoredOpening(msg) {
  if (!msg || msg.role !== 'assistant') return false;
  if (msg.model || msg.tool_html || msg.tool_figure || msg.tool_web) return false;
  const text = String(msg.content || '');
  return text.includes('مرحباً بك في منظومة') || text.startsWith('مرحبا بك ...');
}

function renderSessionMessages(sessionId, options) {
  const session = chatSessions.find(s => s.id === sessionId);
  const container = document.getElementById('chatMessagesContainer');
  if (!session || !container) return;
  syncChatScenarioFromSession(session);
  if (typeof refreshDiscussionBar === 'function') refreshDiscussionBar();
  const keepPosition = options && options.keepPosition;
  const previousScroll = keepPosition ? container.scrollTop : 0;

  if (sessionIsOpening(session)) {
    const placeholderOnly = !(session.messages || []).some(m => m.role !== 'assistant' || m.model || m.tool_html || m.tool_figure || m.tool_web);
    if (placeholderOnly && session.messages && session.messages.length) {
      session.messages = [];
      saveChatSessions();
    }
    if (placeholderOnly) {
      container.innerHTML = chatOpeningHtml();
      buildChatTimeline(session);
      return;
    }
  }

  let briefTitleCount = 0;
  // قد تحمل الإجابة الواحدة نقاطًا عدة في الخط الزمني (هي ومنتجاتها
  // الملحقة)؛ مرحلتها هنا هي الأهم: المعتمدة أولًا ثم أول نقطة لها
  const stageByIdx = new Map();
  chatAnswerStages(session).forEach((s) => {
    if (s.kind === 'final' || !stageByIdx.has(s.idx)) stageByIdx.set(s.idx, s.kind);
  });
  // حساب نطاقات المسودات والاستدراكات المطوية للبحوث المغلقة (1.10.963)
  const collapsedStartBar = new Map(); // startIdx -> { closedIdx, count }
  const hiddenDraftIdxs = new Set();
  (session.messages || []).forEach((m, cIdx) => {
    if (!m || !m.research_closed || !m.drafts_collapsed) return;
    const rng = (typeof _findClosedDraftRange === 'function') ? _findClosedDraftRange(session.messages, cIdx) : null;
    if (!rng || rng.count <= 0) return;
    collapsedStartBar.set(rng.startIdx, { closedIdx: cIdx, count: rng.count });
    for (let k = rng.startIdx; k <= rng.endIdx; k++) hiddenDraftIdxs.add(k);
  });

  container.innerHTML = session.messages.map((msg, idx) => {
    if (idx === 0 && isStoredOpening(msg)) return '';
    if (hiddenDraftIdxs.has(idx)) {
      const barInfo = collapsedStartBar.get(idx);
      if (!barInfo) return '';
      return `
        <div class="chat-collapsed-drafts-bar" onclick="toggleClosedResearchDrafts(${barInfo.closedIdx})" title="اضغط لإظهار المسودة الأصلية وجولات الاستدراك">
          <span>🗂️ تم طيّ مسودة البحث وجولات الاستدراك (<strong>${barInfo.count}</strong> رسالة وسيطة) — عرض النسخة النهائية المغلقة فقط</span>
          <button type="button" class="btn-collapsed-expand" onclick="event.stopPropagation(); toggleClosedResearchDrafts(${barInfo.closedIdx})">📂 إظهار المسودات</button>
        </div>
      `;
    }
    const isUser = msg.role === 'user';
    const avatar = isUser ? 'أنت' : 'مج';
    const parsedText = formatMarkdown(msg.content, `c${idx}`, { formattingAgent: _msgHasFormattingAgent(msg), webRefs: true });
    // عنوان نتيجة «تعليق وشرح مختصر» مرقّمًا بترتيب التعليقات في
    // الجلسة، موافقًا لترقيمه في الخط الزمني (تعليق مختصر ١، ٢، ٣)
    let briefTitleHtml = '';
    if (!isUser && msg.selection_research) {
      briefTitleCount += 1;
      const kind = SELECTION_RESEARCH_KINDS.find((k) => k.id === msg.selection_research);
      const num = (typeof toArabicDigits === 'function') ? toArabicDigits(briefTitleCount) : String(briefTitleCount);
      briefTitleHtml = `<div class="brief-comment-title"><span>${kind ? kind.icon : '✒️'}</span><span>تعليق وشرح مختصر ${num}${kind ? ` — ${escapeHtml(kind.label)}` : ''}</span></div>`;
    }
    
    const modelTag = (!isUser && msg.model) ? `
      <div class="message-model-tag" title="النموذج الذي قام بالتحليل والإجابة">
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
        <span>النموذج: ${escapeHtml(cleanModelDisplayName(msg.model))}${msg.thinking_label ? ` · ${escapeHtml(msg.thinking_label)}` : ''}</span>
      </div>
    ` : '';

    const agentGroupTag = (!isUser && msg.agent_group) ? `
      <div class="message-agent-group-tag" title="تم توجيه الاستفسار واستخراج البيانات عبر هذه المجموعة">
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
        <span>المجموعة: ${escapeHtml(msg.agent_group)}</span>
      </div>
    ` : '';

    const durationTag = (!isUser && msg.duration_ms) ? `
      <div class="message-model-tag chat-answer-clock" title="زمن الإجابة">
        <span>زمن الإجابة: ${arabicDuration(msg.duration_ms)}</span>
      </div>
    ` : '';

    const _msgCostInfo = !isUser ? _computeMessageCostInfo(msg) : null;
    const _msgCostFmt = _msgCostInfo ? _formatResearchCostPill(_msgCostInfo) : null;
    const costTag = _msgCostFmt ? `
      <div class="message-model-tag chat-answer-cost" title="${escapeHtml(_msgCostFmt.title)}">
        <span>كلفة البحث: ${escapeHtml(_msgCostFmt.text)}</span>
      </div>
    ` : '';

    const _msgWords = (!isUser && msg.content) ? _computeMessageWordCounts(msg) : { total: 0, prose: 0 };
    const _hasFnDiff = _msgWords.total > 0 && _msgWords.prose > 0 && (_msgWords.total - _msgWords.prose) >= 20;
    const _wordsLabel = _hasFnDiff
      ? `${_formatArabicInt(_msgWords.total)} كلمة (المتن: ${_formatArabicInt(_msgWords.prose)})`
      : `${_formatArabicInt(_msgWords.total)} كلمة`;
    const _wordsTitle = _hasFnDiff
      ? `إجمالي الكلمات بالحواشي: ${_formatArabicInt(_msgWords.total)} كلمة · المتن الخالص: ${_formatArabicInt(_msgWords.prose)} كلمة · الحواشي: ${_formatArabicInt(_msgWords.total - _msgWords.prose)} كلمة`
      : `عدد الكلمات في هذه الإجابة: ${_formatArabicInt(_msgWords.total)} كلمة`;
    const wordsTag = (!isUser && _msgWords.total > 0) ? `
      <div class="message-model-tag chat-answer-words" title="${escapeHtml(_wordsTitle)}">
        <span>عدد الكلمات: ${escapeHtml(_wordsLabel)}</span>
      </div>
    ` : '';

    const tagsHtml = (modelTag || agentGroupTag || durationTag || costTag || wordsTag) ? `
      <div style="display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 6px;">
        ${modelTag}
        ${agentGroupTag}
        ${durationTag}
        ${costTag}
        ${wordsTag}
      </div>
    ` : '';

    // الملخص الصوتي المرفق بالإجابة المعتمدة: مشغّل بجانب زمن الإجابة مع تنزيل ومشاركة ونص الملخص
    const audioSummaryHtml = (!isUser && msg.audio_summary && msg.audio_summary.url) ? `
      <div class="chat-audio-summary">
        <div class="chat-audio-summary-head">
          <span>${escapeHtml(msg.audio_summary.title || '🔊 ملخص صوتي للإجابة')}</span>
        </div>
        <audio controls preload="metadata" src="${escapeHtml(msg.audio_summary.url)}"></audio>
        <div class="chat-audio-summary-actions">
          <a class="btn-msg-export" href="${escapeHtml(msg.audio_summary.url)}" download="ملخص-صوتي-المغني.${escapeHtml(String(msg.audio_summary.url).split('.').pop() || 'wav')}" title="تنزيل الملف الصوتي">⬇️ تنزيل</a>
          <button type="button" class="btn-msg-export" onclick="shareAudioSummary(${idx})" title="مشاركة الملف الصوتي">🔗 مشاركة</button>
          ${msg.audio_summary.text ? `<button type="button" class="btn-msg-export" onclick="copyAudioSummaryText(${idx})" title="نسخ نص الملخص الصوتي كاملًا">📋 نسخ النص</button>` : ''}
          ${msg.audio_summary.text ? `<button type="button" class="btn-msg-export" onclick="toggleAudioSummaryText(${idx}, this)" title="عرض نص الملخص الصوتي أو إخفاؤه">📝 نص الملخص</button>` : ''}
        </div>
        ${msg.audio_summary.text ? `<div class="chat-audio-summary-text" id="audioSummaryText${idx}" hidden>${escapeHtml(msg.audio_summary.text)}</div>` : ''}
      </div>
    ` : '';

    // بطاقة البودكاست الحواري: محمد المقدّم يستضيف إبراهيم المجيب — مشغّل وتنزيل ومشاركة ونص الحوار بالأدوار
    const podcastHtml = (!isUser && msg.podcast && msg.podcast.url) ? `
      <div class="chat-audio-summary chat-podcast">
        <div class="chat-audio-summary-head">
          <span>🎙️ بودكاست حواري${msg.podcast.title ? ` — ${escapeHtml(msg.podcast.title)}` : ''}</span>
          <span class="chat-audio-voice">محمد (المقدّم) × إبراهيم (الضيف)</span>
        </div>
        <audio controls preload="metadata" src="${escapeHtml(msg.podcast.url)}"></audio>
        <div class="chat-audio-summary-actions">
          <a class="btn-msg-export" href="${escapeHtml(msg.podcast.url)}" download="بودكاست-حواري-المغني.${escapeHtml(String(msg.podcast.url).split('.').pop() || 'mp3')}" title="تنزيل ملف البودكاست">⬇️ تنزيل</a>
          <button type="button" class="btn-msg-export" onclick="sharePodcast(${idx})" title="مشاركة ملف البودكاست">🔗 مشاركة</button>
          <button type="button" class="btn-msg-export" onclick="publishPodcast(${idx}, this)" title="نشر الحلقة: غلاف مولّد بعنوانها ونص منشور جاهز بمصادرها في نافذة النشر">📤 نشر</button>
          ${Array.isArray(msg.podcast.script) && msg.podcast.script.length ? `<button type="button" class="btn-msg-export" onclick="copyPodcastScript(${idx})" title="نسخ نص الحوار كاملًا بالأدوار">📋 نسخ الحوار</button>` : ''}
          ${Array.isArray(msg.podcast.script) && msg.podcast.script.length ? `<button type="button" class="btn-msg-export" onclick="togglePodcastText(${idx}, this)" title="عرض نص الحوار بالأدوار أو إخفاؤه">📝 نص الحوار</button>` : ''}
        </div>
        ${Array.isArray(msg.podcast.script) && msg.podcast.script.length ? `<div class="chat-audio-summary-text" id="podcastText${idx}" hidden>${msg.podcast.script.map(turn => `<div class="podcast-line"><b class="${turn.speaker === 'محمد' ? 'podcast-host' : 'podcast-guest'}">${escapeHtml(turn.speaker)} (${escapeHtml(turn.role || '')}):</b> ${escapeHtml(turn.text)}</div>`).join('')}</div>` : ''}
      </div>
    ` : '';

    // بطاقة الموشن جرافيك / الفيديو المتوازي الصامت + الكتابة والتعليق العربي + تصدير MP4 (v1.16.28)
    const _mgAssetLabels = { vector_svg: 'فيكتور SVG', icons_cards: 'أيقونات', ai_cutout: 'قصاصات مقصوصة AI', ai_realistic: 'صور حقيقية AI', ai_video_bg: 'خلفيات فيديو صامتة AI' };
    const _isLegacyRawOmni = !!(msg.motion_graphics && msg.motion_graphics.engine === 'omni_all_in_one' && msg.motion_graphics.video_url && !msg.motion_graphics.audio_url);
    const motionGraphicsHtml = (!isUser && msg.motion_graphics && (msg.motion_graphics.html_url || msg.motion_graphics.video_url)) ? `
      <div class="chat-audio-summary chat-motion-graphics" style="border:1.5px solid rgba(212,175,55,0.52);border-radius:14px;padding:12px;margin-top:12px;background:rgba(6,36,30,0.06);">
        <div class="chat-audio-summary-head" style="margin-bottom:8px;flex-wrap:wrap;gap:6px;">
          <span>${msg.motion_graphics.engine === 'omni_all_in_one' ? '🌟 فيديو صامت متوازٍ + شرح عربي' : (msg.motion_graphics.engine === 'ai_director' ? '🎬 استوديو الإخراج الاحترافي' : ((msg.motion_graphics.engine === 'motion_styles_studio' || msg.motion_graphics.engine === 'hyperframes_studio') ? '✨ استوديو الموشن' : '🎬 موشن جرافيك'))}${msg.motion_graphics.motion_style_ar && msg.motion_graphics.engine !== 'omni_all_in_one' ? ` · ${escapeHtml(msg.motion_graphics.motion_style_ar)}` : ''}${msg.motion_graphics.title ? ` — ${escapeHtml(msg.motion_graphics.title)}` : ''}</span>
          <span class="chat-audio-voice">${msg.motion_graphics.aspect === '9:16' ? '📱 طولي 9:16' : '📺 عرضي 16:9'} · ${msg.motion_graphics.scenes_count || 0} مشاهد · ${Math.round(msg.motion_graphics.total_duration || 0)} ث${msg.motion_graphics.omni_model ? ` · 🤖 ${escapeHtml(String(msg.motion_graphics.omni_model).split('/').pop())}` : (msg.motion_graphics.coder_model ? ` · 🤖 ${escapeHtml(String(msg.motion_graphics.coder_model).split('/').pop())}` : '')}${msg.motion_graphics.asset_mode && _mgAssetLabels[msg.motion_graphics.asset_mode] ? ` · ${_mgAssetLabels[msg.motion_graphics.asset_mode]}` : ''}${msg.motion_graphics.ai_videos_count ? ` · 🎥 ${msg.motion_graphics.ai_videos_count} مقاطع صامتة` : ''}${msg.motion_graphics.ai_images_count ? ` (${msg.motion_graphics.ai_images_count} صور)` : ''}${(msg.motion_graphics.sfx_files_used && msg.motion_graphics.sfx_files_used.length) ? ` · 🔊 ${msg.motion_graphics.sfx_files_used.length} مؤثرات` : ''}${msg.motion_graphics.audio_url ? ' · تعليق عربي (Algieba)' : ''}</span>
        </div>
        <div style="border-radius:8px;overflow:hidden;border:1px solid var(--border-subtle);background:#020a08;">
          ${_isLegacyRawOmni
            ? `<video controls playsinline preload="metadata" src="${escapeHtml(msg.motion_graphics.video_url)}" style="width:100%;max-height:${msg.motion_graphics.aspect === '9:16' ? '560px' : '460px'};display:block;background:#000;"></video>`
            : `<iframe src="${escapeHtml(msg.motion_graphics.html_url)}" title="موشن جرافيك تعليمي" style="width:100%;height:${msg.motion_graphics.aspect === '9:16' ? '600px' : '480px'};border:0;display:block;" allowfullscreen></iframe>`
          }
        </div>
        <div class="chat-audio-summary-actions" style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          ${msg.motion_graphics.html_url ? `<a class="btn-msg-export" href="${escapeHtml(msg.motion_graphics.html_url)}" target="_blank" rel="noopener" title="فتح العرض بملء الشاشة">🔍 ملء الشاشة</a>` : ''}
          ${(!_isLegacyRawOmni && msg.motion_graphics.html_url) ? `<a class="btn-msg-export" href="${escapeHtml(msg.motion_graphics.html_url)}" download="موشن-جرافيك-المغني.html" title="حفظ العرض التفاعلي HTML">⬇️ حفظ HTML</a>` : ''}
          ${(msg.motion_graphics.has_artifacts || msg.motion_graphics.engine === 'ai_director' || msg.motion_graphics.engine === 'omni_all_in_one') ? `<button type="button" class="btn-msg-export" onclick="openMotionPipelineArtifacts(${idx})" title="عرض السيناريو والبرومبت والتقرير">📋 ${msg.motion_graphics.engine === 'omni_all_in_one' ? 'السيناريو والأجزاء والتقرير' : 'البريف والبرومبت والتقرير'}</button>` : ''}
          ${!_isLegacyRawOmni ? `<button type="button" class="btn-msg-export" onclick="exportMotionGraphicsVideo(${idx}, this)" title="تصدير العرض إلى فيديو MP4 جاهز للنشر">${(msg.motion_graphics.engine === 'ai_director' || msg.motion_graphics.engine === 'omni_all_in_one' || msg.motion_graphics.engine === 'motion_styles_studio' || msg.motion_graphics.engine === 'hyperframes_studio') ? '🎥 تصدير MP4 (1080p GPU)' : '🎥 تصدير فيديو MP4'}</button>` : ''}
          ${msg.motion_graphics.video_url ? `<a class="btn-msg-export" style="background:rgba(16,185,129,0.16);border-color:#10b981;color:#065f46;font-weight:700;" href="${escapeHtml(msg.motion_graphics.video_url)}" download="فيديو-المغني.mp4">✅ تحميل MP4 الجاهز</a>` : ''}
        </div>
      </div>
    ` : '';

    // بطاقة العرض التقديمي الجاهز: تنزيل ومشاركة لملف PowerPoint بصري صوتي
    const presentationHtml = (!isUser && msg.presentation && msg.presentation.url) ? `
      <div class="chat-audio-summary chat-presentation">
        <div class="chat-audio-summary-head">
          <span>📊 العرض التقديمي${msg.presentation.title ? ` — ${escapeHtml(msg.presentation.title)}` : ''}</span>
          <span class="chat-audio-voice">${msg.presentation.slides ? `${msg.presentation.slides} شريحة${msg.presentation.voice ? ` بصوت ${escapeHtml(msg.presentation.voice)}` : ' — بلا شرح صوتي'}` : 'PowerPoint بصري صوتي'}</span>
        </div>
        <div class="chat-audio-summary-actions">
          <a class="btn-msg-export" href="${escapeHtml(msg.presentation.url)}" download="${escapeHtml(msg.presentation.filename || 'عرض-تقديمي-المغني.pptx')}" title="تنزيل ملف العرض التقديمي">⬇️ تنزيل العرض (.pptx)</a>
          <button type="button" class="btn-msg-export" onclick="sharePresentation(${idx})" title="مشاركة ملف العرض التقديمي">🔗 مشاركة</button>
          <button type="button" class="btn-msg-export" onclick="publishPresentationVideo(${idx}, this)" title="تحويل العرض إلى فيديو MP4 بشرائحه وأصواتها (٣٠ إطارًا/ثانية) ونشره في تيك توك وإكس وسائر المنصات">🎬 ${msg.presentation.video_url ? 'نشر الفيديو' : 'نشر كفيديو'}</button>
          ${msg.presentation.video_url ? `<a class="btn-msg-export" style="background:rgba(16,185,129,0.16);border-color:#10b981;color:#065f46;font-weight:700;" href="${escapeHtml(msg.presentation.video_url)}" download="${escapeHtml((msg.presentation.title || 'عرض-تقديمي-المغني').replace(/[\\/:*?"<>|]+/g, '-'))}.mp4" title="تحميل فيديو العرض التقديمي بصيغة MP4">⬇️ تحميل الفيديو (MP4)</a>` : ''}
        </div>
      </div>
    ` : '';

    // مرفقات خوادم MCP الخارجية الأخرى (PDF / صور / فيديو / صوت / HTML / ملفات)
    const _extraMcpArts = (!isUser && Array.isArray(msg.mcp_artifacts))
      ? msg.mcp_artifacts.filter(a => a && a.url && !(msg.presentation && msg.presentation.url === a.url))
      : [];
    const mcpArtifactsHtml = _extraMcpArts.length ? `
      <div class="chat-audio-summary" style="border-color:rgba(37,99,235,0.28);background:rgba(37,99,235,0.04);">
        <div class="chat-audio-summary-head">
          <span>🔌 مرفقات خادم MCP الجاهزة (${_extraMcpArts.length})</span>
        </div>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:6px;">
          ${_extraMcpArts.map(a => {
            const kb = Math.max(1, Math.round((a.size_bytes || 0) / 1024));
            const icon = a.kind === 'pptx' ? '📊' : (a.kind === 'pdf' ? '📄' : (a.kind === 'image' ? '🖼️' : (a.kind === 'video' ? '🎬' : (a.kind === 'audio' ? '🔊' : '📎'))));
            const preview = a.kind === 'image'
              ? `<img src="${escapeHtml(a.url)}" alt="${escapeHtml(a.filename || '')}" style="max-width:100%;max-height:280px;border-radius:8px;border:1px solid var(--border-subtle);margin-top:4px;">`
              : (a.kind === 'video'
                ? `<video controls src="${escapeHtml(a.url)}" style="max-width:100%;max-height:280px;border-radius:8px;margin-top:4px;"></video>`
                : (a.kind === 'audio'
                  ? `<audio controls src="${escapeHtml(a.url)}" style="width:100%;margin-top:4px;"></audio>`
                  : ''));
            return `<div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                <span style="font-size:13px;font-weight:700;">${icon} ${escapeHtml(a.filename || 'ملف')}${a.slides ? ` (${a.slides} شريحة)` : ''} · ${kb} KB</span>
                <a class="btn-msg-export" href="${escapeHtml(a.url)}" download="${escapeHtml(a.filename || 'mcp-file')}" style="background:rgba(15,110,86,0.12);border-color:#0f6e56;color:#0f6e56;font-weight:700;">⬇️ تنزيل</a>
                ${(a.kind === 'pdf' || a.kind === 'html') ? `<a class="btn-msg-export" href="${escapeHtml(a.url)}" target="_blank" rel="noopener noreferrer">👁️ معاينة</a>` : ''}
              </div>
              ${preview}
            </div>`;
          }).join('')}
        </div>
      </div>
    ` : '';

    const mediaHtml = chatMediaHtml(msg);
    const actionsBar = (!isUser && msg.media && msg.media.url) ? `
      <div class="chat-msg-actions-bar" style="display: flex; gap: 8px; margin-top: 10px; border-top: 1px dashed var(--border-subtle); padding-top: 8px; flex-wrap: wrap;">
        <a class="btn-msg-export" href="${escapeHtml(msg.media.url)}" download title="تنزيل الملف">⬇️ تنزيل</a>
        <button type="button" class="btn-msg-export btn-msg-delete" onclick="deleteChatMessage(${idx})" title="حذف هذه الرسالة" aria-label="حذف">حذف</button>
      </div>
    ` : !isUser ? `
      <div class="chat-msg-actions-bar" style="display: flex; gap: 8px; margin-top: 10px; border-top: 1px dashed var(--border-subtle); padding-top: 8px; flex-wrap: wrap;">
        ${msg.rewriting ? `<span class="chat-rewrite-status">جارٍ ${escapeHtml(msg.rewriting)}...</span>` : ''}
        <button type="button" class="btn-msg-export" onclick="exportChatMessageHtml(${idx})" title="قراءة هذه النتيجة في صفحة قراءة">
          📄 قراءة
        </button>
        <!-- أزرار مخفية بقرار المستخدم: الظاهر قراءة، طباعة / طباعة مسودة، نسخ، بحث، تقرير، مقارنة، حذف.
             الطباعة: للإجابة المعتمدة أو المدمجة «طباعة»، ولغيرها «طباعة مسودة» موسومة مسودة -->
        ${(stageByIdx.get(idx) === 'final' || stageByIdx.get(idx) === 'merge') ? `<button type="button" class="btn-msg-export" onclick="exportChatMessagePdf(${idx})" title="طباعة هذه النتيجة بحواشٍ لكل صفحة أو حفظها PDF">
          🖨️ طباعة
        </button>` : `<button type="button" class="btn-msg-export" onclick="exportChatMessagePdf(${idx})" title="طباعة مسودة هذه الجولة (تُوسم داخل الورقة بأنها مسودة غير معتمدة) بحواشٍ لكل صفحة أو حفظها PDF">
          🖨️ طباعة مسودة
        </button>`}
        ${canApproveDraftAsFinal(msg, stageByIdx.get(idx)) ? `<button type="button" class="btn-msg-export btn-msg-close-research" onclick="approveDraftAsFinal(${idx})" title="اعتماد هذه المسودة وجعلها النسخة النهائية المعتمدة (طباعة نظيفة بلا وسم مسودة، مع تفعيل الملخص الصوتي والبودكاست)">
          ✅ اعتماد كنسخة نهائية
        </button>` : ''}
        ${(stageByIdx.get(idx) === 'final' || stageByIdx.get(idx) === 'merge') ? `<button type="button" class="btn-msg-export" onclick="generateAudioSummary(${idx}, this)" title="اختصار هذه الإجابة المعتمدة بنموذج Gemini 3.8 Flash اختصارًا دقيقًا غير مخلّ، ثم تحويلها إلى ملف صوتي بصوت Algieba يُرفق بجانب زمن الإجابة لتسمعه وتنزّله وتشاركه">
          🔊 ملخص صوتي
        </button>` : ''}
        ${(stageByIdx.get(idx) === 'final' || stageByIdx.get(idx) === 'merge') ? `<button type="button" class="btn-msg-export" onclick="generatePodcast(${idx}, this)" title="تحويل هذه الإجابة المعتمدة إلى بودكاست حواري: محمد المقدّم (Iapetus) يحاور إبراهيم الضيف المجيب (Algieba)، يفتتح بالحمد والصلاة على النبي ﷺ والتعريف والترحيب، ويختم بالشكر وتوديع المستمعين">
          🎙️ بودكاست حواري
        </button>` : ''}
        <button type="button" class="btn-msg-export" onclick="openMotionGraphicsModal(${idx}, this)" title="تحويل هذه الإجابة إلى موشن جرافيك تعليمي متحرك بالعربية (خرائط قرار ومشاهد متتابعة) مع صوت عربي وتصدير MP4">
          🎬 موشن جرافيك
        </button>
        <button type="button" class="btn-msg-export" onclick="openApplySimaToChatModal(${idx})" title="تطبيق سمة من سمات المغني (مثل الإخراج البحثي التفاعلي HTML مع تقطيع العروض ومعاني الكلمات عند النقر)">
          ✨ تطبيق سمة
        </button>
        <button type="button" class="btn-msg-export" onclick="copyChatMessageText(${idx})" title="نسخ نص الإجابة كاملاً">
          📋 نسخ
        </button>
        <button type="button" class="btn-msg-export" style="display:none" onclick="shareChatMessage(${idx})" title="مشاركة هذه الإجابة">
          مشاركة
        </button>
        <button type="button" class="btn-msg-export" style="display:none" onclick="scrollChatMessageTop(${idx})" title="الانتقال إلى أعلى هذه الإجابة">
          أعلى الإجابة
        </button>
        <button type="button" class="btn-msg-export" style="display:none" onclick="toggleChatMessageTashkeel(${idx})" title="إزالة التشكيل أو إعادته">
          ${msg.tashkeel_hidden ? 'إعادة التشكيل' : 'إزالة التشكيل'}
        </button>
        <button type="button" class="btn-msg-export" style="display:none" onclick="abbreviateChatMessage(${idx})" title="اختصار هذه الإجابة بنموذج Gemini 3.8 Flash" ${msg.rewriting ? 'disabled' : ''}>
          اختصار
        </button>
        <button type="button" class="btn-msg-export" style="display:none" onclick="openChatTranslatePicker(${idx})" title="ترجمة هذه الإجابة بعد اختصارها" ${msg.rewriting ? 'disabled' : ''}>
          ترجمة
        </button>
        <button type="button" class="btn-msg-export" onclick="openAnswerSearch(${idx})" title="بحث مفلتر داخل نص هذه الإجابة نفسها: عدّادات وتظليل تلقائي للمواضع وتنقل بينها">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="vertical-align: -2px;"><circle cx="7" cy="15" r="4"/><circle cx="17" cy="15" r="4"/><path d="M7 11V5h3v6M17 11V5h-3v6M11 8h2"/></svg>
          بحث في الإجابة
        </button>
        ${(() => {
          // في جواب الاستدراك: يُزال زر اللوحة منعًا للتتابع غير المنتهي ويحل محله «إغلاق البحث» (1.10.960)
          if (msg.is_amendment_reply) {
            return `<button type="button" class="btn-msg-export btn-msg-close-research" onclick="closeAndConsolidateResearch(${idx})" title="إغلاق البحث ودمج الاستدراكات وإعادة تنسيق البحث بالكامل عبر النموذج الأساسي دون إرسال طلبات للـ MCP">✅ إغلاق البحث</button>`;
          }
          const _au = msg.research_audit;
          const _sc = (_au && _au.scores && typeof _au.scores.overall === 'number') ? _au.scores.overall : null;
          const _mism = (_au && _au.metrics) ? ((_au.metrics.mismatches || 0) + (_au.metrics.unresolved || 0)) : 0;
          const _hasRedWarn = (_mism > 0) || (Array.isArray(_au && _au.warnings) && _au.warnings.some((w) => w && w.level === 'error'));
          // عند بلوغ البحث 90% فأكثر يبقى لون الشارة أخضر ولا يتحول للأحمر، وتُضاف بجانبه أيقونة تحذير حمراء للتنبيه فقط (v1.15.48)
          const _cls = _sc === null ? '' : (_sc >= 90 ? 'is-high' : (_sc < 70 ? 'is-low' : (_sc >= 88 && !_hasRedWarn ? 'is-high' : 'is-mid')));
          const _pill = _sc !== null ? `<span class="ra-score-pill ${_cls}">${_sc}%</span>` : '';
          const _warnIcon = _hasRedWarn
            ? `<span class="ra-warn-alert-icon" title="توجد ملاحظة أو تحذير مراجعة داخل التقرير — افتح التقرير للاطلاع">⚠</span>`
            : '';
          const _cc = msg.critical_comparison || (_au && _au.critical_comparison) || null;
          const _ccBtn = (_cc && _cc.status === 'ok')
            ? `<button type="button" class="btn-msg-export" style="border-color:rgba(180,83,9,0.45);color:#9a3412;" onclick="openResearchAuditDashboard(${idx}, false, 'critical_compare')" title="استعراض تقرير المقارنة النقدية الشامل بعد اكتمال البحث">⚖️ المقارنة النقدية (${(_cc.sources_compared || []).length})</button>`
            : '';
          return `<button type="button" class="btn-msg-export btn-msg-audit" onclick="openResearchAuditDashboard(${idx})" title="تقرير البحث، تدقيق الحواشي والأختام، والتعقب العلمي والمقارنة النقدية">🧭 تقرير وتدقيق البحث ${_pill}${_warnIcon}</button>${_ccBtn}`;
        })()}
        ${typeof renderResearchCompareButtons === 'function' ? renderResearchCompareButtons(msg, idx, session) : ''}
        ${msg.request_trace ? `<button type="button" class="btn-msg-export" onclick="openSavedMessageTrace(${idx})" title="استعراض رحلة هذا الطلب خطوة بخطوة: التطبيق ← OpenRouter ← الشاملة MCP ← بوابة التوثيق">📡 رحلة الطلب</button>` : ''}
        <button type="button" class="btn-msg-export btn-msg-delete" onclick="deleteChatMessage(${idx})" title="حذف هذه الإجابة" aria-label="حذف هذه الإجابة">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/></svg>
        </button>
      </div>
    ` : `
      <div class="chat-user-msg-actions-bar" style="display: flex; gap: 8px; margin-top: 8px; padding-top: 6px; border-top: 1px dashed rgba(204, 120, 92, 0.25); justify-content: flex-start; flex-wrap: wrap;">
        <button type="button" class="btn-user-msg-action" onclick="regenerateAnswerForUserMessage(${idx})" title="مسح الإجابة الحالية ثم توليد إجابة جديدة">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2"/></svg>
          <span>مسح وإعادة توليد</span>
        </button>
        <button type="button" class="btn-user-msg-action" onclick="regenerateAnswerKeepingCurrent(${idx})" title="توليد إجابة إضافية مع الإبقاء على الإجابة الحالية">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2"/></svg>
          <span>إعادة توليد</span>
        </button>
        <button type="button" class="btn-user-msg-action" onclick="copyUserMessageText(${idx})" title="نسخ نص السؤال">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
          <span>نسخ السؤال</span>
        </button>
      </div>
    `;

    return `
      <div class="message-bubble ${isUser ? 'user' : 'assistant'}${msg.selection_research ? ' brief-comment' : ''}" id="chatMsg${idx}">
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
          ${(!isUser && msg.merged_from_compare) ? `
            <div class="chat-closed-badge" style="background:linear-gradient(135deg,rgba(15,118,110,0.14),rgba(217,119,6,0.14));border-color:rgba(217,119,6,0.45);color:#92400e;" title="نسخة محكمة ناتجة عن دمج بحثين وفق توصيات التحكيم مع استعادة الأختام والتدقيق الحتمي">
              <span>✨ نسخة مدمجة محكّمة${msg.merged_from ? ` — دمج «${escapeHtml(msg.merged_from.a || 'أ')}» و«${escapeHtml(msg.merged_from.b || 'ب')}»` : ''}</span>
            </div>
          ` : ''}
          ${(!isUser && msg.regenerated) ? `
            <div class="chat-regenerated-badge" title="إجابة أُعيد توليدها مع الإبقاء على الإجابة السابقة">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3"><path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2"/></svg>
              <span>إجابة معاد توليدها</span>
            </div>
          ` : ''}
          ${(!isUser && msg.research_closed) ? (
            (typeof _renderClosedToolbarHtml === 'function')
              ? _renderClosedToolbarHtml(session.messages, msg, idx)
              : `<div class="chat-closed-badge"><span>✅ النسخة النهائية المغلقة بعد دمج الاستدراكات</span></div>`
          ) : ''}
          ${(!isUser && msg.approved_as_final && !msg.research_closed && !msg.merged_from_compare) ? `
            <div class="chat-closed-toolbar">
              <div class="chat-closed-badge" title="نسخة نهائية معتمدة من الباحث — جاهزة للطباعة والملخص الصوتي والبودكاست دون وسم المسودة">
                <span>✅ النسخة النهائية المعتمدة</span>
              </div>
              <button type="button" class="btn-closed-tool" onclick="unapproveFinalDraft(${idx})" title="إلغاء الاعتماد وإرجاع هذه الإجابة إلى حالة المسودة">↩️ إلغاء الاعتماد</button>
            </div>
          ` : ''}
          ${(!isUser && msg.is_amendment_reply) ? `
            <div class="chat-regenerated-badge" style="background:rgba(124,58,237,0.12);color:#6d28d9;border-color:rgba(124,58,237,0.35);" title="جواب استدراك من قسم تحليل ونقد — يمكنك إغلاق البحث ودمجه بالنموذج الأساسي">
              <span>↩️ جواب استدراك — جاهز لإغلاق البحث ودمجه</span>
            </div>
          ` : ''}
          ${briefTitleHtml}
          ${parsedText}
          ${mediaHtml}
          ${msg.tool_figure ? `<div class="applied-tool-mount" data-tool-figure="1" data-tool-index="${idx}" style="min-height:780px;"></div>` : ''}
          ${msg.tool_html && !msg.tool_figure ? `<div class="applied-tool-mount" data-tool-html="1" data-tool-index="${idx}"></div>` : ''}
          ${msg.tool_web ? `<div class="applied-tool-mount" data-tool-web="1" data-tool-index="${idx}"></div>` : ''}
          ${chatWitnessesHtml(msg, idx)}
          ${tagsHtml}
          ${audioSummaryHtml}
          ${podcastHtml}
          ${presentationHtml}
          ${motionGraphicsHtml}
          ${mcpArtifactsHtml}
          ${typeof renderSimaArtifactCard === 'function' ? renderSimaArtifactCard(msg, idx) : ''}
          ${typeof smartTreesHtml === 'function' ? smartTreesHtml(msg, idx) : ''}
          ${typeof treeImagesHtml === 'function' ? treeImagesHtml(msg, idx) : ''}
          ${actionsBar}
        </div>
      </div>
    `;
  }).join('');

  // تشغيل الأدوات التفاعلية الحية (شجرة الأسانيد وخرائط Markmap) في رسائل الشات
  if (typeof autoRenderChatInteractiveWidgets === 'function') {
    try {
      autoRenderChatInteractiveWidgets(container);
    } catch (e) {
      console.warn('Interactive widgets render error:', e);
    }
  }
  mountChatAppliedWebTools(container, session);
  mountChatToolFigures(container, session);
  if (typeof mountSmartTreeCards === 'function') {
    try { mountSmartTreeCards(container, session); } catch (e) { console.warn('smart tree render error:', e); }
  }

  // تفعيل التحقق من صحة المنقول وتصفح الكتاب الأصلي للإحالات
  if (typeof window.enhanceProjectCitationsWithBookReader === 'function') {
    try {
      window.enhanceProjectCitationsWithBookReader(container);
      attachStoredWitnesses(container);
      attachFootnoteHover(container);
    } catch (e) {
      console.warn('Citation reader enhance error:', e);
    }
  }

  if (keepPosition) container.scrollTop = previousScroll;
  else scrollToBottom();
  buildChatTimeline(session);
}

if (!window._chatFnJumpBound) {
  window._chatFnJumpBound = true;
  let clearChatNoteMark = () => {
    document.querySelectorAll('.chat-fn-target').forEach((node) => node.classList.remove('chat-fn-target'));
    document.removeEventListener('mousemove', clearChatNoteMark);
  };
  document.addEventListener('click', (event) => {
    const link = event.target.closest && event.target.closest('a.chat-fn-ref, a.chat-fn-back');
    if (!link) return;
    const id = decodeURIComponent((link.getAttribute('href') || '').replace(/^#/, ''));
    const target = id && document.getElementById(id);
    if (!target) return;
    event.preventDefault();
    if (link.classList.contains('chat-fn-ref') && link.id) {
      const note = document.getElementById(id);
      const back = note && note.querySelector('a.chat-fn-back');
      if (back) back.setAttribute('href', `#${link.id}`);
    }
    document.removeEventListener('mousemove', clearChatNoteMark);
    document.querySelectorAll('.chat-fn-target').forEach((node) => node.classList.remove('chat-fn-target'));
    target.classList.add('chat-fn-target');
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const originX = event.clientX;
    const originY = event.clientY;
    clearChatNoteMark = (move) => {
      if (Math.abs(move.clientX - originX) < 4 && Math.abs(move.clientY - originY) < 4) return;
      document.querySelectorAll('.chat-fn-target').forEach((node) => node.classList.remove('chat-fn-target'));
      document.removeEventListener('mousemove', clearChatNoteMark);
    };
    document.addEventListener('mousemove', clearChatNoteMark);
  });
}

// =============================================================================
// دوال تصدير نتائج الشات البحثية إلى HTML و PDF
// =============================================================================
function exportChatMessageHtml(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages[idx]) return;
  const msg = session.messages[idx];
  const title = session.title || 'دراسة وتحقيق بحثي - منظومة المغني';
  const runData = {
    projectTitle: title,
    executedAt: new Date().toLocaleString('ar-SA'),
    directorModel: cleanModelDisplayName(msg.model || 'الذكاء الاصطناعي الأكاديمي'),
    rounds: [{
      round: 1,
      name: '',
      output: msg.content,
      executedAt: new Date().toLocaleString('ar-SA')
    }]
  };

  const filename = readingHtmlFilename(title);
  const printable = isFinalApprovedAnswer(session, idx);
  const htmlContent = (typeof window.buildStandaloneProjectHtml === 'function')
    ? window.buildStandaloneProjectHtml(runData, { portrait: true, downloadName: filename, printable })
    : msg.content;

  openChatReadingWindow(htmlContent, printable);
}

function readingHtmlFilename(title) {
  const base = String(title || 'قراءة')
    .replace(/[\\/:*?"<>|\u0000-\u001f]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 80) || 'قراءة';
  return `${base}.html`;
}

function openChatReadingWindow(htmlContent, printable) {
  const width = Math.min(860, Math.max(680, (window.screen.availWidth || 1200) - 80));
  const height = Math.max(720, (window.screen.availHeight || 900) - 40);
  const left = Math.max(0, Math.round(((window.screen.availWidth || width) - width) / 2));
  const win = window.open('', '_blank', `popup=yes,width=${width},height=${height},left=${left},top=16,resizable=yes,scrollbars=yes`);
  if (win && win !== window) {
    writeChatReadingDocument(win, htmlContent);
    showToast('تم فتح نافذة القراءة');
    setTimeout(() => { try { win.focus(); } catch (e) {} }, 200);
    return;
  }
  openChatReadingOverlay(htmlContent, printable);
  showToast('تم فتح نافذة القراءة');
}

function writeChatReadingDocument(win, htmlContent) {
  win.document.open();
  win.document.write(htmlContent);
  win.document.close();
  win.__readingSource = htmlContent;
}

/* طباعة محتوى تراكب القراءة/الطباعة من رأسه مباشرة: على الماك تُسلَّم
   الصفحة (مقسّمةً إن كانت ورقة طباعة) إلى غلاف التطبيق ليفتح لوحة
   طباعة النظام، وفي غيره تُطبع طباعة الإطار نفسه */
/* طباعة خام: فك روابط أرقام الحواشي من نسخة الطباعة وحدها */
function stripChatFootnoteLinks(html) {
  // الرقم يبقى داخل وسم بصنفه نفسه (مرتفعًا وأصغر كما كان) لكن بلا رابط
  const rawCss = '<style id="raw-print-css">span.pg-fn-call,span.pg-fn-marker,span.chat-fn-ref,span.chat-fn-back{color:inherit !important;font-weight:inherit !important;text-decoration:none !important;background:transparent !important;cursor:default}span.pg-fn-call,span.chat-fn-ref{vertical-align:super;line-height:0}span.chat-fn-ref{font-size:0.72em}</style>';
  const out = String(html || '')
    .replace(/<a\b[^>]*class="[^"]*pg-fn-call[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, '<span class="pg-fn-call">$1</span>')
    .replace(/<a\b[^>]*class="[^"]*pg-fn-marker[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, '<span class="pg-fn-marker">$1</span>')
    .replace(/<a\b[^>]*class="[^"]*chat-fn-ref[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, '<span class="chat-fn-ref">$1</span>')
    .replace(/<a\b[^>]*class="[^"]*chat-fn-back[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, '<span class="chat-fn-back">$1</span>')
    .replace(/<a\b[^>]*href="#(?:pgfn|pgcall|paper-fn)-[^"]*"[^>]*>([\s\S]*?)<\/a>/gi, '<span class="pg-fn-call">$1</span>');
  return out.includes('</head>') ? out.replace('</head>', rawCss + '\n</head>') : rawCss + out;
}

function printHtmlViaTempFrame(html) {
  const tmp = document.createElement('iframe');
  tmp.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden;';
  tmp.srcdoc = html;
  document.body.appendChild(tmp);
  tmp.addEventListener('load', () => {
    setTimeout(() => {
      try { tmp.contentWindow.focus(); tmp.contentWindow.print(); } catch (e) {}
      setTimeout(() => tmp.remove(), 1500);
    }, 400);
  });
}

/* ===== تصدير وورد: جمع بنية الورقة (فقرات وحواشٍ وأنماط مقاسة) ===== */
function wordRgbToHex(rgb) {
  const s = String(rgb || '');
  if (s.startsWith('rgba(0, 0, 0, 0')) return '';
  const m = s.match(/(\d+)[,\s]+(\d+)[,\s]+(\d+)/);
  if (!m) return '';
  return ((1 << 24) + (+m[1] << 16) + (+m[2] << 8) + +m[3]).toString(16).slice(1);
}

function wordMeasureStyle(el) {
  if (!el) return null;
  try {
    const cs = getComputedStyle(el);
    const font = (cs.fontFamily || '').split(',')[0].replace(/["']/g, '').trim();
    if (!font) return null;
    return {
      font,
      size: Math.round(parseFloat(cs.fontSize || '16') * 0.75 * 2) / 2,
      weight: parseInt(cs.fontWeight, 10) || 400,
      color: wordRgbToHex(cs.color),
    };
  } catch (e) { return null; }
}

function wordCleanRuns(runs) {
  const out = [];
  (runs || []).forEach((r) => {
    if (r.fn !== undefined) { out.push(r); return; }
    const t = String(r.t || '');
    if (!t) return;
    const prev = out[out.length - 1];
    if (prev && prev.fn === undefined && !!prev.b === !!r.b && !!prev.i === !!r.i && (prev.cls || '') === (r.cls || '')) {
      prev.t += t;
    } else {
      const nr = { t };
      if (r.b) nr.b = 1;
      if (r.i) nr.i = 1;
      if (r.cls) nr.cls = r.cls;
      out.push(nr);
    }
  });
  while (out.length && out[0].fn === undefined && !out[0].t.trim()) out.shift();
  while (out.length && out[out.length - 1].fn === undefined && !out[out.length - 1].t.trim()) out.pop();
  if (out.length && out[0].fn === undefined) out[0].t = out[0].t.replace(/^\s+/, '');
  if (out.length && out[out.length - 1].fn === undefined) out[out.length - 1].t = out[out.length - 1].t.replace(/\s+$/, '');
  return out;
}

function wordRunsFromNode(node, ctx, out) {
  node.childNodes.forEach((ch) => {
    if (ch.nodeType === 3) {
      if (ch.nodeValue) out.push({ t: ch.nodeValue });
      return;
    }
    if (ch.nodeType !== 1) return;
    const el = ch;
    if (el.hasAttribute('data-footnote-call')) {
      const fnIdx = ctx.callMap ? ctx.callMap.get(el) : undefined;
      if (fnIdx !== undefined && fnIdx >= 0) out.push({ fn: fnIdx });
      return;
    }
    const cls = typeof el.className === 'string' ? el.className : '';
    if (el.tagName === 'A') {
      const href = el.getAttribute('href') || '';
      const m = href.match(/paper-fn(\d+)/);
      if (m && ctx.defMap) {
        if (ctx.defMap.has(m[1])) out.push({ fn: ctx.defMap.get(m[1]) });
        return;
      }
      if (/pg-fn-call|pg-fn-marker|chat-fn-back/.test(cls)) return;
    }
    if (/(btn-verify-citation|btn-mcp-verify|chat-source-book|pg-fn-call|pg-fn-marker|chat-fn-back|no-print)/.test(cls)) return;
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'BUTTON') return;
    if (el.tagName === 'BR') { out.push({ t: '\n' }); return; }
    const sub = [];
    wordRunsFromNode(el, ctx, sub);
    const isB = el.tagName === 'B' || el.tagName === 'STRONG';
    const isI = el.tagName === 'I' || el.tagName === 'EM';
    let runCls = '';
    if (el.classList.contains('quran-verse')) runCls = 'quran';
    else if (el.classList.contains('hadith-text')) runCls = 'hadith';
    else if (el.classList.contains('quoted-text')) runCls = 'quote';
    sub.forEach((r) => {
      if (r.fn !== undefined) { out.push(r); return; }
      if (isB) r.b = 1;
      if (isI) r.i = 1;
      if (runCls && !r.cls) r.cls = runCls;
      out.push(r);
    });
  });
}

function wordBodyMeasureEl(doc) {
  const ps = Array.from(doc.querySelectorAll('.academic-text-content p'));
  let best = null;
  let bestLen = 0;
  ps.slice(0, 40).forEach((p) => {
    const len = (p.textContent || '').length;
    if (len > bestLen) { bestLen = len; best = p; }
  });
  return best || doc.querySelector('.paper-sheet p');
}

function buildWordPayload(doc) {
  const payload = { title: '', styles: {}, blocks: [], footnotes: [] };
  const titleEl = doc.querySelector('.paper-main-title');
  payload.title = titleEl ? titleEl.textContent.trim() : (doc.title || 'بحث');
  payload.styles = {
    title: wordMeasureStyle(titleEl),
    body: wordMeasureStyle(wordBodyMeasureEl(doc)),
    h: wordMeasureStyle(doc.querySelector('.academic-round-title') || doc.querySelector('.academic-subheading') || doc.querySelector('h2')),
    fn: wordMeasureStyle(doc.querySelector('[data-footnote-marker]') || doc.querySelector('.footnote-item')),
    biblio: wordMeasureStyle(doc.querySelector('.biblio-list li')),
    meta: wordMeasureStyle(doc.querySelector('.paper-sub-meta')),
    quran: wordMeasureStyle(doc.querySelector('.quran-verse')),
    hadith: wordMeasureStyle(doc.querySelector('.hadith-text')),
    quote: wordMeasureStyle(doc.querySelector('.quoted-text')),
  };
  const ctx = { callMap: new Map(), defMap: new Map() };
  const pages = Array.from(doc.querySelectorAll('.pagedjs_page'));
  if (pages.length) {
    pages.forEach((page) => {
      const calls = Array.from(page.querySelectorAll('[data-footnote-call]'));
      const markers = Array.from(page.querySelectorAll('.pagedjs_footnote_area [data-footnote-marker]'));
      calls.forEach((call, i) => {
        const mk = markers[i];
        if (!mk) { ctx.callMap.set(call, -1); return; }
        const clone = mk.cloneNode(true);
        clone.querySelectorAll('.pg-fn-marker, .btn-verify-citation, .btn-mcp-verify, script, style').forEach((n) => n.remove());
        const runs = [];
        wordRunsFromNode(clone, { callMap: new Map(), defMap: new Map() }, runs);
        ctx.callMap.set(call, payload.footnotes.length);
        payload.footnotes.push({ runs: wordCleanRuns(runs), n: i + 1 });
      });
    });
  } else {
    Array.from(doc.querySelectorAll('.footnote-list .footnote-item, p.footnote-line')).forEach((defEl) => {
      let num = '';
      const idm = (defEl.getAttribute('id') || '').match(/(\d+)/);
      const tm = (defEl.textContent || '').trim().match(/^\((\d+|[٠-٩]+)\)/);
      if (idm) num = idm[1];
      if (tm) num = String(tm[1]).replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d));
      if (!num) return;
      const clone = defEl.cloneNode(true);
      clone.querySelectorAll('a.chat-fn-back, .btn-verify-citation, .btn-mcp-verify, script, style').forEach((n) => n.remove());
      const runs = [];
      wordRunsFromNode(clone, { callMap: new Map(), defMap: new Map() }, runs);
      const cleaned = wordCleanRuns(runs);
      if (cleaned.length && cleaned[0].t) cleaned[0].t = cleaned[0].t.replace(/^\s*\((?:\d+|[٠-٩]+)\)\s*/, '');
      ctx.defMap.set(num, payload.footnotes.length);
      payload.footnotes.push({ runs: cleaned, n: payload.footnotes.length + 1 });
    });
  }
  const roots = pages.length
    ? pages.map((p) => p.querySelector('.pagedjs_area') || p)
    : [doc.querySelector('.paper-sheet') || doc.body];
  const blockSel = '.paper-main-title, .paper-bismillah, .paper-sub-meta, h1, h2, h3, h4, h5, h6, p, li';
  const tocBookmarkFromEl = (node) => {
    if (!node) return '';
    const id = String((node.getAttribute && node.getAttribute('id')) || '');
    let m = id.match(/paper-toc-h(\d+)/i);
    if (m) return `T${m[1]}`;
    const inner = node.querySelector && node.querySelector('[id^="paper-toc-h"]');
    if (!inner) return '';
    m = String(inner.getAttribute('id') || '').match(/paper-toc-h(\d+)/i);
    return m ? `T${m[1]}` : '';
  };
  const tocBookmarkFromHref = (node) => {
    const a = node && node.querySelector && node.querySelector('a[href*="paper-toc-h"]');
    if (!a) return '';
    const m = String(a.getAttribute('href') || '').match(/paper-toc-h(\d+)/i);
    return m ? `T${m[1]}` : '';
  };
  roots.forEach((root) => {
    if (!root) return;
    root.querySelectorAll(blockSel).forEach((el) => {
      if (el.closest('.pagedjs_footnote_area')) return;
      if (el.closest('.footnote-list') || el.classList.contains('footnote-line') || el.classList.contains('footnote-item')) return;
      const isTocTitle = el.classList.contains('paper-toc-title');
      const isTocRow = el.tagName === 'LI' && (
        el.closest('.paper-toc')
        || /\btoc-l[123]\b/.test(el.className || '')
        || el.querySelector('.toc-title, .toc-page, .toc-num')
      );
      if (isTocTitle || isTocRow) {
        if (isTocTitle) {
          payload.blocks.push({ kind: 'tocTitle', runs: [{ t: 'فهرس البحث', b: true }] });
        } else {
          const tocTitleEl = el.querySelector('.toc-title');
          const tocPageEl = el.querySelector('.toc-page');
          let tocText = (tocTitleEl ? tocTitleEl.textContent : el.textContent).replace(/\s+/g, ' ').trim();
          if (tocPageEl) tocText = tocText.replace(tocPageEl.textContent, '').replace(/\s+/g, ' ').trim();
          if (tocText) {
            const tocLvl = el.classList.contains('toc-l3') ? 3 : (el.classList.contains('toc-l2') ? 2 : 1);
            payload.blocks.push({
              kind: 'tocItem',
              lvl: tocLvl,
              bookmark: tocBookmarkFromHref(el),
              page: tocPageEl ? String(tocPageEl.textContent || '').trim() : '',
              runs: [{ t: tocText }],
            });
          }
        }
        return;
      }
      let kind = 'p';
      if (el.classList.contains('paper-main-title')) kind = 'title';
      else if (el.classList.contains('paper-sub-meta')) kind = 'meta';
      else if (el.classList.contains('paper-bismillah')) kind = 'bismillah';
      else if (el.classList.contains('biblio-title')) kind = 'biblioTitle';
      else if (el.closest('.apa-ref-list') || el.classList.contains('apa-ref')) kind = 'apaRef';
      else if (el.closest('.biblio-list')) kind = 'biblioItem';
      else if (/^H[1-6]$/.test(el.tagName) || el.classList.contains('academic-round-title') || el.classList.contains('academic-subheading')) kind = 'h';
      const runs = [];
      wordRunsFromNode(el, ctx, runs);
      const cleaned = wordCleanRuns(runs);
      if (!cleaned.length) return;
      // «النص المحقق» في المخطوطات يبدأ صفحة جديدة في وورد أيضًا
      if (el.classList.contains('ms-matn-start')) payload.blocks.push({ kind: 'pageBreak', runs: [] });
      const block = { kind, runs: cleaned };
      const hid = tocBookmarkFromEl(el);
      if (hid) block.bookmark = hid;
      payload.blocks.push(block);
    });
  });
  // لا فواصل صفحات قسرية: يصفّح وورد بتدفق طبيعي فيملأ الصفحات
  // ويقسّم الحواشي الطويلة، وترقيمه التلقائي متجدد كل صفحة في
  // المتن والحاشية معًا فلا ينفصل الرقمان أبدًا
  return payload;
}

async function exportWordFromDoc(doc) {
  const payload = buildWordPayload(doc);
  if (!payload.blocks.length) throw new Error('empty');
  const res = await fetch('/api/projects/export-docx', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('docx');
  const blob = await res.blob();
  const name = `${String(payload.title || 'بحث').replace(/[\s/\\:*?"<>|]+/g, '_').slice(0, 80) || 'بحث'}.docx`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

function printChatReadingFrame(raw) {
  const frame = document.getElementById('chatReadingFrame');
  if (!frame || !frame.contentWindow) return;
  const bridge = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.almoghni;
  let out = '';
  try {
    out = '<!DOCTYPE html>\n' + frame.contentDocument.documentElement.outerHTML;
    out = out.replace(/<script[^>]*paged\.polyfill[^>]*><\/script>/i, '');
    if (raw) out = stripChatFootnoteLinks(out);
  } catch (e) { out = ''; }
  if (bridge && out) {
    try {
      bridge.postMessage({ action: 'printHtml', html: out, base: location.origin + '/' });
      showToast(raw ? 'جارٍ فتح نافذة الطباعة الخام…' : 'جارٍ فتح نافذة طباعة النظام…');
      return;
    } catch (e) {}
  }
  if (raw && out) {
    printHtmlViaTempFrame(out);
    return;
  }
  try { frame.contentWindow.focus(); } catch (e) {}
  try { frame.contentWindow.print(); } catch (e) {}
}

function openChatReadingOverlay(htmlContent, printable) {
  let overlay = document.getElementById('chatReadingOverlay');
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'chatReadingOverlay';
    overlay.className = 'chat-reading-overlay';
    overlay.innerHTML = `
      <div class="chat-reading-window" role="dialog" aria-label="قراءة">
        <div class="chat-reading-head">
          <button type="button" class="chat-reading-print">🖨️ طباعة / حفظ PDF</button>
          <button type="button" class="chat-reading-print chat-reading-print-raw" title="نفس الطباعة لكن بأرقام حواشٍ غير مرتبطة: نص خام بلا روابط بين المتن والحاشية">🖨️ طباعة خام</button>
          <button type="button" class="chat-reading-print chat-reading-word" title="تصدير البحث ملف وورد DOCX بنفس التنسيق وبحواشٍ سفلية حقيقية">📝 تصدير وورد</button>
          <button type="button" class="chat-reading-close" aria-label="إغلاق">إغلاق</button>
        </div>
        <iframe id="chatReadingFrame" title="قراءة"></iframe>
      </div>`;
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) overlay.hidden = true;
    });
    overlay.querySelector('.chat-reading-close').addEventListener('click', () => {
      overlay.hidden = true;
    });
    overlay.querySelector('.chat-reading-print').addEventListener('click', () => {
      printChatReadingFrame(false);
    });
    overlay.querySelector('.chat-reading-print-raw').addEventListener('click', () => {
      printChatReadingFrame(true);
    });
    overlay.querySelector('.chat-reading-word').addEventListener('click', async () => {
      const fr = document.getElementById('chatReadingFrame');
      const fw = fr && fr.contentWindow;
      if (fw && typeof fw.exportPaperWord === 'function') { fw.exportPaperWord(); return; }
      if (!fr || !fr.contentDocument) return;
      try {
        await exportWordFromDoc(fr.contentDocument);
        showToast('تم تصدير ملف وورد');
      } catch (e) {
        showToast('تعذر تصدير ملف وورد');
      }
    });
    document.body.appendChild(overlay);
  }
  /* الطباعة من التراكب: للإجابة المعتمدة بلا وسم، ولغيرها «طباعة مسودة»
     موسومة داخل الورقة؛ القراءة وحدها بلا طباعة */
  const canPrint = printable !== false;
  overlay.querySelectorAll('.chat-reading-print:not(.chat-reading-word)').forEach((b) => {
    b.style.display = canPrint ? '' : 'none';
  });
  const mainPrintBtn = overlay.querySelector('.chat-reading-print:not(.chat-reading-print-raw):not(.chat-reading-word)');
  if (mainPrintBtn) {
    mainPrintBtn.textContent = printable === 'draft' ? '🖨️ طباعة مسودة / حفظ PDF' : '🖨️ طباعة / حفظ PDF';
  }
  const frame = overlay.querySelector('#chatReadingFrame');
  overlay.hidden = false;
  frame.onload = () => {
    try { frame.contentWindow.__readingSource = htmlContent; } catch (e) {}
  };
  frame.srcdoc = htmlContent;
}

function chatAnswerPaper(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages[idx]) return null;
  const msg = session.messages[idx];
  const title = chatMessagePaperTitle(msg, session);
  const output = msg.selection_research
    ? String(msg.content || '').replace(/^#{1,3}\s+[^\n]+\n+/, '')
    : msg.content;
  return {
    title,
    runData: {
      projectTitle: title,
      executedAt: new Date().toLocaleString('ar-SA'),
      directorModel: cleanModelDisplayName(msg.model || 'الذكاء الاصطناعي الأكاديمي'),
      bibliography: Array.isArray(msg.witnesses) ? msg.witnesses : [],
      rounds: [{
        round: 1,
        name: msg.selection_research ? title : '',
        output,
        executedAt: new Date().toLocaleString('ar-SA')
      }]
    }
  };
}

async function prepareChatAnswerShareFile(idx) {
  const paper = chatAnswerPaper(idx);
  if (!paper || typeof buildAcademicPaperHtml !== 'function') throw new Error('paper');
  const html = buildAcademicPaperHtml(paper.runData, { toolbar: false, forPdf: true });
  const res = await fetch('/api/projects/export-pdf', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ html, title: paper.title || 'قراءة' })
  });
  if (!res.ok) throw new Error('pdf');
  const blob = await res.blob();
  if (!blob || blob.size < 800) throw new Error('pdf-empty');
  const name = readingHtmlFilename(paper.title).replace(/\.html$/i, '') + '.pdf';
  return new File([blob], name, { type: 'application/pdf' });
}

async function exportChatMessagePdf(idx) {
  const paper = chatAnswerPaper(idx);
  if (!paper) return;
  if (typeof window.openAcademicPaperWindow === 'function') {
    const session = chatSessions.find(s => s.id === activeSessionId);
    const approved = session ? isFinalApprovedAnswer(session, idx) : true;
    window.openAcademicPaperWindow(paper.runData, approved ? true : 'draft');
    return;
  }
  showToast('تعذر تجهيز صفحة البحث للطباعة');
}

function exportChatMessageApa(idx) {
  const paper = chatAnswerPaper(idx);
  if (!paper) return;
  if (typeof window.openApaPaperWindow === 'function') {
    const session = chatSessions.find(s => s.id === activeSessionId);
    const approved = session ? isFinalApprovedAnswer(session, idx) : true;
    window.openApaPaperWindow(paper.runData, approved ? true : 'draft');
    return;
  }
  showToast('تعذر تجهيز صفحة APA');
}

function copyChatMessageText(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages[idx]) return;
  navigator.clipboard.writeText(session.messages[idx].content);
  showToast('تم نسخ نص النتيجة البحثية إلى الحافظة 📋');
}

// ملخص صوتي للإجابة المعتمدة: اختصار Gemini 3.8 Flash ثم نطق بصوت Algieba، يُحفظ في الرسالة ويُعرض بجانب زمنها
async function generateAudioSummary(idx, btn) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  if (!msg) return;
  if (msg.audio_summary && msg.audio_summary.url && !confirm('يوجد ملخص صوتي جاهز لهذه الإجابة. هل تريد إعادة توليده من جديد؟')) return;
  const original = btn ? btn.innerHTML : '';
  if (btn) { btn.disabled = true; btn.innerHTML = '⏳ جارٍ تجهيز الملخص الصوتي...'; }
  showToast('⏳ جارٍ تجهيز الملخص الصوتي: اختصار الإجابة ثم تحويلها إلى صوت، قد يستغرق حتى دقيقة...', 6000);
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/audio-summary', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: String(msg.content || ''), api_key: keys.openrouter || '', tts_model: (typeof defaultModel === 'function' ? defaultModel('tts') : '') }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.audio_url) throw new Error(data.detail || 'تعذر تجهيز الملخص الصوتي');
    msg.audio_summary = {
      url: data.audio_url,
      text: data.summary || '',
      voice: data.voice || 'Algieba',
      created_at: new Date().toISOString(),
    };
    saveChatSessions();
    renderSessionMessages(activeSessionId, { keepPosition: true });
    showToast('✅ جهز الملخص الصوتي: تجده بجانب زمن الإجابة للاستماع والتنزيل والمشاركة');
  } catch (e) {
    showToast('❌ ' + (e.message || 'تعذر تجهيز الملخص الصوتي'), 6000);
    if (btn) { btn.disabled = false; btn.innerHTML = original; }
  }
}

async function shareAudioSummary(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.audio_summary;
  if (!info || !info.url) return;
  const absolute = new URL(info.url, window.location.origin).href;
  try {
    const resp = await fetch(info.url);
    if (resp.ok) {
      const blob = await resp.blob();
      const ext = (String(info.url).split('.').pop() || 'wav').toLowerCase();
      const file = new File([blob], `ملخص-صوتي-المغني.${ext}`, { type: blob.type || (ext === 'mp3' ? 'audio/mpeg' : 'audio/wav') });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: 'ملخص صوتي — المغني' });
        return;
      }
    }
  } catch (e) { /* تُجرَّب مشاركة الرابط بعدها */ }
  if (navigator.share) {
    try { await navigator.share({ title: 'ملخص صوتي — المغني', url: absolute }); return; } catch (e) { /* تُنسخ بعدها */ }
  }
  try {
    await navigator.clipboard.writeText(absolute);
    showToast('نُسخ رابط الملف الصوتي — الصقه أين تشاء لمشاركته 🔗');
  } catch (e) {
    showToast('تعذرت المشاركة تلقائيًا؛ نزّل الملف ثم شاركه يدويًا', 5000);
  }
}

async function copyTextToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (_) {}
    ta.remove();
    return ok;
  }
}

async function copyAudioSummaryText(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const text = msg && msg.audio_summary && msg.audio_summary.text;
  if (!text) return;
  const ok = await copyTextToClipboard(text);
  if (typeof showToast === 'function') showToast(ok ? 'نُسخ نص الملخص الصوتي كاملًا 📋' : 'تعذر النسخ التلقائي — افتح «نص الملخص» وانسخه يدويًا', 4000);
}

async function copyPodcastScript(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.podcast;
  if (!info || !Array.isArray(info.script) || !info.script.length) return;
  const lines = info.script.map(t => `${t.speaker} (${t.role || ''}): ${t.text}`);
  const text = (info.title ? `🎙️ بودكاست حواري — ${info.title}\n\n` : '') + lines.join('\n\n');
  const ok = await copyTextToClipboard(text);
  if (typeof showToast === 'function') showToast(ok ? 'نُسخ نص الحوار كاملًا بالأدوار 📋' : 'تعذر النسخ التلقائي — افتح «نص الحوار» وانسخه يدويًا', 4000);
}

function toggleAudioSummaryText(idx, btn) {
  const el = document.getElementById(`audioSummaryText${idx}`);
  if (!el) return;
  el.hidden = !el.hidden;
  if (btn) btn.textContent = el.hidden ? '📝 نص الملخص' : '📝 إخفاء النص';
}

// بودكاست حواري من الإجابة المعتمدة: محمد المقدّم (Iapetus) يحاور إبراهيم المجيب (Algieba)
async function generatePodcast(idx, btn) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  if (!msg) return;
  if (msg.podcast && msg.podcast.url && !confirm('يوجد بودكاست حواري جاهز لهذه الإجابة. هل تريد إعادة توليده من جديد؟')) return;
  const original = btn ? btn.innerHTML : '';
  if (btn) { btn.disabled = true; btn.innerHTML = '⏳ جارٍ تجهيز البودكاست...'; }
  showToast('⏳ جارٍ تجهيز البودكاست الحواري: صياغة حوار محمد وإبراهيم ثم نطق كل دور بصوته، قد يستغرق بضع دقائق للبحوث الطويلة...', 8000);
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/podcast', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: String(msg.content || ''), api_key: keys.openrouter || '', tts_model: (typeof defaultModel === 'function' ? defaultModel('tts') : '') }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.audio_url) throw new Error(data.detail || 'تعذر تجهيز البودكاست');
    msg.podcast = {
      url: data.audio_url,
      title: data.title || '',
      sources_text: data.sources_text || '',
      script: Array.isArray(data.script) ? data.script : [],
      voices: data.voices || {},
      created_at: new Date().toISOString(),
    };
    saveChatSessions();
    renderSessionMessages(activeSessionId, { keepPosition: true });
    showToast('✅ جهز البودكاست الحواري: استمع إليه أو نزّله أو شاركه من بطاقته بجانب الإجابة');
  } catch (e) {
    showToast('❌ ' + (e.message || 'تعذر تجهيز البودكاست'), 8000);
    if (btn) { btn.disabled = false; btn.innerHTML = original; }
  }
}

async function sharePodcast(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.podcast;
  if (!info || !info.url) return;
  const absolute = new URL(info.url, window.location.origin).href;
  try {
    const resp = await fetch(info.url);
    if (resp.ok) {
      const blob = await resp.blob();
      const ext = (String(info.url).split('.').pop() || 'mp3').toLowerCase();
      const file = new File([blob], `بودكاست-حواري-المغني.${ext}`, { type: blob.type || (ext === 'mp3' ? 'audio/mpeg' : 'audio/wav') });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: 'بودكاست حواري — المغني' });
        return;
      }
    }
  } catch (e) { /* تُجرَّب مشاركة الرابط بعدها */ }
  if (navigator.share) {
    try { await navigator.share({ title: 'بودكاست حواري — المغني', url: absolute }); return; } catch (e) { /* تُنسخ بعدها */ }
  }
  try {
    await navigator.clipboard.writeText(absolute);
    showToast('نُسخ رابط البودكاست — الصقه أين تشاء لمشاركته 🔗');
  } catch (e) {
    showToast('تعذرت المشاركة تلقائيًا؛ نزّل الملف ثم شاركه يدويًا', 5000);
  }
}

// غلاف حلقة مولّد محليًا (كانفس): تدرّج هادئ بهوية المغني وعنوان الحلقة — ليُنشر منشورًا مصوّرًا عن الحلقة
function makePodcastCoverBlob(title) {
  return new Promise((resolve, reject) => {
    try {
      const canvas = document.createElement('canvas');
      canvas.width = 1200;
      canvas.height = 630;
      const ctx = canvas.getContext('2d');
      const grad = ctx.createLinearGradient(0, 0, 1200, 630);
      grad.addColorStop(0, '#16324a');
      grad.addColorStop(0.6, '#1f4d5a');
      grad.addColorStop(1, '#7a4b21');
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 1200, 630);
      ctx.strokeStyle = 'rgba(255,255,255,0.16)';
      for (let i = 0; i < 5; i++) {
        ctx.beginPath();
        ctx.arc(1080 - i * 30, 80 + i * 14, 130 + i * 42, 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.direction = 'rtl';
      ctx.textAlign = 'center';
      ctx.fillStyle = '#f5d9a8';
      ctx.font = '700 44px "Amiri", serif';
      ctx.fillText('🎙️ بودكاست حواري', 600, 150);
      ctx.fillStyle = '#ffffff';
      ctx.font = '700 58px "Amiri", serif';
      const words = String(title || 'حلقة علمية').split(/\s+/);
      const lines = [];
      let line = '';
      for (const w of words) {
        const trial = line ? line + ' ' + w : w;
        if (ctx.measureText(trial).width > 980 && line) { lines.push(line); line = w; } else line = trial;
      }
      if (line) lines.push(line);
      lines.slice(0, 3).forEach((l, i) => ctx.fillText(l, 600, 262 + i * 84));
      ctx.fillStyle = 'rgba(255,255,255,0.88)';
      ctx.font = '32px "Amiri", serif';
      ctx.fillText('محمد يستضيف إبراهيم — من بحوث المغني الموثّقة', 600, 262 + Math.min(lines.length, 3) * 84 + 66);
      canvas.toBlob(b => (b ? resolve(b) : reject(new Error('تعذر توليد الغلاف'))), 'image/png');
    } catch (e) { reject(e); }
  });
}

async function publishPodcast(idx, btn) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.podcast;
  if (!info || !info.url) return;
  const original = btn ? btn.innerHTML : '';
  if (btn) { btn.disabled = true; btn.innerHTML = '⏳ تجهيز فيديو الحلقة…'; }
  try {
    // منصات كتيك توك لا تقبل الصور الصامتة: يُنشر البودكاست فيديو MP4 (غلاف + صوت الحلقة كاملًا)
    // تيك توك يشترط ٢٣–٦٠ إطارًا/ثانية: أي فيديو محفوظ بمعدل أقدم يُعاد توليده بالمعدل الصحيح
    if (!info.video_url || info.video_fps !== 30) {
      const cover = await makePodcastCoverBlob(info.title || 'بودكاست حواري');
      const fd = new FormData();
      fd.append('file', cover, 'podcast-cover.png');
      const upRes = await fetch('/api/chat/upload', { method: 'POST', body: fd });
      const up = await upRes.json().catch(() => ({}));
      if (!upRes.ok || !up.file_url) throw new Error(up.error || 'تعذر رفع غلاف الحلقة');
      if (typeof showToast === 'function') showToast('⏳ جارٍ تحويل الحلقة إلى فيديو بصوتها الكامل لنشره في منصات الفيديو…', 6000);
      const vRes = await fetch('/api/chat/podcast/video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ audio_url: info.url, cover_url: up.file_url }),
      });
      const vData = await vRes.json().catch(() => ({}));
      if (!vRes.ok || !vData.video_url) throw new Error(vData.detail || 'تعذر تحويل الحلقة إلى فيديو');
      info.video_url = vData.video_url;
      info.video_fps = 30;
      saveChatSessions();
    }
    const caption = [
      `🎙️ بودكاست حواري — ${info.title || 'حلقة علمية'}`,
      'حلقة حوارية بين محمد المقدّم وإبراهيم الضيف، مولّدة من بحوث «المغني» الموثّقة بالمكتبة الشاملة.',
      info.sources_text ? `\n📚 مصادر الحلقة:\n${String(info.sources_text).slice(0, 1100)}` : '',
    ].filter(Boolean).join('\n');
    if (typeof window.openDesignVideoPublish === 'function') window.openDesignVideoPublish(info.video_url, caption);
    else if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
  } catch (e) {
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر تجهيز نشر الحلقة'), 8000);
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = original; }
  }
}

function togglePodcastText(idx, btn) {
  const el = document.getElementById(`podcastText${idx}`);
  if (!el) return;
  el.hidden = !el.hidden;
  if (btn) btn.textContent = el.hidden ? '📝 نص الحوار' : '📝 إخفاء النص';
}

// خيارات العرض التقديمي: محفوظة، وتُبذر أول مرة من خيارات التصاميم (نموذج الصورة والألوان)
const PRES_OPTIONS_KEY = 'almujtahed_presentation_options_v1';

function loadPresentationOptions() {
  const dflt = {
    text_mode: 'editable',
    voiceover: true,
    // نموذج الصورة من «النماذج الافتراضية» في إعدادات المنظومة وحدها
    image_model: (typeof defaultModel === 'function' ? defaultModel('image') : 'gpt54'),
    slides: 'auto',
    design_mode: 'with',
    explained_style: 'photos',
    orientation: 'landscape',
    colors: { mode: 'default', img: [{ hex: '#16324a', pct: 60 }, { hex: '#2e7d74', pct: 25 }, { hex: '#e2725b', pct: 15 }], fonts: { title: '#ffffff', body: '#ffffff' } },
  };
  try {
    const savedMode = localStorage.getItem('almujtahed_designs_imagemode_v1');
    if (['without', 'none'].includes(savedMode)) dflt.design_mode = savedMode;
    const dc = JSON.parse(localStorage.getItem('almujtahed_designs_colors_v1') || 'null');
    if (dc) {
      if (dc.mode === 'custom') dflt.colors.mode = 'custom';
      if (Array.isArray(dc.img)) dflt.colors.img = dflt.colors.img.map((c, i) => ({ hex: (dc.img[i] && dc.img[i].hex) || c.hex, pct: (dc.img[i] && dc.img[i].pct) || c.pct }));
      if (dc.fonts) { dflt.colors.fonts.title = dc.fonts.title || dflt.colors.fonts.title; dflt.colors.fonts.body = dc.fonts.body || dflt.colors.fonts.body; }
    }
  } catch (e) { /* بذرة افتراضية */ }
  try {
    const p = JSON.parse(localStorage.getItem(PRES_OPTIONS_KEY) || 'null');
    if (p) {
      if (p.text_mode === 'embedded') dflt.text_mode = 'embedded';
      if (p.voiceover === false) dflt.voiceover = false;
      if (['auto', '6', '8', '10', '12', '14', '16'].includes(String(p.slides))) dflt.slides = String(p.slides);
      if (['without', 'none', 'explained'].includes(p.design_mode)) dflt.design_mode = p.design_mode;
      if (p.explained_style === 'icons') dflt.explained_style = 'icons';
      if (p.orientation === 'portrait') dflt.orientation = 'portrait';
      if (p.colors) {
        if (p.colors.mode === 'custom') dflt.colors.mode = 'custom'; else if (p.colors.mode === 'default') dflt.colors.mode = 'default';
        if (Array.isArray(p.colors.img)) dflt.colors.img = dflt.colors.img.map((c, i) => ({ hex: (p.colors.img[i] && p.colors.img[i].hex) || c.hex, pct: (p.colors.img[i] && p.colors.img[i].pct) || c.pct }));
        if (p.colors.fonts) { dflt.colors.fonts.title = p.colors.fonts.title || dflt.colors.fonts.title; dflt.colors.fonts.body = p.colors.fonts.body || dflt.colors.fonts.body; }
      }
    }
  } catch (e) { /* بذرة افتراضية */ }
  return dflt;
}

function savePresentationOptions(opts) {
  try { localStorage.setItem(PRES_OPTIONS_KEY, JSON.stringify(opts)); } catch (e) {}
}

function openPresentationOptions(idx, btn, scanCtx) {
  let modal = document.getElementById('presentationOptionsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'presentationOptionsModal';
    modal.className = 'pres-modal-overlay';
    modal.innerHTML = `
      <div class="pres-modal" role="dialog" aria-modal="true">
        <div class="pres-modal-head">
          <span>📊 خيارات العرض التقديمي</span>
          <button type="button" class="pres-modal-close" onclick="closePresentationOptions()" aria-label="إغلاق">✕</button>
        </div>
        <div class="pres-modal-body">
          <div class="pres-opt-label">أسلوب نص الشريحة</div>
          <label class="pres-radio-card"><input type="radio" name="presTextMode" value="editable"> <span><b>نصوص قابلة للتحرير</b><small>نص عربي أصيل فوق صورة بلا حروف — تعدّله بنفسك داخل PowerPoint</small></span></label>
          <label class="pres-radio-card"><input type="radio" name="presTextMode" value="embedded"> <span><b>نصوص مدمجة في الصورة</b><small>النموذج يرسم العنوان والنقاط داخل الصورة نفسها متوافقة مع التعليق الصوتي — قد لا يضبط إملاء العربية دائمًا</small></span></label>
          <div class="pres-opt-label">الشرح الصوتي المصاحب للشرائح</div>
          <label class="pres-radio-card"><input type="radio" name="presVoiceover" value="on"> <span><b>تفعيل</b><small>تعليق صوتي مدمج في كل شريحة يُسمع أثناء العرض</small></span></label>
          <label class="pres-radio-card"><input type="radio" name="presVoiceover" value="off"> <span><b>تعطيل</b><small>شرائح بصرية فقط بلا أصوات — إنشاء أسرع وأرخص، ويبقى نص التعليق في ملاحظات المحاضر</small></span></label>
          <div class="pres-opt-hint">نموذج رسم الصور يُضبط من «النماذج الافتراضية» في إعدادات المنظومة.</div>
          <div class="pres-opt-label">عدد الشرائح</div>
          <select id="presSlideCount" class="pres-select">
            <option value="auto">تلقائي — بحسب طول الإجابة (٦–١٤)</option>
            <option value="6">٦ شرائح</option>
            <option value="8">٨ شرائح</option>
            <option value="10">١٠ شرائح</option>
            <option value="12">١٢ شريحة</option>
            <option value="14">١٤ شريحة</option>
            <option value="16">١٦ شريحة</option>
          </select>
          <div class="pres-opt-label">اتجاه الشريحة</div>
          <select id="presOrientation" class="pres-select">
            <option value="landscape">🖥️ أفقي 16:9 — للعرض على الشاشات</option>
            <option value="portrait">📱 طولي 9:16 — للجوال ومنصات التواصل (تيك توك/ريلز/شورتس)</option>
          </select>
          <div class="pres-opt-hint">في الوضع الطولي تُرسم صور الشرائح طوليًا ويخرج ملف PowerPoint بمقاس طولي، وفيديو النشر منه طولي 720×1280 جاهز للمنصات.</div>
          <div class="pres-opt-label">نوع التصميم</div>
          <select id="presDesignMode" class="pres-select">
            <option value="with">🖼️ تصميم بصور</option>
            <option value="without">🚫 تصميم بدون صور — بلا أي كائن حي</option>
            <option value="none">📝 بلا صور مطلقًا — خط عربي ونص فقط</option>
            <option value="explained">📊 شرح مصور — تشجير وهياكل بصرية شرحية</option>
          </select>
          <div class="pres-opt-hint">«شرح مصور»: كل شريحة رسم شرحي متكامل (تشجير خلافات العلماء، سلاسل أسانيد، خرائط رحلات، خطوط زمنية...)، وتُرسم نصوصه داخل الرسم دائمًا، والأشخاص من الخلف فقط بلا وجوه.</div>
          <div id="presExplainedStyleBox" hidden>
            <div class="pres-opt-label">أسلوب الشرح المصور</div>
            <label class="pres-radio-card"><input type="radio" name="presExplainedStyle" value="photos"> <span><b>📷 شرح مصور بصور حقيقية</b><small>صور فوتوغرافية حقيقية مصغرة داخل عقد الرسم الشرحي توضح كل عنصر</small></span></label>
            <label class="pres-radio-card"><input type="radio" name="presExplainedStyle" value="icons"> <span><b>🔷 شرح مصور بأيقونات</b><small>أيقونات ورموز مسطحة بسيطة داخل العقد بدل الصور الفوتوغرافية — رسم أنظف وأخف</small></span></label>
          </div>
          <div class="pres-opt-label">ألوان الشريحة</div>
          <label class="pres-radio-card"><input type="radio" name="presColorsMode" value="default"> <span><b>الألوان الافتراضية</b><small>هوية المغني الهادئة المعتمدة</small></span></label>
          <label class="pres-radio-card"><input type="radio" name="presColorsMode" value="custom"> <span><b>ألوان مخصصة</b><small>ثلاثة ألوان لصورة الشريحة بنسب سيادة، وألوان خطوط النص القابل للتحرير</small></span></label>
          <div id="presCustomColors" class="pres-custom-colors" hidden>
            ${[0, 1, 2].map(i => `<div class="pres-color-row"><span class="pres-color-name">لون ${['رئيسي', 'ثانوي', 'لمسة'][i]}</span><input type="color" id="presImgColor${i}"><input type="number" id="presImgPct${i}" class="pres-pct" min="0" max="100" step="5"><span>٪</span></div>`).join('')}
            <div class="pres-color-row"><span class="pres-color-name">خط العناوين</span><input type="color" id="presFontTitle"></div>
            <div class="pres-color-row"><span class="pres-color-name">خط النقاط</span><input type="color" id="presFontBody"></div>
          </div>
        </div>
        <div class="pres-modal-foot">
          <button type="button" class="btn-msg-export" id="presBackToScanBtn" onclick="backToSmartTreeScan()" hidden>↩ رجوع إلى قائمة المسح</button>
          <button type="button" class="btn-msg-export" onclick="closePresentationOptions()">إلغاء</button>
          <button type="button" class="btn-msg-export pres-start-btn" onclick="confirmPresentationOptions()">📊 بدء الإنشاء</button>
        </div>
      </div>`;
    document.body.appendChild(modal);
    modal.addEventListener('click', (e) => { if (e.target === modal) closePresentationOptions(); });
    modal.querySelectorAll('input[name="presColorsMode"]').forEach(r => r.addEventListener('change', syncPresCustomColorsVisibility));
    modal.querySelector('#presDesignMode').addEventListener('change', syncPresExplainedStyleVisibility);
  }
  const opts = loadPresentationOptions();
  modal.querySelector(`input[name="presTextMode"][value="${opts.text_mode}"]`).checked = true;
  modal.querySelector(`input[name="presVoiceover"][value="${opts.voiceover ? 'on' : 'off'}"]`).checked = true;
  modal.querySelector(`input[name="presColorsMode"][value="${opts.colors.mode}"]`).checked = true;
  modal.querySelector('#presSlideCount').value = opts.slides;
  const presOrient = modal.querySelector('#presOrientation');
  if (presOrient) presOrient.value = opts.orientation === 'portrait' ? 'portrait' : 'landscape';
  modal.querySelector('#presDesignMode').value = opts.design_mode;
  modal.querySelector(`input[name="presExplainedStyle"][value="${opts.explained_style}"]`).checked = true;
  opts.colors.img.forEach((c, i) => {
    modal.querySelector(`#presImgColor${i}`).value = c.hex;
    modal.querySelector(`#presImgPct${i}`).value = c.pct;
  });
  modal.querySelector('#presFontTitle').value = opts.colors.fonts.title;
  modal.querySelector('#presFontBody').value = opts.colors.fonts.body;
  syncPresCustomColorsVisibility();
  syncPresExplainedStyleVisibility();
  window._presTarget = { idx, btn, scan: scanCtx || null };
  // زر الرجوع لقائمة المسح يظهر فقط حين فُتحت النافذة من مسح ذكي
  const backBtn = modal.querySelector('#presBackToScanBtn');
  if (backBtn) backBtn.hidden = !scanCtx;
  modal.hidden = false;
}

function syncPresCustomColorsVisibility() {
  const modal = document.getElementById('presentationOptionsModal');
  if (!modal) return;
  const checked = modal.querySelector('input[name="presColorsMode"]:checked');
  const box = modal.querySelector('#presCustomColors');
  if (box) box.hidden = !(checked && checked.value === 'custom');
}

function syncPresExplainedStyleVisibility() {
  const modal = document.getElementById('presentationOptionsModal');
  if (!modal) return;
  const sel = modal.querySelector('#presDesignMode');
  const box = modal.querySelector('#presExplainedStyleBox');
  if (box) box.hidden = !(sel && sel.value === 'explained');
}

function closePresentationOptions() {
  const modal = document.getElementById('presentationOptionsModal');
  if (modal) modal.hidden = true;
}

function confirmPresentationOptions() {
  const modal = document.getElementById('presentationOptionsModal');
  const target = window._presTarget || {};
  if (!modal) return;
  const hex = (v, fb) => (/^#[0-9a-fA-F]{6}$/.test(v || '') ? v : fb);
  const opts = {
    text_mode: modal.querySelector('input[name="presTextMode"]:checked').value === 'embedded' ? 'embedded' : 'editable',
    voiceover: modal.querySelector('input[name="presVoiceover"]:checked').value === 'on',
    image_model: (typeof defaultModel === 'function' ? defaultModel('image') : 'gpt54'),
    slides: modal.querySelector('#presSlideCount').value,
    orientation: (modal.querySelector('#presOrientation') || {}).value === 'portrait' ? 'portrait' : 'landscape',
    design_mode: modal.querySelector('#presDesignMode').value,
    explained_style: modal.querySelector('input[name="presExplainedStyle"]:checked').value === 'icons' ? 'icons' : 'photos',
    colors: {
      mode: modal.querySelector('input[name="presColorsMode"]:checked').value === 'custom' ? 'custom' : 'default',
      img: [0, 1, 2].map(i => ({ hex: hex(modal.querySelector(`#presImgColor${i}`).value, '#16324a'), pct: Math.max(0, Math.min(100, parseInt(modal.querySelector(`#presImgPct${i}`).value, 10) || 0)) })),
      fonts: { title: hex(modal.querySelector('#presFontTitle').value, '#ffffff'), body: hex(modal.querySelector('#presFontBody').value, '#ffffff') },
    },
  };
  savePresentationOptions(opts);
  closePresentationOptions();
  if (target.scan) runPresentationScanJob(opts, target.scan);
  else runPresentationJob(target.idx, target.btn, opts);
}

// إنشاء عرض PowerPoint بصري صوتي من الإجابة المعتمدة: يفتح نافذة الخيارات أولًا
async function startPresentation(idx, btn) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  if (!msg) return;
  if (msg.presentation && msg.presentation.url && !confirm('يوجد عرض تقديمي جاهز لهذه الإجابة. هل تريد إنشاء عرض جديد؟')) return;
  openPresentationOptions(idx, btn);
}

// تشغيل وظيفة إنشاء العرض بالخيارات المختارة مع استطلاع للتقدم
async function runPresentationJob(idx, btn, options) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  if (!msg) return;
  const original = btn ? btn.innerHTML : '';
  const setLabel = (t) => { if (btn) { btn.disabled = true; btn.innerHTML = t; } };
  const restore = () => { if (btn) { btn.disabled = false; btn.innerHTML = original; } };
  setLabel('⏳ جارٍ بدء إنشاء العرض...');
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/presentation/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: String(msg.content || ''), api_key: keys.openrouter || '', text_mode: options.text_mode, voiceover: options.voiceover, image_model: options.image_model, tts_model: (typeof defaultModel === 'function' ? defaultModel('tts') : ''), colors: options.colors, design_mode: options.design_mode, explained_style: options.explained_style, orientation: options.orientation || 'landscape', slide_count: options.slides === 'auto' ? null : parseInt(options.slides, 10) }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.job_id) throw new Error(data.detail || 'تعذر بدء إنشاء العرض');
    showToast('⏳ بدأ إنشاء العرض التقديمي: هيكلة ثم صورة وصوت لكل شريحة، قد يستغرق بضع دقائق...', 7000);
    const poll = async () => {
      try {
        const r = await fetch(`/api/chat/presentation/status/${data.job_id}`);
        const st = await r.json().catch(() => ({}));
        if (st.status === 'done') {
          msg.presentation = {
            url: st.pptx_url,
            title: st.deck_title || '',
            slides: st.slides || 0,
            voice: options.voiceover === false ? '' : 'Algieba',
            orientation: options.orientation || 'landscape',
            created_at: new Date().toISOString(),
          };
          saveChatSessions();
          renderSessionMessages(activeSessionId, { keepPosition: true });
          showToast('✅ اكتمل العرض التقديمي: نزّله أو شاركه من بطاقته تحت الإجابة', 6000);
          return;
        }
        if (st.status === 'error' || !r.ok) throw new Error(st.message || st.detail || 'تعذر إنشاء العرض');
        setLabel(`⏳ ${st.message || 'جارٍ إنشاء العرض...'}`);
        setTimeout(poll, 3000);
      } catch (e) {
        showToast('❌ ' + (e.message || 'تعذر إنشاء العرض'), 8000);
        restore();
      }
    };
    setTimeout(poll, 1500);
  } catch (e) {
    showToast('❌ ' + (e.message || 'تعذر إنشاء العرض'), 8000);
    restore();
  }
}

async function sharePresentation(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.presentation;
  if (!info || !info.url) return;
  const absolute = new URL(info.url, window.location.origin).href;
  try {
    const resp = await fetch(info.url);
    if (resp.ok) {
      const blob = await resp.blob();
      const file = new File([blob], 'عرض-تقديمي-المغني.pptx', { type: blob.type || 'application/vnd.openxmlformats-officedocument.presentationml.presentation' });
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: 'عرض تقديمي — المغني' });
        return;
      }
    }
  } catch (e) { /* تُجرَّب مشاركة الرابط بعدها */ }
  if (navigator.share) {
    try { await navigator.share({ title: 'عرض تقديمي — المغني', url: absolute }); return; } catch (e) { /* تُنسخ بعدها */ }
  }
  try {
    await navigator.clipboard.writeText(absolute);
    showToast('نُسخ رابط ملف العرض — الصقه أين تشاء لمشاركته 🔗');
  } catch (e) {
    showToast('تعذرت المشاركة تلقائيًا؛ نزّل الملف ثم شاركه يدويًا', 5000);
  }
}

// نشر العرض التقديمي كفيديو: تحويل شرائحه بأصواتها إلى MP4 ثم فتح نافذة النشر بوضع الفيديو
async function publishPresentationVideo(idx, btn) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  const msg = session && session.messages && session.messages[idx];
  const info = msg && msg.presentation;
  if (!info || !info.url) return;
  const original = btn ? btn.innerHTML : '';
  if (btn) { btn.disabled = true; btn.innerHTML = '⏳ تجهيز الفيديو…'; }
  try {
    if (!info.video_url) {
      if (typeof showToast === 'function') showToast('⏳ جارٍ تحويل العرض إلى فيديو: كل شريحة بصورتها وصوتها وبمدته، قد يستغرق دقيقة أو أكثر…', 8000);
      const res = await fetch('/api/chat/presentation/video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pptx_url: info.url }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.video_url) throw new Error(data.detail || 'تعذر تحويل العرض إلى فيديو');
      info.video_url = data.video_url;
      saveChatSessions();
      renderChatMessages();
    }
    const caption = [
      `📊 ${info.title || 'عرض تقديمي'}`,
      'عرض تقديمي بصري صوتي مولّد من بحوث «المغني» الموثّقة بالمكتبة الشاملة' + (info.slides ? ` — ${info.slides} شرائح` : '') + '.',
    ].join('\n');
    if (typeof window.openDesignVideoPublish === 'function') window.openDesignVideoPublish(info.video_url, caption);
    else if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
  } catch (e) {
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر تجهيز نشر العرض كفيديو'), 8000);
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = original; }
  }
}

function cleanModelDisplayName(modelId) {
  if (!modelId) return 'المغني الذكي';
  if (modelId === 'local-almojtahed-8b') return 'المغني 8B (محلي)';
  const parts = modelId.split('/');
  return parts.length > 1 ? parts[1] : modelId;
}

// معالجة الضغط على Enter في مربع الكتابة
// ================= أوامر البحث الجاهزة (قائمة السلاش) =================
const RESEARCH_COMMANDS = [
  { id: 'plan', label: 'خطة بحث', desc: 'يبني معك تقسيم البحث وجولاته قبل التنفيذ', soon: true },
  { id: 'general', label: 'بحث عام', desc: 'توزيع متوازن بين الفنون بلا طغيان فن' },
  { id: 'fiqh-long', label: 'بحث فقهي مطول', desc: 'تصوير وسبب خلاف وتخريج وأقوال ومناقشة وترجيح' },
  { id: 'fiqh-mid', label: 'بحث فقهي متوسط', desc: 'هيكل فقهي كامل بإطالة متوسطة' },
  { id: 'fiqh-short', label: 'بحث فقهي مختصر', desc: 'الأقوال معينة والراجح ودليله' },
  { id: 'hadith-long', label: 'بحث حديثي مطول', desc: 'طرق وتخريج وعلل وحكم وشرح' },
  { id: 'hadith-mid', label: 'بحث حديثي متوسط', desc: 'تخريج وحكم بهيكل متوسط' },
  { id: 'hadith-short', label: 'بحث حديثي مختصر', desc: 'المصادر الأصلية وخلاصة الحكم' },
  { id: 'tafsir-long', label: 'بحث تفسيري مطول', desc: 'أقوال السلف والمفسرون طبقة طبقة' },
  { id: 'tafsir-mid', label: 'بحث تفسيري متوسط', desc: 'أقوال المفسرين والترجيح متوسطاً' },
  { id: 'tafsir-short', label: 'بحث تفسيري مختصر', desc: 'المعنى وأمهات الأقوال والراجح' },
  { id: 'aqidah-long', label: 'بحث عقدي مطول', desc: 'مقالات المدارس من كتبها ومناقشة محايدة' },
  { id: 'aqidah-mid', label: 'بحث عقدي متوسط', desc: 'المقالات والأدلة باختصار متوسط' },
  { id: 'aqidah-short', label: 'بحث عقدي مختصر', desc: 'تحرير النزاع والراجح ودليله' },
  { id: 'lugha-long', label: 'بحث لغوي مطول', desc: 'المعاجم طبقة طبقة والشواهد والفروق' },
  { id: 'lugha-mid', label: 'بحث لغوي متوسط', desc: 'المعنى والاشتقاق والشواهد متوسطاً' },
  { id: 'lugha-short', label: 'بحث لغوي مختصر', desc: 'المعنى عند أمهات المعاجم وشاهد' },
  { id: 'tarikh-long', label: 'بحث تاريخي مطول', desc: 'الروايات بطبقات المصادر ونقدها' },
  { id: 'tarikh-mid', label: 'بحث تاريخي متوسط', desc: 'الروايات واختلافها والترجيح' },
  { id: 'tarikh-short', label: 'بحث تاريخي مختصر', desc: 'أرجح الروايات وسببه' },
  { id: 'fiqh-hadith-long', label: 'بحث فقهي حديثي مطول', desc: 'أحاديث الباب أولاً ثم الأقوال والترجيح' },
  { id: 'fiqh-hadith-mid', label: 'بحث فقهي حديثي متوسط', desc: 'تخريج ثم أقوال معينة وترجيح' },
  { id: 'fiqh-hadith-short', label: 'بحث فقهي حديثي مختصر', desc: 'حكم الأحاديث والأقوال والراجح' },
];
window.selectedResearchCommand = null;
let _slashItems = [], _slashIdx = 0;

function _slashMenuEl() {
  let el = document.getElementById('slashCommandMenu');
  if (!el) {
    el = document.createElement('div');
    el.id = 'slashCommandMenu';
    el.className = 'slash-menu';
    el.hidden = true;
    const area = document.querySelector('.chat-input-area');
    if (area) area.insertBefore(el, area.firstChild);
  }
  return el;
}
function closeSlashMenu() { const el = document.getElementById('slashCommandMenu'); if (el) el.hidden = true; _slashItems = []; }
function renderSlashMenu(filter) {
  const el = _slashMenuEl();
  const f = (filter || '').trim();
  _slashItems = RESEARCH_COMMANDS.filter(c => !f || c.label.includes(f) || c.desc.includes(f));
  _slashIdx = Math.min(_slashIdx, Math.max(0, _slashItems.length - 1));
  if (!_slashItems.length) { el.hidden = true; return; }
  el.innerHTML = _slashItems.map((c, i) =>
    `<button type="button" class="slash-item${i === _slashIdx ? ' active' : ''}${c.soon ? ' soon' : ''}" data-i="${i}">
       <span class="slash-item-label">/${c.label}</span>
       <span class="slash-item-desc">${c.desc}${c.soon ? ' — قريباً' : ''}</span>
     </button>`).join('');
  el.querySelectorAll('.slash-item').forEach(btn => {
    btn.addEventListener('mousedown', (ev) => { ev.preventDefault(); pickSlashCommand(_slashItems[parseInt(btn.dataset.i, 10)]); });
  });
  el.hidden = false;
}
function pickSlashCommand(cmd) {
  const input = document.getElementById('chatInputText');
  if (!cmd || cmd.soon) { closeSlashMenu(); if (input) input.focus(); return; }
  window.selectedResearchCommand = cmd.id;
  if (input) {
    input.value = input.value.replace(/^\s*\/\S*\s*/, '');
    input.focus();
  }
  showResearchCmdChip(cmd);
  closeSlashMenu();
}
function showResearchCmdChip(cmd) {
  const old = document.getElementById('researchCmdChip');
  if (old) old.remove();  // إزالة الشريحة القديمة فقط — دون تصفير الاختيار الحالي
  const area = document.querySelector('.chat-input-area');
  if (!area) return;
  const chip = document.createElement('div');
  chip.id = 'researchCmdChip';
  chip.className = 'research-cmd-chip';
  chip.innerHTML = `<span>الأمر البحثي: <b>${cmd.label}</b></span>
    <button type="button" title="إلغاء الأمر" onclick="clearResearchCmdChip(true)">✕</button>`;
  const box = area.querySelector('.chat-input-box');
  area.insertBefore(chip, box || null);
}
function clearResearchCmdChip(focusBack) {
  const chip = document.getElementById('researchCmdChip');
  if (chip) chip.remove();
  window.selectedResearchCommand = null;
  if (focusBack) { const i = document.getElementById('chatInputText'); if (i) i.focus(); }
}
window.clearResearchCmdChip = clearResearchCmdChip;
function initSlashCommands() {
  const input = document.getElementById('chatInputText');
  if (!input || input._slashReady) return;
  input._slashReady = true;
  input.addEventListener('input', () => {
    const v = input.value;
    const m = v.match(/^\s*\/(\S*)$/);
    if (m) renderSlashMenu(m[1]); else closeSlashMenu();
  });
  input.addEventListener('blur', () => setTimeout(closeSlashMenu, 180));
}
// قائمة السلاش (/) أُزيلت من الواجهة بطلب ما قبل النشر — لا تُهيَّأ ولا تظهر أبدًا

function handleChatInputKey(e) {
  const sMenu = document.getElementById('scenarioSlashMenu');
  if (sMenu && !sMenu.hidden) {
    const items = [...sMenu.querySelectorAll('[data-scenario-pick]')];
    if (items.length) {
      if (e.key === 'ArrowDown') { e.preventDefault(); _scenarioSlashIdx = (_scenarioSlashIdx + 1) % items.length; renderScenarioSlash(document.getElementById('chatInputText').value.replace(/^\s*[/\\]/, '')); return; }
      if (e.key === 'ArrowUp') { e.preventDefault(); _scenarioSlashIdx = (_scenarioSlashIdx - 1 + items.length) % items.length; renderScenarioSlash(document.getElementById('chatInputText').value.replace(/^\s*[/\\]/, '')); return; }
      if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); pickScenarioSlash(items[_scenarioSlashIdx].getAttribute('data-scenario-pick')); return; }
    }
    if (e.key === 'Escape') { closeScenarioSlash(); return; }
  }
  const menu = document.getElementById('slashCommandMenu');
  if (menu && !menu.hidden && _slashItems.length) {
    if (e.key === 'ArrowDown') { e.preventDefault(); _slashIdx = (_slashIdx + 1) % _slashItems.length; renderSlashMenu(document.getElementById('chatInputText').value.replace(/^\s*\//, '')); return; }
    if (e.key === 'ArrowUp') { e.preventDefault(); _slashIdx = (_slashIdx - 1 + _slashItems.length) % _slashItems.length; renderSlashMenu(document.getElementById('chatInputText').value.replace(/^\s*\//, '')); return; }
    if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); pickSlashCommand(_slashItems[_slashIdx]); return; }
    if (e.key === 'Escape') { closeSlashMenu(); return; }
  }
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendChatMessage();
  }
}

// معالجة اختيار المرفقات (صور، مستندات، ملفات نصية وبي دي إف) وحفظها في المجلد (Bucket)
async function handleFileSelected(e) {
  const files = Array.from(e.target.files);
  if (!files.length) return;

  const preview = document.getElementById('attachmentsPreview');
  if (preview) preview.style.display = 'flex';

  for (const file of files) {
    const tempId = 'upload_' + Date.now() + '_' + Math.random().toString(36).substr(2, 5);
    const item = {
      id: tempId,
      name: file.name,
      uploading: true,
      error: null
    };
    currentAttachments.push(item);
    renderAttachmentsPreview();

    try {
      const formData = new FormData();
      formData.append('file', file);

      const resp = await fetch('/api/chat/upload', {
        method: 'POST',
        body: formData
      });
      const data = await resp.json().catch(() => ({}));

      if (resp.status === 401) {
        item.uploading = false;
        item.error = 'تعذر الرفع';
        renderAttachmentsPreview();
        if (typeof showToast === 'function') showToast('تعذر رفع الملف. أعد المحاولة');
        return;
      }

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
        renderAttachmentsPreview();
        if (typeof showToast === 'function') {
          showToast(`📁 تم حفظ «${data.filename}» في المجلد واستخراج نصوصه بنجاح!`, 2500);
        }
      } else {
        item.uploading = false;
        item.error = data.detail || data.error || 'فشل الرفع';
        renderAttachmentsPreview();
        if (typeof showToast === 'function') {
          showToast(`❌ فشل حفظ «${file.name}»: ${item.error}`, 3500);
        }
      }
    } catch (err) {
      item.uploading = false;
      item.error = err.message || 'خطأ في الشبكة';
      renderAttachmentsPreview();
    }
  }

  e.target.value = '';
}

function renderAttachmentsPreview() {
  const preview = document.getElementById('attachmentsPreview');
  if (!preview) return;

  preview.innerHTML = currentAttachments.map((att, i) => {
    if (att.uploading) {
      return `
        <span style="font-size: 11.5px; background: rgba(184, 115, 51, 0.08); border: 1px dashed var(--accent-clay); color: var(--accent-clay); padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px;">
          <span style="display: inline-block; animation: spin 1s linear infinite;">⏳</span>
          جارٍ حفظ <strong>${escapeHtml(att.name)}</strong> في المجلد واستخراج محتواه...
        </span>
      `;
    }
    if (att.error) {
      return `
        <span style="font-size: 11.5px; background: rgba(220, 53, 69, 0.1); border: 1px solid #dc3545; color: #dc3545; padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px;">
          ❌ ${escapeHtml(att.name)} (${escapeHtml(att.error)})
          <button onclick="removeAttachment(${i})" style="background: none; border: none; cursor: pointer; color: #dc3545; font-size: 14px;">&times;</button>
        </span>
      `;
    }
    const icon = att.hasImage ? '🖼️' : (att.name.endsWith('.pdf') ? '📕' : (att.name.endsWith('.docx') ? '📝' : '📄'));
    return `
      <span style="font-size: 11.5px; background: var(--bg-surface); border: 1px solid var(--border-subtle); padding: 4px 10px; border-radius: var(--radius-sm); display: inline-flex; align-items: center; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.05);" title="مسار الملف على القرص: ${escapeHtml(att.path || '')}">
        <span>${icon}</span>
        <span style="font-weight: 600; color: var(--text-main);">${escapeHtml(att.name)}</span>
        <span style="color: var(--accent-clay); font-size: 10px; font-weight: 700;">(محفوظ بالبوكت)</span>
        <button onclick="removeAttachment(${i})" style="background: none; border: none; cursor: pointer; color: var(--text-light); font-size: 15px; line-height: 1;" title="حذف المرفق">&times;</button>
      </span>
    `;
  }).join('');
  preview.style.display = currentAttachments.length ? 'flex' : 'none';
}

function removeAttachment(idx) {
  currentAttachments.splice(idx, 1);
  renderAttachmentsPreview();
}

// =============================================================================
// 🎤 تسجيل صوتي في المحادثة: مايك بجانب الكرة الأرضية، موجات تهتز أثناء
// التسجيل، ثم نسخ عبر Gemini 4 Neon (/api/chat/transcribe) إلى نص يُوضع
// في الحقل (إيقاف) أو يُرسل للنموذج مباشرة (إرسال)، ومسح يلغي بلا نسخ.
// =============================================================================
let _voiceRecorder = null;
let _voiceStream = null;
let _voiceChunks = [];
let _voiceTimer = null;
let _voiceStartedAt = 0;
let _voiceSendAfter = false;
let _voiceDiscarded = false;

function _voiceBar() { return document.getElementById('voiceRecordBar'); }

function _voiceSetStatus(text, transcribing) {
  const bar = _voiceBar();
  const status = document.getElementById('voiceRecordStatus');
  if (status) status.textContent = text;
  if (bar) bar.classList.toggle('is-transcribing', !!transcribing);
}

function _voiceTick() {
  const el = document.getElementById('voiceRecordTime');
  if (!el) return;
  const secs = Math.max(0, Math.floor((Date.now() - _voiceStartedAt) / 1000));
  el.textContent = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`;
}

function _voiceCleanupStream() {
  if (_voiceTimer) { clearInterval(_voiceTimer); _voiceTimer = null; }
  if (_voiceStream) {
    _voiceStream.getTracks().forEach(tr => { try { tr.stop(); } catch (e) {} });
    _voiceStream = null;
  }
  const mic = document.getElementById('chatMicBtn');
  if (mic) mic.classList.remove('is-recording');
}

function _voiceHideBar() {
  const bar = _voiceBar();
  if (bar) bar.style.display = 'none';
}

async function toggleVoiceRecording() {
  if (_voiceRecorder && _voiceRecorder.state === 'recording') {
    stopVoiceRecording(false);
    return;
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === 'undefined') {
    if (typeof showToast === 'function') showToast('المتصفح/النافذة لا تدعم التسجيل الصوتي من المايك', 3500);
    return;
  }
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (e) {
    if (typeof showToast === 'function') showToast('تعذر الوصول إلى المايك — اسمح بالوصول من إعدادات النظام ثم أعد المحاولة', 4000);
    return;
  }
  _voiceStream = stream;
  _voiceChunks = [];
  _voiceDiscarded = false;
  _voiceSendAfter = false;
  const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus', 'audio/ogg']
    .find(m => { try { return MediaRecorder.isTypeSupported(m); } catch (e) { return false; } }) || '';
  try {
    _voiceRecorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
  } catch (e) {
    _voiceCleanupStream();
    if (typeof showToast === 'function') showToast('تعذر بدء التسجيل في هذه النافذة', 3000);
    return;
  }
  _voiceRecorder.ondataavailable = (ev) => { if (ev.data && ev.data.size) _voiceChunks.push(ev.data); };
  _voiceRecorder.onstop = _onVoiceRecorderStopped;
  _voiceRecorder.start(250);
  _voiceStartedAt = Date.now();
  _voiceTick();
  _voiceTimer = setInterval(_voiceTick, 500);
  const bar = _voiceBar();
  if (bar) bar.style.display = 'flex';
  _voiceSetStatus('جارٍ التسجيل... تحدث الآن', false);
  const mic = document.getElementById('chatMicBtn');
  if (mic) mic.classList.add('is-recording');
}

function stopVoiceRecording(sendAfter) {
  if (!_voiceRecorder || _voiceRecorder.state === 'inactive') return;
  _voiceSendAfter = !!sendAfter;
  _voiceSetStatus(sendAfter ? 'جارٍ الإيقاف والنسخ ثم الإرسال...' : 'جارٍ الإيقاف والنسخ...', true);
  try { _voiceRecorder.stop(); } catch (e) { _onVoiceRecorderStopped(); }
}

function discardVoiceRecording() {
  _voiceDiscarded = true;
  _voiceSendAfter = false;
  if (_voiceRecorder && _voiceRecorder.state !== 'inactive') {
    try { _voiceRecorder.stop(); } catch (e) {}
  }
  _voiceChunks = [];
  _voiceCleanupStream();
  _voiceHideBar();
  if (typeof showToast === 'function') showToast('مُسح التسجيل', 1500);
}

async function _onVoiceRecorderStopped() {
  const chunks = _voiceChunks.slice();
  _voiceChunks = [];
  const sendAfter = _voiceSendAfter;
  _voiceSendAfter = false;
  const mime = (_voiceRecorder && _voiceRecorder.mimeType) || 'audio/webm';
  _voiceRecorder = null;
  _voiceCleanupStream();
  if (_voiceDiscarded) { _voiceDiscarded = false; _voiceHideBar(); return; }
  if (!chunks.length) { _voiceHideBar(); return; }
  const blob = new Blob(chunks, { type: mime });
  if (blob.size < 1200) {
    _voiceHideBar();
    if (typeof showToast === 'function') showToast('التسجيل قصير جدًا — سجّل سؤالك كاملًا ثم أوقف', 3000);
    return;
  }
  _voiceSetStatus('جارٍ نسخ التسجيل عبر Gemini 4 Neon...', true);
  try {
    const text = await _transcribeVoiceBlob(blob, mime);
    _voiceHideBar();
    if (!text) {
      if (typeof showToast === 'function') showToast('لم يصل نص من النسخ — أعد التسجيل بصوت أوضح', 3500);
      return;
    }
    const input = document.getElementById('chatInputText');
    if (input) {
      const prev = input.value.trim();
      input.value = prev ? `${prev} ${text}` : text;
      input.style.height = 'auto';
      input.style.height = `${Math.min(input.scrollHeight, 200)}px`;
      input.focus();
    }
    if (typeof showToast === 'function') showToast('🎤 نُسخ التسجيل إلى نص', 1800);
    if (sendAfter) await sendChatMessage();
  } catch (err) {
    _voiceHideBar();
    if (typeof showToast === 'function') showToast(`❌ تعذر نسخ التسجيل: ${err.message || err}`, 4500);
  }
}

async function _transcribeVoiceBlob(blob, mime) {
  const dataUrl = await new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
  let apiKey = '';
  try { apiKey = (readProviderKeys() || {}).openrouter || ''; } catch (e) {}
  const resp = await fetch('/api/chat/transcribe', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ audio_base64: String(dataUrl), mime: mime, api_key: apiKey, model: (typeof defaultModel === 'function' ? defaultModel('stt') : '') })
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.detail || 'فشل النسخ');
  return (data.text || '').trim();
}
window.toggleVoiceRecording = toggleVoiceRecording;
window.stopVoiceRecording = stopVoiceRecording;
window.discardVoiceRecording = discardVoiceRecording;

// إرسال رسالة الشات
async function sendChatMessage() {
  const input = document.getElementById('chatInputText');
  const text = input.value.trim();
  const outgoingResearchCommand = window.selectedResearchCommand || null;

  if (currentAttachments.some(a => a.uploading)) {
    if (typeof showToast === 'function') {
      showToast('يرجى الانتظار ثوانٍ حتى يكتمل حفظ الملف في المجلد واستخراج محتواه...', 2500);
    }
    return;
  }

  // تصفية المرفقات الصالحة الجاهزة
  const validAttachments = currentAttachments.filter(a => !a.error && !a.uploading);

  if (!text && validAttachments.length === 0) return;
  if (chatGraphBusy) return;

  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session) return;

  // إذا كانت هذه أول رسالة للمستخدم، قم بتحديث عنوان المحادثة إن لم يكن محدداً مسبقاً بعنوان مخصص
  if (session.messages.length <= 1) {
    if (!session.title || session.title === 'محادثة تراثية جديدة' || session.title === 'محادثة جديدة') {
      session.title = (text || (validAttachments[0] ? validAttachments[0].name : 'محادثة جديدة')).slice(0, 35);
      // عنوان مؤقت من السؤال نفسه، يُستبدل بعنوان الإجابة عند أول مسودة
      session.titleAuto = true;
    }
    renderChatHistorySidebar();
  }

  // إضافة رسالة المستخدم مع توثيق اسم ومسار الملف المحفوظ بالبوكت
  let userMessageContent = text;
  if (validAttachments.length > 0) {
    const fileNotices = validAttachments.map(a => 
      `📁 [ملف مرفق محفوظ في المجلد: ${a.name} | مساره: ${a.path || a.url}]`
    ).join('\n');
    userMessageContent += (userMessageContent ? '\n\n' : '') + fileNotices;
  }

  const _pendingAmend = (_raState && _raState.pendingAmendment && _raState.pendingAmendment.sessionId === session.id)
    ? _raState.pendingAmendment
    : null;
  if (_pendingAmend) _raState.pendingAmendment = null;

  session.messages.push({
    role: 'user',
    content: userMessageContent,
    is_amendment_request: !!_pendingAmend,
    amendment_parent_idx: _pendingAmend ? _pendingAmend.parentIdx : undefined,
  });

  input.value = '';
  if (typeof clearResearchCmdChip === 'function') clearResearchCmdChip(false);
  // حفظ نسخة من المرفقات لتمريرها في الطلب البرمجي ثم تفريغ الواجهة
  const outgoingAttachments = validAttachments.slice();
  currentAttachments = [];
  renderAttachmentsPreview();
  renderSessionMessages(activeSessionId);


  // إرسال الطلب للنموذج واستقبال الرد
  await triggerChatCompletion(session, outgoingAttachments, {
    researchCommand: outgoingResearchCommand,
    isAmendment: !!_pendingAmend,
    amendmentParentIdx: _pendingAmend ? _pendingAmend.parentIdx : undefined,
  });
}

// =============================================================================
// دورة توليد الإجابة وإرسال الطلب للنموذج أو الوكلاء (مشتركة مع إعادة التوليد)
// =============================================================================
/* عنوان المسودة: أول إجابة رئيسة تمنح المحادثة والبحث عنوانًا
   واضحًا مشتقًا من عنوان البحث (<h1> أو #) متجاوزًا العناوين الهيكلية العامة */
function extractDraftTitle(content) {
  const head = String(content || '').slice(0, 1800);
  const cleanTitle = (raw) => {
    let t = String(raw || '')
      .replace(/<[^>]+>/g, ' ')
      .replace(/[*_`#]/g, '')
      .replace(/\s+/g, ' ')
      .replace(/[؟?.:：،؛—\-]+$/, '')
      .trim();
    if (!t || t.length < 4 || t.endsWith('؟')) return '';
    if (_isGenericResearchHeading(t)) return '';
    if (t.length > 78) {
      const cut = t.slice(0, 78);
      const sp = cut.lastIndexOf(' ');
      t = (sp > 42 ? cut.slice(0, sp) : cut) + '…';
    }
    return t;
  };

  // 1) أولوية قصوى لعنوان البحث الرئيسي (<h1> أو #) مهما كان طوله
  const h1Match = head.match(/<h1[^>]*>([\s\S]{4,280}?)<\/h1>/i) || head.match(/^#\s+([^\n<]{4,240})/m);
  if (h1Match) {
    const t1 = cleanTitle(h1Match[1]);
    if (t1) return t1;
  }

  // 2) عناوين فرعية <h2>/<h3> أو ##/### بشرط ألا تكون عناوين هيكلية عامة (أولًا: تحرير محل النزاع...)
  const subMatches = [
    ...head.matchAll(/<h[2-3][^>]*>([\s\S]{4,200}?)<\/h[2-3]>/gi),
    ...head.matchAll(/^#{2,3}\s+([^\n<]{4,200})/gm),
  ];
  for (const m of subMatches) {
    const ts = cleanTitle(m[1]);
    if (ts) return ts;
  }

  // 3) أول سطر دال غير هيكلي (فقط إن لم يبدأ النص بعنوان هيكلي عام مثل «أولًا:» أو فقرة طويلة)
  const lines = head.split(/\n+/).map((s) => s.replace(/<[^>]+>/g, '').trim()).filter(Boolean);
  const firstLine = lines[0] || '';
  if (firstLine && !_isGenericResearchHeading(firstLine) && firstLine.length >= 6 && firstLine.length <= 120 && !/^[#>\-*]/.test(firstLine) && !firstLine.endsWith('؟') && !/[.:؛،]$/.test(firstLine)) {
    const tl = cleanTitle(firstLine);
    if (tl) return tl;
  }
  return '';
}

function applyDraftTitle(session, message) {
  if (!session || !message || message.selection_research) return;
  if (message.stage === 'discussion' || message.stage === 'final') return;
  const hasMainBefore = (session.messages || []).some((m) => m && m !== message && m.role === 'assistant'
    && !m.selection_research && m.stage !== 'discussion' && (m.stage !== 'final' || m.approved_as_final)
    && String(m.content || '').trim() && !String(m.content).startsWith('⚠️ تعذر'));
  if (hasMainBefore) return;
  const firstUser = (session.messages || []).find((m) => m && m.role === 'user');
  const autoLike = session.titleAuto || session.titleDerived || !session.title
    || _isGenericResearchHeading(session.title)
    || (firstUser && session.title === String(firstUser.content || '').slice(0, 35));
  if (!autoLike) return;
  const title = extractDraftTitle(message.content) || _extractUserTopicTitle(session);
  if (!title) return;
  session.title = title;
  session.titleAuto = false;
  session.titleDerived = true;
  if (typeof renderChatHistorySidebar === 'function') renderChatHistorySidebar();
}

function placeChatReply(session, message, options) {
  if (options && Number.isInteger(options.insertAt)) {
    const at = Math.max(0, Math.min(options.insertAt, session.messages.length));
    session.messages.splice(at, 0, message);
  } else {
    session.messages.push(message);
  }
}

async function triggerChatCompletion(session, attachments = [], options = {}) {
  if (!session) return;
  const promptMessages = (options && options.contextMessages) || session.messages;

  const selectedModel = document.getElementById('chatModelSelect')?.value || 
                        localStorage.getItem('almojtahed_active_chat_model') || 
                        'anthropic/claude-3.7-sonnet';

  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  let savedKeys = {};
  try {
    savedKeys = readProviderKeys();
  } catch (e) {}
  const apiKey = savedKeys[activeProvider] || '';

  const modelDisplayName = document.getElementById('chatModelSelect')?.selectedOptions[0]?.text || cleanModelDisplayName(selectedModel);

  // فحص ما إذا كان المستخدم قد فعّل إسناد الطلب لمجموعة الوكلاء المساعدين
  const builtGroup = buildChatAgentGroupPayload();
  const assignedGroupPayload = builtGroup ? builtGroup.payload : null;
  const activeAgent = builtGroup ? builtGroup.activeAgent : null;
  const mcpPayload = buildChatMcpPayload();
  const freeMode = isFreeChatScenario();
  const customMode = chatScenario === 'custom';
  const mcpDirectInfo = (freeMode || customMode)
    ? { entries: [], hasOthers: true, groupNames: [] } : buildMcpDirectEntries();
  const useMcpDirect = mcpDirectInfo.entries.length > 0 && !mcpDirectInfo.hasOthers;
  const soloShamelaRaw = !freeMode && !customMode && !useMcpDirect
    && isSoloShamelaMcpRawRequest(assignedGroupPayload, mcpPayload);
  const useRawMcp = !!window.chatRawMcp || soloShamelaRaw;
  let sendWitnessLimit = (typeof currentWitnessCount === 'function') ? currentWitnessCount() : 50;
  const checklistDeathMax = (!freeMode && !customMode && typeof chatChecklistDeathMax === 'function')
    ? chatChecklistDeathMax() : null;
  let sendDeathMax = checklistDeathMax != null
    ? checklistDeathMax
    : ((typeof currentDeathMax === 'function') ? currentDeathMax() : null);
  let sendDeathMin = null;
  let sendIntentGenres = (typeof currentIntentGenres === 'function') ? currentIntentGenres() : null;
  let sendSelectedBooks = null;
  let sendSelectedCategories = null;
  let sendFocusTopics = null;
  if (customMode) {
    sendWitnessLimit = CUSTOM_LENGTH_WITNESSES[customResearch.length] || 150;
    sendDeathMax = customResearch.yearAny ? null : (parseInt(customResearch.yearTo, 10) || null);
    sendDeathMin = customResearch.yearAny ? null : (parseInt(customResearch.yearFrom, 10) || null);
    sendIntentGenres = customTopicGenres();
    sendSelectedBooks = customResearch.books.length ? [...customResearch.books] : null;
    sendSelectedCategories = customResearch.categories.length ? [...customResearch.categories] : null;
    sendFocusTopics = (customResearch.topicsOtherOn && (customResearch.topicsOther || '').trim()) ? customResearch.topicsOther.trim() : null;
  }

  // اعتماد النموذج المختار صراحة من قبل المستخدم في ترويسة الشات الذكي
  const customOn = !!currentSettings.modelParams?.customGeneration;
  const savedParams = currentSettings.modelParams || {};
  let executionModel = selectedModel;
  let executionThinking = currentThinkingLevel;
  let executionPrompt = customOn ? (document.getElementById('systemPromptInput')?.value.trim() || savedParams.systemPrompt || '') : '';
  let executionTemp = parseFloat(document.getElementById('paramTemperature')?.value ?? savedParams.temperature ?? 0.2);
  let executionTopK = parseInt(document.getElementById('paramTopK')?.value ?? savedParams.topK ?? 40, 10);
  let executionMaxTokens = customOn ? parseInt(document.getElementById('paramMaxTokens')?.value ?? savedParams.maxTokens ?? 65536, 10) : undefined;
  let executionRepPenalty = customOn ? parseFloat(document.getElementById('paramRepPenalty')?.value ?? savedParams.repPenalty ?? 1.1) : undefined;

  if (activeAgent && activeAgent.thinking && !executionThinking) executionThinking = activeAgent.thinking;
  if (!customOn && activeAgent && activeAgent.systemPrompt) executionPrompt = activeAgent.systemPrompt;
  // جلسة نقد ومقارنة: نموذجها وتفكيرها المختاران في نافذة إعدادها يتقدمان
  if (session && session.critique) {
    if (session.critique.model) executionModel = session.critique.model;
    if (session.critique.thinking) executionThinking = session.critique.thinking;
  }

  // إظهار فقاعة مؤشر الكتابة للنموذج
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.id = 'typingBubbleIndicator';

  const thinkingPhrase = (typeof describeThinking === 'function')
    ? describeThinking(executionModel, executionThinking)
    : (executionThinking === 'high' ? 'عالي · أعمق · أعلى تكلفة' : 'متوسط · متزن · متوسط التكلفة');
  let typingMessage = `جارٍ الاستدلال واستدعاء نصوص الشاملة عبر «<strong>${escapeHtml(modelDisplayName)}</strong>» (${escapeHtml(thinkingPhrase)})...`;
  if (useMcpDirect) {
    const mcpGrpNames = (mcpDirectInfo.groupNames && mcpDirectInfo.groupNames.length)
      ? ` — مجموعة «<strong>${escapeHtml(mcpDirectInfo.groupNames.join('، '))}</strong>»`
      : '';
    typingMessage = `🔌 MCP مباشر${mcpGrpNames}: كل خادم يقوده نموذجه المحدد — «<strong>${escapeHtml(mcpDirectInfo.entries.map(e => e.name).join('، '))}</strong>»...`;
  } else if (soloShamelaRaw) {
    typingMessage = `🔌 MCP خام مباشر: «<strong>${escapeHtml(modelDisplayName)}</strong>» يقود أدوات الشاملة بنفسه — بلا وكلاء ولا استرجاع مسبق...`;
  } else if (assignedGroupPayload && activeAgent) {
    typingMessage = `جارٍ تشغيل وكيل «<strong>${escapeHtml(activeAgent.name)}</strong>» عبر نموذج «<strong>${escapeHtml(cleanModelDisplayName(executionModel))}</strong>» والبحث في نطاق كتبه المحدد...`;
  } else if (assignedGroupPayload) {
    typingMessage = `جارٍ إرسال وتوجيه الطلب حصراً إلى وكلاء «<strong>${escapeHtml(assignedGroupPayload.name)}</strong>» لاستخراج البيانات التراثية ومعالجتها...`;
  } else if (mcpPayload.length) {
    typingMessage = `جارٍ ربط خوادم MCP: «<strong>${escapeHtml(mcpPayload.map(item => item.name).join('، '))}</strong>» مع «<strong>${escapeHtml(modelDisplayName)}</strong>»...`;
  }
  const selectedRecord = (window.openrouterModelsList || []).find(model => model && model.id === executionModel);
  const mediaKind = (typeof modelOutputKind === 'function') ? modelOutputKind(selectedRecord || { output_modalities: ['text'] }) : 'text';
  if (mediaKind === 'image') {
    typingMessage = `🖼️ جارٍ توليد الصورة بنموذج «<strong>${escapeHtml(modelDisplayName)}</strong>»…`;
  } else if (mediaKind === 'video') {
    typingMessage = `🎬 جارٍ توليد الفيديو بنموذج «<strong>${escapeHtml(modelDisplayName)}</strong>». قد يستغرق هذا دقائق…`;
  } else if (session && session.critique) {
    typingMessage = '⚖️ نقد ومقارنة الوثيقة بالنطاق المحدد من المكتبة...';
  } else if (freeMode) {
    typingMessage = `💬 بحث حر: جارٍ إرسال رسالتك إلى «<strong>${escapeHtml(modelDisplayName)}</strong>» ليجيب من ذاكرته مباشرة...` + (chatWebSearchOn ? ' وأداة بحث الويب 🌐 بيده إن عجزت ذاكرته.' : '');
  } else if (customMode) {
    typingMessage = `🔎 بحث مخصص عبر «<strong>${escapeHtml(modelDisplayName)}</strong>» في حدودك: ${customResearch.books.length ? customResearch.books.length + ' كتابًا مختارًا' : 'المكتبة كلها'}، وحتى ${CUSTOM_LENGTH_WITNESSES[customResearch.length] || 150} شاهدًا...`;
  }

  const liveTraceId = (typeof createLiveTraceId === 'function') ? createLiveTraceId() : ('tr-' + Date.now());
  // النموذج الفعلي الأولي للعرض في شريط المتابعة: في وضع MCP المباشر نعرض نموذج خادم MCP نفسه
  // لا نموذج القائمة العامة (حتى لا يظهر نموذج لا دور له في الجولة — 1.10.968).
  const traceInitModelId = (useMcpDirect && mcpDirectInfo?.entries?.[0]?.model)
    ? mcpDirectInfo.entries[0].model
    : executionModel;
  const traceInitModelDisplay = (useMcpDirect && mcpDirectInfo?.entries?.[0]?.model)
    ? cleanModelDisplayName(mcpDirectInfo.entries[0].model)
    : modelDisplayName;
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span style="display: inline-block; animation: pulse 1.2s infinite; font-size: 13.5px; color: var(--text-muted);">
        ${typingMessage}
      </span>
      <div class="lt-bubble-bar">
        <button type="button" class="lt-trace-open-btn" onclick="openLiveTraceModal('${liveTraceId}')">
          <span class="lt-live-dot"></span>
          <span>📡 متابعة الطلب</span>
        </button>
        <span class="lt-live-pill" id="ltInlinePill_${liveTraceId}">جاري تهيئة المسار · النموذج: ${escapeHtml(traceInitModelDisplay)}</span>
      </div>
    </div>
  `;
  container.appendChild(typingBubble);
  scrollToBottom();
  const stopAnswerClock = startChatAnswerClock(typingBubble);
  if (typeof attachLiveTraceInline === 'function') {
    attachLiveTraceInline(liveTraceId, { model: traceInitModelId, pillId: `ltInlinePill_${liveTraceId}` });
  }

  const control = startChatRun();
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        chat_id: (typeof activeSessionId !== 'undefined' ? activeSessionId : null),
        trace_id: liveTraceId,
        model: executionModel,
        provider: activeProvider,
        api_key: apiKey,
        thinking_level: executionThinking,
        use_hybrid: isChatHybridSearchEnabled,
        semantic_enhanced: isSemanticEnhancedEnabled,
        messages: promptMessages,
        free_mode: freeMode,
        document_id: session.docId || null,
        document_name: session.docName || null,
        critique: session.critique || null,
        system_prompt: freeMode ? null : (executionPrompt || null),
        temperature: executionTemp,
        top_k: executionTopK,
        max_tokens: executionMaxTokens,
        repetition_penalty: executionRepPenalty,
        custom_generation: customOn,
        context_tokens: (typeof currentContextTokens === 'function') ? currentContextTokens() : 1048576,
        witness_limit: sendWitnessLimit,
        death_max: sendDeathMax,
        death_min: sendDeathMin,
        intent_genres: sendIntentGenres,
        selected_books: sendSelectedBooks,
        selected_categories: sendSelectedCategories,
        custom_focus_topics: sendFocusTopics,
        web_search: (freeMode || customMode) ? chatWebSearchOn : (chatResearchOption('web_search') ? true : null),
        research_depth: freeMode ? null : (typeof chatResearchDepth === 'function' ? chatResearchDepth() : 'medium'),
        research_command: freeMode ? null : ((options && options.researchCommand) || null),
        discussion_mode: (options && options.discussionMode) || (discussionState(session.id) === 'open' ? 'open' : null),
        risk_control: (() => {
          const rc = options && options.riskControl;
          if (!rc) return null;
          if (Array.isArray(rc)) return rc.length ? { items: rc } : null;
          if (typeof rc === 'object') {
            const items = Array.isArray(rc.items) ? rc.items : [];
            const audit_items = Array.isArray(rc.audit_items) ? rc.audit_items : [];
            return (items.length || audit_items.length) ? { items, audit_items } : null;
          }
          return null;
        })(),
        semantic_enhanced: isSemanticEnhancedEnabled,
        providers: readProviderKeys(),
        agent_group: (freeMode || customMode) ? null : ((useRawMcp || useMcpDirect) ? null : assignedGroupPayload),
        mcp_servers: (freeMode || customMode) ? [] : ((useRawMcp || useMcpDirect) ? [] : mcpPayload),
        raw_mcp: useRawMcp,
        mcp_direct: useMcpDirect ? mcpDirectInfo.entries : null,
        is_amendment: !!(options && options.isAmendment),
        media_kind: mediaKind === 'image' || mediaKind === 'video' ? mediaKind : null,
        mcp_for_agents: localStorage.getItem('almojtahed_mcp_for_agents') === '1',
        research_anchors: chatResearchOption('anchors'),
        print_format: chatResearchOption('print'),
        plan_indexes: chatResearchOption('plan'),
        tools_manager: chatResearchOption('tools'),
        harsh_referee: chatResearchOption('harsh_referee'),
        agent_dispatch_mode: window.chatAgentDispatchMode || 'parallel',
        active_simat: (typeof getActiveChatSimatIds === 'function') ? getActiveChatSimatIds() : [],
        image_model: (typeof defaultModel === 'function') ? defaultModel('image') : '',
        attachments: (attachments || []).map(a => ({
          filename: a.name,
          safe_filename: a.safeName,
          file_url: a.url,
          file_path: a.path,
          file_type: a.type,
          file_size: a.size,
          extracted_text: a.extractedText,
          has_image: a.hasImage,
          base64_data: a.base64Data
        }))
      })
    });

    const data = await response.json();
    const durationMs = stopAnswerClock();
    if (typeof detachLiveTraceInline === 'function') detachLiveTraceInline(liveTraceId, data.request_trace || null);
    typingBubble.remove();

    const mcpDirectGroupLabel = (() => {
      const fromServer = (data.agent_group && String(data.agent_group).trim()) || '';
      const fromGroups = (mcpDirectInfo && Array.isArray(mcpDirectInfo.groupNames) && mcpDirectInfo.groupNames.length)
        ? mcpDirectInfo.groupNames.join(' + ')
        : '';
      const fromServers = (mcpDirectInfo && Array.isArray(mcpDirectInfo.entries) && mcpDirectInfo.entries.length)
        ? [...new Set(mcpDirectInfo.entries.map(e => e.name).filter(Boolean))].join(' + ')
        : '';
      const chosenName = fromServer || fromGroups || fromServers;
      if (!chosenName) return '🔌 MCP مباشر';
      return chosenName.includes('MCP مباشر') ? chosenName : `${chosenName} · 🔌 MCP مباشر`;
    })();
    const replyMessage = {
      role: 'assistant',
      content: data.reply || 'عذراً، لم أتلقَّ استجابة واضحة من الخادم.',
      model: data.model || selectedModel,
      provider: data.provider || activeProvider,
      agent_group: data.free_mode ? '💬 بحث حر' : (customMode ? '🔎 بحث مخصص' : (data.mcp_direct ? mcpDirectGroupLabel : (data.raw_mcp ? 'MCP خام مباشر' : (data.agent_group || [assignedGroupPayload ? assignedGroupPayload.name : '', mcpPayload.map(item => item.name).join(' + ')].filter(Boolean).join(' + ') || null)))),
      free_mode: !!data.free_mode,
      custom_mode: customMode,
      duration_ms: durationMs,
      thinking_effort: data.thinking_effort || '',
      thinking_label: (typeof thinkingEffortLabel === 'function') ? thinkingEffortLabel(data.thinking_effort) : '',
      witnesses: Array.isArray(data.witnesses) ? data.witnesses : [],
      research_audit: (data.research_audit && typeof data.research_audit === 'object') ? data.research_audit : undefined,
      critical_comparison: (data.critical_comparison && typeof data.critical_comparison === 'object') ? data.critical_comparison : undefined,
      request_trace: (data.request_trace && typeof data.request_trace === 'object') ? data.request_trace : undefined,
      sima_artifact: (data.sima_artifact && typeof data.sima_artifact === 'object') ? data.sima_artifact : undefined,
      presentation: (data.presentation && data.presentation.url) ? data.presentation : undefined,
      mcp_artifacts: (Array.isArray(data.mcp_artifacts) && data.mcp_artifacts.length) ? data.mcp_artifacts : undefined,
      is_amendment_reply: !!(options && options.isAmendment),
      amendment_parent_idx: (options && options.isAmendment && typeof options.amendmentParentIdx === 'number') ? options.amendmentParentIdx : undefined,
      media: (data.media && data.media.url) ? { kind: data.media.kind === 'video' ? 'video' : 'image', url: data.media.url, model: data.media.model || '' } : undefined,
      regenerated: !!options.regenerated,
      stage: (options && options.discussionMode === 'finalize') ? 'final'
        : ((options && options.regenerated) ? 'regenerated'
          : (((options && options.discussionMode === 'open') || discussionState(session.id) === 'open') ? 'discussion' : undefined))
    };
    placeChatReply(session, replyMessage, options);
    applyDraftTitle(session, replyMessage);
    if (data.research_register && typeof attachResearchRegister === 'function') {
      attachResearchRegister(session, data.research_register);
    }

    saveChatSessions();
    renderSessionMessages(activeSessionId);

  } catch (err) {
    const durationMs = stopAnswerClock();
    if (typeof detachLiveTraceInline === 'function') detachLiveTraceInline(liveTraceId, null);
    typingBubble.remove();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
      return;
    }
    placeChatReply(session, {
      role: 'assistant',
      content: `⚠️ تعذر استكمال المحادثة: ${err.message}`,
      duration_ms: durationMs,
      regenerated: !!options.regenerated
    }, options);
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } finally {
    endChatRun();
  }
}

// إعادة توليد الإجابة مرة أخرى بناءً على سؤال المستخدم المحدد
async function regenerateAnswerForUserMessage(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;

  // التأكد من أن الرسالة هي سؤال المستخدم
  if (session.messages[idx].role !== 'user') return;

  // إذا كان هناك توليد جارٍ حالياً نمنع التكرار
  if (document.getElementById('typingBubbleIndicator')) {
    showToast('جارٍ معالجة إجابة حالياً، يرجى الانتظار...');
    return;
  }

  const _userTxt = String(session.messages[idx].content || '').trim();
  const _prevReply = session.messages[idx + 1];
  const _isAmend = _userTxt.startsWith('🧠 استدراك ومعالجة') || !!(_prevReply && _prevReply.is_amendment_reply);
  const _amendParent = (_prevReply && typeof _prevReply.amendment_parent_idx === 'number')
    ? _prevReply.amendment_parent_idx
    : (idx > 0 ? idx - 1 : undefined);

  // اقتطاع المحادثة حتى هذا السؤال لبدء توليد جديد من عنده
  session.messages = session.messages.slice(0, idx + 1);
  saveChatSessions();
  renderSessionMessages(activeSessionId);

  showToast('جارٍ مسح الإجابة وإعادة توليدها... 🔄');
  await triggerChatCompletion(session, [], _isAmend ? { isAmendment: true, amendmentParentIdx: _amendParent } : {});
}
window.regenerateAnswerForUserMessage = regenerateAnswerForUserMessage;

async function regenerateAnswerKeepingCurrent(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;
  if (session.messages[idx].role !== 'user') return;
  if (document.getElementById('typingBubbleIndicator')) {
    showToast('جارٍ معالجة إجابة حالياً، يرجى الانتظار...');
    return;
  }

  const _userTxt = String(session.messages[idx].content || '').trim();
  const _prevReply = session.messages[idx + 1];
  const _isAmend = _userTxt.startsWith('🧠 استدراك ومعالجة') || !!(_prevReply && _prevReply.is_amendment_reply);
  const _amendParent = (_prevReply && typeof _prevReply.amendment_parent_idx === 'number')
    ? _prevReply.amendment_parent_idx
    : (idx > 0 ? idx - 1 : undefined);

  let insertAt = idx + 1;
  while (insertAt < session.messages.length && session.messages[insertAt].role !== 'user') {
    insertAt += 1;
  }
  showToast('جارٍ توليد إجابة إضافية مع الإبقاء على الحالية... 🔄');
  await triggerChatCompletion(session, [], {
    contextMessages: session.messages.slice(0, idx + 1),
    insertAt,
    regenerated: true,
    ...(_isAmend ? { isAmendment: true, amendmentParentIdx: _amendParent } : {}),
  });
}
window.regenerateAnswerKeepingCurrent = regenerateAnswerKeepingCurrent;

// نسخ نص سؤال المستخدم إلى الحافظة
function copyUserMessageText(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;
  const content = session.messages[idx].content || '';
  navigator.clipboard.writeText(content);
  showToast('تم نسخ نص السؤال إلى الحافظة 📋');
}
window.copyUserMessageText = copyUserMessageText;

// =============================================================================
// إدارة ربط الشات بمجموعات الوكلاء المساعدين
// =============================================================================

function readChatAgentGroups() {
  let groups = [];
  try {
    const raw = localStorage.getItem(ownerStorageKey('almojtahed_agent_groups'));
    if (raw) groups = JSON.parse(raw);
  } catch (e) {}
  if ((!groups || !groups.length) && window.agentGroups && window.agentGroups.length) {
    groups = window.agentGroups;
  }
  return Array.isArray(groups) ? groups.filter(g => g && g.id && g.name) : [];
}

function readSelectedChatGroupIds(groups) {
  const valid = new Set((groups || []).map(g => g.id));
  const raw = localStorage.getItem('almojtahed_chat_selected_group_ids');
  if (raw !== null) {
    try {
      const ids = JSON.parse(raw);
      // اختيار محفوظ فارغ أو باطل = لا اختيار: يسقط للافتراضي القياسي
      // مجموعة واحدة فقط دائمًا حتى لا يتعارض مدراء المجموعات
      if (Array.isArray(ids)) {
        const kept = ids.filter(id => valid.has(id));
        if (kept.length) return kept.slice(0, 1);
      }
    } catch (e) {}
  }
  const one = localStorage.getItem('almojtahed_chat_selected_group_id');
  if (one && valid.has(one)) return [one];
  if (!groups || !groups.length) return [];
  const def = groups.find(g => g && g.is_default) || groups[0];
  return def ? [def.id] : [];
}

function agentsChosenInGroup(group) {
  const agents = (Array.isArray(group?.agents) ? group.agents : []).filter(agent => agent.kind !== 'mcp');
  const raw = localStorage.getItem('almojtahed_chat_selected_agents_' + group.id);
  if (raw === null) return agents.slice();
  let selectedIds = [];
  try { selectedIds = JSON.parse(raw); } catch (e) { return agents.slice(); }
  if (!Array.isArray(selectedIds)) return agents.slice();
  return agents.filter(a => selectedIds.includes(a.id));
}

function groupSelectionLabel(groups, ids) {
  if (!groups.length) return 'لا توجد مجموعات';
  if (!ids.length) return 'لم تُحدد أي مجموعة';
  if (ids.length === groups.length) return `كل المجموعات (${groups.length})`;
  const names = groups.filter(g => ids.includes(g.id)).map(g => g.name);
  if (names.length === 1) return names[0];
  return `${names.length} مجموعات: ${names.slice(0, 2).join('، ')}${names.length > 2 ? '...' : ''}`;
}

function writeSelectedChatGroupIds(ids) {
  const groups = readChatAgentGroups();
  const valid = new Set(groups.map(g => g.id));
  ids = (Array.isArray(ids) ? ids : []).filter(id => valid.has(id));
  localStorage.setItem('almojtahed_chat_selected_group_ids', JSON.stringify(ids));
  localStorage.setItem('almojtahed_chat_selected_group_id', ids[0] || '');
  const select = document.getElementById('chatAgentGroupSelect');
  if (select) {
    select.innerHTML = groups.map(g => `<option value="${escapeHtml(g.id)}" ${g.id === ids[0] ? 'selected' : ''}>${escapeHtml(g.name)}</option>`).join('')
      || '<option value="">لا توجد مجموعات</option>';
    select.value = ids[0] || '';
  }
  const label = document.getElementById('chatGroupBtnLabel');
  if (label) updateChatSourceLabels();
  const badge = document.getElementById('chatGroupCountBadge');
  if (badge) updateChatSourceLabels();
  const items = document.getElementById('chatGroupChecklistItems');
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

function chatGroupDirector() {
  if (!document.getElementById('chatUseAgentGroupCheckbox')?.checked) return null;
  const groups = readChatAgentGroups();
  const chosen = groups.filter(g => readSelectedChatGroupIds(groups).includes(g.id));
  for (const g of chosen) {
    const dir = (g.agents || []).find(a => a && (a.is_director || a.role === 'director' || a.kind === 'director'));
    if (dir && agentsChosenInGroup(g).some(a => a.id === dir.id)) return { group: g, director: dir };
  }
  return null;
}

// سلطة واحدة معلنة: ما دام للمجموعة مدير قائد معيّن فيها، تتعطل أدوات
// نموذج المحادثة (نموذجه وتفكيره وسياقه وشواهده وسقف وفاته ونوع بحثه)
// لئلا تتنازع قيادتان؛ وتعطيل المدير من قائمة الوكلاء يعيدها فورًا.
function refreshDirectorAuthorityUI() {
  // سلطة المدير في البحث الموسع: ضوابط نموذج المحادثة (التفكير والسياق ونوع
  // البحث وسقف الوفاة والشواهد) تختفي تمامًا لا تعطّل فقط، حتى لا تربك الباحث
  // ولا تتداخل مع قيادة المدير — وما يخصها من قيم ففي بطاقة المدير وتوجيهاته
  // الخفية. أما في الحر (والمخصص) فالأدوات نظيفة مفعّلة كما في الافتراضي
  const found = chatScenario === 'expanded' ? chatGroupDirector() : null;
  ['chatModelSelect', 'chatThinkingSelect', 'chatContextSelect', 'intentSelect', 'deathMaxSelect', 'witnessDdBtn', 'btnToggleChatHybridSearch', 'chatCustomModelTrigger'].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    el.disabled = !!found;
    el.style.opacity = found ? '0.45' : '';
    if (found) el.title = 'القيادة لمدير المشروع داخل المجموعة';
  });
  if (chatScenario === 'expanded') {
    // في الموسع خيارات النموذج العلوية مختفية أصلًا منذ اختيار السيناريو،
    // بمدير وبلا مدير — فلا يعيدها غيابُ مدير ولا حضوره
    ['chatThinkingSelect', 'chatContextSelect', 'intentSelect', 'deathMaxSelect', 'witnessDdBtn'].forEach(id => {
      const el = document.getElementById(id);
      const wrap = el ? el.closest('.thinking-control') : null;
      if (wrap) wrap.style.display = 'none';
    });
  }
  const badge = document.getElementById('directorAuthorityBadge');
  if (badge) {
    badge.style.display = found ? 'block' : 'none';
    if (found) badge.textContent = `👑 القيادة لمدير المشروع «${found.director.name}» داخل المجموعة — عُطّلت أدوات نموذج المحادثة حتى لا تتنازع السلطة، والمدير يقود بنموذجه وتفكيره وتوجيهه. إن عطّلت المدير من قائمة الوكلاء عادت القيادة لنموذج المحادثة وتوجيهك.`;
  }
}

function editAgentFromChat(groupId, agentId) {
  // نافذة واحدة مضبوطة لتعديل الوكيل أينما ضُغط «تعديل»: نافذة تبويب
  // الوكلاء الأساسية بمنتقي نماذجها ونطاق كتبها، لا نافذة موازية للمحادثة.
  if (typeof window.openAgentEditorForGroup === 'function') {
    window.openAgentEditorForGroup(groupId, agentId);
  } else if (typeof showToast === 'function') {
    showToast('تعذر فتح محرر الوكيل');
  }
}

// =============================================================================
// 🗣️ جلسة مناقشة الباحث مع مدير المشروع حول بحث مغلق: حوار واستكمال للنواقص
// بلا بحث جديد من الصفر؛ المدير يطلب وكلاء بعينهم عند الحاجة، وعند الإقفال
// يعيد الصياغة النهائية من المحادثة المحفوظة، وتُستأنف الجلسة متى شاء الباحث.
// =============================================================================
function discussionState(sid) {
  return '';
}
function setDiscussionState(sid, v) {
  try { localStorage.removeItem('almojtahed_discussion_' + sid); } catch (e) { }
}
function refreshDiscussionBar() {
  const bar = document.getElementById('discussionBar');
  if (bar) bar.style.display = 'none';
}
function openDiscussion(idx) {
  if (typeof activeSessionId === 'undefined' || !activeSessionId) return;
  setDiscussionState(activeSessionId, 'open');
  if (typeof notifyDownload === 'function') { /* لا تنبيه تنزيل هنا */ }
  if (typeof showToast === 'function') showToast('🗣️ فُتحت جلسة المناقشة مع مدير المشروع: اكتب سؤالك أو النقص المطلوب استكماله في صندوق الرسائل', 3500);
  const input = document.getElementById('chatInputText');
  if (input) { input.focus(); input.placeholder = 'ناقش مدير المشروع: ما النقص؟ ما الذي تريد التحقق منه أو استكماله؟'; }
  if (typeof scrollToBottom === 'function') scrollToBottom();
}
function closeDiscussion() {
  if (typeof activeSessionId === 'undefined' || !activeSessionId) return;
  setDiscussionState(activeSessionId, '');
  const input = document.getElementById('chatInputText');
  if (input) input.placeholder = 'اسأل المغني في الفقه، الأصول، الحديث، أو ناقش نصوص المسائل...';
  if (typeof showToast === 'function') showToast('أُنهيت المناقشة مؤقتًا؛ محادثتها محفوظة وتستطيع استئنافها بزر «المناقشة» متى شئت', 3000);
}
// 🏛 سجل مخاطر إدارة المخاطر بجداول ماركداون — يُبنى من أحداث الحزمة
// مدمجةً بلا تكرار، ويُعرض ملوّنًا في اللوحة والتقارير.
function buildRiskRegisterMd(events, opts) {
  opts = opts || {};
  const seen = new Map();
  (events || []).forEach(e => {
    const key = (e.kind || '') + '|' + (e.title || '');
    if (seen.has(key)) { seen.get(key)._dup = (seen.get(key)._dup || 1) + 1; return; }
    seen.set(key, Object.assign({}, e));
  });
  const ev = Array.from(seen.values());
  const icons = { 'عالية': '🔴', 'متوسطة': '🟡', 'منخفضة': '⚪' };
  const cell = s => String(s || '').replace(/\s+/g, ' ').replace(/\|/g, '¦').slice(0, 180);
  const done = e => /^(مُغلق|عولج آليًا|موثق)/.test(e.status || '');
  const classes = opts.dropLow ? ['عالية', 'متوسطة'] : ['عالية', 'متوسطة', 'منخفضة'];
  const L = ['## مخاطر مفتوحة', ''];
  const meta = [];
  if (opts.verdict) meta.push('**الحكم:** ' + opts.verdict);
  if (opts.officer) meta.push('**المسؤول:** ' + opts.officer);
  if (meta.length) L.push(meta.join(' · '), '');
  const openEv = ev.filter(e => !done(e) && classes.includes(e.cls));
  if (!openEv.length) {
    L.push('لا مخاطر مفتوحة عالية أو متوسطة في عدسة هذا البحث.');
    return L.join('\n');
  }
  L.push('| الخطورة | مفتوحة |', '|---|---|');
  classes.forEach(cls => {
    const n = openEv.filter(e => e.cls === cls).length;
    if (n) L.push(`| ${icons[cls] || ''} ${cls} | ${n} |`);
  });
  classes.forEach(cls => {
    const grp = openEv.filter(e => e.cls === cls);
    if (!grp.length) return;
    L.push('', `### ${icons[cls] || ''} ${cls} (${grp.length})`, '', '| # | الخطر | الدليل | الإجراء |', '|---|---|---|---|');
    grp.forEach((e, i) => L.push(`| ${i + 1} | ${cell(e.title)}${e._dup ? ' (×' + e._dup + ')' : ''} | ${cell(e.evidence)} | ${cell(e.action)} |`));
  });
  return L.join('\n');
}

function renderMarkdownInto(el, md) {
  if (!el) return;
  let html = md;
  if (typeof marked !== 'undefined' && (marked.parse || typeof marked === 'function')) {
    try { html = (marked.parse || marked)(md); } catch (e) { }
  }
  el.innerHTML = '<div class="md-report">' + html + '</div>';
}

// 🔧 الإصلاح الآلي الشامل: تمرير آخر إجابة بحث على بوابة التوثيق خادميًا
// (ضبط تخريج وطبعات ومواضع، شفاء إحالات، استبعاد خارج المكتبة) وحفظها
// مصححة مكانها، بملخص ما أُصلح وما بقي مما يحتاج بحثًا أو قرارًا.
async function runResearchAutofix() {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  const panel = document.getElementById('riskControlPanel');
  if (!session) return;
  const msgs = session.messages || [];
  let msg = null;
  for (let i = msgs.length - 1; i >= 0; i--) {
    const m = msgs[i];
    if (m.role !== 'assistant' || (m.content || '').length < 200) continue;
    if (m.stage === 'discussion') continue;
    msg = m;
    break;
  }
  if (!msg) { if (typeof showToast === 'function') showToast('لا إجابة بحث محفوظة في هذه المحادثة للإصلاح', 3000); return; }
  if (!panel) {
    if (typeof toggleRiskControlPanel === 'function') toggleRiskControlPanel();
  }
  const host = document.getElementById('riskControlPanel');
  if (host) host.innerHTML = '<div style="padding:6px;">🔧 جارٍ الإصلاح الآلي الشامل على بوابة التوثيق…</div>';
  try {
    const res = await fetch('/api/research-autofix', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ html: msg.content, witnesses: msg.witnesses || [], chat_id: activeSessionId || session.id || '' })
    });
    if (!res.ok) throw new Error('autofix ' + res.status);
    const data = await res.json();
    const s = data.summary || {};
    if (s.changed) {
      msg.content = data.html;
      if (data.research_audit && typeof data.research_audit === 'object') {
        if (msg.research_audit && msg.research_audit.critique && !data.research_audit.critique) {
          data.research_audit.critique = msg.research_audit.critique;
        }
        msg.research_audit = data.research_audit;
      }
      renderSessionMessages(activeSessionId);
    } else if (data.research_audit && typeof data.research_audit === 'object') {
      if (msg.research_audit && msg.research_audit.critique && !data.research_audit.critique) {
        data.research_audit.critique = msg.research_audit.critique;
      }
      msg.research_audit = data.research_audit;
      renderSessionMessages(activeSessionId);
    }
    // تُحفظ نتيجة الإصلاح على الجلسة: إعادة فتح النافذة تُظهر أثره ونسبته
    // بدل قائمة جامدة لا تدل على ما عولج فعلًا.
    session.lastAutofix = { ts: new Date().toISOString(), summary: s };
    if (data.research_register && typeof attachResearchRegister === 'function') {
      attachResearchRegister(session, data.research_register);
    }
    if (typeof saveChatSessions === 'function') saveChatSessions();
    const fixed = [];
    if (s.takhrij_fixed) fixed.push(`ضبط تخريج وطبعاته: ${s.takhrij_fixed}`);
    if (s.repaired) fixed.push(`مواضع إحالات صُححت: ${s.repaired}`);
    if (s.healed) fixed.push(`إحالات شُفيت وخُتمت: ${s.healed}`);
    if (s.excluded_outside) fixed.push(`نقول خارج المكتبة استُبعدت: ${s.excluded_outside}`);
    if (s.tier_resolved) fixed.push(`وسيط وحيد وُجد له أصل: ${s.tier_resolved}`);
    if (s.stamps_deduped) fixed.push(`أختام مكررة حُذفت من الحواشي: ${s.stamps_deduped}`);
    if (s.footnotes_dropped) fixed.push(`حواشٍ فُرّغت من التكرار فحُذفت: ${s.footnotes_dropped}`);
    if (s.wasita_fns) fixed.push(`نقل بالواسطة حُذف لأن أصله في المكتبة: ${s.wasita_fns} حاشية`);
    if (s.stamps_capped) fixed.push(`وسوم هيمنة أُنزلت: ${s.stamps_capped}`);
    const ratio = s.checked ? Math.round(100 * (s.checked - (s.unverified || 0)) / s.checked) : null;
    const cell = x => String(x || '').replace(/\s+/g, ' ').replace(/\|/g, '¦').slice(0, 150);
    const md = ['## 🔧 نتيجة الإصلاح الآلي الشامل', '',
      s.changed ? 'طُبّق على الإجابة المحفوظة وحُفظت مصححة.' : 'لا تغيير: الإجابة مطابقة لبوابة التوثيق أصلًا.',
      ratio !== null ? `**نسبة إغلاق فحص التوثيق: ${ratio}٪** — فُحص ${s.checked} نقلًا، ثبت أو صُحّح منها ${s.checked - (s.unverified || 0)}، وبقي ${s.unverified || 0} للمراجعة البشرية.` : '', '',
      fixed.length ? '### ✅ ما أُصلح في هذه الجولة\n' + fixed.map(x => '- ' + x).join('\n') : '### ✅ ما أُصلح في هذه الجولة\n- لا بنود قابلة للإصلاح الآلي ظهرت.', ''];
    const fails = s.failures || [];
    if (fails.length) {
      md.push('### ⚠️ ما بقي — يحتاج بحثًا تكميليًا أو قرارًا', '', '| النقل | رقم الحاشية | سبب البقاء |', '|---|---|---|');
      fails.slice(0, 12).forEach(f => md.push(`| «${cell((f.quote || '').slice(0, 90))}» | ${f.num ?? '—'} | ${cell(f.reason)} |`));
      md.push('');
    } else md.push('### ⚠️ ما بقي\n- لا شيء مفتوحًا في فحص التوثيق.', '');
    if ((s.madhhab_gaps || []).length) md.push('قصور استغراق باقٍ: ' + s.madhhab_gaps.map(g => `${g.madhhab} (${g.books} كتابًا في ${g.layers} طبقة)`).join('، ') + ' — يحتاج بحثًا تكميليًا لا إصلاحًا آليًا.', '');
    if ((s.hadith_core_gaps || []).length) md.push('أصول حديثية غائبة بلا بطاقة ولا تصريح خلو: ' + s.hadith_core_gaps.map(g => g.work).join('، ') + '.', '');
    if ((s.takhrij_sahihayn_missed || []).length) md.push('تخريج ناقص: الحديث ثابت في الصحيحين ولم يُعزَ إليهما في الحاشية.', '');
    // المراجع لا تُعاد طباعتها كاملة عند كل إصلاح: دلتا فقط.
    if (s.refs_after !== undefined) {
      md.push(`**المراجع المستشهد بها في الجواب: ${s.refs_before} ← ${s.refs_after} كتابًا**`
        + ((s.refs_added || []).length ? `؛ أُضيف أو صُحّح إليها في هذه الجولة: ${s.refs_added.map(r => r.title).join('، ')}` : '؛ لا مراجع مضافة')
        + (s.refs_removed ? `؛ وحُذف منها ${s.refs_removed} باستبعاد نقولها` : '')
        + '. القائمة الكاملة كما هي تحت الجواب، ولا تُعاد طباعتها هنا.');
    }
    const out = document.getElementById('riskControlPanel');
    const pkg = registerForSession(session) || data.research_register;
    if (out && pkg) fillRiskRegisterPanel(out, pkg, session);
    else if (out) renderMarkdownInto(out, md.join('\n'));
    const before = s.risk_pct_before;
    const after = s.risk_pct_after;
    let toast = s.changed ? 'اكتمل الإصلاح الآلي وحُفظت الإجابة مصححة' : 'الإجابة سليمة توثيقيًا — لا إصلاح لزم';
    if (s.stamps_deduped) {
      const a0 = Math.round(100 * (s.dominance_share_before || 0));
      const a1 = Math.round(100 * (s.dominance_share_after || 0));
      toast += ` · هيمنة الأختام ${a0}٪ ← ${a1}٪`;
    }
    if (before !== undefined && after !== undefined) {
      toast += after > before ? ` · نسبة المعالجة ${before}٪ ← ${after}٪` : ` · نسبة السجل ${after}٪ (بنود التوثيق فقط؛ تغطية الفريق تُعالج عبر المدير)`;
    }
    if (typeof showToast === 'function') showToast(toast, 5000);
  } catch (e) {
    const errHost = document.getElementById('riskControlPanel');
    if (errHost) errHost.innerHTML = '<div style="padding:6px;">تعذر الإصلاح الآلي: ' + String(e && e.message || e) + '</div>';
  }
}

// 🏛 زر الضبط في المناقشة: سجل مخاطر هذا البحث من حزمته المحفوظة مقطعًا
// تشيك ليست (عالية 🔴 في الأعلى، متوسطة 🟡، منخفضة ⚪)؛ يعلّم الباحث ما
// يشاء فيصل مديرَ المشروع بتوجيه محاسبة رقابي يُبنى خادميًا ولا يرى
// الباحث صياغته، ثم يتحقق مسؤول المخاطر من إغلاق البنود في السجل.
let _riskPanelReq = 0;

function closeRiskRegisterOverlay() {
  _riskPanelReq += 1;
  const ov = document.getElementById('riskRegisterOverlay');
  if (ov) ov.remove();
}

function attachResearchRegister(session, src) {
  if (!session || !src) return null;
  const chatId = String(session.id || '');
  const incomingId = String(src.chat_id || '');
  if (incomingId && incomingId !== chatId) return session.research_register || null;
  const ts = src.ts || new Date().toISOString();
  session.research_register = {
    register_id: src.register_id || (chatId + ':' + ts),
    chat_id: chatId,
    ts,
    question: src.question || '',
    group: src.group || '',
    risk_officer: src.risk_officer || '',
    risk_verdict: src.risk_verdict || '',
    risk_events: src.risk_events || [],
    risk_memo: src.risk_memo || '',
    risk_treatments: src.risk_treatments || []
  };
  return session.research_register;
}

function registerForSession(session) {
  const reg = session && session.research_register;
  if (reg && String(reg.chat_id || '') === String(session.id || '')) return reg;
  return null;
}

function riskItemProgress(e) {
  const st = String((e && e.status) || '');
  if (/^(مُغلق|عولج آليًا|موثق)/.test(st)) return 100;
  let p = Number(e && e.progress);
  if (!Number.isFinite(p) || p < 0) p = 0;
  const m = st.match(/(\d{1,3})\s*٪/);
  if (m) p = Math.max(p, parseInt(m[1], 10));
  if (/^قيد المعالجة/.test(st) && p < 10) p = 10;
  return Math.max(0, Math.min(100, p));
}

function riskRegisterPct(events) {
  const ev = events || [];
  if (!ev.length) return 100;
  return Math.round(ev.reduce((s, e) => s + riskItemProgress(e), 0) / ev.length);
}

function fillRiskRegisterPanel(panel, pkg, session) {
  if (!panel || !pkg) return;
  const sid = String((session && session.id) || activeSessionId || '');
  if (String(pkg.chat_id || sid) !== sid) {
    panel.innerHTML = '<div style="padding:4px;">هذا السجل ليس لهذه المحادثة.</div>';
    return;
  }
  const esc = s => String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const events = pkg.risk_events || [];
  const isDone = e => riskItemProgress(e) >= 100;
  const doneN = events.filter(isDone).length;
  const partialN = events.filter(e => !isDone(e) && riskItemProgress(e) > 0).length;
  const pct = riskRegisterPct(events);
  const treats = pkg.risk_treatments || [];
  const lastTreat = treats.length ? treats[treats.length - 1] : null;
  const la = session && session.lastAutofix ? session.lastAutofix : null;
  let h = '<div style="border:1px solid rgba(150,130,90,.35); border-radius:10px; padding:10px 12px; margin-bottom:10px;">'
    + `<div style="display:flex; justify-content:space-between; align-items:center; gap:10px;"><b>📊 نسبة المعالجة: ${pct}٪</b><span style="font-size:12px;">أُغلق ${doneN} · جزئي ${partialN} · مفتوح ${events.length - doneN - partialN} من ${events.length}</span></div>`
    + `<div style="height:8px; background:rgba(150,130,90,.18); border-radius:6px; margin-top:7px; overflow:hidden;"><div style="height:100%; width:${pct}%; background:linear-gradient(90deg,#b98a2f,#d9a400);"></div></div>`;
  if (lastTreat) {
    const closedT = (lastTreat.items || []).filter(t => t.verdict === 'مُغلق').length;
    const partT = (lastTreat.items || []).filter(t => t.verdict === 'جزئي' || (t.progress > 0 && t.verdict !== 'مُغلق')).length;
    const src = lastTreat.source === 'autofix' ? 'الإصلاح الآلي' : 'المدير ومسؤول المخاطر';
    let delta = '';
    if (lastTreat.pct_before !== undefined && lastTreat.pct_after !== undefined) {
      const d = lastTreat.pct_after - lastTreat.pct_before;
      delta = `النسبة ${lastTreat.pct_before}٪ ← ${lastTreat.pct_after}٪` + (d ? ` (${d > 0 ? '+' : ''}${d})` : '') + ' — ';
    }
    h += `<div style="font-size:12px; margin-top:7px;">آخر معالجة عبر ${src} (${esc(String(lastTreat.ts || '').slice(0, 16).replace('T', ' '))}): ${delta}أُغلق ${closedT} · جزئي ${partT} من ${(lastTreat.items || []).length} بندًا.</div>`;
  }
  if (la && la.summary) {
    const s = la.summary;
    const r = s.checked ? Math.round(100 * (s.checked - (s.unverified || 0)) / s.checked) : null;
    h += `<div style="font-size:12px; margin-top:5px;">آخر إصلاح آلي (${esc(String(la.ts || '').slice(0, 16).replace('T', ' '))}): نسبة إغلاق فحص التوثيق ${r !== null ? r + '٪' : '—'}، بقي ${(s.failures || []).length} موضعًا منبّهًا، والمراجع ${s.refs_before} ← ${s.refs_after}.</div>`;
  }
  h += '<div style="font-size:11.5px; opacity:.85; margin-top:7px;">الشريط متوسط نسب البنود (جزئي + تام). الإصلاح الآلي يحرّك بنود التوثيق فقط؛ قصور الفريق والتغطية لا تتحرك إلا بمعالجة المدير بعد قياسه النسبة وإقرار مسؤول المخاطر. لا تُعاد المحاولة إن لم يتغير الشريط بعد جولة أُعلنت نسبها.</div></div>';
  h += '<div style="display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:8px;">'
    + '<button type="button" class="btn-msg-export" onclick="runResearchAutofix()" style="font-weight:700;">🔧 إصلاح آلي شامل (من المحفوظ — ثوانٍ)</button>'
    + '<button type="button" class="btn-msg-export" onclick="produceFinalResearch()" style="font-weight:700;">🔒 إنشاء البحث النهائي القابل للطباعة</button>'
    + '<button type="button" class="btn-msg-export" onclick="closeRiskRegisterOverlay()">إغلاق النافذة</button>'
    + '<span style="font-size:11.5px; opacity:.85;">«إغلاق النافذة» يخفي هذا اللوح فقط ولا يغيّر شيئًا؛ والزر الأخير قبله هو وحده الذي يقفل العمل ويصوغ البحث النهائي النظيف للطباعة.</span></div>';
  panel.innerHTML = h + '<div id="riskRegisterView"></div><div id="riskChecklist"></div>';
  renderMarkdownInto(document.getElementById('riskRegisterView'),
    buildRiskRegisterMd(events, { verdict: pkg.risk_verdict, officer: pkg.risk_officer }));
  const list = document.getElementById('riskChecklist');
  if (!events.length) { list.innerHTML = '<div style="padding:4px;">لا أحداث مخاطر مسجلة في هذا البحث ضمن الحدود المعتمدة.</div>'; return; }
  let c = '<div style="font-weight:700; margin:10px 0 5px;">معالجة بحثية عبر مدير المشروع — علّم ما لا يصلحه الإصلاح الآلي (البنود المُغلقة لا تظهر هنا):</div>';
  events.map((e, i) => [e, i]).forEach(([e, i]) => {
    if (isDone(e)) return;
    const dot = e.cls === 'عالية' ? '#dc2626' : (e.cls === 'متوسطة' ? '#d9a400' : '#9ca3af');
    const note = (e.status || '').replace(/^مفتوح[:：]?\s*/, '');
    const ip = riskItemProgress(e);
    c += `<label style="display:flex; gap:8px; align-items:flex-start; padding:6px 8px; border:1px solid rgba(150,130,90,.3); border-radius:8px; margin-bottom:5px;">
      <input type="checkbox" class="risk-item-check" value="${i}" style="margin-top:5px;">
      <span style="flex:1;"><span style="display:inline-block; width:9px; height:9px; border-radius:50%; background:${dot}; margin-left:5px;"></span><b>${esc(e.title)}</b>
      <span style="display:inline-block; font-size:11px; margin-right:6px; opacity:.85;">${ip}٪</span>
      <div style="height:5px; background:rgba(150,130,90,.16); border-radius:4px; margin:4px 0 6px; overflow:hidden;"><div style="height:100%; width:${ip}%; background:#c9a227;"></div></div>
      <small>${esc(e.evidence)}</small>${note ? `<br><small style="color:#b3541e;">آخر قياس: ${esc(note.slice(0, 220))}</small>` : ''}</span></label>`;
  });
  c += '<div style="margin-top:8px;"><button type="button" class="btn-msg-export" onclick="sendRiskControlItems()">📨 إرسال البنود المعلّمة إلى مدير المشروع (بحث تكميلي — دقائق)</button></div>';
  list.innerHTML = c;
}

async function toggleRiskControlPanel() {
  const existing = document.getElementById('riskRegisterOverlay');
  if (existing) { closeRiskRegisterOverlay(); return; }
  const sid = String(activeSessionId || '');
  if (!sid) return;
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  const ov = document.createElement('div');
  ov.id = 'riskRegisterOverlay';
  ov.className = 'risk-register-overlay';
  ov.dataset.bound = sid;
  const local = registerForSession(session);
  const rid = (local && local.register_id) || (sid + ':…');
  ov.innerHTML = '<div class="risk-register-box" role="dialog" aria-modal="true">'
    + '<div class="risk-register-head"><div style="flex:1; min-width:0"><b>🏛 سجل مخاطر إدارة المخاطر</b>'
    + `<div class="risk-register-meta">محادثة <span dir="ltr">${sid}</span>`
    + (session && session.title ? ' · ' + String(session.title).slice(0, 60) : '')
    + `<br>ختم السجل: <span dir="ltr">${rid}</span></div></div>`
    + '<button type="button" class="btn-msg-export" onclick="closeRiskRegisterOverlay()">إغلاق ✕</button></div>'
    + '<div id="riskControlPanel" class="risk-register-body"></div></div>';
  ov.addEventListener('click', e => { if (e.target === ov) closeRiskRegisterOverlay(); });
  document.body.appendChild(ov);
  const panel = document.getElementById('riskControlPanel');
  const req = ++_riskPanelReq;
  if (panel) panel.innerHTML = '<div style="padding:4px;">جارٍ جلب سجل المخاطر الخاص بهذه المحادثة…</div>';
  let pkg = local;
  try {
    const res = await fetch('/api/research-package/' + encodeURIComponent(sid));
    if (res.ok) {
      const remote = await res.json();
      if (remote && remote.found && String(remote.chat_id || sid) === sid) {
        pkg = remote;
        attachResearchRegister(session, remote);
        if (typeof saveChatSessions === 'function') saveChatSessions();
      }
    }
  } catch (e) { }
  if (req !== _riskPanelReq) return;
  if (sid !== String(activeSessionId || '') || ov.dataset.bound !== sid) {
    closeRiskRegisterOverlay();
    return;
  }
  const meta = ov.querySelector('.risk-register-meta');
  if (meta && pkg) {
    meta.innerHTML = 'محادثة <span dir="ltr">' + sid + '</span>'
      + (session && session.title ? ' · ' + String(session.title).slice(0, 60) : '')
      + '<br>ختم السجل: <span dir="ltr">' + (pkg.register_id || rid) + '</span>';
  }
  if (!pkg || (!(pkg.risk_events || []).length && !pkg.risk_memo && !pkg.found && !pkg.register_id)) {
    if (panel) panel.innerHTML = '<div style="padding:4px;">لا حزمة مخاطر محفوظة لهذه المحادثة — سجلات المخاطر تُحفظ مع البحث نفسه ولا تُنقل إلى محادثة أخرى.</div>';
    return;
  }
  fillRiskRegisterPanel(panel, pkg, session);
}
window.closeRiskRegisterOverlay = closeRiskRegisterOverlay;
window.toggleRiskControlPanel = toggleRiskControlPanel;

async function produceFinalResearch() {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session) return;
  if (typeof closeRiskRegisterOverlay === 'function') closeRiskRegisterOverlay();
  // النسخة النهائية من المحفوظ نفسه (بوابة + تنقية موضعية في ثوانٍ)،
  // لا إعادة كتابة مدير من سياق المحادثة تختصر البحث وتطول دقائق طويلة.
  const msgs = session.messages || [];
  let src = null, srcIdx = -1;
  for (let i = msgs.length - 1; i >= 0; i--) {
    const m = msgs[i];
    if (m.role === 'assistant' && m.stage !== 'discussion' && (m.content || '').length > 500) { src = m; srcIdx = i; break; }
  }
  // مواد المناقشة اللاحقة للبحث: لا تدخل النهائية إلا بكتل توجيه
  // ⟦إدراج-نهائي⟧ الصريحة من المدير، وتُزرع في مواضعها المعلنة.
  const discussionTexts = msgs.slice(srcIdx + 1)
    .filter(m => m.role === 'assistant' && m.stage === 'discussion')
    .map(m => m.content || '');
  if (!src) { if (typeof showToast === 'function') showToast('لا بحث محفوظ في هذه المحادثة لإعداد نسخته النهائية', 3000); return; }
  if (typeof showToast === 'function') showToast('🔒 جارٍ إعداد النسخة النهائية من المحفوظ (بوابة التوثيق والتنقية)…', 3000);
  const t0 = Date.now();
  try {
    const res = await fetch('/api/research-finalize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ html: src.content, witnesses: src.witnesses || [], discussion_texts: discussionTexts, chat_id: activeSessionId || session.id || '' })
    });
    if (!res.ok) throw new Error('finalize ' + res.status);
    const data = await res.json();
    const s = data.summary || {};
    session.messages.push({
      role: 'assistant', content: data.html, stage: 'final',
      model: 'إعداد نهائي من المحفوظ (بوابة التوثيق)',
      duration_ms: Date.now() - t0, witnesses: src.witnesses || [],
      research_audit: (data.research_audit && typeof data.research_audit === 'object') ? data.research_audit : undefined
    });
    if (data.research_register && typeof attachResearchRegister === 'function') {
      attachResearchRegister(session, data.research_register);
    }
    setDiscussionState(activeSessionId, 'closed');
    renderSessionMessages(activeSessionId);
    if (typeof saveChatSessions === 'function') saveChatSessions();
    const bits = [`اكتمل الإعداد النهائي في ${Math.max(1, Math.round((Date.now() - t0) / 1000))} ثانية من المحفوظ`];
    if (s.takhrij_fixed) bits.push(`ضُبط ${s.takhrij_fixed} تخريجًا`);
    if (s.repaired) bits.push(`صُحّح ${s.repaired} موضعًا`);
    if (s.purged_paras) bits.push(`نُقّيت ${s.purged_paras} فقرة`);
    if ((s.insertions_applied || []).length) bits.push(`أُدرجت ${s.insertions_applied.length} مادة من المناقشة في مواضعها (بعد حواشٍ ${s.insertions_applied.join('، ')})`);
    if ((s.insertions_failed || []).length) bits.push(`تعذر إدراج مادة بعد حاشية ${s.insertions_failed.join('، ')} — راجع رقم الحاشية مع المدير`);
    if (s.stamps_deduped || s.footnotes_dropped || s.wasita_fns) bits.push(`خُفّضت الأختام المكررة ${s.stamps_before} ← ${s.stamps_after}` + (s.footnotes_dropped ? ` وحُذفت ${s.footnotes_dropped} حاشية تكرار` : '') + (s.wasita_fns ? ` ومُنع ${s.wasita_fns} نقلًا بالواسطة أصله في المكتبة` : '') + ` (هيمنة ${Math.round(100 * (s.dominance_share_before || 0))}٪ ← ${Math.round(100 * (s.dominance_share_after || 0))}٪)`);
    if (s.unverified) bits.push(`بقي ${s.unverified} موضعًا للمراجعة (في التقرير لا في الورقة)`);
    if (typeof showToast === 'function') showToast('🔒 ' + bits.join(' · '), 6000);
  } catch (e) {
    // لا بديل إعادة كتابة بعد اليوم: تعذّر الإعداد من المحفوظ يُعلن
    // ويبقى البحث كما هو، ولا تُستبدل به صياغة مولّدة تختصره.
    if (typeof showToast === 'function') showToast('تعذر إعداد النسخة النهائية من المحفوظ — بحثك كما هو لم يُمسّ؛ أعد المحاولة بعد لحظات', 5000);
  }
}

async function sendRiskControlItems() {
  const checks = Array.from(document.querySelectorAll('.risk-item-check:checked')).map(c => parseInt(c.value, 10));
  if (!checks.length) { if (typeof showToast === 'function') showToast('علّم بندًا واحدًا على الأقل من سجل المخاطر أولًا', 3000); return; }
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session) return;
  if (discussionState(activeSessionId) !== 'open') setDiscussionState(activeSessionId, 'open');
  session.messages.push({ role: 'user', content: '🏛 أرسلتُ ' + checks.length + ' بندًا من بنود سجل مخاطر هذا البحث إلى مدير المشروع للمعالجة الفورية ومحاسبة المتسبب فيها، على أن يعالجها من حزمة البحث المحفوظة أو يطلب الوكيل المعني بسدّ ما قصّر فيه.' });
  if (typeof closeRiskRegisterOverlay === 'function') closeRiskRegisterOverlay();
  renderSessionMessages(activeSessionId);
  if (typeof saveChatSessions === 'function') saveChatSessions();
  await triggerChatCompletion(session, [], { discussionMode: 'open', riskControl: checks });
  if (typeof showToast === 'function') showToast('أُرسلت بنود الضبط؛ يقيس المدير نسبة كل بند ثم يقرّها مسؤول المخاطر — أعد فتح «الضبط» لترى حركة الشريط', 4500);
}

async function finalizeDiscussion() {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session) return;
  // إقفال المناقشة = إعداد النهائي من المحفوظ نفسه بإصلاحاته (مسار
  // سريع واحد لا ثاني له)؛ أُلغيت إعادة الصياغة التوليدية التي كانت
  // تختصر البحث إلى خمسه وتستغرق دقائق طويلة.
  if (discussionState(activeSessionId) === 'open') {
    session.messages.push({
      role: 'user',
      content: '🔒 أُقفلت جلسة المناقشة باتفاقنا، وطُلب إعداد النسخة النهائية من البحث المحفوظ نفسه مع إصلاحاته التوثيقية.'
    });
    setDiscussionState(activeSessionId, 'closed');
    const input = document.getElementById('chatInputText');
    if (input) input.placeholder = 'اسأل المغني في الفقه، الأصول، الحديث، أو ناقش نصوص المسائل...';
    renderSessionMessages(activeSessionId);
    if (typeof saveChatSessions === 'function') saveChatSessions();
  }
  await produceFinalResearch();
}

// =============================================================================
// 🔭 بحث مفلتر داخل نص الإجابة نفسها: عدّادات (مرات الورود، كلمات العبارة،
// الجمل الحاوية)، وتظليل تلقائي لكل موضع، وقائمة جمل مفلترة يقفز منها
// الباحث إلى الموضع بعينه، مع تنقل سابق/تالٍ بين المواضع.
// =============================================================================
let _answerSearch = { idx: null, marks: [], current: -1 };

function _ansNormChar(ch) {
  if (/[\u064B-\u0652\u0670\u0640]/.test(ch)) return '';
  if ('إأآٱ'.includes(ch)) return 'ا';
  if (ch === 'ى') return 'ي';
  if (ch === 'ة') return 'ه';
  if (ch === 'ؤ') return 'و';
  if (ch === 'ئ') return 'ي';
  return ch;
}
function _ansNormalize(s) { return (s || '').split('').map(_ansNormChar).join(''); }

function _ensureAnswerSearchModal() {
  if (document.getElementById('answerSearchModal')) return;
  const st = document.createElement('style');
  st.textContent = 'mark.ans-hit{background:#ffe58a;color:inherit;padding:0 1px;border-radius:3px;} mark.ans-hit.ans-current{background:#ff9d45;outline:2px solid #e07b1f;}';
  document.head.appendChild(st);
  const d = document.createElement('div');
  d.id = 'answerSearchModal';
  d.style.cssText = 'display:none;position:fixed;inset:0;z-index:9999;background:transparent;direction:rtl;pointer-events:none;';
  d.innerHTML = `
    <div id="answerSearchPanel" style="pointer-events:auto;position:absolute;top:7vh;left:50%;transform:translateX(-50%);width:min(640px,94vw);background:var(--bg-surface,#fff);border-radius:14px;box-shadow:0 18px 50px rgba(0,0,0,0.35);padding:16px 18px;max-height:84vh;display:flex;flex-direction:column;">
      <div id="answerSearchDragHandle" title="اسحب من هذا الشريط لتحريك النافذة ومشاهدة التظليل في الإجابة" style="display:flex;justify-content:space-between;align-items:center;gap:10px;cursor:move;touch-action:none;user-select:none;-webkit-user-select:none;">
        <strong style="font-size:15px;">🔭 بحث في نص الإجابة <span style="font-size:11px;opacity:0.65;font-weight:400;">(قابلة للسحب ⠿)</span></strong>
        <button type="button" class="btn-msg-export" onclick="closeAnswerSearch()">إغلاق ✕</button>
      </div>
      <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
        <input id="answerSearchInput" type="text" placeholder="اكتب حرفًا أو كلمة أو جملة للبحث داخل هذه الإجابة..." style="flex:1;min-width:220px;padding:9px 12px;border:1px solid var(--border-subtle,#ccc);border-radius:9px;font-size:14px;" oninput="runAnswerSearch()" onkeydown="if(event.key==='Enter'){event.preventDefault();stepAnswerSearch(1);}">
        <button type="button" class="btn-msg-export" onclick="stepAnswerSearch(-1)">▲ السابق</button>
        <button type="button" class="btn-msg-export" onclick="stepAnswerSearch(1)">▼ التالي</button>
      </div>
      <label style="margin-top:8px;font-size:12.5px;display:flex;gap:6px;align-items:center;cursor:pointer;">
        <input id="answerSearchFlex" type="checkbox" checked onchange="runAnswerSearch()">
        بحث مرن: تجاهل التشكيل والهمزات والألف المقصورة والتاء المربوطة
      </label>
      <div id="answerSearchStats" style="margin-top:9px;font-size:13px;line-height:1.9;color:var(--accent-gold,#9a6b1f);background:rgba(184,115,51,0.07);border:1px solid var(--border-subtle,#e2d8c3);border-radius:9px;padding:7px 11px;">اكتب عبارة البحث وستُظلَّل مواضعها في الإجابة تلقائيًا مع عدّاداتها هنا.</div>
      <div id="answerSearchResults" style="margin-top:10px;overflow-y:auto;display:flex;flex-direction:column;gap:6px;"></div>
    </div>`;
  document.body.appendChild(d);
  // سحب النافذة من شريط رأسها (ماوس ولمس) لتبقى الإجابة وتظليلاتها مرئية
  const panel = d.querySelector('#answerSearchPanel');
  const handle = d.querySelector('#answerSearchDragHandle');
  if (panel && handle) {
    handle.addEventListener('pointerdown', (e) => {
      if (e.target.closest('button')) return;
      const rect = panel.getBoundingClientRect();
      panel.style.left = rect.left + 'px';
      panel.style.top = rect.top + 'px';
      panel.style.transform = 'none';
      const offX = e.clientX - rect.left, offY = e.clientY - rect.top;
      handle.setPointerCapture(e.pointerId);
      const move = (ev) => {
        const w = panel.offsetWidth, h = panel.offsetHeight;
        let x = ev.clientX - offX, y = ev.clientY - offY;
        x = Math.max(-w + 90, Math.min(x, window.innerWidth - 90));
        y = Math.max(0, Math.min(y, window.innerHeight - 44));
        panel.style.left = x + 'px';
        panel.style.top = y + 'px';
      };
      const up = () => {
        handle.removeEventListener('pointermove', move);
        handle.removeEventListener('pointerup', up);
        handle.removeEventListener('pointercancel', up);
      };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', up);
      handle.addEventListener('pointercancel', up);
    });
  }
}

function openAnswerSearch(idx) {
  _ensureAnswerSearchModal();
  _clearAnswerHighlights();
  _answerSearch = { idx: idx, marks: [], current: -1 };
  const m = document.getElementById('answerSearchModal');
  m.style.display = 'block';
  const inp = document.getElementById('answerSearchInput');
  if (inp) { inp.focus(); if (inp.value.trim().length >= 2) runAnswerSearch(); }
}
function closeAnswerSearch() {
  _clearAnswerHighlights();
  const m = document.getElementById('answerSearchModal');
  if (m) m.style.display = 'none';
  _answerSearch = { idx: null, marks: [], current: -1 };
}
function _clearAnswerHighlights() {
  document.querySelectorAll('mark.ans-hit').forEach(mk => {
    const parent = mk.parentNode;
    if (parent) { parent.replaceChild(document.createTextNode(mk.textContent), mk); parent.normalize(); }
  });
  _answerSearch.marks = []; _answerSearch.current = -1;
}
function _answerContentEl() {
  const bubble = document.getElementById('chatMsg' + _answerSearch.idx);
  return bubble ? bubble.querySelector('.message-content') : null;
}
function runAnswerSearch() {
  _clearAnswerHighlights();
  const stats = document.getElementById('answerSearchStats');
  const results = document.getElementById('answerSearchResults');
  const q = (document.getElementById('answerSearchInput')?.value || '').trim();
  const flex = !!document.getElementById('answerSearchFlex')?.checked;
  if (results) results.innerHTML = '';
  if (!q || q.length < 2) { if (stats) stats.textContent = 'اكتب حرفين على الأقل للبحث داخل هذه الإجابة.'; return; }
  const content = _answerContentEl();
  if (!content) { if (stats) stats.textContent = 'تعذر العثور على نص الإجابة.'; return; }

  // جمع العقد النصية (عدا أزرار الإجراءات) ثم تظليل كل مواضع العبارة فيها
  const walker = document.createTreeWalker(content, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
      if (node.parentElement && node.parentElement.closest('.chat-msg-actions-bar, .chat-user-msg-actions-bar, button')) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    }
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  const nq = flex ? _ansNormalize(q) : q;
  let total = 0;
  for (const node of nodes) {
    const text = node.nodeValue;
    let hay = text, map = null;
    if (flex) {
      hay = ''; map = [];
      for (let i = 0; i < text.length; i++) { const nc = _ansNormChar(text[i]); if (nc) { hay += nc; map.push(i); } }
    }
    const spans = [];
    let pos = 0;
    while (true) {
      const hit = hay.indexOf(nq, pos);
      if (hit < 0) break;
      const s = flex ? map[hit] : hit;
      const e = flex ? (map[hit + nq.length - 1] + 1) : (hit + nq.length);
      spans.push([s, e]); total++;
      pos = hit + Math.max(nq.length, 1);
    }
    if (!spans.length) continue;
    const frag = document.createDocumentFragment();
    let last = 0;
    for (const [s, e] of spans) {
      if (s > last) frag.appendChild(document.createTextNode(text.slice(last, s)));
      const mk = document.createElement('mark');
      mk.className = 'ans-hit'; mk.textContent = text.slice(s, e);
      frag.appendChild(mk);
      last = e;
    }
    if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
    node.parentNode.replaceChild(frag, node);
  }
  _answerSearch.marks = Array.from(content.querySelectorAll('mark.ans-hit'));

  // عدّادات: مرات الورود، حروف العبارة وكلماتها، والجمل الحاوية لها
  const plain = content.textContent || '';
  const np = flex ? _ansNormalize(plain) : plain;
  const sentences = plain.split(/(?<=[.!؟؛:])\s+|\n+/).map(s => s.trim()).filter(Boolean);
  let sentHits = [], markCursor = 0;
  for (const s of sentences) {
    const ns = flex ? _ansNormalize(s) : s;
    let c = 0, p = 0;
    while (true) { const h = ns.indexOf(nq, p); if (h < 0) break; c++; p = h + Math.max(nq.length, 1); }
    if (c) { sentHits.push({ sentence: s, count: c, firstMark: markCursor }); markCursor += c; }
  }
  const wordsCount = q.split(/\s+/).filter(Boolean).length;
  if (stats) {
    stats.innerHTML = total
      ? `وُجدت العبارة <strong>${total}</strong> مرة في هذه الإجابة | عبارة البحث: ${q.length} حرفًا و${wordsCount} ${wordsCount === 1 ? 'كلمة' : 'كلمات'} | وردت في <strong>${sentHits.length}</strong> جملة | تنقّل بالسابق/التالي أو اضغط أي جملة للقفز إلى موضعها.`
      : 'لا مواضع لهذه العبارة في نص الإجابة. جرّب البحث المرن أو عبارة أقصر.';
  }
  if (results && sentHits.length) {
    results.innerHTML = sentHits.slice(0, 40).map((h, i) =>
      `<button type="button" onclick="jumpToAnswerMark(${h.firstMark})" style="text-align:right;padding:8px 11px;border:1px solid var(--border-subtle,#ddd);border-radius:9px;background:transparent;cursor:pointer;font-size:12.5px;line-height:1.8;">
         <span style="color:var(--accent-gold,#9a6b1f);font-weight:700;">${i + 1}.</span> ${escapeHtml(h.sentence.slice(0, 220))}${h.sentence.length > 220 ? '…' : ''} <span style="opacity:0.7;">(${h.count}×)</span>
       </button>`).join('');
  }
  if (_answerSearch.marks.length) jumpToAnswerMark(0);
}
function jumpToAnswerMark(i) {
  const marks = _answerSearch.marks;
  if (!marks.length) return;
  _answerSearch.current = ((i % marks.length) + marks.length) % marks.length;
  marks.forEach((mk, j) => mk.classList.toggle('ans-current', j === _answerSearch.current));
  marks[_answerSearch.current].scrollIntoView({ behavior: 'smooth', block: 'center' });
  const stats = document.getElementById('answerSearchStats');
  if (stats && marks.length) stats.innerHTML = stats.innerHTML.replace(/\| الموضع الحالي:.*$/, '') + ` | الموضع الحالي: ${_answerSearch.current + 1} من ${marks.length}`;
}
function stepAnswerSearch(dir) { jumpToAnswerMark((_answerSearch.current < 0 ? 0 : _answerSearch.current) + dir); }

// 📏 تقرير البحث: وثيقة ماركداون واحدة بجداول مرتبة — تُعرض ملوّنة في
// نافذة التقرير وتُحفظ بامتداد ‎.md‎.
function formatExcludedReportMd(items) {
  if (!items || !items.length) return [];
  const cell = s => String(s ?? '—').replace(/\s+/g, ' ').replace(/\|/g, '¦');
  const L = ['', '### نقول استُبعدت من الحواشي', '',
    '| الصيغة الأصلية | الكتاب | المؤلف | الموضع | الحكم |',
    '|---|---|---|---|---|'];
  items.slice(0, 24).forEach(x => {
    L.push(
      `| «${cell((x.quote || '').slice(0, 70))}» `
      + `| ${cell((x.title || x.label || '—').slice(0, 80))} `
      + `| ${cell((x.author || '—').slice(0, 50))} `
      + `| ${cell(x.locator || '—')} `
      + `| ${cell((x.verdict || '—').slice(0, 140))} |`);
  });
  return L;
}

function _rrDisposeCharts(ov) {
  (ov && ov._rrCharts || []).forEach(ch => { try { ch.dispose(); } catch (e) {} });
  if (ov) ov._rrCharts = [];
}

function renderResearchReportDashboard(host, entry) {
  if (!host || !entry) return;
  const a = entry.audit || {};
  const failed = (entry.agents_failed || []).length;
  const total = Number(entry.agents_total || 0);
  const checked = Number(a.checked || 0);
  const verified = Number(a.verified || 0);
  const relocated = Number(a.relocated || 0);
  const unverified = Number(a.unverified || 0);
  const excluded = (entry.excluded_items || []).length || Number(a.excluded_outside || 0);
  const ratio = checked ? Math.round(100 * (verified + relocated) / checked) : 0;
  const teamPct = total ? Math.round(100 * (total - failed) / total) : 0;
  const risk = entry.risk_events || [];
  const high = risk.filter(e => e.cls === 'عالية').length;
  const med = risk.filter(e => e.cls === 'متوسطة').length;
  const low = risk.filter(e => e.cls === 'منخفضة').length;
  const riskScore = Math.min(100, high * 35 + med * 12 + low * 4);
  const chars = Number(entry.answer_chars || 0);
  const witnesses = Number(entry.witnesses || 0);
  const duration = Number(entry.duration_s || 0);
  const fmtN = n => Number(n || 0).toLocaleString('ar-SA');
  const durTxt = duration ? (duration >= 60 ? (Math.round(duration / 6) / 10) + ' د' : duration + ' ث') : '—';
  host.innerHTML = `
    <section class="rr-dash" id="rrDash">
      <div class="rr-kpis">
        <div class="rr-kpi"><b>${fmtN(chars)}</b><span>حروف الجواب</span></div>
        <div class="rr-kpi"><b>${fmtN(witnesses)}</b><span>الشواهد</span></div>
        <div class="rr-kpi"><b>${fmtN(checked)}</b><span>نقول مفحوصة</span></div>
        <div class="rr-kpi"><b>${fmtN(excluded)}</b><span>مستبعدات</span></div>
        <div class="rr-kpi"><b>${fmtN(failed)}</b><span>سواقط الفريق</span></div>
        <div class="rr-kpi"><b>${durTxt}</b><span>مدة البحث</span></div>
      </div>
      <div class="rr-gauges">
        <div class="rr-gaugebox"><div id="rrGaugeAudit" class="rr-gauge"></div><div class="rr-gaugelabel">اكتمال التدقيق</div></div>
        <div class="rr-gaugebox"><div id="rrGaugeTeam" class="rr-gauge"></div><div class="rr-gaugelabel">اكتمال الفريق</div></div>
        <div class="rr-gaugebox"><div id="rrGaugeRisk" class="rr-gauge"></div><div class="rr-gaugelabel">مؤشر المخاطر</div></div>
      </div>
      <div class="rr-charts">
        <div class="rr-chartcard"><div class="rr-chart-caption">توزيع التدقيق التوثيقي</div><div id="rrPieAudit" class="rr-chart"></div></div>
        <div class="rr-chartcard"><div class="rr-chart-caption">حجم المادة والمستبعدات</div><div id="rrBarVol" class="rr-chart"></div></div>
        <div class="rr-chartcard"><div class="rr-chart-caption">أحداث المخاطر حسب الخطورة</div><div id="rrBarRisk" class="rr-chart"></div></div>
        <div class="rr-chartcard rr-chart-wide"><div class="rr-chart-caption">مدد المراحل</div><div id="rrLineStages" class="rr-chart"></div></div>
        <div class="rr-chartcard rr-chart-wide"><div class="rr-chart-caption">وكلاء الفريق: الشواهد وحجم التقرير</div><div id="rrBarAgents" class="rr-chart"></div></div>
      </div>
    </section>`;
  if (!window.echarts) return;
  const ov = document.getElementById('mdReportOverlay');
  const charts = [];
  const themeText = '#8a6414';
  const axis = { axisLabel: { fontSize: 11, color: themeText }, splitLine: { lineStyle: { color: 'rgba(140,120,90,.18)' } } };
  const gaugeOpt = (val, color, suffix) => ({
    series: [{
      type: 'gauge', startAngle: 210, endAngle: -30, min: 0, max: 100,
      radius: '100%', center: ['50%', '58%'],
      progress: { show: true, width: 14, roundCap: true, itemStyle: { color } },
      axisLine: { roundCap: true, lineStyle: { width: 14, color: [[1, 'rgba(140,120,90,.22)']] } },
      axisTick: { show: false }, splitLine: { show: false }, axisLabel: { show: false },
      pointer: { show: false }, anchor: { show: false },
      detail: { valueAnimation: true, formatter: '{value}' + suffix, fontSize: 22, fontWeight: 800, color: themeText, offsetCenter: [0, '8%'] },
      title: { show: false },
      data: [{ value: val }],
    }],
  });
  const init = (id, opt, height) => {
    const el = document.getElementById(id);
    if (!el) return null;
    if (height) el.style.height = height;
    const ch = echarts.init(el);
    ch.setOption(opt);
    charts.push(ch);
    return ch;
  };
  init('rrGaugeAudit', gaugeOpt(ratio, ratio >= 65 ? '#2e7d5b' : (ratio >= 50 ? '#d9a441' : '#b03a2e'), '%'));
  init('rrGaugeTeam', gaugeOpt(teamPct, teamPct >= 80 ? '#2e7d5b' : (teamPct >= 50 ? '#d9a441' : '#b03a2e'), '%'));
  init('rrGaugeRisk', gaugeOpt(riskScore, riskScore >= 50 ? '#b03a2e' : (riskScore >= 20 ? '#d9a441' : '#2e7d5b'), ''));
  init('rrPieAudit', {
    tooltip: { trigger: 'item' },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    series: [{
      type: 'pie', radius: ['42%', '68%'], center: ['50%', '44%'],
      label: { formatter: '{b}\n{c}', fontSize: 11 },
      data: [
        { name: 'ثابت في موضعه', value: verified, itemStyle: { color: '#2e7d5b' } },
        { name: 'ثابت في غير موضعه', value: relocated, itemStyle: { color: '#d9a441' } },
        { name: 'غير ثابت آليًا', value: unverified, itemStyle: { color: '#b03a2e' } },
        { name: 'مستبعد', value: excluded, itemStyle: { color: '#7a5a3a' } },
      ].filter(d => d.value > 0),
    }],
  });
  init('rrBarVol', {
    tooltip: { trigger: 'axis' },
    grid: { left: 36, right: 12, top: 18, bottom: 36 },
    xAxis: { type: 'category', data: ['شواهد', 'نقول مفحوصة', 'مستبعدات', 'سواقط'], axisLabel: { fontSize: 11, color: themeText } },
    yAxis: { type: 'value', ...axis },
    series: [{
      type: 'bar', barWidth: 28,
      data: [
        { value: witnesses, itemStyle: { color: '#b4552d' } },
        { value: checked, itemStyle: { color: '#2e7d5b' } },
        { value: excluded, itemStyle: { color: '#7a5a3a' } },
        { value: failed, itemStyle: { color: '#b03a2e' } },
      ],
    }],
  });
  init('rrBarRisk', {
    tooltip: { trigger: 'axis' },
    grid: { left: 36, right: 12, top: 18, bottom: 36 },
    xAxis: { type: 'category', data: ['عالية', 'متوسطة', 'منخفضة'], axisLabel: { fontSize: 11, color: themeText } },
    yAxis: { type: 'value', minInterval: 1, ...axis },
    series: [{
      type: 'bar', barWidth: 32,
      data: [
        { value: high, itemStyle: { color: '#b03a2e' } },
        { value: med, itemStyle: { color: '#d9a441' } },
        { value: low, itemStyle: { color: '#8a8a8a' } },
      ],
    }],
  });
  const stages = entry.stage_s || {};
  const stageKeys = Object.keys(stages);
  const stageEl = document.getElementById('rrLineStages');
  if (stageKeys.length) {
    init('rrLineStages', {
      tooltip: { trigger: 'axis' },
      grid: { left: 44, right: 16, top: 22, bottom: 48 },
      xAxis: { type: 'category', data: stageKeys, axisLabel: { rotate: 28, fontSize: 10, color: themeText, interval: 0 } },
      yAxis: { type: 'value', name: 'ث', ...axis },
      series: [{
        type: 'line', smooth: true, symbol: 'circle', symbolSize: 8,
        data: stageKeys.map(k => Number(stages[k] || 0)),
        itemStyle: { color: '#2e7d5b' },
        areaStyle: { color: 'rgba(46,125,91,.18)' },
        lineStyle: { width: 2 },
      }],
    });
  } else if (stageEl) {
    stageEl.parentElement.style.display = 'none';
  }
  const agents = entry.core_agents || [];
  const agentEl = document.getElementById('rrBarAgents');
  if (agents.length) {
    init('rrBarAgents', {
      tooltip: { trigger: 'axis' },
      legend: { top: 0, textStyle: { fontSize: 11 } },
      grid: { left: 48, right: 44, top: 28, bottom: 52 },
      xAxis: { type: 'category', data: agents.map(ag => ag.name || ag.model || 'وكيل'), axisLabel: { rotate: 22, fontSize: 10, color: themeText, interval: 0 } },
      yAxis: [
        { type: 'value', name: 'شواهد', ...axis },
        { type: 'value', name: 'حروف', ...axis },
      ],
      series: [
        { name: 'شواهد', type: 'bar', data: agents.map(ag => Number(ag.citations || 0)), itemStyle: { color: '#b4552d', borderRadius: [4, 4, 0, 0] } },
        { name: 'حروف التقرير', type: 'line', yAxisIndex: 1, smooth: true, data: agents.map(ag => Number(ag.report_chars || 0)), itemStyle: { color: '#2e7d5b' } },
      ],
    });
  } else if (agentEl) {
    agentEl.parentElement.style.display = 'none';
  }
  if (ov) ov._rrCharts = charts;
  requestAnimationFrame(() => charts.forEach(ch => { try { ch.resize(); } catch (e) {} }));
}

function showMarkdownReport(md, filename, entry) {
  let ov = document.getElementById('mdReportOverlay');
  if (ov) { _rrDisposeCharts(ov); ov.remove(); }
  ov = document.createElement('div');
  ov.id = 'mdReportOverlay';
  ov.className = 'md-report-overlay';
  ov._rrCharts = [];
  ov.innerHTML = '<div class="md-report-box' + (entry ? ' is-dash' : '') + '">'
    + '<div class="md-report-head"><b>📏 تقرير البحث</b>'
    + '<span style="flex:1"></span>'
    + '<button type="button" class="btn-msg-export" id="mdReportDownload">⬇ تنزيل ‎.md‎</button>'
    + '<button type="button" class="btn-msg-export" id="mdReportClose">إغلاق ✕</button></div>'
    + '<div class="md-report-body" dir="rtl"></div></div>';
  document.body.appendChild(ov);
  const body = ov.querySelector('.md-report-body');
  renderMarkdownInto(body, md);
  const close = () => { _rrDisposeCharts(ov); ov.remove(); };
  ov.querySelector('#mdReportClose').onclick = close;
  ov.addEventListener('click', e => { if (e.target === ov) close(); });
  ov.querySelector('#mdReportDownload').onclick = () => {
    const blob = new Blob(['\ufeff' + md], { type: 'text/markdown;charset=utf-8' });
    const dl = document.createElement('a');
    dl.href = URL.createObjectURL(blob);
    dl.download = filename || 'تقرير-بحث.md';
    dl.click();
    URL.revokeObjectURL(dl.href);
  };
  if (entry) {
    const mount = body.querySelector('#rrDashMount');
    if (mount) {
      renderResearchReportDashboard(mount, entry);
      requestAnimationFrame(() => (ov._rrCharts || []).forEach(ch => { try { ch.resize(); } catch (e) {} }));
    }
  }
}
window.formatExcludedReportMd = formatExcludedReportMd;
window.showMarkdownReport = showMarkdownReport;
window.renderResearchReportDashboard = renderResearchReportDashboard;
window.researchReportLens = researchReportLens;
window.researchReportVerdict = researchReportVerdict;
window.buildRiskRegisterMd = buildRiskRegisterMd;

function researchReportLens(entry) {
  const a = (entry && entry.audit) || {};
  const L = a.research_lens || (entry && entry.research_lens) || {};
  let disc = L.discipline || '';
  if (!disc) {
    const g = String((entry && entry.group) || '');
    if (/محدث|تخريج|حديث/.test(g) || a.takhrij_sufficient) disc = 'hadith';
    else if (/فقه|فتوى/.test(g)) disc = 'fiqh';
  }
  const length = L.length || 'medium';
  const ar = { hadith: 'حديث', fiqh: 'فقه', usul: 'أصول', tafsir: 'تفسير', aqidah: 'عقيدة', history: 'تاريخ', lugha: 'لغة', qawaid: 'قواعد', maqasid: 'مقاصد', shuruh: 'شروح', general: 'عام' };
  const lar = { concise: 'مختصر', medium: 'متوسط', long: 'مطوّل' };
  const hadithish = disc === 'hadith' || !!a.takhrij_sufficient;
  return {
    discipline: disc,
    disciplineAr: L.discipline_ar || ar[disc] || 'عام',
    length,
    lengthAr: L.length_ar || lar[length] || 'متوسط',
    skipMadhhab: L.skip_madhhab_coverage !== false && disc !== 'fiqh',
    skipHadithCore: !!L.skip_hadith_core || !hadithish,
    skipImam: !!L.skip_imam_primary || disc !== 'fiqh',
    skipIjma: !!L.skip_ijma || hadithish || disc === 'lugha' || disc === 'history',
    charts: !!L.report_charts || length === 'long',
    riskMemo: !!L.report_risk_memo && length === 'long',
    plan: (!!L.report_plan || length === 'long'),
    packages: !!L.report_packages && length === 'long',
    hadithish,
    hadithCoreMaxRing: Number(L.hadith_core_max_ring != null ? L.hadith_core_max_ring : (length === 'concise' ? 3 : length === 'medium' ? 4 : 7))
  };
}

function researchReportVerdict(a, failed) {
  a = a || {};
  failed = failed || [];
  const checked = Number(a.checked || 0);
  const verifiedOnly = Number(a.verified || 0);
  const ratio = checked ? Math.round(100 * (verifiedOnly + Number(a.relocated || 0)) / checked) : null;
  const stampCollapsed = !!a.collapsed || (checked >= 8 && verifiedOnly * 10 < checked);
  const lens = researchReportLens({ audit: a });
  const sahihaynGap = lens.hadithish && (a.hadith_core_gaps || []).some(g => Number(g.ring) === 1);
  const sahihaynMissed = (lens.hadithish || !lens.skipHadithCore) && (a.takhrij_sahihayn_missed || []).length > 0;
  const weak = 'ضعيف — يعاد توليده ولا يعتمد مرجعًا';
  const ok = 'مقبول بتنبيه — يعتمد مسودة وتحرر مواضعه المنبهة';
  if (lens.hadithish) {
    if (sahihaynMissed) return { verdict: weak, stampCollapsed, ratio };
    if (a.takhrij_sufficient) return { verdict: 'قوي', stampCollapsed, ratio };
    const laterTier = a.takhrij_tier && a.takhrij_tier !== 'الصحيحان';
    if (sahihaynGap && !laterTier) return { verdict: weak, stampCollapsed, ratio };
    if (failed.length >= 3) return { verdict: weak, stampCollapsed, ratio };
    if (failed.length === 2) return { verdict: ok, stampCollapsed, ratio };
    return { verdict: 'قوي', stampCollapsed, ratio };
  }
  if (lens.discipline === 'fiqh') {
    const madhhabHard = (a.madhhab_coverage_gaps || []).some(g => g.single_book);
    if (failed.length >= 3) return { verdict: weak, stampCollapsed, ratio };
    if (madhhabHard || (a.takhrij_sahihayn_missed || []).length) return { verdict: ok, stampCollapsed, ratio };
  }
  if (failed.length >= 3) return { verdict: weak, stampCollapsed, ratio };
  if (failed.length === 2 || ((a.ijma_unattributed || 0) > 0 && !lens.skipIjma)) return { verdict: ok, stampCollapsed, ratio };
  if (ratio !== null && ratio < 50 && !stampCollapsed) return { verdict: weak, stampCollapsed, ratio };
  if (ratio !== null && ratio < 65 && !stampCollapsed) return { verdict: ok, stampCollapsed, ratio };
  return { verdict: 'قوي', stampCollapsed, ratio };
}

async function downloadChatResearchReport(idx) {
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  const msg = session && session.messages ? session.messages[idx] : null;
  const sid = String(activeSessionId || '');
  let entry = null;
  try {
    const res = await fetch('/api/research-metrics');
    if (res.ok) {
      const data = await res.json();
      const items = data.items || [];
      const mine = items.filter(it => String(it.chat_id || '') === sid);
      entry = mine.length ? mine[mine.length - 1] : null;
      if (!entry && sid) {
        const q = String((session && session.messages || []).slice().reverse().find(m => m.role === 'user')?.content || '').slice(0, 40);
        const byQ = q ? items.filter(it => String(it.question || '').indexOf(q) >= 0) : [];
        if (byQ.length) entry = byQ[byQ.length - 1];
      }
    }
  } catch (e) { }
  if (!entry && sid) {
    try {
      const pres = await fetch('/api/research-package/' + encodeURIComponent(sid));
      if (pres.ok) {
        const pkg = await pres.json();
        if (pkg && pkg.found !== false && (pkg.risk_events || pkg.dossiers || pkg.risk_memo)) {
          const dossiers = pkg.dossiers || [];
          entry = {
            ts: pkg.ts, chat_id: sid, question: pkg.question, group: pkg.group,
            manager_model: pkg.manager_model, risk_officer: pkg.risk_officer,
            risk_verdict: pkg.risk_verdict, risk_events: pkg.risk_events || [],
            risk_memo: pkg.risk_memo, research_plan: pkg.research_plan,
            plan_review: pkg.plan_review, audit: pkg.audit || {},
            excluded_items: pkg.excluded_items || [],
            agents_total: dossiers.length,
            agents_failed: dossiers.filter(d => d.failed).map(d => d.name || ''),
            agents_disabled: [],
            core_agents: dossiers.map(d => ({
              name: d.name, model: d.model, citations: d.citations || 0,
              report_chars: (d.report || '').length, failed: !!d.failed
            })),
            answer_chars: pkg.answer_chars, witnesses: pkg.witnesses, duration_s: pkg.duration_s
          };
        }
      }
    } catch (e) { }
  }
  const cell = s => String(s ?? '—').replace(/\s+/g, ' ').replace(/\|/g, '¦').slice(0, 160);
  const L = [];
  L.push('# تقرير بحث — المغني');
  L.push('');
  if (entry) {
    const a = entry.audit || {};
    const failed = entry.agents_failed || [];
    const disabled = entry.agents_disabled || [];
    const lens = researchReportLens(entry);
    const { verdict, stampCollapsed, ratio } = researchReportVerdict(a, failed);
    L.push('| البند | القيمة |', '|---|---|');
    L.push(`| البحث | ${cell(entry.question)} |`);
    L.push(`| الفن / الطول | ${lens.disciplineAr} · ${lens.lengthAr} |`);
    L.push(`| المجموعة | ${cell(entry.group)} |`);
    L.push(`| المدة | ${entry.duration_s ? Math.round(entry.duration_s / 60 * 10) / 10 + ' دقيقة' : '—'} |`);
    L.push(`| الحجم | ${entry.answer_chars ?? '—'} حرفًا · ${entry.witnesses ?? '—'} شاهدًا |`);
    L.push('');
    L.push('> **الحكم:** ' + verdict);
    L.push('');
    const ident = a.hadith_identity || {};
    if (ident.work || ident.famous) {
      const num = ident.number ? `، حديث رقم (${ident.number})` : '';
      const loc = (ident.part && ident.page) ? ` (${ident.part}-${ident.page})` : (ident.page ? ` ص (${ident.page})` : '');
      L.push('## تعريف الحديث', '');
      L.push(`أخرجه **${cell(ident.famous || ident.work)}**${num}${loc}` + (ident.tier ? ` — طبقة: ${cell(ident.tier)}` : '') + '.');
      L.push('');
    }
    if (stampCollapsed) {
      L.push('> انخفاض الثبوت الآلي من انهيار ربط الحواشي، لا من غياب الأصل؛ لا يُجعل حكمًا بضعف المادة.');
      L.push('');
    }
    L.push('## الفريق');
    L.push('');
    L.push('| المؤشر | العدد |', '|---|---|');
    L.push(`| المرسلون | ${entry.agents_total ?? '—'} |`);
    if (failed.length) L.push(`| الساقطون | ${failed.length} (${cell(failed.join('، '))}) |`);
    if (disabled.length) L.push(`| معطّلون بقرارك | ${disabled.length} (${cell(disabled.join('، '))}) |`);
    L.push('');
    const stampRows = [];
    if (!lens.hadithish || lens.length !== 'concise') {
      stampRows.push(`| نقول مفحوصة | ${a.checked ?? '—'} · ثابتة ${a.verified ?? '—'} · غير ثابتة ${a.unverified ?? '—'} |`);
      if (ratio !== null && !stampCollapsed) stampRows.push(`| نسبة الثبوت | ${ratio}٪ |`);
    }
    if (!lens.skipIjma && ((a.ijma_flags || 0) || (a.ijma_unattributed || 0))) {
      stampRows.push(`| دعاوى إجماع بلا نسبة | ${a.ijma_flags ?? 0} / ${a.ijma_unattributed ?? 0} |`);
    }
    if (lens.packages && a.packages_present) {
      stampRows.push(`| حزم الأدوات | ${(a.packages_count ?? 0)} |`);
    }
    if (stampRows.length) {
      L.push('## التوثيق', '', '| المؤشر | القيمة |', '|---|---|');
      stampRows.forEach(r => L.push(r));
      L.push('');
    }
    const madhhabGaps = lens.skipMadhhab ? [] : (a.madhhab_coverage_gaps || []);
    if (madhhabGaps.length) {
      L.push('### قصور استغراق المذاهب', '', '| المذهب | كتب | طبقات | المفقود |', '|---|---|---|---|');
      madhhabGaps.forEach(g => L.push(`| ${cell(g.madhhab)} | ${g.books} | ${g.layers} | ${cell((g.missing_layers || []).join('، '))} |`));
      L.push('');
    }
    const coreGaps = lens.skipHadithCore ? [] : (a.hadith_core_gaps || []).filter(g => Number(g.ring || 99) <= lens.hadithCoreMaxRing);
    if (coreGaps.length) {
      L.push('### فجوات أصول الحديث', '', '| العمل | الحلقة |', '|---|---|');
      coreGaps.forEach(g => L.push(`| ${cell(g.work)} | ${g.ring === 1 ? 'الصحيحان' : g.ring === 2 ? 'الكتب الستة' : g.ring === 3 ? 'ابن خزيمة وابن حبان والحاكم' : g.ring === 4 ? 'السنن والمسانيد' : g.ring === 5 ? 'المعاجم' : g.ring === 6 ? 'المصنفات والآثار' : 'الأذكار والمختصات'} |`));
      L.push('');
    }
    if ((a.takhrij_sahihayn_missed || []).length && (lens.hadithish || !lens.skipHadithCore)) {
      L.push('### تخريج ناقص: الحديث في الصحيحين ولم يُعزَ إليهما', '', '| الكتاب | الموضع |', '|---|---|');
      a.takhrij_sahihayn_missed.slice(0, 8).forEach(x => L.push(`| ${cell(x.book)} | ${cell((x.part || '') + '-' + (x.page || ''))} |`));
      L.push('');
    }
    const imamGaps = lens.skipImam ? [] : (a.imam_primary_gaps || []);
    if (imamGaps.length) {
      L.push('### أقوال أئمة بواسطة', '', '| الإمام | مصادره الأولى |', '|---|---|');
      imamGaps.forEach(g => L.push(`| ${cell(g.imam)} | ${cell((g.sources || []).join('، '))} |`));
      L.push('');
    }
    if ((a.takhrij_locator_fixed || []).length && lens.hadithish) {
      L.push(`### ضبط تخريج آلي (${a.takhrij_locator_fixed.length})`);
      L.push('');
    }
    if ((entry.audit_failures || []).length) {
      L.push('### مواضع للمراجعة', '', '| النقل | السبب |', '|---|---|');
      entry.audit_failures.slice(0, 8).forEach(f => L.push(`| «${cell((f.quote || '').slice(0, 70))}» | ${cell(f.reason)} |`));
      L.push('');
    }
    formatExcludedReportMd(entry.excluded_items).forEach(line => L.push(line));
    if (lens.charts) {
      L.push('', '## الرسوم', '', '<div id="rrDashMount"></div>', '');
    }
    L.push(buildRiskRegisterMd(entry.risk_events || [], {
      verdict: entry.risk_verdict, officer: entry.risk_officer, dropLow: true, openOnly: true
    }));
    if (lens.riskMemo && entry.risk_memo && lens.length === 'long') {
      L.push('', '## مذكرة المخاطر', '', entry.risk_memo);
    }
    if (lens.plan && entry.research_plan) {
      L.push('', '## خطة البحث', '', entry.research_plan);
    }
    if (lens.plan && entry.plan_review) {
      L.push('', '## مراجعة المسودة', '', entry.plan_review);
    }
  } else {
    L.push('لا سجل قياس محفوظ لهذه الإجابة: إما أنها أُنجزت قبل نظام التقرير المنفصل، أو أنها ليست بحث وكلاء موثقًا.');
    if (msg) {
      L.push('');
      L.push('| البند | القيمة |', '|---|---|');
      L.push(`| النموذج | ${cell(msg.model)} |`);
      L.push(`| المجموعة | ${cell(msg.agent_group)} |`);
      L.push(`| زمن الإجابة | ${msg.duration_ms ? Math.round(msg.duration_ms / 1000) + ' ثانية' : '—'} |`);
      const _repCost = _formatResearchCostPill(_computeMessageCostInfo(msg));
      if (_repCost) L.push(`| كلفة البحث | ${_repCost.text} |`);
      const _repWords = _computeMessageWordCounts(msg);
      if (_repWords.total > 0) L.push(`| عدد الكلمات | ${_repWords.total} (المتن: ${_repWords.prose}) |`);
      L.push(`| الشواهد | ${(msg.witnesses || []).length} |`);
    }
  }
  L.push('');
  L.push('---');
  L.push('> تنبيه: التقرير بوصلة تنبيه من مؤشرات آلية، لا بديل عن قراءة متن البحث.');
  showMarkdownReport(L.join('\n'), 'تقرير-بحث-' + (activeSessionId || 'chat') + '.md', entry);
}

// وكلاء MCP الجامعون داخل حمولة الفريق: لا يدخلون bundles (ليسوا
// وكلاء بحث محليين ولا يصلحون وكيلًا نشطًا)، لكنهم يُحملون في
// agents بنوعهم ورابطهم وفروعهم المختارة ونموذجهم المحدد عند
// إضافتهم، فيجمعون عبر خوادمهم ويعيدون تقاريرهم لمدير المشروع.
function mcpAgentsForPayload(chosenGroups) {
  const out = [];
  (chosenGroups || []).forEach(grp => {
    (grp.agents || []).forEach(agent => {
      if (!agent || String(agent.kind || '').toLowerCase() !== 'mcp'
          || !agent.url || agent.enabled === false) return;
      out.push({
        id: agent.id,
        name: agent.name,
        desc: agent.desc || '',
        system_prompt: agent.systemPrompt || agent.desc || '',
        systemPrompt: agent.systemPrompt || agent.desc || '',
        model: agent.model || '',
        thinking: agent.thinking || 'medium',
        books: [],
        booksScope: [],
        death_max: null,
        is_director: false,
        role: '',
        kind: 'mcp',
        url: agent.url,
        tools: toolsChosenInMcp(agent).map(t => t.name).filter(Boolean),
        search_mode: 'hybrid',
        use_hybrid: true,
        context_tokens: agent.context_tokens || agent.contextTokens || 1048576,
        extract_count: 80,
        pool_size: 250,
        top_k: 40,
        temp: 0.2,
        scope_summary: 'خادم MCP'
      });
    });
  });
  return out;
}

function buildChatAgentGroupPayload() {
  const useAgentGroup = document.getElementById('chatUseAgentGroupCheckbox')?.checked;
  if (!useAgentGroup) return null;
  const groups = readChatAgentGroups();
  const chosen = groups.filter(g => readSelectedChatGroupIds(groups).includes(g.id));
  const bundles = [];
  chosen.forEach(grp => {
    agentsChosenInGroup(grp).forEach(agent => bundles.push({ group: grp, agent }));
  });
  if (!bundles.length) return null;
  const activeAgent = bundles[0].agent;
  const isMulti = bundles.length > 1;
  const names = bundles.map(b => b.agent.name).join(' + ');
  const booksSet = new Set();
  bundles.forEach(({ agent }) => {
    const bList = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
    bList.forEach(b => { if (b && String(b).trim()) booksSet.add(String(b).trim()); });
  });
  const agentBooks = Array.from(booksSet);
  const groupName = chosen.length === 1 ? chosen[0].name : chosen.map(g => g.name).join(' + ');
  const unifiedSystemPrompt = isMulti
    ? bundles.map(b => `### اختصاص وتوجيه الوكيل «${b.agent.name}» من مجموعة «${b.group.name}»:\n${b.agent.systemPrompt || b.agent.desc || ''}`).join('\n\n')
    : (activeAgent.systemPrompt || '');
  return {
    activeAgent,
    payload: {
      id: chosen.map(g => g.id).join(','),
      name: groupName,
      desc: chosen.map(g => g.desc || '').filter(Boolean).join(' \n'),
      dispatch_engine: (chosen[0] && chosen[0].dispatch_engine) || null,
      mcp_contract: (chosen[0] && chosen[0].mcp_contract) || null,
      death_max: chosen[0] && chosen[0].death_max != null ? Number(chosen[0].death_max)
        : (activeAgent.death_max != null ? Number(activeAgent.death_max) : null),
      research_profile: (chosen[0] && chosen[0].research_profile) || null,
      active_agent: {
        id: activeAgent.id,
        name: isMulti ? `فريق الوكلاء المختارين (${bundles.length}): ${names}` : activeAgent.name,
        desc: isMulti ? bundles.map(b => `[${b.group.name} / ${b.agent.name}]: ${b.agent.desc || ''}`).join(' | ') : (activeAgent.desc || ''),
        model: activeAgent.model || 'google/gemini-2.5-flash',
        thinking: activeAgent.thinking || 'medium',
        system_prompt: unifiedSystemPrompt,
        books: agentBooks,
        death_max: activeAgent.death_max != null ? Number(activeAgent.death_max) : null,
        pool_size: parseInt(activeAgent.poolSize) || 250,
        top_k: parseInt(activeAgent.topK || activeAgent.top_k || activeAgent.topRerank) || 40,
        temp: activeAgent.temp !== undefined ? activeAgent.temp : 0.2
      },
      disabled_agents: chosen.flatMap(grp => {
        const chosenIds = new Set(agentsChosenInGroup(grp).map(a => a.id));
        return (grp.agents || [])
          .filter(a => a && a.kind !== 'mcp' && !chosenIds.has(a.id))
          .map(a => ({ name: a.name, desc: a.desc || '' }));
      }),
      agents: bundles.map(({ group, agent }) => {
        const booksList = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.scopeBooks || agent.books || []);
        return {
          id: agent.id,
          name: agent.name,
          desc: chosen.length > 1 ? `[${group.name}] ${agent.desc || ''}` : (agent.desc || ''),
          system_prompt: agent.systemPrompt || agent.system_prompt || '',
          systemPrompt: agent.systemPrompt || agent.system_prompt || '',
          model: agent.model || 'google/gemini-2.5-flash',
          thinking: agent.thinking || 'medium',
          books: booksList,
          booksScope: booksList,
          death_max: agent.death_max != null ? Number(agent.death_max) : null,
          is_director: !!(agent.is_director || agent.role === 'director' || agent.kind === 'director'),
          role: agent.role || '',
          kind: agent.kind || '',
          url: agent.url || '',
          use_mcp: !!agent.use_mcp,
          mcp_tools: Array.isArray(agent.mcp_tools) ? agent.mcp_tools.slice() : [],
          max_rounds: agent.max_rounds ? parseInt(agent.max_rounds, 10) : null,
          tools: (agent.tools || []).map(t => (t && typeof t === 'object') ? t.name : t).filter(Boolean),
          search_mode: agent.search_mode || ((agent.use_hybrid === false) ? 'semantic' : 'hybrid'),
          use_hybrid: agent.use_hybrid !== false,
          context_tokens: agent.context_tokens || agent.contextTokens || 1048576,
          extract_count: agent.extract_count || agent.topK || agent.top_k || 80,
          pool_size: parseInt(agent.poolSize) || 250,
          top_k: parseInt(agent.topK || agent.top_k || agent.topRerank) || 40,
          temp: agent.temp !== undefined ? agent.temp : 0.2,
          scope_summary: booksList.length > 0 ? `${booksList.length} كتاب محدد` : 'شامل المخزن التراثي'
        };
      }).concat(mcpAgentsForPayload(chosen))
    }
  };
}

function readChatMcps() {
  try {
    const raw = localStorage.getItem(ownerStorageKey('almojtahed_chat_mcps'));
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list.filter(item => item && item.id && item.url) : [];
  } catch (e) {
    return [];
  }
}

function writeChatMcps(list) {
  localStorage.setItem(ownerStorageKey('almojtahed_chat_mcps'), JSON.stringify(list || []));
  renderChatMcpList();
  populateChatAgentGroupsDropdown();
}

function readSelectedChatMcpIds() {
  const valid = new Set(readChatMcps().map(item => item.id));
  try {
    const raw = localStorage.getItem('almojtahed_chat_selected_mcp_ids');
    const ids = raw ? JSON.parse(raw) : [];
    return Array.isArray(ids) ? ids.filter(id => valid.has(id)) : [];
  } catch (e) {
    return [];
  }
}

function writeSelectedChatMcpIds(ids) {
  const valid = new Set(readChatMcps().map(item => item.id));
  ids = (Array.isArray(ids) ? ids : []).filter(id => valid.has(id));
  localStorage.setItem('almojtahed_chat_selected_mcp_ids', JSON.stringify(ids));
  return ids;
}

function toolsChosenInMcp(mcp) {
  const tools = Array.isArray(mcp?.tools) ? mcp.tools : [];
  const raw = localStorage.getItem('almojtahed_chat_selected_mcp_tools_' + mcp.id);
  if (raw === null) return tools.slice();
  let names = [];
  try { names = JSON.parse(raw); } catch (e) { return tools.slice(); }
  if (!Array.isArray(names)) return tools.slice();
  return tools.filter(tool => names.includes(tool.name));
}

function updateChatSourceLabels() {
  const groups = readChatAgentGroups();
  const ids = readSelectedChatGroupIds(groups);
  const label = document.getElementById('chatGroupBtnLabel');
  if (label) {
    if (!groups.length) label.textContent = 'لا توجد مجموعات';
    else if (!ids.length) label.textContent = 'لم تُحدد أي مجموعة';
    else if (ids.length === 1) label.textContent = groups.find(group => group.id === ids[0])?.name || 'مجموعة';
    else label.textContent = `${ids.length} مجموعات`;
  }
  const badge = document.getElementById('chatGroupCountBadge');
  if (badge) badge.textContent = ids.length
    ? `تم تحديد مجموعة واحدة من أصل ${groups.length} (اختيار واحد فقط)`
    : 'لم تُحدد أي مجموعة';
}

function renderChatMcpList() {
  const box = document.getElementById('chatMcpList');
  if (!box) return;
  const list = readChatMcps();
  box.innerHTML = list.map(mcp => `
    <div class="chat-mcp-row">
      <span class="chat-mcp-row-name" title="${escapeHtml(mcp.url)}">${escapeHtml(mcp.name)} · ${(mcp.tools || []).length} فرع</span>
      <span class="chat-mcp-row-actions">
        <button type="button" data-mcp-refresh="${escapeHtml(mcp.id)}">تحديث</button>
        <button type="button" data-mcp-delete="${escapeHtml(mcp.id)}">حذف</button>
      </span>
    </div>`).join('');
}

async function addChatMcp(event) {
  event.preventDefault();
  const nameInput = document.getElementById('chatMcpNameInput');
  const urlInput = document.getElementById('chatMcpUrlInput');
  const button = document.getElementById('chatMcpAddBtn');
  const name = (nameInput?.value || '').trim();
  const url = (urlInput?.value || '').trim();
  if (!name || !url) {
    if (typeof showToast === 'function') showToast('اكتب اسم الخادم ورابطه', 2200);
    return;
  }
  // فصل المسارين: خادم المغني الداخلي لا يُضاف كخادم MCP خارجي؛ أدواته
  // الداخلية تُدار من الخادم نفسه ولا تُعطى للنماذج أو الوكلاء.
  try {
    const parsedMcpUrl = new URL(url);
    const isLocalHost = ['127.0.0.1', 'localhost', '::1'].includes(parsedMcpUrl.hostname);
    if (isLocalHost && parsedMcpUrl.pathname.replace(/\/$/, '') === '/mcp'
        && (parsedMcpUrl.port === window.location.port || parsedMcpUrl.port === '8085')) {
      if (typeof showToast === 'function') showToast('خادم المغني الداخلي لا يُضاف هنا: أدواته الداخلية يديرها الخادم نفسه، وهذه القائمة للخوادم الخارجية فقط', 4000);
      return;
    }
  } catch (e) { /* رابط غير صالح: سيتولاه فحص الخادم */ }
  if (button) button.disabled = true;
  try {
    const response = await fetch('/api/mcp/inspect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });
    const data = await response.json();
    if (!response.ok || data.status === 'error') {
      if (typeof showToast === 'function') showToast(data.error || 'تعذر قراءة الخادم', 3500);
      return;
    }
    const list = readChatMcps().filter(item => item.url !== url);
    list.push({ id: 'mcp_' + Date.now(), name, url, tools: data.tools || [] });
    writeChatMcps(list);
    if (nameInput) nameInput.value = '';
    if (urlInput) urlInput.value = '';
    if (typeof showToast === 'function') showToast(`أضيف «${name}» وفيه ${(data.tools || []).length} فرع`, 2500);
  } catch (e) {
    if (typeof showToast === 'function') showToast('تعذر الاتصال بالخادم', 2500);
  } finally {
    if (button) button.disabled = false;
  }
}

async function refreshChatMcp(id) {
  const list = readChatMcps();
  const mcp = list.find(item => item.id === id);
  if (!mcp) return;
  try {
    const response = await fetch('/api/mcp/inspect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url: mcp.url })
    });
    const data = await response.json();
    if (data.status === 'error') {
      if (typeof showToast === 'function') showToast(data.error || 'تعذر التحديث', 3000);
      return;
    }
    mcp.tools = data.tools || [];
    writeChatMcps(list);
  } catch (e) {
    if (typeof showToast === 'function') showToast('تعذر تحديث الفروع', 2500);
  }
}

function deleteChatMcp(id) {
  const list = readChatMcps().filter(item => item.id !== id);
  localStorage.setItem(ownerStorageKey('almojtahed_chat_mcps'), JSON.stringify(list));
  writeSelectedChatMcpIds(readSelectedChatMcpIds().filter(item => item !== id));
  renderChatMcpList();
  populateChatAgentGroupsDropdown();
}

function toggleSingleChatMcp(mcpId, isChecked) {
  let ids = readSelectedChatMcpIds();
  if (isChecked) {
    if (!ids.includes(mcpId)) ids.push(mcpId);
  } else {
    ids = ids.filter(id => id !== mcpId);
  }
  writeSelectedChatMcpIds(ids);
  if (ids.length) {
    const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
    const container = document.getElementById('chatAgentGroupPicker');
    if (checkbox) checkbox.checked = true;
    if (container) container.classList.add('active');
    localStorage.setItem('almojtahed_chat_use_agent_group', 'true');
  }
  document.querySelectorAll('#chatGroupChecklistItems input[data-mcp-id]').forEach(box => {
    const on = ids.includes(box.getAttribute('data-mcp-id'));
    box.checked = on;
    box.closest('.chat-checklist-item')?.classList.toggle('is-selected', on);
  });
  updateChatSourceLabels();
  populateSubAgentsDropdown();
}

function setMcpForAgents(checked) {
  // الاستقلال التام: لا أدوات MCP بأيدي الوكلاء؛ الخيار ملغى ويبقى مطفأً.
  localStorage.setItem('almojtahed_mcp_for_agents', '0');
  const box = document.getElementById('chatMcpForAgentsCheckbox');
  if (box) box.checked = false;
  if (checked && typeof showToast === 'function') {
    showToast('هذا الخيار ملغى: الأدوات بيد «مدير الأدوات» في المجموعة وحده، وبأدوات المغني الداخلية فقط', 3500);
  }
}
window.setMcpForAgents = setMcpForAgents;

function syncMcpForAgentsCheckbox() {
  const box = document.getElementById('chatMcpForAgentsCheckbox');
  if (box) box.checked = false;
}
window.syncMcpForAgentsCheckbox = syncMcpForAgentsCheckbox;

// خيارات البحث في قائمة وكلاء المجموعة: مراسي البحث والبحث الدلالي،
// وطباعة منسقة مع الحواشي، ورسم خطة البحث وفهارسها، ومدير الأدوات،
// بالإضافة إلى: بحث في الشبكة (Tavily)، المصادر إلى عام (سقف الوفاة)، ومستوى البحث (مختصر/متوسط/موسع).
const CHAT_RESEARCH_OPTION_KEYS = {
  anchors: 'almojtahed_chat_research_anchors',
  print: 'almojtahed_chat_print_format',
  plan: 'almojtahed_chat_plan_indexes',
  tools: 'almojtahed_chat_tools_manager',
  harsh_referee: 'almojtahed_chat_harsh_referee',
  web_search: 'almojtahed_chat_web_search_opt',
  death_max_on: 'almojtahed_chat_death_max_on',
};
const CHAT_RESEARCH_OPTION_DEFAULTS = {
  anchors: true,
  print: true,
  plan: true,
  tools: true,
  harsh_referee: false,
  web_search: false,
  death_max_on: false,
};
const CHAT_RESEARCH_OPTION_BOXES = {
  anchors: 'chatAnchorsCheckbox',
  print: 'chatPrintFormatCheckbox',
  plan: 'chatPlanIndexesCheckbox',
  tools: 'chatToolsManagerCheckbox',
  harsh_referee: 'chatHarshRefereeCheckbox',
  web_search: 'chatWebSearchOptCheckbox',
  death_max_on: 'chatDeathMaxOptCheckbox',
};
const CHAT_DEATH_MAX_YEAR_KEY = 'almojtahed_chat_death_max_year';
const CHAT_RESEARCH_DEPTH_KEY = 'almojtahed_chat_research_depth';

function chatResearchOption(name) {
  const key = CHAT_RESEARCH_OPTION_KEYS[name];
  const defVal = Object.prototype.hasOwnProperty.call(CHAT_RESEARCH_OPTION_DEFAULTS, name)
    ? CHAT_RESEARCH_OPTION_DEFAULTS[name] : true;
  if (!key) return defVal;
  const raw = localStorage.getItem(key);
  return raw === null ? defVal : raw === '1';
}

function setChatResearchOption(name, checked) {
  const key = CHAT_RESEARCH_OPTION_KEYS[name];
  if (!key) return;
  localStorage.setItem(key, checked ? '1' : '0');
  if (name === 'death_max_on' && checked) {
    const inp = document.getElementById('chatDeathMaxYearInput');
    if (inp && !String(inp.value || '').trim()) {
      setTimeout(() => { try { inp.focus(); } catch (e) {} }, 0);
    }
  }
  syncChatResearchOptions();
}
window.setChatResearchOption = setChatResearchOption;

function setChatChecklistDeathMaxYear(val) {
  const clean = String(val || '').replace(/[^\d]/g, '').slice(0, 4);
  localStorage.setItem(CHAT_DEATH_MAX_YEAR_KEY, clean);
  if (clean) {
    const yr = parseInt(clean, 10);
    if (Number.isFinite(yr) && yr > 0) {
      localStorage.setItem(CHAT_RESEARCH_OPTION_KEYS.death_max_on, '1');
      const box = document.getElementById(CHAT_RESEARCH_OPTION_BOXES.death_max_on);
      if (box) box.checked = true;
    }
  }
}
window.setChatChecklistDeathMaxYear = setChatChecklistDeathMaxYear;

function chatChecklistDeathMax() {
  if (!chatResearchOption('death_max_on')) return null;
  const raw = localStorage.getItem(CHAT_DEATH_MAX_YEAR_KEY) || '';
  const yr = parseInt(raw, 10);
  return (Number.isFinite(yr) && yr > 0 && yr <= 1500) ? yr : null;
}
window.chatChecklistDeathMax = chatChecklistDeathMax;

function chatResearchDepth() {
  const raw = String(localStorage.getItem(CHAT_RESEARCH_DEPTH_KEY) || 'medium').trim().toLowerCase();
  if (raw === 'brief' || raw === 'medium' || raw === 'detailed') return raw;
  return 'medium';
}
window.chatResearchDepth = chatResearchDepth;

function setChatResearchDepth(depth) {
  const d = (depth === 'brief' || depth === 'detailed') ? depth : 'medium';
  localStorage.setItem(CHAT_RESEARCH_DEPTH_KEY, d);
  syncChatResearchOptions();
}
window.setChatResearchDepth = setChatResearchDepth;

function syncChatResearchOptions() {
  Object.keys(CHAT_RESEARCH_OPTION_BOXES).forEach((name) => {
    const box = document.getElementById(CHAT_RESEARCH_OPTION_BOXES[name]);
    if (box) box.checked = chatResearchOption(name);
  });
  const yrInp = document.getElementById('chatDeathMaxYearInput');
  if (yrInp) {
    const savedYr = localStorage.getItem(CHAT_DEATH_MAX_YEAR_KEY) || '';
    if (yrInp.value !== savedYr && document.activeElement !== yrInp) {
      yrInp.value = savedYr;
    }
  }
  const curDepth = chatResearchDepth();
  document.querySelectorAll('#chatResearchDepthGroup .chat-depth-pill').forEach((btn) => {
    btn.classList.toggle('is-active', btn.getAttribute('data-depth') === curDepth);
  });
}
window.syncChatResearchOptions = syncChatResearchOptions;

// عقد «الشاملة وحدها»: الشاملة وحدها مع تعطيل خيارات البحث الأربعة
// (المراسي والطباعة والخطة ومدير الأدوات) = MCP خام مباشر — السؤال كما
// هو إلى النموذج المحدد وهو يقود أدوات المغني بنفسه، بلا وكلاء ولا
// استرجاع مسبق. مرآة واجهة لقرار الخادم حتى يظهر المسار ويُرسل نظيفًا.
function isSoloShamelaMcpRawRequest(groupPayload, mcpServers) {
  if (chatResearchOption('anchors') || chatResearchOption('print')
      || chatResearchOption('plan') || chatResearchOption('tools')) return false;
  const isShamelaName = (name) => /شامل|shamela/i.test(String(name || ''));
  const servers = Array.isArray(mcpServers) ? mcpServers : [];
  if (!groupPayload) {
    return servers.length > 0 && servers.some(s => isShamelaName(s.name));
  }
  const collectors = (groupPayload.agents || []).filter(a => a
    && !(a.is_director || a.role === 'director' || a.kind === 'director')
    && !['advisor', 'consultant', 'tavily', 'web_advisor', 'planner',
         'research_planner', 'plan_reviewer', 'tools_manager',
         'tool_manager', 'mcp_manager'].includes(String(a.kind || a.role || '').toLowerCase())
    && !String(a.name || '').includes('مستشار'));
  if (collectors.length !== 1) return false;
  const solo = collectors[0];
  return String(solo.kind || '').toLowerCase() === 'mcp'
    || isShamelaName(solo.name) || isShamelaName(groupPayload.name)
    || servers.some(s => isShamelaName(s.name));
}
window.isSoloShamelaMcpRawRequest = isSoloShamelaMcpRawRequest;

function toggleChatMcpTool(el) {
  const mcpId = el.getAttribute('data-mcp-id');
  const toolName = el.getAttribute('data-tool-name');
  const mcp = readChatMcps().find(item => item.id === mcpId);
  if (!mcp) return;
  let names = toolsChosenInMcp(mcp).map(tool => tool.name);
  if (el.checked) {
    if (!names.includes(toolName)) names.push(toolName);
  } else {
    names = names.filter(name => name !== toolName);
  }
  localStorage.setItem('almojtahed_chat_selected_mcp_tools_' + mcpId, JSON.stringify(names));
  el.closest('.chat-checklist-item')?.classList.toggle('is-selected', el.checked);
  updateCombinedSubAgentsUI();
}

function isInternalMcpUrl(url) {
  try {
    const u = new URL(url);
    return ['127.0.0.1', 'localhost', '::1'].includes(u.hostname)
      && u.pathname.replace(/\/$/, '') === '/mcp';
  } catch (e) { return false; }
}

// أنماط MCP في المحادثات: حين تكون كل الوكلاء المختارين خوادم MCP،
// يقود كل خادمٍ نموذجُه المحدد عند إضافته (تفكيره وسياقه) بأدواته
// المختارة — لا خط فريق. مجردًا بلا توجيه ما لم تُفعّل الأدوات الأربعة.
function buildMcpDirectEntries() {
  const useSources = document.getElementById('chatUseAgentGroupCheckbox')?.checked;
  if (!useSources) return { entries: [], hasOthers: false, groupNames: [] };
  const groups = readChatAgentGroups();
  const selected = new Set(readSelectedChatGroupIds(groups));
  const entries = [];
  const groupNames = [];
  let hasOthers = false;
  groups.filter(g => selected.has(g.id)).forEach(grp => {
    // وكلاء MCP لا يمرّون بـagentsChosenInGroup — تستبعدهم عمدًا لأنهم
    // ليسوا وكلاء فريق؛ مشاركتهم بعضويتهم في المجموعة المحددة وتمكينهم،
    // وفروعهم المختارة من toolsChosenInMcp (كـbuildChatMcpPayload).
    let addedForGroup = false;
    (grp.agents || []).forEach(agent => {
      if (String(agent.kind || '').toLowerCase() === 'mcp' && agent.url && agent.enabled !== false) {
        entries.push({
          name: agent.name,
          group_name: grp.name || '',
          url: agent.url,
          internal: isInternalMcpUrl(agent.url),
          model: agent.model || '',
          thinking: agent.thinking || 'medium',
          context: agent.context_tokens || agent.contextTokens || 1048576,
          tools: toolsChosenInMcp(agent).map(t => t.name).filter(Boolean)
        });
        addedForGroup = true;
      }
    });
    if (addedForGroup && grp.name && !groupNames.includes(grp.name)) {
      groupNames.push(grp.name);
    }
    agentsChosenInGroup(grp).forEach(agent => {
      if (agent.enabled !== false && agent.active !== false) hasOthers = true;
    });
  });
  return { entries, hasOthers, groupNames };
}

function buildChatMcpPayload() {
  const useSources = document.getElementById('chatUseAgentGroupCheckbox')?.checked;
  if (!useSources) return [];
  const groups = readChatAgentGroups();
  const selected = new Set(readSelectedChatGroupIds(groups));
  const servers = [];
  groups.filter(group => selected.has(group.id)).forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp' && agent.enabled !== false && agent.url).forEach(agent => {
      const tools = toolsChosenInMcp(agent).map(tool => tool.name);
      if (tools.length) servers.push({ name: agent.name, url: agent.url, tools });
    });
  });
  return servers;
}

// تعبئة قائمة مجموعات الوكلاء في الشات، مع اختيار أكثر من مجموعة
function populateChatAgentGroupsDropdown() {
  const select = document.getElementById('chatAgentGroupSelect');
  const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
  const container = document.getElementById('chatAgentGroupPicker');
  const items = document.getElementById('chatGroupChecklistItems');
  const groupBtn = document.getElementById('chatGroupDropdownBtn');
  if (!select) return;

  const groups = readChatAgentGroups();
  const wrap = document.getElementById('chatGroupSelectWrap');
  if (!groups.length) {
    select.innerHTML = '<option value="">لا توجد مجموعات</option>';
    if (checkbox) checkbox.checked = false;
    if (container) container.classList.remove('active');
    if (wrap) wrap.dataset.empty = '1';
    if (groupBtn) groupBtn.disabled = true;
    const label = document.getElementById('chatGroupBtnLabel');
    if (label) label.textContent = 'لا توجد مجموعات';
    if (items) items.innerHTML = '';
    populateSubAgentsDropdown();
    if (typeof renderCompareAgents === 'function') renderCompareAgents();
    return;
  }

  if (wrap) wrap.dataset.empty = '0';
  if (groupBtn) groupBtn.disabled = false;
  const savedEnabled = localStorage.getItem('almojtahed_chat_use_agent_group');
  const isEnabled = savedEnabled === null ? true : (savedEnabled === 'true');
  const ids = writeSelectedChatGroupIds(readSelectedChatGroupIds(groups));

  if (items) {
    items.innerHTML = groups.map(g => {
      const on = ids.includes(g.id);
      const agentCount = g.agents ? g.agents.length : 0;
      return `
        <div class="chat-checklist-item ${on ? 'is-selected' : ''}" onclick="handleChatGroupCheckItemClick(event, '${escapeHtml(g.id)}')">
          <input type="checkbox" class="chat-agent-item-checkbox" data-group-id="${escapeHtml(g.id)}" ${on ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleSingleChatGroup('${escapeHtml(g.id)}', this.checked)">
          <div class="chat-agent-item-info">
            <div class="chat-agent-item-name">
              <span>${escapeHtml(g.name)}</span>
              <span class="chat-agent-scope-badge">${agentCount} وكلاء</span>
            </div>
            <div class="chat-agent-item-desc" title="${escapeHtml(g.desc || '')}">${escapeHtml(g.desc || 'مجموعة وكلاء مساعدين')}</div>
          </div>
        </div>`;
    }).join('');
  }

  if (checkbox) checkbox.checked = isEnabled && ids.length > 0;
  if (container) container.classList.toggle('active', !!(checkbox && checkbox.checked));
  populateSubAgentsDropdown();
  if (typeof renderCompareAgents === 'function') renderCompareAgents();
}

function handleChatGroupCheckItemClick(event, groupId) {
  const items = document.getElementById('chatGroupChecklistItems');
  const cb = items?.querySelector(`input[data-group-id="${groupId}"]`);
  if (!cb) return;
  toggleSingleChatGroup(groupId, !cb.checked);
}

function handleChatMcpCheckItemClick(event, mcpId) {
  const box = document.querySelector(`#chatGroupChecklistItems input[data-mcp-id="${mcpId}"]`);
  if (!box) return;
  toggleSingleChatMcp(mcpId, !box.checked);
}

function toggleSingleChatGroup(groupId, isChecked) {
  const groups = readChatAgentGroups();
  // اختيار مجموعة واحدة فقط: تحديد مجموعة يلغي ما عداها حتى لا يتعارض المدراء
  let ids = isChecked ? [groupId] : readSelectedChatGroupIds(groups).filter(id => id !== groupId);
  ids = writeSelectedChatGroupIds(ids);
  const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
  const container = document.getElementById('chatAgentGroupPicker');
  if (ids.length && checkbox) {
    checkbox.checked = true;
    if (container) container.classList.add('active');
    localStorage.setItem('almojtahed_chat_use_agent_group', 'true');
  }
  populateSubAgentsDropdown();
}

function selectAllChatGroups(selectAll) {
  const groups = readChatAgentGroups();
  // مجموعة واحدة فقط: «تحديد الكل» لم يعد متاحًا، والتحديد يقع على الافتراضية
  const def = groups.find(g => g && g.is_default) || groups[0];
  const ids = writeSelectedChatGroupIds(selectAll ? (def ? [def.id] : []) : []);
  const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
  const container = document.getElementById('chatAgentGroupPicker');
  if (checkbox) {
    checkbox.checked = ids.length > 0;
    if (container) container.classList.toggle('active', checkbox.checked);
    if (checkbox.checked) localStorage.setItem('almojtahed_chat_use_agent_group', 'true');
  }
  populateChatAgentGroupsDropdown();
}

// تعبئة وإدارة القائمة المنسدلة للوكلاء مع دعم التشيك ليست وتحديد أكثر من وكيل
function populateSubAgentsDropdown(groupId) {
  const subWrap = document.getElementById('chatSubAgentSelectWrap');
  const itemsContainer = document.getElementById('chatSubAgentChecklistItems');
  const subSelect = document.getElementById('chatSubAgentSelect');
  if (!subWrap) return;
  syncMcpForAgentsCheckbox();
  syncChatResearchOptions();

  const groups = readChatAgentGroups();
  if (groupId && groups.some(g => g.id === groupId)) {
    writeSelectedChatGroupIds([groupId]);
  }
  const chosen = groups.filter(g => readSelectedChatGroupIds(groups).includes(g.id) && g.agents && g.agents.length);
  const mcpChosen = [];
  chosen.forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp' && agent.enabled !== false && (agent.tools || []).length)
      .forEach(agent => mcpChosen.push(agent));
  });
  if (!chosen.length && !mcpChosen.length) {
    subWrap.style.display = 'none';
    if (subSelect) subSelect.innerHTML = '<option value="">لا يوجد وكلاء</option>';
    return;
  }

  subWrap.style.display = 'inline-flex';
  let itemsHtml = '';
  chosen.forEach(group => {
    const selectedIds = agentsChosenInGroup(group).map(a => a.id);
    if (chosen.length > 1 || mcpChosen.length) {
      itemsHtml += `<div class="chat-checklist-group-label">${escapeHtml(group.name)}</div>`;
    }
    group.agents.forEach(a => {
      if (a.kind === 'mcp') return;
      const isChecked = selectedIds.includes(a.id);
      const scopeCount = (a.booksScope && a.booksScope.length) ? a.booksScope.length : ((a.books && a.books.length) ? a.books.length : 0);
      const scopeText = scopeCount > 0 ? `${scopeCount} كتب` : 'شامل التراث';
      itemsHtml += `
        <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}" onclick="handleSubAgentCheckItemClick(event, '${escapeHtml(a.id)}', '${escapeHtml(group.id)}')">
          <input type="checkbox" class="chat-agent-item-checkbox" data-agent-id="${escapeHtml(a.id)}" data-group-id="${escapeHtml(group.id)}" ${isChecked ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleSingleSubAgent('${escapeHtml(a.id)}', this.checked, '${escapeHtml(group.id)}')">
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
    const selectedNames = toolsChosenInMcp(mcp).map(tool => tool.name);
    itemsHtml += `<div class="chat-checklist-group-label">${escapeHtml(mcp.name)}</div>`;
    (mcp.tools || []).forEach(tool => {
      const isChecked = selectedNames.includes(tool.name);
      itemsHtml += `
        <div class="chat-checklist-item ${isChecked ? 'is-selected' : ''}">
          <input type="checkbox" class="chat-agent-item-checkbox" data-mcp-id="${escapeHtml(mcp.id)}" data-tool-name="${escapeHtml(tool.name)}" ${isChecked ? 'checked' : ''} onchange="toggleChatMcpTool(this)">
          <div class="chat-agent-item-info">
            <div class="chat-agent-item-name"><span>${escapeHtml(tool.name)}</span></div>
            <div class="chat-agent-item-desc" title="${escapeHtml(tool.description || '')}">${escapeHtml(tool.description || 'فرع من خادم MCP')}</div>
          </div>
        </div>`;
    });
  });
  if (itemsContainer) itemsContainer.innerHTML = itemsHtml;
  updateCombinedSubAgentsUI(chosen);
}

function updateCombinedSubAgentsUI(chosen) {
  const groups = chosen || [];
  let total = 0;
  let count = 0;
  groups.forEach(group => {
    const agents = group.agents || [];
    total += agents.length;
    count += agentsChosenInGroup(group).length;
  });
  const mcpChosen = [];
  groups.forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp' && agent.enabled !== false).forEach(agent => mcpChosen.push(agent));
  });
  let toolTotal = 0;
  let toolCount = 0;
  mcpChosen.forEach(mcp => {
    const tools = mcp.tools || [];
    toolTotal += tools.length;
    toolCount += toolsChosenInMcp(mcp).length;
  });
  const btnLabel = document.getElementById('chatSubAgentBtnLabel');
  const countBadge = document.getElementById('chatChecklistCountBadge');
  const subSelect = document.getElementById('chatSubAgentSelect');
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
  if (typeof refreshDirectorAuthorityUI === 'function') refreshDirectorAuthorityUI();
}

// تحديث الواجهة التفاعلية لاختيار الوكلاء (نص الزر، العداد، والحفظ)
function updateSubAgentsSelectionUI(currentGroup, selectedIds) {
  const total = currentGroup.agents.length;
  const count = selectedIds.length;
  const btnLabel = document.getElementById('chatSubAgentBtnLabel');
  const countBadge = document.getElementById('chatChecklistCountBadge');
  const subSelect = document.getElementById('chatSubAgentSelect');

  let labelText = '';
  if (count === 0) {
    labelText = '⚠️ لم يُحدد أي وكيل (اختر)';
  } else if (count === total) {
    labelText = `كل وكلاء المجموعة (${total})`;
  } else if (count === 1) {
    const single = currentGroup.agents.find(a => a.id === selectedIds[0]);
    labelText = `الوكيل: ${single ? single.name : 'واحد'}`;
  } else {
    const names = currentGroup.agents.filter(a => selectedIds.includes(a.id)).map(a => a.name);
    labelText = `${count} وكلاء: ${names.slice(0, 2).join('، ')}${count > 2 ? '...' : ''}`;
  }

  if (btnLabel) btnLabel.textContent = labelText;
  if (countBadge) countBadge.textContent = `تم تحديد ${count} من أصل ${total} وكلاء`;

  // حفظ في التخزين المحلي
  localStorage.setItem('almojtahed_chat_selected_agents_' + currentGroup.id, JSON.stringify(selectedIds));
  localStorage.setItem('almojtahed_selected_chat_subagents', JSON.stringify(selectedIds));

  // تحديث الـ Select الخفي لضمان التوافقية العكسية
  if (subSelect) {
    if (count === 1) {
      subSelect.innerHTML = `<option value="${escapeHtml(selectedIds[0])}" selected>${escapeHtml(labelText)}</option>`;
      subSelect.value = selectedIds[0];
    } else {
      subSelect.innerHTML = `<option value="all" selected>${escapeHtml(labelText)}</option>`;
      subSelect.value = 'all';
    }
  }
}

// النقر على صف كامل داخل التشيك ليست لعكس حالة التحديد
function handleSubAgentCheckItemClick(event, agentId, groupId) {
  const itemsContainer = document.getElementById('chatSubAgentChecklistItems');
  if (!itemsContainer) return;
  const cb = groupId
    ? itemsContainer.querySelector(`input[data-agent-id="${agentId}"][data-group-id="${groupId}"]`)
    : itemsContainer.querySelector(`input[data-agent-id="${agentId}"]`);
  if (!cb) return;
  const ownerGroup = groupId || cb.getAttribute('data-group-id');
  toggleSingleSubAgent(agentId, !cb.checked, ownerGroup);
}

// تبديل اختيار وكيل واحد
function toggleSingleSubAgent(agentId, isChecked, groupId) {
  groupId = groupId || document.getElementById('chatAgentGroupSelect')?.value;
  if (!groupId) return;

  let groups = [];
  try {
    const raw = localStorage.getItem(ownerStorageKey('almojtahed_agent_groups'));
    if (raw) groups = JSON.parse(raw);
  } catch (e) {}
  if (!groups.length && window.agentGroups) groups = window.agentGroups;
  const currentGroup = groups.find(g => g.id === groupId);
  if (!currentGroup) return;

  let selectedIds = [];
  const rawSel = localStorage.getItem('almojtahed_chat_selected_agents_' + groupId);
  if (rawSel === null) {
    selectedIds = (currentGroup.agents || []).map(a => a.id);
  } else {
    try { selectedIds = JSON.parse(rawSel); } catch (e) { selectedIds = []; }
    if (!Array.isArray(selectedIds)) selectedIds = [];
  }

  if (isChecked) {
    if (!selectedIds.includes(agentId)) selectedIds.push(agentId);
  } else {
    selectedIds = selectedIds.filter(id => id !== agentId);
  }

  // تحديث تمييز الصف بصرياً
  const itemsContainer = document.getElementById('chatSubAgentChecklistItems');
  if (itemsContainer) {
    const cb = itemsContainer.querySelector(`input[data-agent-id="${agentId}"][data-group-id="${groupId}"]`)
      || itemsContainer.querySelector(`input[data-agent-id="${agentId}"]`);
    if (cb) {
      cb.checked = isChecked;
      const row = cb.closest('.chat-checklist-item');
      if (row) row.classList.toggle('is-selected', isChecked);
    }
  }

  updateSubAgentsSelectionUI(currentGroup, selectedIds);
  const chosen = readChatAgentGroups().filter(g => readSelectedChatGroupIds(readChatAgentGroups()).includes(g.id));
  updateCombinedSubAgentsUI(chosen);
}

// تحديد أو إلغاء تحديد الكل
function selectAllChatSubAgents(selectAll) {
  const groups = readChatAgentGroups();
  const chosen = groups.filter(g => readSelectedChatGroupIds(groups).includes(g.id));
  chosen.forEach(group => {
    const selectedIds = selectAll ? (group.agents || []).map(a => a.id) : [];
    localStorage.setItem('almojtahed_chat_selected_agents_' + group.id, JSON.stringify(selectedIds));
  });
  readChatAgentGroups().filter(group => readSelectedChatGroupIds(readChatAgentGroups()).includes(group.id)).forEach(group => {
    (group.agents || []).filter(agent => agent.kind === 'mcp').forEach(agent => {
      const names = selectAll ? (agent.tools || []).map(tool => tool.name) : [];
      localStorage.setItem('almojtahed_chat_selected_mcp_tools_' + agent.id, JSON.stringify(names));
    });
  });
  const itemsContainer = document.getElementById('chatSubAgentChecklistItems');
  if (itemsContainer) {
    itemsContainer.querySelectorAll('.chat-agent-item-checkbox').forEach(cb => {
      cb.checked = selectAll;
      const row = cb.closest('.chat-checklist-item');
      if (row) row.classList.toggle('is-selected', selectAll);
    });
  }
  updateCombinedSubAgentsUI(chosen);
}

function placeChatSubAgentsMenu() {
  const menu = document.getElementById('chatSubAgentChecklistMenu');
  const btn = document.getElementById('chatSubAgentDropdownBtn');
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

function placeChatGroupsMenu() {
  const menu = document.getElementById('chatGroupChecklistMenu');
  const btn = document.getElementById('chatGroupDropdownBtn');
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

function toggleChatGroupsDropdown(event) {
  if (event) {
    event.preventDefault();
    event.stopPropagation();
  }
  const menu = document.getElementById('chatGroupChecklistMenu');
  const btn = document.getElementById('chatGroupDropdownBtn');
  if (!menu || btn?.disabled) return;
  const isOpen = menu.style.display !== 'none';
  if (isOpen) {
    closeChatGroupsDropdown();
    return;
  }
  closeSubAgentsDropdown();
  if (menu.parentElement !== document.body) document.body.appendChild(menu);
  menu.style.display = 'flex';
  menu.classList.add('is-portaled');
  if (btn) btn.classList.add('is-open');
  placeChatGroupsMenu();
}

function closeChatGroupsDropdown() {
  const menu = document.getElementById('chatGroupChecklistMenu');
  const btn = document.getElementById('chatGroupDropdownBtn');
  const wrap = document.getElementById('chatGroupSelectWrap');
  if (menu) {
    menu.style.display = 'none';
    menu.classList.remove('is-portaled');
    if (wrap && menu.parentElement !== wrap) wrap.appendChild(menu);
  }
  if (btn) btn.classList.remove('is-open');
}

function toggleSubAgentsDropdown(event) {
  if (event) {
    event.preventDefault();
    event.stopPropagation();
  }
  const menu = document.getElementById('chatSubAgentChecklistMenu');
  const btn = document.getElementById('chatSubAgentDropdownBtn');
  if (!menu) return;

  const isOpen = menu.style.display !== 'none';
  if (isOpen) {
    closeSubAgentsDropdown();
  } else {
    closeChatGroupsDropdown();
    if (menu.parentElement !== document.body) document.body.appendChild(menu);
    menu.style.display = 'flex';
    menu.classList.add('is-portaled');
    if (btn) btn.classList.add('is-open');
    placeChatSubAgentsMenu();
  }
}

function closeSubAgentsDropdown() {
  const menu = document.getElementById('chatSubAgentChecklistMenu');
  const btn = document.getElementById('chatSubAgentDropdownBtn');
  const wrap = document.getElementById('chatSubAgentSelectWrap');
  if (menu) {
    menu.style.display = 'none';
    menu.classList.remove('is-portaled');
    if (wrap && menu.parentElement !== wrap) wrap.appendChild(menu);
  }
  if (btn) btn.classList.remove('is-open');
}

if (!window._chatSubAgentMenuBound) {
  window._chatSubAgentMenuBound = true;
  window.addEventListener('resize', placeChatSubAgentsMenu);
  window.addEventListener('resize', placeChatGroupsMenu);
  document.addEventListener('scroll', placeChatSubAgentsMenu, true);
  document.addEventListener('scroll', placeChatGroupsMenu, true);
}

// إغلاق القائمة عند النقر في أي مكان خارجها
document.addEventListener('click', (e) => {
  const wrap = document.getElementById('chatSubAgentSelectWrap');
  const menu = document.getElementById('chatSubAgentChecklistMenu');
  if (menu && menu.style.display !== 'none') {
    const inside = (wrap && wrap.contains(e.target)) || menu.contains(e.target);
    if (!inside) closeSubAgentsDropdown();
  }
  const groupWrap = document.getElementById('chatGroupSelectWrap');
  const groupMenu = document.getElementById('chatGroupChecklistMenu');
  if (groupMenu && groupMenu.style.display !== 'none') {
    const insideGroup = (groupWrap && groupWrap.contains(e.target)) || groupMenu.contains(e.target);
    if (!insideGroup) closeChatGroupsDropdown();
  }
});

// معالجة تغيير اختيار الوكيل الفرعي (للتوافق)
function handleSubAgentDropdownChange() {
  const select = document.getElementById('chatAgentGroupSelect');
  const subSelect = document.getElementById('chatSubAgentSelect');
  if (!select || !subSelect) return;
  const groupId = select.value;
  localStorage.setItem('almojtahed_chat_selected_agent_id_' + groupId, subSelect.value);
  const text = subSelect.options[subSelect.selectedIndex]?.text || '';
  if (typeof showToast === 'function') {
    showToast(`تم تعيين الوكيل المنفذ: ${text}`, 2000);
  }
}

// معالجة تغيير مربع الاختيار لتوجيه الطلب للمجموعة
function handleAgentGroupCheckboxToggle() {
  const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
  const select = document.getElementById('chatAgentGroupSelect');
  const container = document.getElementById('chatAgentGroupPicker');
  if (!checkbox || !select) return;

  const isChecked = checkbox.checked;
  if (isChecked && !select.value && !readSelectedChatMcpIds().length) {
    checkbox.checked = false;
    if (container) container.classList.remove('active');
    const empty = document.getElementById('chatGroupSelectWrap')?.dataset.empty === '1';
    if (typeof showToast === 'function') {
      showToast(empty ? 'لا توجد مجموعات أو خوادم MCP' : 'حدد مجموعة أو خادم MCP', 2500);
    }
    return;
  }
  select.disabled = false;
  select.removeAttribute('disabled');

  if (container) {
    container.classList.toggle('active', isChecked);
  }

  const subBtn = document.getElementById('chatSubAgentDropdownBtn');
  if (subBtn) {
    subBtn.disabled = !isChecked;
    subBtn.style.opacity = isChecked ? '1' : '0.45';
    subBtn.style.pointerEvents = isChecked ? 'auto' : 'none';
  }
  if (!isChecked) {
    closeSubAgentsDropdown();
    closeChatGroupsDropdown();
  }

  localStorage.setItem('almojtahed_chat_use_agent_group', isChecked ? 'true' : 'false');

  if (isChecked) {
    populateSubAgentsDropdown();
    const selectedText = document.getElementById('chatGroupBtnLabel')?.textContent || '';
    if (typeof showToast === 'function') {
      showToast(`تم تفعيل إسناد ومعالجة البحث عبر «${selectedText}»`, 3000);
    }
  } else {
    if (typeof showToast === 'function') {
      showToast('تم إلغاء التوجيه للمجموعة (الاستعلام المباشر عبر النموذج)', 2500);
    }
  }
}

// معالجة تغيير اختيار المجموعة من القائمة المنسدلة
function handleAgentGroupDropdownChange() {
  const select = document.getElementById('chatAgentGroupSelect');
  const checkbox = document.getElementById('chatUseAgentGroupCheckbox');
  const container = document.getElementById('chatAgentGroupPicker');
  if (!select || !select.value) return;
  writeSelectedChatGroupIds([select.value]);
  populateChatAgentGroupsDropdown();
  if (checkbox) {
    checkbox.checked = true;
    if (container) container.classList.add('active');
    localStorage.setItem('almojtahed_chat_use_agent_group', 'true');
  }
}

window.populateChatAgentGroupsDropdown = populateChatAgentGroupsDropdown;
window.populateSubAgentsDropdown = populateSubAgentsDropdown;
window.handleSubAgentDropdownChange = handleSubAgentDropdownChange;
window.handleAgentGroupCheckboxToggle = handleAgentGroupCheckboxToggle;
window.handleAgentGroupDropdownChange = handleAgentGroupDropdownChange;
window.toggleSubAgentsDropdown = toggleSubAgentsDropdown;
window.closeSubAgentsDropdown = closeSubAgentsDropdown;
window.selectAllChatSubAgents = selectAllChatSubAgents;
window.handleSubAgentCheckItemClick = handleSubAgentCheckItemClick;
window.toggleSingleSubAgent = toggleSingleSubAgent;
window.toggleChatGroupsDropdown = toggleChatGroupsDropdown;
window.closeChatGroupsDropdown = closeChatGroupsDropdown;
window.selectAllChatGroups = selectAllChatGroups;
window.handleChatGroupCheckItemClick = handleChatGroupCheckItemClick;
window.toggleSingleChatGroup = toggleSingleChatGroup;
if (!window._chatMcpListBound) {
  window._chatMcpListBound = true;
  document.addEventListener('click', (event) => {
    const refresh = event.target?.closest?.('[data-mcp-refresh]');
    const remove = event.target?.closest?.('[data-mcp-delete]');
    if (refresh) refreshChatMcp(refresh.getAttribute('data-mcp-refresh'));
    if (remove) deleteChatMcp(remove.getAttribute('data-mcp-delete'));
  });
}

window.buildChatAgentGroupPayload = buildChatAgentGroupPayload;
window.buildChatMcpPayload = buildChatMcpPayload;
window.addChatMcp = addChatMcp;

function scrollToBottom() {
  const container = document.getElementById('chatMessagesContainer');
  if (container) {
    container.scrollTop = container.scrollHeight;
  }
}

// تحويل نصوص الماركداون القياسية إلى HTML مع دعم كامل للجداول والاقتباسات النبوية والقرآنية
function chatIndicToWestern(value) {
  return String(value || '')
    .replace(/[٠-٩]/g, (digit) => '٠١٢٣٤٥٦٧٨٩'.indexOf(digit))
    .replace(/[۰-۹]/g, (digit) => '۰۱۲۳۴۵۶۷۸۹'.indexOf(digit));
}

function stripVisibleShamelaIds(text) {
  const source = String(text || '');
  if (!source) return source;
  return source.split(/(<[^>]+>)/).map((part) => {
    if (part.startsWith('<')) return part;
    return part
      .replace(/\[#\s*\d{1,7}\]\s*/g, '')
      .replace(/(?<![#])#\s*\d{1,7}\b\s*/g, '')
      .replace(/[ \t]{2,}/g, ' ');
  }).join('');
}

function restoreEscapedCitSpans(text) {
  return String(text || '').replace(
    /&lt;span(\s[^&]*?class=(?:&quot;|")cit-(?:src|unresolved)(?:&quot;|")[\s\S]*?)&lt;\/span&gt;/gi,
    (_, inner) => {
      const decoded = (`<span${inner}</span>`)
        .replace(/&quot;/g, '"')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&amp;/g, '&');
      return decoded;
    }
  );
}

function protectCitSpansForMarkdown(text) {
  const store = [];
  const protectedText = String(text || '').replace(
    /<span\s[^>]*class="cit-(?:src|unresolved)"[^>]*>[\s\S]*?<\/span>/gi,
    (span) => {
      store.push(span);
      return `%%CITSPAN${store.length - 1}%%`;
    }
  );
  return { text: protectedText, store };
}

function restoreProtectedCitSpans(html, store) {
  let out = String(html || '');
  store.forEach((span, i) => {
    out = out.split(`%%CITSPAN${i}%%`).join(span);
  });
  return out;
}

function chatDisplayText(text, scope) {
  const source = String(text || '');
  if (!/<p[\s>]|<sup[\s>]/i.test(source)) return source;
  const prefix = scope ? `${scope}-` : '';
  let next = source.replace(/\bid=(["'])fn(\d+)\1/gi, (match, quote, number) => `id=${quote}${prefix}fn${number}${quote}`);
  next = next.replace(/<ol>([\s\S]*?)<\/ol>/gi, (full, inner) => {
    if (!/fn\d+/.test(inner)) return full;
    return `<ol class="chat-fn-list">${inner}</ol>`;
  });
  next = next.replace(/(<li\s+id="[^"]*fn(\d+)"[^>]*>)\s*<sup>\s*<small>\s*(\([^<]{1,12}\))\s*<\/small>\s*<\/sup>/gi, (match, open, number, label) => {
    return `${open}<a class="chat-fn-back" href="#${prefix}ref${number}-1">${label}</a>`;
  });
  const seen = {};
  next = next.replace(/<sup>\s*<small>\s*\(([^)<]{1,8})\)\s*<\/small>\s*<\/sup>/gi, (match, number) => {
    const western = chatIndicToWestern(number).replace(/\D/g, '');
    if (!western) return `(${number})`;
    seen[western] = (seen[western] || 0) + 1;
    const refId = `${prefix}ref${western}-${seen[western]}`;
    return `<a class="chat-fn-ref" id="${refId}" href="#${prefix}fn${western}">(${number})</a>`;
  });
  return next
    .replace(/<p[^>]*>/gi, '')
    .replace(/<\/p>/gi, '\n\n')
    .replace(/<br\s*\/?>/gi, '\n');
}

function enforceStandardCitations(text) {
  const source = String(text || '');
  if (!source) return source;
  const eastern = '٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹';
  const western = '01234567890123456789';
  const toInt = (token) => parseInt(String(token).replace(/[٠-٩۰-۹]/g, (d) => western[eastern.indexOf(d)]), 10);
  const lead = /^(?:و?(?:انظر|راجع|ينظر|يُنظر|قال|في|من|جاء|كتاب|المصدر|المرجع|هذا|ذلك|كما|نص|عند|إلى|الى|عن|على|وهو|هي|هو|وقد|قد|ثم|أو|او|بعد|قبل))\s+/;
  const reject = new Set(['الآية', 'آية', 'الآيات', 'السورة', 'سورة', 'عام', 'سنة', 'العام', 'القرن', 'الباب', 'الفصل', 'المسألة', 'القول', 'المذهب', 'جزء', 'الجزء', 'صفحة', 'الصفحة']);
  const titleOf = (raw) => {
    let title = String(raw || '').trim();
    if (title.startsWith('«') && title.includes('»')) title = title.slice(1, title.lastIndexOf('»')).trim();
    let next = title.replace(lead, '');
    while (next !== title) {
      title = next;
      next = title.replace(lead, '');
    }
    title = title.replace(/\s+/g, ' ').replace(/^[«»"\s]+|[«»"\s]+$/g, '');
    const letters = (title.match(/[\u0600-\u06FF]/g) || []).length;
    if (!title || reject.has(title) || letters < 3 || title.length > 80) return '';
    return title;
  };
  const locator = (first, second) => {
    const left = toInt(first);
    const right = toInt(second);
    if (!Number.isFinite(left) || !Number.isFinite(right)) return '';
    if (left >= 1300 && right >= 1300) return '';
    let volume = left;
    let page = right;
    if (left > right && left >= 60 && right <= 40 && left >= right * 3) {
      volume = right;
      page = left;
    }
    if (volume < 1 || volume > 200 || page < 1 || page > 3000) return '';
    return `(${volume}-${page})`;
  };
  const rewrite = (chunk) => chunk
    .replace(/\(\s*(«[^»\n]{3,80}»|[\u0600-\u06FF][\u0600-\u06FF\s]{2,70}?)\s+([0-9٠-٩۰-۹]{1,4})\s*[-–—/／]\s*([0-9٠-٩۰-۹]{1,4})(?:\s*[،,;؛]\s*[^)]{0,60})?\s*\)/g, (all, book, first, second) => {
      const title = titleOf(book);
      const loc = locator(first, second);
      return title && loc ? `${title} ${loc}` : all;
    })
    .replace(/(«[^»\n]{3,80}»|[\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+){0,8})(?:\s*[\[【]?\s*#\s*\d{1,7}\s*[\]】]?)?\s*\(\s*([0-9٠-٩۰-۹]{1,4})\s*[-–—/／]\s*([0-9٠-٩۰-۹]{1,4})(?:\s*[،,;؛]\s*[^)]{0,60})?\s*\)/g, (all, book, first, second) => {
      const title = titleOf(book);
      const loc = locator(first, second);
      if (!title || !loc) return all;
      const kept = book.slice(0, book.lastIndexOf(title));
      const idm = all.match(/\[?#\s*(\d{1,7})\]?/);
      const ident = idm ? `#${idm[1]} ` : '';
      return `${kept}${ident}${title} ${loc}`;
    })
    .replace(/ص\s*\(\s*([0-9٠-٩۰-۹]{1,4})\s*\)/g, (_, page) => `ص(${toInt(page)})`);
  return source.split(/(```[\s\S]*?```)/).map((part) => (part.startsWith('```') ? part : rewrite(part))).join('');
}
window.enforceStandardCitations = enforceStandardCitations;

function stripMatnCitations(html) {
  return String(html || '')
    .replace(/(«[^»\n]{3,80}»|(?:(?!سورة\s|الآية\s|آية\s)[\u0600-\u06FF]{3,}(?:\s+[\u0600-\u06FF]+){0,8}))\s*\(\s*[0-9٠-٩۰-۹]{1,4}\s*[-–—/／]\s*[0-9٠-٩۰-۹]{1,4}\s*\)/g, '')
    .replace(/(«[^»\n]{3,80}»|[\u0600-\u06FF]{3,}(?:\s+[\u0600-\u06FF]+){0,8})\s*ص\s*\(\s*[0-9٠-٩۰-۹]{1,4}\s*\)/g, '')
    .replace(/[ \t]{2,}/g, ' ')
    .replace(/\s+([،.])/g, '$1');
}
window.stripMatnCitations = stripMatnCitations;

function renderScholarlyAnswer(text, scope) {
  const prefix = scope ? `${scope}-` : '';
  let next = String(text || '');
  const footnoteAt = next.search(/<ol>[\s\S]*?\bfn\d+/i);
  if (footnoteAt >= 0) next = stripMatnCitations(next.slice(0, footnoteAt)) + next.slice(footnoteAt);
  next = next.replace(/\bid=(["'])fn(\d+)\1/gi, (match, quote, number) => `id=${quote}${prefix}fn${number}${quote}`);
  next = next.replace(/<ol>([\s\S]*?)<\/ol>/gi, (full, inner) => {
    if (!/fn\d+/.test(inner)) return full;
    return `<ol class="chat-fn-list">${inner}</ol>`;
  });
  next = next.replace(/(<li\s+id="[^"]*fn(\d+)"[^>]*>)\s*<sup>\s*<small>\s*(\([^<]{1,12}\))\s*<\/small>\s*<\/sup>/gi, (match, open, number, label) => {
    return `${open}<a class="chat-fn-back" href="#${prefix}ref${number}-1">${label}</a>`;
  });
  const seen = {};
  next = next.replace(/<sup>\s*<small>\s*\(([^)<]{1,8})\)\s*<\/small>\s*<\/sup>/gi, (match, number) => {
    const western = chatIndicToWestern(number).replace(/\D/g, '');
    if (!western) return `(${number})`;
    seen[western] = (seen[western] || 0) + 1;
    const refId = `${prefix}ref${western}-${seen[western]}`;
    return `<a class="chat-fn-ref" id="${refId}" href="#${prefix}fn${western}">(${number})</a>`;
  });
  next = next.replace(/(?:<br\s*\/?>\s*)*<hr\b[^>]*>(?:\s*<br\s*\/?>)*(?=\s*<ol class="chat-fn-list">)/gi, '');
  next = stripVisibleShamelaIds(next);
  next = tagPrintTypographySpans(next);
  return `<div class="chat-academic">${next}</div>`;
}

/* يسم الآيات والأحاديث والأقوال المنقولة بالأصناف التي تقرأها إعدادات الطباعة */
function tagPrintTypographySpans(html) {
  let s = String(html || '');
  s = s.replace(/﴿([^﴾]{1,800})﴾/g, (full, inner, offset, whole) => {
    const before = whole.slice(Math.max(0, offset - 48), offset);
    if (/quran-verse"/.test(before)) return full;
    return `<span class="quran-verse">﴿${inner}﴾</span>`;
  });
  s = s.replace(/«([^»﴿]{6,1200})»/g, (full, inner, offset, whole) => {
    const around = whole.slice(Math.max(0, offset - 80), offset + 8);
    if (/class="(?:hadith-text|quoted-text)"/.test(around)) return full;
    const before = whole.slice(Math.max(0, offset - 180), offset);
    const cls = /(رسول الله|النبي|ﷺ|حديث)/.test(before) ? 'hadith-text' : 'quoted-text';
    return `<span class="${cls}">«${inner}»</span>`;
  });
  return s;
}

// =============================================================================
// 🎨 تجميل المحادثة الافتراضي (بلا وكيل تنسيق وطباعة): رموز رياضية
// تُعرض بـ KaTeX مرتبة، ونقول العلماء والأحاديث والآيات في اقتباس
// مميز مصنف. إن وُجد في مجموعة الإجابة وكيل تنسيق وطباعة بقي العرض
// على التعليمات السابقة حرفيًا (لا تجميل تلقائي فوق تنسيقه).
// =============================================================================
function _groupHasFormattingAgent(groupName) {
  if (!groupName) return false;
  try {
    const groups = readChatAgentGroups();
    const raw = String(groupName);
    const group = groups.find(g => raw === g.name || raw.includes(g.name) || String(g.name || '').includes(raw.replace(/^[^\u0600-\u06FF]+/, '').trim()));
    if (!group) return false;
    return (group.agents || []).some(a => /تنسيق|طباعة|تنضيد|إخراج\s*فني/.test(
      [a.name, a.desc, a.systemPrompt, a.system_prompt].filter(Boolean).join(' ')));
  } catch (e) { return false; }
}
function _msgHasFormattingAgent(msg) {
  return !!(msg && msg.agent_group && _groupHasFormattingAgent(msg.agent_group));
}
window._msgHasFormattingAgent = _msgHasFormattingAgent;

function _protectMath(text) {
  const store = [];
  const put = (tex, display) => { store.push({ tex, display }); return `\u0001MATH${store.length - 1}\u0001`; };
  let t = String(text || '');
  t = t.replace(/\$\$([\s\S]+?)\$\$/g, (m, tex) => put(tex, true));
  t = t.replace(/\\\[([\s\S]+?)\\\]/g, (m, tex) => put(tex, true));
  t = t.replace(/\\\(([\s\S]+?)\\\)/g, (m, tex) => put(tex, false));
  t = t.replace(/(?<![\\\w])\$([^$\n]{1,300}?)\$(?!\w)/g, (m, tex) => put(tex, false));
  return { text: t, store };
}
function _restoreMath(html, store) {
  if (!store || !store.length) return html;
  return String(html).replace(/\u0001MATH(\d+)\u0001/g, (m, i) => {
    const it = store[Number(i)];
    if (!it) return m;
    try {
      if (typeof katex !== 'undefined') {
        const rendered = katex.renderToString(it.tex, { displayMode: it.display, throwOnError: false, strict: false });
        return it.display
          ? `<div class="math-display" dir="ltr">${rendered}</div>`
          : `<span class="math-inline" dir="ltr">${rendered}</span>`;
      }
    } catch (e) {}
    return it.display
      ? `<div class="math-display" dir="ltr"><code>${escapeHtml(it.tex)}</code></div>`
      : `<code dir="ltr">${escapeHtml(it.tex)}</code>`;
  });
}

const _SCHOLAR_INTRO_RE = /^(?:قال الله تعالى|قوله تعالى|قال تعالى|يقول الله تعالى|قال جل وعلا|قال رسول الله|قال النبي|قال ﷺ|قال صلى الله عليه وسلم|قال عليه الصلاة والسلام)(?=[\s:：،]|$)/;
const _SCHOLAR_SAYING_RE = /^قال\s+(?:الإمام\s+|الشيخ\s+|الحافظ\s+|العلامة\s+|شيخ الإسلام\s+)?[\u0600-\u06FF'’][\u0600-\u06FF\s'’]{1,45}?(?:\s+رحمه الله|\s+رحمهم الله)?\s*[:：]/;

function _scholarQuoteMarkdown(text) {
  return String(text || '').split(/\n{2,}/).map(block => {
    const trimmed = block.trim();
    if (!trimmed || trimmed.startsWith('>') || trimmed.startsWith('#') || trimmed.startsWith('```') || /^[-*+]\s/.test(trimmed) || /^\d+[.)]\s/.test(trimmed)) return block;
    const firstLine = trimmed.split('\n')[0];
    let quote = _SCHOLAR_INTRO_RE.test(firstLine) || _SCHOLAR_SAYING_RE.test(firstLine);
    if (!quote && /^[«﴿{"]/.test(trimmed) && trimmed.length >= 30 && /[»﴾}"]\s*$/.test(trimmed)) quote = true;
    if (!quote) return block;
    return trimmed.split('\n').map(l => `> ${l}`).join('\n');
  }).join('\n\n');
}

// روابط إحالات MCP المغني المحلية (#almoghni-book/book_id/part/page):
// تحوّل كل رابط حتمي من أدوات المغني إلى رابط/زر تصفح حي يفتح قارئ الكتب المحلي على الصفحة بالملّي.
function _convertInlineIdCitations(text) {
  const source = String(text || '');
  if (!source || !source.includes('#')) return source;
  // إن كتب النموذج: «عنوان الكتاب (ج-ص) [#1455]» نحوّلها إلى رابط #almoghni-book قبل أن يحذف stripVisibleShamelaIds المعرّف
  return source.split(/(<[^>]+>|\[[^\]]+\]\([^)]+\))/).map((chunk) => {
    if (!chunk || chunk.startsWith('<') || (chunk.startsWith('[') && chunk.includes(']('))) return chunk;
    return chunk.replace(
      /([\u0600-\u06FF][\u0600-\u06FF\s«»\-–—،]{2,90}?)\s*\(\s*([0-9٠-٩۰-۹]{1,4})\s*[-–—/／]\s*([0-9٠-٩۰-۹]{1,4})\s*\)\s*\[#\s*(\d{1,7})\s*\]/g,
      (all, rawTitle, partRaw, pageRaw, bid) => {
        let prefix = '';
        let title = String(rawTitle || '').trim();
        const splitIn = title.match(/^(.+?\s+(?:في|من|عن|عند|انظر|راجع|ينظر)\s+)(.+)$/);
        if (splitIn && splitIn[2].trim().length >= 3) {
          prefix = splitIn[1];
          title = splitIn[2].trim();
        }
        if (!title || title.length < 3) return all;
        const norm = (s) => String(s).replace(/[٠-٩۰-۹]/g, (d) => '01234567890123456789'['٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹'.indexOf(d)]);
        const p = norm(partRaw);
        const pg = norm(pageRaw);
        return `${prefix}[${title} (${p}-${pg})](#almoghni-book/${bid}/${p}/${pg})`;
      }
    );
  }).join('');
}

function _localBookRefLinks(html) {
  return String(html || '').replace(
    /<a\s+[^>]*?href="(?:#almoghni-book\/|almoghni:\/\/book\/|\/book\/)(\d{1,7})\/([^"\/?#]*)\/(\d{1,6})[^"]*"[^>]*>([\s\S]*?)<\/a>/gi,
    (m, bookId, partRaw, pageRaw, inner) => {
      const part = (partRaw && partRaw !== '0' && partRaw !== 'None') ? decodeURIComponent(partRaw) : '';
      const page = String(pageRaw || '').trim();
      const plain = inner.replace(/<[^>]+>/g, '').trim();
      const bookTitle = plain.replace(/\s*\([^)]*\)\s*$/, '').trim() || plain;
      return `<a class="mcp-book-ref" href="#almoghni-book/${escapeHtml(bookId)}/${escapeHtml(part || '0')}/${escapeHtml(page)}" data-book-id="${escapeHtml(bookId)}" data-part="${escapeHtml(part)}" data-page="${escapeHtml(page)}" data-book="${escapeHtml(bookTitle)}" title="فتح الموضع في قارئ المغني">${inner}<span class="mcp-book-ref-arrow" aria-hidden="true">↗</span></a>`;
    }
  );
}
window._localBookRefLinks = _localBookRefLinks;

if (typeof document !== 'undefined' && !window.__mcpBookRefClickBound) {
  window.__mcpBookRefClickBound = true;
  document.addEventListener('click', (e) => {
    const link = e.target && e.target.closest ? e.target.closest('a.mcp-book-ref') : null;
    if (!link) return;
    e.preventDefault();
    const bookId = link.getAttribute('data-book-id') || '';
    const part = link.getAttribute('data-part') || '';
    const pageNum = parseInt(link.getAttribute('data-page') || '', 10) || null;
    const bookTitle = link.getAttribute('data-book') || (link.textContent || '').replace(/↗/g, '').trim();
    if (typeof openBookReader === 'function' && bookId) {
      openBookReader({
        book_id: bookId,
        book_title: bookTitle,
        part: part,
        page_num: pageNum,
      });
    }
  });
}

// روابط مراجع الويب في الإجابة: لا رابط فوق نص المرجع — النص عادٍ،
// وسهم مائل ↗ في نهايته وحده هو الرابط القابل للضغط.
function _webRefArrows(html) {
  return String(html || '').replace(/<a\s+[^>]*?href="(https?:\/\/[^"]+)"[^>]*>([\s\S]*?)<\/a>/gi, (m, url, inner) => {
    const plain = inner.replace(/<[^>]+>/g, '').trim();
    const isUrlText = !plain || /^https?:\/\//i.test(plain) || /^www\.[\w.-]+\.[a-z]{2,}/i.test(plain);
    let shown = inner;
    if (isUrlText) {
      try { shown = escapeHtml(new URL(url).hostname.replace(/^www\./, '')); }
      catch (e) { shown = ''; }
    }
    return `${shown}<a class="web-ref-arrow" href="${url}" target="_blank" rel="noopener noreferrer" title="فتح المرجع في الويب" aria-label="فتح المرجع في الويب">↗</a>`;
  });
}
window._webRefArrows = _webRefArrows;

function _classScholarQuotes(html) {
  return String(html || '').replace(/<blockquote>([\s\S]*?)<\/blockquote>/g, (m, inner) => {
    const txt = inner.replace(/<[^>]+>/g, ' ');
    let kind = 'saying';
    if (/﴿|قال الله|قوله تعالى|قال تعالى|يقول الله/.test(txt)) { kind = 'quran'; }
    else if (/رسول الله|ﷺ|صلى الله عليه وسلم|قال النبي/.test(txt)) { kind = 'hadith'; }
    return `<blockquote class="scholar-quote scholar-quote-${kind}">${inner}</blockquote>`;
  });
}

function formatMarkdown(text, scope, opts) {
  if (!text) return '';
  const _beautify = !(opts && opts.formattingAgent);
  const _webRefs = !!(opts && opts.webRefs);
  text = restoreEscapedCitSpans(text);
  text = _convertInlineIdCitations(text);
  text = enforceStandardCitations(text);
  text = stripVisibleShamelaIds(text);
  if (/<p[\s>]|<sup[\s>]|<ol[\s>]/i.test(text)) {
    if (!_beautify) {
      const _raw = _localBookRefLinks(renderScholarlyAnswer(text, scope));
      return attachTableToolbar(_webRefs ? _webRefArrows(_raw) : _raw);
    }
    const _pm = _protectMath(text);
    const _sch = _localBookRefLinks(_classScholarQuotes(_restoreMath(renderScholarlyAnswer(_pm.text, scope), _pm.store)));
    return attachTableToolbar(_webRefs ? _webRefArrows(_sch) : _sch);
  }
  text = chatDisplayText(text, scope);
  const protectedCit = protectCitSpansForMarkdown(text);
  text = protectedCit.text;
  let _mathStore = [];
  if (_beautify) {
    text = _scholarQuoteMarkdown(text);
    const _pm = _protectMath(text);
    text = _pm.text;
    _mathStore = _pm.store;
  }

  let html = '';
  if (typeof marked !== 'undefined' && (marked.parse || typeof marked === 'function')) {
    try {
      if (typeof marked.setOptions === 'function') {
        marked.setOptions({
          gfm: true,
          breaks: true
        });
      }
      const parseFn = marked.parse || marked;
      html = parseFn(text);
    } catch (e) {
      console.warn('Marked parsing error:', e);
    }
  }

  // معالجة احتياطية في حال عدم توفر مكتبة marked
  if (!html) {
    let res = escapeHtml(text);
    res = res.replace(/^### (.*$)/gim, '<h4 style="font-family: var(--font-reading); font-size: 19px; margin: 12px 0 6px; color: var(--text-main);">$1</h4>');
    res = res.replace(/^## (.*$)/gim, '<h3 style="font-family: var(--font-reading); font-size: 21px; margin: 14px 0 8px; color: var(--accent-clay);">$1</h3>');
    res = res.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    res = res.replace(/\*(.*?)\*/g, '<em>$1</em>');
    res = res.replace(/^\- (.*$)/gim, '<li style="margin-right: 18px; margin-bottom: 4px;">$1</li>');
    res = res.replace(/\n\n+/g, '</p><p>');
    html = `<p>${res}</p>`;
  }

  html = restoreProtectedCitSpans(html, protectedCit.store);
  if (_beautify) html = _classScholarQuotes(_restoreMath(html, _mathStore));
  html = tagPrintTypographySpans(html);
  html = _localBookRefLinks(html);
  if (_webRefs) html = _webRefArrows(html);
  return attachTableToolbar(html);
}

// تغليف أي جدول يتم إنشاؤه بشريط أدوات يتضمن زر تحميل CSV
function attachTableToolbar(html) {
  if (!html || !html.includes('<table')) return html;

  const tableRegex = /<table[\s\S]*?<\/table>/gi;
  return html.replace(tableRegex, (match) => {
    // حساب عدد السجلات (الصفوف باستثناء صف العناوين)
    const rowMatches = match.match(/<tr[\s\S]*?<\/tr>/gi);
    const rowCount = rowMatches ? Math.max(0, rowMatches.length - 1) : 0;
    const countBadge = rowCount > 0 ? ` (${rowCount} سجل)` : '';

    return `
      <div class="chat-table-wrapper">
        <div class="chat-table-header">
          <span class="chat-table-title">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18"/></svg>
            <span>جدول البيانات المستخرجة${countBadge}</span>
          </span>
          <button type="button" class="chat-table-csv-btn" onclick="downloadTableAsCSV(this)" title="تحميل الجدول بصيغة CSV لفتحه في Microsoft Excel">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            <span>تحميل CSV</span>
          </button>
        </div>
        <div class="chat-table-scroll">
          ${match}
        </div>
      </div>
    `;
  });
}

// دالة تصدير الجدول إلى ملف CSV متوافق مع اللغة العربية في Excel
function downloadTableAsCSV(btn) {
  try {
    const wrapper = btn.closest('.chat-table-wrapper') || btn.closest('.message-content');
    if (!wrapper) return;
    const table = wrapper.querySelector('table');
    if (!table) return;

    const rows = Array.from(table.querySelectorAll('tr'));
    if (!rows.length) return;

    const csvLines = [];
    rows.forEach(tr => {
      const cells = Array.from(tr.querySelectorAll('th, td'));
      if (!cells.length) return;
      const rowData = cells.map(cell => {
        let text = cell.innerText || cell.textContent || '';
        text = text.trim();
        // إزالة فواصل الأسطر الداخلية داخل الخلية لتجنب كسر الصفوف في CSV
        text = text.replace(/[\r\n]+/g, ' ');
        // معالجة علامات التنصيص المزدوجة داخل النص
        text = text.replace(/"/g, '""');
        return `"${text}"`;
      });
      csvLines.push(rowData.join(','));
    });

    if (csvLines.length === 0) return;

    // إضافة علامة الترتيب البايتي \uFEFF (UTF-8 BOM) لضمان ظهور الأحرف العربية بشكل قياسي في Excel دون تشويه
    const csvContent = '\uFEFF' + csvLines.join('\r\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;

    const now = new Date();
    const dateStr = now.toISOString().slice(0, 10);
    const timeStr = `${String(now.getHours()).padStart(2, '0')}-${String(now.getMinutes()).padStart(2, '0')}`;
    link.download = `جدول_المغني_${dateStr}_${timeStr}.csv`;

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 120000);

    if (typeof showToast === 'function') {
      showToast('تم تحميل الجدول بصيغة CSV بنجاح');
    }
  } catch (err) {
    console.error('Error downloading CSV:', err);
    if (typeof showAlertDialog === 'function') {
      showAlertDialog({
        title: 'خطأ في التصدير',
        message: 'حدث خطأ أثناء إعداد وتحميل ملف الجدول CSV.',
        type: 'danger'
      });
    } else if (typeof showToast === 'function') {
      showToast('حدث خطأ أثناء تحميل الجدول', 4000);
    }
  }
}

window.downloadTableAsCSV = downloadTableAsCSV;
window.formatMarkdown = formatMarkdown;
window.exportChatSessionFile = exportChatSessionFile;
window.importChatSessionFile = importChatSessionFile;
window.exportChatMessageHtml = exportChatMessageHtml;
window.exportChatMessagePdf = exportChatMessagePdf;
window.exportChatMessageApa = exportChatMessageApa;
window.prepareChatAnswerShareFile = prepareChatAnswerShareFile;
window.copyChatMessageText = copyChatMessageText;

// =============================================================================
// قوالب إخراج البحوث التخصصية الجاهزة في الشات (فوق زر الإرسال)
// =============================================================================
const CHAT_OUTPUT_TEMPLATES = {
  fiqh: `اذا طلب منك المستخدم إخراج البحث وترتيبه قم بالتالي:
صورة المسألة: بيان واقع المسألة المطروحة.
تحرير محل النزاع: ضبط نقطة الاتفاق والاختلاف بدقة.
الأدلة النقلية: استعراض الآيات والأحاديث المتعلقة بالمسألة.
بيان أسباب الخلاف: ذكر الجذور التي تفرع عنها الخلاف (من كتب أسباب الخلاف).
سرد الأقوال الفقهية بأدلتها: ذكر كل قول بأدلته، مع نسبة كل قول إلى قائليه من المذاهب (من كتب الفقه).
القواعد والأصول الداخلة في المسألة: ربط المسألة بالقواعد الفقهية والأصولية (من كتب القواعد والأصول).
مناقشة الأدلة: استعراض المناقشات والاعتراضات المذكورة في المصادر.
الترجيح: رجّح ما تراه راجحاً مع بيان سبب الترجيح الأصولي والفقهي.
## [1] منهجية الحاشية والإحالات ##

أولًا: خرّج الأحاديث تخريجًا كاملاً وفق قواعد التخريج المذكورة أعلاه، وضعها في الحاشية.
ثانيًا: اذكر مصدر كل قول في الحاشية بذكر: اسم الكتاب، مؤلفه، الجزء، الصفحة.
ثالثًا: اجعل كل مرجع أو تخريج في سطر مستقل كاملًا. لا تفرّق المرجع الواحد في أسطر متعددة، ولا تحشو المراجع جميعها في سطر واحد دون تفريق.
رابعًا: استخدم الإحالة الصحيحة:
إذا نقلت نصًا حرفيًا: اكتب "انظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
إذا نقلت بالمعنى: اكتب "ينظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
خامسًا: لا تستخدم مسافة الإزاحة (Indentation) في الحاشية إطلاقًا.
## [2] التنسيق الطباعي (استخدام وسوم HTML) ##
أخرج البحث بتنسيق جاهز للطباعة كالبحوث العلمية الشرعية المحكمة باستخدام وسوم HTML التالية بدقة:

الإحالات في المتن: الرقم المرتفع وحده هكذا: <sup><small>(١)</small></sup>. يُمنع ذكر اسم الكتاب أو الجزء أو الصفحة في المتن، والمرجع كامل في الحاشية فقط.
العناوين والنصوص المقدسة: اجعل العناوين الفرعية مثل (القول الأول: / الدليل الأول:) والآيات والأحاديث بخط عريض باستخدام: <b>النص</b> أو <strong>النص</strong>.
الأرقام: التعداد الرقمي يكون بالأرقام العربية الهندية (١، ٢، ٣...) ويكون ما بعد الرقم شرطة (-) وليس نقطة.
التعداد الكتابي: التعداد (أولًا: / ثانيًا:...) تكون كل فقرة منه في سطر مستقل.
إزاحة الفقرات: استخدم إزاحة بادئة مقدارها 30px من بداية السطر الأول لكل فقرة مستقلة في المتن باستخدام: <p style="text-indent:30px">النص هنا</p>.
الفقرات: كل فقرة في سطر مستقل، ولا تجعل سطرًا فارغًا بين الفقرات.
الحاشية هي التوثيق الوحيد لما نُقل في المتن. لا تُنشئ بعد الحواشي قائمة مصادر ومراجع.`,

  tafsir: `اذا طلب منك المستخدم إخراج البحث وترتيبه قم بالتالي:
نص الآية الكريمة وسياقها: إيراد الآيات محل التفسير والبيان وضبط ألفاظها.
سبب النزول وتحقيقه: ذكر الروايات الواردة في سبب النزول والتمييز بين الصحيح والضعيف منها (من كتب أسباب النزول ومصنفات الحديث).
المعنى الإجمالي وغريب الألفاظ: بيان المعنى العام والمدلول اللغوي للألفاظ الغريبة (من كتب معاني القرآن وغريب القرآن والمعاجم).
أقوال السلف من الصحابة والتابعين: سرد المأثور عن ابن عباس، ومجاهد، وقتادة، وسائر أئمة التفسير المتقدمين بأسانيدها المحررة (من تفسير الطبري وابن أبي حاتم وعبد الرزاق).
أقوال المفسرين وتوجيهها: استعراض وجوه التفسير لدى المحققين (القرطبي، وابن كثير، والرازي، والشوكاني) مع المقارنة بين المأثور والرأي.
الوجوه البلاغية والإعرابية: إبراز النكت البلاغية واللطائف البيانية والإعراب المؤثر في المعنى.
الهدايات والأحكام والفوائد: استنباط المقاصد والأحكام والدروس المستفادة من الآية.
الترجيح والاختيار: ترجيح المعنى الأظهر مع بيان القرائن التفسيرية واللغوية والسياقية المعتمدة.
## [1] منهجية الحاشية والإحالات ##

أولًا: خرّج الأحاديث والآثار المروية عن السلف تخريجًا كاملاً مع بيان درجتها في الحاشية.
ثانيًا: اذكر مصدر كل قول وتفسير في الحاشية بذكر: اسم الكتاب، مؤلفه، الجزء، الصفحة.
ثالثًا: اجعل كل مرجع أو تخريج في سطر مستقل كاملًا. لا تفرّق المرجع الواحد في أسطر متعددة، ولا تحشو المراجع جميعها في سطر واحد دون تفريق.
رابعًا: استخدم الإحالة الصحيحة:
إذا نقلت نصًا حرفيًا: اكتب "انظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
إذا نقلت بالمعنى: اكتب "ينظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
خامسًا: لا تستخدم مسافة الإزاحة (Indentation) في الحاشية إطلاقًا.
## [2] التنسيق الطباعي (استخدام وسوم HTML) ##
أخرج البحث بتنسيق جاهز للطباعة كالبحوث العلمية الشرعية المحكمة باستخدام وسوم HTML التالية بدقة:

الإحالات في المتن: الرقم المرتفع وحده هكذا: <sup><small>(١)</small></sup>. يُمنع ذكر اسم الكتاب أو الجزء أو الصفحة في المتن، والمرجع كامل في الحاشية فقط.
العناوين والنصوص المقدسة: اجعل العناوين الفرعية مثل (الوجه الأول: / القول الثاني:) والآيات والأحاديث بخط عريض باستخدام: <b>النص</b> أو <strong>النص</strong>.
الأرقام: التعداد الرقمي يكون بالأرقام العربية الهندية (١، ٢، ٣...) ويكون ما بعد الرقم شرطة (-) وليس نقطة.
التعداد الكتابي: التعداد (أولًا: / ثانيًا:...) تكون كل فقرة منه في سطر مستقل.
إزاحة الفقرات: استخدم إزاحة بادئة مقدارها 30px من بداية السطر الأول لكل فقرة مستقلة في المتن باستخدام: <p style="text-indent:30px">النص هنا</p>.
الفقرات: كل فقرة في سطر مستقل، ولا تجعل سطرًا فارغًا بين الفقرات.
الحاشية هي التوثيق الوحيد لما نُقل في المتن. لا تُنشئ بعد الحواشي قائمة مصادر ومراجع.`,

  hadith: `اذا طلب منك المستخدم إخراج البحث وترتيبه قم بالتالي:
نص الحديث وألفاظه ورواياته: إيراد متن الحديث مع رصد الفروق اللفظية والزيادات في الروايات.
التخريج الموسع من الدواوين المسندة: عزو الحديث إلى الكتب التسعة والمصنفات والمسانيد والمعاجم مع بيان الكتاب والباب ورقم الحديث.
جمع الطرق ورصد المدار: حصر طرق الحديث وبيان الراوي المدار الذي تلتقي عنده الأسانيد (من كتب الجوامع والأطراف والعلل).
المتابعات والشواهد: استقصاء المتابعات التامة والقاصرة وشواهد الحديث من رواية صحابة آخرين لبيان القوة والاعتبار.
دراسة الإسناد ونقد رجاله: ترجمة موجزة لرجال السند وتحرير مراتبهم من كتب الجرح والتعديل المعتمدة (التهذيب والميزان).
تحرير الاتصال والعلل: بحث اتصال السماع وكشف الإرسال الخفي أو الانقطاع أو التدليس، وبيان الاختلاف رفعاً ووقفاً ووصلاً وإرسالاً.
الحكم النهائي على الحديث: صياغة الحكم النقدي المعلل بعبارات المحدثين المنضبطة (صحيح، حسن، ضعيف، منكر...).
فقه الحديث ودلالته: بيان المسائل الفقهية والأصولية والتربوية المستنبطة من المتن.
## [1] منهجية الحاشية والإحالات ##

أولًا: خرّج الحديث تخريجًا كاملاً بذكر: اسم المصنف، اسم الكتاب، الباب، رقم الحديث، الجزء والصفحة.
ثانيًا: اذكر نقول أئمة الجرح والتعديل في الحاشية معزوّة إلى مصادرها الأصيلة.
ثالثًا: اجعل كل مرجع أو تخريج في سطر مستقل كاملًا. لا تفرّق المرجع الواحد في أسطر متعددة، ولا تحشو المراجع جميعها في سطر واحد دون تفريق.
رابعًا: استخدم الإحالة الصحيحة:
إذا نقلت نصًا حرفيًا: اكتب "انظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
إذا نقلت بالمعنى: اكتب "ينظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
خامسًا: لا تستخدم مسافة الإزاحة (Indentation) في الحاشية إطلاقًا.
## [2] التنسيق الطباعي (استخدام وسوم HTML) ##
أخرج البحث بتنسيق جاهز للطباعة كالبحوث العلمية الشرعية المحكمة باستخدام وسوم HTML التالية بدقة:

الإحالات في المتن: الرقم المرتفع وحده هكذا: <sup><small>(١)</small></sup>. يُمنع ذكر اسم الكتاب أو الجزء أو الصفحة في المتن، والمرجع كامل في الحاشية فقط.
العناوين والنصوص المقدسة: اجعل العناوين الفرعية مثل (الطريق الأول: / علة الحديث:) والآيات والأحاديث بخط عريض باستخدام: <b>النص</b> أو <strong>النص</strong>.
الأرقام: التعداد الرقمي يكون بالأرقام العربية الهندية (١، ٢، ٣...) ويكون ما بعد الرقم شرطة (-) وليس نقطة.
التعداد الكتابي: التعداد (أولًا: / ثانيًا:...) تكون كل فقرة منه في سطر مستقل.
إزاحة الفقرات: استخدم إزاحة بادئة مقدارها 30px من بداية السطر الأول لكل فقرة مستقلة في المتن باستخدام: <p style="text-indent:30px">النص هنا</p>.
الفقرات: كل فقرة في سطر مستقل، ولا تجعل سطرًا فارغًا بين الفقرات.
الحاشية هي التوثيق الوحيد لما نُقل في المتن. لا تُنشئ بعد الحواشي قائمة مصادر ومراجع.`,

  isnad_tree: `اذا طلب منك المستخدم دراسة الإسناد أو رسم شجرة الأسانيد وشبكات الرواة قم بالتالي:
## [1] التخريج الموسع وجمع الطرق ##
أولاً: أورد نص الحديث المسند مع توثيق مخرجه في كتب السنة الأصلية (الكتب الستة، المسانيد، والمعاجم).
ثانياً: اذكر كافة الطرق المروية عن الصحابي أو التابعي مع بيان مواضع الالتقاء والافتراق بين الرواة.

## [2] تحرير المدار والاختلاف عليه ##
حدد بوضوح "راوي المدار" المشترك بين أسانيد الحديث (كالزهري أو قتادة أو الأعمش)، وبيّن أوجه الاختلاف عليه تفصيلاً:
(الرفع مقابل الوقف، الوصل مقابل الإرسال، وتسمية الرواة وإبدالهم)، مع ترجيح الوجه المحفوظ بالأدلة الحديثية وقواعد التعليل.

## [3] جدول شبكة الرواة وتراجم الإسناد ##
قم بصياغة جدول ماركداون محكم يوضح طبقات السند وحال كل راوٍ:
| الطبقة | اسم الراوي | حاله وضبطه | صيغة الأداء والاتصال | صفته في السند (مدار / متابع / تفرد) |
(واحرص على تصنيف الراوي المدار بدقة كـ: "مدار الحديث"، والصحابي كـ: "صحابي رضي الله عنه").

## [4] الهيكل الشجري لشبكة الأسانيد (Markmap / Vis.js) ##
قم برسم وتفريغ مسارات الإسناد في كتلة كود markmap توضح تفريع الطرق والمدار بصرياً:
\`\`\`markmap
# [الصحابي رضي الله عنه]
## [التابعي]
### [راوي المدار المشترك: كالزهري أو قتادة]
- طريق (١): [التلميذ الأول]
  - [راوي الطبقة التالية]
    - صحيح البخاري
- طريق (٢): [التلميذ الثاني]
  - [راوي الطبقة التالية]
    - صحيح مسلم
- طريق (٣): [التلميذ الثالث]
  - سنن أبي داود
\`\`\`

ثم أخرج كتلة force3d واحدة يرسمها مشجر الإسناد. كل راوٍ عقدة بمعرّف ثابت، وراوي المدار معرّف واحد تشترك فيه كل الطرق. الاتجاه من الأعلى إلى الأسفل: source الشيخ و target التلميذ. role يكون: صحابي أو تابعي أو مدار أو طريق أو ضعيف أو كتاب.
\`\`\`force3d
{
  "title": "مدار الحديث",
  "nodes": [
    {"id": "sahabi", "name": "عمر بن الخطاب", "role": "صحابي", "detail": "رضي الله عنه"},
    {"id": "madar", "name": "يحيى بن سعيد الأنصاري", "role": "مدار", "detail": "مدار الحديث"},
    {"id": "malik", "name": "مالك بن أنس", "role": "طريق", "detail": "الموطأ"},
    {"id": "sufyan", "name": "سفيان بن عيينة", "role": "طريق", "detail": "الطريق الثاني"}
  ],
  "links": [
    {"source": "sahabi", "target": "madar", "label": "عن"},
    {"source": "madar", "target": "malik", "label": "حدثنا"},
    {"source": "madar", "target": "sufyan", "label": "حدثنا"}
  ]
}
\`\`\`
لا تكرر راوي المدار في كل طريق. أبقِ الأسماء العربية كاملة، ولا تجعل JSON داخل جدول.

## [5] الحكم النهائي والعلل الخفية ##
بيان العلة القادحة إن وجدت، والحكم الجازم على ثبوت الحديث أو إعلاله، مع توثيق تراجم الرواة وأقوال النقاد في الحاشية.
## [6] منهجية الحاشية ##
اذكر مصادر تراجم الرواة (تهذيب الكمال، سير أعلام النبلاء، التقريب) وكتب العلل في الحاشية بذكر: اسم الكتاب، مؤلفه، الجزء، الصفحة.`,

  markmap: `اذا طلب منك المستخدم تشجير المسألة أو عرض الأقوال والاختلافات في خريطة ذهنية (Markmap) قم بالتالي:
## [1] الخريطة الذهنية والشجرة التفاعلية (Markmap) ##
ابدأ إجابتك مباشرة أو صدّرها بكتلة كود markmap محكمة ترسم الشجرة الكاملة للمسألة والأقوال وتفريعاتها وأدلتها، هكذا:
\`\`\`markmap
# [عنوان المسألة الشرعية أو الفكرية بدقة]
## تحرير محل النزاع
- ما اتفق عليه أئمة المذاهب
- نقطة الافتراق والخلاف الجوهري
## القول الأول: [المذهب الأول أو الجمهور]
- القائلون به: الحنفية / المالكية / الشافعية / الحنابلة
- الأدلة النقلية: الآيات والأحاديث
- الأدلة القياسية والتعليل ومأخذ الاستنباط
## القول الثاني: [المذهب المخالف أو الرواية الأخرى]
- القائلون به
- الأدلة والاعتراضات
## القول الثالث (إن وجد)
- القائلون وتفصيل المذهب
## أسباب الخلاف وجذوره الفقهية والأصولية
- التردد بين أصلين أو الاشتراك اللغوي
## الترجيح ومآل الفتوى
- القول الراجح مع وجه الترجيح
\`\`\`

ثم أخرج كتلة force3d لشبكة الأقوال والأدلة إن اشترك دليل بين أكثر من قول. role يكون: قول أو مذهب أو دليل.
\`\`\`force3d
{
  "title": "شبكة الأقوال والأدلة",
  "nodes": [
    {"id": "q1", "name": "الجواز", "role": "قول"},
    {"id": "q2", "name": "المنع", "role": "قول"},
    {"id": "d1", "name": "حديث الأعمال بالنيات", "role": "دليل"}
  ],
  "links": [
    {"source": "d1", "target": "q1", "label": "استدل به"},
    {"source": "d1", "target": "q2", "label": "استدل به"}
  ]
}
\`\`\`

## [2] التحليل والتأصيل العلمي في المتن ##
1. تحرير صورة المسألة والتحرير الأصولي الدقيق.
2. تفصيل أدلة كل فريق مع مناقشة الاعتراضات والردود من كتب الفقه المقارن المعتمدة.
3. الترجيح المعتمد على القواعد الفقهية ومقاصد الشريعة.

## [3] منهجية الحاشية والمصادر ##
توثيق كل قول ودليل في الحاشية بذكر: اسم الكتاب، مؤلفه، الجزء، الصفحة، وفق قواعد الإخراج القياسي.`,

  isnad: `اذا طلب منك المستخدم إخراج البحث وترتيبه قم بالتالي:
توصيف الحديث ومصدره: إيراد الحديث المسند موضوع الدراسة مع ذكر مخرجه وصحابيه.
رسم شبكة الطرق وشجرة الإسناد: تفريغ أسانيد الحديث في هيكل شجري مرئي يوضح طبقات الرواة والمدار ونقاط الافتراق والالتقاء.
تحرير المدار والاختلاف عليه: تحديد الراوي المدار، وفصل وجوه الاختلاف عليه (الرفع مقابل الوقف، الوصل مقابل الإرسال، وتسمية الرواة وإبدالهم).
تراجم رجال الإسناد طبقة طبقة: دراسة كل راوٍ في السلسلة، بذكر: اسمه، طبقته، سنة وفاته، مرتبته التوثيقية، وأهم ما قيل فيه جرحاً وتعديلاً.
تحقيق صيغ الأداء والاتصال: التحقق من اتصال السماع بين كل راوٍ وشيخه، وتدقيق صيغ التحديث، وتفتيش عن مظان التدليس وعنعنة المدلسين.
الموازنة والترجيح بين الوجوه المتعارضة: الموازنة بين الرواة المختلفين وفق قواعد تقديم الأحفظ والأكثر عدداً وملازمة للشيخ.
النتيجة والعلة النهائية: بيان العلة الخفية القادحة في السند إن وجدت، والحكم الجازم على صحة الطريق أو إعلاله.
## [1] منهجية الحاشية والإحالات ##
أولًا: اذكر مصادر تراجم الرواة في الحاشية من كتب الرجال المعتمدة (الجرح والتعديل لابن أبي حاتم، تهذيب الكمال للمزي، ميزان الاعتدال للذهبي، التقريب لابن حجر).
ثانيًا: اذكر نصوص أقوال النقاد ومواضع الاختلاف من كتب العلل (علل الدارقطني، علل ابن أبي حاتم، العلل للترمذي وأحمد).
ثالثًا: اجعل كل مرجع أو تخريج في سطر مستقل كاملًا.
رابعًا: إذا نقلت نصًا حرفيًا: اكتب "انظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة). وإذا نقلت بالمعنى: اكتب "ينظر:" ثم (الكتاب، صاحبه، الجزء، الصفحة).
## [2] التنسيق الطباعي ##
أخرج البحث بتنسيق جاهز للطباعة كالبحوث العلمية الشرعية المحكمة باستخدام وسوم HTML بدقة.`,

  aqeedah: `اذا طلب منك المستخدم إخراج البحث وترتيبه قم بالتالي:
تحرير المسألة العقدية: ضبط عنوان المسألة وبيان محل النزاع العقدي وحقيقة المعتقد فيها.
الأدلة من القرآن الكريم والسنة النبوية: استعراض النصوص النقلية الدالة على الباب وضبط وجه الدلالة منها.
مذهب السلف الصالح وأهل السنة والجماعة: سرد أقوال الصحابة والتابعين والأئمة الأربعة وأعلام السنة بنصوصها الحرفية من المصنفات المسندة وكتب الاعتقاد.
استعراض مقالات الفرق المخالفة: بيان أقوال المخالفين (الجهمية، المعتزلة، الأشاعرة، الماتريدية، وغيرهم) ونسبتها إليهم من كتب المقالات الأصيلة.
شبهات المخالفين ومناقشتها: تفكيك شبهات الفرق واستعراض الردود النقلية والعقلية عليها وفق قواعد السلف ومنهج أهل السنة.
الأصول والقواعد العقدية المتصلة بالمسألة: ربط المسألة بالقواعد الكلية في الأسماء والصفات، أو الإيمان، أو القدر، أو الصحابة والنبوات.
الآثار المترتبة على المعتقد: بيان الأثر الإيماني والعملي والتربوي لتقرير هذا المعتقد وخطورة الانحراف عنه.
الخلاصة والتقرير: صياغة التقرير العقدي الصافي المحرر في المسألة.
## [1] منهجية الحاشية والإحالات ##
أولًا: خرّج الأحاديث والآثار العقدية تخريجًا دقيقًا مع بيان حكم أئمة الشأن عليها في الحاشية.
ثانيًا: اذكر مصدر كل قول ونقل في الحاشية من أمهات كتب السنة والاعتقاد (الرد على الجهمية، شرح أصول اعتقاد أهل السنة للالكائي، الإبانة، الحجة في بيان المحجة، مجموع الفتاوى) بذكر: اسم الكتاب، مؤلفه، الجزء، الصفحة.
ثالثًا: اجعل كل مرجع أو تخريج في سطر مستقل كاملًا.`
};

// الاسم المترادف لأداة Markmap
CHAT_OUTPUT_TEMPLATES.markmap_mindmap = CHAT_OUTPUT_TEMPLATES.markmap;
CHAT_OUTPUT_TEMPLATES.graph_isnad = `نوع الشجرة: تشجير إسناد فقط.
لكل حديث أو أثر ورد في النتيجة عقدة مستقلة role حديث أو role أثر، وفي name نص مختصر من ألفاظ النتيجة يميّز ذلك الحديث أو الأثر.
إن ذُكر النبي صلى الله عليه وسلم فاجعله role نبي.
كل راوٍ عقدة بمعرّف ثابت لا يتكرر، والمدار عقدة واحدة تلتقي عندها الطرق.
role: حديث أو أثر أو نبي أو صحابي أو تابعي أو تابع التابعين أو مدار أو طريق أو ضعيف أو كتاب.
الطبقات من الأعلى إلى الأدنى: الحديث أو الأثر، ثم النبي، ثم الصحابة، ثم التابعون، ثم تابعو التابعين، ثم الكتاب.
السهم يصعد من الأدنى إلى الأعلى: source هو المتأخر (الكتاب أو التلميذ) و target هو المتقدم (الشيخ أو الصحابي أو النبي).
label صيغة الأداء كما في النتيجة.
لا تكرر المدار في كل طريق، ولا تترك حديثاً أو أثراً مذكوراً في النتيجة بلا عقدة.`;

CHAT_OUTPUT_TEMPLATES.graph_ilmi = `نوع الشجرة: تشجير خلاف علمي فقط، من أي علم ورد في النتيجة، بلا حصر في الفقه أو العقيدة.
الجذر role مسألة. تحته role قول لكل وجه. إن ذُكر قائل أو مذهب فاربطه role قائل. ثم role دليل على القول.
source الأعلى و target الفرع. الدليل المشترك عقدة واحدة.
لا تدرج رواة إلا إذا كان الراوي جزءاً من الدليل المذكور في النتيجة.`;

CHAT_OUTPUT_TEMPLATES.graph_istidlal = `نوع الشجرة: تشجير استدلال فقط، من الحكم إلى دليله ووجه دلالته وما ورد عليه.
role: مسألة أو دليل أو وجه الدلالة أو مناقشة أو جواب.
لا تدرج رواة إلا إذا كان الراوي نفسه مذكوراً في النتيجة كجزء من الدليل.`;

CHAT_OUTPUT_TEMPLATES.graph_munaqasha = `نوع الشجرة: تشجير مناقشة فقط بين طرفي الخلاف المذكورين في النتيجة.
الجذر role محل النزاع، ثم role دعوى لكل طرف، ثم دليله role دليل، ثم role مناقشة، ثم role جواب.
source الأعلى و target الفرع.`;

CHAT_OUTPUT_TEMPLATES.graph_aam = `نوع الشجرة: تشجير خلاف عام. يجمع الخلاف العلمي والأدلة والمناقشات والردود والإشكالات والأجوبة، من أي علم ورد في النتيجة، بلا حصر في الفقه أو العقيدة.
الجذر role مسألة.
ثم role قول لكل طرف.
ثم role دليل.
ثم role مناقشة على الدليل.
ثم role إشكال إن ورد إشكال.
ثم role جواب أو role رد.
ثم role ترجيح إن رُجّح قول في النتيجة.
source الأعلى و target الفرع. خذ الألفاظ من النتيجة فقط، ولا تُسقط دليلاً أو مناقشة أو رداً أو إشكالاً أو جواباً ذُكر فيها.`;

CHAT_OUTPUT_TEMPLATES.graph_fiqh = CHAT_OUTPUT_TEMPLATES.graph_ilmi;
CHAT_OUTPUT_TEMPLATES.graph_aqeedah = CHAT_OUTPUT_TEMPLATES.graph_ilmi;
CHAT_OUTPUT_TEMPLATES.force3d = CHAT_OUTPUT_TEMPLATES.graph_aam;

window.P2C_OUTPUT_TEMPLATES = window.P2C_OUTPUT_TEMPLATES || CHAT_OUTPUT_TEMPLATES;

function applyChatOutputTemplate(type, inputId) {
  const input = document.getElementById(inputId || 'chatInputText');
  if (!input) return;

  const templates = window.P2C_OUTPUT_TEMPLATES || CHAT_OUTPUT_TEMPLATES;
  const template = templates[type] || templates[type.replace('_mindmap', '')];
  if (!template) return;

  const currentVal = input.value.trim();
  if (currentVal.length > 0) {
    input.value = currentVal + '\n\n---\n\n' + template;
  } else {
    input.value = template;
  }

  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, 260) + 'px';
  input.focus();
  input.scrollTop = input.scrollHeight;

  const labels = {
    fiqh: 'قالب الفقه والمقارنة المذهبية',
    tafsir: 'قالب التفسير وعلوم القرآن',
    hadith: 'قالب الحديث والتخريج الموسع',
    isnad: 'قالب دراسة الأسانيد ونقد الرجال',
    isnad_tree: 'أداة شجرة الأسانيد وشبكات الرواة (رسم المدارات)',
    markmap: 'أداة التشجير والخرائط الذهنية (Markmap)',
    markmap_mindmap: 'أداة التشجير والخرائط الذهنية (Markmap)',
    force3d: 'مشجر الأقوال',
    graph_isnad: 'تشجير إسناد',
    graph_ilmi: 'تشجير خلاف علمي',
    graph_fiqh: 'تشجير خلاف علمي',
    graph_aqeedah: 'تشجير خلاف علمي',
    graph_istidlal: 'تشجير استدلال',
    graph_munaqasha: 'تشجير مناقشة',
    graph_aam: 'تشجير خلاف عام',
    aqeedah: 'قالب العقيدة ومقالات الفرق'
  };

  if (typeof showToast === 'function') {
    showToast(`⚡ تم إدراج «${labels[type] || type}» في رسالة الشات بنجاح!`, 2500);
  }
}

// =============================================================================
// دوال تشغيل الأدوات التفاعلية (Markmap + Vis.js Network) داخل فقاعات الشات
// =============================================================================
window._chatMarkmaps = window._chatMarkmaps || {};
window._chatMarkmapRoots = window._chatMarkmapRoots || {};
window._chatG6 = window._chatG6 || {};
window._chatIsnads = window._chatIsnads || {};

const ECHART_FONTS = [
  ['Amiri', 'أميري'],
  ['Noto Naskh Arabic', 'نسخ نوتو'],
  ['Noto Kufi Arabic', 'كوفي نوتو'],
  ['Noto Sans Arabic', 'نوتو'],
  ['Cairo', 'القاهرة'],
  ['Tajawal', 'تجوال'],
  ['IBM Plex Sans Arabic', 'بلكس عربي'],
  ['Readex Pro', 'ريدكس'],
  ['Scheherazade New', 'شهرزاد'],
  ['Lateef', 'لطيف'],
  ['Aref Ruqaa', 'عارف رقعة'],
  ['El Messiri', 'المسيري'],
  ['Almarai', 'المراعي'],
  ['Markazi Text', 'مركزي'],
  ['Reem Kufi', 'ريم كوفي'],
  ['Changa', 'تشانغا'],
  ['Lemonada', 'ليمونادة'],
  ['Mirza', 'ميرزا'],
  ['Harmattan', 'هرمتان']
];

const ISLAMAP_SEA_COLOR = '#1d4e89';

const ECHART_BACKGROUNDS = [
  ['#f7f3ec', 'رملي'],
  ['#ffffff', 'أبيض'],
  ['#fbf6ea', 'كريمي'],
  ['#f3e6c8', 'عاجي'],
  ['#efe2c9', 'ورقي'],
  ['#f8efe9', 'زهري'],
  ['#e7f0f6', 'سماوي'],
  ['#2563eb', 'أزرق'],
  [ISLAMAP_SEA_COLOR, 'أزرق بحري'],
  ['#e7f3ec', 'نعناعي'],
  ['#f3eef8', 'لافندر'],
  ['#1c1917', 'ليلي'],
  ['#292524', 'فحمي'],
  ['#1e293b', 'كحلي'],
  ['#1c2b24', 'زيتي'],
  ['#3f2e22', 'بني']
];

const ECHART_KIND_LABELS = {
  multi: 'عدة رسوم مناسبة',
  bar: 'أعمدة',
  line: 'خطي',
  pie: 'دائري',
  scatter: 'نقطي',
  radar: 'رادار',
  heatmap: 'حراري',
  tree: 'شجرة',
  treemap: 'تريماب',
  sunburst: 'طبقات دائرية',
  sankey: 'سانكي',
  funnel: 'قمع',
  gauge: 'مقياس',
  graph: 'شبكة علاقات'
};

const ECHART_EXAMPLES = [
  { id: 'original', group: 'هذا الرسم', label: 'الأصلي', note: 'الألوان كما رسمها النموذج، بلا استبدال.' },
  { id: 'sand', group: 'ألوان الرسم', label: 'رملي', note: 'ألوان ترابية دافئة على الرسم نفسه.', colors: ['#8c6a43', '#c4a574', '#5c7a6e', '#a65d4e', '#6b7c93', '#b08968'] },
  { id: 'ink', group: 'ألوان الرسم', label: 'حبري', note: 'درجات الحبر والرماد على الرسم نفسه.', colors: ['#1c1917', '#57534e', '#a8a29e', '#44403c', '#78716c', '#d6d3d1'] },
  { id: 'sea', group: 'ألوان الرسم', label: 'بحري', note: 'أزرق وأخضر بحري على الرسم نفسه.', colors: ['#0f4c5c', '#1b6b7a', '#2a9d8f', '#5fa8d3', '#1d3557', '#457b9d'] },
  { id: 'earth', group: 'ألوان الرسم', label: 'ترابي', note: 'بني وأخضر وذهبي على الرسم نفسه.', colors: ['#6b3e26', '#a65d3f', '#c4a35a', '#3f6b4a', '#8c5a3c', '#d4b483'] },
  { id: 'night', group: 'ألوان الرسم', label: 'ليلي', note: 'ألوان فاتحة تُقرأ على الخلفية الداكنة.', colors: ['#f5d0a9', '#7eb6d6', '#e07a5f', '#81b29a', '#f2cc8f', '#e6e1d8'] }
];

function echartEscape(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[ch]));
}

function echartExampleOptions() {
  const groups = [];
  ECHART_EXAMPLES.forEach((item) => {
    let group = groups.find((entry) => entry.label === item.group);
    if (!group) {
      group = { label: item.group, items: [] };
      groups.push(group);
    }
    group.items.push(item);
  });
  return groups.map((group) => `
    <optgroup label="${echartEscape(group.label)}">
      ${group.items.map((item) => `<option value="${item.id}"${item.id === 'original' ? ' selected' : ''}>${echartEscape(item.label)}</option>`).join('')}
    </optgroup>
  `).join('');
}

function echartExample(id) {
  return ECHART_EXAMPLES.find((item) => item.id === id) || ECHART_EXAMPLES[0];
}

function echartInk(color) {
  const hex = String(color || '').replace('#', '');
  if (hex.length < 6) return '#44403c';
  const red = parseInt(hex.slice(0, 2), 16);
  const green = parseInt(hex.slice(2, 4), 16);
  const blue = parseInt(hex.slice(4, 6), 16);
  const light = (0.299 * red + 0.587 * green + 0.114 * blue) / 255;
  return light > 0.62 ? '#44403c' : '#f5f5f4';
}

function ensureEchartFont(name) {
  if (!document.getElementById('almoghni-google-fonts') && !document.querySelector('link[href*="/static/css/local_fonts.css"]')) {
    const link = document.createElement('link');
    link.id = 'almoghni-google-fonts';
    link.rel = 'stylesheet';
    link.href = '/static/css/local_fonts.css';
    document.head.appendChild(link);
  }
  const spec = `400 16px "${name}"`;
  return (document.fonts && document.fonts.load) ? document.fonts.load(spec).catch(() => {}) : Promise.resolve();
}

function echartTextStyle(wrapper) {
  const font = wrapper.querySelector('[data-echart-font]');
  const sizeEl = wrapper.querySelector('[data-echart-size]');
  const weightEl = wrapper.querySelector('[data-echart-weight]');
  const family = font ? font.value : 'Amiri';
  const size = Number(sizeEl && sizeEl.value) || 16;
  const weight = (weightEl && weightEl.value) || '700';
  return {
    fontFamily: `"${family}", Amiri, Tajawal, sans-serif`,
    fontSize: size,
    fontWeight: weight
  };
}

function applyEchartBackground(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!wrapper) return;
  const select = wrapper.querySelector('[data-echart-bg]');
  const color = (select && select.value) || '#f7f3ec';
  const ink = echartInk(color);
  wrapper._bg = color;
  const host = wrapper.querySelector('.echart-host');
  if (host) host.style.background = color;
  if (select) {
    select.style.background = color;
    select.style.color = ink;
    const trigger = select.closest('.theme-select') && select.closest('.theme-select').querySelector('.theme-select-trigger');
    if (trigger) {
      trigger.style.background = color;
      trigger.style.color = ink;
    }
  }
  if (chart) chart.setOption({ backgroundColor: color });
}

function applyEchartType(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return Promise.resolve();
  const font = wrapper.querySelector('[data-echart-font]');
  const family = font ? font.value : 'Amiri';
  const text = echartTextStyle(wrapper);
  const small = Object.assign({}, text, { fontSize: Math.max(11, text.fontSize - 2) });
  return ensureEchartFont(family).then(() => {
    if (!wrapper.isConnected || wrapper._echart !== chart) return;
    const current = chart.getOption() || {};
    const patch = { textStyle: text, tooltip: { textStyle: text } };
    ['xAxis', 'yAxis', 'radiusAxis', 'angleAxis'].forEach((key) => {
      if (!Array.isArray(current[key])) return;
      patch[key] = current[key].map(() => ({ axisLabel: small, nameTextStyle: text }));
    });
    if (Array.isArray(current.title)) {
      patch.title = current.title.map(() => ({
        textStyle: Object.assign({}, text, { fontSize: text.fontSize + 2 }),
        subtextStyle: small
      }));
    }
    if (Array.isArray(current.legend)) patch.legend = current.legend.map(() => ({ textStyle: text }));
    if (Array.isArray(current.radar)) patch.radar = current.radar.map(() => ({ axisName: small, name: small }));
    if (Array.isArray(current.series)) patch.series = current.series.map(() => ({ label: small }));
    chart.setOption(patch);
    chart.resize();
  });
}

function paintEchartSeries(series, palette, index) {
  const color = palette[index % palette.length];
  const next = { itemStyle: { color }, lineStyle: { color } };
  if (series && series.areaStyle) next.areaStyle = { color };
  const kind = series && series.type;
  if (Array.isArray(series.data) && /pie|funnel/.test(kind || '')) {
    next.data = series.data.map((item, itemIndex) => {
      const slice = palette[itemIndex % palette.length];
      if (item && typeof item === 'object' && !Array.isArray(item)) return { itemStyle: { color: slice } };
      return item;
    });
    delete next.itemStyle;
  }
  return next;
}

function applyEchartExample(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart || !wrapper._option) return;
  const select = wrapper.querySelector('[data-echart-example]');
  const example = echartExample(select && select.value);
  echartWriteDetail(wrapper);
  if (!example.colors) {
    chart.setOption(JSON.parse(JSON.stringify(wrapper._option)), { notMerge: true });
    applyEchartBackground(wrapper);
    applyEchartType(wrapper);
    return;
  }
  const current = chart.getOption() || {};
  const series = (current.series || []).map((item, index) => paintEchartSeries(item, example.colors, index));
  chart.setOption({ color: example.colors, series });
  chart.resize();
}

function resetEchartView(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart || !wrapper._option) return;
  chart.setOption(JSON.parse(JSON.stringify(wrapper._option)), { notMerge: true });
  applyEchartExample(wrapper);
}

function fitEchart(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return;
  chart.resize();
  const zoom = (chart.getOption() || {}).dataZoom || [];
  zoom.forEach((_, index) => {
    chart.dispatchAction({ type: 'dataZoom', dataZoomIndex: index, start: 0, end: 100 });
  });
}

function echartVisualTitle(wrapper, fallback) {
  const titleNode = wrapper && wrapper.querySelector('.chart-render-title span:last-child');
  return ((titleNode && titleNode.textContent) || fallback).trim() || fallback;
}

async function shareEchartImage(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart || typeof window.shareCapturedImage !== 'function') return;
  const url = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: wrapper._bg || '#f7f3ec' });
  let blob = null;
  try { blob = await (await fetch(url)).blob(); } catch (err) { blob = null; }
  await window.shareCapturedImage(blob, echartVisualTitle(wrapper, 'رسم'), 'تعذر تجهيز صورة الرسم للمشاركة');
}

function downloadEchartShot(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return;
  const title = echartVisualTitle(wrapper, 'رسم');
  const url = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: wrapper._bg || '#f7f3ec' });
  const link = document.createElement('a');
  link.href = url;
  link.download = `${title}.png`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}

function echartWriteDetail(wrapper) {
  const detail = wrapper && wrapper.querySelector('.echart-detail');
  if (!detail) return;
  const example = echartExample((wrapper.querySelector('[data-echart-example]') || {}).value);
  const kind = ECHART_KIND_LABELS[wrapper._kind] || '';
  detail.textContent = kind ? `النوع: ${kind}. ${example.note}` : example.note;
}

function echartCurrentKind(option) {
  const series = [].concat((option && option.series) || []);
  const kind = series[0] && series[0].type;
  return ECHART_KIND_LABELS[kind] ? kind : 'bar';
}

function echartKindOptions(selected) {
  return Object.keys(ECHART_KIND_LABELS)
    .filter((id) => id !== 'multi')
    .map((id) => `<option value="${id}"${id === selected ? ' selected' : ''}>${echartEscape(ECHART_KIND_LABELS[id])}</option>`)
    .join('');
}

function echartTitleText(option) {
  const title = option && option.title;
  const item = Array.isArray(title) ? title[0] : title;
  return (item && item.text) || 'رسم';
}

function echartRows(option) {
  const opt = option || {};
  const seriesList = [].concat(opt.series || []);
  const xAxis = [].concat(opt.xAxis || [])[0] || {};
  const yAxis = [].concat(opt.yAxis || [])[0] || {};
  const categories = Array.isArray(xAxis.data) ? xAxis.data.map(String)
    : (Array.isArray(yAxis.data) ? yAxis.data.map(String) : []);
  const rows = [];
  const push = (name, value, series) => {
    const label = String(name || '').trim();
    if (!label) return;
    rows.push({ name: label, value: Number(value) || 0, series: series || '' });
  };
  seriesList.forEach((series) => {
    const name = series.name || '';
    const data = Array.isArray(series.data) ? series.data : [];
    if (series.type === 'radar') {
      const indicators = [].concat((opt.radar && opt.radar.indicator) || []);
      data.forEach((item) => {
        const values = (item && item.value) || [];
        indicators.forEach((ind, index) => push((ind && ind.name) || ind, values[index], (item && item.name) || name));
      });
      return;
    }
    if (series.type === 'heatmap') {
      data.forEach((item) => {
        if (!Array.isArray(item)) return;
        const x = categories[item[0]] || item[0];
        push(`${x} / ${item[1]}`, item[2], name);
      });
      return;
    }
    if (series.type === 'tree' || series.type === 'treemap' || series.type === 'sunburst') {
      const walk = (node) => {
        if (!node || typeof node !== 'object') return;
        if (node.name != null && node.value != null) push(node.name, node.value, name);
        (node.children || []).forEach(walk);
      };
      data.forEach(walk);
      return;
    }
    if (series.type === 'sankey') {
      (series.links || []).forEach((link) => push(`${link.source} ← ${link.target}`, link.value, name));
      return;
    }
    if (series.type === 'graph') {
      const links = series.links || series.edges || [];
      if (links.length) links.forEach((link) => push(`${link.source} — ${link.target}`, link.value || 1, name));
      else data.forEach((node) => push(node.name || node.id, node.value || 1, name));
      return;
    }
    data.forEach((item, index) => {
      if (typeof item === 'number') push(categories[index] || name || index + 1, item, name);
      else if (Array.isArray(item)) push(categories[index] || item[0], item[1], name);
      else if (item && typeof item === 'object') push(item.name || categories[index] || index + 1, item.value, name);
    });
  });
  return rows;
}

function buildEchartOption(source, type) {
  const rows = echartRows(source);
  if (!rows.length) return null;
  const title = echartTitleText(source);
  const names = [];
  rows.forEach((row) => { if (!names.includes(row.name)) names.push(row.name); });
  const groups = [];
  rows.forEach((row) => {
    let group = groups.find((item) => item.name === row.series);
    if (!group) {
      group = { name: row.series, rows: [] };
      groups.push(group);
    }
    group.rows.push(row);
  });
  const split = groups.length > 1 && groups.every((group) => group.name);
  const base = {
    backgroundColor: source.backgroundColor || '#f7f3ec',
    title: { text: title, right: 0 },
    textStyle: { fontFamily: 'Amiri, Tajawal, sans-serif', fontSize: 16, fontWeight: '700' }
  };
  const valueOf = (group, name) => {
    const found = group.rows.find((row) => row.name === name);
    return found ? found.value : 0;
  };
  if (type === 'bar' || type === 'line' || type === 'scatter') {
    const categories = split ? names : rows.map((row) => row.name);
    const unique = [];
    categories.forEach((name) => { if (!unique.includes(name)) unique.push(name); });
    const packs = split ? groups : [{ name: '', rows }];
    return Object.assign(base, {
      tooltip: { trigger: 'axis' },
      legend: split ? { bottom: 0 } : undefined,
      xAxis: { type: 'category', data: unique },
      yAxis: { type: 'value' },
      series: packs.map((group) => ({
        name: group.name || undefined,
        type,
        data: unique.map((name, index) => (type === 'scatter' ? [index, valueOf(group, name)] : valueOf(group, name)))
      }))
    });
  }
  if (type === 'pie' || type === 'funnel') {
    const data = split
      ? groups.map((group) => ({ name: group.name, value: group.rows.reduce((sum, row) => sum + row.value, 0) }))
      : rows.map((row) => ({ name: row.name, value: row.value }));
    return Object.assign(base, {
      tooltip: { trigger: 'item' },
      legend: { bottom: 0 },
      series: [{
        type,
        data,
        radius: type === 'pie' ? '62%' : undefined,
        left: type === 'funnel' ? '12%' : undefined,
        width: type === 'funnel' ? '76%' : undefined
      }]
    });
  }
  if (type === 'radar') {
    const packs = split ? groups : [{ name: title, rows }];
    const indicators = names.map((name) => ({
      name,
      max: Math.max(1, ...rows.filter((row) => row.name === name).map((row) => row.value)) * 1.15
    }));
    return Object.assign(base, {
      tooltip: {},
      legend: { bottom: 0 },
      radar: { indicator: indicators },
      series: [{
        type: 'radar',
        data: packs.map((group) => ({ name: group.name || title, value: names.map((name) => valueOf(group, name)) }))
      }]
    });
  }
  if (type === 'gauge') {
    const top = rows.slice().sort((a, b) => b.value - a.value)[0];
    return Object.assign(base, {
      series: [{ type: 'gauge', min: 0, max: Math.max(top.value, 1), detail: { formatter: '{value}' }, data: [{ name: top.name, value: top.value }] }]
    });
  }
  if (type === 'heatmap') {
    const max = Math.max(1, ...rows.map((row) => row.value));
    return Object.assign(base, {
      tooltip: { position: 'top' },
      xAxis: { type: 'category', data: names },
      yAxis: { type: 'category', data: ['القيمة'] },
      visualMap: { min: 0, max, calculable: true, orient: 'horizontal', left: 'center', bottom: 0 },
      series: [{ type: 'heatmap', data: names.map((name, index) => [index, 0, valueOf({ rows }, name)]), label: { show: true } }]
    });
  }
  if (type === 'tree') {
    return Object.assign(base, {
      series: [{
        type: 'tree',
        data: [{ name: title, children: rows.map((row) => ({ name: `${row.name}: ${row.value}` })) }],
        top: '12%', bottom: '12%', left: '18%', right: '22%',
        symbolSize: 9,
        label: { position: 'right' }
      }]
    });
  }
  if (type === 'treemap' || type === 'sunburst') {
    return Object.assign(base, {
      series: [{
        type,
        data: rows.map((row) => ({ name: row.name, value: Math.abs(row.value) })),
        radius: type === 'sunburst' ? ['12%', '78%'] : undefined
      }]
    });
  }
  if (type === 'sankey') {
    const sink = names.includes(title) ? `${title} · المجموع` : title;
    return Object.assign(base, {
      series: [{
        type: 'sankey',
        data: [{ name: sink }].concat(names.map((name) => ({ name }))),
        links: rows.map((row) => ({ source: row.name, target: sink, value: Math.max(Math.abs(row.value) || 0, 0.01) })),
        emphasis: { focus: 'adjacency' },
        lineStyle: { curveness: 0.5 }
      }]
    });
  }
  if (type === 'graph') {
    return Object.assign(base, {
      series: [{
        type: 'graph',
        layout: 'force',
        roam: true,
        label: { show: true },
        force: { repulsion: 220 },
        data: [{ name: title, id: 'center', symbolSize: 46 }].concat(rows.map((row, index) => ({
          name: row.name, id: `n${index}`, value: row.value, symbolSize: 26
        }))),
        links: rows.map((row, index) => ({ source: 'center', target: `n${index}` }))
      }]
    });
  }
  return null;
}

function applyEchartKind(wrapper) {
  const chart = wrapper && wrapper._echart;
  const select = wrapper && wrapper.querySelector('[data-echart-kind]');
  const type = select && select.value;
  if (!chart || !wrapper._sourceOption || !type || type === wrapper._kind) return;
  const sourceKind = echartCurrentKind(wrapper._sourceOption);
  const next = type === sourceKind
    ? JSON.parse(JSON.stringify(wrapper._sourceOption))
    : buildEchartOption(wrapper._sourceOption, type);
  if (!next) {
    if (select) {
      select.value = wrapper._kind || sourceKind;
      select.dispatchEvent(new CustomEvent('theme-select-sync'));
    }
    if (typeof showToast === 'function') showToast('تعذر تحويل هذا الرسم إلى النوع المختار');
    return;
  }
  wrapper._kind = type;
  wrapper._option = JSON.parse(JSON.stringify(next));
  chart.setOption(next, { notMerge: true });
  const code = wrapper.querySelector('.echart-code code');
  if (code) code.textContent = JSON.stringify(next, null, 2);
  applyEchartBackground(wrapper);
  const example = wrapper.querySelector('[data-echart-example]');
  if (example && example.value !== 'original') applyEchartExample(wrapper);
  else applyEchartType(wrapper);
  echartWriteDetail(wrapper);
  requestAnimationFrame(() => { if (wrapper._echart) wrapper._echart.resize(); });
}

// نزع دوال جافاسكربت (formatter ونحوها) من خيار رسم أعاده النموذج نصيًا،
// بمسح متوازن الأقواس دون أي تنفيذ للكود — حتى يصلح الناتج لـ JSON.parse
function stripJsFunctionsFromOption(src) {
  let out = '';
  let i = 0;
  let inStr = '';
  const skipBalanced = (start, open, close) => {
    let depth = 0;
    let j = start;
    let str = '';
    while (j < src.length) {
      const ch = src[j];
      if (str) {
        if (ch === '\\') { j += 2; continue; }
        if (ch === str) str = '';
      } else if (ch === '"' || ch === "'" || ch === '`') str = ch;
      else if (ch === open) depth += 1;
      else if (ch === close) { depth -= 1; if (!depth) return j + 1; }
      j += 1;
    }
    return j;
  };
  while (i < src.length) {
    const ch = src[i];
    if (inStr) {
      out += ch;
      if (ch === '\\' && i + 1 < src.length) { out += src[i + 1]; i += 2; continue; }
      if (ch === inStr) inStr = '';
      i += 1;
      continue;
    }
    if (ch === '"' || ch === "'" || ch === '`') { inStr = ch; out += ch; i += 1; continue; }
    if (src.startsWith('function', i) && /\W/.test(src[i - 1] || ' ') && /\W/.test(src[i + 8] || ' ')) {
      let j = i + 8;
      while (j < src.length && src[j] !== '(' && src[j] !== '{') j += 1;
      if (src[j] === '(') j = skipBalanced(j, '(', ')');
      while (j < src.length && /\s/.test(src[j])) j += 1;
      if (src[j] === '{') j = skipBalanced(j, '{', '}');
      out += 'null';
      i = j;
      continue;
    }
    if (ch === '(') {
      const endParams = skipBalanced(i, '(', ')');
      let j = endParams;
      while (j < src.length && /\s/.test(src[j])) j += 1;
      if (src.startsWith('=>', j)) {
        j += 2;
        while (j < src.length && /\s/.test(src[j])) j += 1;
        if (src[j] === '{') j = skipBalanced(j, '{', '}');
        else {
          let depth = 0;
          let str = '';
          while (j < src.length) {
            const c2 = src[j];
            if (str) {
              if (c2 === '\\') { j += 2; continue; }
              if (c2 === str) str = '';
            } else if (c2 === '"' || c2 === "'" || c2 === '`') str = c2;
            else if (c2 === '(' || c2 === '[' || c2 === '{') depth += 1;
            else if (c2 === ')' || c2 === ']' || c2 === '}') { if (!depth) break; depth -= 1; }
            else if (c2 === ',' && !depth) break;
            j += 1;
          }
        }
        out += 'null';
        i = j;
        continue;
      }
    }
    out += ch;
    i += 1;
  }
  return out;
}

function renderEchartsBlocks(container) {
  if (!container || !window.echarts) return;
  container.querySelectorAll('pre code').forEach((codeEl, idx) => {
    const cls = codeEl.className || '';
    if (!/echarts/i.test(cls)) return;
    const pre = codeEl.closest('pre');
    if (!pre || pre.dataset.renderedEcharts === '1') return;
    let option;
    const rawOption = codeEl.innerText.trim().replace(/,\s*([}\]])/g, '$1');
    try {
      option = JSON.parse(rawOption);
    } catch (e) {
      // نماذج تضع دوال formatter جافاسكربت داخل الخيار: تُنزع بأمان ثم يُعاد التحليل
      try {
        option = JSON.parse(stripJsFunctionsFromOption(rawOption).replace(/,\s*([}\]])/g, '$1'));
      } catch (e2) {
        return;
      }
    }
    if (!option || typeof option !== 'object') return;
    if (option.option && typeof option.option === 'object') option = option.option;
    pre.dataset.renderedEcharts = '1';
    const hostId = `echart_${Date.now()}_${idx}`;
    const title = (option.title && (option.title.text || option.title.subtext)) || 'رسم ECharts';
    const box = document.createElement('div');
    box.className = 'chart-render-wrapper echart-render-wrapper';
    box.innerHTML = `
      <div class="chart-render-header">
        <div class="chart-render-title"><span>📈</span><span>${escapeHtml(String(title))}</span></div>
        <div class="force3d-tools">
          <label class="force3d-example-label">
            <span>النوع</span>
            <select data-echart-kind dir="rtl">${echartKindOptions(echartCurrentKind(option))}</select>
          </label>
          <label class="force3d-example-label">
            <span>المثال</span>
            <select data-echart-example dir="rtl">${echartExampleOptions()}</select>
          </label>
          <label class="force3d-example-label">
            <span>الخط</span>
            <select data-echart-font dir="rtl">
              ${ECHART_FONTS.map(([name, label]) => `<option value="${echartEscape(name)}"${name === 'Amiri' ? ' selected' : ''}>${echartEscape(label)}</option>`).join('')}
            </select>
          </label>
          <label class="force3d-example-label">
            <span>الحجم</span>
            <select data-echart-size dir="rtl">
              ${[12, 14, 16, 18, 20, 24, 28, 32].map((size) => `<option value="${size}"${size === 16 ? ' selected' : ''}>${size}</option>`).join('')}
            </select>
          </label>
          <label class="force3d-example-label">
            <span>المقاس</span>
            <select data-echart-weight dir="rtl">
              <option value="300">نحيف</option>
              <option value="400">عادي</option>
              <option value="500">متوسط</option>
              <option value="700" selected>عريض</option>
              <option value="800">ثقيل</option>
            </select>
          </label>
          <label class="force3d-example-label">
            <span>الخلفية</span>
            <select data-echart-bg dir="rtl">
              ${ECHART_BACKGROUNDS.map(([color, label]) => `<option value="${color}"${color === '#f7f3ec' ? ' selected' : ''}>${echartEscape(label)}</option>`).join('')}
            </select>
          </label>
          <button type="button" class="btn-chart-type" data-echart-share="1" title="مشاركة">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M5 15v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/></svg>
            <span>مشاركة</span>
          </button>
          <button type="button" class="btn-chart-type" data-echart-publish="1" title="نشر الرسم صورة في منصات التواصل (تيك توك وإكس وغيرها) عبر نافذة النشر">📤 <span>نشر</span></button>
          <button type="button" class="btn-chart-type" data-echart-fit="1">ملاءمة</button>
          <button type="button" class="btn-chart-type" data-echart-reset="1">إعادة</button>
          <button type="button" class="btn-chart-type force3d-shot" data-echart-shot="1" title="لقطة للرسم">
            <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path fill="currentColor" d="M9.2 4.5 10.6 6h2.8l1.4-1.5H17a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2h2.2ZM12 8.2A3.8 3.8 0 1 0 15.8 12 3.8 3.8 0 0 0 12 8.2Zm0 1.6A2.2 2.2 0 1 1 9.8 12 2.2 2.2 0 0 1 12 9.8Z"/></svg>
            <span>لقطة</span>
          </button>
          <button type="button" class="btn-chart-type" data-echart-expand="1">تكبير</button>
          <button type="button" class="btn-chart-type echart-close" data-echart-close="1">إغلاق</button>
          <button type="button" class="btn-chart-type" data-echart-code="1">الكود</button>
        </div>
      </div>
      <div id="${hostId}" class="echart-host"></div>
      <div class="echart-detail">${echartEscape(ECHART_EXAMPLES[0].note)}</div>
      <div class="echart-code" hidden></div>
    `;
    pre.parentNode.insertBefore(box, pre);
    pre.hidden = false;
    box.querySelector('.echart-code').appendChild(pre);
    try {
      const chart = window.echarts.init(document.getElementById(hostId));
      option.backgroundColor = option.backgroundColor || '#f7f3ec';
      option.textStyle = Object.assign({ fontFamily: 'Amiri, Tajawal, sans-serif', fontSize: 16, fontWeight: '700' }, option.textStyle || {});
      box._option = JSON.parse(JSON.stringify(option));
      box._sourceOption = JSON.parse(JSON.stringify(option));
      box._kind = echartCurrentKind(option);
      chart.setOption(option);
      box._echart = chart;
      window._chatEcharts = window._chatEcharts || {};
      window._chatEcharts[hostId] = chart;
      applyEchartBackground(box);
      applyEchartType(box);
      echartWriteDetail(box);
      setTimeout(() => chart.resize(), 80);
    } catch (err) {
      console.warn('ECharts render error:', err);
    }
  });
  groupSmartCharts(container);
}

// رسوم بيانية متعددة في رسالة واحدة (من المسح الذكي أو رسم متعدد) تُعرض
// شبكة مصغّرات تقسم المساحة كشبكة التشجير، والضغط على أي رسم يكبّره
// بكل أدواته (النوع والمثال والخط والحجم والخلفية واللقطة والنشر)
function groupSmartCharts(container) {
  if (!container) return;
  container.querySelectorAll('.message-bubble').forEach((bubble) => {
    const wrappers = [...bubble.querySelectorAll('.echart-render-wrapper:not(.is-expanded)')]
      .filter((w) => !w.closest('.smart-charts-grid'));
    if (wrappers.length < 2) return;
    const grid = document.createElement('div');
    grid.className = 'smart-charts-grid';
    grid.style.setProperty('--st-cols', wrappers.length <= 2 ? wrappers.length : (wrappers.length <= 4 ? 2 : 3));
    wrappers[0].parentNode.insertBefore(grid, wrappers[0]);
    wrappers.forEach((w) => {
      grid.appendChild(w);
      const host = w.querySelector('.echart-host');
      if (host && !host.dataset.zoomBound) {
        host.dataset.zoomBound = '1';
        host.title = 'اضغط لتكبير الرسم بكل أدواته';
        host.addEventListener('click', () => { if (!w.classList.contains('is-expanded')) setEchartExpanded(w, true); });
      }
    });
    setTimeout(() => wrappers.forEach((w) => { if (w._echart) w._echart.resize(); }), 90);
  });
}

// نشر الرسم البياني صورة في منصات التواصل عبر نافذة النشر (كصور التشجير)
async function publishEchartImage(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return;
  if (typeof window.openDesignImagePublish !== 'function') {
    if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
    return;
  }
  try {
    const url = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: wrapper._bg || '#f7f3ec' });
    const blob = await (await fetch(url)).blob();
    if (!blob) throw new Error('تعذر تجهيز صورة الرسم');
    const title = echartVisualTitle(wrapper, 'رسم بياني');
    const fd = new FormData();
    fd.append('file', new File([blob], 'رسم-بياني-المغني.png', { type: 'image/png' }));
    const upRes = await fetch('/api/chat/upload', { method: 'POST', body: fd });
    const up = await upRes.json().catch(() => ({}));
    if (!upRes.ok || !up.file_url) throw new Error(up.error || 'تعذر رفع صورة الرسم');
    const kind = (typeof ECHART_KIND_LABELS !== 'undefined' && ECHART_KIND_LABELS[wrapper._kind]) || '';
    const caption = [`📊 ${title}`, kind ? `رسم ${kind} مولّد بمسح ذكي من بحوث «المغني» الموثّقة بالمكتبة الشاملة.` : 'رسم بياني مولّد من بحوث «المغني» الموثّقة بالمكتبة الشاملة.'].join('\n');
    window.openDesignImagePublish(up.file_url, caption);
  } catch (e) {
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر تجهيز نشر الرسم'), 7000);
  }
}

function setEchartExpanded(wrapper, expanded) {
  const chart = wrapper && wrapper._echart;
  if (!wrapper) return;
  if (expanded) {
    if (!wrapper.classList.contains('is-expanded')) {
      wrapper._homeParent = wrapper.parentNode;
      wrapper._homeNext = wrapper.nextSibling;
      document.body.appendChild(wrapper);
    }
    wrapper.classList.add('is-expanded');
  } else {
    wrapper.classList.remove('is-expanded');
    if (wrapper._homeParent) wrapper._homeParent.insertBefore(wrapper, wrapper._homeNext);
  }
  requestAnimationFrame(() => { if (chart) chart.resize(); });
}

if (!window._echartClicksBound) {
  window._echartClicksBound = true;
  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-echart-share], [data-echart-publish], [data-echart-fit], [data-echart-reset], [data-echart-shot], [data-echart-expand], [data-echart-close], [data-echart-code]');
    if (!button) return;
    const wrapper = button.closest('.echart-render-wrapper');
    if (!wrapper) return;
    event.preventDefault();
    if (button.dataset.echartPublish) {
      publishEchartImage(wrapper);
      return;
    }
    if (button.dataset.echartFit) {
      fitEchart(wrapper);
      return;
    }
    if (button.dataset.echartReset) {
      resetEchartView(wrapper);
      return;
    }
    if (button.dataset.echartShare) {
      shareEchartImage(wrapper);
      return;
    }
    if (button.dataset.echartShot) {
      downloadEchartShot(wrapper);
      return;
    }
    if (button.dataset.echartCode) {
      const code = wrapper.querySelector('.echart-code');
      if (code) code.hidden = !code.hidden;
      return;
    }
    setEchartExpanded(wrapper, button.dataset.echartClose ? false : !wrapper.classList.contains('is-expanded'));
  });
  document.addEventListener('change', (event) => {
    const control = event.target.closest('[data-echart-kind], [data-echart-example], [data-echart-font], [data-echart-size], [data-echart-weight], [data-echart-bg]');
    if (!control) return;
    const wrapper = control.closest('.echart-render-wrapper');
    if (!wrapper) return;
    if (control.matches('[data-echart-kind]')) {
      applyEchartKind(wrapper);
      return;
    }
    if (control.matches('[data-echart-bg]')) {
      applyEchartBackground(wrapper);
      return;
    }
    if (control.matches('[data-echart-example]')) {
      applyEchartExample(wrapper);
      return;
    }
    applyEchartType(wrapper);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const open = document.querySelector('.echart-render-wrapper.is-expanded');
    if (open) setEchartExpanded(open, false);
  });
}

function autoRenderChatInteractiveWidgets(container) {
  if (!container) return;
  renderEchartsBlocks(container);
  renderIslamapBlocks(container);

  // 1. توليد وتشغيل خرائط التشجير والخرائط الذهنية Markmap التفاعلية
  if (window.markmap && window.markmap.Markmap) {
    container.querySelectorAll('.message-bubble.assistant pre code').forEach((codeEl, idx) => {
      const cls = codeEl.className || '';
      const rawText = codeEl.innerText.trim();
      const isMarkmap = cls.includes('markmap') || cls.includes('mindmap') || (rawText.startsWith('# ') && rawText.includes('## '));
      if (!isMarkmap) return;

      const pre = codeEl.closest('pre');
      if (!pre || pre.dataset.renderedMarkmap === '1') return;
      pre.dataset.renderedMarkmap = '1';

      const mapId = 'chat_markmap_' + Date.now() + '_' + idx;
      const widget = document.createElement('div');
      widget.className = 'isnad-render-wrapper chat-markmap-wrapper';
      widget.innerHTML = `
        <div class="isnad-render-header">
          <div class="isnad-render-title">
            <span>🧠</span>
            <span>أداة التشجير والخرائط الذهنية (Markmap) — عرض الأقوال والاختلافات</span>
          </div>
          <div style="display: flex; gap: 6px; align-items: center; flex-wrap: wrap;">
            <button type="button" class="btn-msg-export" data-tree-switch="${mapId}" data-engine="markmap" style="font-size:11px; padding:3px 8px; background: var(--accent-clay); color: #fff;" onclick="showChatTreeEngine('${mapId}', 'markmap')">تشجير</button>
            <button type="button" class="btn-msg-export" data-tree-switch="${mapId}" data-engine="g6" style="font-size:11px; padding:3px 8px;" onclick="showChatTreeEngine('${mapId}', 'g6')">تشجير مفرغ</button>
            <button type="button" class="btn-msg-export" style="font-size:11px; padding:3px 8px;" onclick="zoomChatMarkmap('${mapId}', 1.25)" title="تكبير الخريطة">🔍+ تكبير</button>
            <button type="button" class="btn-msg-export" style="font-size:11px; padding:3px 8px;" onclick="zoomChatMarkmap('${mapId}', 0.8)" title="تصغير الخريطة">🔍- تصغير</button>
            <button type="button" class="btn-msg-export" style="font-size:11px; padding:3px 8px;" onclick="fitChatMarkmap('${mapId}')" title="ملاءمة الشاشة">⛶ ملاءمة</button>
            <button type="button" class="btn-msg-export" style="font-size:11px; padding:3px 8px;" onclick="toggleChatCodeBlock('${mapId}_code')" title="عرض الكود المصدر">📝 الكود</button>
          </div>
        </div>
        <div style="height: 380px; width: 100%; border: 1px solid var(--border-subtle); border-radius: 6px; background: var(--bg-muted); overflow: hidden; position: relative;">
          <svg id="${mapId}" style="width: 100%; height: 100%; display: block;"></svg>
          <div id="${mapId}_g6" style="display: none; width: 100%; height: 100%;"></div>
        </div>
        <div id="${mapId}_code" style="display: none; margin-top: 8px;"></div>
      `;

      pre.parentNode.insertBefore(widget, pre);
      const codeHolder = document.getElementById(`${mapId}_code`);
      if (codeHolder) {
        codeHolder.appendChild(pre);
      }

      try {
        const { Transformer, Markmap } = window.markmap;
        const transformer = new Transformer();
        const { root } = transformer.transform(rawText);
        const svgEl = document.getElementById(mapId);
        if (svgEl) {
          const mm = Markmap.create(svgEl, { autoFit: true, duration: 300 }, root);
          window._chatMarkmaps[mapId] = mm;
          window._chatMarkmapRoots[mapId] = root;
        }
      } catch (err) {
        console.warn('Markmap render error in chat:', err);
        pre.style.display = 'block';
      }
    });
  }

  // 2. توليد وتشغيل شجرة الأسانيد وشبكات الرواة Vis.js Network في رسائل الشات
  if (window.vis && window.vis.Network) {
    container.querySelectorAll('.message-bubble.assistant table').forEach((table, idx) => {
      if (table.dataset.renderedIsnad === '1') return;
      const headers = Array.from(table.querySelectorAll('th')).map(th => th.innerText.trim());
      const isHadithTable = headers.some(h => /راوي|الراوي|الشيخ|السند|طريق|المدار|الصحابي|التابعي|الإسناد/i.test(h));
      if (!isHadithTable) return;

      const rows = Array.from(table.querySelectorAll('tbody tr'));
      if (rows.length < 2) return;

      table.dataset.renderedIsnad = '1';

      const nodes = [];
      const edges = [];
      let prevId = null;

      rows.forEach((r, rIdx) => {
        const cells = Array.from(r.querySelectorAll('td')).map(td => td.innerText.trim());
        const name = cells[1] || cells[0];
        const status = cells[2] || '';
        const reception = cells[3] || 'عن';
        if (name && name.length >= 2 && !/^\d+$/.test(name)) {
          const id = rIdx + 1;
          const isMadar = /مدار|أصل/i.test(name) || /مدار/i.test(status);
          const isSahabi = /رضي الله عنه|صحابي/i.test(name) || /صحابي/i.test(status);
          const isWeak = /ضعيف|متروك|منكر|مجهول|كذاب|وضاع/i.test(status);

          let nodeColor = '#059669'; // ثقة/عدل
          if (isMadar) nodeColor = '#D97706'; // مدار (ذهبي/كهرماني)
          else if (isSahabi) nodeColor = '#2563EB'; // صحابي (أزرق)
          else if (isWeak) nodeColor = '#DC2626'; // ضعيف (أحمر)

          nodes.push({
            id: id,
            label: name.length > 25 ? name.substring(0, 23) + '..' : name,
            shape: isMadar ? 'box' : 'ellipse',
            color: nodeColor,
            title: `الراوي: ${name}\nالحال: ${status || 'عدل ضابط'}`
          });

          if (prevId !== null) {
            edges.push({
              from: prevId,
              to: id,
              label: reception.length < 15 ? reception : 'عن',
              arrows: 'to'
            });
          }
          prevId = id;
        }
      });

      if (nodes.length >= 2) {
        const treeId = 'chat_isnad_' + Date.now() + '_' + idx;
        const wrapper = document.createElement('div');
        wrapper.className = 'isnad-render-wrapper chat-isnad-wrapper';
        wrapper.innerHTML = `
          <div class="isnad-render-header">
            <div class="isnad-render-title">
              <span>🌳</span>
              <span>أداة شجرة الأسانيد وشبكات الرواة (رسم المدارات والاتصال)</span>
            </div>
            <div style="display: flex; gap: 6px; align-items: center;">
              <span style="font-size: 11px; color: var(--text-muted);">عُقد الرواة: ${nodes.length}</span>
              <button type="button" class="btn-msg-export" style="font-size:11px; padding:3px 8px;" onclick="fitChatIsnad('${treeId}')" title="إعادة التمركز">⛶ ضبط</button>
            </div>
          </div>
          <div id="${treeId}" class="isnad-canvas-container" style="height: 300px; width: 100%;"></div>
        `;
        table.parentNode.insertBefore(wrapper, table.nextSibling);

        const treeContainer = document.getElementById(treeId);
        if (treeContainer) {
          const network = new vis.Network(treeContainer, {
            nodes: new vis.DataSet(nodes),
            edges: new vis.DataSet(edges)
          }, {
            layout: { hierarchical: { direction: 'UD', sortMethod: 'directed', levelSeparation: 70, nodeSpacing: 120 } },
            nodes: { font: { face: 'Amiri, Tajawal, sans-serif', size: 13, color: '#FFFFFF' }, borderWidth: 2, margin: 8 },
            edges: { arrows: 'to', font: { face: 'Tajawal, sans-serif', size: 10, align: 'middle' }, color: '#B45309', smooth: true },
            physics: { enabled: false }
          });
          window._chatIsnads[treeId] = network;
        }
      }
    });
  }

  if (typeof window.renderForce3dBlocks === 'function') {
    window.renderForce3dBlocks(container);
  }
}

function g6TreeLabel(value) {
  const clean = String(value || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  if (!clean) return '—';
  return clean.length > 42 ? clean.slice(0, 40) + '…' : clean;
}

function markmapToG6(node, path) {
  const label = g6TreeLabel(node && (node.content || (node.payload && node.payload.content)));
  const children = Array.isArray(node && node.children) ? node.children : [];
  const row = { id: path, label };
  if (children.length) row.children = children.map((child, index) => markmapToG6(child, path + '-' + index));
  return row;
}

function chatTreeEngine(mapId) {
  const host = document.getElementById(mapId + '_g6');
  return host && host.style.display !== 'none' ? 'g6' : 'markmap';
}

function renderChatG6(mapId) {
  const existing = window._chatG6 && window._chatG6[mapId];
  if (existing) {
    const box = existing.getContainer();
    existing.changeSize(box.clientWidth, box.clientHeight);
    existing.fitView(24);
    return;
  }
  const root = window._chatMarkmapRoots && window._chatMarkmapRoots[mapId];
  const host = document.getElementById(mapId + '_g6');
  if (!root || !host || !window.G6 || typeof window.G6.TreeGraph !== 'function') return;
  const data = markmapToG6(root, 'root');
  const graph = new window.G6.TreeGraph({
    container: host,
    width: host.clientWidth || 640,
    height: host.clientHeight || 380,
    fitView: true,
    fitViewPadding: 24,
    animate: true,
    modes: { default: ['drag-canvas', 'zoom-canvas', 'collapse-expand'] },
    defaultNode: {
      type: 'rect',
      style: { fill: '#f4efe6', stroke: '#b7aa96', radius: 8, lineWidth: 1 },
      labelCfg: {
        position: 'center',
        style: { fill: '#1c1917', fontSize: 13, fontFamily: 'Almarai, Amiri, sans-serif', textAlign: 'center' }
      }
    },
    defaultEdge: { type: 'cubic-horizontal', style: { stroke: '#a8a29e' } },
    layout: {
      type: 'compactBox',
      direction: 'RL',
      getId: (node) => node.id,
      getHeight: () => 32,
      getWidth: (node) => Math.min(380, Math.max(104, String(node.label || '').length * 13 + 28)),
      getVGap: () => 14,
      getHGap: () => 48
    }
  });
  graph.data(data);
  graph.render();
  graph.fitView(24);
  window._chatG6[mapId] = graph;
}

function showChatTreeEngine(mapId, engine) {
  const svg = document.getElementById(mapId);
  const host = document.getElementById(mapId + '_g6');
  if (svg) svg.style.display = engine === 'g6' ? 'none' : 'block';
  if (host) host.style.display = engine === 'g6' ? 'block' : 'none';
  document.querySelectorAll('[data-tree-switch="' + mapId + '"]').forEach((button) => {
    const active = button.dataset.engine === engine;
    button.style.background = active ? 'var(--accent-clay)' : '';
    button.style.color = active ? '#fff' : '';
  });
  if (engine === 'g6') renderChatG6(mapId);
  else fitChatMarkmap(mapId);
}

function zoomChatMarkmap(mapId, factor) {
  if (chatTreeEngine(mapId) === 'g6') {
    const graph = window._chatG6 && window._chatG6[mapId];
    if (!graph) return;
    const box = graph.getContainer().getBoundingClientRect();
    graph.zoom(factor, { x: box.width / 2, y: box.height / 2 });
    return;
  }
  const mm = window._chatMarkmaps && window._chatMarkmaps[mapId];
  if (mm && typeof mm.rescale === 'function') mm.rescale(factor);
}

function fitChatMarkmap(mapId) {
  if (chatTreeEngine(mapId) === 'g6') {
    const graph = window._chatG6 && window._chatG6[mapId];
    if (graph) graph.fitView(24);
    return;
  }
  const mm = window._chatMarkmaps && window._chatMarkmaps[mapId];
  if (mm && typeof mm.fit === 'function') mm.fit();
}

function fitChatIsnad(treeId) {
  const net = window._chatIsnads && window._chatIsnads[treeId];
  if (net && typeof net.fit === 'function') {
    net.fit();
  }
}

function toggleChatCodeBlock(codeId) {
  const el = document.getElementById(codeId);
  if (el) {
    el.style.display = (el.style.display === 'none') ? 'block' : 'none';
  }
}

let chatGraphBusy = false;
let chatAbortController = null;

function setChatSendLocked(locked) {
  const button = document.getElementById('btnSendChat');
  const stop = document.getElementById('btnStopChat');
  const select = document.querySelector('select.chat-graph-kind-fixed');
  const chartSelect = document.querySelector('select.chat-echart-kind-fixed');
  const mapSelect = document.querySelector('select.chat-islamap-kind-fixed');
  const tableButton = document.getElementById('btnChatTable');
  const chartsButton = document.getElementById('btnChatCharts');
  const charts3dButton = document.getElementById('btnChat3D');
  const treeButton = document.getElementById('btnChatSmartTree');
  if (button) button.disabled = !!locked;
  if (stop) stop.disabled = !locked;
  if (tableButton) tableButton.disabled = !!locked;
  if (chartsButton) chartsButton.disabled = !!locked;
  if (charts3dButton) charts3dButton.disabled = !!locked;
  if (treeButton) treeButton.disabled = !!locked;
  if (select) select.disabled = !!locked;
  if (chartSelect) chartSelect.disabled = !!locked;
  if (mapSelect) mapSelect.disabled = !!locked;
  [select, chartSelect, mapSelect].forEach((node) => {
    const trigger = node && node.closest('.theme-select') && node.closest('.theme-select').querySelector('.theme-select-trigger');
    if (trigger) trigger.disabled = !!locked;
  });
}

function startChatRun() {
  chatAbortController = new AbortController();
  chatGraphBusy = true;
  setChatSendLocked(true);
  return chatAbortController;
}

function endChatRun() {
  chatAbortController = null;
  chatGraphBusy = false;
  setChatSendLocked(false);
}

function stopChatGeneration() {
  if (!chatAbortController) return;
  chatAbortController.abort();
}

function chatStopped(err) {
  return !!(err && err.name === 'AbortError');
}

window.stopChatGeneration = stopChatGeneration;

function graphKindInstruction(type) {
  const labels = {
    graph_isnad: 'تشجير إسناد',
    graph_ilmi: 'تشجير خلاف علمي',
    graph_fiqh: 'تشجير خلاف علمي',
    graph_aqeedah: 'تشجير خلاف علمي',
    graph_istidlal: 'تشجير استدلال',
    graph_munaqasha: 'تشجير مناقشة',
    graph_aam: 'تشجير خلاف عام'
  };
  const templates = window.P2C_OUTPUT_TEMPLATES || CHAT_OUTPUT_TEMPLATES;
  const shape = String(templates[type] || '').replace(/```[\s\S]*?```/g, '').trim();
  const label = labels[type] || 'التشجير المطلوب';
  return `شجّر النتيجة السابقة تشجيراً من نوع «${label}» فقط.
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، ولا تضف شاهداً ليس في النتيجة.
لا تنسخ شجرة مثال، ولا تستخدم اسماً لم يرد في النتيجة.
لا تكتب الشرح قبل الشجرة.
أخرج كتلة force3d واحدة فقط، وأغلق السياج قبل أي كلام آخر.
بعد إغلاق السياج اكتب سطراً واحداً باسم نوع الشجرة، خارج الكتلة.
الصيغة داخل السياج إلزامية وفيها الوصلات، لا تكتفِ بقائمة عقد:
{"title":"عنوان من النتيجة","nodes":[{"id":"1","name":"الاسم كما في النتيجة","role":"الدور"}],"links":[{"source":"1","target":"2","label":""}]}
كل أب وفرع وصلة في links من الأعلى إلى الأسفل. لا تكتب اسم النوع داخل السياج.
${shape}`;
}

function stripGraphFences(text) {
  return String(text || '')
    .replace(/```(?:force3d|markmap)[\s\S]*?```/g, '')
    .replace(/^(تشجير إسناد|تشجير خلاف علمي|تشجير استدلال|تشجير مناقشة|تشجير خلاف عام|شجرة إسناد|شجرة خلاف فقهي|شجرة خلاف عقدي|شجرة استدلال|شجرة مناقشة)\s*$/gm, '')
    .trim();
}

async function requestChatGraph(type, smart) {
  if (chatGraphBusy) return;
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = smartTreeSourceMessage(session);
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لتشجيرها');
    return;
  }

  const control = startChatRun();
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.id = 'graphTypingIndicator';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note">النموذج يقوم بالتشجير، فضلاً انتظر</span>
    </div>
  `;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }

  const instruction = smart ? smartTreeInstruction(smart) : graphKindInstruction(type);
  const material = stripGraphFences(source.content).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160000);
  const selectedModel = document.getElementById('chatModelSelect')?.value
    || localStorage.getItem('almojtahed_active_chat_model')
    || 'anthropic/claude-3.7-sonnet';
  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        model: selectedModel,
        provider: activeProvider,
        api_key: savedKeys[activeProvider] || '',
        thinking_level: currentThinkingLevel,
        use_hybrid: false,
        graph_only: true,
        messages: [{ role: 'user', content: `النتيجة المراد تشجيرها:\n${material}` }],
        system_prompt: instruction,
        temperature: 0.2,
        providers: savedKeys,
        agent_group: null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'تعذر التشجير');
    if (typingBubble.parentNode) typingBubble.remove();
    session.messages.push({
      role: 'assistant',
      content: data.reply || 'تعذر إظهار التشجير.',
      model: data.model || selectedModel,
      provider: data.provider || activeProvider,
      graph_kind: smart ? `smart:${smart.kind}` : type
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    if (typingBubble.parentNode) typingBubble.remove();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
    } else if (typeof showToast === 'function') showToast(err.message || 'تعذر التشجير');
  } finally {
    endChatRun();
  }
}

// ===== التشجير الذكي: النموذج يفحص النتيجة ويقترح ما يقبل التشجير منها، والمستخدم يختار =====
let _smartTreeToken = 0;
let _smartTreeProposals = [];
let _smartTreeMaterial = '';
let _smartTreeDeep = false;

// مصدر تشجير موحّد للتحليل والتوليد: الإجابة المعتمدة أولًا، ثم أحدث إجابة بحثية غنية،
// متجاوزًا كل الرسائل المولّدة بالأدوات (أشجار ورسوم وجداول) والردود الختامية القصيرة
function smartTreeSourceMessage(session) {
  if (!session || !Array.isArray(session.messages)) return null;
  const cleanLen = m => stripGraphFences(m.content || '').length;
  const usable = session.messages.filter(m => m && m.role === 'assistant' && !m.graph_kind
    && !/```\s*(force3d|echarts|markmap)/i.test(m.content || '') && cleanLen(m) > 40);
  if (!usable.length) return null;
  const newestFinal = [...usable].reverse().find(m => m.stage === 'final' && cleanLen(m) >= 500);
  if (newestFinal) return newestFinal;
  for (let i = usable.length - 1; i >= 0; i--) {
    if (cleanLen(usable[i]) >= 1500) return usable[i];
  }
  for (let i = usable.length - 1; i >= 0; i--) {
    if (cleanLen(usable[i]) >= 500) return usable[i];
  }
  return [...usable].sort((a, b) => cleanLen(b) - cleanLen(a))[0];
}

function smartTreeInstruction(p) {
  const kindLabel = p.kind_label || 'تشجير';
  return `شجّر من النتيجة السابقة شجرة واحدة فقط من نوع «${kindLabel}» وموضوعها تحديدًا: «${p.title}».
العقدة الجذر في أعلى الشجرة هي: «${p.root}».
بنية الشجرة المطلوبة: ${p.hint || 'الجذر ثم الفروع الرئيسة ثم تفريعات كل فرع كما ورد في النتيجة'}.
العناصر التي يجب أن تضمها الشجرة من النتيجة: ${p.desc || p.title}.
قواعد صارمة لا تتجاوزها:
- لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، وكل عقدة يجب أن تكون مذكورة في النتيجة أو مستخرجة منها مباشرة؛ لا تخترع اسمًا ولا قولًا ولا راويًا ولا نوعًا غير موجود فيها.
- التزم بموضوع الشجرة المختار فقط، ولا تخلط به موضوعًا آخر ورد في النتيجة.
- لا تكتب شرحًا قبل الشجرة ولا بعدها. أخرج كتلة force3d واحدة فقط وأغلق السياج قبل أي كلام آخر، ثم بعد السياج اكتب سطرًا واحدًا: ${kindLabel}: ${p.title}.
- الصيغة داخل السياج إلزامية وفيها الوصلات من الأب إلى كل فرع، لا تكتفِ بقائمة عقد منفصلة:
{"title":"${p.title}","nodes":[{"id":"1","name":"الاسم كما في النتيجة","role":"الدور"}],"links":[{"source":"1","target":"2","label":""}]}
أسماء العقد قصيرة حرفيًا كما في النتيجة، وحقل role يبيّن دور كل عقدة بحسب نوع الشجرة (جذر، قول، قائل، دليل، نوع، قسم، راوٍ، طبقة، تعريف، سبب، نتيجة...).`;
}

function startSmartTree() {
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = smartTreeSourceMessage(session);
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لتشجيرها');
    return;
  }
  _smartTreeMaterial = stripGraphFences(source.content).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160000);
  _smartTreeDeep = false;
  openSmartTreeModal();
  analyzeSmartTreeContent(false);
}

function openSmartTreeModal() {
  let modal = document.getElementById('smartTreeModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'smartTreeModal';
    modal.className = 'pres-modal-overlay';
    modal.innerHTML = `
      <div class="pres-modal" role="dialog" aria-modal="true">
        <div class="pres-modal-head">
          <span>🌳 تشجير ووسائط من النتيجة</span>
          <button type="button" class="pres-modal-close" onclick="closeSmartTreeModal()" aria-label="إغلاق">✕</button>
        </div>
        <div class="pres-modal-body" id="smartTreeBody"></div>
        <div class="pres-modal-foot" id="smartTreeFoot"></div>
      </div>`;
    document.body.appendChild(modal);
    modal.addEventListener('click', (e) => { if (e.target === modal) closeSmartTreeModal(); });
  }
  modal.hidden = false;
}

function closeSmartTreeModal() {
  _smartTreeToken += 1;
  const modal = document.getElementById('smartTreeModal');
  if (modal) modal.hidden = true;
}

// رجوع من أي نافذة خيارات فُتحت من المسح (تشجير مصوّر/إنشاء شرائح) إلى
// قائمة المسح نفسها: النافذة تُخفى ولا تُعاد كتابتها، فتعود المقترحات
// وتحديدات المستخدم كما تركها دون إعادة مسح ولا كلفة جديدة
function backToSmartTreeScan() {
  if (typeof closeTreeImageOptions === 'function') closeTreeImageOptions();
  if (typeof closePresentationOptions === 'function') closePresentationOptions();
  const modal = document.getElementById('smartTreeModal');
  if (modal) modal.hidden = false;
}

async function analyzeSmartTreeContent(deep) {
  _smartTreeDeep = !!deep;
  const token = ++_smartTreeToken;
  const body = document.getElementById('smartTreeBody');
  const foot = document.getElementById('smartTreeFoot');
  if (body) body.innerHTML = `<div class="smart-tree-wait"><span class="smart-tree-spinner"></span><div><b>${deep ? 'جارٍ الفحص الأعمق للمحتوى…' : 'جارٍ فحص المحتوى…'}</b><small>النموذج يمسح النتيجة فقرة فقرة ويستخرج تقسيماتها وخلافاتها وأسانيدها القابلة للتشجير، فضلاً انتظر قليلًا.</small></div></div>`;
  if (foot) foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeSmartTreeModal()">إلغاء</button>`;
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/tree-analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: _smartTreeMaterial, api_key: keys.openrouter || '', deep: !!deep }),
    });
    const data = await res.json().catch(() => ({}));
    if (token !== _smartTreeToken) return;
    if (!res.ok) throw new Error(data.detail || 'تعذر تحليل المحتوى');
    renderSmartTreeProposals(Array.isArray(data.proposals) ? data.proposals : []);
  } catch (e) {
    if (token !== _smartTreeToken) return;
    renderSmartTreeFallback(`تعذر فحص المحتوى: ${e.message || 'خطأ غير معروف'}`);
  }
}

function renderSmartTreeProposals(proposals) {
  _smartTreeProposals = proposals;
  const body = document.getElementById('smartTreeBody');
  const foot = document.getElementById('smartTreeFoot');
  if (!body || !foot) return;
  if (!proposals.length) {
    if (_smartTreeDeep) {
      body.innerHTML = `<div class="pres-opt-hint">حتى بعد الفحص الأعمق لم تظهر في هذه النتيجة بنية قابلة للتشجير بثقة (لا تقسيمات ولا خلاف ولا سند ولا ترتيب كافٍ). جرّب تشجير إجابة أغنى بالتفصيل — كأن تطلب من النموذج إجابة مفصّلة بالأنواع والأقسام والحالات — ثم أعد الضغط على «🌳 تشجير».</div>`;
      foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeSmartTreeModal()">إغلاق</button>`;
    } else {
      body.innerHTML = `<div class="pres-opt-hint">لم تظهر في الفحص الأول مقترحات كافية. جرّب «الفحص الأعمق»: يستخرج التقسيمات الضمنية من بنية النتيجة نفسها (بحسب السبب، الموضع، الحالة، الحكم...) ولو لم يصرّح النص بلفظ «أنواع».</div>`;
      foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeSmartTreeModal()">إغلاق</button><button type="button" class="btn-msg-export pres-start-btn" onclick="analyzeSmartTreeContent(true)">🔍 فحص أعمق</button>`;
    }
    return;
  }
  body.innerHTML = `<div class="pres-opt-label">وجد النموذج في النتيجة ما يمكن تشجيره — حدّد مسألة أو أكثر</div>
    <div class="smart-tree-select-row">
      <button type="button" class="btn-msg-export" id="smartTreeSelectAllBtn" onclick="smartTreeToggleAll()">☑ تحديد الكل</button>
      <span class="smart-tree-sel-count" id="smartTreeSelCount"></span>
    </div>` + proposals.map((p, i) => `
    <label class="pres-radio-card"><input type="checkbox" name="smartTreeProposal" value="${i}"${i === 0 ? ' checked' : ''} onchange="updateSmartTreeSelState()"> <span><b>${escapeHtml(p.kind_label || 'تشجير')}: ${escapeHtml(p.title || '')}</b><small>${escapeHtml(p.desc || '')}</small></span></label>`).join('');
  foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeSmartTreeModal()">إلغاء</button><button type="button" class="btn-msg-export" onclick="confirmSmartTreeImaged()">🎨 تشجير مصوّر</button><button type="button" class="btn-msg-export" onclick="confirmSmartTree()">🌳 تشجير نصي</button><button type="button" class="btn-msg-export" onclick="confirmSmartTreeVoice()">🎙️ تعليق صوتي</button><button type="button" class="btn-msg-export pres-start-btn" onclick="confirmSmartTreeSlides()">📊 إنشاء شرائح</button>`;
  updateSmartTreeSelState();
}

function smartTreeToggleAll() {
  const modal = document.getElementById('smartTreeModal');
  if (!modal) return;
  const boxes = [...modal.querySelectorAll('input[name="smartTreeProposal"]')];
  const allChecked = boxes.length > 0 && boxes.every(b => b.checked);
  boxes.forEach(b => { b.checked = !allChecked; });
  updateSmartTreeSelState();
}

function updateSmartTreeSelState() {
  const modal = document.getElementById('smartTreeModal');
  if (!modal) return;
  const boxes = [...modal.querySelectorAll('input[name="smartTreeProposal"]')];
  const checked = boxes.filter(b => b.checked).length;
  const btn = document.getElementById('smartTreeSelectAllBtn');
  if (btn) btn.textContent = (boxes.length && checked === boxes.length) ? '☐ إلغاء تحديد الكل' : '☑ تحديد الكل';
  const count = document.getElementById('smartTreeSelCount');
  if (count) count.textContent = boxes.length ? `المحدّد: ${checked} من ${boxes.length}` : '';
}

function renderSmartTreeFallback(message) {
  const body = document.getElementById('smartTreeBody');
  const foot = document.getElementById('smartTreeFoot');
  if (!body || !foot) return;
  body.innerHTML = `<div class="pres-opt-hint">${escapeHtml(message || 'تعذر التحليل')}</div>`;
  foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeSmartTreeModal()">إغلاق</button><button type="button" class="btn-msg-export" onclick="analyzeSmartTreeContent(false)">🔁 إعادة المحاولة</button>`;
}

function smartTreeSelectedProposals() {
  const modal = document.getElementById('smartTreeModal');
  if (!modal) return [];
  return [...modal.querySelectorAll('input[name="smartTreeProposal"]:checked')]
    .map(input => _smartTreeProposals[parseInt(input.value, 10)])
    .filter(Boolean);
}

function confirmSmartTree() {
  const selected = smartTreeSelectedProposals();
  if (!selected.length) {
    if (typeof showToast === 'function') showToast('حدّد مسألة واحدة على الأقل للتشجير');
    return;
  }
  closeSmartTreeModal();
  generateSmartTrees(selected);
}

function confirmSmartTreeImaged() {
  const selected = smartTreeSelectedProposals();
  if (!selected.length) {
    if (typeof showToast === 'function') showToast('حدّد مسألة واحدة على الأقل للتصوير');
    return;
  }
  closeSmartTreeModal();
  openTreeImageOptions(selected);
}

function smartTreeProgressBubble(initialText) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  const container = document.getElementById('chatMessagesContainer');
  const bubble = document.createElement('div');
  bubble.className = 'message-bubble assistant';
  bubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note"></span>
    </div>`;
  const note = bubble.querySelector('.graph-wait-note');
  note.textContent = initialText || 'جارٍ التجهيز...';
  if (container) {
    container.appendChild(bubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  return {
    session,
    set(t) { note.textContent = t; },
    remove() { if (bubble.parentNode) bubble.remove(); },
  };
}

async function confirmSmartTreeVoice() {
  const selected = smartTreeSelectedProposals();
  if (!selected.length) {
    if (typeof showToast === 'function') showToast('حدّد مسألة واحدة على الأقل للتعليق الصوتي');
    return;
  }
  closeSmartTreeModal();
  const prog = smartTreeProgressBubble(`جارٍ تجهيز التعليق الصوتي على ${selected.length} ${selected.length === 1 ? 'مسألة' : 'مسائل'}: صياغة مركّزة من المسح ثم نطقها...`);
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const focus = selected.map((p, i) => `${i + 1}. [${p.kind_label || p.kind || 'مسألة'}] ${p.title} — ${p.desc || ''}`).join('\n');
    const res = await fetch('/api/chat/audio-summary', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: _smartTreeMaterial, focus, api_key: keys.openrouter || '', tts_model: (typeof defaultModel === 'function' ? defaultModel('tts') : '') }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.audio_url) throw new Error(data.detail || 'تعذر تجهيز التعليق الصوتي');
    prog.remove();
    const session = chatSessions.find(item => item.id === activeSessionId);
    if (!session) return;
    session.messages.push({
      role: 'assistant',
      content: `🎙️ تعليق صوتي على مسائل مختارة من المسح الذكي (${selected.length}):\n` + selected.map(p => `• ${p.kind_label || 'مسألة'}: ${p.title}`).join('\n'),
      audio_summary: { url: data.audio_url, text: data.summary || '', voice: data.voice || '', title: '🎙️ تعليق صوتي — مسائل مختارة من المسح' },
      graph_kind: 'smart:voice',
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (e) {
    prog.remove();
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر تجهيز التعليق الصوتي'), 8000);
  }
}

function confirmSmartTreeSlides() {
  const selected = smartTreeSelectedProposals();
  if (!selected.length) {
    if (typeof showToast === 'function') showToast('حدّد مسألة واحدة على الأقل لإنشاء الشرائح');
    return;
  }
  closeSmartTreeModal();
  openPresentationOptions(-1, null, { proposals: selected, material: _smartTreeMaterial });
}

async function runPresentationScanJob(options, scan) {
  const prog = smartTreeProgressBubble('جارٍ بدء إنشاء الشرائح من مسائل المسح...');
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/presentation/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: scan.material, proposals: scan.proposals, api_key: keys.openrouter || '', text_mode: options.text_mode, voiceover: options.voiceover, image_model: options.image_model, tts_model: (typeof defaultModel === 'function' ? defaultModel('tts') : ''), colors: options.colors, design_mode: options.design_mode, explained_style: options.explained_style, orientation: options.orientation || 'landscape', slide_count: options.slides === 'auto' ? null : parseInt(options.slides, 10) }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.job_id) throw new Error(data.detail || 'تعذر بدء إنشاء الشرائح');
    if (typeof showToast === 'function') showToast('⏳ بدأ إنشاء الشرائح من مسائل المسح المختارة: هيكلة دقيقة بخطة المسح ثم صورة لكل شريحة...', 7000);
    const poll = async () => {
      try {
        const r = await fetch(`/api/chat/presentation/status/${data.job_id}`);
        const st = await r.json().catch(() => ({}));
        if (st.status === 'done') {
          prog.remove();
          const session = chatSessions.find(item => item.id === activeSessionId);
          if (!session) return;
          session.messages.push({
            role: 'assistant',
            content: `📊 عرض تقديمي مبني على مسائل المسح الذكي (${scan.proposals.length}):\n` + scan.proposals.map(p => `• ${p.kind_label || 'مسألة'}: ${p.title}`).join('\n'),
            presentation: {
              url: st.pptx_url,
              title: st.deck_title || '',
              slides: st.slides || 0,
              voice: options.voiceover === false ? '' : 'Algieba',
              orientation: options.orientation || 'landscape',
              created_at: new Date().toISOString(),
            },
            graph_kind: 'smart:slides',
          });
          saveChatSessions();
          renderSessionMessages(activeSessionId);
          if (typeof showToast === 'function') showToast('✅ اكتمل العرض التقديمي من المسح: نزّله أو شاركه من بطاقته', 6000);
          return;
        }
        if (st.status === 'error' || !r.ok) throw new Error(st.message || st.detail || 'تعذر إنشاء الشرائح');
        prog.set(st.message || 'جارٍ إنشاء الشرائح...');
        setTimeout(poll, 3000);
      } catch (e) {
        prog.remove();
        if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر إنشاء الشرائح'), 8000);
      }
    };
    setTimeout(poll, 1500);
  } catch (e) {
    prog.remove();
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر إنشاء الشرائح'), 8000);
  }
}

// استخراج بيانات شجرة {title, nodes, links} من ردّ فيه كتلة force3d
function extractForce3dData(reply) {
  const match = String(reply || '').match(/```\s*force3d\s*([\s\S]*?)```/i);
  if (!match) return null;
  try {
    const data = typeof parseForce3dBlock === 'function' ? parseForce3dBlock(match[1]) : JSON.parse(match[1]);
    if (data && Array.isArray(data.nodes) && Array.isArray(data.links) && data.nodes.length >= 2 && data.links.length >= 1) return data;
  } catch (e) { /* رد غير صالح */ }
  return null;
}

async function fetchOneSmartTree(p, material, ctx) {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model: ctx.model,
      provider: ctx.provider,
      api_key: ctx.keys[ctx.provider] || '',
      thinking_level: typeof currentThinkingLevel !== 'undefined' ? currentThinkingLevel : undefined,
      use_hybrid: false,
      graph_only: true,
      messages: [{ role: 'user', content: `النتيجة المراد تشجيرها:\n${material}` }],
      system_prompt: smartTreeInstruction(p),
      temperature: 0.2,
      providers: ctx.keys,
      agent_group: null,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || 'تعذر التشجير');
  const treeData = extractForce3dData(data.reply);
  if (!treeData) throw new Error('لم يُعد النموذج شجرة صالحة');
  return { title: p.title, kind: p.kind, kind_label: p.kind_label || 'تشجير', data: treeData };
}

async function generateSmartTrees(selected) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session) return;
  const material = _smartTreeMaterial || '';
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note" id="smartTreeProgress">جارٍ تشجير ${selected.length} ${selected.length === 1 ? 'مسألة' : 'مسائل'}: 0 من ${selected.length} — فضلاً انتظر</span>
    </div>`;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  const ctx = {
    model: document.getElementById('chatModelSelect')?.value || localStorage.getItem('almojtahed_active_chat_model') || 'anthropic/claude-3.7-sonnet',
    provider: localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter',
    keys: {},
  };
  try { ctx.keys = readProviderKeys(); } catch (e) { /* مفتاح الخادم */ }
  const trees = [];
  const failures = [];
  let doneCount = 0;
  const note = document.getElementById('smartTreeProgress');
  for (let start = 0; start < selected.length; start += 3) {
    const batch = selected.slice(start, start + 3);
    const settled = await Promise.allSettled(batch.map(p => fetchOneSmartTree(p, material, ctx)));
    settled.forEach((result, i) => {
      doneCount += 1;
      if (result.status === 'fulfilled') trees.push(result.value);
      else failures.push(batch[i].title + ': ' + (result.reason?.message || 'تعذر'));
    });
    if (note) note.textContent = `جارٍ تشجير ${selected.length} ${selected.length === 1 ? 'مسألة' : 'مسائل'}: ${doneCount} من ${selected.length} — فضلاً انتظر`;
  }
  if (typingBubble.parentNode) typingBubble.remove();
  if (!trees.length) {
    if (typeof showToast === 'function') showToast('❌ تعذر تشجير المسائل المحددة: ' + (failures[0] || 'خطأ غير معروف'), 8000);
    return;
  }
  session.messages.push({
    role: 'assistant',
    content: `🌳 مشجّرات مولّدة من النتيجة (${trees.length}):\n` + trees.map(t => `• ${t.kind_label}: ${t.title}`).join('\n'),
    tree_set: trees,
    graph_kind: 'smart:multi',
  });
  saveChatSessions();
  renderSessionMessages(activeSessionId);
  if (failures.length && typeof showToast === 'function') showToast(`اكتملت ${trees.length} مشجّرات، وتعذرت ${failures.length}: ${failures[0]}`, 7000);
}

// شبكة المشجّرات النصية داخل رسالة: بطاقات مصغرة تقسم المساحة، وكل بطاقة تكبر بضغط زرها
function smartTreesHtml(msg, idx) {
  const trees = Array.isArray(msg.tree_set) ? msg.tree_set : [];
  if (!trees.length) return '';
  const cols = trees.length <= 2 ? trees.length : (trees.length <= 4 ? 2 : 3);
  return `<div class="smart-trees-grid" style="--st-cols:${cols}">${trees.map((t, ti) => `
    <div class="smart-tree-card" data-smart-tree-msg="${idx}" data-smart-tree-pos="${ti}">
      <div class="smart-tree-card-head">
        <span class="smart-tree-card-title">🌳 ${escapeHtml(t.kind_label || 'تشجير')}: ${escapeHtml(t.title || '')}</span>
        <button type="button" class="btn-msg-export" onclick="expandSmartTreeCard(this)" title="تكبير هذا المشجّر بكل أدواته">⛶ تكبير</button>
      </div>
      <div class="smart-tree-card-mount"></div>
    </div>`).join('')}</div>`;
}

function mountSmartTreeCards(container, session) {
  if (!container || !session) return;
  const pendingCards = [...container.querySelectorAll('.smart-tree-card[data-smart-tree-msg]')]
    .filter(card => card.dataset.mounted !== '1');
  if (!pendingCards.length) return;
  const mountOneCard = (card) => {
    const msg = session.messages[parseInt(card.dataset.smartTreeMsg, 10)];
    const tree = msg && Array.isArray(msg.tree_set) ? msg.tree_set[parseInt(card.dataset.smartTreePos, 10)] : null;
    const mount = card.querySelector('.smart-tree-card-mount');
    if (!tree || !mount) return;
    if (typeof mountCytoscape !== 'function' || !window.cytoscape) {
      // لا تختم البطاقة هنا: المحرك قد يكون في طريقه (تحميل كسول) فتُعاد المحاولة عند وصوله
      mount.innerHTML = '<div class="smart-tree-card-fallback">جارٍ تحميل محرك الرسم…</div>';
      return;
    }
    card.dataset.mounted = '1';
    const wrapper = document.createElement('div');
    wrapper.className = 'force3d-render-wrapper isnad-render-wrapper smart-tree-force';
    const title = tree.data.title || tree.title || 'مشجّر';
    // مغلّف الرسم الكامل الأصلي بأدواته كلها (مثال، خط، حجم، مقاس، خلفية، لقطة، كود) —
    // تُخفى بصريًا في الوضع المصغّر وتظهر عند التكبير، فيعمل التكبير بأدوات التشجير المعتادة
    wrapper.innerHTML = `
        <div class="isnad-render-header">
          <div class="isnad-render-title">
            <span>🌳</span>
            <span>${escapeHtml(title)}</span>
          </div>
          <div class="force3d-tools">
            <button type="button" class="btn-chart-type" data-force3d-lib="cytoscape" style="background:var(--accent-clay);color:#fff">تشجير</button>
            <button type="button" class="btn-chart-type" data-force3d-lib="g6">تشجير مفرغ</button>
            <button type="button" class="btn-chart-type" data-force3d-share="1" title="مشاركة"><span>مشاركة</span></button>
            <button type="button" class="btn-chart-type" onclick="publishSmartTreeCard(this)" title="نشر لقطة هذا المشجّر في مواقع التواصل">📤 نشر</button>
            <label class="force3d-example-label">
              <span>المثال</span>
              <select data-force3d-example dir="rtl">${force3dExampleOptions('tree')}</select>
            </label>
            <label class="force3d-example-label">
              <span>الخط</span>
              <select data-force3d-font dir="rtl">${FORCE3D_FONTS.map(([name, label]) => `<option value="${force3dEscape(name)}"${name === 'Amiri' ? ' selected' : ''}>${force3dEscape(label)}</option>`).join('')}</select>
            </label>
            <label class="force3d-example-label">
              <span>الحجم</span>
              <select data-force3d-size dir="rtl">${[12, 14, 16, 18, 20, 24, 28, 32].map((size) => `<option value="${size}"${size === 16 ? ' selected' : ''}>${size}</option>`).join('')}</select>
            </label>
            <label class="force3d-example-label">
              <span>المقاس</span>
              <select data-force3d-weight dir="rtl">
                <option value="300">نحيف</option>
                <option value="400">عادي</option>
                <option value="500">متوسط</option>
                <option value="700" selected>عريض</option>
                <option value="800">ثقيل</option>
              </select>
            </label>
            <label class="force3d-example-label">
              <span>الخلفية</span>
              <select data-force3d-bg dir="rtl">${FORCE3D_BACKGROUNDS.map(([color, label]) => `<option value="${color}" style="background:${color}"${color === '#f7f3ec' ? ' selected' : ''}>${force3dEscape(label)}</option>`).join('')}</select>
            </label>
            <button type="button" class="btn-chart-type" data-force3d-fit="1">ملاءمة</button>
            <button type="button" class="btn-chart-type" data-force3d-reset="1">إعادة</button>
            <button type="button" class="btn-chart-type force3d-shot" data-force3d-shot="1" title="لقطة للمشجر"><span>لقطة</span></button>
            <button type="button" class="btn-chart-type" data-force3d-expand="1">تكبير</button>
            <button type="button" class="btn-chart-type force3d-close" data-force3d-close="1">إغلاق</button>
            <button type="button" class="btn-chart-type" data-force3d-code="1">الكود</button>
          </div>
        </div>
        <div class="force3d-stage"></div>
        <div class="force3d-stage force3d-g6" hidden></div>
        <div class="force3d-detail"></div>
        <div class="force3d-code" hidden><pre><code class="language-force3d">${escapeHtml(JSON.stringify(tree.data, null, 2))}</code></pre></div>`;
    mount.appendChild(wrapper);
    try {
      mountCytoscape(wrapper, tree.data, 'tree');
    } catch (e) {
      mount.innerHTML = '<div class="smart-tree-card-fallback">تعذر رسم هذا المشجّر</div>';
    }
  };
  if (typeof mountCytoscape === 'function' && window.cytoscape) {
    pendingCards.forEach(mountOneCard);
    return;
  }
  // محرك الرسم (Cytoscape) يُحمَّل كسولًا عند أول رسم خطي؛ بطاقات المشجّرات قد
  // تصل قبله (بدء بارد عند فتح التطبيق على الجلسة مباشرة) — اطلب تحميله الآن
  // ولا تعرض «تعذر التحميل» إلا إذا فشل التحميل فعليًا، ثم ركّب البطاقات
  pendingCards.forEach(mountOneCard);
  if (typeof ensureCytoscape === 'function') {
    ensureCytoscape()
      .then(() => pendingCards.forEach(mountOneCard))
      .catch(() => pendingCards.forEach(card => {
        if (card.dataset.mounted === '1') return;
        const m = card.querySelector('.smart-tree-card-mount');
        if (m) m.innerHTML = '<div class="smart-tree-card-fallback">تعذر تحميل محرك الرسم</div>';
      }));
  }
}

function expandSmartTreeCard(btn) {
  const card = btn.closest('.smart-tree-card');
  const wrapper = card && card.querySelector('.force3d-render-wrapper');
  if (wrapper && typeof setForce3dExpanded === 'function') setForce3dExpanded(wrapper, true);
}

// ===== التشجير المصوّر: خيارات رسم (كنافذة العرض) ثم وظيفة خادمية ترسم صورة شرحية لكل مسألة =====
const TREE_IMG_OPTIONS_KEY = 'almujtahed_tree_image_options_v1';
let _treeImageSelected = [];

function loadTreeImageOptions() {
  const dflt = { image_model: (typeof defaultModel === 'function' ? defaultModel('image') : 'gpt54'), explained_style: 'photos', orientation: 'landscape', colors: { mode: 'default', img: [{ hex: '#16324a', pct: 60 }, { hex: '#2e7d74', pct: 25 }, { hex: '#e2725b', pct: 15 }] } };
  try {
    const pres = loadPresentationOptions();
    if (pres) {
      dflt.explained_style = pres.explained_style || dflt.explained_style;
      if (pres.orientation === 'portrait') dflt.orientation = 'portrait';
      if (pres.colors) {
        dflt.colors.mode = pres.colors.mode || 'default';
        if (Array.isArray(pres.colors.img)) dflt.colors.img = dflt.colors.img.map((c, i) => ({ hex: (pres.colors.img[i] && pres.colors.img[i].hex) || c.hex, pct: (pres.colors.img[i] && pres.colors.img[i].pct) || c.pct }));
      }
    }
  } catch (e) { /* بذرة من العرض */ }
  try {
    const p = JSON.parse(localStorage.getItem(TREE_IMG_OPTIONS_KEY) || 'null');
    if (p) {
      if (p.explained_style === 'icons') dflt.explained_style = 'icons';
      if (p.orientation === 'portrait') dflt.orientation = 'portrait'; else if (p.orientation === 'landscape') dflt.orientation = 'landscape';
      if (p.colors) {
        if (p.colors.mode === 'custom') dflt.colors.mode = 'custom'; else if (p.colors.mode === 'default') dflt.colors.mode = 'default';
        if (Array.isArray(p.colors.img)) dflt.colors.img = dflt.colors.img.map((c, i) => ({ hex: (p.colors.img[i] && p.colors.img[i].hex) || c.hex, pct: (p.colors.img[i] && p.colors.img[i].pct) || c.pct }));
      }
    }
  } catch (e) { /* بذرة افتراضية */ }
  return dflt;
}

function saveTreeImageOptions(opts) {
  try { localStorage.setItem(TREE_IMG_OPTIONS_KEY, JSON.stringify(opts)); } catch (e) {}
}

function openTreeImageOptions(selected) {
  _treeImageSelected = selected;
  let modal = document.getElementById('treeImageOptionsModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'treeImageOptionsModal';
    modal.className = 'pres-modal-overlay';
    modal.innerHTML = `
      <div class="pres-modal" role="dialog" aria-modal="true">
        <div class="pres-modal-head">
          <span>🎨 خيارات التشجير المصوّر</span>
          <button type="button" class="pres-modal-close" onclick="closeTreeImageOptions()" aria-label="إغلاق">✕</button>
        </div>
        <div class="pres-modal-body">
          <div class="pres-opt-label">المسائل التي ستُرسم صورة شرحية لكل منها (<span id="treeImgCount"></span>)</div>
          <div class="pres-opt-hint" id="treeImgTitles"></div>
          <div class="pres-opt-hint">نموذج رسم الصور يُضبط من «النماذج الافتراضية» في إعدادات المنظومة.</div>
          <div class="pres-opt-label">أسلوب الرسم الشرحي</div>
          <label class="pres-radio-card"><input type="radio" name="treeImgStyle" value="photos"> <span><b>📷 بصور حقيقية</b><small>صور فوتوغرافية حقيقية مصغرة داخل عقد الرسم الشرحي توضح كل عنصر</small></span></label>
          <label class="pres-radio-card"><input type="radio" name="treeImgStyle" value="icons"> <span><b>🔷 بأيقونات</b><small>أيقونات ورموز مسطحة بسيطة داخل العقد بدل الصور — رسم أنظف وأخف</small></span></label>
          <div class="pres-opt-label">اتجاه الصورة</div>
          <select id="treeImgOrientation" class="pres-select">
            <option value="landscape">🖥️ أفقي — للشاشات العريضة</option>
            <option value="portrait">📱 طولي — للجوال ومنصات التواصل</option>
          </select>
          <div class="pres-opt-label">ألوان الرسم</div>
          <label class="pres-radio-card"><input type="radio" name="treeImgColorsMode" value="default"> <span><b>الألوان الافتراضية</b><small>هوية المغني الهادئة المعتمدة</small></span></label>
          <label class="pres-radio-card"><input type="radio" name="treeImgColorsMode" value="custom"> <span><b>ألوان مخصصة</b><small>ثلاثة ألوان لصورة الشرح بنسب سيادة</small></span></label>
          <div id="treeImgCustomColors" class="pres-custom-colors" hidden>
            ${[0, 1, 2].map(i => `<div class="pres-color-row"><span class="pres-color-name">لون ${['رئيسي', 'ثانوي', 'لمسة'][i]}</span><input type="color" id="treeImgColor${i}"><input type="number" id="treeImgPct${i}" class="pres-pct" min="0" max="100" step="5"><span>٪</span></div>`).join('')}
          </div>
        </div>
        <div class="pres-modal-foot">
          <button type="button" class="btn-msg-export" onclick="backToSmartTreeScan()">↩ رجوع إلى قائمة المسح</button>
          <button type="button" class="btn-msg-export" onclick="closeTreeImageOptions()">إلغاء</button>
          <button type="button" class="btn-msg-export pres-start-btn" onclick="confirmTreeImageOptions()">🎨 بدء الإنشاء</button>
        </div>
      </div>`;
    document.body.appendChild(modal);
    modal.addEventListener('click', (e) => { if (e.target === modal) closeTreeImageOptions(); });
    modal.querySelectorAll('input[name="treeImgColorsMode"]').forEach(r => r.addEventListener('change', syncTreeImgCustomColorsVisibility));
  }
  const opts = loadTreeImageOptions();
  modal.querySelector('#treeImgCount').textContent = String(selected.length);
  modal.querySelector('#treeImgTitles').textContent = selected.map(p => `${p.kind_label || 'تشجير'}: ${p.title}`).join(' • ');
  const orientSel = modal.querySelector('#treeImgOrientation');
  if (orientSel) orientSel.value = opts.orientation === 'portrait' ? 'portrait' : 'landscape';
  modal.querySelector(`input[name="treeImgStyle"][value="${opts.explained_style}"]`).checked = true;
  modal.querySelector(`input[name="treeImgColorsMode"][value="${opts.colors.mode}"]`).checked = true;
  opts.colors.img.forEach((c, i) => {
    modal.querySelector(`#treeImgColor${i}`).value = c.hex;
    modal.querySelector(`#treeImgPct${i}`).value = c.pct;
  });
  syncTreeImgCustomColorsVisibility();
  modal.hidden = false;
}

function syncTreeImgCustomColorsVisibility() {
  const modal = document.getElementById('treeImageOptionsModal');
  if (!modal) return;
  const checked = modal.querySelector('input[name="treeImgColorsMode"]:checked');
  const box = modal.querySelector('#treeImgCustomColors');
  if (box) box.hidden = !(checked && checked.value === 'custom');
}

function closeTreeImageOptions() {
  const modal = document.getElementById('treeImageOptionsModal');
  if (modal) modal.hidden = true;
}

function confirmTreeImageOptions() {
  const modal = document.getElementById('treeImageOptionsModal');
  if (!modal) return;
  const hex = (v, fb) => (/^#[0-9a-fA-F]{6}$/.test(v || '') ? v : fb);
  const options = {
    image_model: (typeof defaultModel === 'function' ? defaultModel('image') : 'gpt54'),
    orientation: (modal.querySelector('#treeImgOrientation') || {}).value === 'portrait' ? 'portrait' : 'landscape',
    explained_style: modal.querySelector('input[name="treeImgStyle"]:checked').value === 'icons' ? 'icons' : 'photos',
    colors: {
      mode: modal.querySelector('input[name="treeImgColorsMode"]:checked').value === 'custom' ? 'custom' : 'default',
      img: [0, 1, 2].map(i => ({ hex: hex(modal.querySelector(`#treeImgColor${i}`).value, '#16324a'), pct: Math.max(0, Math.min(100, parseInt(modal.querySelector(`#treeImgPct${i}`).value, 10) || 0)) })),
    },
  };
  saveTreeImageOptions(options);
  closeTreeImageOptions();
  runTreeImageJob(_treeImageSelected, options);
}

async function runTreeImageJob(selected, options) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session) return;
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note" id="treeImageProgress">جارٍ بدء رسم ${selected.length} ${selected.length === 1 ? 'صورة شرحية' : 'صور شرحية'}...</span>
    </div>`;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  const note = document.getElementById('treeImageProgress');
  const setNote = t => { if (note) note.textContent = t; };
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/tree-image/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ proposals: selected, material: (typeof stripGraphFences === 'function' ? stripGraphFences((smartTreeSourceMessage(session) || {}).content || '') : '').slice(0, 12000), api_key: keys.openrouter || '', image_model: options.image_model, explained_style: options.explained_style, orientation: options.orientation || 'landscape', colors: options.colors }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.job_id) throw new Error(data.detail || 'تعذر بدء التشجير المصور');
    const poll = async () => {
      try {
        const r = await fetch(`/api/chat/tree-image/status/${data.job_id}`);
        const st = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(st.detail || 'تعذر متابعة الرسم');
        if (st.status === 'done') {
          if (typingBubble.parentNode) typingBubble.remove();
          const images = Array.isArray(st.images) ? st.images : [];
          if (!images.length) throw new Error('لم تُرسم أي صورة');
          session.messages.push({
            role: 'assistant',
            content: `🎨 مشجّرات مصوّرة مولّدة من النتيجة (${images.length}):\n` + images.map(im => `• ${im.kind_label}: ${im.title}`).join('\n'),
            tree_images: images,
            graph_kind: 'smart:imaged',
          });
          saveChatSessions();
          renderSessionMessages(activeSessionId);
          if (st.errors && st.errors.length && typeof showToast === 'function') showToast(`اكتملت ${images.length} صور، وتعذرت ${st.errors.length} مسائل`, 7000);
          return;
        }
        if (st.status === 'error') throw new Error(st.message || 'تعذر التشجير المصور');
        setNote(st.message || 'جارٍ رسم الصور الشرحية...');
        setTimeout(poll, 3000);
      } catch (e) {
        if (typingBubble.parentNode) typingBubble.remove();
        if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر التشجير المصور'), 8000);
      }
    };
    setTimeout(poll, 1500);
  } catch (e) {
    if (typingBubble.parentNode) typingBubble.remove();
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر التشجير المصور'), 8000);
  }
}

function chatMediaHtml(msg) {
  const media = msg && msg.media;
  if (!media || !media.url) return '';
  const url = escapeHtml(media.url);
  if (media.kind === 'video') {
    return `<div class="chat-media-view"><video controls playsinline preload="metadata" src="${url}"></video></div>`;
  }
  return `<div class="chat-media-view"><img src="${url}" alt="صورة مولّدة" loading="lazy" onclick="zoomTreeImage('${url}', this)"></div>`;
}

// شبكة المشجّرات المصوّرة داخل رسالة: صور مصغرة تقسم المساحة، والضغط على أي صورة يكبّرها ملء الشاشة
function treeImagesHtml(msg, idx) {
  const images = Array.isArray(msg.tree_images) ? msg.tree_images : [];
  if (!images.length) return '';
  const cols = images.length <= 2 ? images.length : (images.length <= 4 ? 2 : 3);
  return `<div class="smart-trees-grid" style="--st-cols:${cols}">${images.map((im, ti) => `
    <div class="smart-tree-card">
      <div class="smart-tree-card-head">
        <span class="smart-tree-card-title">🎨 ${escapeHtml(im.kind_label || 'تشجير مصور')}: ${escapeHtml(im.title || '')}</span>
        <button type="button" class="btn-msg-export" onclick="zoomTreeImage('${escapeHtml(im.url)}', this)" title="تكبير الصورة">⛶ تكبير</button>
      </div>
      <img class="smart-tree-img" src="${escapeHtml(im.url)}" alt="${escapeHtml(im.title || '')}" loading="lazy" onclick="zoomTreeImage('${escapeHtml(im.url)}', this)">
    </div>`).join('')}</div>`;
}

let _treeZoomImage = { url: '', title: '' };

function zoomTreeImage(url, el) {
  let overlay = document.getElementById('treeImageZoomOverlay');
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'treeImageZoomOverlay';
    overlay.className = 'tree-img-zoom';
    overlay.innerHTML = `
      <div class="tree-img-zoom-box">
        <div class="tree-img-zoom-head">
          <span id="treeImageZoomTitle"></span>
          <span class="tree-img-zoom-actions">
            <button type="button" class="btn-msg-export" onclick="shareTreeImage()">🔗 مشاركة</button>
            <button type="button" class="btn-msg-export" onclick="downloadTreeImage()">⬇ تحميل</button>
            <button type="button" class="btn-msg-export" onclick="publishTreeImage()">📤 نشر</button>
            <button type="button" class="pres-modal-close" onclick="closeTreeImageZoom()" aria-label="إغلاق">✕</button>
          </span>
        </div>
        <img id="treeImageZoomImg" alt="مشجّر مصوّر مكبّر">
      </div>`;
    document.body.appendChild(overlay);
    overlay.addEventListener('click', (e) => { if (e.target === overlay) closeTreeImageZoom(); });
  }
  const card = el ? el.closest('.smart-tree-card') : null;
  const title = card ? (card.querySelector('.smart-tree-card-title')?.textContent || '').trim() : '';
  _treeZoomImage = { url: url || '', title };
  const titleEl = document.getElementById('treeImageZoomTitle');
  if (titleEl) titleEl.textContent = title;
  const img = document.getElementById('treeImageZoomImg');
  if (img) img.src = url;
  overlay.hidden = false;
}

async function shareTreeImage() {
  const { url, title } = _treeZoomImage;
  if (!url) return;
  try {
    const blob = await (await fetch(url)).blob();
    const file = new File([blob], 'مشجر-مصور.png', { type: blob.type || 'image/png' });
    if (typeof navigator.share === 'function' && (typeof navigator.canShare !== 'function' || navigator.canShare({ files: [file] }))) {
      await navigator.share({ files: [file], title: title || 'مشجّر مصوّر' });
      return;
    }
    throw new Error('no-share');
  } catch (e) {
    if (e && e.name === 'AbortError') return;
    try {
      await navigator.clipboard.writeText(new URL(url, location.href).href);
      if (typeof showToast === 'function') showToast('نُسخ رابط الصورة — الصقه حيث تريد مشاركته');
    } catch (_) {
      downloadTreeImage();
    }
  }
}

function downloadTreeImage() {
  const { url, title } = _treeZoomImage;
  if (!url) return;
  const a = document.createElement('a');
  a.href = url;
  a.download = (title || 'مشجر-مصور').replace(/[\\/:*?"<>|]/g, ' ').trim().slice(0, 80) + '.jpg';
  document.body.appendChild(a);
  a.click();
  a.remove();
}

function publishTreeImage() {
  const { url, title } = _treeZoomImage;
  if (!url) return;
  closeTreeImageZoom();
  if (typeof window.openDesignImagePublish === 'function') window.openDesignImagePublish(url, title || '');
  else if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
}

async function publishSmartTreeCard(btn) {
  const wrapper = btn ? btn.closest('.force3d-render-wrapper') : null;
  if (!wrapper) return;
  if (typeof captureForce3dImage !== 'function') {
    if (typeof showToast === 'function') showToast('أداة اللقطة غير جاهزة — حدّث الصفحة');
    return;
  }
  const title = (wrapper.querySelector('.isnad-render-title')?.textContent || 'مشجّر').trim();
  const old = btn.textContent;
  btn.disabled = true;
  btn.textContent = '⏳ تجهيز…';
  try {
    const blob = await captureForce3dImage(wrapper);
    if (!blob || blob.size < 80) throw new Error('تعذر التقاط صورة المشجّر');
    const fd = new FormData();
    fd.append('file', blob, 'tree.png');
    const res = await fetch('/api/chat/upload', { method: 'POST', body: fd });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.file_url) throw new Error(data.error || 'تعذر رفع لقطة المشجّر');
    if (typeof window.openDesignImagePublish === 'function') window.openDesignImagePublish(data.file_url, title);
    else if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
  } catch (e) {
    if (typeof showToast === 'function') showToast('❌ ' + (e.message || 'تعذر تجهيز النشر'), 7000);
  } finally {
    btn.disabled = false;
    btn.textContent = old;
  }
}

function closeTreeImageZoom() {
  const overlay = document.getElementById('treeImageZoomOverlay');
  if (overlay) overlay.hidden = true;
}

window.closeTreeImageOptions = closeTreeImageOptions;
window.confirmTreeImageOptions = confirmTreeImageOptions;
window.zoomTreeImage = zoomTreeImage;
window.closeTreeImageZoom = closeTreeImageZoom;
window.shareTreeImage = shareTreeImage;
window.downloadTreeImage = downloadTreeImage;
window.publishTreeImage = publishTreeImage;
window.publishSmartTreeCard = publishSmartTreeCard;
window.smartTreeToggleAll = smartTreeToggleAll;
window.updateSmartTreeSelState = updateSmartTreeSelState;
window.confirmSmartTreeVoice = confirmSmartTreeVoice;
window.confirmSmartTreeSlides = confirmSmartTreeSlides;

window.startSmartTree = startSmartTree;
window.closeSmartTreeModal = closeSmartTreeModal;
window.confirmSmartTree = confirmSmartTree;
window.confirmSmartTreeImaged = confirmSmartTreeImaged;
window.analyzeSmartTreeContent = analyzeSmartTreeContent;
window.expandSmartTreeCard = expandSmartTreeCard;

function tableInstruction() {
  return `جدول النتيجة السابقة فقط.
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، ولا تضف شاهداً ليس في النتيجة.
لا تكتب شرحاً قبل الجدول ولا شجرة.
أخرج جداول ماركداون فقط، بأعمدة تناسب أبواب النتيجة: القول، والدليل، والمصدر إن ذُكر.
لا تضع علامة اقتباس داخل الخلايا، وأغلق كل جدول كاملاً.`;
}

async function requestChatTable() {
  if (chatGraphBusy) return;
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = session && [...session.messages].reverse().find(item => item.role === 'assistant' && stripGraphFences(item.content).length > 40);
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لجدولتها');
    return;
  }

  const control = startChatRun();
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.id = 'tableTypingIndicator';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note">النموذج يقوم بالجدولة، فضلاً انتظر</span>
    </div>
  `;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }

  const material = stripGraphFences(source.content).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160000);
  const selectedModel = document.getElementById('chatModelSelect')?.value
    || localStorage.getItem('almojtahed_active_chat_model')
    || 'anthropic/claude-3.7-sonnet';
  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        chat_id: (typeof activeSessionId !== 'undefined' ? activeSessionId : null),
        model: selectedModel,
        provider: activeProvider,
        api_key: savedKeys[activeProvider] || '',
        thinking_level: currentThinkingLevel,
        use_hybrid: false,
        graph_only: false,
        table_only: true,
        messages: [{ role: 'user', content: `النتيجة المراد جدولتها:\n${material}` }],
        system_prompt: tableInstruction(),
        temperature: 0.2,
        providers: savedKeys,
        agent_group: null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'تعذر الجدولة');
    if (typingBubble.parentNode) typingBubble.remove();
    session.messages.push({
      role: 'assistant',
      content: data.reply || 'تعذر إظهار الجدول.',
      model: data.model || selectedModel,
      provider: data.provider || activeProvider,
      table_request: true
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    if (typingBubble.parentNode) typingBubble.remove();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
    } else if (typeof showToast === 'function') showToast(err.message || 'تعذر الجدولة');
  } finally {
    endChatRun();
  }
}

window.requestChatTable = requestChatTable;

function stripChartFences(text) {
  return String(text || '').replace(/```(?:echarts|islamap)[\s\S]*?```/gi, '').trim();
}

function echartInstruction(type) {
  const label = ECHART_KIND_LABELS[type] || 'الرسم';
  const fence = '```echarts';
  const kindRule = type === 'multi'
    ? 'أخرج من رسمين إلى ثلاثة إذا احتملت النتيجة أكثر من زاوية، كل رسم في كتلة ' + fence + ' مستقلة، وseries.type مختلف في كل كتلة من: bar, line, pie, scatter, radar, heatmap, tree, treemap, sunburst, sankey, funnel, gauge, graph.'
    : 'أخرج رسماً واحداً فقط عنوانه «' + label + '» في كتلة ' + fence + ' واحدة، وseries.type يساوي ' + type + '.';
  return `${kindRule}
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء.
لا تضف رقماً ولا اسماً ليس في النتيجة، ولا تنسخ مثالاً جاهزاً.
ممنوع منعًا باتًا: دوال جافاسكربت (function أو أسهم =>) ووسوم HTML في أي موضع، فالناتج JSON نقي يصلح لـ JSON.parse كما هو، وبقوالب نصية مثل "{b}: {c}" عند الحاجة.
لا تكتب أي كلمة خارج كتل echarts.
كل كتلة خيار Apache ECharts صالح فيه title.text بالعربية وseries.`;
}

async function requestChatEcharts(type) {
  if (chatGraphBusy) return;
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = session && [...session.messages].reverse().find(item => item.role === 'assistant' && !item.chart_kind && !item.map_kind && stripChartFences(item.content).length > 40);
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لرسمها');
    return;
  }
  const control = startChatRun();
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="graph-wait-note">جارٍ الرسم، فضلاً انتظر</span>
    </div>
  `;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  const material = stripChartFences(source.content).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160000);
  const selectedModel = document.getElementById('chatModelSelect')?.value
    || localStorage.getItem('almojtahed_active_chat_model')
    || 'anthropic/claude-3.7-sonnet';
  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}
  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        model: selectedModel,
        provider: activeProvider,
        api_key: savedKeys[activeProvider] || '',
        thinking_level: currentThinkingLevel,
        use_hybrid: false,
        graph_only: true,
        messages: [{ role: 'user', content: `النتيجة المراد رسمها:\n${material}` }],
        system_prompt: echartInstruction(type),
        temperature: 0.2,
        providers: savedKeys,
        agent_group: null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'تعذر الرسم');
    if (typingBubble.parentNode) typingBubble.remove();
    session.messages.push({
      role: 'assistant',
      content: data.reply || 'تعذر إظهار الرسم.',
      model: data.model || selectedModel,
      provider: data.provider || activeProvider,
      chart_kind: type
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    if (typingBubble.parentNode) typingBubble.remove();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
    } else if (typeof showToast === 'function') showToast(err.message || 'تعذر الرسم');
  } finally {
    endChatRun();
  }
}

function insertEchartKind(select) {
  const type = select.value;
  select.value = '';
  select.dispatchEvent(new CustomEvent('theme-select-sync'));
  if (!type) return;
  requestChatEcharts(type);
}

window.insertEchartKind = insertEchartKind;
window.requestChatEcharts = requestChatEcharts;

// ===== مسح ذكي للبيانات: النموذج يفحص النتيجة ويقترح رسومًا من أرقامها (نسب ومؤشرات)
// أو جداول من بنيتها، والمستخدم يحدّد ما يُنشأ — بدل الرسم والجدولة الكلاسيكيين =====
let _dataScanToken = 0;
let _dataScanMode = 'charts';
let _dataScanProposals = [];
let _dataScanMaterial = '';

function startDataScan(mode) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = (typeof smartTreeSourceMessage === 'function') ? smartTreeSourceMessage(session) : null;
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لمسح بياناتها');
    return;
  }
  _dataScanMaterial = stripChartFences(stripGraphFences(source.content)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160000);
  _dataScanMode = mode === 'tables' ? 'tables' : (mode === 'charts3d' ? 'charts3d' : 'charts');
  openDataScanModal();
  analyzeDataContent();
}

window.startDataScan = startDataScan;

function openDataScanModal() {
  let modal = document.getElementById('dataScanModal');
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'dataScanModal';
    modal.className = 'pres-modal-overlay';
    modal.innerHTML = `
      <div class="pres-modal" role="dialog" aria-modal="true">
        <div class="pres-modal-head">
          <span id="dataScanTitle">📊 مسح ذكي للبيانات</span>
          <button type="button" class="pres-modal-close" onclick="closeDataScanModal()" aria-label="إغلاق">✕</button>
        </div>
        <div class="pres-modal-body" id="dataScanBody"></div>
        <div class="pres-modal-foot" id="dataScanFoot"></div>
      </div>`;
    document.body.appendChild(modal);
    modal.addEventListener('click', (e) => { if (e.target === modal) closeDataScanModal(); });
  }
  modal.querySelector('#dataScanTitle').textContent = _dataScanMode === 'charts3d'
    ? '🧊 رسوم ثلاثية الأبعاد — مسح ذكي (ECharts GL)'
    : (_dataScanMode === 'charts'
      ? '📊 رسوم بيانية — مسح ذكي للأرقام والنسب والمؤشرات'
      : '📋 جدولة — مسح ذكي للبنية القابلة للجدولة');
  modal.hidden = false;
}

function closeDataScanModal() {
  _dataScanToken += 1;
  const modal = document.getElementById('dataScanModal');
  if (modal) modal.hidden = true;
}

async function analyzeDataContent() {
  const token = ++_dataScanToken;
  const body = document.getElementById('dataScanBody');
  const foot = document.getElementById('dataScanFoot');
  const charts = _dataScanMode !== 'tables';
  if (body) body.innerHTML = `<div class="smart-tree-wait"><span class="smart-tree-spinner"></span><div><b>جارٍ مسح المحتوى…</b><small>${_dataScanMode === 'charts3d' ? 'النموذج يبحث في النتيجة عن توزيعات ثنائية المحور وثلاثيات عددية تصلح تمثيلًا ثلاثيًا يُدار بالفأرة، فضلًا انتظر قليلًا.' : (charts ? 'النموذج يجمع أعداد النتيجة وتوزيعاتها ويحسب نسبها ويقترح رسومها ومؤشراتها، فضلًا انتظر قليلًا.' : 'النموذج يستخرج مقارنات النتيجة وقوائمها ذات الخصائص المتكررة ويقترح جداولها، فضلًا انتظر قليلًا.')}</small></div></div>`;
  if (foot) foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeDataScanModal()">إلغاء</button>`;
  try {
    const keys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
    const res = await fetch('/api/chat/data-analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: _dataScanMaterial, api_key: keys.openrouter || '', mode: _dataScanMode }),
    });
    const data = await res.json().catch(() => ({}));
    if (token !== _dataScanToken) return;
    if (!res.ok) throw new Error(data.detail || 'تعذر مسح المحتوى');
    renderDataProposals(Array.isArray(data.proposals) ? data.proposals : []);
  } catch (e) {
    if (token !== _dataScanToken) return;
    const b = document.getElementById('dataScanBody');
    const f = document.getElementById('dataScanFoot');
    if (b) b.innerHTML = `<div class="pres-opt-hint">تعذر مسح المحتوى: ${escapeHtml(e.message || 'خطأ غير معروف')}</div>`;
    if (f) f.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeDataScanModal()">إغلاق</button><button type="button" class="btn-msg-export" onclick="analyzeDataContent()">🔁 إعادة المحاولة</button>`;
  }
}

function renderDataProposals(proposals) {
  _dataScanProposals = proposals;
  const body = document.getElementById('dataScanBody');
  const foot = document.getElementById('dataScanFoot');
  if (!body || !foot) return;
  const charts = _dataScanMode !== 'tables';
  if (!proposals.length) {
    body.innerHTML = `<div class="pres-opt-hint">${_dataScanMode === 'charts3d'
      ? 'لم يجد المسح في هذه النتيجة توزيعًا ثنائي المحور ولا ثلاثيات عددية تصلح تمثيلًا ثلاثيًا. الرسم ثلاثي الأبعاد يحتاج بيانات على محورين معًا (كشيوخ موزعين على بلدان وعصور، أو قيم بين صفوف وأعمدة) — والتوزيعات أحادية المحور مكانها زر «📊 رسوم بيانية» المسطحة.'
      : (charts
        ? 'لم يجد المسح في هذه النتيجة أعدادًا قابلة للتوزيع أو المقارنة أو الاشتقاق النسبي. الرسوم البيانية تحتاج مادة عددية: توزيعات على بلدان أو طبقات أو مذاهب، أو مقارنات مقادير، أو تسلسلات زمنية بأعداد — اطلب من النموذج إجابة غنية بالأعداد الموزعة ثم أعد المسح.'
        : 'لم يجد المسح في هذه النتيجة بنية قابلة للجدولة بثقة (لا مقارنات ببنود متقابلة ولا قوائم ذات خصائص متكررة). جرّب جدولة إجابة فيها أقوال ومذاهب وأدلة أو رواة بخصائصهم.')}</div>`;
    foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeDataScanModal()">إغلاق</button>`;
    return;
  }
  body.innerHTML = `<div class="pres-opt-label">${_dataScanMode === 'charts3d' ? 'وجد النموذج بيانات تصلح تمثيلًا ثلاثيًا يُدار بالفأرة — حدّد رسمًا أو أكثر' : (charts ? 'وجد النموذج في النتيجة بيانات قابلة للرسم — حدّد رسمًا أو أكثر' : 'وجد النموذج في النتيجة بنى قابلة للجدولة — حدّد جدولًا أو أكثر')}</div>
    <div class="smart-tree-select-row">
      <button type="button" class="btn-msg-export" id="dataScanSelectAllBtn" onclick="dataScanToggleAll()">☑ تحديد الكل</button>
      <span class="smart-tree-sel-count" id="dataScanSelCount"></span>
    </div>` + proposals.map((p, i) => `
    <label class="pres-radio-card"><input type="checkbox" name="dataScanProposal" value="${i}"${i === 0 ? ' checked' : ''} onchange="updateDataScanSelState()"> <span><b>${escapeHtml(p.kind_label || '')}: ${escapeHtml(p.title || '')}</b><small>${escapeHtml(p.columns ? `الأعمدة: ${p.columns} — ` : '')}${escapeHtml(p.desc || '')}</small></span></label>`).join('');
  foot.innerHTML = `<button type="button" class="btn-msg-export" onclick="closeDataScanModal()">إلغاء</button><button type="button" class="btn-msg-export pres-start-btn" onclick="confirmDataScan()">${_dataScanMode === 'charts3d' ? '🧊 إنشاء الرسوم ثلاثية الأبعاد' : (charts ? '📊 إنشاء الرسوم المحددة' : '📋 إنشاء الجداول المحددة')}</button>`;
  updateDataScanSelState();
}

function dataScanToggleAll() {
  const modal = document.getElementById('dataScanModal');
  if (!modal) return;
  const boxes = [...modal.querySelectorAll('input[name="dataScanProposal"]')];
  const allChecked = boxes.length > 0 && boxes.every(b => b.checked);
  boxes.forEach(b => { b.checked = !allChecked; });
  updateDataScanSelState();
}

function updateDataScanSelState() {
  const modal = document.getElementById('dataScanModal');
  if (!modal) return;
  const boxes = [...modal.querySelectorAll('input[name="dataScanProposal"]')];
  const checked = boxes.filter(b => b.checked).length;
  const btn = document.getElementById('dataScanSelectAllBtn');
  if (btn) btn.textContent = (boxes.length && checked === boxes.length) ? '☐ إلغاء تحديد الكل' : '☑ تحديد الكل';
  const count = document.getElementById('dataScanSelCount');
  if (count) count.textContent = boxes.length ? `المحدّد: ${checked} من ${boxes.length}` : '';
}

function dataScanSelectedProposals() {
  const modal = document.getElementById('dataScanModal');
  if (!modal) return [];
  return [...modal.querySelectorAll('input[name="dataScanProposal"]:checked')]
    .map(input => _dataScanProposals[parseInt(input.value, 10)])
    .filter(Boolean);
}

function chartProposalInstruction(p) {
  const label = (typeof ECHART_KIND_LABELS !== 'undefined' && ECHART_KIND_LABELS[p.chart]) || 'الرسم';
  return `أخرج رسمًا بيانيًا واحدًا فقط من نوع «${label}» (series.type = "${p.chart}") عنوانه «${p.title}»، في كتلة \`\`\`echarts واحدة فقط.
البيانات إلزامية من النتيجة الآتية وحدها، وبحسب استخراج المسح الذكي هذا حرفيًا: ${p.desc}
حوّل القيم إلى أرقام (0-9) داخل series، وأظهر في تسميات كل نقطة قيمتها ونسبتها المئوية من المجموع متى ذكرها المسح أو أمكن اشتقاقها منه (بقوالب نصية مثل "{b}: {c}" لا بدوال)، وإن ذكر المسح «مؤشر:» فاجعله في title.subtext نصًا عاديًا بلا أي وسوم HTML.
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، ولا تضف فئة ولا قيمة ليست في النتيجة أو في استخراج المسح، ولا تنسخ مثالًا جاهزًا.
ممنوع منعًا باتًا: دوال جافاسكربت (function أو أسهم =>) في أي موضع، فالناتج JSON نقي يصلح لـ JSON.parse كما هو.
لا تكتب أي كلمة خارج كتلة echarts. كل كتلة خيار Apache ECharts صالح فيه title.text بالعربية وseries.`;
}

function chart3dProposalInstruction(p) {
  return `أخرج رسمًا ثلاثي الأبعاد واحدًا فقط من نوع «${p.chart}» (ECharts GL) عنوانه «${p.title}»، في كتلة \`\`\`echarts واحدة فقط.
البنية إلزامية: كائن فيه title.text بالعربية يساوي «${p.title}»، وtooltip، وxAxis3D وyAxis3D و zAxis3D (بأسماء المحاور العربية وفئاتها كما في استخراج المسح)، وgrid3D فيه viewControl بهذه القيم حرفيًا: {"alpha": 24, "beta": 38, "distance": 210, "autoRotate": false, "rotateSensitivity": 1} حتى يُدار الرسم بالفأرة دورانًا وتقريبًا، وseries عنصر واحد type يساوي "${p.chart}" وdata ثلاثيات [x, y, z] بأرقام (0-9) وفهارس الفئات بحسب ترتيبها في المحورين، ومعها visualMap اختياري بألوان متدرجة بحسب القيمة.
البيانات إلزامية من النتيجة الآتية وحدها وبحسب استخراج المسح الذكي هذا حرفيًا (المحاور والقيم): ${p.desc}
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، ولا تضف فئة ولا قيمة ليست في النتيجة أو في استخراج المسح.
ممنوع منعًا باتًا: دوال جافاسكربت (function أو أسهم =>) ووسوم HTML في أي موضع، فالناتج JSON نقي يصلح لـ JSON.parse كما هو.
لا تكتب أي كلمة خارج كتلة echarts.`;
}

function tableProposalInstruction(p) {
  return `جدول النتيجة الآتية فقط، بحسب مقترح المسح الذكي هذا:
العنوان: ${p.title}
الأعمدة إلزامًا: ${p.columns || 'أعمدة تناسب المادة'}
الصفوف والمحتوى: ${p.desc}
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء، ولا تضف صفًا ولا شاهدًا ليس في النتيجة، وما نقص في النص لصفّ يُكتب في خليته «غير مذكور في النص».
أخرج جدول ماركداون واحدًا فقط بهذه الأعمدة، كل خلية مختصرة من النتيجة حرفيًا، بلا شرح قبل الجدول ولا بعده، ولا تضع علامة اقتباس داخل الخلايا، وأغلق الجدول كاملًا.`;
}

async function fetchOneDataItem(p, ctx) {
  const is3d = _dataScanMode === 'charts3d';
  const charts = _dataScanMode !== 'tables';
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model: ctx.model,
      provider: ctx.provider,
      api_key: ctx.keys[ctx.provider] || '',
      thinking_level: typeof currentThinkingLevel !== 'undefined' ? currentThinkingLevel : undefined,
      use_hybrid: false,
      graph_only: charts,
      table_only: !charts,
      messages: [{ role: 'user', content: `النتيجة المراد ${charts ? 'رسم بياناتها' : 'جدولتها'}:\n${_dataScanMaterial}` }],
      system_prompt: is3d ? chart3dProposalInstruction(p) : (charts ? chartProposalInstruction(p) : tableProposalInstruction(p)),
      temperature: 0.2,
      providers: ctx.keys,
      agent_group: null,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || (charts ? 'تعذر إنشاء الرسم' : 'تعذر إنشاء الجدول'));
  const reply = String(data.reply || '');
  if (charts) {
    // استخراج متسامح: سياج echarts، أو سياج json، أو كائن JSON مجرد في الرد
    const fenced = reply.match(/```\s*echarts\s*([\s\S]*?)```/i) || reply.match(/```\s*json\s*([\s\S]*?)```/i);
    let jsonText = fenced ? fenced[1].trim() : '';
    if (!jsonText) {
      const start = reply.indexOf('{');
      const end = reply.lastIndexOf('}');
      if (start >= 0 && end > start && /grid3D|"series"/.test(reply)) jsonText = reply.slice(start, end + 1).trim();
    }
    if (!jsonText) throw new Error('لم يُعد النموذج رسمًا صالحًا');
    return '```echarts\n' + jsonText + '\n```';
  }
  if (!reply.includes('|')) throw new Error('لم يُعد النموذج جدولًا صالحًا');
  return `### ${p.title}\n\n${reply.trim()}`;
}

function confirmDataScan() {
  const selected = dataScanSelectedProposals();
  if (!selected.length) {
    if (typeof showToast === 'function') showToast(_dataScanMode === 'tables' ? 'حدّد جدولًا واحدًا على الأقل' : 'حدّد رسمًا واحدًا على الأقل');
    return;
  }
  closeDataScanModal();
  generateDataItems(selected);
}

async function generateDataItems(selected) {
  const session = chatSessions.find(item => item.id === activeSessionId);
  if (!session) return;
  const charts = _dataScanMode !== 'tables';
  const prog = smartTreeProgressBubble(charts
    ? `جارٍ إنشاء ${selected.length} ${selected.length === 1 ? 'رسم بياني' : 'رسوم بيانية'} من بيانات النتيجة الممسوحة: 0 من ${selected.length}...`
    : `جارٍ إنشاء ${selected.length} ${selected.length === 1 ? 'جدول' : 'جداول'} من بنية النتيجة الممسوحة: 0 من ${selected.length}...`);
  const ctx = {
    model: document.getElementById('chatModelSelect')?.value || localStorage.getItem('almojtahed_active_chat_model') || 'anthropic/claude-3.7-sonnet',
    provider: localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter',
    keys: {},
  };
  try { ctx.keys = readProviderKeys(); } catch (e) { /* مفتاح الخادم */ }
  const parts = [];
  const failures = [];
  let doneCount = 0;
  for (let start = 0; start < selected.length; start += 3) {
    const batch = selected.slice(start, start + 3);
    const settled = await Promise.allSettled(batch.map(p => fetchOneDataItem(p, ctx)));
    settled.forEach((result, i) => {
      doneCount += 1;
      if (result.status === 'fulfilled') parts.push(result.value);
      else failures.push(batch[i].title + ': ' + (result.reason?.message || 'تعذر'));
    });
    prog.set(charts
      ? `جارٍ إنشاء الرسوم: ${doneCount} من ${selected.length}...`
      : `جارٍ إنشاء الجداول: ${doneCount} من ${selected.length}...`);
  }
  prog.remove();
  if (!parts.length) {
    if (typeof showToast === 'function') showToast('❌ تعذر الإنشاء: ' + (failures[0] || 'خطأ غير معروف'), 8000);
    return;
  }
  if (charts) {
    session.messages.push({
      role: 'assistant',
      content: parts.join('\n\n'),
      model: ctx.model,
      provider: ctx.provider,
      chart_kind: _dataScanMode === 'charts3d' ? 'smart3d' : 'smart',
    });
  } else {
    session.messages.push({
      role: 'assistant',
      content: parts.join('\n\n'),
      model: ctx.model,
      provider: ctx.provider,
      table_request: true,
    });
  }
  saveChatSessions();
  renderSessionMessages(activeSessionId);
  if (failures.length && typeof showToast === 'function') showToast(`اكتملت ${parts.length}، وتعذرت ${failures.length}: ${failures[0]}`, 7000);
}

const ISLAMAP_KIND_LABELS = {
  distribution: 'توزيع جغرافي',
  madhhab: 'توزيع جغرافي',
  cities: 'مدن ومراكز',
  routes: 'غزوات وفتوحات ورحلات',
  futuh: 'غزوات وفتوحات ورحلات',
  ghazawat: 'غزوات وفتوحات ورحلات'
};

const ISLAMAP_CATEGORY_COLORS = ['#dc2626', '#16a34a', '#2563eb', '#f97316', '#eab308', '#7c3aed', '#0891b2', '#db2777'];

const ISLAMAP_REGIONS = [
  ['andalus', 'الأندلس', 'M40,190 L130,165 L155,210 L140,270 L50,255 Z', 90, 220],
  ['maghreb', 'المغرب', 'M150,175 L250,160 L270,230 L240,285 L145,270 L155,215 Z', 200, 225],
  ['ifriqiya', 'إفريقية', 'M250,165 L340,160 L355,240 L300,290 L245,270 L255,210 Z', 295, 225],
  ['egypt', 'مصر', 'M340,175 L430,160 L455,230 L430,310 L350,300 L330,240 Z', 390, 240],
  ['sham', 'الشام', 'M400,105 L510,90 L530,160 L455,185 L395,155 Z', 460, 140],
  ['jazira', 'الجزيرة', 'M500,100 L590,90 L610,155 L530,170 L495,140 Z', 550, 130],
  ['iraq', 'العراق', 'M520,175 L640,160 L660,245 L560,270 L500,220 Z', 590, 215],
  ['hijaz', 'الحجاز', 'M430,250 L520,235 L545,320 L490,390 L430,360 L415,290 Z', 475, 310],
  ['yemen', 'اليمن', 'M470,380 L575,365 L590,455 L490,470 L455,420 Z', 520, 420],
  ['fars', 'فارس', 'M650,165 L770,150 L790,245 L670,265 L640,210 Z', 710, 205],
  ['khurasan', 'خراسان', 'M740,115 L870,100 L890,190 L760,210 L730,160 Z', 810, 155],
  ['transoxiana', 'ما وراء النهر', 'M800,45 L960,35 L970,120 L830,140 L790,90 Z', 880, 85],
  ['sind', 'السند', 'M840,200 L970,185 L980,290 L860,305 L830,240 Z', 900, 245],
  ['anatolia', 'آسيا الصغرى', '', 0, 0],
  ['kurdistan', 'كردستان', '', 0, 0],
  ['azerbaijan', 'أذربيجان', '', 0, 0],
  ['khwarizm', 'خوارزم', '', 0, 0],
  ['daylam', 'الديلم', '', 0, 0],
  ['jibal', 'الجبال', '', 0, 0],
  ['kirman', 'كرمان', '', 0, 0],
  ['khuzistan', 'خوزستان', '', 0, 0],
  ['oman', 'عمان', '', 0, 0],
  ['hadramawt', 'حضرموت', '', 0, 0],
  ['bahrayn', 'البحرين', '', 0, 0],
  ['filastin', 'فلسطين', '', 0, 0],
  ['urdunn', 'الأردن', '', 0, 0]
];

const ISLAMAP_CITIES = [
  ['qurtuba', 'قرطبة', -4.78, 37.88],
  ['fas', 'فاس', -5.0, 34.03],
  ['qayrawan', 'القيروان', 10.1, 35.68],
  ['fustat', 'الفسطاط', 31.23, 30.0],
  ['cairo', 'القاهرة', 31.24, 30.05],
  ['dimashq', 'دمشق', 36.29, 33.51],
  ['quds', 'القدس', 35.23, 31.78],
  ['makka', 'مكة', 39.83, 21.42],
  ['madina', 'المدينة', 39.61, 24.47],
  ['sanaa', 'صنعاء', 44.21, 15.35],
  ['kufa', 'الكوفة', 44.4, 32.03],
  ['basra', 'البصرة', 47.78, 30.51],
  ['baghdad', 'بغداد', 44.37, 33.31],
  ['mawsil', 'الموصل', 43.14, 36.34],
  ['rayy', 'الري', 51.43, 35.59],
  ['naysabur', 'نيسابور', 58.8, 36.21],
  ['bukhara', 'بخارى', 64.42, 39.77],
  ['samarqand', 'سمرقند', 66.97, 39.65],
  ['mansura', 'المنصورة', 68.42, 25.92],
  ['tarsus', 'طرسوس', 34.895, 36.917],
  ['cilicia', 'درب كليكيا', 34.761, 37.268],
  ['heraclea', 'هرقلة', 34.046, 37.513],
  ['amorium', 'عمورية', 31.302, 39.025],
  ['edirne', 'أدرنة', 26.556, 41.677],
  ['constantinople', 'القسطنطينية', 28.979, 41.008],
  ['landwalls', 'الأسوار البرية', 28.923, 41.029],
  ['rumeli', 'روملي حصاري', 29.056, 41.085],
  ['anadolu', 'أناضولو حصاري', 29.067, 41.082],
  ['bosphorus', 'البوسفور', 29.062, 41.084],
  ['tophane', 'طوب خانه', 28.988, 41.031],
  ['galata', 'غلطة', 28.974, 41.026],
  ['goldenhorn', 'الخليج الذهبي', 28.96, 41.032],
  ['hornmouth', 'فم الخليج', 28.978, 41.023],
  ['levantsea', 'بحر الشام', 34.6, 35.4, true],
  ['aegean', 'بحر إيجه', 25.6, 37.8, true],
  ['dardanelles', 'الدردنيل', 26.39, 40.2, true],
  ['marmara', 'بحر مرمرة', 28.35, 40.88, true],
  ['redsea', 'البحر الأحمر', 38.5, 20.2, true],
  ['persian', 'بحر فارس', 51.8, 27.2, true],
  ['indian', 'المحيط الهندي', 65.0, 15.0, true],
  ['westmed', 'غرب المتوسط', 12.5, 36.5, true],
  ['blacksea', 'البحر الأسود', 34.0, 43.0, true],
  ['caspian', 'بحر الخزر', 50.5, 42.0, true],
  ['atlantic', 'المحيط الأطلسي', -12.0, 33.0, true],
  ['aden', 'خليج عدن', 46.5, 12.4, true],
  ['wasit', 'واسط', 45.75, 32.51],
  ['isfahan', 'أصفهان', 51.68, 32.65],
  ['shiraz', 'شيراز', 52.54, 29.59],
  ['hamadan', 'همذان', 48.51, 34.80],
  ['tabriz', 'تبريز', 46.29, 38.08],
  ['aleppo', 'حلب', 37.15, 36.20],
  ['hama', 'حماة', 36.75, 35.13],
  ['homs', 'حمص', 36.72, 34.73],
  ['tripoli', 'طرابلس الشام', 35.85, 33.90],
  ['baalbek', 'بعلبك', 36.20, 34.00],
  ['sidon', 'صيدا', 35.37, 33.56],
  ['acre', 'عكا', 35.08, 32.93],
  ['tiberias', 'طبريا', 35.53, 32.79],
  ['nablus', 'نابلس', 35.26, 32.22],
  ['hebron', 'الخليل', 35.10, 31.53],
  ['gaza', 'غزة', 34.45, 31.50],
  ['ascalon', 'عسقلان', 34.55, 31.67],
  ['ramla', 'الرملة', 34.87, 31.93],
  ['alexandria', 'الإسكندرية', 29.92, 31.20],
  ['damietta', 'دمياط', 31.42, 31.42],
  ['asyut', 'أسيوط', 31.18, 27.18],
  ['zabid', 'زبيد', 43.32, 14.20],
  ['taiz', 'تعز', 44.02, 13.58],
  ['aden', 'عدن', 45.04, 12.78],
  ['herat', 'هراة', 62.20, 34.35],
  ['merv', 'مرو', 62.18, 37.66],
  ['balkh', 'بلخ', 66.90, 36.76],
  ['tus', 'طوس', 59.48, 36.45],
  ['sabzevar', 'بيهق', 57.68, 36.21],
  ['jurjan', 'جرجان', 54.44, 36.84],
  ['amol', 'آمل', 52.35, 36.47],
  ['qazvin', 'قزوين', 50.00, 36.28],
  ['ardabil', 'أردبيل', 48.29, 38.25],
  ['maragha', 'مراغة', 46.24, 37.39],
  ['irbil', 'أربيل', 44.01, 36.19],
  ['tikrit', 'تكريت', 43.68, 34.60],
  ['hilla', 'الحلة', 44.43, 32.47],
  ['khiva', 'خيوة', 60.36, 41.38],
  ['termez', 'ترمذ', 67.27, 37.22],
  ['nasaf', 'نسف', 65.79, 38.86],
  ['tashkent', 'الشاش', 69.24, 41.30],
  ['fergana', 'فرغانة', 71.78, 40.39],
  ['khujand', 'خجند', 69.62, 40.28],
  ['multan', 'ملتان', 71.47, 30.16],
  ['daybul', 'الديبل', 67.65, 24.57],
  ['kerman', 'كرمان', 57.07, 30.29],
  ['taif', 'الطائف', 40.42, 21.27],
  ['jeddah', 'جدة', 39.17, 21.49],
  ['sohar', 'صحار', 56.34, 24.34],
  ['nizwa', 'نزوى', 57.53, 22.93],
  ['seville', 'إشبيلية', -5.99, 37.39],
  ['granada', 'غرناطة', -3.59, 37.18],
  ['malaga', 'مالقة', -4.42, 36.72],
  ['valencia', 'بلنسية', -0.38, 39.47],
  ['murcia', 'مرسية', -1.13, 37.99],
  ['mahdia', 'المهدية', 11.06, 35.50],
  ['tunis', 'تونس', 10.18, 36.80],
  ['bejaia', 'بجاية', 5.08, 36.75],
  ['tlemcen', 'تلمسان', -1.31, 34.88],
  ['marrakesh', 'مراكش', -7.99, 31.63]
];

const ISLAMAP_COUNTRIES = {
  andalus: ['Spain', 'Portugal'],
  maghreb: ['Morocco', 'Algeria', 'Mauritania'],
  ifriqiya: ['Tunisia', 'Libya'],
  egypt: ['Egypt'],
  sham: ['Syria', 'Lebanon', 'Jordan', 'Palestine', 'Israel'],
  iraq: ['Iraq'],
  yemen: ['Yemen'],
  fars: ['Iran'],
  khurasan: ['Afghanistan', 'Turkmenistan'],
  transoxiana: ['Uzbekistan', 'Tajikistan', 'Kyrgyzstan'],
  sind: ['Pakistan'],
  anatolia: ['Turkey'],
  azerbaijan: ['Azerbaijan'],
  khwarizm: ['Uzbekistan', 'Turkmenistan'],
  daylam: ['Iran'],
  jibal: ['Iran'],
  kirman: ['Iran'],
  khuzistan: ['Iran'],
  oman: ['Oman'],
  bahrayn: ['Bahrain'],
  filastin: ['Palestine', 'Israel'],
  urdunn: ['Jordan']
};

const ISLAMAP_MODERN_COUNTRY = {
  Spain: 'إسبانيا', Portugal: 'البرتغال', Morocco: 'المغرب', Algeria: 'الجزائر', Mauritania: 'موريتانيا',
  Tunisia: 'تونس', Libya: 'ليبيا', Egypt: 'مصر', Syria: 'سوريا', Lebanon: 'لبنان', Jordan: 'الأردن',
  Palestine: 'فلسطين', Israel: 'إسرائيل', Iraq: 'العراق', Yemen: 'اليمن', Iran: 'إيران',
  Afghanistan: 'أفغانستان', Turkmenistan: 'تركمانستان', Uzbekistan: 'أوزبكستان', Tajikistan: 'طاجيكستان',
  Kyrgyzstan: 'قيرغيزستان', Pakistan: 'باكستان', Turkey: 'تركيا', Azerbaijan: 'أذربيجان',
  Oman: 'عُمان', Bahrain: 'البحرين'
};

const ISLAMAP_VIEW = { center: [43, 28], zoom: 3.6 };

const ISLAMAP_ALIAS = {
  'الأندلس': 'andalus', 'الاندلس': 'andalus', 'المغرب': 'maghreb', 'إفريقية': 'ifriqiya', 'افريقية': 'ifriqiya',
  'مصر': 'egypt', 'الشام': 'sham', 'الجزيرة': 'jazira', 'العراق': 'iraq', 'الحجاز': 'hijaz', 'اليمن': 'yemen',
  'فارس': 'fars', 'خراسان': 'khurasan', 'ما وراء النهر': 'transoxiana', 'السند': 'sind',
  'قرطبة': 'qurtuba', 'فاس': 'fas', 'القيروان': 'qayrawan', 'الفسطاط': 'fustat', 'القاهرة': 'cairo',
  'دمشق': 'dimashq', 'القدس': 'quds', 'مكة': 'makka', 'المدينة': 'madina', 'المدينة المنورة': 'madina',
  'صنعاء': 'sanaa', 'الكوفة': 'kufa', 'البصرة': 'basra', 'بغداد': 'baghdad', 'الموصل': 'mawsil',
  'الري': 'rayy', 'نيسابور': 'naysabur', 'بخارى': 'bukhara', 'سمرقند': 'samarqand', 'المنصورة': 'mansura',
  'طرسوس': 'tarsus', 'درب كليكيا': 'cilicia', 'كليكيا': 'cilicia', 'هرقلة': 'heraclea', 'عمورية': 'amorium',
  'أدرنة': 'edirne', 'أدرنه': 'edirne', 'القسطنطينية': 'constantinople', 'إسطنبول': 'constantinople',
  'الأسوار البرية': 'landwalls', 'روملي حصاري': 'rumeli', 'قلعة الروم': 'rumeli',
  'أناضولو حصاري': 'anadolu', 'قلعة الأناضول': 'anadolu', 'غلطة': 'galata',
  'الخليج الذهبي': 'goldenhorn', 'فم الخليج': 'hornmouth', 'طوب خانه': 'tophane',
  'البوسفور': 'bosphorus', 'بحر إيجه': 'aegean', 'الدردنيل': 'dardanelles', 'بحر مرمرة': 'marmara',
  'بحر الشام': 'levantsea', 'البحر المتوسط': 'levantsea', 'بحر الروم': 'levantsea',
  'البحر الأحمر': 'redsea', 'الخليج الفارسي': 'persian', 'بحر فارس': 'persian',
  'المحيط الهندي': 'indian', 'البحر الأسود': 'blacksea', 'بحر الخزر': 'caspian',
  'بحر قزوين': 'caspian', 'المحيط الأطلسي': 'atlantic', 'خليج عدن': 'aden',
  'آسيا الصغرى': 'anatolia', 'الأناضول': 'anatolia',
  'constantinople': 'constantinople', 'edirne': 'edirne', 'tarsus': 'tarsus',
  'amorium': 'amorium', 'heraclea': 'heraclea', 'galata': 'galata',
  'golden horn': 'goldenhorn', 'bosphorus': 'bosphorus',
  'كردستان': 'kurdistan', 'أذربيجان': 'azerbaijan', 'خوارزم': 'khwarizm', 'الديلم': 'daylam',
  'الجبال': 'jibal', 'كرمان': 'kirman', 'خوزستان': 'khuzistan', 'عمان': 'oman',
  'حضرموت': 'hadramawt', 'البحرين': 'bahrayn', 'فلسطين': 'filastin', 'الأردن': 'urdunn',
  'واسط': 'wasit', 'أصفهان': 'isfahan', 'شيراز': 'shiraz', 'همذان': 'hamadan', 'تبريز': 'tabriz',
  'حلب': 'aleppo', 'حماة': 'hama', 'حمص': 'homs', 'طرابلس الشام': 'tripoli', 'بعلبك': 'baalbek',
  'صيدا': 'sidon', 'عكا': 'acre', 'طبريا': 'tiberias', 'نابلس': 'nablus', 'الخليل': 'hebron',
  'غزة': 'gaza', 'عسقلان': 'ascalon', 'الرملة': 'ramla', 'الإسكندرية': 'alexandria',
  'دمياط': 'damietta', 'أسيوط': 'asyut', 'زبيد': 'zabid', 'تعز': 'taiz', 'عدن': 'aden',
  'هراة': 'herat', 'مرو': 'merv', 'بلخ': 'balkh', 'طوس': 'tus', 'بيهق': 'sabzevar',
  'جرجان': 'jurjan', 'آمل': 'amol', 'قزوين': 'qazvin', 'أردبيل': 'ardabil', 'مراغة': 'maragha',
  'أربيل': 'irbil', 'تكريت': 'tikrit', 'الحلة': 'hilla', 'خيوة': 'khiva', 'ترمذ': 'termez',
  'نسف': 'nasaf', 'الشاش': 'tashkent', 'فرغانة': 'fergana', 'خجند': 'khujand', 'ملتان': 'multan',
  'الديبل': 'daybul', 'الطائف': 'taif', 'جدة': 'jeddah', 'صحار': 'sohar', 'نزوى': 'nizwa',
  'إشبيلية': 'seville', 'غرناطة': 'granada', 'مالقة': 'malaga', 'بلنسية': 'valencia',
  'مرسية': 'murcia', 'المهدية': 'mahdia', 'تونس': 'tunis', 'بجاية': 'bejaia',
  'تلمسان': 'tlemcen', 'مراكش': 'marrakesh'
};

const ISLAMAP_COLORS = [
  ['حنفي', '#eab308'],
  ['مالكي', '#16a34a'],
  ['شافعي', '#2563eb'],
  ['حنبلي', '#dc2626'],
  ['ظاهري', '#f97316'],
  ['إباضي', '#0891b2'],
  ['زيدي', '#ca8a04'],
  ['إمامي', '#7c3aed']
];

function islamapResolve(token) {
  const text = String(token || '').trim();
  if (!text) return '';
  if (ISLAMAP_REGIONS.some((item) => item[0] === text) || ISLAMAP_CITIES.some((item) => item[0] === text)) return text;
  return ISLAMAP_ALIAS[text] || ISLAMAP_ALIAS[text.toLowerCase()] || '';
}

function islamapColor(value) {
  const text = String(value || '');
  const found = ISLAMAP_COLORS.find(([name]) => text.includes(name));
  return found ? found[1] : (text ? '#8d7355' : '#f3e6c8');
}

const ISLAMAP_CENTURY_COLORS = {
  1: '#dc2626', 2: '#16a34a', 3: '#2563eb', 4: '#f97316', 5: '#eab308',
  6: '#7c3aed', 7: '#0891b2', 8: '#db2777', 9: '#65a30d', 10: '#1d4ed8',
  11: '#b91c1c', 12: '#15803d', 13: '#c2410c', 14: '#a16207', 15: '#6d28d9'
};

function islamapCenturyColor(century) {
  return ISLAMAP_CENTURY_COLORS[Number(century)] || '#8d7355';
}

function islamapShade(hex, ratio) {
  const raw = String(hex || '#2f6f8f').replace('#', '');
  if (raw.length !== 6) return hex;
  const mix = (part) => Math.round(parseInt(part, 16) + (255 - parseInt(part, 16)) * ratio);
  return `rgb(${mix(raw.slice(0, 2))},${mix(raw.slice(2, 4))},${mix(raw.slice(4, 6))})`;
}

function islamapCountShade(base, count) {
  if (!count) return '#f4efe6';
  if (count <= 1) return islamapShade(base, 0.18);
  if (count <= 3) return islamapShade(base, 0.08);
  return base;
}

function islamapList(value) {
  if (Array.isArray(value)) return value.map((item) => String(item || '').trim()).filter(Boolean);
  if (!value) return [];
  return String(value).split(/[،,؛;|\n]+/).map((item) => item.trim()).filter(Boolean);
}

function islamapPlaces(data) {
  const places = [];
  const add = (item, fromPlaces) => {
    if (!item || typeof item !== 'object') return;
    const located = islamapLocate(item.id || item.city || item.name || item.place, data);
    if (!located || located.water) return;
    const scholars = islamapList(item.scholars || item.names);
    const books = islamapList(item.books || item.works);
    const century = Number(item.century || item.era || item.period) || null;
    places.push({
      id: located.id,
      name: located.name,
      lng: located.lng,
      lat: located.lat,
      region: islamapResolve(item.region) || '',
      century,
      scholars,
      books,
      count: Number(item.count) || scholars.length,
      value: String(item.value || '').trim(),
      note: String(item.note || '').trim(),
      fromPlaces: !!fromPlaces
    });
  };
  (data.places || []).forEach((item) => add(item, true));
  if (!places.length) (data.cities || []).forEach((item) => add(item, false));
  return places;
}

function islamapRegionName(id) {
  const found = ISLAMAP_REGIONS.find((region) => region[0] === id);
  return found ? found[1] : '';
}

const ISLAMAP_CITY_REGION = {
  qurtuba: 'andalus', seville: 'andalus', granada: 'andalus', malaga: 'andalus', valencia: 'andalus', murcia: 'andalus',
  fas: 'maghreb', marrakesh: 'maghreb', tlemcen: 'maghreb', qayrawan: 'ifriqiya', mahdia: 'ifriqiya', tunis: 'ifriqiya', bejaia: 'ifriqiya',
  fustat: 'egypt', cairo: 'egypt', alexandria: 'egypt', damietta: 'egypt', asyut: 'egypt',
  dimashq: 'sham', aleppo: 'sham', hama: 'sham', homs: 'sham', tripoli: 'sham', baalbek: 'sham', sidon: 'sham',
  acre: 'filastin', tiberias: 'filastin', nablus: 'filastin', hebron: 'filastin', gaza: 'filastin', ascalon: 'filastin', ramla: 'filastin', quds: 'filastin',
  kufa: 'iraq', basra: 'iraq', baghdad: 'iraq', wasit: 'iraq', hilla: 'iraq', tikrit: 'iraq', mawsil: 'jazira', irbil: 'kurdistan',
  makka: 'hijaz', madina: 'hijaz', taif: 'hijaz', jeddah: 'hijaz',
  sanaa: 'yemen', zabid: 'yemen', taiz: 'yemen', aden: 'yemen',
  rayy: 'jibal', isfahan: 'jibal', hamadan: 'jibal', qazvin: 'jibal', shiraz: 'fars', kerman: 'kirman',
  naysabur: 'khurasan', herat: 'khurasan', merv: 'khurasan', balkh: 'khurasan', tus: 'khurasan', sabzevar: 'khurasan', jurjan: 'khurasan', amol: 'daylam',
  tabriz: 'azerbaijan', ardabil: 'azerbaijan', maragha: 'azerbaijan',
  bukhara: 'transoxiana', samarqand: 'transoxiana', termez: 'transoxiana', nasaf: 'transoxiana', tashkent: 'transoxiana', fergana: 'transoxiana', khujand: 'transoxiana',
  khiva: 'khwarizm', mansura: 'sind', multan: 'sind', daybul: 'sind', sohar: 'oman', nizwa: 'oman'
};

function islamapLocate(token, data) {
  const text = String(token || '').trim();
  const resolved = islamapResolve(text);
  const points = (data && data.points) || [];
  const point = points.find((item) => item && (item.id === resolved || item.id === text || item.name === text));
  const city = islamapCity(resolved || (point && point.id) || '');
  let lng = point ? Number(point.lng) : NaN;
  let lat = point ? Number(point.lat) : NaN;
  const tavilyOk = Number.isFinite(lng) && Number.isFinite(lat);
  if (tavilyOk && city) {
    const far = Math.hypot(lng - city[2], lat - city[3]) > 3;
    if (far) {
      lng = city[2];
      lat = city[3];
    }
  } else if (!tavilyOk && city) {
    lng = city[2];
    lat = city[3];
  } else if (!tavilyOk) {
    return null;
  }
  const historical = (point && point.name) || (city && city[1]) || text;
  const modern = point && point.modern && point.modern !== historical ? String(point.modern) : '';
  return {
    id: (point && point.id) || resolved || text,
    lng,
    lat,
    historical,
    modern,
    name: modern ? `${historical} (${modern})` : historical,
    water: !!(point && point.water) || !!(city && city[4] === true)
  };
}

function islamapCoordTip(lng, lat) {
  if (!Number.isFinite(Number(lng)) || !Number.isFinite(Number(lat))) return '';
  return `خط العرض ${Number(lat).toFixed(2)}° · خط الطول ${Number(lng).toFixed(2)}°`;
}

function islamapGraticule(points) {
  const pool = points && points.length ? points : [[-12, 18], [62, 42]];
  const lngs = pool.map((point) => point[0]);
  const lats = pool.map((point) => point[1]);
  const minLng = Math.min(...lngs) - 4;
  const maxLng = Math.max(...lngs) + 4;
  const minLat = Math.max(-55, Math.min(...lats) - 3);
  const maxLat = Math.min(70, Math.max(...lats) + 3);
  const step = (maxLng - minLng) > 36 ? 10 : 5;
  const lines = [];
  const labels = [];
  for (let lng = Math.ceil(minLng / step) * step; lng <= maxLng; lng += step) {
    lines.push({ coords: [[lng, minLat], [lng, maxLat]] });
    labels.push({ value: [lng, minLat], labelText: `${lng}°ط` });
  }
  for (let lat = Math.ceil(minLat / step) * step; lat <= maxLat; lat += step) {
    lines.push({ coords: [[minLng, lat], [maxLng, lat]] });
    labels.push({ value: [minLng, lat], labelText: `${lat}°ع` });
  }
  return [
    {
      type: 'lines',
      coordinateSystem: 'geo',
      polyline: true,
      silent: true,
      data: lines,
      lineStyle: { color: 'rgba(70, 90, 110, 0.28)', width: 0.7 },
      z: 1
    },
    {
      type: 'scatter',
      coordinateSystem: 'geo',
      silent: true,
      symbolSize: 1,
      data: labels,
      label: {
        show: true,
        formatter: (params) => params.data.labelText,
        color: '#5c6b7a',
        fontSize: 10,
        position: 'right'
      },
      z: 2
    }
  ];
}

function islamapCity(id) {
  return ISLAMAP_CITIES.find((item) => item[0] === id);
}

function islamapRouteCoords(route, data) {
  const stops = [route.from].concat(Array.isArray(route.via) ? route.via : [], route.to);
  const located = [];
  stops.forEach((token) => {
    const place = islamapLocate(token, data);
    if (!place) return;
    const point = [place.lng, place.lat];
    const last = located[located.length - 1];
    if (last && last.lng === point[0] && last.lat === point[1]) return;
    located.push({ lng: point[0], lat: point[1], water: place.water });
  });
  const kind = route.kind || route.type || 'land';
  const usable = kind === 'land' ? located.filter((place) => !place.water) : located;
  const shortSea = kind === 'sea' && usable.length >= 2 && usable.every((place, index) => {
    if (!index) return true;
    const previous = usable[index - 1];
    const rad = Math.PI / 180;
    const dLat = (place.lat - previous.lat) * rad;
    const dLng = (place.lng - previous.lng) * rad;
    const lat1 = previous.lat * rad;
    const lat2 = place.lat * rad;
    const hav = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
    return 6371 * 2 * Math.atan2(Math.sqrt(hav), Math.sqrt(1 - hav)) <= 150;
  });
  if (kind === 'sea' && !usable.some((place) => place.water) && !shortSea) return null;
  if (usable.length < 2) return null;
  return usable.map((place) => [place.lng, place.lat]);
}

function islamapFrame(points) {
  if (!points.length) return ISLAMAP_VIEW;
  const lngs = points.map((point) => point[0]);
  const lats = points.map((point) => point[1]);
  const midLat = (Math.min(...lats) + Math.max(...lats)) / 2;
  const span = Math.max(
    Math.max(...lngs) - Math.min(...lngs),
    (Math.max(...lats) - Math.min(...lats)) / Math.max(0.35, Math.cos(midLat * Math.PI / 180)),
    1.1
  );
  return {
    center: [(Math.min(...lngs) + Math.max(...lngs)) / 2, midLat],
    zoom: Math.max(1.5, Math.min(11, 128 / span))
  };
}

function islamapInstruction(type) {
  const fence = '```islamap';
  const focus = {
    madhhab: 'ركّز على طبقات المذهب: عنصر places لكل مدينة في قرن، مع scholars وbooks وcount. لا تكتف بتلوين إقليم.',
    futuh: 'ركّز على الفتوحات. كل مسار طريق متتابع في via، لا خطاً مستقيماً يقطع الجبال أو البحر. kind: land للبر، sea للبحر، portage لجر السفن على البر.',
    ghazawat: 'ركّز على الغزوات والسرايا. كل مسار طريق متتابع في via. kind: land للبر، sea للبحر، portage لجر السفن على البر.',
    cities: 'ركّز على المدن والمراكز، بلا طرق إلا إذا ورد انتقال صريح.',
    full: 'اجمع من النتيجة ما يصح من مناطق ومدن وطرق، بلا حشو.'
  }[type] || 'اجمع ما يصح من النتيجة.';
  return `${focus}
لا تبحث من جديد، ولا تستدعِ الشاملة ولا الوكلاء.
لا تضف مذهباً ولا فتحاً ولا غزوة ولا مدينة ليست في النتيجة، ولا تنسخ مثالاً جاهزاً.
لا تخترع إحداثيات. المعرفات المسموحة فقط:
المناطق: andalus maghreb ifriqiya egypt sham jazira iraq hijaz yemen fars khurasan transoxiana sind anatolia.
المدن: qurtuba fas qayrawan fustat cairo dimashq quds makka madina sanaa kufa basra baghdad mawsil rayy naysabur bukhara samarqand mansura tarsus cilicia heraclea amorium edirne constantinople landwalls rumeli anadolu bosphorus tophane galata goldenhorn hornmouth levantsea aegean dardanelles marmara.
رتّب via على الطريق نفسه: البر على المحطات البرية، والبحر على محطات البحر حتى لا يقطع الخط اليابسة، ونقل السفن kind=portage.
أخرج كتلة ${fence} واحدة فقط، بلا أي كلمة خارجها:
{"title":"","subject":"","places":[{"id":"","region":"","century":3,"scholars":[],"books":[],"count":0}],"regions":[{"id":"","value":"","note":""}],"cities":[],"routes":[{"from":"","to":"","via":[],"kind":"land","label":"","year":""}]}
احذف الحقول الفارغة. value وصف قصير من النتيجة.`;
}

function parseIslamapBlock(raw) {
  const text = String(raw || '').trim().replace(/,\s*([}\]])/g, '$1');
  const data = JSON.parse(text);
  const body = data && data.islamap && typeof data.islamap === 'object' ? data.islamap : data;
  if (!body || typeof body !== 'object') return null;
  return {
    title: String(body.title || 'خارطة العالم الإسلامي').trim(),
    mode: String(body.mode || body.kind || '').trim(),
    subject: String(body.subject || body.madhhab || '').trim(),
    eras: Array.isArray(body.eras) ? body.eras : [],
    places: Array.isArray(body.places) ? body.places : [],
    regions: Array.isArray(body.regions) ? body.regions : [],
    cities: Array.isArray(body.cities) ? body.cities : [],
    routes: Array.isArray(body.routes) ? body.routes : [],
    points: Array.isArray(body.points) ? body.points : [],
    option: body.option && typeof body.option === 'object' ? body.option : null,
    example: String(body.example || '').trim(),
    example_label: String(body.example_label || '').trim(),
    example_url: String(body.example_url || '').trim()
  };
}

function islamapLookup(list, id) {
  return (list || []).find((item) => islamapResolve(item.id || item.name || item.region) === id);
}

function renderIslamapBlocks(container) {
  if (!container) return;
  container.querySelectorAll('pre code').forEach((codeEl, idx) => {
    const pre = codeEl.closest('pre');
    if (!pre || pre.dataset.renderedIslamap === '1') return;
    const raw = codeEl.innerText.trim();
    const tagged = /islamap/i.test(codeEl.className || '');
    const looks = raw.startsWith('{') && /"(regions|routes|cities)"/.test(raw) && !/"nodes"/.test(raw);
    if (!tagged && !looks) return;
    let data = null;
    try { data = parseIslamapBlock(raw); } catch (e) { data = null; }
    if (!data) return;
    pre.dataset.renderedIslamap = '1';
    const eraCenturies = [...new Set(islamapPlaces(data).map((place) => place.century).filter(Boolean))].sort((a, b) => a - b);
    const eraOptions = eraCenturies.length
      ? `<label class="force3d-example-label"><span>الطبقة</span><select data-islamap-era dir="rtl"><option value="all" selected>كل القرون</option>${eraCenturies.map((century) => `<option value="${century}">ق${century}هـ</option>`).join('')}</select></label>`
      : '';
    const box = document.createElement('div');
    box.className = 'chart-render-wrapper islamap-render-wrapper';
    box._map = data;
    box._scale = 1;
    box._tx = 0;
    box._ty = 0;
    box.innerHTML = `
      <div class="chart-render-header">
        <div class="chart-render-title"><span>🗺️</span><span>${escapeHtml(data.title)}</span></div>
        <div class="force3d-tools">
          <label class="force3d-example-label">
            <span>العرض</span>
            <select data-islamap-layer dir="rtl">
              <option value="all" selected>الكل</option>
              <option value="regions">المذاهب والمناطق</option>
              <option value="routes">الفتوحات والغزوات</option>
              <option value="cities">المدن</option>
            </select>
          </label>
          ${eraOptions}
          <label class="force3d-example-label">
            <span>الخط</span>
            <select data-islamap-font dir="rtl">
              ${ECHART_FONTS.map(([name, label]) => `<option value="${echartEscape(name)}"${name === 'Amiri' ? ' selected' : ''}>${echartEscape(label)}</option>`).join('')}
            </select>
          </label>
          <label class="force3d-example-label">
            <span>الحجم</span>
            <select data-islamap-size dir="rtl">
              ${[12, 14, 16, 18, 20, 24].map((size) => `<option value="${size}"${size === 14 ? ' selected' : ''}>${size}</option>`).join('')}
            </select>
          </label>
          <label class="force3d-example-label">
            <span>الخلفية</span>
            <select data-islamap-bg dir="rtl">
              ${ECHART_BACKGROUNDS.map(([color, label]) => `<option value="${color}"${color === '#e7f0f6' ? ' selected' : ''}>${echartEscape(label)}</option>`).join('')}
            </select>
          </label>
          <button type="button" class="btn-chart-type" data-islamap-share="1" title="مشاركة">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M5 15v4a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-4"/></svg>
            <span>مشاركة</span>
          </button>
          <button type="button" class="btn-chart-type" data-islamap-fit="1">ملاءمة</button>
          <button type="button" class="btn-chart-type" data-islamap-reset="1">إعادة</button>
          <button type="button" class="btn-chart-type force3d-shot" data-islamap-shot="1" title="لقطة للخارطة"><span>لقطة</span></button>
          <button type="button" class="btn-chart-type" data-islamap-expand="1">تكبير</button>
          <button type="button" class="btn-chart-type islamap-close" data-islamap-close="1">إغلاق</button>
          <button type="button" class="btn-chart-type" data-islamap-code="1">الكود</button>
        </div>
      </div>
      <div class="islamap-stage"></div>
      <div class="islamap-legend"></div>
      <div class="islamap-details"></div>
      <div class="echart-detail">${escapeHtml(data.example_label ? `الخريطة المختارة: ${data.example} — ${data.example_label}. ` : '')}خارطة جغرافية بحدود الدول، والمدن في مواضعها من خطوط الطول والعرض. الألوان والطرق من النتيجة فقط، والتجوال بالفأرة.</div>
      <div class="echart-code" hidden></div>
    `;
    pre.parentNode.insertBefore(box, pre);
    pre.hidden = false;
    box.querySelector('.echart-code').appendChild(pre);
    paintIslamap(box);
  });
}

let islamapWorldPromise = null;

function ensureIslamapWorld() {
  if (window._islamapWorld) return Promise.resolve(window._islamapWorld);
  if (!islamapWorldPromise) {
    islamapWorldPromise = fetch('/static/geo/world.json')
      .then((response) => {
        if (!response.ok) throw new Error('world map');
        return response.json();
      })
      .then((geo) => {
        window._islamapWorld = geo;
        if (window.echarts) window.echarts.registerMap('islamap-world', geo);
        return geo;
      })
      .catch((err) => {
        islamapWorldPromise = null;
        throw err;
      });
  }
  return islamapWorldPromise;
}

function islamapUsedIds(data) {
  const used = new Set();
  (data.places || []).forEach((item) => used.add(islamapResolve(item.id || item.city || item.name)));
  (data.cities || []).forEach((item) => used.add(islamapResolve(item.id || item.name)));
  (data.routes || []).forEach((route) => {
    used.add(islamapResolve(route.from));
    used.add(islamapResolve(route.to));
    (Array.isArray(route.via) ? route.via : []).forEach((token) => used.add(islamapResolve(token)));
  });
  used.delete('');
  return used;
}

function paintIslamap(wrapper) {
  if (!window.echarts) return;
  ensureIslamapWorld().then(() => {
    if (!wrapper.isConnected) return;
    drawIslamap(wrapper);
  }).catch((err) => {
    console.warn('islamap world map:', err);
    const stage = wrapper.querySelector('.islamap-stage');
    if (stage) stage.textContent = 'تعذر تحميل خارطة العالم.';
  });
}

function islamapMovingArrows(option) {
  const series = option.series || [];
  const graph = series.find((item) => item && item.type === 'graph' && Array.isArray(item.edges) && item.edges.length);
  if (!graph) return;
  const places = new Map();
  (graph.data || []).forEach((node) => {
    const value = node && node.value;
    if (!node || !node.name || !Array.isArray(value)) return;
    const lng = Number(value[0]);
    const lat = Number(value[1]);
    if (Number.isFinite(lng) && Number.isFinite(lat)) places.set(node.name, [lng, lat]);
  });
  const data = [];
  graph.edges.forEach((edge) => {
    const from = places.get(edge.source);
    const to = places.get(edge.target);
    if (!from || !to) return;
    const color = (edge.lineStyle && edge.lineStyle.color) || '#6b3e26';
    edge.lineStyle = Object.assign({}, edge.lineStyle, { opacity: 0, width: 0 });
    data.push({ coords: [from, to], lineStyle: { color, width: 2.2 } });
  });
  if (!data.length) return;
  graph.edgeSymbol = ['none', 'none'];
  graph.lineStyle = Object.assign({}, graph.lineStyle, { opacity: 0, width: 0 });
  series.push({
    type: 'lines',
    coordinateSystem: 'geo',
    polyline: false,
    data,
    z: 4,
    effect: { show: true, symbol: 'arrow', symbolSize: 10, constantSpeed: 70, trailLength: 0 },
    lineStyle: { width: 2.2, opacity: 0.95 }
  });
}

function drawIslamapOption(wrapper, chart, option, family, sea) {
  const next = JSON.parse(JSON.stringify(option));
  const walk = (node) => {
    if (!node || typeof node !== 'object') return;
    if (Object.prototype.hasOwnProperty.call(node, 'map') && node.map && node.map !== 'islamap-world') node.map = 'islamap-world';
    Object.values(node).forEach(walk);
  };
  walk(next);
  if (next.geo && !Array.isArray(next.geo)) {
    next.geo.map = 'islamap-world';
    next.geo.roam = true;
    next.geo.label = Object.assign({}, next.geo.label, { show: false });
  }
  next.backgroundColor = sea;
  const points = [];
  (next.series || []).forEach((series) => {
    (series.data || []).forEach((row) => {
      const value = row && row.value ? row.value : row;
      if (Array.isArray(value) && Number.isFinite(Number(value[0])) && Number.isFinite(Number(value[1]))) {
        points.push([Number(value[0]), Number(value[1])]);
      }
    });
    if (series.label) series.label.fontFamily = `"${family}", Amiri, serif`;
  });
  const frame = islamapFrame(points);
  wrapper._frame = frame;
  if (next.geo && !Array.isArray(next.geo)) {
    next.geo.center = frame.center;
    next.geo.zoom = frame.zoom;
  }
  (next.series || []).forEach((series) => {
    if (series.type === 'map') {
      series.center = frame.center;
      series.zoom = frame.zoom;
      series.roam = true;
    }
  });
  islamapMovingArrows(next);
  chart.setOption(next, { notMerge: true });
  const legendHost = wrapper.querySelector('.islamap-legend');
  if (legendHost) legendHost.innerHTML = '';
  const detailsHost = wrapper.querySelector('.islamap-details');
  if (detailsHost) detailsHost.innerHTML = '';
  requestAnimationFrame(() => chart.resize());
}

function islamapMode(data) {
  const exampleMode = {
    'map-HK': 'distribution',
    'geo-choropleth-scatter': 'cities',
    'geo-graph': 'routes',
    'geo-svg-map': 'routes'
  }[data && data.example];
  if (exampleMode) return exampleMode;
  const mode = String((data && (data.mode || data.kind)) || '');
  if (mode === 'distribution' || mode === 'madhhab') return 'distribution';
  if (mode === 'cities') return 'cities';
  if (mode === 'routes' || mode === 'futuh' || mode === 'ghazawat') return 'routes';
  if (data && (data.routes || []).length) return 'routes';
  if (data && ((data.cities || []).length || (data.places || []).length)) return 'cities';
  return 'distribution';
}

function islamapCategoryColors(labels) {
  const assigned = new Map();
  labels.forEach((label) => {
    const text = String(label || '').trim();
    if (!text || assigned.has(text)) return;
    assigned.set(text, ISLAMAP_CATEGORY_COLORS[assigned.size % ISLAMAP_CATEGORY_COLORS.length]);
  });
  return assigned;
}

function drawIslamapDistribution(wrapper, chart, family, size, sea) {
  const data = wrapper._map;
  const labels = (data.regions || []).map((item) => item.value || item.madhhab || '').filter(Boolean);
  const colors = islamapCategoryColors(labels);
  const merged = new Map();
  (data.regions || []).forEach((item) => {
    const id = islamapResolve(item.id || item.name || item.region);
    const value = String(item.value || item.madhhab || '').trim();
    if (!id || !value) return;
    const arabic = islamapRegionName(id) || id;
    (ISLAMAP_COUNTRIES[id] || []).forEach((name) => {
      const row = merged.get(name) || { name, values: [], arabic, regionId: id };
      if (!row.values.includes(value)) row.values.push(value);
      merged.set(name, row);
    });
  });
  const legend = new Map();
  const regions = [];
  const anchor = [];
  [...merged.values()].forEach((row) => {
    const label = row.values.join(' · ');
    const color = colors.get(row.values[0]) || ISLAMAP_CATEGORY_COLORS[0];
    legend.set(label, color);
    const modern = ISLAMAP_MODERN_COUNTRY[row.name] || row.name;
    const located = (data.points || []).find((point) => point && (point.name === row.arabic || islamapResolve(point.id) === row.regionId));
    if (located && Number.isFinite(Number(located.lng))) anchor.push([Number(located.lng), Number(located.lat)]);
    regions.push({
      name: row.name,
      itemStyle: { areaColor: color },
      label: { show: false },
      tooltip: { formatter: `${modern}<br>${row.arabic}<br>${label}${located ? '<br>' + islamapCoordTip(located.lng, located.lat) : ''}` }
    });
  });
  const loose = [];
  const labeled = new Set();
  (data.regions || []).forEach((item) => {
    const id = islamapResolve(item.id || item.name || item.region);
    const value = String(item.value || item.madhhab || '').trim();
    if (!id || !value || labeled.has(id)) return;
    const spots = ISLAMAP_CITIES.filter((city) => city[4] !== true && ISLAMAP_CITY_REGION[city[0]] === id);
    if (!spots.length) return;
    labeled.add(id);
    const lng = spots.reduce((sum, city) => sum + city[2], 0) / spots.length;
    const lat = spots.reduce((sum, city) => sum + city[3], 0) / spots.length;
    const color = colors.get(value) || ISLAMAP_CATEGORY_COLORS[0];
    legend.set(value, color);
    anchor.push([lng, lat]);
    loose.push({
      name: id,
      value: [lng, lat],
      symbolSize: 12,
      itemStyle: { color, borderColor: '#fff', borderWidth: 2 },
      labelText: `${islamapRegionName(id) || id}\n${value}`,
      tip: `${islamapRegionName(id) || id}<br>${value}`,
      label: {
        show: true,
        formatter: (params) => params.data.labelText,
        position: 'top',
        color: '#1c1917',
        fontFamily: `"${family}", Amiri, serif`,
        fontSize: Math.max(12, size - 1),
        textBorderColor: '#fff',
        textBorderWidth: 2
      }
    });
  });
  const regionIds = (data.regions || []).map((item) => islamapResolve(item.id || item.name || item.region)).filter(Boolean);
  const framePoints = ISLAMAP_CITIES.filter((city) => city[4] !== true && regionIds.includes(ISLAMAP_CITY_REGION[city[0]])).map((city) => [city[2], city[3]]);
  anchor.forEach((point) => framePoints.push(point));
  const framed = islamapFrame(framePoints);
  wrapper._frame = framed;
  const tips = {};
  regions.forEach((region) => { tips[region.name] = region.tooltip.formatter; });
  chart.setOption({
    backgroundColor: sea,
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        if (params.componentType === 'geo') return tips[params.name] || '';
        return (params.data && params.data.tip) || '';
      }
    },
    geo: {
      map: 'islamap-world',
      roam: true,
      aspectScale: Math.cos((28 * Math.PI) / 180),
      center: framed.center,
      zoom: framed.zoom,
      scaleLimit: { min: 1, max: 16 },
      itemStyle: { areaColor: '#f4efe6', borderColor: '#b7aa96', borderWidth: 0.6 },
      emphasis: { label: { show: true }, itemStyle: { areaColor: '#e7dcc8' } },
      label: { show: false },
      tooltip: { show: false },
      regions
    },
    series: islamapGraticule(anchor.length ? anchor : ISLAMAP_CITIES.filter((city) => regionIds.includes(ISLAMAP_CITY_REGION[city[0]])).map((city) => [city[2], city[3]])).concat(loose.length ? [{
      type: 'scatter',
      coordinateSystem: 'geo',
      data: loose,
      z: 5,
      labelLayout: { hideOverlap: true }
    }] : [])
  }, { notMerge: true });
  const legendHost = wrapper.querySelector('.islamap-legend');
  if (legendHost) {
    legendHost.innerHTML = [...legend.entries()].map(([name, color]) => `<span><i style="background:${color}"></i>${escapeHtml(name)}</span>`).join('');
  }
  const detailsHost = wrapper.querySelector('.islamap-details');
  if (detailsHost) detailsHost.innerHTML = '';
  requestAnimationFrame(() => chart.resize());
}

function islamapRegionFrame(regionIds) {
  const points = ISLAMAP_CITIES.filter((city) => city[4] !== true && regionIds.includes(ISLAMAP_CITY_REGION[city[0]])).map((city) => [city[2], city[3]]);
  return islamapFrame(points);
}

function drawIslamapCities(wrapper, chart, family, size, sea) {
  const data = wrapper._map;
  const places = islamapPlaces(data);
  const colors = islamapCategoryColors(places.map((place) => place.value || data.subject || 'مدينة'));
  const legend = new Map();
  const byRegion = new Map();
  places.forEach((place) => {
    const regionId = place.region || ISLAMAP_CITY_REGION[place.id] || '';
    if (!regionId) return;
    const list = byRegion.get(regionId) || [];
    list.push(place.value || data.subject || '');
    byRegion.set(regionId, list);
  });
  const regions = [];
  byRegion.forEach((values, regionId) => {
    const unique = [...new Set(values.filter(Boolean))];
    if (unique.length !== 1) return;
    const color = islamapShade(colors.get(unique[0]) || '#2563eb', 0.55);
    (ISLAMAP_COUNTRIES[regionId] || []).forEach((name) => {
      regions.push({
        name,
        itemStyle: { areaColor: color },
        label: { show: false },
        tooltip: { formatter: `${islamapRegionName(regionId) || name} — ${unique[0]}` }
      });
    });
  });
  const nodes = [];
  const seen = new Set();
  places.forEach((place) => {
    if (seen.has(place.id)) return;
    seen.add(place.id);
    const located = islamapLocate(place.id, data);
    if (!located) return;
    const category = place.value || data.subject || 'مدينة';
    const color = colors.get(category) || '#2563eb';
    legend.set(category, color);
    nodes.push({
      name: place.id,
      value: [located.lng, located.lat],
      symbolSize: 16,
      itemStyle: { color, borderColor: '#fff', borderWidth: 2 },
      labelText: located.name,
      tip: `<strong>${escapeHtml(located.name)}</strong>${category ? '<br>' + escapeHtml(category) : ''}<br>${islamapCoordTip(located.lng, located.lat)}${place.note ? '<br>' + escapeHtml(place.note) : ''}`,
      label: {
        show: true,
        formatter: (params) => params.data.labelText,
        position: 'right',
        color: '#1c1917',
        fontFamily: `"${family}", Amiri, serif`,
        fontSize: size,
        textBorderColor: '#fff',
        textBorderWidth: 2
      }
    });
  });
  const frame = islamapFrame(nodes.map((node) => node.value));
  wrapper._frame = frame;
  chart.setOption({
    backgroundColor: sea,
    tooltip: {
      trigger: 'item',
      formatter: (params) => (params.data && params.data.tip) || (params.data && params.data.tooltip && params.data.tooltip.formatter) || ''
    },
    geo: {
      map: 'islamap-world',
      roam: true,
      aspectScale: Math.cos((28 * Math.PI) / 180),
      center: frame.center,
      zoom: frame.zoom,
      scaleLimit: { min: 1, max: 16 },
      itemStyle: { areaColor: '#f4efe6', borderColor: '#b7aa96', borderWidth: 0.6 },
      emphasis: { label: { show: false }, itemStyle: { areaColor: '#e7dcc8' } },
      label: { show: false },
      tooltip: { show: false },
      regions
    },
    series: islamapGraticule(nodes.map((node) => node.value)).concat([{
      type: 'scatter',
      coordinateSystem: 'geo',
      data: nodes,
      z: 5,
      labelLayout: { hideOverlap: true }
    }])
  }, { notMerge: true });
  const legendHost = wrapper.querySelector('.islamap-legend');
  if (legendHost) {
    legendHost.innerHTML = [...legend.entries()].map(([name, color]) => `<span><i style="background:${color}"></i>${escapeHtml(name)}</span>`).join('');
  }
  const detailsHost = wrapper.querySelector('.islamap-details');
  if (detailsHost) {
    detailsHost.innerHTML = places.length ? places.map((place) => `<div class="islamap-era"><strong>${escapeHtml(place.name)}</strong>${place.value ? ' — ' + escapeHtml(place.value) : ''}<br>${islamapCoordTip(place.lng, place.lat)}${place.note ? '<br>' + escapeHtml(place.note) : ''}</div>`).join('') : '';
  }
  requestAnimationFrame(() => chart.resize());
}

function drawIslamap(wrapper) {
  const data = wrapper._map;
  const stage = wrapper.querySelector('.islamap-stage');
  if (!data || !stage || !window.echarts) return;
  if (!wrapper._echart) wrapper._echart = window.echarts.init(stage);
  const chart = wrapper._echart;
  const layer = (wrapper.querySelector('[data-islamap-layer]') || {}).value || 'all';
  const showRegions = layer === 'all' || layer === 'regions';
  const showRoutes = layer === 'all' || layer === 'routes';
  const showCities = layer !== 'regions';
  const font = wrapper.querySelector('[data-islamap-font]');
  const sizeEl = wrapper.querySelector('[data-islamap-size]');
  const bg = wrapper.querySelector('[data-islamap-bg]');
  const family = font ? font.value : 'Amiri';
  const size = Number(sizeEl && sizeEl.value) || 14;
  const sea = (bg && bg.value) || '#e7f0f6';
  wrapper._bg = sea;
  if (bg) {
    bg.style.background = sea;
    bg.style.color = echartInk(sea);
  }
  ensureEchartFont(family);
  if (data.option) {
    drawIslamapOption(wrapper, chart, data.option, family, sea);
    return;
  }
  const mode = islamapMode(data);
  if (mode === 'distribution') {
    drawIslamapDistribution(wrapper, chart, family, size, sea);
    return;
  }
  if (mode === 'cities') {
    drawIslamapCities(wrapper, chart, family, size, sea);
    return;
  }
  const legend = new Map();
  const remember = (value) => {
    const text = String(value || '').trim();
    if (text && !legend.has(text)) legend.set(text, islamapColor(text));
  };
  const eraEl = wrapper.querySelector('[data-islamap-era]');
  const selectedEra = eraEl && eraEl.value !== 'all' ? Number(eraEl.value) : null;
  const allPlaces = islamapPlaces(data);
  const visiblePlaces = selectedEra ? allPlaces.filter((place) => place.century === selectedEra) : allPlaces;
  const subjectText = data.subject || (visiblePlaces.find((place) => place.value) || {}).value || '';
  const baseColor = islamapColor(subjectText || 'مذهب');
  const showPlaces = layer !== 'routes';
  const regionStats = new Map();
  visiblePlaces.forEach((place) => {
    const regionId = place.region || ISLAMAP_CITY_REGION[place.id] || '';
    if (!regionId) return;
    const stat = regionStats.get(regionId) || { weight: 0, scholars: 0, books: 0, cities: new Set(), byCentury: new Map() };
    const weight = place.count || 1;
    stat.weight += weight;
    stat.scholars += place.count || 0;
    stat.books += place.books.length;
    stat.cities.add(place.id);
    if (place.century) stat.byCentury.set(place.century, (stat.byCentury.get(place.century) || 0) + weight);
    regionStats.set(regionId, stat);
  });
  const centurySet = new Set(visiblePlaces.map((place) => place.century).filter(Boolean));
  const countryStyles = new Map();
  if (centurySet.size === 1 && showRegions) {
    const onlyCentury = [...centurySet][0];
    const hue = islamapCenturyColor(onlyCentury);
    regionStats.forEach((stat, regionId) => {
      const regionName = islamapRegionName(regionId) || regionId;
      const tip = `${escapeHtml(regionName)}${subjectText ? ' — ' + escapeHtml(subjectText) : ''} — ق${onlyCentury}هـ<br>${stat.scholars} عالماً، ${stat.books} كتاباً، ${stat.cities.size} مدينة`;
      (ISLAMAP_COUNTRIES[regionId] || []).forEach((name) => {
        countryStyles.set(name, { color: hue, tip });
      });
    });
  }
  const regions = [...countryStyles.entries()].map(([name, style]) => ({
    name,
    itemStyle: { areaColor: style.color },
    label: { show: false },
    tooltip: { formatter: style.tip }
  }));
  const grouped = new Map();
  visiblePlaces.forEach((place) => {
    const group = grouped.get(place.id) || { ...place, parts: [], total: 0, centuries: new Set() };
    group.parts.push(place);
    group.total += place.count || 0;
    if (place.century) group.centuries.add(place.century);
    grouped.set(place.id, group);
  });
  const used = islamapUsedIds(data);
  const placeIds = new Set(allPlaces.map((place) => place.id));
  const nodes = [];
  grouped.forEach((group) => {
    const located = islamapLocate(group.id, data);
    if (!located || located.water) return;
    const parts = group.parts.slice().sort((a, b) => (a.century || 0) - (b.century || 0));
    parts.forEach((part) => {
      if (part.century) legend.set(`ق${part.century}هـ`, islamapCenturyColor(part.century));
    });
    const regionName = islamapRegionName(group.region || ISLAMAP_CITY_REGION[group.id]);
    parts.forEach((part, index) => {
      const color = part.century ? islamapCenturyColor(part.century) : baseColor;
      const angle = parts.length <= 1 ? 0 : (index / parts.length) * Math.PI * 2;
      const radius = parts.length <= 1 ? 0 : 0.55;
      const scholars = part.scholars.length ? `<br>العلماء: ${part.scholars.map(escapeHtml).join('، ')}` : '';
      const books = part.books.length ? `<br>الكتب: ${part.books.map(escapeHtml).join('، ')}` : '';
      const note = part.note ? `<br>${escapeHtml(part.note)}` : '';
      const head = `${part.century ? 'ق' + part.century + 'هـ' : 'بلا قرن'}${part.count ? ' — ' + part.count + ' علماء' : ''}`;
      nodes.push({
        name: `${group.id}-${part.century || 'x'}-${index}`,
        value: [located.lng + Math.cos(angle) * radius, located.lat + Math.sin(angle) * radius, part.count || 0],
        symbolSize: showPlaces ? 16 : 0,
        itemStyle: { color, borderColor: color === '#eab308' ? '#713f12' : '#fff', borderWidth: 2 },
        labelText: located.name,
        tip: `<strong>${escapeHtml(located.name)}</strong>${regionName ? ' — ' + escapeHtml(regionName) : ''}<br>${islamapCoordTip(located.lng, located.lat)}<br>${head}${scholars}${books}${note}`,
        label: {
          show: showPlaces && index === 0,
          formatter: (params) => params.data.labelText,
          position: 'right',
          color: '#292524',
          fontFamily: `"${family}", Amiri, serif`,
          fontSize: size,
          textBorderColor: '#fff',
          textBorderWidth: 2
        }
      });
    });
  });
  ISLAMAP_CITIES.filter((city) => used.has(city[0]) && !placeIds.has(city[0])).forEach((city) => {
    const located = islamapLocate(city[0], data) || { lng: city[2], lat: city[3], name: city[1], water: city[4] === true };
    const item = islamapLookup(data.cities, city[0]);
    const value = item && (item.value || '') || '';
    remember(value);
    const label = [located.name, value, item && item.note, islamapCoordTip(located.lng, located.lat)].filter(Boolean).join(' — ');
    const waypoint = located.water;
    nodes.push({
      name: city[0],
      value: [located.lng, located.lat, 0],
      symbolSize: showCities ? (waypoint ? 7 : 11) : 0,
      itemStyle: { color: value ? islamapColor(value) : (waypoint ? ISLAMAP_SEA_COLOR : '#44403c'), borderColor: '#fff', borderWidth: 1 },
      labelText: located.name,
      tip: escapeHtml(label || city[1]),
      label: {
        show: showCities,
        formatter: (params) => params.data.labelText,
        position: 'right',
        color: '#292524',
        fontFamily: `"${family}", Amiri, serif`,
        fontSize: waypoint ? Math.max(11, size - 2) : size,
        textBorderColor: '#fff',
        textBorderWidth: 2
      }
    });
  });
  const lines = [];
  const framePoints = nodes.map((node) => node.value.slice(0, 2));
  (data.routes || []).forEach((route) => {
    const coords = islamapRouteCoords(route, data);
    if (!coords) return;
    coords.forEach((point) => framePoints.push(point));
    const kind = route.kind || route.type || 'land';
    const color = kind === 'sea' ? ISLAMAP_SEA_COLOR : (kind === 'portage' ? '#8c6a43' : '#6b3e26');
    const label = [route.label, route.year].filter(Boolean).join(' ');
    if (showRoutes) legend.set(kind === 'sea' ? 'مسار بحري' : (kind === 'portage' ? 'نقل على البر' : 'مسار بري'), color);
    lines.push({
      coords,
      lineStyle: { color, width: 2.2, type: kind === 'portage' ? 'dashed' : 'solid', opacity: showRoutes ? 1 : 0 },
      label: {
        show: showRoutes && !!label,
        formatter: label,
        position: 'middle',
        color: '#292524',
        fontFamily: `"${family}", Amiri, serif`,
        fontSize: Math.max(11, size - 1)
      },
      tooltip: { formatter: label }
    });
  });
  const frame = islamapFrame(framePoints);
  wrapper._frame = frame;
  const tips = {};
  regions.forEach((region) => { tips[region.name] = region.tooltip.formatter; });
  chart.setOption({
    backgroundColor: sea,
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        if (params.componentType === 'geo') return tips[params.name] || '';
        const tip = params.data && (params.data.tip || (params.data.tooltip && params.data.tooltip.formatter));
        return tip || '';
      }
    },
    geo: {
      map: 'islamap-world',
      roam: true,
      aspectScale: Math.cos((28 * Math.PI) / 180),
      center: frame.center,
      zoom: frame.zoom,
      scaleLimit: { min: 1, max: 16 },
      itemStyle: { areaColor: '#f4efe6', borderColor: '#b7aa96', borderWidth: 0.6 },
      emphasis: { label: { show: false }, itemStyle: { areaColor: '#e7dcc8' } },
      label: { show: false },
      tooltip: { show: false },
      regions
    },
    series: islamapGraticule(framePoints).concat([{
      type: 'scatter',
      coordinateSystem: 'geo',
      data: nodes,
      z: 5,
      labelLayout: { hideOverlap: true },
      emphasis: { scale: 1.18 }
    }, {
      type: 'lines',
      coordinateSystem: 'geo',
      polyline: true,
      data: lines,
      effect: { show: showRoutes, symbol: 'arrow', symbolSize: 8, period: 7, trailLength: 0 },
      lineStyle: { width: 2, opacity: showRoutes ? 1 : 0 }
    }])
  }, { notMerge: true });
  const legendHost = wrapper.querySelector('.islamap-legend');
  if (legendHost) {
    legendHost.innerHTML = [...legend.entries()].map(([name, color]) => `<span><i style="background:${color}"></i>${escapeHtml(name)}</span>`).join('');
  }
  const detailsHost = wrapper.querySelector('.islamap-details');
  if (detailsHost) {
    if (!visiblePlaces.length) {
      detailsHost.innerHTML = '';
    } else {
      const byCentury = new Map();
      visiblePlaces.forEach((place) => {
        const key = place.century || 0;
        if (!byCentury.has(key)) byCentury.set(key, []);
        byCentury.get(key).push(place);
      });
      detailsHost.innerHTML = [...byCentury.entries()].sort((a, b) => a[0] - b[0]).map(([century, places]) => {
        const scholars = places.reduce((sum, place) => sum + (place.count || 0), 0);
        const books = places.reduce((sum, place) => sum + place.books.length, 0);
        const rows = places.map((place) => {
          const names = place.scholars.length ? place.scholars.map(escapeHtml).join('، ') : 'لا أسماء في النص';
          const works = place.books.length ? ` — الكتب: ${place.books.map(escapeHtml).join('، ')}` : '';
          return `<span><strong>${escapeHtml(place.name)}</strong>${place.count ? ' ' + place.count : ''}: ${names}${works}</span>`;
        }).join('<br>');
        return `<div class="islamap-era"><strong>${century ? 'ق' + century + 'هـ' : 'بلا قرن'} — ${places.length} مدينة، ${scholars} عالماً، ${books} كتاباً</strong><br>${rows}</div>`;
      }).join('');
    }
  }
  requestAnimationFrame(() => chart.resize());
}

function fitIslamap(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return;
  const frame = wrapper._frame || ISLAMAP_VIEW;
  const series = (chart.getOption().series || [])[0];
  if (series && series.type === 'map') {
    chart.setOption({ series: [{ center: frame.center, zoom: frame.zoom }] });
    return;
  }
  chart.setOption({ geo: { center: frame.center, zoom: frame.zoom } });
}

async function shareIslamapImage(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart || typeof window.shareCapturedImage !== 'function') return;
  const url = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: wrapper._bg || '#e7f0f6' });
  let blob = null;
  try { blob = await (await fetch(url)).blob(); } catch (err) { blob = null; }
  await window.shareCapturedImage(blob, echartVisualTitle(wrapper, 'خارطة'), 'تعذر تجهيز صورة الخارطة للمشاركة');
}

function downloadIslamapShot(wrapper) {
  const chart = wrapper && wrapper._echart;
  if (!chart) return;
  const title = echartVisualTitle(wrapper, 'خارطة');
  const link = document.createElement('a');
  link.href = chart.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: wrapper._bg || '#e7f0f6' });
  link.download = `${title}.png`;
  document.body.appendChild(link);
  link.click();
  link.remove();
}

function setIslamapExpanded(wrapper, expanded) {
  if (!wrapper) return;
  if (expanded) {
    if (!wrapper.classList.contains('is-expanded')) {
      wrapper._homeParent = wrapper.parentNode;
      wrapper._homeNext = wrapper.nextSibling;
      document.body.appendChild(wrapper);
    }
    wrapper.classList.add('is-expanded');
  } else {
    wrapper.classList.remove('is-expanded');
    if (wrapper._homeParent) wrapper._homeParent.insertBefore(wrapper, wrapper._homeNext);
  }
  requestAnimationFrame(() => { if (wrapper._echart) wrapper._echart.resize(); });
}

if (!window._islamapClicksBound) {
  window._islamapClicksBound = true;
  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-islamap-share], [data-islamap-fit], [data-islamap-reset], [data-islamap-shot], [data-islamap-expand], [data-islamap-close], [data-islamap-code]');
    if (!button) return;
    const wrapper = button.closest('.islamap-render-wrapper');
    if (!wrapper) return;
    event.preventDefault();
    if (button.dataset.islamapFit) { fitIslamap(wrapper); return; }
    if (button.dataset.islamapReset) { fitIslamap(wrapper); paintIslamap(wrapper); return; }
    if (button.dataset.islamapShare) { shareIslamapImage(wrapper); return; }
    if (button.dataset.islamapShot) { downloadIslamapShot(wrapper); return; }
    if (button.dataset.islamapCode) {
      const code = wrapper.querySelector('.echart-code');
      if (code) code.hidden = !code.hidden;
      return;
    }
    setIslamapExpanded(wrapper, button.dataset.islamapClose ? false : !wrapper.classList.contains('is-expanded'));
  });
  document.addEventListener('change', (event) => {
    const control = event.target.closest('[data-islamap-layer], [data-islamap-era], [data-islamap-font], [data-islamap-size], [data-islamap-bg]');
    if (!control) return;
    const wrapper = control.closest('.islamap-render-wrapper');
    if (!wrapper) return;
    drawIslamap(wrapper);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const open = document.querySelector('.islamap-render-wrapper.is-expanded');
    if (open) setIslamapExpanded(open, false);
  });
}

async function requestChatIslamap(type) {
  if (chatGraphBusy) return;
  const session = chatSessions.find(item => item.id === activeSessionId);
  const source = session && [...session.messages].reverse().find(item => item.role === 'assistant' && !item.chart_kind && !item.map_kind && stripChartFences(item.content).length > 40);
  if (!source) {
    if (typeof showToast === 'function') showToast('لا توجد نتيجة سابقة لرسم خارطتها');
    return;
  }
  const control = startChatRun();
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.innerHTML = `<div class="message-avatar">مج</div><div class="message-content"><span class="graph-wait-note">جارٍ استخلاص البيانات ثم اختيار الخارطة والإحداثيات، فضلاً انتظر</span></div>`;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  const material = stripChartFences(source.content).slice(0, 36000);
  const selectedModel = document.getElementById('chatModelSelect')?.value
    || localStorage.getItem('almojtahed_active_chat_model')
    || '';
  if (!selectedModel) {
    if (typingBubble.parentNode) typingBubble.remove();
    endChatRun();
    if (typeof showToast === 'function') showToast('اختر النموذج من القائمة المنسدلة قبل الرسم');
    return;
  }
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}
  try {
    const response = await fetch('/api/islamap/compose', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        text: material,
        kind: type,
        model: selectedModel,
        api_key: savedKeys.openrouter || '',
        tavily_key: (typeof readTavilyKey === 'function' ? readTavilyKey() : '') || savedKeys.tavily || ''
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'تعذر رسم الخارطة');
    if (typingBubble.parentNode) typingBubble.remove();
    session.messages.push({
      role: 'assistant',
      content: data.reply || 'تعذر إظهار الخارطة.',
      model: data.model || selectedModel,
      map_kind: type
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    if (typingBubble.parentNode) typingBubble.remove();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
    } else if (typeof showToast === 'function') showToast(err.message || 'تعذر رسم الخارطة');
  } finally {
    endChatRun();
  }
}

function insertIslamapKind(select) {
  const type = select.value;
  select.value = '';
  select.dispatchEvent(new CustomEvent('theme-select-sync'));
  if (!type) return;
  requestChatIslamap(type);
}

window.insertIslamapKind = insertIslamapKind;
window.requestChatIslamap = requestChatIslamap;
window.renderIslamapBlocks = renderIslamapBlocks;

function insertGraphKind(select) {
  const type = select.value;
  const inputId = select.dataset.graphTarget || 'chatInputText';
  select.value = '';
  select.dispatchEvent(new CustomEvent('theme-select-sync'));
  if (!type) return;
  if (inputId === 'chatInputText') {
    requestChatGraph(type);
    return;
  }
  applyChatOutputTemplate(type, inputId);
}

window.insertGraphKind = insertGraphKind;
window.applyChatOutputTemplate = applyChatOutputTemplate;
window.autoRenderChatInteractiveWidgets = autoRenderChatInteractiveWidgets;
window.renderEchartsBlocks = renderEchartsBlocks;
window.zoomChatMarkmap = zoomChatMarkmap;
window.fitChatMarkmap = fitChatMarkmap;
window.fitChatIsnad = fitChatIsnad;
window.toggleChatCodeBlock = toggleChatCodeBlock;

// نمط توزيع واستدعاء الوكلاء المساعدين في الشات الذكي (متوازي vs مباشر - حفظ خط الرجعة)
// وضع «MCP خام» أُزيل من الواجهة بطلب ما قبل النشر — يُطفأ قسرًا ولو كان مفعّلًا من قبل
window.chatRawMcp = false;
try { localStorage.removeItem('almojtahed_chat_raw_mcp'); } catch (e) {}

window.toggleChatRawMcp = function() {
  window.chatRawMcp = !window.chatRawMcp;
  localStorage.setItem('almojtahed_chat_raw_mcp', window.chatRawMcp ? '1' : '0');
  updateChatRawMcpUI();
  if (typeof showToast === 'function') {
    showToast(window.chatRawMcp
      ? '🔌 وضع MCP الخام مفعّل: النموذج يقود أدوات المغني مباشرة، بلا وكلاء، مع ضبط إحالات فقط'
      : '↩️ عودة إلى الوضع المعتاد (وكلاء وتوجيه واسترجاع)', 3000);
  }
};

window.updateChatRawMcpUI = function() {
  const btn = document.getElementById('chatRawMcpToggleBtn');
  if (!btn) return;
  btn.classList.toggle('mode-raw', !!window.chatRawMcp);
  btn.title = window.chatRawMcp
    ? 'وضع MCP الخام مفعّل الآن: النموذج مع أدوات المغني فقط وقاعدة إحالة واحدة تضبط النقل والعزو، بلا وكلاء ولا استرجاع مسبق (انقر للإيقاف)'
    : 'MCP خام مباشر: النموذج المختار يقود أدوات خادم المغني بنفسه كما يفعل أي عميل MCP خارجي — بلا وكلاء ولا خط استرجاع، مع قاعدة إحالة واحدة تضبط النقل والعزو فقط (انقر للتفعيل)';
};

window.chatAgentDispatchMode = localStorage.getItem('almojtahed_chat_dispatch_mode') || 'parallel';

window.toggleChatDispatchMode = function() {
  window.chatAgentDispatchMode = (window.chatAgentDispatchMode === 'direct') ? 'parallel' : 'direct';
  localStorage.setItem('almojtahed_chat_dispatch_mode', window.chatAgentDispatchMode);
  updateChatDispatchModeUI();
  if (typeof showToast === 'function') {
    const isDirect = window.chatAgentDispatchMode === 'direct';
    showToast(isDirect 
      ? '🎯 تم تفعيل النمط المباشر الموحد (استدعاء النموذج الرئيسي فقط - خط الرجعة)'
      : '⚡ تم تفعيل النمط التوكيلي الموزع (استدعاء نماذج الوكلاء المحددين بالتوازي)', 3000);
  }
};

window.updateChatDispatchModeUI = function() {
  const btn = document.getElementById('chatDispatchModeToggleBtn');
  const icon = document.getElementById('chatDispatchModeIcon');
  const txt = document.getElementById('chatDispatchModeText');
  if (typeof updateCompareDispatchModeUI === 'function') updateCompareDispatchModeUI();
  if (!btn) return;
  const isDirect = window.chatAgentDispatchMode === 'direct';
  if (isDirect) {
    btn.classList.add('mode-direct');
    if (icon) icon.textContent = '🎯';
    if (txt) txt.textContent = 'موحد مباشر';
    btn.title = 'النمط المباشر الموحد: دمج الشواهد وتمريرها دفعة واحدة لنموذج الشات (خط الرجعة) - انقر للتبديل للتوزيع المتوازي ⚡';
  } else {
    btn.classList.remove('mode-direct');
    if (icon) icon.textContent = '⚡';
    if (txt) txt.textContent = 'توزيع متوازي';
    btn.title = 'النمط التوكيلي الموزع: استدعاء نماذج الوكلاء المخصصة بالتوازي وضخ الخلاصات للنموذج المختار - انقر للتبديل للمباشر 🎯';
  }
};

// =============================================================================
// إدارة واستدعاء الأدوات المساعدة داخل الشات (التشجير، الشارتات، الأسانيد، الحساب)
// =============================================================================
const CHAT_ENABLED_TOOLS_KEY = 'almojtahed_chat_enabled_tools';
let _cachedToolsForChat = [];

function getChatEnabledToolIds() {
  let ids = ['markmap_mindmap', 'charts_metrics', 'echarts_charts'];
  try {
    const saved = localStorage.getItem(CHAT_ENABLED_TOOLS_KEY);
    if (saved) ids = JSON.parse(saved);
  } catch (e) {
    console.error('Error reading chat enabled tools:', e);
  }
  if (!Array.isArray(ids)) ids = ['markmap_mindmap', 'charts_metrics', 'echarts_charts'];
  if (localStorage.getItem('almojtahed_echarts_chat_added') !== '1') {
    if (!ids.includes('echarts_charts')) ids.push('echarts_charts');
    try {
      localStorage.setItem(CHAT_ENABLED_TOOLS_KEY, JSON.stringify(ids));
      localStorage.setItem('almojtahed_echarts_chat_added', '1');
    } catch (e) {}
  }
  if (localStorage.getItem('almojtahed_islamap_chat_added') !== '1') {
    if (!ids.includes('islamap_map')) ids.push('islamap_map');
    try {
      localStorage.setItem(CHAT_ENABLED_TOOLS_KEY, JSON.stringify(ids));
      localStorage.setItem('almojtahed_islamap_chat_added', '1');
    } catch (e) {}
  }
  return ids;
}

async function fetchAllToolsForChat() {
  if (window.toolsState && Array.isArray(window.toolsState.tools) && window.toolsState.tools.length > 0) {
    _cachedToolsForChat = window.toolsState.tools;
    return _cachedToolsForChat;
  }
  try {
    const res = await fetch('/api/tools');
    if (res.ok) {
      const data = await res.json();
      _cachedToolsForChat = (data.tools || (Array.isArray(data) ? data : [])).map(t => ({
        ...t,
        tool_type: t.tool_type || (t.type === 'python_script' ? 'python_code' : 'ready_web_lib'),
        description: t.description || t.desc || '',
        name: t.name || t.id
      }));
      return _cachedToolsForChat;
    }
  } catch (e) {
    console.warn('Could not fetch tools for chat:', e);
  }
  return _cachedToolsForChat;
}

// بناء القالب التوجيهي والمثال المطلوب عند استدعاء الأداة في الشات
function buildToolPromptTemplate(tool) {
  const toolName = tool.name || 'الأداة المساعدة';
  if (tool.architect_spec || tool.application_instruction || tool.example_input) {
    const spec = tool.architect_spec || {};
    const exampleInput = tool.example_input || spec.example_input || tool.mock_data || tool.mock_test_data || {};
    const exampleOutput = tool.example_output || spec.example_output || {};
    return `طبق أداة «${toolName}» على ناتج البحث الجاهز السابق في هذه المحادثة.

[عقد تطبيق الأداة]:
- البيانات هي ناتج البحث الجاهز الذي أنتجته من مخزن الشاملة في هذه المحادثة أو المشروع؛ لا تسأل الباحث عن مصدرها ولا تطلب منه إدخالها.
- استخرج الحقول من ناتج البحث وفق المثال، ثم أخرج النتيجة بالشكل الذي صممت له الأداة تلقائياً: ${spec.output_kind || spec.display || tool.description || tool.desc || ''}
- تعليمات التطبيق: ${tool.application_instruction || spec.application_instruction || tool.description || tool.desc || ''}
- مثال لمدخل من ناتج بحث جاهز:
${typeof exampleInput === 'string' ? exampleInput : JSON.stringify(exampleInput, null, 2)}
- مثال للمخرج المطلوب:
${typeof exampleOutput === 'string' ? exampleOutput : JSON.stringify(exampleOutput, null, 2)}

ما أريده من هذه الأداة تحديداً: (فضلا حدد هنا ما تريده من هذه الأداة)`;
  }
  let exampleStr = '';

  // استخراج المثال من mock_data أو mock_test_data
  let mock = tool.mock_data || tool.mock_test_data;
  if (typeof mock === 'string') {
    try {
      mock = JSON.parse(mock);
    } catch (e) {
      exampleStr = mock.trim();
    }
  }

  if (!exampleStr && mock && typeof mock === 'object') {
    if (mock.markdown) {
      exampleStr = String(mock.markdown).trim();
    } else {
      exampleStr = JSON.stringify(mock, null, 2);
    }
  }

  if (!exampleStr && tool.test_input) {
    exampleStr = typeof tool.test_input === 'string' ? tool.test_input.trim() : JSON.stringify(tool.test_input, null, 2);
  }

  if (!exampleStr) {
    exampleStr = (tool.description || tool.desc || 'لا يوجد مثال مدون للأداة').trim();
  }

  return `استخدم هذه الاداة (فضلا حدد هنا ما تريده من هذه الأداة)\n\n[تنبيه للنموذج بكيفية الإخراج واستخدام الأداة: ${toolName}]:\n${exampleStr}`;
}

const CHAT_PROMPT_ONLY_TOOLS = new Set(['markmap_mindmap', 'charts_metrics', 'echarts_charts', 'islamap_map', 'astronomy_hijri_sync', 'hadith_isnad_tree', 'web_nasa_catalog', 'coc_markmap']);

function toolRunsInBackground(tool) {
  if (!tool || CHAT_PROMPT_ONLY_TOOLS.has(tool.id)) return false;
  return true;
}

// عند الضغط على زر الأداة في الشريط الجانبي للشات
async function useToolInChatPrompt(toolId) {
  let tools = await fetchAllToolsForChat();
  try {
    const res = await fetch('/api/tools');
    if (res.ok) {
      const data = await res.json();
      const list = data.tools || (Array.isArray(data) ? data : []);
      if (list.length) {
        tools = list.map(t => ({
          ...t,
          tool_type: t.tool_type || (t.type === 'python_script' ? 'python_code' : 'ready_web_lib'),
          description: t.description || t.desc || '',
          name: t.name || t.id
        }));
        _cachedToolsForChat = tools;
        if (window.toolsState) window.toolsState.tools = tools;
      }
    }
  } catch (e) {}
  const tool = (tools || []).find(t => t.id === toolId);
  if (!tool) {
    showToast('تعذر العثور على بيانات الأداة', true);
    return;
  }

  if (tool.id === 'echarts_charts') {
    requestChatEcharts('multi');
    return;
  }
  if (tool.id === 'islamap_map') {
    requestChatIslamap('full');
    return;
  }

  if (toolRunsInBackground(tool)) {
    await applyAdoptedToolInChat(tool);
    return;
  }

  const promptText = buildToolPromptTemplate(tool);
  const input = document.getElementById('chatInputText');
  if (input) {
    input.value = promptText;
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 260)}px`;

    // وضع التحديد التلقائي على عبارة (فضلا حدد هنا ما تريده من هذه الأداة)
    const targetPhrase = '(فضلا حدد هنا ما تريده من هذه الأداة)';
    const startIdx = promptText.indexOf(targetPhrase);
    input.focus();
    if (startIdx !== -1) {
      input.setSelectionRange(startIdx, startIdx + targetPhrase.length);
    } else {
      input.scrollTop = 0;
    }
  }

  // نسخ إلى الحافظة
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(promptText).catch(() => {});
  }

  showToast(`تم إدراج قالب «${tool.name}» في مربع المحادثة 🛠️`);
}

// عرض قائمة أزرار الأدوات المساعدة المفعلة في الشريط الجانبي للشات
async function renderChatAssistantTools() {
  const container = document.getElementById('chatAssistantToolsList');
  if (!container) return;

  const enabledIds = getChatEnabledToolIds();
  const tools = await fetchAllToolsForChat();

  const activeTools = tools.filter(t => enabledIds.includes(t.id) && t.enabled !== false && t.id !== 'echarts_charts' && t.id !== 'islamap_map');

  if (activeTools.length === 0) {
    container.innerHTML = `
      <div class="chat-tools-empty-hint">
        لا توجد أدوات مفعلة في الشات حالياً.
        <br>
        <button type="button" class="btn-flat-secondary" onclick="switchMainTab('tools')" style="margin-top: 6px; padding: 2px 8px; font-size: 11px; color: var(--accent-clay);">
          تفعيل أدوات من المستودع ⚙️
        </button>
      </div>
    `;
    return;
  }

  container.innerHTML = activeTools.map(t => {
    const isWeb = t.tool_type === 'ready_web_lib' || t.type === 'web_library';
    const executable = toolRunsInBackground(t);
    const icon = t.id === 'markmap_mindmap' ? '🌳' : (t.id === 'echarts_charts' ? '📈' : (isWeb ? '📊' : '⚙️'));
    const badge = executable ? 'تطبيق ⚡' : 'إدراج ✍️';
    const title = executable ? `تطبيق «${t.name}» بمكتباتها على ناتج البحث` : `إدراج قالب واستدعاء «${t.name}» في الشات`;
    return `
      <button type="button" class="btn-chat-tool-action" onclick="useToolInChatPrompt('${escapeHtml(t.id)}')" title="${escapeHtml(title)}">
        <span class="tool-btn-icon">${icon}</span>
        <span class="tool-btn-name">${escapeHtml(t.name)}</span>
        <span class="tool-btn-badge">${badge}</span>
      </button>
    `;
  }).join('');
}

function _extractToolImageSrc(output) {
  if (!output || typeof output !== 'object') return '';
  const raw = output.image_data_url || output.chart_image || output.image_base64 || output.png_base64 || output.chart_base64 || '';
  if (typeof raw !== 'string' || !raw.trim()) return '';
  const s = raw.trim();
  if (/^data:image\//i.test(s)) return s;
  return `data:image/png;base64,${s.replace(/\s+/g, '')}`;
}

function _extractToolHtmlOrVisual(output) {
  if (!output || typeof output !== 'object') return '';
  const directHtml = output.html || output.chart_html || output.styled_html || output.formatted_html || '';
  if (typeof directHtml === 'string' && directHtml.trim()) return directHtml;
  const svg = output.svg || output.chart_svg || output.diagram_svg || '';
  if (typeof svg === 'string' && svg.trim().includes('<svg')) {
    return `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>
      body{margin:0;padding:16px;background:#fff;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif;display:flex;justify-content:center;align-items:flex-start;}
      svg{max-width:100%;height:auto;display:block;}
    </style></head><body>${svg}</body></html>`;
  }
  const imgSrc = _extractToolImageSrc(output);
  if (imgSrc) {
    return `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>
      body{margin:0;padding:16px;background:#fff;text-align:center;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Tahoma,Arial,sans-serif;}
      img{max-width:100%;height:auto;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,0.08);}
    </style></head><body><img src="${imgSrc}" alt="مخرج الأداة" /></body></html>`;
  }
  return '';
}

function summarizeToolOutput(name, output) {
  const title = `نتيجة تطبيق أداة «${name}» على ناتج البحث:`;
  if (!output || typeof output !== 'object') return title;
  const lines = [title];
  if (output.issue) lines.push('', `**المسألة:** ${output.issue}`);
  if (output.range && (output.range.from || output.range.to)) {
    lines.push(`**المدى:** ${output.range.from ?? ''}–${output.range.to ?? ''} هـ`);
  }
  if (output.counts && typeof output.counts === 'object') {
    lines.push('', '**عدد القائلين:**');
    Object.entries(output.counts).forEach(([label, count]) => lines.push(`- ${label}: ${count}`));
  }
  if (Array.isArray(output.entries) && output.entries.length) {
    lines.push('', '| الفقيه | السنة | القول |', '| --- | --- | --- |');
    output.entries.forEach((entry) => {
      lines.push(`| ${entry.name || ''} | ${entry.year ?? ''} | ${entry.position || entry.القول || ''} |`);
    });
  }
  const textBody = output.markdown || output.formatted_text || output.result_text || output.output_text || output.formatted || output.report || output.summary || '';
  if (typeof textBody === 'string' && textBody.trim()) {
    lines.push('', textBody.trim());
  }
  if (output.status === 'error' || (output.message && !textBody)) {
    lines.push('', String(output.message || 'لم تُنتج الأداة نتيجة من هذا النص.'));
  }
  const hasVisual = Boolean(plotlyFigureFromOutput(output) || _extractToolHtmlOrVisual(output));
  if (lines.length === 1 && !hasVisual) {
    // تحويل تلقائي لأي قائمة عناصر مهيكلة (مثل extracted_conversions / results / rows) إلى جدول ماركداون عربي نظيف بدل JSON الخام (v1.15.12)
    const listEntry = Object.entries(output).find(([, v]) => Array.isArray(v) && v.length > 0 && typeof v[0] === 'object' && v[0] !== null);
    if (listEntry) {
      const rowsArr = listEntry[1].slice(0, 80);
      const colSet = new Set();
      rowsArr.forEach(item => Object.keys(item || {}).forEach(k => colSet.add(k)));
      const cols = [...colSet].slice(0, 8);
      const fmtCell = (val) => {
        if (val == null) return '—';
        if (typeof val === 'object' && !Array.isArray(val)) {
          return Object.entries(val).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${v}`).join(' · ').replace(/\|/g, '،');
        }
        if (Array.isArray(val)) return val.map(x => (typeof x === 'object' ? JSON.stringify(x) : String(x))).join('، ').replace(/\|/g, '،');
        return String(val).replace(/\n+/g, ' ').replace(/\|/g, '،');
      };
      if (cols.length) {
        if (output.note) lines.push('', String(output.note));
        lines.push('', `| # | ${cols.map(c => c.replace(/_/g, ' ')).join(' | ')} |`, `| --- | ${cols.map(() => '---').join(' | ')} |`);
        rowsArr.forEach((item, idx) => {
          lines.push(`| ${idx + 1} | ${cols.map(c => fmtCell(item[c])).join(' | ')} |`);
        });
      }
    }
  }
  if (lines.length === 1 && !hasVisual) {
    const preview = { ...output };
    ['html', 'chart_html', 'styled_html', 'formatted_html', 'svg', 'chart_svg', 'diagram_svg', 'image_base64', 'png_base64', 'chart_base64', 'image_data_url', 'chart_image', 'figure_json', 'html_path'].forEach(k => delete preview[k]);
    lines.push('', '```json', JSON.stringify(preview, null, 2), '```');
  }
  return lines.join('\n');
}

function plotlyFigureFromOutput(output) {
  const figure = output && output.figure_json;
  if (!figure || !Array.isArray(figure.data) || !figure.data.length) return null;
  return { data: figure.data, layout: figure.layout || {} };
}

function formatAppliedToolOutput(name, output) {
  const title = `نتيجة تطبيق أداة «${name}» على ناتج البحث:`;
  if (output == null) return { markdown: `${title}\n\nلم تُرجع الأداة نتيجة.`, html: '', figure: null };
  if (typeof output === 'string') {
    const trimmed = output.trim();
    if (trimmed.startsWith('<svg')) {
      return { markdown: title, html: _extractToolHtmlOrVisual({ svg: trimmed }), figure: null };
    }
    if (trimmed.startsWith('<')) return { markdown: title, html: trimmed, figure: null };
    return { markdown: `${title}\n\n${trimmed}`, html: '', figure: null };
  }
  if (typeof output === 'object') {
    const figure = plotlyFigureFromOutput(output);
    const html = figure ? '' : _extractToolHtmlOrVisual(output);
    return { markdown: summarizeToolOutput(name, output), html, figure };
  }
  return { markdown: `${title}\n\n${String(output)}`, html: '', figure: null };
}

function placeToolResultHtml(node, html) {
  if (!node || !html) return;
  const wrap = document.createElement('div');
  wrap.style.cssText = 'border:1px solid var(--border-subtle);border-radius:10px;overflow:hidden;background:#fff;margin-top:8px;';

  const bar = document.createElement('div');
  bar.style.cssText = 'display:flex;align-items:center;justify-content:flex-end;gap:6px;padding:6px 10px;background:#f8fafc;border-bottom:1px solid #e2e8f0;direction:rtl;font-size:12px;';

  const mkBtn = (label, onClick) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.style.cssText = 'border:1px solid #cbd5e1;background:#fff;color:#334155;border-radius:6px;padding:3px 9px;font-size:12px;cursor:pointer;';
    b.addEventListener('click', onClick);
    return b;
  };

  bar.appendChild(mkBtn('📋 نسخ النص', () => {
    try {
      const tmp = document.createElement('div');
      tmp.innerHTML = html;
      tmp.querySelectorAll('script,style').forEach(el => el.remove());
      const txt = (tmp.innerText || tmp.textContent || '').trim();
      if (txt && navigator.clipboard) {
        navigator.clipboard.writeText(txt);
        if (typeof showToast === 'function') showToast('تم نسخ النص المنسّق ✅');
      }
    } catch (e) {}
  }));

  bar.appendChild(mkBtn('🔍 فتح مستقل', () => {
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank', 'noopener');
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }));

  bar.appendChild(mkBtn('⬇️ حفظ HTML', () => {
    const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `almoghni-tool-output-${Date.now()}.html`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }));

  const frame = document.createElement('iframe');
  frame.title = 'مخرج الأداة';
  frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups');
  frame.style.width = '100%';
  frame.style.height = '420px';
  frame.style.border = '0';
  frame.style.display = 'block';
  frame.style.background = '#fff';
  frame.srcdoc = html;
  frame.addEventListener('load', () => {
    try {
      const doc = frame.contentDocument;
      if (!doc || !doc.body) return;
      const syncH = () => {
        const h = Math.max(doc.body.scrollHeight || 0, doc.documentElement ? doc.documentElement.scrollHeight : 0);
        if (h > 40) frame.style.height = `${Math.min(920, Math.max(240, h + 28))}px`;
      };
      syncH();
      setTimeout(syncH, 350);
    } catch (e) {}
  });

  wrap.appendChild(bar);
  wrap.appendChild(frame);
  node.replaceChildren(wrap);
}

async function mountChatToolFigures(container, session) {
  if (!container || !session) return;
  const figures = [...container.querySelectorAll('[data-tool-figure="1"]')];
  const htmlNodes = [...container.querySelectorAll('[data-tool-html="1"]')];
  if (figures.length) {
    try {
      await loadAdoptedToolScript('https://cdn.plot.ly/plotly-2.35.2.min.js');
    } catch (e) {}
  }
  figures.forEach((node) => {
    if (node.dataset.mounted === '1') return;
    node.dataset.mounted = '1';
    const index = Number(node.getAttribute('data-tool-index'));
    const figure = session.messages[index] && session.messages[index].tool_figure;
    if (window.Plotly && figure) {
      window.Plotly.newPlot(node, figure.data || [], figure.layout || {}, { responsive: true, displaylogo: false });
    } else {
      node.textContent = 'تعذر تحميل مكتبة الرسم، والجدول أعلاه هو نتيجة الأداة.';
    }
  });
  htmlNodes.forEach((node) => {
    if (node.dataset.mounted === '1') return;
    node.dataset.mounted = '1';
    const index = Number(node.getAttribute('data-tool-index'));
    const html = session.messages[index] && session.messages[index].tool_html;
    placeToolResultHtml(node, html);
  });
}

async function loadAdoptedToolScript(url) {
  if (!url || document.querySelector(`script[data-tool-src="${CSS.escape(url)}"]`)) return;
  await new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = url;
    script.async = false;
    script.dataset.toolSrc = url;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`تعذر تحميل المكتبة: ${url}`));
    document.head.appendChild(script);
  });
}

async function mountAdoptedWebTool(mount, spec, researchText) {
  if (!mount || !spec) return;
  const urls = Array.isArray(spec.cdn_urls) ? spec.cdn_urls.slice() : [];
  if (spec.library_url && /^https:\/\/.+\.js(?:\?|$)/.test(spec.library_url) && !urls.includes(spec.library_url)) {
    urls.push(spec.library_url);
  }
  mount.innerHTML = '<span class="tool-coder-spinner" aria-hidden="true"></span> جارٍ تحميل مكتبات الأداة في الصفحة. فضلاً الانتظار.';
  try {
    for (const url of urls) await loadAdoptedToolScript(url);
    mount.innerHTML = '';
    const data = { research_text: researchText, text: researchText, content: researchText, answer: researchText };
    if (spec.init_script) {
      const runner = new Function('input', 'mount', 'data', 'researchText', spec.init_script);
      runner(researchText, mount, data, researchText);
    }
    if (!mount.childNodes.length) {
      mount.textContent = urls.length
        ? 'حُمّلت مكتبات الأداة، ولم ترسم نتيجة داخل اللوحة.'
        : 'الأداة بلا سكربت عرض يمكن تشغيله في الصفحة.';
    }
  } catch (err) {
    mount.textContent = `تعذر تشغيل مكتبة الأداة في الصفحة: ${err.message}`;
  }
}

function mountChatAppliedWebTools(container, session) {
  if (!container || !session) return;
  container.querySelectorAll('[data-tool-web="1"]').forEach((mount) => {
    if (mount.dataset.mounted === '1') return;
    mount.dataset.mounted = '1';
    const index = Number(mount.getAttribute('data-tool-index'));
    const spec = session.messages[index] && session.messages[index].tool_web;
    let researchText = '';
    for (let i = index - 1; i >= 0; i -= 1) {
      const message = session.messages[i];
      if (message && message.role === 'assistant' && message.content && !message.tool_applied) {
        researchText = message.content;
        break;
      }
    }
    mountAdoptedWebTool(mount, spec, researchText);
  });
}

async function applyStoredResearchTool(tool, researchText) {
  const res = await fetch('/api/tools/apply', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tool_id: tool.id, research_text: researchText || '' })
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.success === false) {
    return { ok: false, error: data.detail || data.error || data.message || 'تعذر تطبيق الأداة' };
  }
  if (data.kind === 'web') {
    return {
      ok: true,
      kind: 'web',
      markdown: `نتيجة تطبيق أداة «${tool.name}» تُعرض بلوحتها بعد تحميل مكتباتها.`,
      web: {
        init_script: data.init_script || '',
        cdn_urls: data.cdn_urls || [],
        library_url: data.library_url || ''
      }
    };
  }
  const rendered = formatAppliedToolOutput(tool.name, data.output);
  return { ok: true, kind: 'python', markdown: rendered.markdown, html: rendered.html || '', figure: rendered.figure || null };
}

let chatToolApplyBusy = false;

async function applyAdoptedToolInChat(tool) {
  if (chatToolApplyBusy) return;
  const session = (typeof chatSessions !== 'undefined' ? chatSessions : []).find(s => s.id === activeSessionId);
  if (!session) {
    if (typeof showToast === 'function') showToast('افتح محادثة فيها نتيجة بحث أولاً', true);
    return;
  }
  const source = [...session.messages].reverse().find(m => m.role === 'assistant' && m.content && !m.tool_applied);
  if (!source || !String(source.content).trim()) {
    if (typeof showToast === 'function') showToast('طبّق الأداة بعد ظهور نتيجة البحث في المحادثة', true);
    return;
  }
  chatToolApplyBusy = true;
  const container = document.getElementById('chatMessagesContainer');
  const wait = document.createElement('div');
  wait.className = 'message-bubble assistant';
  wait.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span class="tool-coder-spinner" aria-hidden="true"></span>
      جارٍ تطبيق «${escapeHtml(tool.name || 'الأداة')}» بمكتباتها المنصّبة. فضلاً الانتظار.
    </div>
  `;
  if (container) {
    container.appendChild(wait);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  try {
    const applied = await applyStoredResearchTool(tool, source.content);
    if (!applied.ok) throw new Error(applied.error || 'تعذر تطبيق الأداة');
    session.messages.push({
      role: 'assistant',
      content: applied.markdown,
      tool_html: applied.html || '',
      tool_figure: applied.figure || null,
      tool_web: applied.web || null,
      tool_applied: true
    });
    if (typeof saveChatSessions === 'function') saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    session.messages.push({
      role: 'assistant',
      content: `تعذر تطبيق أداة «${tool.name || 'الأداة'}»: ${err.message}`,
      tool_applied: true
    });
    if (typeof saveChatSessions === 'function') saveChatSessions();
    renderSessionMessages(activeSessionId);
  } finally {
    chatToolApplyBusy = false;
    if (wait.parentNode) wait.remove();
  }
}

window.formatAppliedToolOutput = formatAppliedToolOutput;
window.applyStoredResearchTool = applyStoredResearchTool;
window.mountAdoptedWebTool = mountAdoptedWebTool;
window.placeToolResultHtml = placeToolResultHtml;
window.mountChatToolFigures = mountChatToolFigures;

/* «تعليق وشرح مختصر»: تخصصات بأيقونات وكتب ثابتة معتمدة لكل فن،
   يبحث النقر على أيقونة في كتب ذلك الفن وحده (١٠ شواهد، وسياق
   لا يتجاوز ٦٤٠٠٠) ويخرج شرحًا مختصرًا للنص المحدد */
const SELECTION_RESEARCH_KINDS = [
  { id: 'tafsir', label: 'تفسير', icon: '📖', angle: 'من جهة التفسير: المعنى الإجمالي وبيان غريب الألفاظ وخلاصة أقوال المفسرين',
    books: ['جامع البيان عن تأويل آي القرآن', 'الجامع لأحكام القرآن', 'التحرير والتنوير', 'تيسير الكريم الرحمن'] },
  { id: 'fiqh', label: 'فقه', icon: '⚖️', angle: 'من الجهة الفقهية: صورة المسألة وأبرز الأقوال والأدلة',
    books: ['الاستذكار', 'بداية المجتهد ونهاية المقتصد', 'المغني لابن قدامة', 'الموسوعة الفقهية الكويتية'] },
  { id: 'aqeeda', label: 'عقيدة', icon: '🕌', angle: 'من الناحية العقدية: تقرير عقيدة أهل السنة والجماعة وأدلتها',
    books: ['فتح المجيد شرح كتاب التوحيد', 'العقيدة الواسطية', 'شرح العقيدة الطحاوية', 'العقيدة التدمرية', 'الاعتصام', 'الملل والنحل', 'العواصم من القواصم'] },
  { id: 'hadith', label: 'حديث', icon: '📜', angle: 'من جهة شرح الحديث: المعنى الإجمالي وفقه الحديث وأبرز فوائده',
    books: ['فتح الباري شرح صحيح البخاري', 'نيل الأوطار', 'طرح التثريب', 'شرح صحيح مسلم'] },
  { id: 'takhrij', label: 'تخريج', icon: '🔍', angle: 'من جهة التخريج: مصادر الحديث ودرجته وخلاصة أقوال المحدثين فيه',
    books: ['تحفة الأشراف بمعرفة الأطراف', 'التلخيص الحبير', 'نصب الراية', 'إرواء الغليل', 'سلسلة الأحاديث الصحيحة', 'سلسلة الأحاديث الضعيفة'] },
  { id: 'usul', label: 'أصول وقواعد ومقاصد', icon: '🧭', angle: 'من جهة أصول الفقه والقواعد والمقاصد: الأصل أو القاعدة المؤثرة في النص وخلاصتها',
    books: ['الموافقات', 'روضة الناظر وجنة المناظر - ت شعبان', 'تقرير القواعد وتحرير الفوائد', 'المنثور في القواعد', 'الفروق للقرافي', 'الأشباه والنظائر للسيوطي'] },
  { id: 'language', label: 'لغة', icon: '✒️', angle: 'من الجهة اللغوية: معاني الألفاظ وغريبها وشواهدها',
    books: ['لسان العرب', 'تاج العروس من جواهر القاموس', 'المصباح المنير في غريب الشرح الكبير', 'النهاية في غريب الحديث والأثر', 'غريب الحديث - ابن قتيبة'] },
  { id: 'tarikh', label: 'تاريخ', icon: '🏺', angle: 'من الجهة التاريخية: سياق الخبر أو الحدث وخلاصة ما ذكره المؤرخون',
    books: ['تاريخ الرسل والملوك', 'الكامل في التاريخ', 'البيان المغرب', 'البداية والنهاية', 'كتاب العبر', 'تاريخ ابن حجي', 'شذرات الذهب في أخبار من ذهب', 'تاريخ اليمن', 'نزهة النظار', 'مرآة الحرمين', 'تاريخ الدولة العلية العثمانية'] },
  { id: 'sira', label: 'سيرة وتراجم', icon: '👥', angle: 'من جهة السيرة والتراجم: تعريف موجز بصاحب الترجمة أو خبر السيرة المتعلق بالنص',
    books: ['الأعلام للزركلي', 'سير أعلام النبلاء - ط الرسالة', 'وفيات الأعيان', 'الديباج المذهب في معرفة أعيان علماء المذهب', 'شذرات الذهب في أخبار من ذهب', 'تاريخ دمشق لابن عساكر', 'تاريخ بغداد - ت بشار', 'الإصابة في تمييز الصحابة', 'تقريب التهذيب', 'الروض الأنف في شرح سيرة ابن هشام - ت الوكيل'] },
  { id: 'mudun', label: 'مدن وأماكن', icon: '🗺️', angle: 'من جهة البلدان والأماكن: تحديد الموضع المذكور ووصفه',
    books: ['فتوح البلدان', 'معجم البلدان', 'الاعتبار'] },
  { id: 'fatawa', label: 'فتاوى', icon: '🧾', angle: 'من جهة الفتاوى: خلاصة ما أفتى به العلماء في مسألة النص',
    books: ['مجموع الفتاوى', 'فتاوى الرملي', 'الفتاوى الهندية', 'مجموع فتاوى ابن باز', 'مجموع فتاوى ابن عثيمين'] }
];

const selectionResearch = {
  text: '',
  publishText: '',
  kindId: '',
  running: false
};

function selectionPublishSources(range, host) {
  /* مصادر حاشية النص المحدد: أختام cit داخل التحديد، أو تعريفات الحواشي
     المرقمة الواردة فيه، أو شواهد الرسالة بترتيب أرقامها (للتعليقات المختصرة) */
  const bubble = host ? host.closest('.message-bubble') : null;
  const root = bubble || host || document;
  const western = (v) => String(v || '')
    .replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
    .replace(/[۰-۹]/g, (d) => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
    .replace(/\D/g, '');
  const arabicDigits = (v) => String(v || '').replace(/\d/g, (d) => '٠١٢٣٤٥٦٧٨٩'[+d]);
  const sources = [];
  const seen = new Set();
  const push = (book, part, page) => {
    book = String(book || '').replace(/\s+/g, ' ').trim();
    if (!book) return;
    const key = `${book}|${part || ''}|${page || ''}`;
    if (seen.has(key)) return;
    seen.add(key);
    sources.push({ book, part: part || '', page: page || '' });
  };
  const fromSpan = (span) => push(
    span.getAttribute('data-book') || span.textContent,
    span.getAttribute('data-part'),
    span.getAttribute('data-page'));
  try {
    range.cloneContents().querySelectorAll('.cit-src, .cit-unresolved').forEach(fromSpan);
  } catch (e) { /* تحديد بلا أختام */ }
  const nums = [...new Set((range.toString().match(/\(\s*[٠-٩\d۰-۹]+\s*\)/g) || [])
    .map((m) => western(m)).filter(Boolean))];
  const findDef = (n) => {
    const byId = root.querySelector(`[id="fn${n}"], [id="paper-fn${n}"], [id$="-fn${n}"]`);
    if (byId) return byId;
    const ar = arabicDigits(n);
    for (const c of root.querySelectorAll('.footnote-item, .footnote-line, li, p')) {
      const t = (c.textContent || '').trim();
      if (t.startsWith(`(${n})`) || t.startsWith(`(${ar})`)) return c;
    }
    return null;
  };
  nums.forEach((n) => {
    const def = findDef(n);
    if (def) def.querySelectorAll('.cit-src, .cit-unresolved').forEach(fromSpan);
  });
  if (!sources.length && nums.length && bubble) {
    const idxm = (bubble.id || '').match(/chatMsg(\d+)/);
    const sess = (typeof chatSessions !== 'undefined' && typeof activeSessionId !== 'undefined')
      ? chatSessions.find((s) => s.id === activeSessionId) : null;
    const msgw = (idxm && sess && sess.messages[+idxm[1]]) ? sess.messages[+idxm[1]].witnesses : null;
    if (Array.isArray(msgw)) {
      nums.forEach((n) => {
        const w = msgw[parseInt(n, 10) - 1];
        if (w) push(w.title, w.part, w.page);
      });
    }
  }
  return sources.slice(0, 3);
}

function buildSelectionPublishText(range, host, selectedText) {
  const sources = selectionPublishSources(range, host);
  // إزالة أرقام الحواشي من المتن (٤)/(4) — يبقى مصدرها مذكورًا في الذيل
  let out = String(selectedText || '')
    .replace(/\s*[\[(]\s*[٠-٩\d۰-۹]{1,2}\s*[\])]/g, '')
    .replace(/[ \t]{2,}/g, ' ');
  if (sources.length) {
    out += '\n\n📚 المصدر: ' + sources.map((s) => {
      const loc = [];
      if (s.part) loc.push(`ج${s.part}`);
      if (s.page) loc.push(`ص${s.page}`);
      return `«${s.book}»${loc.length ? ` — ${loc.join('، ')}` : ''}`;
    }).join('؛ ');
  }
  out += '\n\n#فوائد_تراثية';
  return out;
}

function sendSelectionToDesign() {
  const overlay = document.getElementById('chatSelectOverlay');
  if (overlay) overlay.hidden = true;
  const raw = selectionResearch.publishText || selectionResearch.text;
  if (!raw) return;
  const text = String(raw).replace(/\s*#فوائد_تراثية\s*$/, '').trim();
  if (typeof switchMainTab === 'function') switchMainTab('designs');
  if (typeof switchPublishSection === 'function') switchPublishSection('designs');
  const input = document.getElementById('designIdeaInput');
  if (!input) {
    if (typeof showToast === 'function') showToast('مربع فكرة التصميم غير جاهز — حدّث الصفحة');
    return;
  }
  input.value = text;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  if (typeof setDesignTransferLock === 'function') setDesignTransferLock(true);
  input.scrollIntoView({ behavior: 'smooth', block: 'center' });
  input.focus();
  if (typeof showToast === 'function') showToast('نُقل النص مع مصدره إلى مربع التصميم مقفلًا — اختر الأبعاد ونوع التصميم ونموذج الصورة ثم اضغط «🎨 توليد التصميم» ليُرسل مباشرة إلى نموذج الصورة');
}

function publishSelectedText() {
  const overlay = document.getElementById('chatSelectOverlay');
  if (overlay) overlay.hidden = true;
  const text = selectionResearch.publishText || selectionResearch.text;
  if (!text) return;
  if (typeof window.openDesignTextPublish !== 'function') {
    if (typeof showToast === 'function') showToast('نافذة النشر غير جاهزة — حدّث الصفحة');
    return;
  }
  window.openDesignTextPublish(text, null);
}

function ensureChatSelectPanel() {
  let overlay = document.getElementById('chatSelectOverlay');
  if (overlay) return overlay;
  overlay = document.createElement('div');
  overlay.id = 'chatSelectOverlay';
  overlay.className = 'chat-select-overlay';
  overlay.hidden = true;
  overlay.innerHTML = `
    <div id="chatSelectPanel" class="chat-select-panel" role="dialog" aria-modal="true">
      <div class="chat-select-top">
        <h3 class="chat-select-head" id="chatSelectTitle">تعليق وشرح مختصر</h3>
        <div class="chat-select-actions">
          <button type="button" class="chat-select-close chat-select-publish" id="chatSelectPublish" aria-label="نشر النص المحدد" title="نشر النص المحدد مع حاشيته ومصدرها في مواقع التواصل">📤</button>
          <button type="button" class="chat-select-close chat-select-publish" id="chatSelectDesign" aria-label="نقل النص للتصميم" title="نقل النص المحدد مع حاشيته إلى مربع فكرة التصميم لإخراجه بتصميم جميل">🎨</button>
          <button type="button" class="chat-select-close" id="chatSelectClose" aria-label="إغلاق">×</button>
        </div>
      </div>
      <div class="chat-select-body">
        <div class="chat-select-quote" id="chatSelectQuote"></div>
        <div class="chat-select-kinds" id="chatSelectKinds"></div>
        <div class="chat-select-note">انقر فنًّا فيبحث في كتبه المعتمدة وحدها — ١٠ شواهد وشرح مختصر</div>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  overlay.querySelector('#chatSelectKinds').innerHTML = SELECTION_RESEARCH_KINDS.map(kind =>
    `<button type="button" data-kind="${kind.id}"><span class="chat-select-kind-icon">${kind.icon}</span>${kind.label}</button>`
  ).join('');
  overlay.addEventListener('click', onChatSelectPanelClick);
  return overlay;
}

function ensureChatSelectionToolbar() {
  let bar = document.getElementById('chatSelectionToolbar');
  if (bar) return bar;
  bar = document.createElement('div');
  bar.id = 'chatSelectionToolbar';
  bar.className = 'chat-selection-toolbar';
  bar.setAttribute('role', 'toolbar');
  bar.setAttribute('aria-label', 'خيارات النص المحدد');
  bar.hidden = true;
  bar.innerHTML = `
    <button type="button" class="chat-sel-btn" data-sel-action="copy" title="نسخ النص المحدد إلى الحافظة">
      <span>📋</span><span>نسخ</span>
    </button>
    <span class="chat-sel-sep" aria-hidden="true"></span>
    <button type="button" class="chat-sel-btn is-accent" data-sel-action="brief" title="فتح نافذة تعليق وشرح مختصر للنص المحدد">
      <span>✨</span><span>شرح مختصر</span>
    </button>
    <span class="chat-sel-sep" aria-hidden="true"></span>
    <button type="button" class="chat-sel-btn" data-sel-action="newchat" title="نقل النص المحدد إلى محادثة جديدة">
      <span>💬</span><span>محادثة جديدة</span>
    </button>
  `;
  // منع فقدان التظليل عند الضغط على أزرار الشريط
  bar.addEventListener('mousedown', (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
  });
  bar.addEventListener('click', (ev) => {
    ev.stopPropagation();
    const btn = ev.target.closest('[data-sel-action]');
    if (!btn) return;
    const action = btn.getAttribute('data-sel-action');
    if (action === 'copy') copyChatSelectionText();
    else if (action === 'brief') openChatBriefExplainModal();
    else if (action === 'newchat') sendChatSelectionToNewChat();
  });
  document.body.appendChild(bar);
  return bar;
}

function hideChatSelectionToolbar() {
  const bar = document.getElementById('chatSelectionToolbar');
  if (bar) bar.hidden = true;
}

async function copyChatSelectionText() {
  const txt = String(selectionResearch.text || '').trim();
  hideChatSelectionToolbar();
  if (!txt) return;
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(txt);
    } else {
      const ta = document.createElement('textarea');
      ta.value = txt;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    if (typeof showToast === 'function') showToast('📋 تم نسخ النص المحدد', 2200);
  } catch (_) {
    if (typeof showToast === 'function') showToast('تعذر نسخ النص', 2500);
  }
  try { window.getSelection()?.removeAllRanges(); } catch (_) {}
}

function openChatBriefExplainModal() {
  hideChatSelectionToolbar();
  const txt = String(selectionResearch.text || '').trim();
  if (!txt) return;
  const overlay = ensureChatSelectPanel();
  selectionResearch.kindId = '';
  overlay.querySelector('#chatSelectQuote').textContent = txt;
  overlay.hidden = false;
  try { window.getSelection()?.removeAllRanges(); } catch (_) {}
}

function sendChatSelectionToNewChat() {
  const txt = String(selectionResearch.text || '').trim();
  hideChatSelectionToolbar();
  try { window.getSelection()?.removeAllRanges(); } catch (_) {}
  if (!txt) return;
  if (typeof createNewChatSession === 'function') {
    createNewChatSession(true);
  }
  const input = document.getElementById('chatInputText');
  if (input) {
    input.value = txt;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.focus();
    try { input.setSelectionRange(txt.length, txt.length); } catch (_) {}
  }
  if (typeof showToast === 'function') showToast('💬 تم نقل النص المحدد إلى محادثة جديدة', 2600);
}

function openChatSelectionPanel(ev) {
  if (chatGraphBusy) return;
  if (ev && ev.target && ev.target.closest && ev.target.closest('#chatSelectionToolbar')) return;
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed || !selection.rangeCount) {
    hideChatSelectionToolbar();
    return;
  }
  const text = selection.toString().replace(/\s+/g, ' ').trim();
  if (text.length < 2) {
    hideChatSelectionToolbar();
    return;
  }
  const node = selection.anchorNode;
  const el = node && (node.nodeType === 1 ? node : node.parentElement);
  const host = el && el.closest('#chatMessagesContainer .message-bubble .message-content');
  if (!host) {
    hideChatSelectionToolbar();
    return;
  }
  const overlay = document.getElementById('chatSelectOverlay');
  if (overlay && !overlay.hidden) return;

  selectionResearch.text = text.slice(0, 2500);
  const isAssistantHost = !!el.closest('.message-bubble.assistant');
  if (isAssistantHost) {
    try {
      selectionResearch.publishText = buildSelectionPublishText(selection.getRangeAt(0), host, selectionResearch.text);
    } catch (e) {
      selectionResearch.publishText = selectionResearch.text;
    }
  } else {
    selectionResearch.publishText = selectionResearch.text;
  }
  selectionResearch.kindId = '';

  const range = selection.getRangeAt(0);
  const rect = range.getBoundingClientRect();
  if (!rect || (!rect.width && !rect.height)) {
    hideChatSelectionToolbar();
    return;
  }

  const bar = ensureChatSelectionToolbar();
  bar.hidden = false;
  const barW = bar.offsetWidth || 310;
  const barH = bar.offsetHeight || 42;
  const vw = window.innerWidth || document.documentElement.clientWidth || 1200;
  const vh = window.innerHeight || document.documentElement.clientHeight || 800;

  let left = rect.left + (rect.width / 2) - (barW / 2);
  left = Math.max(12, Math.min(vw - barW - 12, left));
  let top = rect.top - barH - 10;
  let placedBelow = false;
  if (top < 12) {
    top = Math.min(vh - barH - 12, rect.bottom + 10);
    placedBelow = true;
  }
  bar.classList.toggle('is-below', placedBelow);
  bar.style.left = `${Math.round(left)}px`;
  bar.style.top = `${Math.round(top)}px`;
}

function onChatSelectPanelClick(event) {
  if (event.target.closest('#chatSelectPublish')) {
    publishSelectedText();
    return;
  }
  if (event.target.closest('#chatSelectDesign')) {
    sendSelectionToDesign();
    return;
  }
  const kindButton = event.target.closest('[data-kind]');
  if (kindButton) {
    selectionResearch.kindId = kindButton.getAttribute('data-kind');
    runSelectionResearch();
    return;
  }
  if (event.target.id === 'chatSelectClose' || event.target.id === 'chatSelectOverlay') {
    document.getElementById('chatSelectOverlay').hidden = true;
  }
}

function selectionResearchInstruction(kind) {
  return `علّق على النص التالي واشرحه شرحًا مختصرًا ${kind.angle}، معتمدًا على الشواهد المرفقة من كتب هذا الفن فقط:\n«${selectionResearch.text}»\nاجعل الجواب مختصرًا مركزًا في فقرات قصيرة بلا إطالة.\nضع رقم إحالة كل نقل بين قوسين في موضعه من المتن هكذا (١) (٢) متسلسلًا بحسب ترتيب الشواهد، ولا تكتب في آخر الجواب قائمة حواشٍ ولا قائمة مصادر ومراجع — الأرقام وحدها.`;
}

async function runSelectionResearch() {
  if (chatGraphBusy || selectionResearch.running) return;
  const session = chatSessions.find(item => item.id === activeSessionId);
  const kind = SELECTION_RESEARCH_KINDS.find(item => item.id === selectionResearch.kindId);
  if (!session || !kind || !selectionResearch.text) return;
  selectionResearch.running = true;

  document.getElementById('chatSelectOverlay').hidden = true;
  window.getSelection()?.removeAllRanges();
  const control = startChatRun();
  const container = document.getElementById('chatMessagesContainer');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.id = 'selectionTypingIndicator';
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content"><span class="graph-wait-note">جار البحث .. فضلا انتظر</span></div>
  `;
  if (container) {
    container.appendChild(typingBubble);
    if (typeof scrollToBottom === 'function') scrollToBottom();
  }
  const stopAnswerClock = startChatAnswerClock(typingBubble);

  const instruction = selectionResearchInstruction(kind);
  const selectedModel = document.getElementById('chatModelSelect')?.value
    || localStorage.getItem('almojtahed_active_chat_model')
    || 'anthropic/claude-3.7-sonnet';
  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}
  const hybrid = typeof isChatHybridSearchEnabled === 'boolean' ? isChatHybridSearchEnabled : true;

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        model: selectedModel,
        provider: activeProvider,
        api_key: savedKeys[activeProvider] || '',
        thinking_level: (currentThinkingLevel === 'none' || currentThinkingLevel === 'minimal') ? currentThinkingLevel : 'low',
        use_hybrid: hybrid,
        library_only: true,
        selection_brief: true,
        selection_kind: kind.id,
        research_anchors: false,
        library_query: selectionResearch.text.slice(0, 800),
        selected_books: [...kind.books],
        extraction_capacity: 10,
        witness_limit: 10,
        context_tokens: 64000,
        messages: [{ role: 'user', content: instruction }],
        system_prompt: `أنت تعلّق تعليقًا مختصرًا على نص محدد اعتمادًا على شواهد الشاملة المرفقة، بلا وكلاء.\nالسطر الأول عنوان علمي تنشئه أنت لهذا التعليق وحده، بهذا الشكل: ### عنوان التعليق\nلا تستخدم عنوان السؤال الأصلي ولا عنوان المحادثة.\nاشرح شرحًا مختصرًا مركزًا، ولا تنشئ جدولاً، ولا تخترع إحالة ليست في الشواهد.\n${instruction}`,
        temperature: 0.2,
        providers: savedKeys,
        agent_group: null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'تعذر البحث');
    let reply = String(data.reply || '').trim();
    if (!/^#{1,3}\s+/m.test(reply)) reply = `### ${kind.label}\n\n${reply}`;
    const durationMs = stopAnswerClock();
    session.messages.push({
      role: 'assistant',
      content: reply || 'لم تُستخرج نتيجة.',
      model: data.model || selectedModel,
      provider: data.provider || activeProvider,
      selection_research: kind.id,
      duration_ms: durationMs,
      thinking_effort: data.thinking_effort || '',
      thinking_label: (typeof thinkingEffortLabel === 'function') ? thinkingEffortLabel(data.thinking_effort) : '',
      request_trace: (data.request_trace && typeof data.request_trace === 'object') ? data.request_trace : undefined,
      witnesses: Array.isArray(data.witnesses) ? data.witnesses : []
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
  } catch (err) {
    stopAnswerClock();
    if (chatStopped(err)) {
      if (typeof showToast === 'function') showToast('تم الإيقاف');
    } else if (typeof showToast === 'function') showToast(err.message || 'تعذر البحث');
  } finally {
    const note = document.getElementById('selectionTypingIndicator');
    if (note) note.remove();
    selectionResearch.running = false;
    endChatRun();
  }
}

document.addEventListener('mouseup', (event) => {
  if (event && event.target && event.target.closest && event.target.closest('#chatSelectionToolbar')) return;
  const overlay = document.getElementById('chatSelectOverlay');
  if (overlay && !overlay.hidden) return;
  setTimeout(() => openChatSelectionPanel(event), 0);
});

document.addEventListener('mousedown', (event) => {
  const bar = document.getElementById('chatSelectionToolbar');
  if (bar && !bar.hidden && !(event.target && event.target.closest && event.target.closest('#chatSelectionToolbar'))) {
    bar.hidden = true;
  }
});

document.addEventListener('scroll', () => {
  hideChatSelectionToolbar();
}, true);

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  hideChatSelectionToolbar();
  const deleteOverlay = document.getElementById('chatDeleteOverlay');
  if (deleteOverlay && !deleteOverlay.hidden) {
    deleteOverlay.hidden = true;
    return;
  }
  const overlay = document.getElementById('chatSelectOverlay');
  const books = document.getElementById('searchScopeModal');
  if (books && books.classList.contains('open')) return;
  if (overlay) overlay.hidden = true;
});

// تهيئة نمط الشات عند تحميل الصفحة
document.addEventListener('DOMContentLoaded', () => {
  setTimeout(() => {
    updateChatDispatchModeUI();
    if (typeof updateChatRawMcpUI === 'function') updateChatRawMcpUI();
    updateChatHybridToggleUI();
    renderChatAssistantTools();
  }, 100);
});

window.toggleChatHybridSearchMode = toggleChatHybridSearchMode;
window.updateChatHybridToggleUI = updateChatHybridToggleUI;
window.initChatHybridToggleState = initChatHybridToggleState;
window.createNewChatSession = createNewChatSession;
window.openOrReuseChatSession = openOrReuseChatSession;
window.startNewChatWithPrompt = startNewChatWithPrompt;
window.renderChatAssistantTools = renderChatAssistantTools;
window.useToolInChatPrompt = useToolInChatPrompt;
window.buildToolPromptTemplate = buildToolPromptTemplate;

// ═══════════════════════════════════════════════════════════════════════
// لوحة تدقيق البحث التفاعلية (1.10.956 — Research Audit Dashboard بـ ECharts)
// ═══════════════════════════════════════════════════════════════════════
const _raState = {
  msgIdx: null,
  audit: null,
  filter: 'all',
  charts: [],
  pendingAmendment: null,
};

function _raDisposeCharts() {
  for (const ch of _raState.charts) {
    try { ch && ch.dispose(); } catch (_) {}
  }
  _raState.charts = [];
}

function _raThemeColors() {
  const cs = getComputedStyle(document.documentElement);
  const text = (cs.getPropertyValue('--text-primary') || '').trim() || '#2b2110';
  const muted = (cs.getPropertyValue('--text-secondary') || '').trim() || '#6b5b3e';
  const border = (cs.getPropertyValue('--border-subtle') || '').trim() || 'rgba(150,130,90,0.35)';
  const isDark = document.documentElement.classList.contains('dark-theme')
    || document.body.classList.contains('dark-theme')
    || (document.documentElement.getAttribute('data-theme') || '').toLowerCase().includes('dark');
  return { text, muted, border, isDark };
}

function _raInitChart(elId) {
  const el = document.getElementById(elId);
  if (!el || !window.echarts) return null;
  const existing = window.echarts.getInstanceByDom(el);
  if (existing) existing.dispose();
  const inst = window.echarts.init(el);
  _raState.charts.push(inst);
  return inst;
}

function _raRenderGaugeOverall(score, grade, th) {
  const chart = _raInitChart('raGaugeOverall');
  if (!chart) return;
  const val = Math.max(0, Math.min(100, Number(score || 0)));
  chart.setOption({
    backgroundColor: 'transparent',
    series: [{
      type: 'gauge',
      startAngle: 205,
      endAngle: -25,
      min: 0,
      max: 100,
      splitNumber: 5,
      radius: '92%',
      center: ['50%', '58%'],
      axisLine: {
        lineStyle: {
          width: 16,
          color: [
            [0.65, '#dc2626'],
            [0.85, '#d97706'],
            [1, '#16a34a'],
          ],
        },
      },
      pointer: {
        icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
        length: '56%',
        width: 9,
        offsetCenter: [0, '-18%'],
        itemStyle: { color: 'auto' },
      },
      axisTick: { length: 7, lineStyle: { color: 'auto', width: 1.5 } },
      splitLine: { length: 14, lineStyle: { color: 'auto', width: 2.5 } },
      axisLabel: { color: th.muted, fontSize: 10.5, distance: -40 },
      title: {
        offsetCenter: [0, '32%'],
        fontSize: 13,
        fontWeight: 700,
        color: th.text,
      },
      detail: {
        fontSize: 28,
        fontWeight: 800,
        offsetCenter: [0, '10%'],
        valueAnimation: true,
        formatter: '{value}%',
        color: 'inherit',
      },
      data: [{ value: val, name: grade || '' }],
    }],
  });
}

function _raRenderRingGauge(elId, value, colorHex, label, th) {
  const chart = _raInitChart(elId);
  if (!chart) return;
  const val = Math.max(0, Math.min(100, Number(value || 0)));
  const activeColor = colorHex || (val >= 85 ? '#16a34a' : (val >= 65 ? '#d97706' : '#dc2626'));
  chart.setOption({
    backgroundColor: 'transparent',
    series: [{
      type: 'gauge',
      startAngle: 215,
      endAngle: -35,
      min: 0,
      max: 100,
      radius: '88%',
      center: ['50%', '56%'],
      progress: {
        show: true,
        roundCap: true,
        width: 14,
        itemStyle: { color: activeColor },
      },
      pointer: { show: false },
      axisLine: {
        roundCap: true,
        lineStyle: { width: 14, color: [[1, th.isDark ? 'rgba(255,255,255,0.12)' : 'rgba(150,130,90,0.18)']] },
      },
      axisTick: { show: false },
      splitLine: { show: false },
      axisLabel: { show: false },
      title: {
        show: true,
        offsetCenter: [0, '34%'],
        fontSize: 12,
        color: th.muted,
      },
      detail: {
        valueAnimation: true,
        fontSize: 26,
        fontWeight: 800,
        color: activeColor,
        offsetCenter: [0, '2%'],
        formatter: '{value}%',
      },
      data: [{ value: val, name: label }],
    }],
  });
}

function _raRenderRadar(scores, th) {
  const chart = _raInitChart('raChartRadar');
  if (!chart) return;
  chart.setOption({
    backgroundColor: 'transparent',
    tooltip: { trigger: 'item' },
    radar: {
      radius: '64%',
      center: ['50%', '52%'],
      indicator: [
        { name: 'التوثيق', max: 100 },
        { name: 'المطابقة', max: 100 },
        { name: 'تنوع الأمهات', max: 100 },
        { name: 'العمق والعزو', max: 100 },
        { name: 'كفاءة الجولات', max: 100 },
      ],
      axisName: { color: th.text, fontSize: 11.5, fontWeight: 700 },
      splitArea: { areaStyle: { color: ['rgba(184,150,60,0.04)', 'rgba(184,150,60,0.09)'] } },
      axisLine: { lineStyle: { color: th.border } },
      splitLine: { lineStyle: { color: th.border } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: [
          scores.documentation || 0,
          scores.verification || 0,
          scores.diversity || 0,
          Math.round(((scores.depth != null ? scores.depth : 100) + (scores.attribution != null ? scores.attribution : 100)) / 2),
          scores.efficiency || 0,
        ],
        name: 'أبعاد جودة البحث',
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { color: '#b8953c', width: 2.5 },
        itemStyle: { color: '#b4552d' },
        areaStyle: { color: 'rgba(184, 150, 60, 0.28)' },
      }],
    }],
  });
}

function _raRenderRounds(rounds, th) {
  const chart = _raInitChart('raChartRounds');
  if (!chart) return;
  if (!Array.isArray(rounds) || rounds.length === 0) {
    chart.setOption({
      backgroundColor: 'transparent',
      title: {
        text: 'سجل الجولات غير متوفر لهذه الإجابة القديمة\n(يُسجَّل تلقائيًا لكل بحث جديد من 1.10.956)',
        left: 'center',
        top: 'middle',
        textStyle: { color: th.muted, fontSize: 12, lineHeight: 20, fontWeight: 500 },
      },
    });
    return;
  }
  const labels = rounds.map(r => `جولة ${r.round}`);
  const vals = rounds.map(r => Number(r.round_sec || 0));
  chart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const p = params && params[0];
        if (!p) return '';
        const r = rounds[p.dataIndex] || {};
        const tls = (r.tools || []).join(' ، ') || '—';
        const errTxt = r.tool_errors ? `<br><span style="color:#dc2626">أخطاء أدوات: ${r.tool_errors}</span>` : '';
        return `<b>جولة ${r.round}</b><br>المدة: <b>${r.round_sec || 0}ث</b> (تراكمي ${r.elapsed_sec || 0}ث)<br>الأدوات: ${escapeHtml(tls)}${errTxt}`;
      },
    },
    grid: { left: 38, right: 16, top: 20, bottom: 34 },
    xAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: th.text, fontSize: 11 },
      axisLine: { lineStyle: { color: th.border } },
    },
    yAxis: {
      type: 'value',
      name: 'ث',
      nameTextStyle: { color: th.muted, fontSize: 11 },
      axisLabel: { color: th.muted, fontSize: 11 },
      splitLine: { lineStyle: { color: th.border, type: 'dashed' } },
    },
    series: [{
      type: 'bar',
      barMaxWidth: 34,
      data: vals.map((v, i) => ({
        value: v,
        itemStyle: {
          borderRadius: [6, 6, 0, 0],
          color: (rounds[i] && rounds[i].tool_errors > 0)
            ? '#dc2626'
            : ((rounds[i] && (rounds[i].tools || []).includes('كتابة الجواب')) ? '#16a34a' : '#b8953c'),
        },
      })),
      label: { show: true, position: 'top', formatter: '{c}ث', color: th.text, fontSize: 11 },
    }],
  });
}

function _raRenderCategories(categories, topBooks, th) {
  const chart = _raInitChart('raChartCategories');
  if (!chart) return;
  const rows = (Array.isArray(categories) && categories.length)
    ? categories
    : (Array.isArray(topBooks) ? topBooks.slice(0, 6).map(b => ({ name: (b.title || '').slice(0, 22), count: b.count })) : []);
  if (!rows.length) {
    chart.setOption({
      backgroundColor: 'transparent',
      title: { text: 'لا توجد أختام مصادر لتحليل توزيعها', left: 'center', top: 'middle', textStyle: { color: th.muted, fontSize: 12 } },
    });
    return;
  }
  const palette = ['#b8953c', '#16a34a', '#b4552d', '#2563eb', '#7c3aed', '#0d9488', '#d97706', '#db2777'];
  chart.setOption({
    backgroundColor: 'transparent',
    color: palette,
    tooltip: { trigger: 'item', formatter: '{b}: <b>{c}</b> ({d}%)' },
    legend: {
      bottom: 0,
      type: 'scroll',
      textStyle: { color: th.text, fontSize: 11 },
    },
    series: [{
      type: 'pie',
      radius: ['38%', '68%'],
      center: ['50%', '44%'],
      itemStyle: { borderRadius: 6, borderColor: th.isDark ? '#1e1b16' : '#fdf8ec', borderWidth: 2 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 12, fontWeight: 700 } },
      data: rows.map(r => ({ name: r.name, value: r.count })),
    }],
  });
}

function _raRenderFootnotesTable(rows, filterKey) {
  const tbody = document.getElementById('raFootnotesBody');
  if (!tbody) return;
  const list = Array.isArray(rows) ? rows : [];
  const filtered = list.filter(r => {
    if (filterKey === 'ok') return r.status === 'ok';
    if (filterKey === 'issues') return r.status !== 'ok';
    if (filterKey === 'pdf') return !!r.pdf;
    if (filterKey === 'nopdf') return !r.pdf;
    return true;
  });
  if (!filtered.length) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;opacity:.7;padding:16px;">لا توجد حواشٍ مطابقة لهذا الفلتر.</td></tr>';
    return;
  }
  tbody.innerHTML = filtered.map(r => {
    const loc = r.part ? `(${escapeHtml(r.part)}-${escapeHtml(r.page)})` : (r.page ? `ص (${escapeHtml(r.page)})` : '—');
    const pdfTag = r.pdf
      ? '<span class="ra-tag-pdf">PDF كامل</span>'
      : '<span class="ra-tag-nopdf">نص فقط</span>';
    const stTag = r.status === 'ok'
      ? '<span class="ra-tag-ok">✓ سليم</span>'
      : (r.status === 'mismatch'
        ? '<span class="ra-tag-err">⚠ يحتاج مراجعة</span>'
        : (r.status === 'unstamped'
          ? '<span class="ra-tag-err">⚠ بلا ختم/نص</span>'
          : '<span class="ra-tag-err">⚠ غير محلول</span>'));
    const fnCell = r.fn
      ? `<button type="button" class="ra-jump-btn" onclick="jumpToAuditFootnote(${r.fn})" title="الانتقال إلى الحاشية في المتن">(${r.fn})</button>`
      : '—';
    const q = escapeHtml((r.quote || '').slice(0, 95));
    return `<tr>
      <td>${fnCell}</td>
      <td><b>${escapeHtml(r.book || '—')}</b></td>
      <td style="white-space:nowrap">${loc}</td>
      <td>${pdfTag}</td>
      <td style="white-space:nowrap">${stTag}</td>
      <td style="opacity:.85;max-width:300px">${q || '—'}</td>
    </tr>`;
  }).join('');
}

function _raRenderAuditData(audit, msg) {
  _raState.audit = audit;
  _raState.filter = 'all';
  const scores = audit.scores || {};
  const m = audit.metrics || {};

  // الترويسة وشارة التقدير
  const badge = document.getElementById('raGradeBadge');
  if (badge) {
    const ov = Number(scores.overall || 0);
    badge.textContent = `${ov}% · ${scores.grade || ''}`;
    badge.className = 'ra-grade-badge ' + (ov >= 88 ? 'is-high' : (ov >= 72 ? 'is-mid' : 'is-low'));
  }
  const metaLine = document.getElementById('raMetaLine');
  if (metaLine) {
    const parts = [];
    if (m.model || (msg && msg.model)) parts.push(`النموذج: ${m.model || msg.model}`);
    const dur = m.duration_sec || (msg && msg.duration_ms ? Math.round(msg.duration_ms / 100) / 10 : null);
    if (dur) parts.push(`الزمن: ${dur}ث`);
    if (m.rounds_count) parts.push(`الجولات: ${m.rounds_count}`);
    if (Array.isArray(m.stages) && m.stages.length) parts.push(`المراحل: ${m.stages.join('، ')}`);
    metaLine.textContent = parts.join('  •  ') || 'تدقيق حتمي فوري للحواشي والأختام والمصادر';
  }

  // القيجات الفرعية والرسوم
  const subOv = document.getElementById('raGaugeOverallSub');
  if (subOv) {
    subOv.textContent = (typeof scores.research_quality === 'number' && typeof scores.footnote_formal === 'number')
      ? `جودة البحث ${scores.research_quality}% (وزن ٩٠٪) · سلامة الحواشي والشكل ${scores.footnote_formal}% (وزن ١٠٪)`
      : `توثيق ${scores.documentation || 0}% · مطابقة ${scores.verification || 0}% · تنوّع ${scores.diversity || 0}%`;
  }
  const subDoc = document.getElementById('raGaugeDocSub');
  if (subDoc) subDoc.textContent = `${m.stamps || 0} ختم موثّق · ${m.unresolved || 0} غير محلول · ${m.mismatches || 0} تنبيه`;
  const subVer = document.getElementById('raGaugeVerSub') || document.getElementById('raGaugePdfSub');
  if (subVer) subVer.textContent = `${m.mismatches || 0} تعارض · ${(m.shifted_fixed || 0) + (m.reassigned || 0)} تصحيح آلي · تغطية العزو ${m.attribution_pct != null ? m.attribution_pct : 100}%`;

  // شريط KPI
  const kpiHost = document.getElementById('raKpiStrip');
  if (kpiHost) {
    const kpis = [
      { v: m.footnotes || 0, l: 'إجمالي الحواشي', c: '' },
      { v: m.stamps || 0, l: 'أختام التوثيق', c: 'is-ok' },
      { v: m.unique_books || 0, l: 'كتب فريدة', c: '' },
      { v: m.rounds_count || '—', l: 'جولات البحث', c: '' },
      { v: (m.shifted_fixed || 0) + (m.reassigned || 0), l: 'تصحيحات آلية', c: 'is-ok' },
      { v: (m.mismatches || 0) + (m.unresolved || 0), l: 'تنبيهات مراجعة', c: ((m.mismatches || 0) + (m.unresolved || 0)) > 0 ? 'is-err' : 'is-ok' },
    ];
    kpiHost.innerHTML = kpis.map(k => `<div class="ra-kpi-card ${k.c}"><b>${k.v}</b><span>${k.l}</span></div>`).join('');
  }

  // قائمتا النجاحات والتنبيهات
  const succs = Array.isArray(audit.successes) ? audit.successes : [];
  const warns = Array.isArray(audit.warnings) ? audit.warnings : [];
  const scEl = document.getElementById('raSuccessCount');
  const wcEl = document.getElementById('raWarnCount');
  if (scEl) scEl.textContent = String(succs.length);
  if (wcEl) wcEl.textContent = String(warns.length);

  const succList = document.getElementById('raSuccessList');
  if (succList) {
    succList.innerHTML = succs.length
      ? succs.map(s => `<li class="ra-item"><div class="ra-item-title"><span>✅ ${escapeHtml(s.title || '')}</span></div><div class="ra-item-detail">${escapeHtml(s.detail || '')}</div></li>`).join('')
      : '<li class="ra-item" style="opacity:.7">لم تُسجَّل نقاط قوة بعد.</li>';
  }
  const warnList = document.getElementById('raWarnList');
  if (warnList) {
    warnList.innerHTML = warns.length
      ? warns.map(w => {
          const ic = w.level === 'error' ? '🔴' : (w.level === 'warn' ? '🟡' : 'ℹ️');
          const cls = w.level === 'error' ? 'is-error' : (w.level === 'warn' ? 'is-warn' : '');
          const jmp = w.fn_num ? `<button type="button" class="ra-jump-btn" onclick="jumpToAuditFootnote(${w.fn_num})">انتقال للحاشية (${w.fn_num})</button>` : '';
          return `<li class="ra-item ${cls}"><div class="ra-item-title"><span>${ic} ${escapeHtml(w.title || '')}</span>${jmp}</div><div class="ra-item-detail">${escapeHtml(w.detail || '')}</div></li>`;
        }).join('')
      : '<li class="ra-item" style="color:#15803d;font-weight:700;">✨ لا توجد أي إخفاقات أو تنبيهات مرصودة على هذا البحث!</li>';
  }

  // الفلاتر وجدول الحواشي
  document.querySelectorAll('#raFilterPills .ra-pill').forEach(p => {
    p.classList.toggle('is-active', p.getAttribute('data-filter') === 'all');
  });
  _raRenderFootnotesTable(audit.footnotes_table || [], 'all');

  // تحديث شارات التبويبات الموحّدة (1.10.989)
  const fnBadge = document.getElementById('raTabFnBadge');
  if (fnBadge) {
    const _issN = (m.mismatches || 0) + (m.unresolved || 0);
    fnBadge.textContent = _issN > 0 ? `${m.stamps || 0} (⚠${_issN})` : `${m.stamps || 0}`;
  }

  // تهيئة قسم «تحليل ونقد» والتحكيم القاسي أمام الشاملة والمقارنة النقدية (1.15.68)
  _raPopulateCritiqueModels(msg && msg.model ? msg.model : (m.model || ''));
  _raRenderCritique(audit.critique || null);
  if (typeof window._raInitHarshRefereeTab === 'function') {
    window._raInitHarshRefereeTab(msg, audit);
  }
  _raInitCriticalCompareTab(msg, audit);

  // إظهار التبويب الافتراضي (أو الحالي) ورسم ECharts بعد إظهار الحاوية
  const _tabKey = (_raState.activeTab && _raState.activeTab !== 'governance') ? _raState.activeTab : 'overview';
  switchResearchAuditTab(_tabKey, true);
  const th = _raThemeColors();
  _raDisposeCharts();
  setTimeout(() => {
    _raRenderGaugeOverall(scores.overall, scores.grade, th);
    _raRenderRingGauge('raGaugeDoc', scores.documentation, null, 'سلامة الأختام', th);
    _raRenderRingGauge(document.getElementById('raGaugeVer') ? 'raGaugeVer' : 'raGaugePdf', scores.verification, null, 'المطابقة الحتمية', th);
    _raRenderRadar(scores, th);
    _raRenderRounds(audit.rounds || [], th);
    _raRenderCategories(audit.categories || [], audit.top_books || [], th);
  }, 40);
}

function switchResearchAuditTab(tabKey, silent) {
  const key = tabKey || 'overview';
  _raState.activeTab = key;
  document.querySelectorAll('#raTabsBar .ra-tab-btn').forEach(b => {
    b.classList.toggle('is-active', b.getAttribute('data-ra-tab') === key);
  });
  document.querySelectorAll('#raContentWrap .ra-tab-panel').forEach(p => {
    p.classList.toggle('is-active', p.getAttribute('data-ra-panel') === key);
  });
  if (key === 'overview' && !silent) {
    setTimeout(() => {
      for (const ch of (_raState.charts || [])) {
        try { ch && ch.resize(); } catch (_) {}
      }
    }, 30);
  }
}

function _raSelectedCritiqueItems() {
  const checks = Array.from(document.querySelectorAll('.ra-crit-gov-check:checked'));
  return checks.map(el => String(el.getAttribute('data-crit-text') || '').trim()).filter(Boolean);
}

function _raUpdateCritiqueSelectionBadge() {
  const sel = _raSelectedCritiqueItems();
  const bar = document.getElementById('raCritiqueGovBar');
  const sum = document.getElementById('raCritiqueSelSummary');
  if (bar) bar.style.display = sel.length ? 'flex' : 'none';
  if (sum) sum.textContent = `تم تحديد ${sel.length} ملاحظة من التعقب العلمي المحكّم للاستدراك والمعالجة`;
}

function _raRenderGovAuditItemsSlot(slot) {
  if (!slot) return;
  const sel = _raSelectedCritiqueItems();
  if (!sel.length) {
    slot.innerHTML = '<div class="ra-gov-subnote">يمكنك أيضًا تعليم أي فجوة علمية أو ملاحظة نسبة من تبويب <b>«🧠 التعقب العلمي المحكّم»</b> ليُرسل مع بنود سجل المخاطر في جولة واحدة إلى مدير المشروع.</div>';
    return;
  }
  slot.innerHTML = `<div class="ra-gov-audit-box">
    <div style="font-weight:700; margin-bottom:6px;">🧠 ملاحظات التعقب العلمي المحددة للإرسال (${sel.length}):</div>
    <ul style="margin:0; padding-right:18px; display:flex; flex-direction:column; gap:4px; font-size:12.5px;">
      ${sel.map(t => `<li>${escapeHtml(t)}</li>`).join('')}
    </ul>
  </div>`;
}

async function _raLoadGovernanceTab() {
  const host = document.getElementById('raGovernanceBody');
  const badge = document.getElementById('raTabGovBadge');
  if (!host) return;
  const sid = String(activeSessionId || '');
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!sid || !session) {
    host.innerHTML = '<div class="ra-critique-empty">لا توجد جلسة نشطة محمّلة.</div>';
    return;
  }
  host.innerHTML = '<div class="ra-critique-empty">جارٍ جلب حزمة الحوكمة وسجل المخاطر لهذه المحادثة…</div>';
  let pkg = (typeof registerForSession === 'function') ? registerForSession(session) : null;
  try {
    const res = await fetch('/api/research-package/' + encodeURIComponent(sid));
    if (res.ok) {
      const remote = await res.json();
      if (remote && remote.found && String(remote.chat_id || sid) === sid) {
        pkg = remote;
        if (typeof attachResearchRegister === 'function') attachResearchRegister(session, remote);
      }
    }
  } catch (_) {}

  const events = (pkg && Array.isArray(pkg.risk_events)) ? pkg.risk_events : [];
  const isDone = e => (typeof riskItemProgress === 'function' ? riskItemProgress(e) : 0) >= 100;
  const openEvents = events.map((e, i) => [e, i]).filter(([e]) => !isDone(e));
  const doneN = events.length - openEvents.length;
  const pct = (typeof riskRegisterPct === 'function') ? riskRegisterPct(events) : 100;
  if (badge) badge.textContent = events.length ? `${openEvents.length} مفتوح` : 'سليم';

  const treats = (pkg && Array.isArray(pkg.risk_treatments)) ? pkg.risk_treatments : [];
  const lastTreat = treats.length ? treats[treats.length - 1] : null;
  const verdict = (pkg && pkg.risk_verdict) ? pkg.risk_verdict : (events.length ? 'قيد المتابعة' : 'لا مخاطر مسجلة');

  let html = `<div class="ra-gov-card">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
      <div><b>🏛 حالة حوكمة البحث:</b> <span>${escapeHtml(verdict)}</span></div>
      <div style="font-size:12.5px;"><b>📊 نسبة الإغلاق: ${pct}٪</b> · أُغلق ${doneN} · مفتوح ${openEvents.length} من ${events.length}</div>
    </div>
    <div style="height:8px; background:rgba(150,130,90,.18); border-radius:6px; margin-top:8px; overflow:hidden;">
      <div style="height:100%; width:${pct}%; background:linear-gradient(90deg,#b98a2f,#16a34a); transition:width .3s ease;"></div>
    </div>`;
  if (lastTreat) {
    const closedT = (lastTreat.items || []).filter(t => t.verdict === 'مُغلق').length;
    const partT = (lastTreat.items || []).filter(t => t.verdict === 'جزئي' || (t.progress > 0 && t.verdict !== 'مُغلق')).length;
    const src = lastTreat.source === 'autofix' ? 'الإصلاح الآلي' : 'مدير المشروع ومسؤول المخاطر';
    html += `<div style="font-size:12px; margin-top:7px; opacity:.9;">آخر جولة معالجة عبر ${src} (${escapeHtml(String(lastTreat.ts || '').slice(0, 16).replace('T', ' '))}): أُغلق ${closedT} · جزئي ${partT} من ${(lastTreat.items || []).length} بندًا.</div>`;
  }
  html += `<div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:10px;">
    <button type="button" class="ra-btn-action" onclick="closeResearchAuditModal(); runResearchAutofix();" title="إصلاح آلي حتمي من الحزمة المحفوظة في ثوانٍ">🔧 إصلاح آلي شامل</button>
    <button type="button" class="ra-btn-action" onclick="closeResearchAuditModal(); produceFinalResearch();" title="إقفال جلسة الحوكمة وإعداد النسخة النهائية القابلة للطباعة">🔒 إعداد النسخة النهائية للطباعة</button>
  </div></div>`;

  if (pkg && pkg.risk_memo) {
    html += `<details class="ra-gov-card" style="cursor:pointer;"><summary style="font-weight:700;">📋 مذكرة مسؤول المخاطر (${escapeHtml(pkg.risk_officer || 'إدارة المخاطر')})</summary><div style="margin-top:8px; white-space:pre-wrap; font-size:12.5px; line-height:1.7;">${escapeHtml(String(pkg.risk_memo || ''))}</div></details>`;
  }

  html += '<div class="ra-gov-card"><div style="font-weight:700; margin-bottom:8px;">⚠️ بنود سجل المخاطر المفتوحة (علّم ما تريد إرساله إلى مدير المشروع للمعالجة والمحاسبة):</div>';
  if (!openEvents.length) {
    html += '<div style="font-size:13px; color:#15803d; font-weight:600;">✨ لا توجد بنود مخاطر مفتوحة في سجل هذا البحث.</div>';
  } else {
    html += openEvents.map(([e, i]) => {
      const dot = e.cls === 'عالية' ? '#dc2626' : (e.cls === 'متوسطة' ? '#d9a400' : '#9ca3af');
      const ip = (typeof riskItemProgress === 'function') ? riskItemProgress(e) : 0;
      const note = String(e.status || '').replace(/^مفتوح[:：]?\s*/, '');
      return `<label class="ra-gov-item">
        <input type="checkbox" class="ra-gov-risk-check" value="${i}" checked style="margin-top:4px;">
        <span style="flex:1;">
          <span style="display:inline-block; width:9px; height:9px; border-radius:50%; background:${dot}; margin-left:5px;"></span>
          <b>${escapeHtml(e.title || '')}</b>
          <span style="font-size:11px; opacity:.8; margin-right:6px;">(${escapeHtml(e.cls || '')} · ${ip}٪)</span>
          <div style="font-size:12px; opacity:.9; margin-top:2px;">${escapeHtml(e.evidence || '')}</div>
          ${note ? `<div style="font-size:11.5px; color:#b3541e; margin-top:2px;">آخر قياس: ${escapeHtml(note.slice(0, 220))}</div>` : ''}
        </span>
      </label>`;
    }).join('');
  }
  html += '</div>';

  html += '<div id="raGovAuditItemsSlot" class="ra-gov-card"></div>';
  html += `<div class="ra-gov-action-bar">
    <span style="font-size:12.5px; opacity:.9;">تُرسل البنود المحددة مع حزمة البحث المحفوظة مباشرةً إلى مدير المشروع للمعالجة من المحفوظ أو تكليف الوكيل المعني — دون إعادة البحث من الصفر.</span>
    <button type="button" class="ra-btn-action is-primary" onclick="sendUnifiedGovernanceItems()">🏛 إرسال البنود المحددة إلى مدير المشروع للمعالجة والمحاسبة</button>
  </div>`;

  host.innerHTML = html;
  _raRenderGovAuditItemsSlot(document.getElementById('raGovAuditItemsSlot'));
}

async function sendUnifiedGovernanceItems() {
  const auditItems = _raSelectedCritiqueItems();
  if (!auditItems.length) {
    if (typeof showToast === 'function') showToast('حدّد ملاحظة واحدة على الأقل من التعقب العلمي المحكّم أولًا', 3500);
    return;
  }
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session) return;
  const parentIdx = _raState.msgIdx;
  const listTxt = auditItems.map((it, idx) => `${idx + 1}. ${it}`).join('\n');
  session.messages.push({
    role: 'user',
    content: `🧠 استدراك ومعالجة (${auditItems.length}) ملاحظة مختارة من التعقب العلمي المحكّم:\n${listTxt}`,
  });
  closeResearchAuditModal();
  renderSessionMessages(activeSessionId);
  if (typeof saveChatSessions === 'function') saveChatSessions();
  await triggerChatCompletion(session, [], {
    discussionMode: 'open',
    riskControl: { items: [], audit_items: auditItems },
    isAmendment: true,
    amendmentParentIdx: (typeof parentIdx === 'number') ? parentIdx : undefined,
  });
  if (typeof showToast === 'function') showToast('🧠 تم استكمال الاستدراكات العلمية — يمكنك دمجها في نسخة واحدة عبر زر «✅ إغلاق البحث» متى شئت', 4500);
}

window.switchResearchAuditTab = switchResearchAuditTab;
window._raUpdateCritiqueSelectionBadge = _raUpdateCritiqueSelectionBadge;
window.sendUnifiedGovernanceItems = sendUnifiedGovernanceItems;

async function openResearchAuditDashboard(idx, forceRefresh = false, initialTab = null) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  _raState.msgIdx = idx;
  if (initialTab) _raState.activeTab = initialTab;

  const modal = document.getElementById('researchAuditModal');
  const loading = document.getElementById('raLoadingBox');
  const wrap = document.getElementById('raContentWrap');
  if (!modal) return;
  modal.style.display = 'flex';

  const _auditVersion = (msg.research_audit && typeof msg.research_audit.version === 'number')
    ? msg.research_audit.version : 0;
  if (msg.research_audit && !forceRefresh && _auditVersion >= 3) {
    if (msg.critical_comparison && !msg.research_audit.critical_comparison) {
      msg.research_audit.critical_comparison = msg.critical_comparison;
    }
    if (loading) loading.style.display = 'none';
    if (wrap) wrap.style.display = '';
    _raRenderAuditData(msg.research_audit, msg);
    return;
  }

  if (loading) loading.style.display = '';
  if (wrap) wrap.style.display = 'none';
  try {
    const resp = await fetch('/api/chat/audit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        content: msg.content || '',
        duration_ms: msg.duration_ms || null,
        model: msg.model || '',
        round_log: (msg.research_audit && msg.research_audit.rounds) ? msg.research_audit.rounds : null,
      }),
    });
    if (!resp.ok) throw new Error('تعذر تدقيق الإجابة');
    const audit = await resp.json();
    // الحفاظ على «تحليل ونقد» والتحكيم القاسي والمقارنة النقدية عند إعادة الفحص الحتمي
    if (msg.research_audit && msg.research_audit.critique && !audit.critique) {
      audit.critique = msg.research_audit.critique;
    }
    if (msg.research_audit && msg.research_audit.harsh_referee && !audit.harsh_referee) {
      audit.harsh_referee = msg.research_audit.harsh_referee;
    }
    const prevCC = msg.critical_comparison || (msg.research_audit && msg.research_audit.critical_comparison) || null;
    if (prevCC && !audit.critical_comparison) {
      audit.critical_comparison = prevCC;
    }
    msg.research_audit = audit;
    saveChatSessions();
    if (loading) loading.style.display = 'none';
    if (wrap) wrap.style.display = '';
    _raRenderAuditData(audit, msg);
    // تحديث شارة الزر بهدوء في الخلفية
    try { renderSessionMessages(activeSessionId); } catch (_) {}
  } catch (err) {
    if (loading) loading.textContent = `⚠️ ${err.message || 'تعذر فتح لوحة التدقيق'}`;
  }
}

function refreshResearchAuditDashboard() {
  if (_raState.msgIdx !== null) {
    openResearchAuditDashboard(_raState.msgIdx, true);
  }
}

function closeResearchAuditModal() {
  const modal = document.getElementById('researchAuditModal');
  if (modal) modal.style.display = 'none';
  _raDisposeCharts();
}

function filterResearchAuditTable(filterKey) {
  _raState.filter = filterKey || 'all';
  document.querySelectorAll('#raFilterPills .ra-pill').forEach(p => {
    p.classList.toggle('is-active', p.getAttribute('data-filter') === _raState.filter);
  });
  _raRenderFootnotesTable((_raState.audit && _raState.audit.footnotes_table) || [], _raState.filter);
}

function jumpToAuditFootnote(fnNum) {
  const idx = _raState.msgIdx;
  closeResearchAuditModal();
  if (idx === null || !fnNum) return;
  const bubbles = document.querySelectorAll('#chatMessages .message-row, #chatMessages .chat-msg-bubble');
  const target = document.getElementById(`fn${fnNum}`)
    || Array.from(document.querySelectorAll(`[id="fn${fnNum}"]`)).pop();
  if (target) {
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const prevBg = target.style.backgroundColor;
    target.style.transition = 'background-color 0.35s ease';
    target.style.backgroundColor = 'rgba(217, 119, 6, 0.28)';
    setTimeout(() => { target.style.backgroundColor = prevBg || ''; }, 2000);
  }
}

window.addEventListener('resize', () => {
  for (const ch of _raState.charts) {
    try { ch && ch.resize(); } catch (_) {}
  }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const modal = document.getElementById('researchAuditModal');
    if (modal && modal.style.display !== 'none') closeResearchAuditModal();
  }
});

window.openResearchAuditDashboard = openResearchAuditDashboard;
window.closeResearchAuditModal = closeResearchAuditModal;
window.refreshResearchAuditDashboard = refreshResearchAuditDashboard;
window.filterResearchAuditTable = filterResearchAuditTable;
window.jumpToAuditFootnote = jumpToAuditFootnote;

// طبقة «تحليل ونقد» العلمية الاختيارية (1.10.959) — مستقلة عن المحرك الحتمي
function _raPopulateCritiqueModels(currentModel) {
  const sel = document.getElementById('raCritiqueModelSelect');
  if (!sel) return;
  const labeled = [
    ['google/gemini-4-neon', 'Gemini 4 Neon (google/gemini-4-neon)'],
    ['google/gemini-3.8-flash', 'Gemini 3.8 Flash — سريع واقتصادي (google/gemini-3.8-flash)'],
    ['anthropic/claude-sonnet-5.5', 'Claude Sonnet 5.5 (anthropic/claude-sonnet-5.5)'],
    ['meta/muse-wonder', 'Muse Wonder (meta/muse-wonder)'],
    ['openai/gpt-5', 'GPT-5 (openai/gpt-5)'],
  ];
  const seen = new Set();
  const opts = [];
  for (const [id, label] of labeled) {
    seen.add(id);
    opts.push([id, label]);
  }
  const cur = String(currentModel || '').trim();
  if (cur && !seen.has(cur)) {
    seen.add(cur);
    opts.push([cur, cur]);
  }
  const prev = sel.value;
  sel.innerHTML = opts.map(([id, label]) => `<option value="${escapeHtml(id)}">${escapeHtml(label)}</option>`).join('');
  if (prev && seen.has(prev)) sel.value = prev;
  else if (opts.length) sel.value = opts[0][0];
}

function _raRenderCritique(crit) {
  const body = document.getElementById('raCritiqueBody');
  const btn = document.getElementById('raCritiqueRunBtn');
  const status = document.getElementById('raCritiqueStatus');
  if (status) status.style.display = 'none';
  if (!body) return;
  const _isBrokenEmpty = crit && typeof crit === 'object'
    && crit.scientific_score === null
    && (!crit.gaps || !crit.gaps.length)
    && (!crit.strengths || !crit.strengths.length)
    && (String(crit.verdict || '').trim() === '' || String(crit.verdict || '').trim() === 'تعذر استخلاص التقييم.');
  if (!crit || typeof crit !== 'object' || _isBrokenEmpty) {
    if (btn) btn.textContent = '🧠 بدء التحليل والنقد';
    body.innerHTML = '<div class="ra-critique-empty">اضغط <b>«بدء التحليل والنقد»</b> لاستدعاء مراجعة علمية تكشف الفجوات والأقوال الغائبة وملاحظات النسبة وتقترح خطوات استدراك جاهزة — دون أي مساس بنتائج المحرك الحتمي أعلاه.</div>';
    return;
  }
  if (btn) btn.textContent = '🔄 إعادة التحليل والنقد';
  const sc = (typeof crit.scientific_score === 'number') ? `${crit.scientific_score}%` : '—';
  const metaBits = [crit.model, crit.elapsed_sec ? `${crit.elapsed_sec}ث` : ''].filter(Boolean).join(' · ');

  const _activeSess = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  const _curMsg = (_activeSess && _activeSess.messages && _raState.msgIdx !== null) ? _activeSess.messages[_raState.msgIdx] : null;
  const _allowFollowup = !(_curMsg && (_curMsg.research_closed || _curMsg.is_amendment_reply));
  const critBadge = document.getElementById('raTabCritBadge');
  if (critBadge) critBadge.textContent = sc !== '—' ? sc : '';
  const renderItems = (arr, emptyMsg, withApply, govTag) => {
    const list = Array.isArray(arr) ? arr.filter(Boolean) : [];
    if (!list.length) return `<li style="opacity:.72">${emptyMsg}</li>`;
    return list.map((txt, i) => {
      const sTxt = String(txt);
      const btnHtml = (withApply && _allowFollowup)
        ? `<button type="button" class="ra-apply-btn" data-crit-step="${i}" onclick="applyCritiqueFollowup(${i})" title="وضع الاستدراك في مربع المحادثة">↩️ استدراك</button>`
        : '';
      if (govTag) {
        const payload = `${govTag}: ${sTxt}`;
        return `<li class="ra-crit-check-item"><label style="display:flex;align-items:flex-start;gap:8px;flex:1;cursor:pointer;"><input type="checkbox" class="ra-crit-gov-check" data-crit-text="${escapeHtml(payload)}" onchange="_raUpdateCritiqueSelectionBadge()" style="margin-top:4px;flex-shrink:0;"><span>${escapeHtml(sTxt)}</span></label>${btnHtml}</li>`;
      }
      return `<li><span>${escapeHtml(sTxt)}</span>${btnHtml}</li>`;
    }).join('');
  };

  body.innerHTML = `
    <div class="ra-critique-summary">
      <div class="ra-critique-score-box">
        <b>${sc}</b>
        <span>العمق العلمي</span>
      </div>
      <div class="ra-critique-verdict">
        <div>${escapeHtml(crit.verdict || '')}</div>
        ${metaBits ? `<div class="ra-critique-meta">النموذج الناقد: ${escapeHtml(metaBits)}</div>` : ''}
      </div>
    </div>
    <div class="ra-critique-grid">
      <div class="ra-critique-box is-gaps">
        <h4>🕳️ الفجوات العلمية والنواقص</h4>
        <ul>${renderItems(crit.gaps, 'لم يرصد الناقد فجوات علمية جوهرية.', false, 'فجوة علمية')}</ul>
      </div>
      <div class="ra-critique-box is-attr">
        <h4>⚖️ دقة النسبة وتحرير محل النزاع</h4>
        <ul>${renderItems(crit.attribution_notes, 'لم تُرصد ملاحظات على دقة النسبة أو تحرير محل النزاع.', false, 'دقة النسبة')}</ul>
      </div>
      <div class="ra-critique-box is-str">
        <h4>🌟 نقاط القوة العلمية</h4>
        <ul>${renderItems(crit.strengths, '—', false, '')}</ul>
      </div>
      <div class="ra-critique-box is-act">
        <h4>🛠️ توصيات عملية لسد الفجوات</h4>
        <ul>${renderItems(crit.actionable_steps, 'المسألة مستوفاة ولا توجد استدراكات عاجلة.', true, 'توصية استدراك')}</ul>
      </div>
    </div>
  `;
  _raUpdateCritiqueSelectionBadge();
}

async function runResearchAuditCritique() {
  const idx = _raState.msgIdx;
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (idx === null || !session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  const sel = document.getElementById('raCritiqueModelSelect');
  const btn = document.getElementById('raCritiqueRunBtn');
  const status = document.getElementById('raCritiqueStatus');
  const chosenModel = (sel && sel.value) || 'google/gemini-4-neon';

  // البحث عن سؤال المستخدم السابق لهذه الإجابة
  let question = '';
  for (let i = idx - 1; i >= 0; i--) {
    if (session.messages[i] && session.messages[i].role === 'user') {
      question = String(session.messages[i].content || '');
      break;
    }
  }
  const au = msg.research_audit || _raState.audit || {};
  const m = au.metrics || {};
  const auditSummary = `الحواشي: ${m.footnotes || 0}، الأختام: ${m.stamps || 0}، الكتب الفريدة: ${m.unique_books || 0}، المصوّرات PDF: ${m.pdf_pct || 0}%، التنبيهات: ${(au.warnings || []).map(w => w.title).join('؛ ')}`;

  if (btn) btn.disabled = true;
  if (status) {
    status.style.display = '';
    status.textContent = `⏳ جارٍ إجراء «تحليل ونقد» علمي عبر ${chosenModel}… (المحرك الحتمي مستقل ولا يتأثر)`;
  }
  try {
    const _agName = String(msg.agent_group || '').trim();
    let _critDmax = null, _critDmin = null;
    try {
      const _allGrps = (typeof agentGroups !== 'undefined' && Array.isArray(agentGroups)) ? agentGroups : [];
      const _matchedGrp = _allGrps.find(g => g && String(g.name || '').trim() === _agName);
      if (_matchedGrp) {
        const _mc = (_matchedGrp.mcp_contract && typeof _matchedGrp.mcp_contract === 'object') ? _matchedGrp.mcp_contract : {};
        _critDmax = _mc.death_max || _matchedGrp.death_max || null;
        _critDmin = _mc.death_min || _matchedGrp.death_min || null;
      }
    } catch (_) {}
    const resp = await fetch('/api/chat/audit/critique', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question,
        answer: msg.content || '',
        audit_summary: auditSummary,
        model: chosenModel,
        agent_group: _agName,
        death_max: _critDmax,
        death_min: _critDmin,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'تعذر إتمام التحليل والنقد');
    if (!msg.research_audit) msg.research_audit = _raState.audit || {};
    msg.research_audit.critique = data;
    if (_raState.audit) _raState.audit.critique = data;
    saveChatSessions();
    _raRenderCritique(data);
  } catch (err) {
    if (status) {
      status.style.display = '';
      status.textContent = `⚠️ ${err.message || 'تعذر إتمام التحليل والنقد'}`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

// =============================================================================
// ⚖️ المقارنة النقدية بعد اكتمال البحث (1.12.5)
// =============================================================================
let _raCritCompState = {
  spec: { none: true, internal_shamela: [], external_tavily: [], user_docs: [] },
  catalog: null,
  userDocs: [],
  shamelaQ: '',
};

async function _raEnsureCritCompCatalog() {
  if (Array.isArray(_raCritCompState.catalog) && _raCritCompState.catalog.length) return _raCritCompState.catalog;
  try {
    const r = await fetch('/api/books');
    if (r.ok) _raCritCompState.catalog = await r.json();
  } catch (_) { _raCritCompState.catalog = []; }
  return _raCritCompState.catalog || [];
}

async function _raEnsureCritCompUserDocs() {
  try {
    const r = await fetch('/api/projects/mcp-engineer/user-docs');
    if (r.ok) {
      const d = await r.json();
      _raCritCompState.userDocs = Array.isArray(d.documents) ? d.documents : [];
    }
  } catch (_) { _raCritCompState.userDocs = []; }
  return _raCritCompState.userDocs;
}

function _raPopulateCritCompModels(currentModel) {
  const src = document.getElementById('raCritiqueModelSelect');
  const dst = document.getElementById('raCritCompModelSelect');
  if (!dst) return;
  if (src && src.innerHTML) {
    const prev = dst.value;
    dst.innerHTML = src.innerHTML;
    if (prev) dst.value = prev;
    if (!dst.value && dst.options.length) dst.selectedIndex = 0;
  } else {
    dst.innerHTML = `<option value="google/gemini-4-neon">Gemini 4 Neon</option><option value="anthropic/claude-sonnet-5.5">Claude Sonnet 5.5</option>`;
  }
}

async function _raInitCriticalCompareTab(msg, audit) {
  _raPopulateCritCompModels(msg && msg.model ? msg.model : '');
  const existing = (msg && msg.critical_comparison) || (audit && audit.critical_comparison) || null;
  _raRenderCriticalComparison(existing);

  const sid = String(activeSessionId || '');
  const gname = String((msg && msg.agent_group) || '').trim();
  _raCritCompState.spec = { none: true, internal_shamela: [], external_tavily: [], user_docs: [] };
  if (existing && existing.targets_spec && typeof existing.targets_spec === 'object') {
    _raCritCompState.spec = {
      none: false,
      internal_shamela: [...(existing.targets_spec.internal_shamela || [])],
      external_tavily: [...(existing.targets_spec.external_tavily || [])],
      user_docs: [...(existing.targets_spec.user_docs || [])],
    };
  }
  _raRenderCriticalCompareTargets();
  try {
    const qs = new URLSearchParams({ chat_id: sid, group_name: gname }).toString();
    const [cfgRes] = await Promise.all([
      fetch('/api/chat/critical-compare/config?' + qs),
      _raEnsureCritCompUserDocs(),
    ]);
    if (cfgRes && cfgRes.ok) {
      const cfg = await cfgRes.json();
      if (cfg && cfg.critical_comparison && !existing) {
        const cc = cfg.critical_comparison;
        _raCritCompState.spec = {
          none: !!cc.none,
          internal_shamela: [...(cc.internal_shamela || [])],
          external_tavily: [...(cc.external_tavily || [])],
          user_docs: [...(cc.user_docs || [])],
        };
      }
      if (!existing && cfg && cfg.saved_result && cfg.saved_result.status === 'ok') {
        if (msg) msg.critical_comparison = cfg.saved_result;
        if (audit) audit.critical_comparison = cfg.saved_result;
        _raRenderCriticalComparison(cfg.saved_result);
      }
    }
  } catch (_) {}
  _raRenderCriticalCompareTargets();
}

function _raRenderCriticalCompareTargets() {
  const box = document.getElementById('raCritCompTargetsBox');
  if (!box) return;
  const sp = _raCritCompState.spec;
  const chips = [
    ...(sp.internal_shamela || []).map((b, i) => `<span class="ra-cc-chip">📚 #${b.id} ${escapeHtml(b.title || '')} <button type="button" onclick="_raCritCompDrop('internal_shamela',${i})">×</button></span>`),
    ...(sp.external_tavily || []).map((t, i) => `<span class="ra-cc-chip">🌐 ${escapeHtml(t)} <button type="button" onclick="_raCritCompDrop('external_tavily',${i})">×</button></span>`),
    ...(sp.user_docs || []).map((u, i) => `<span class="ra-cc-chip">📄 ${escapeHtml(u.name || u.id)} <button type="button" onclick="_raCritCompDrop('user_docs',${i})">×</button></span>`),
  ];
  const udocs = (_raCritCompState.userDocs || []).filter(d => d && d.status === 'done').slice(0, 6);
  box.innerHTML = `
    <div style="font-size:12px; font-weight:700; color:#9a3412;">المصادر المحددة للمقارنة النقدية (بلا تقييد بسقف الوفاة ولا الشاملة وحدها):</div>
    <div class="ra-cc-targets-row">
      ${chips.length ? chips.join('') : '<span style="font-size:12px; opacity:0.75;">لا توجد مصادر محددة بعد — أضف كتابًا من الشاملة أو موضوعًا خارجيًا عبر تافيلي أو اختر من ملفاتك المرفوعة أدناه.</span>'}
    </div>
    <div class="ra-cc-add-bar">
      <input type="text" id="raCcShamelaSearch" value="${escapeHtml(_raCritCompState.shamelaQ || '')}" oninput="_raCritCompFilterShamela(this.value)" placeholder="📚 ابحث لإضافة كتاب من الشاملة (مثل: التويجري، عقيدة أهل الإيمان)…">
      <input type="text" id="raCcTavilyInput" placeholder="🌐 أضف مقارنة خارجية عبر تافيلي (مثل: نصوص التوراة في خلق آدم)…" onkeydown="if(event.key==='Enter'){event.preventDefault(); _raCritCompAddTavily();}">
      <button type="button" class="ra-btn-action" onclick="_raCritCompAddTavily()">+ إضافة خارجي</button>
    </div>
    <div id="raCcShamelaHits" class="mcpe-search-results" style="max-height:110px;"></div>
    ${udocs.length ? `
      <div class="ra-cc-targets-row" style="font-size:11.5px;">
        <span style="opacity:0.75;">📄 ملفاتك المرفوعة:</span>
        ${udocs.map(d => {
          const on = (sp.user_docs || []).some(x => x.id === d.id);
          return `<button type="button" class="mcpe-chip-btn ${on ? 'is-on' : ''}" onclick="_raCritCompToggleDoc('${escapeHtml(d.id)}','${escapeHtml(d.name)}')">${on ? '✓ ' : '+ '}${escapeHtml(d.name)}</button>`;
        }).join('')}
      </div>` : ''}
  `;
}

async function _raCritCompFilterShamela(q) {
  _raCritCompState.shamelaQ = q;
  const hitsBox = document.getElementById('raCcShamelaHits');
  if (!hitsBox) return;
  const s = String(q || '').trim();
  if (s.length < 2) { hitsBox.innerHTML = ''; return; }
  const cat = await _raEnsureCritCompCatalog();
  const list = cat.filter(b => (b.title || '').includes(s) || (b.author || '').includes(s) || String(b.id) === s).slice(0, 8);
  if (!list.length) { hitsBox.innerHTML = '<small style="opacity:0.7;">لا توجد نتائج مطابقة.</small>'; return; }
  hitsBox.innerHTML = list.map(b => `
    <button type="button" class="mcpe-book-hit" onclick="_raCritCompAddShamela(${b.id}, '${escapeHtml(b.title || '').replace(/'/g, "\\'")}')">
      <span>#${b.id} ${escapeHtml(b.title || '')}</span>
      <small>${escapeHtml(b.author || '')}${b.death ? ` (ت ${b.death}هـ)` : ''}</small>
    </button>
  `).join('');
}

function _raCritCompAddShamela(id, title) {
  const arr = _raCritCompState.spec.internal_shamela;
  if (arr.length >= 3) { if (typeof showToast === 'function') showToast('الحد الأقصى 3 كتب من الشاملة', 2800); return; }
  if (!arr.some(x => Number(x.id) === Number(id))) arr.push({ id: Number(id), title });
  _raCritCompState.spec.none = false;
  _raCritCompState.shamelaQ = '';
  _raRenderCriticalCompareTargets();
}

function _raCritCompAddTavily() {
  const inp = document.getElementById('raCcTavilyInput');
  const val = String(inp ? inp.value : '').trim();
  const arr = _raCritCompState.spec.external_tavily;
  if (!val) return;
  if (arr.length >= 3) { if (typeof showToast === 'function') showToast('الحد الأقصى 3 موضوعات خارجية', 2800); return; }
  if (!arr.includes(val)) arr.push(val);
  _raCritCompState.spec.none = false;
  if (inp) inp.value = '';
  _raRenderCriticalCompareTargets();
}

function _raCritCompToggleDoc(id, name) {
  const arr = _raCritCompState.spec.user_docs;
  const idx = arr.findIndex(x => x.id === id);
  if (idx >= 0) arr.splice(idx, 1);
  else if (arr.length < 3) arr.push({ id, name });
  _raCritCompState.spec.none = !(arr.length || _raCritCompState.spec.internal_shamela.length || _raCritCompState.spec.external_tavily.length);
  _raRenderCriticalCompareTargets();
}

function _raCritCompDrop(bucket, idx) {
  if (_raCritCompState.spec[bucket]) _raCritCompState.spec[bucket].splice(idx, 1);
  const sp = _raCritCompState.spec;
  sp.none = !(sp.internal_shamela.length || sp.external_tavily.length || sp.user_docs.length);
  _raRenderCriticalCompareTargets();
}

function _raRenderCriticalComparison(cc) {
  const body = document.getElementById('raCritCompBody');
  const btn = document.getElementById('raCritCompRunBtn');
  const status = document.getElementById('raCritCompStatus');
  const badge = document.getElementById('raTabCritCompBadge');
  if (status) status.style.display = 'none';
  if (!body) return;

  if (!cc || typeof cc !== 'object' || cc.status !== 'ok') {
    if (btn) btn.textContent = '⚖️ بدء المقارنة النقدية';
    if (badge) badge.textContent = '';
    body.innerHTML = '<div class="ra-critique-empty">حدّد المصادر المطلوبة أعلاه (أو اعتمد المصادر المسجّلة في عقد المشروع) ثم اضغط <b>«⚖️ بدء المقارنة النقدية»</b> لعقد مقارنة ونقد شاملين بعد اكتمال البحث.</div>';
    _raUpdateCritCompSelBadge();
    return;
  }

  if (btn) btn.textContent = '🔄 إعادة المقارنة النقدية';
  const sc = cc.scores || {};
  const srcList = Array.isArray(cc.sources_compared) ? cc.sources_compared : [];
  if (badge) badge.textContent = `${srcList.length} مصدر`;
  const metaBits = [cc.model, cc.elapsed_sec ? `${cc.elapsed_sec}ث` : ''].filter(Boolean).join(' · ');

  const renderCheckList = (arr, emptyMsg, tag) => {
    const items = Array.isArray(arr) ? arr.filter(Boolean) : [];
    if (!items.length) return `<li style="opacity:0.7;">${emptyMsg}</li>`;
    return items.map(txt => {
      const s = String(txt);
      const payload = `${tag}: ${s}`;
      return `<li class="ra-crit-check-item"><label style="display:flex;align-items:flex-start;gap:8px;flex:1;cursor:pointer;"><input type="checkbox" class="ra-cc-gov-check" data-cc-text="${escapeHtml(payload)}" onchange="_raUpdateCritCompSelBadge()" style="margin-top:4px;flex-shrink:0;"><span>${escapeHtml(s)}</span></label></li>`;
    }).join('');
  };

  const renderBullets = (arr, emptyTxt) => {
    const items = Array.isArray(arr) ? arr.filter(Boolean) : [];
    if (!items.length) return `<div style="opacity:0.7;">${emptyTxt}</div>`;
    return `<ul>${items.map(x => `<li>${escapeHtml(String(x))}</li>`).join('')}</ul>`;
  };

  const sourcesHtml = srcList.map(s => {
    const icon = s.kind === 'tavily' ? '🌐' : (s.kind === 'user_doc' ? '📄' : '📚');
    const urlsHtml = (Array.isArray(s.urls) && s.urls.length)
      ? `<div style="font-size:11px;opacity:0.8;margin-top:4px;">المصادر الخارجية: ${s.urls.slice(0, 4).map((u, idx) => `<a href="${escapeHtml(u)}" target="_blank" rel="noopener noreferrer">[${idx + 1}]</a>`).join(' ')}</div>`
      : '';
    return `
      <div class="ra-cc-source-card">
        <div class="ra-cc-source-head">
          <span>${icon} المقارنة مع: ${escapeHtml(s.title || 'مصدر مقارَن')}</span>
          <span style="font-size:11.5px;font-weight:600;opacity:0.8;">${escapeHtml(s.meta || '')}${s.retrieved_count ? ` · ${s.retrieved_count} مقطعًا` : ''}</span>
        </div>
        <div class="ra-cc-source-cols">
          <div class="ra-cc-subbox"><b>✅ أوجه الاتفاق بين البحثين</b>${renderBullets(s.agreements, '—')}</div>
          <div class="ra-cc-subbox"><b>🌟 ما تميّز به بحثنا</b>${renderBullets(s.our_advantages, '—')}</div>
          <div class="ra-cc-subbox"><b>📌 ما زاد به المصدر المقارَن على بحثنا</b>${renderBullets(s.their_advantages, '—')}</div>
          <div class="ra-cc-subbox"><b>⚖️ مناقشة نقدية لأهم الفروق والنصوص</b>${renderBullets(s.critical_notes, '—')}</div>
        </div>
        ${urlsHtml}
      </div>`;
  }).join('');

  const ax = cc.critique_axes || {};
  body.innerHTML = `
    <div class="ra-critique-summary" style="background:rgba(180,83,9,0.08);border-color:rgba(180,83,9,0.22);">
      <div class="ra-cc-scores-row">
        <div class="ra-cc-score-mini"><b>${typeof sc.accuracy === 'number' ? sc.accuracy + '%' : '—'}</b><span>الدقة</span></div>
        <div class="ra-cc-score-mini"><b>${typeof sc.coverage === 'number' ? sc.coverage + '%' : '—'}</b><span>الاستيعاب</span></div>
        <div class="ra-cc-score-mini"><b>${typeof sc.rigor === 'number' ? sc.rigor + '%' : '—'}</b><span>الإحكام النقدي</span></div>
      </div>
      <div class="ra-critique-verdict">
        <div>${escapeHtml(cc.overall_verdict || '')}</div>
        ${metaBits ? `<div class="ra-critique-meta">النموذج المقارِن: ${escapeHtml(metaBits)}</div>` : ''}
      </div>
    </div>

    ${sourcesHtml ? `<div class="ra-cc-sources-grid">${sourcesHtml}</div>` : ''}

    <div class="ra-critique-grid">
      <div class="ra-critique-box is-attr">
        <h4>🎯 الدقة العلمية والتوثيقية</h4>
        <ul>${renderCheckList(ax.accuracy_notes, 'لم تُرصد مآخذ جوهرية في الدقة.', 'الدقة العلمية')}</ul>
      </div>
      <div class="ra-critique-box is-gaps">
        <h4>🕳️ القصور في المسائل وعدم شمول البحث</h4>
        <ul>${renderCheckList(ax.coverage_gaps, 'لا يوجد قصور ظاهر في المسائل.', 'القصور في المسائل')}</ul>
      </div>
      <div class="ra-critique-box is-gaps">
        <h4>🔗 النقول بالواسطة</h4>
        <ul>${renderCheckList(ax.mediated_quotes, 'لم يُرصد نقل بالواسطة.', 'نقل بالواسطة')}</ul>
      </div>
      <div class="ra-critique-box is-attr">
        <h4>📏 نقول طويلة جدًا من كتاب محدد</h4>
        <ul>${renderCheckList(ax.long_single_book_quotes, 'توزيع النقول وطولها متوازن.', 'إطالة من كتاب محدد')}</ul>
      </div>
      <div class="ra-critique-box is-gaps">
        <h4>📜 عدم تخريج الأحاديث والآثار</h4>
        <ul>${renderCheckList(ax.missing_takhrij, 'جميع الأحاديث والآثار مخرّجة.', 'تخريج حديث/أثر')}</ul>
      </div>
      <div class="ra-critique-box is-attr">
        <h4>⚖️ عدم بيان درجة الأحاديث</h4>
        <ul>${renderCheckList(ax.missing_grading, 'درجة الأحاديث مبيّنة ومضبوطة.', 'بيان درجة حديث')}</ul>
      </div>
      <div class="ra-critique-box is-str">
        <h4>♻️ مواضع مكررة في البحث</h4>
        <ul>${renderCheckList(ax.redundancies, 'لا يوجد تكرار ظاهر في المتن.', 'معالجة تكرار')}</ul>
      </div>
      <div class="ra-critique-box is-act">
        <h4>🛠️ مواضع يجب استكمالها في البحث</h4>
        <ul>${renderCheckList(ax.completion_points, 'لا توجد مواضع ناقصة عاجلة.', 'موضع للاستكمال')}</ul>
      </div>
    </div>
  `;
  _raUpdateCritCompSelBadge();
}

function _raSelectedCritCompItems() {
  return Array.from(document.querySelectorAll('.ra-cc-gov-check:checked'))
    .map(el => String(el.getAttribute('data-cc-text') || '').trim())
    .filter(Boolean);
}

function _raUpdateCritCompSelBadge() {
  const sel = _raSelectedCritCompItems();
  const bar = document.getElementById('raCritCompGovBar');
  const sum = document.getElementById('raCritCompSelSummary');
  if (bar) bar.style.display = sel.length ? 'flex' : 'none';
  if (sum) sum.textContent = `تم تحديد ${sel.length} موضعًا من المقارنة النقدية للاستدراك والمعالجة`;
}

async function runResearchCriticalComparison() {
  const idx = _raState.msgIdx;
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (idx === null || !session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  const sp = _raCritCompState.spec;
  const hasAny = (sp.internal_shamela || []).length || (sp.external_tavily || []).length || (sp.user_docs || []).length;
  if (!hasAny) {
    if (typeof showToast === 'function') showToast('أضف مصدرًا واحدًا على الأقل (كتابًا من الشاملة أو موضوعًا خارجيًا عبر تافيلي أو ملفًا مرفوعًا)', 3800);
    return;
  }
  const sel = document.getElementById('raCritCompModelSelect');
  const btn = document.getElementById('raCritCompRunBtn');
  const status = document.getElementById('raCritCompStatus');
  const chosenModel = (sel && sel.value) || 'google/gemini-4-neon';

  let question = String(session.title || '').trim();
  for (let i = idx - 1; i >= 0; i--) {
    if (session.messages[i] && session.messages[i].role === 'user') {
      const q = String(session.messages[i].content || '').trim();
      if (q && q !== 'ابحث' && q !== 'بحث') { question = q; break; }
    }
  }

  if (btn) btn.disabled = true;
  if (status) {
    status.style.display = '';
    status.textContent = `⏳ جارٍ جلب نصوص المصادر المقارَنة وعقد المقارنة النقدية الشاملة عبر ${chosenModel}…`;
  }
  try {
    const resp = await fetch('/api/chat/critical-compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chat_id: activeSessionId || '',
        group_name: msg.agent_group || '',
        question,
        answer: msg.content || '',
        critical_comparison: sp,
        model: chosenModel,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'تعذر إتمام المقارنة النقدية');
    msg.critical_comparison = data;
    if (!msg.research_audit) msg.research_audit = _raState.audit || {};
    msg.research_audit.critical_comparison = data;
    if (_raState.audit) _raState.audit.critical_comparison = data;
    saveChatSessions();
    _raRenderCriticalComparison(data);
    try { renderSessionMessages(activeSessionId); } catch (_) {}
  } catch (err) {
    if (status) {
      status.style.display = '';
      status.textContent = `⚠️ ${err.message || 'تعذر إتمام المقارنة النقدية'}`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function sendCriticalCompareAmendments() {
  const items = _raSelectedCritCompItems();
  if (!items.length) {
    if (typeof showToast === 'function') showToast('حدّد موضعًا واحدًا على الأقل من المقارنة النقدية أولًا', 3500);
    return;
  }
  const session = (typeof chatSessions !== 'undefined') ? chatSessions.find(s => s.id === activeSessionId) : null;
  if (!session) return;
  const parentIdx = _raState.msgIdx;
  const listTxt = items.map((it, i) => `${i + 1}. ${it}`).join('\n');
  session.messages.push({
    role: 'user',
    content: `⚖️ استدراك ومعالجة (${items.length}) موضعًا مختارًا من المقارنة النقدية:\n${listTxt}`,
  });
  saveChatSessions();
  closeResearchAuditModal();
  renderSessionMessages(activeSessionId);
  await requestChatReply(session, {
    riskControl: { items: [], audit_items: items },
    isAmendment: true,
    amendmentParentIdx: parentIdx,
  });
  if (typeof showToast === 'function') showToast('⚖️ تم استكمال الاستدراكات من المقارنة النقدية — يمكنك دمجها عبر زر «✅ إغلاق البحث»', 4500);
}

window.runResearchCriticalComparison = runResearchCriticalComparison;
window.sendCriticalCompareAmendments = sendCriticalCompareAmendments;
window._raCritCompFilterShamela = _raCritCompFilterShamela;
window._raCritCompAddShamela = _raCritCompAddShamela;
window._raCritCompAddTavily = _raCritCompAddTavily;
window._raCritCompToggleDoc = _raCritCompToggleDoc;
window._raCritCompDrop = _raCritCompDrop;
window._raUpdateCritCompSelBadge = _raUpdateCritCompSelBadge;

function applyCritiqueFollowup(stepIndex) {
  const crit = (_raState.audit && _raState.audit.critique) || null;
  const steps = (crit && Array.isArray(crit.actionable_steps)) ? crit.actionable_steps : [];
  const text = steps[stepIndex];
  if (!text) return;
  // وسم الإرسال القادم كجولة استدراك مرتبطة بالبحث الأصلي (1.10.960)
  _raState.pendingAmendment = {
    parentIdx: _raState.msgIdx,
    sessionId: activeSessionId,
  };
  closeResearchAuditModal();
  const input = document.getElementById('chatInputText')
    || document.getElementById('chatInput')
    || document.querySelector('textarea.chat-textarea');
  if (input) {
    const cur = String(input.value || '').trim();
    const cleanStep = String(text).trim();
    input.value = cur ? `${cur}\n- ${cleanStep}` : cleanStep;
    input.style.height = 'auto';
    input.style.height = Math.min(220, Math.max(44, input.scrollHeight)) + 'px';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.scrollIntoView({ behavior: 'smooth', block: 'center' });
    input.focus();
  }
  if (typeof showToast === 'function') showToast('تم إدراج الاستدراك في مربع الحوار — عند إرساله سيظهر زر «✅ إغلاق البحث» في جوابه');
}

async function closeAndConsolidateResearch(amendIdx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[amendIdx]) return;
  if (chatGraphBusy) return;

  const msgs = session.messages;
  const amendMsg = msgs[amendIdx];

  // 1) تحديد البحث الأصلي الأساسي المرتبط بهذا الاستدراك
  let baseIdx = (typeof amendMsg.amendment_parent_idx === 'number'
    && msgs[amendMsg.amendment_parent_idx]
    && msgs[amendMsg.amendment_parent_idx].role === 'assistant')
    ? amendMsg.amendment_parent_idx
    : -1;
  if (baseIdx < 0) {
    for (let i = amendIdx - 1; i >= 0; i--) {
      const m = msgs[i];
      if (m && m.role === 'assistant' && !m.is_amendment_reply && !m.selection_research && (m.content || '').trim()) {
        baseIdx = i;
        break;
      }
    }
  }
  if (baseIdx < 0) {
    if (typeof showToast === 'function') showToast('⚠️ لم يُعثر على البحث الأصلي لدمج الاستدراكات معه.');
    return;
  }
  const baseMsg = msgs[baseIdx];

  // 2) تحديد السؤال الأصلي للبحث
  let origQuestion = '';
  for (let i = baseIdx - 1; i >= 0; i--) {
    if (msgs[i] && msgs[i].role === 'user' && (msgs[i].content || '').trim()) {
      origQuestion = String(msgs[i].content || '');
      break;
    }
  }

  // 3) جمع جميع الاستدراكات الواقعة بعد البحث الأصلي حتى amendIdx (بما فيها الجواب الحالي)
  const amendments = [];
  for (let i = baseIdx + 1; i <= amendIdx; i++) {
    const m = msgs[i];
    if (m && m.role === 'assistant' && !m.selection_research && (m.content || '').trim()) {
      let pr = '';
      if (i > 0 && msgs[i - 1] && msgs[i - 1].role === 'user') {
        pr = String(msgs[i - 1].content || '');
      }
      amendments.push({ prompt: pr, answer: String(m.content || '') });
    }
  }
  if (!amendments.length) {
    if (typeof showToast === 'function') showToast('لا توجد استدراكات لدمجها.');
    return;
  }

  // نموذج الإغلاق المخصّص السريع واسع السياق (google/gemini-3.8-flash + احتياطي google/gemini-4-neon)
  const primaryModel = 'google/gemini-3.8-flash';
  const fallbackModel = 'google/gemini-4-neon';
  const _provKeys = (typeof readProviderKeys === 'function') ? readProviderKeys() : {};
  const _apiKey = (_provKeys && _provKeys.openrouter) || localStorage.getItem('almojtahed_openrouter_key') || '';
  const container = document.getElementById('chatMessagesContainer') || document.getElementById('chatMessages');
  const typingBubble = document.createElement('div');
  typingBubble.className = 'message-bubble assistant';
  typingBubble.id = 'typingBubbleIndicator';
  const liveTraceId = (typeof createLiveTraceId === 'function') ? createLiveTraceId() : ('tr-cons-' + Date.now());
  typingBubble.innerHTML = `
    <div class="message-avatar">مج</div>
    <div class="message-content">
      <span style="display:inline-block;animation:pulse 1.2s infinite;font-size:13.5px;color:var(--text-muted);">
        🔒 جارٍ إغلاق البحث ودمج ${amendments.length} استدراك وإعادة التنسيق بأقصى سعة عبر «<strong>${escapeHtml(cleanModelDisplayName(primaryModel))}</strong>» (احتياطي: ${escapeHtml(cleanModelDisplayName(fallbackModel))} — بلا MCP)…
      </span>
      <div class="lt-bubble-bar">
        <button type="button" class="lt-trace-open-btn" onclick="openLiveTraceModal('${liveTraceId}')">
          <span class="lt-live-dot"></span>
          <span>📡 متابعة الطلب</span>
        </button>
        <span class="lt-live-pill" id="ltInlinePill_${liveTraceId}">جاري إرسال طلب الإغلاق إلى OpenRouter…</span>
      </div>
    </div>
  `;
  if (container) {
    container.appendChild(typingBubble);
    scrollToBottom();
  }
  const stopClock = startChatAnswerClock(typingBubble);
  if (typeof attachLiveTraceInline === 'function') {
    attachLiveTraceInline(liveTraceId, { model: primaryModel, pillId: `ltInlinePill_${liveTraceId}` });
  }
  const control = startChatRun();
  try {
    const resp = await fetch('/api/chat/consolidate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: control.signal,
      body: JSON.stringify({
        trace_id: liveTraceId,
        question: origQuestion,
        base_answer: baseMsg.content || '',
        amendments,
        model: primaryModel,
        api_key: _apiKey || null,
        print_format: true,
      }),
    });
    const data = await resp.json();
    const durMs = stopClock();
    if (typeof detachLiveTraceInline === 'function') detachLiveTraceInline(liveTraceId, data.request_trace || null);
    typingBubble.remove();
    if (!resp.ok) throw new Error(data.detail || 'تعذر إغلاق البحث ودمج الاستدراكات');

    const _activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
    session.messages.push({
      role: 'assistant',
      content: data.reply || '',
      model: data.model || primaryModel,
      provider: baseMsg.provider || _activeProvider,
      agent_group: '🔒 إغلاق البحث ودمج الاستدراكات (بلا MCP)',
      duration_ms: durMs,
      stage: 'final',
      research_closed: true,
      closed_base_idx: baseIdx,
      drafts_collapsed: false,
      merge_integrity: (data.merge_integrity && typeof data.merge_integrity === 'object') ? data.merge_integrity : undefined,
      research_audit: (data.research_audit && typeof data.research_audit === 'object') ? data.research_audit : undefined,
      request_trace: (data.request_trace && typeof data.request_trace === 'object') ? data.request_trace : undefined,
      witnesses: [],
    });
    saveChatSessions();
    renderSessionMessages(activeSessionId);
    scrollToBottom();
    if (typeof showToast === 'function') showToast('✅ تم إغلاق البحث ودمج الاستدراكات وإعادة التنسيق بنجاح');
  } catch (err) {
    stopClock();
    if (typeof detachLiveTraceInline === 'function') detachLiveTraceInline(liveTraceId, null);
    typingBubble.remove();
    if (!chatStopped(err) && typeof showToast === 'function') {
      showToast(`⚠️ ${err.message || 'تعذر إغلاق البحث'}`);
    }
  } finally {
    endChatRun();
  }
}

// ═══════════════════════════════════════════════════════════════════════
// ضمان سلامة الدمج ومقارنة قبل/بعد الإغلاق + طيّ المسودات (1.10.963)
// ═══════════════════════════════════════════════════════════════════════
function _findClosedDraftRange(msgs, closedIdx) {
  if (!Array.isArray(msgs) || closedIdx <= 0) return null;
  const closedMsg = msgs[closedIdx];
  if (!closedMsg) return null;
  // تحديد أول رسالة بعد سؤال الباحث الأصلي (حتى يبقى سؤال الباحث ظاهرًا دائمًا)
  let baseIdx = (typeof closedMsg.closed_base_idx === 'number' && closedMsg.closed_base_idx >= 0 && closedMsg.closed_base_idx < closedIdx)
    ? closedMsg.closed_base_idx
    : -1;
  if (baseIdx < 0) {
    // للرسائل المغلقة سابقًا: ابحث عن أول رسالة مساعد بعد أول سؤال مستخدم
    let firstUser = -1;
    for (let i = 0; i < closedIdx; i++) {
      if (msgs[i] && msgs[i].role === 'user') { firstUser = i; break; }
    }
    baseIdx = (firstUser >= 0 && firstUser + 1 < closedIdx) ? (firstUser + 1) : -1;
  } else {
    // إذا كان قبل baseIdx مسودة أقدم من نفس السؤال (مثل إعادة توليد)، نضمّها أيضًا في الطيّ
    let prevUser = -1;
    for (let i = baseIdx - 1; i >= 0; i--) {
      if (msgs[i] && msgs[i].role === 'user') { prevUser = i; break; }
    }
    if (prevUser >= 0 && prevUser + 1 < baseIdx) baseIdx = prevUser + 1;
  }
  if (baseIdx < 0 || baseIdx >= closedIdx) return null;
  return { startIdx: baseIdx, endIdx: closedIdx - 1, count: closedIdx - baseIdx };
}

function _renderMergeDiffCardHtml(msg, idx) {
  const mi = msg && msg.merge_integrity;
  if (!mi || typeof mi !== 'object') {
    return `<div class="chat-merge-diff-card">⏳ جارٍ حساب مقارنة قبل / بعد الإغلاق…</div>`;
  }
  const d = mi.diff || {};
  const fmtDelta = (obj, suffix = '') => {
    const val = Number((obj && obj.delta) || 0);
    const cls = val > 0 ? 'is-pos' : (val < 0 ? 'is-neg' : 'is-flat');
    const sign = val > 0 ? `+${val}` : `${val}`;
    return `<span class="chat-merge-delta ${cls}">${sign}${suffix}</span>`;
  };
  const kpi = (label, obj, suffix = '') => `
    <div class="chat-merge-kpi">
      <div class="chat-merge-kpi-label">${label}</div>
      <div class="chat-merge-kpi-vals">
        <span>${Number((obj && obj.before) || 0).toLocaleString()}${suffix}</span>
        <span>←</span>
        <span>${Number((obj && obj.after) || 0).toLocaleString()}${suffix}</span>
        ${fmtDelta(obj, suffix)}
      </div>
    </div>
  `;
  const added = Array.isArray(mi.added_citations) ? mi.added_citations : [];
  const dropped = Array.isArray(mi.dropped_citations) ? mi.dropped_citations : [];
  const hall = Array.isArray(mi.hallucinated_citations) ? mi.hallucinated_citations : [];
  return `
    <div class="chat-merge-diff-card" id="mergeDiffCard${idx}">
      <div class="chat-merge-diff-head">
        <span>📊 مقارنة «قبل / بعد الإغلاق» وفحص سلامة الدمج الحتمي</span>
        <button type="button" class="btn-closed-tool" onclick="toggleConsolidationDiff(${idx})">إغلاق البطاقة ✕</button>
      </div>
      <div class="chat-merge-kpi-grid">
        ${kpi('الدرجة الكلية', d.overall, '%')}
        ${kpi('عدد الحواشي', d.footnotes)}
        ${kpi('الكتب الفريدة', d.unique_books)}
        ${kpi('أختام التوثيق', d.stamps)}
        ${kpi('تغطية PDF', d.pdf_pct, '%')}
        ${kpi('كلمات المتن', d.words)}
      </div>
      <div style="font-size:12px;color:var(--text-secondary);">
        🛡️ <strong>حفظ إحالات الأصل:</strong> ${mi.base_preserved || 0} من ${mi.base_total || 0} (${mi.base_preserved_pct ?? 100}%)
        · <strong>إحالات جديدة مدمجة من الاستدراكات:</strong> ${mi.amend_new_included || 0} من ${mi.amend_new_total || 0}
        · <strong>إحالات خارج المصادر:</strong> ${hall.length}
      </div>
      ${added.length ? `
        <div class="chat-merge-list">
          <div class="chat-merge-list-title" style="color:#15803d;">✨ إحالات جديدة أُدرجت من الاستدراكات (${added.length})</div>
          <ul>${added.map(c => `<li>${escapeHtml(c.book || '')} ${escapeHtml(c.loc || '')}</li>`).join('')}</ul>
        </div>
      ` : ''}
      ${dropped.length ? `
        <div class="chat-merge-list">
          <div class="chat-merge-list-title" style="color:#b45309;">⚠️ إحالات لم تظهر في النسخة المغلقة (${dropped.length})</div>
          <ul>${dropped.map(c => `<li><strong>[${escapeHtml(c.source || 'الأصل')}]</strong> ${escapeHtml(c.book || '')} ${escapeHtml(c.loc || '')}</li>`).join('')}</ul>
        </div>
      ` : ''}
      ${hall.length ? `
        <div class="chat-merge-list">
          <div class="chat-merge-list-title" style="color:#b91c1c;">🚨 إحالات غير واردة في الأصل ولا في الاستدراكات (${hall.length})</div>
          <ul>${hall.map(c => `<li>${escapeHtml(c.book || '')} ${escapeHtml(c.loc || '')}</li>`).join('')}</ul>
        </div>
      ` : ''}
    </div>
  `;
}

function _renderClosedToolbarHtml(msgs, msg, idx) {
  const mi = msg && msg.merge_integrity;
  let pillHtml = '';
  if (mi && typeof mi === 'object') {
    const stCls = mi.status === 'error' ? 'is-err' : (mi.status === 'warn' ? 'is-warn' : 'is-ok');
    const icon = mi.status === 'error' ? '🚨' : (mi.status === 'warn' ? '⚠️' : '🛡️');
    const addedTxt = mi.amend_new_included ? ` + دُمج ${mi.amend_new_included}` : '';
    pillHtml = `<span class="chat-integrity-pill ${stCls}" title="نسبة حفظ إحالات الأصل بعد الدمج بلا MCP">${icon} سلامة الدمج: ${mi.base_preserved_pct ?? 100}% (${mi.base_preserved || 0}/${mi.base_total || 0}${addedTxt})</span>`;
  }
  const rng = _findClosedDraftRange(msgs, idx);
  const collapseBtn = (rng && rng.count > 0)
    ? `<button type="button" class="btn-closed-tool" onclick="toggleClosedResearchDrafts(${idx})" title="طيّ أو إظهار المسودة الأصلية وجولات الاستدراك الوسيطة">${msg.drafts_collapsed ? `📂 إظهار المسودات (${rng.count})` : `🗂️ طيّ المسودات (${rng.count})`}</button>`
    : '';
  const diffBtn = `<button type="button" class="btn-closed-tool" onclick="toggleConsolidationDiff(${idx})" title="مقارنة الأرقام والحواشي والكتب قبل وبعد الإغلاق">${msg._showMergeDiff ? '📊 إخفاء المقارنة' : '📊 مقارنة قبل / بعد'}</button>`;
  return `
    <div class="chat-closed-toolbar">
      <div class="chat-closed-badge" title="نسخة نهائية مدمجة بعد إغلاق البحث وإدراج الاستدراكات وإعادة التنسيق بالنموذج الأساسي بلا MCP">
        <span>✅ النسخة النهائية المغلقة بعد دمج الاستدراكات</span>
      </div>
      ${pillHtml}
      ${diffBtn}
      ${collapseBtn}
    </div>
    ${msg._showMergeDiff ? _renderMergeDiffCardHtml(msg, idx) : ''}
  `;
}

async function toggleConsolidationDiff(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  msg._showMergeDiff = !msg._showMergeDiff;
  // للبحوث المغلقة قبل 1.10.963: احسب فاحص السلامة والمقارنة فوريًا بلا LLM
  if (msg._showMergeDiff && !msg.merge_integrity) {
    renderSessionMessages(activeSessionId, { keepPosition: true });
    try {
      const msgs = session.messages;
      let baseIdx = (typeof msg.closed_base_idx === 'number' && msgs[msg.closed_base_idx]) ? msg.closed_base_idx : -1;
      if (baseIdx < 0) {
        // اختيار البحث الأصلي الأوثق قبل الإغلاق (الأول/المعاد توليده للسؤال الأول أو الأطول نصيًا)
        let bestLen = -1;
        for (let i = 0; i < idx; i++) {
          const m = msgs[i];
          if (m && m.role === 'assistant' && !m.is_amendment_reply && !m.research_closed && !m.selection_research) {
            const ln = String(m.content || '').length;
            if (ln >= bestLen) { bestLen = ln; baseIdx = i; }
          }
        }
      }
      if (baseIdx >= 0) {
        const amends = [];
        for (let i = baseIdx + 1; i < idx; i++) {
          if (msgs[i] && msgs[i].role === 'assistant' && !msgs[i].selection_research && (msgs[i].content || '').trim()) {
            amends.push({ answer: msgs[i].content || '' });
          }
        }
        const resp = await fetch('/api/chat/consolidate/integrity', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            base_answer: msgs[baseIdx].content || '',
            amendments: amends,
            merged_html: msg.content || '',
          }),
        });
        if (resp.ok) {
          msg.merge_integrity = await resp.json();
          saveChatSessions();
        }
      }
    } catch (_) {}
  }
  renderSessionMessages(activeSessionId, { keepPosition: true });
}

function toggleClosedResearchDrafts(idx) {
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (!session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  msg.drafts_collapsed = !msg.drafts_collapsed;
  saveChatSessions();
  renderSessionMessages(activeSessionId, { keepPosition: true });
  if (typeof showToast === 'function') {
    showToast(msg.drafts_collapsed ? '🗂️ تم طيّ المسودات وجولات الاستدراك — النسخة المغلقة وحدها ظاهرة' : '📂 تم إظهار المسودات وجولات الاستدراك');
  }
}

async function repairResearchAuditCitations() {
  const idx = _raState.msgIdx;
  const session = chatSessions.find(s => s.id === activeSessionId);
  if (idx === null || !session || !session.messages || !session.messages[idx]) return;
  const msg = session.messages[idx];
  const btn = document.getElementById('raRepairBtn');
  const prevLabel = btn ? btn.textContent : '';
  if (btn) {
    btn.disabled = true;
    btn.textContent = '⏳ جارٍ إصلاح الإحالات…';
  }
  try {
    const existingCritique = (msg.research_audit && msg.research_audit.critique)
      || (_raState.audit && _raState.audit.critique) || null;
    const roundLog = (msg.research_audit && Array.isArray(msg.research_audit.rounds))
      ? msg.research_audit.rounds : null;
    const resp = await fetch('/api/chat/audit/repair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        content: msg.content || '',
        duration_ms: msg.duration_ms || null,
        model: msg.model || '',
        round_log: roundLog,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'تعذر إصلاح الإحالات');
    const sum = data.repair_summary || {};
    if (data.reply) msg.content = data.reply;
    if (data.research_audit && typeof data.research_audit === 'object') {
      if (existingCritique) data.research_audit.critique = existingCritique;
      msg.research_audit = data.research_audit;
      _raState.audit = data.research_audit;
    }
    saveChatSessions();
    renderSessionMessages(activeSessionId, { keepPosition: true });
    if (_raState.audit) _raRenderAuditData(_raState.audit, msg);
    if (typeof showToast === 'function') {
      if (sum.total_changes > 0) {
        const parts = [];
        if (sum.pdf_upgraded) parts.push(`ترقية ${sum.pdf_upgraded} لـ PDF`);
        if (sum.mismatches_fixed) parts.push(`إصلاح ${sum.mismatches_fixed} تطابق`);
        if (sum.shifted_fixed) parts.push(`ضبط ${sum.shifted_fixed} انزياح`);
        if (sum.unstamped_fixed) parts.push(`ختم ${sum.unstamped_fixed} إحالة`);
        showToast(`🔧 تم الإصلاح الآلي (${parts.join(' · ')}) — الدرجة ${sum.score_before}% ← ${sum.score_after}%`);
      } else {
        showToast('✅ جميع الإحالات سليمة ومُثبتة على أفضل طبعة متاحة بالفعل.');
      }
    }
  } catch (err) {
    if (typeof showToast === 'function') showToast(`⚠️ ${err.message || 'تعذر إصلاح الإحالات'}`);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = prevLabel || '🔧 إصلاح الإحالات آليًا';
    }
  }
}

window.runResearchAuditCritique = runResearchAuditCritique;
window.applyCritiqueFollowup = applyCritiqueFollowup;
window.closeAndConsolidateResearch = closeAndConsolidateResearch;
window.toggleConsolidationDiff = toggleConsolidationDiff;
window.toggleClosedResearchDrafts = toggleClosedResearchDrafts;
window.repairResearchAuditCitations = repairResearchAuditCitations;

// =========================================================================
// لوحة إحصائيات ومقارنة أداء النماذج عبر أبحاثك (1.10.966 — ECharts)
// =========================================================================
const _maState = {
  data: null,
  sortKey: 'avg_overall',
  sortDir: 'desc',
  selectedModel: null,
  charts: {},
};

function _maDisposeCharts() {
  Object.values(_maState.charts).forEach((ch) => {
    try { if (ch && !ch.isDisposed()) ch.dispose(); } catch (_) {}
  });
  _maState.charts = {};
}

function _maInitChart(domId) {
  const el = document.getElementById(domId);
  if (!el || !window.echarts) return null;
  const old = window.echarts.getInstanceByDom(el);
  if (old) { try { old.dispose(); } catch (_) {} }
  const inst = window.echarts.init(el);
  _maState.charts[domId] = inst;
  return inst;
}

function _maEscape(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function _maScoreClass(v) {
  const n = Number(v) || 0;
  return n >= 85 ? 'is-high' : (n >= 68 ? 'is-mid' : 'is-low');
}

function _maIsDark() {
  const th = document.documentElement.getAttribute('data-theme') || '';
  return /dark|night|obsidian|midnight/i.test(th) || document.body.classList.contains('dark-theme');
}

async function openModelsAnalyticsDashboard() {
  const modal = document.getElementById('modelsAnalyticsModal');
  if (!modal) return;
  modal.style.display = 'flex';
  await refreshModelsAnalytics();
}

function closeModelsAnalyticsModal() {
  const modal = document.getElementById('modelsAnalyticsModal');
  if (modal) modal.style.display = 'none';
  _maDisposeCharts();
}

async function refreshModelsAnalytics() {
  const loading = document.getElementById('maLoadingBox');
  const emptyBox = document.getElementById('maEmptyBox');
  const contentWrap = document.getElementById('maContentWrap');
  const onlyRes = document.getElementById('maOnlyResearchedChk')?.checked ? 1 : 0;
  const incAmend = document.getElementById('maIncludeAmendChk')?.checked ? 1 : 0;
  const metaLine = document.getElementById('maMetaLine');
  const badge = document.getElementById('maTotalBadge');

  if (loading) loading.style.display = 'block';
  if (emptyBox) emptyBox.style.display = 'none';
  if (contentWrap) contentWrap.style.display = 'none';
  _maDisposeCharts();

  try {
    const resp = await fetch(`/api/chat/analytics/models?only_researched=${onlyRes}&include_amendments=${incAmend}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'تعذر تحميل إحصائيات النماذج');
    _maState.data = data;
    const sum = data.summary || {};
    const models = Array.isArray(data.models) ? data.models : [];

    if (badge) badge.textContent = `${sum.models_count || 0} نماذج · ${sum.total_researches || 0} بحث`;
    if (metaLine) {
      metaLine.textContent = `فُحصت ${sum.total_sessions_scanned || 0} محادثة (${sum.total_messages_scanned || 0} ردًا) · أبحاث محلّلة: ${sum.total_researches || 0} · إجمالي الأختام: ${sum.total_stamps || 0}`
        + (sum.retro_computed ? ` · حُلّل ${sum.retro_computed} بحثًا قديمًا بأثر رجعي` : '');
    }

    if (loading) loading.style.display = 'none';
    if (!models.length) {
      if (emptyBox) emptyBox.style.display = 'block';
      return;
    }
    if (contentWrap) contentWrap.style.display = 'block';
    _maRenderKpisAndChampions(sum);
    _maRenderCharts(models);
    _maRenderLeaderboard();
    const drill = document.getElementById('maDrilldownCard');
    if (drill) drill.style.display = 'none';
  } catch (err) {
    if (loading) loading.style.display = 'none';
    if (emptyBox) {
      emptyBox.style.display = 'block';
      emptyBox.textContent = `⚠️ ${err.message || 'تعذر تحميل لوحة الإحصائيات'}`;
    }
  }
}

function _maRenderKpisAndChampions(sum) {
  const kpiEl = document.getElementById('maKpiStrip');
  if (kpiEl) {
    const kpis = [
      { label: 'الأبحاث المحلّلة', val: sum.total_researches || 0, sub: `${sum.total_consolidated || 0} بحث مغلق نهائي` },
      { label: 'النماذج المقارَنة', val: sum.models_count || 0, sub: 'من سجل محادثاتك' },
      { label: 'متوسط الجودة العام', val: `${sum.avg_overall || 0}%`, sub: 'الدرجة الحتمية الموحّدة' },
      { label: 'متوسط تغطية PDF', val: `${sum.avg_pdf_pct || 0}%`, sub: 'من إجمالي الإحالات' },
      { label: 'إجمالي الأختام الموثّقة', val: sum.total_stamps || 0, sub: 'مرجع مختوم من الشاملة' },
    ];
    kpiEl.innerHTML = kpis.map((k) => `
      <div class="ma-kpi-card">
        <span class="ma-kpi-label">${_maEscape(k.label)}</span>
        <span class="ma-kpi-val">${_maEscape(k.val)}</span>
        <span class="ma-kpi-sub">${_maEscape(k.sub)}</span>
      </div>`).join('');
  }

  const chEl = document.getElementById('maChampionsGrid');
  if (chEl) {
    const ch = sum.champions || {};
    const cards = [
      { key: 'highest_quality', icon: '🏆', title: 'الأعلى جودةً كلية', fmt: (c) => `متوسط ${c.avg_overall}% (${c.count} بحث)` },
      { key: 'highest_pdf', icon: '📚', title: 'الأعلى تغطيةً لمصوّرات PDF', fmt: (c) => `تغطية PDF ${c.avg_pdf_pct}% · جودة ${c.avg_overall}%` },
      { key: 'most_accurate', icon: '🛡️', title: 'الأدق توثيقًا وتطابقًا', fmt: (c) => `توثيق ${c.avg_doc}% · ملحوظات ${c.issue_rate}%` },
      { key: 'fastest', icon: '⚡', title: 'الأسرع إنجازًا', fmt: (c) => `متوسط ${c.avg_duration_sec} ث · جودة ${c.avg_overall}%` },
    ];
    chEl.innerHTML = cards.map((item) => {
      const c = ch[item.key];
      if (!c) {
        return `<div class="ma-champ-card"><span class="ma-champ-tag">${item.icon} ${item.title}</span><span class="ma-champ-name">—</span><span class="ma-champ-stat">لا توجد بيانات كافية</span></div>`;
      }
      return `
        <div class="ma-champ-card" onclick="selectModelAnalyticsRow('${_maEscape(c.model).replace(/'/g, "\\'")}')" style="cursor:pointer;" title="انقر لاستعراض أبحاث هذا النموذج">
          <span class="ma-champ-tag">${item.icon} ${item.title}</span>
          <span class="ma-champ-name">${_maEscape(c.short_name)}</span>
          <span class="ma-champ-stat">${_maEscape(item.fmt(c))}</span>
        </div>`;
    }).join('');
  }
}

function _maRenderCharts(models) {
  const dark = _maIsDark();
  const txtCol = dark ? '#e5e0d5' : '#2f2922';
  const gridCol = dark ? 'rgba(255,255,255,0.10)' : 'rgba(120,100,70,0.15)';
  const topBars = models.slice(0, 10);

  // 1) Grouped Bar Chart: الجودة + التوثيق + التطابق + تغطية PDF
  const barCh = _maInitChart('maChartBars');
  if (barCh) {
    barCh.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { top: 0, textStyle: { color: txtCol, fontFamily: 'inherit' } },
      grid: { left: 16, right: 20, top: 36, bottom: 44, containLabel: true },
      xAxis: {
        type: 'category',
        data: topBars.map((m) => m.short_name),
        axisLabel: { color: txtCol, interval: 0, rotate: topBars.length > 5 ? 18 : 0, fontSize: 11 },
      },
      yAxis: {
        type: 'value', max: 100,
        axisLabel: { color: txtCol, formatter: '{value}%' },
        splitLine: { lineStyle: { color: gridCol } },
      },
      series: [
        { name: 'الجودة الكلية', type: 'bar', data: topBars.map((m) => m.avg_overall), itemStyle: { color: '#b8963c', borderRadius: [5, 5, 0, 0] } },
        { name: 'التوثيق', type: 'bar', data: topBars.map((m) => m.avg_doc), itemStyle: { color: '#2563eb', borderRadius: [5, 5, 0, 0] } },
        { name: 'التطابق', type: 'bar', data: topBars.map((m) => m.avg_ver), itemStyle: { color: '#16a34a', borderRadius: [5, 5, 0, 0] } },
        { name: 'تغطية PDF', type: 'bar', data: topBars.map((m) => m.avg_pdf_pct), itemStyle: { color: '#7c3aed', borderRadius: [5, 5, 0, 0] } },
      ],
    });
  }

  // 2) Radar Chart لأفضل 4 نماذج
  const radarCh = _maInitChart('maChartRadar');
  if (radarCh) {
    const top4 = models.slice(0, 4);
    const palette = ['#b8963c', '#2563eb', '#16a34a', '#7c3aed'];
    radarCh.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'item' },
      legend: { bottom: 0, textStyle: { color: txtCol, fontSize: 11 } },
      radar: {
        radius: '62%',
        center: ['50%', '45%'],
        indicator: [
          { name: 'التوثيق', max: 100 },
          { name: 'التطابق', max: 100 },
          { name: 'التنوّع', max: 100 },
          { name: 'PDF%', max: 100 },
          { name: 'الكفاءة', max: 100 },
        ],
        axisName: { color: txtCol, fontSize: 11.5 },
        splitLine: { lineStyle: { color: gridCol } },
        splitArea: { areaStyle: { color: ['transparent', dark ? 'rgba(255,255,255,0.03)' : 'rgba(184,150,60,0.04)'] } },
      },
      series: [{
        type: 'radar',
        data: top4.map((m, i) => ({
          name: m.short_name,
          value: [m.avg_doc, m.avg_ver, m.avg_div, m.avg_pdf_pct, m.avg_eff],
          lineStyle: { color: palette[i % palette.length], width: 2 },
          itemStyle: { color: palette[i % palette.length] },
          areaStyle: { color: palette[i % palette.length], opacity: 0.14 },
        })),
      }],
    });
  }

  // 3) Scatter Chart: الجودة مقابل متوسط الزمن بالثواني
  const scCh = _maInitChart('maChartScatter');
  if (scCh) {
    const pts = models.filter((m) => m.avg_duration_sec != null && m.avg_duration_sec > 0);
    if (!pts.length) {
      scCh.setOption({
        title: { text: 'لا توجد أزمنة مسجّلة بعد في الأبحاث المحلّلة', left: 'center', top: 'middle', textStyle: { color: txtCol, fontSize: 13, fontWeight: 'normal' } },
      });
    } else {
      scCh.setOption({
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'item',
          formatter: (p) => {
            const m = p.data.meta;
            return `<b>${_maEscape(m.short_name)}</b><br/>الجودة الكلية: <b>${m.avg_overall}%</b><br/>متوسط الزمن: <b>${m.avg_duration_sec} ث</b><br/>تغطية PDF: <b>${m.avg_pdf_pct}%</b><br/>عدد الأبحاث: <b>${m.count}</b>`;
          },
        },
        grid: { left: 20, right: 26, top: 24, bottom: 38, containLabel: true },
        xAxis: {
          type: 'value', name: 'الزمن (ث)', nameLocation: 'middle', nameGap: 24,
          nameTextStyle: { color: txtCol },
          axisLabel: { color: txtCol },
          splitLine: { lineStyle: { color: gridCol } },
        },
        yAxis: {
          type: 'value', name: 'الجودة %', max: 100,
          nameTextStyle: { color: txtCol },
          axisLabel: { color: txtCol },
          splitLine: { lineStyle: { color: gridCol } },
        },
        series: [{
          type: 'scatter',
          data: pts.map((m) => ({
            value: [m.avg_duration_sec, m.avg_overall],
            symbolSize: Math.max(16, Math.min(46, 14 + m.count * 5)),
            meta: m,
            itemStyle: {
              color: m.avg_overall >= 88 ? '#16a34a' : (m.avg_overall >= 75 ? '#b8963c' : '#dc2626'),
              opacity: 0.85,
            },
          })),
          label: {
            show: true,
            position: 'top',
            formatter: (p) => p.data.meta.short_name,
            color: txtCol,
            fontSize: 10.5,
          },
        }],
      });
    }
  }
}

const _MA_SORT_LABELS = {
  short_name: 'اسم النموذج',
  count: 'عدد الأبحاث',
  avg_overall: 'الجودة الكلية',
  avg_doc: 'التوثيق',
  avg_ver: 'التطابق',
  avg_pdf_pct: 'تغطية PDF',
  avg_stamps: 'متوسط الأختام',
  avg_unique_books: 'الكتب الفريدة',
  avg_duration_sec: 'متوسط الزمن',
  issue_rate: 'نسبة الملحوظات',
};

function sortModelsAnalyticsTable(key) {
  if (_maState.sortKey === key) {
    _maState.sortDir = (_maState.sortDir === 'desc') ? 'asc' : 'desc';
  } else {
    _maState.sortKey = key;
    _maState.sortDir = (key === 'avg_duration_sec' || key === 'issue_rate' || key === 'short_name') ? 'asc' : 'desc';
  }
  _maRenderLeaderboard();
}

function _maRenderLeaderboard() {
  const tbody = document.getElementById('maLeaderboardBody');
  const hint = document.getElementById('maSortHint');
  const models = ((_maState.data && _maState.data.models) || []).slice();
  const key = _maState.sortKey;
  const mul = _maState.sortDir === 'asc' ? 1 : -1;

  models.sort((a, b) => {
    const va = a[key];
    const vb = b[key];
    if (va == null && vb == null) return 0;
    if (va == null) return 1;
    if (vb == null) return -1;
    if (typeof va === 'string') return va.localeCompare(vb, 'en') * mul;
    return (Number(va) - Number(vb)) * mul;
  });

  if (hint) {
    hint.textContent = `مرتّب حسب: ${_MA_SORT_LABELS[key] || key} ${_maState.sortDir === 'asc' ? '↑' : '↓'}`;
  }
  if (!tbody) return;
  tbody.innerHTML = models.map((m, idx) => {
    const sel = (_maState.selectedModel === m.model) ? ' is-selected' : '';
    const durTxt = m.avg_duration_sec != null ? `${m.avg_duration_sec} ث` : '—';
    const issCls = m.issue_rate <= 2 ? 'ra-tag-ok' : (m.issue_rate >= 10 ? 'ra-tag-err' : '');
    return `
      <tr class="${sel}" onclick="selectModelAnalyticsRow('${_maEscape(m.model).replace(/'/g, "\\'")}')">
        <td>${idx + 1}</td>
        <td>
          <div class="ma-model-cell">
            <span class="ma-model-name">${_maEscape(m.short_name)}</span>
            <span class="ma-model-vendor">${_maEscape(m.vendor)}${m.consolidated_count ? ` · ${m.consolidated_count} مغلق` : ''}</span>
          </div>
        </td>
        <td><b>${m.count}</b></td>
        <td><span class="ma-score-pill ${_maScoreClass(m.avg_overall)}">${m.avg_overall}%</span></td>
        <td>${m.avg_doc}%</td>
        <td>${m.avg_ver}%</td>
        <td><span class="${m.avg_pdf_pct >= 65 ? 'ra-tag-pdf' : 'ra-tag-nopdf'}">${m.avg_pdf_pct}%</span></td>
        <td>${m.avg_stamps}</td>
        <td>${m.avg_unique_books}</td>
        <td>${durTxt}</td>
        <td class="${issCls}">${m.issue_rate}%</td>
      </tr>`;
  }).join('');
}

function selectModelAnalyticsRow(modelId) {
  _maState.selectedModel = modelId;
  _maRenderLeaderboard();
  const models = (_maState.data && _maState.data.models) || [];
  const target = models.find((m) => m.model === modelId);
  const card = document.getElementById('maDrilldownCard');
  const titleEl = document.getElementById('maDrilldownTitle');
  const bodyEl = document.getElementById('maDrilldownBody');
  if (!target || !card || !bodyEl) return;

  card.style.display = 'block';
  if (titleEl) {
    titleEl.textContent = `أحدث أبحاث النموذج: ${target.short_name} (${target.count} بحث · أفضل درجة ${target.best_overall}% · أدنى درجة ${target.worst_overall}%)`;
  }
  const list = target.recent_researches || [];
  bodyEl.innerHTML = list.map((r) => `
    <tr>
      <td>${_maEscape(r.session_title)}${r.consolidated ? ' <span class="ra-tag-pdf">مغلق</span>' : ''}${r.is_amendment ? ' <span class="ra-tag-nopdf">استدراك</span>' : ''}</td>
      <td><span class="ma-score-pill ${_maScoreClass(r.overall)}">${r.overall}%</span></td>
      <td>${r.doc}%</td>
      <td>${r.pdf_pct}%</td>
      <td>${r.stamps} ختم / ${r.unique_books} كتاب</td>
      <td>${r.duration_sec != null ? `${r.duration_sec} ث` : '—'}</td>
      <td>
        <button type="button" class="ma-jump-btn" onclick="jumpToAnalyzedResearch('${_maEscape(r.session_id).replace(/'/g, "\\'")}', ${Number(r.msg_idx) || 0})">فتح البحث</button>
      </td>
    </tr>`).join('');
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function jumpToAnalyzedResearch(sessionId, msgIdx) {
  closeModelsAnalyticsModal();
  if (typeof switchMainTab === 'function') switchMainTab('chat');
  if (typeof selectChatSession === 'function' && sessionId) {
    selectChatSession(sessionId);
    setTimeout(() => {
      const el = document.querySelector(`.chat-message[data-msg-idx="${msgIdx}"]`)
        || document.querySelectorAll('.chat-message')[msgIdx];
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 180);
  }
}

window.openModelsAnalyticsDashboard = openModelsAnalyticsDashboard;
window.closeModelsAnalyticsModal = closeModelsAnalyticsModal;
window.refreshModelsAnalytics = refreshModelsAnalytics;
window.sortModelsAnalyticsTable = sortModelsAnalyticsTable;
window.selectModelAnalyticsRow = selectModelAnalyticsRow;
window.jumpToAnalyzedResearch = jumpToAnalyzedResearch;

// =========================================================================
// متابعة الطلب في الوقت الفعلي (Live Request Tracer — 1.10.967)
// SSE + قيجات ECharts + رسم بياني خطي حي + خريطة المسار + Waterfall
// =========================================================================
const _ltState = {
  activeTraceId: null,
  inlineTraceId: null,
  inlinePillId: null,
  inlineEs: null,
  inlinePoll: null,
  modalEs: null,
  modalPoll: null,
  clockTimer: null,
  localStartMs: 0,
  lastSnap: null,
  savedMsgIdx: null,
  charts: {},
  cacheById: {},
};

function createLiveTraceId() {
  const rnd = Math.random().toString(36).slice(2, 9);
  return `tr-${Date.now()}-${rnd}`;
}

function _ltStageArabic(stage) {
  const map = {
    app: 'التطبيق',
    server: 'خادم المغني',
    openrouter: 'OpenRouter',
    mcp: 'الشاملة MCP',
    finalize: 'بوابة التوثيق',
    done: 'مكتمل',
    error: 'تنبيه/خطأ',
  };
  return map[stage] || stage || '—';
}

function _ltFmtClock(ms) {
  const totalSec = Math.max(0, (Number(ms) || 0) / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = (totalSec % 60).toFixed(1).padStart(4, '0');
  return `${String(mins).padStart(2, '0')}:${secs}`;
}

function _ltLookupModelPricing(modelId) {
  const mid = String(modelId || '').trim();
  if (!mid || !Array.isArray(window.openrouterModelsList)) return null;
  const bare = mid.split('/').pop();
  const rec = window.openrouterModelsList.find((m) => m && (m.id === mid || m.canonical_slug === mid))
    || window.openrouterModelsList.find((m) => m && String(m.id || '').split('/').pop() === bare);
  if (!rec || !rec.pricing) return null;
  const pTok = Number(rec.pricing.prompt_per_token ?? (Number(rec.pricing.prompt_per_1m || 0) / 1e6)) || 0;
  const cTok = Number(rec.pricing.completion_per_token ?? (Number(rec.pricing.completion_per_1m || 0) / 1e6)) || 0;
  if (pTok <= 0 && cTok <= 0) return null;
  return { pTok, cTok };
}

function _ltComputeTraceCost(snap) {
  const tots = (snap && snap.totals) || {};
  const direct = Number(tots.cost_usd || 0);
  if (direct > 0) {
    return { usd: direct, estimated: !!tots.cost_estimated };
  }
  // احتياط للرحلات المحفوظة قبل 1.10.972 أو عند غياب usage.cost: تقدير من تسعيرة OpenRouter بالواجهة
  const evs = Array.isArray(snap && snap.events) ? snap.events : [];
  let sum = 0;
  for (const ev of evs) {
    if (!ev || ev.action !== 'llm_response') continue;
    const evCost = Number(ev.cost_usd || 0);
    if (evCost > 0) {
      sum += evCost;
      continue;
    }
    const rates = _ltLookupModelPricing(ev.model || snap.current_model);
    if (rates) {
      sum += (Number(ev.prompt_tokens) || 0) * rates.pTok + (Number(ev.completion_tokens) || 0) * rates.cTok;
    }
  }
  if (sum <= 0 && ((Number(tots.prompt_tokens) || 0) > 0 || (Number(tots.completion_tokens) || 0) > 0)) {
    const rates = _ltLookupModelPricing(snap && snap.current_model);
    if (rates) {
      sum = (Number(tots.prompt_tokens) || 0) * rates.pTok + (Number(tots.completion_tokens) || 0) * rates.cTok;
    }
  }
  return { usd: sum > 0 ? Number(sum.toFixed(6)) : 0, estimated: sum > 0 };
}

function _ltEscape(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function _ltUpdateInlinePill(snap) {
  if (!_ltState.inlinePillId || !snap) return;
  const el = document.getElementById(_ltState.inlinePillId);
  if (!el) return;
  const stageAr = _ltStageArabic(snap.current_stage);
  const mShort = snap.current_model_short || snap.current_model || '';
  const toolPart = snap.active_tool ? ` · الأداة: ${snap.active_tool}` : '';
  const tots = snap.totals || {};
  const tokPart = tots.total_tokens ? ` · ${tots.total_tokens.toLocaleString()} توكن` : '';
  el.textContent = `الآن في [${stageAr}]${toolPart}${mShort ? ` · النموذج: ${mShort}` : ''}${tokPart}`;
}

function _ltStopInlineStream() {
  if (_ltState.inlineEs) { try { _ltState.inlineEs.close(); } catch (_) {} _ltState.inlineEs = null; }
  if (_ltState.inlinePoll) { clearInterval(_ltState.inlinePoll); _ltState.inlinePoll = null; }
}

function attachLiveTraceInline(traceId, opts = {}) {
  _ltStopInlineStream();
  _ltState.inlineTraceId = traceId;
  _ltState.inlinePillId = opts.pillId || null;
  _ltState.localStartMs = Date.now();
  const initialSnap = {
    trace_id: traceId,
    status: 'running',
    current_stage: 'app',
    current_label: 'خروج الطلب من التطبيق إلى خادم المغني…',
    current_model: opts.model || '',
    current_model_short: (opts.model || '').split('/').pop() || '—',
    progress_pct: 6,
    elapsed_ms: 0,
    totals: {},
    events: [],
  };
  _ltState.cacheById[traceId] = initialSnap;

  const onSnap = (snap) => {
    if (!snap || typeof snap !== 'object') return;
    if (snap.status === 'not_found') return;
    _ltState.cacheById[traceId] = snap;
    _ltUpdateInlinePill(snap);
    if (_ltState.activeTraceId === traceId) {
      _ltRenderSnapshot(snap);
    }
    if (snap.status === 'completed' || snap.status === 'error' || snap.status === 'aborted') {
      _ltStopInlineStream();
    }
  };

  if (typeof EventSource !== 'undefined') {
    try {
      const es = new EventSource(`/api/chat/trace/${encodeURIComponent(traceId)}/stream`);
      _ltState.inlineEs = es;
      es.onmessage = (ev) => {
        try { onSnap(JSON.parse(ev.data)); } catch (_) {}
      };
      es.onerror = () => {
        if (_ltState.inlineEs === es) {
          try { es.close(); } catch (_) {}
          _ltState.inlineEs = null;
          _ltStartInlinePolling(traceId, onSnap);
        }
      };
      return;
    } catch (_) {}
  }
  _ltStartInlinePolling(traceId, onSnap);
}

function _ltStartInlinePolling(traceId, onSnap) {
  if (_ltState.inlinePoll) clearInterval(_ltState.inlinePoll);
  _ltState.inlinePoll = setInterval(async () => {
    try {
      const r = await fetch(`/api/chat/trace/${encodeURIComponent(traceId)}`);
      if (!r.ok) return;
      const d = await r.json();
      onSnap(d);
    } catch (_) {}
  }, 600);
}

function detachLiveTraceInline(traceId, finalSnap) {
  if (finalSnap && typeof finalSnap === 'object') {
    _ltState.cacheById[traceId] = finalSnap;
    if (_ltState.activeTraceId === traceId) {
      _ltRenderSnapshot(finalSnap);
    }
  }
  if (_ltState.inlineTraceId === traceId) {
    _ltStopInlineStream();
    _ltState.inlineTraceId = null;
    _ltState.inlinePillId = null;
  }
}

function _ltDisposeCharts() {
  Object.values(_ltState.charts).forEach((ch) => {
    try { if (ch && !ch.isDisposed()) ch.dispose(); } catch (_) {}
  });
  _ltState.charts = {};
}

function _ltGetOrInitChart(domId) {
  const el = document.getElementById(domId);
  if (!el || !window.echarts) return null;
  let inst = _ltState.charts[domId];
  if (inst && !inst.isDisposed()) return inst;
  const old = window.echarts.getInstanceByDom(el);
  if (old) { try { old.dispose(); } catch (_) {} }
  inst = window.echarts.init(el);
  _ltState.charts[domId] = inst;
  return inst;
}

function _ltStopModalStream() {
  if (_ltState.modalEs) { try { _ltState.modalEs.close(); } catch (_) {} _ltState.modalEs = null; }
  if (_ltState.modalPoll) { clearInterval(_ltState.modalPoll); _ltState.modalPoll = null; }
  if (_ltState.clockTimer) { clearInterval(_ltState.clockTimer); _ltState.clockTimer = null; }
}

function openLiveTraceModal(traceId, savedSnap = null, msgIdx = null) {
  const modal = document.getElementById('liveTraceModal');
  if (!modal) return;
  _ltStopModalStream();
  _ltDisposeCharts();
  modal.style.display = 'flex';
  _ltState.activeTraceId = traceId || (savedSnap && savedSnap.trace_id) || null;
  _ltState.savedMsgIdx = (typeof msgIdx === 'number') ? msgIdx : null;
  _ltState.lastSnap = null;

  const snapToUse = savedSnap || (traceId ? _ltState.cacheById[traceId] : null);
  if (snapToUse) {
    _ltRenderSnapshot(snapToUse);
  }

  // إذا كانت لقطة محفوظة ومنتهية لا نفتح بثًا
  if (savedSnap && savedSnap.status && savedSnap.status !== 'running' && savedSnap.status !== 'pending') {
    return;
  }

  // عدّاد حي ناعم كل 200ms أثناء التشغيل
  _ltState.clockTimer = setInterval(() => {
    const s = _ltState.lastSnap;
    const pill = document.getElementById('ltTimerPill');
    if (!pill) return;
    if (s && s.status === 'running') {
      const baseMs = Number(s.elapsed_ms) || 0;
      const delta = Date.now() - (_ltState.lastSnapAtMs || Date.now());
      pill.textContent = _ltFmtClock(baseMs + Math.max(0, delta));
    }
  }, 200);

  if (traceId) {
    // عند فتح نافذة المتابعة أثناء طلب حي نضمن وصول أحدث لقطة فورًا
    fetch(`/api/chat/trace/${encodeURIComponent(traceId)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && d.status && d.status !== 'not_found' && _ltState.activeTraceId === traceId) {
          _ltState.cacheById[traceId] = d;
          _ltRenderSnapshot(d);
        }
      }).catch(() => {});
  }

  if (traceId && traceId !== _ltState.inlineTraceId) {
    // فتح اتصال SSE مستقل لهذه النافذة
    const onSnap = (snap) => {
      if (!snap || typeof snap !== 'object') return;
      _ltState.cacheById[traceId] = snap;
      _ltRenderSnapshot(snap);
      if (snap.status === 'completed' || snap.status === 'error' || snap.status === 'aborted' || snap.status === 'not_found') {
        _ltStopModalStream();
      }
    };
    if (typeof EventSource !== 'undefined') {
      try {
        const es = new EventSource(`/api/chat/trace/${encodeURIComponent(traceId)}/stream`);
        _ltState.modalEs = es;
        es.onmessage = (ev) => { try { onSnap(JSON.parse(ev.data)); } catch (_) {} };
        es.onerror = () => {
          if (_ltState.modalEs === es) {
            try { es.close(); } catch (_) {}
            _ltState.modalEs = null;
            _ltState.modalPoll = setInterval(async () => {
              try {
                const r = await fetch(`/api/chat/trace/${encodeURIComponent(traceId)}`);
                if (r.ok) onSnap(await r.json());
              } catch (_) {}
            }, 600);
          }
        };
      } catch (_) {}
    }
  }
}

function openSavedMessageTrace(msgIdx) {
  const session = (typeof getActiveChatSession === 'function')
    ? getActiveChatSession()
    : (Array.isArray(chatSessions) ? chatSessions.find((s) => s.id === activeSessionId) : null);
  const msg = session && Array.isArray(session.messages) ? session.messages[msgIdx] : null;
  if (!msg || !msg.request_trace) {
    if (typeof showToast === 'function') showToast('لا توجد بيانات رحلة طلب محفوظة لهذه الرسالة.');
    return;
  }
  openLiveTraceModal(msg.request_trace.trace_id || null, msg.request_trace, msgIdx);
}

function closeLiveTraceModal() {
  const modal = document.getElementById('liveTraceModal');
  if (modal) modal.style.display = 'none';
  _ltState.activeTraceId = null;
  _ltStopModalStream();
  _ltDisposeCharts();
}

function _ltRenderSnapshot(snap) {
  if (!snap || typeof snap !== 'object') return;
  _ltState.lastSnap = snap;
  _ltState.lastSnapAtMs = Date.now();

  const status = snap.status || 'running';
  const dot = document.getElementById('ltLiveDot');
  const badge = document.getElementById('ltStatusBadge');
  const meta = document.getElementById('ltMetaLine');
  const timer = document.getElementById('ltTimerPill');
  const curModelEl = document.getElementById('ltCurrentModel');
  const curStepEl = document.getElementById('ltCurrentStep');
  const callsEl = document.getElementById('ltCallsCounter');
  const toksEl = document.getElementById('ltTokensCounter');
  const costEl = document.getElementById('ltCostCounter');

  if (dot) {
    dot.classList.remove('is-done', 'is-err');
    if (status === 'completed') dot.classList.add('is-done');
    else if (status === 'error' || status === 'aborted') dot.classList.add('is-err');
  }
  if (badge) {
    badge.textContent = status === 'completed' ? 'مكتمل ✓'
      : (status === 'error' ? 'توقّف بخطأ' : (status === 'aborted' ? 'موقوف' : 'حيّ الآن ●'));
  }
  if (timer) timer.textContent = _ltFmtClock(snap.elapsed_ms || 0);
  if (meta) {
    const q = snap.question ? `السؤال: «${snap.question}» · ` : '';
    const modelsCnt = (snap.models_used || []).length;
    meta.textContent = `${q}المسار: ${snap.mode || 'chat'}${modelsCnt > 1 ? ` · شارك ${modelsCnt} نماذج` : ''}`;
  }
  if (curModelEl) {
    const mName = snap.current_model_short || snap.current_model || '—';
    const vend = snap.current_vendor ? ` (${snap.current_vendor})` : '';
    const usedArr = Array.isArray(snap.models_used) ? snap.models_used : [];
    const others = usedArr
      .map((m) => String(m || '').split('/').pop())
      .filter((n) => n && n !== mName);
    const uniqOthers = [...new Set(others)];
    curModelEl.textContent = uniqOthers.length
      ? `${mName}${vend} · +${uniqOthers.length} آخر (${uniqOthers.slice(0, 2).join('، ')})`
      : `${mName}${vend}`;
  }
  if (curStepEl) {
    curStepEl.textContent = snap.current_label || _ltStageArabic(snap.current_stage);
  }
  const tots = snap.totals || {};
  if (callsEl) {
    const cacheTxt = tots.mcp_cached ? ` (${tots.mcp_cached} كاش)` : '';
    callsEl.textContent = `${tots.llm_calls || 0} OpenRouter · ${tots.mcp_calls || 0} MCP${cacheTxt}`;
  }
  if (toksEl) {
    const totTok = Number(tots.total_tokens) || 0;
    const pt = Number(tots.prompt_tokens) || 0;
    const ct = Number(tots.completion_tokens) || 0;
    toksEl.textContent = totTok ? `${totTok.toLocaleString()} (${pt.toLocaleString()}↑ / ${ct.toLocaleString()}↓)` : 'بانتظار رد OpenRouter…';
  }
  if (costEl) {
    const cInfo = _ltComputeTraceCost(snap);
    if (cInfo.usd > 0) {
      const usdTxt = cInfo.usd >= 0.01 ? `$${cInfo.usd.toFixed(4)}` : (cInfo.usd >= 0.0001 ? `$${cInfo.usd.toFixed(4)}` : '< $0.0001');
      const sarVal = cInfo.usd * 3.75;
      const sarTxt = sarVal >= 0.01 ? `${sarVal.toFixed(2)} ر.س` : `${sarVal.toFixed(4)} ر.س`;
      const estTag = cInfo.estimated ? ' <span class="lt-cost-sub">(تقديري)</span>' : '';
      costEl.innerHTML = `${usdTxt} · ${sarTxt}${estTag}`;
      costEl.title = cInfo.estimated
        ? 'كلفة تقديرية محسوبة من تسعيرة النموذج في OpenRouter وعدد التوكنات المرصودة'
        : 'الكلفة الفعلية المرصودة من OpenRouter لهذه الرحلة';
    } else if ((Number(tots.total_tokens) || 0) > 0) {
      costEl.textContent = '$0.0000 · 0.00 ر.س';
      costEl.title = 'لم تتوفر تسعيرة لهذا النموذج أو النموذج مجاني/محلي';
    } else {
      costEl.textContent = 'بانتظار رد OpenRouter…';
      costEl.title = '';
    }
  }

  // تحديث خريطة المحطات الـ 5
  const events = Array.isArray(snap.events) ? snap.events : [];
  const visited = new Set(events.map((e) => e.stage));
  visited.add('app');
  if (status === 'completed') { visited.add('server'); visited.add('finalize'); }

  const activeStage = (status === 'completed') ? 'finalize' : (snap.current_stage || 'server');
  document.querySelectorAll('#ltPipeline .lt-node').forEach((node) => {
    const st = node.getAttribute('data-stage');
    node.classList.toggle('is-visited', visited.has(st));
    node.classList.toggle('is-active', status === 'running' && st === activeStage);
    node.classList.toggle('is-err', status === 'error' && st === activeStage);
  });
  document.querySelectorAll('#ltPipeline .lt-arrow').forEach((arr) => {
    const k = arr.getAttribute('data-arrow') || '';
    arr.classList.toggle('is-hot', status === 'running' && k.includes(activeStage));
  });

  const orSec = ((tots.openrouter_live_ms ?? tots.openrouter_ms ?? 0) / 1000).toFixed(1);
  const mcpSec = ((tots.mcp_live_ms ?? tots.mcp_ms ?? 0) / 1000).toFixed(1);
  const finSec = ((tots.finalize_live_ms ?? tots.finalize_ms ?? 0) / 1000).toFixed(1);
  const elOrSub = document.getElementById('ltNodeOrSub');
  const elMcpSub = document.getElementById('ltNodeMcpSub');
  const elFinSub = document.getElementById('ltNodeFinSub');
  const elSrvSub = document.getElementById('ltNodeServerSub');
  if (elOrSub) elOrSub.textContent = `${orSec} ث (${tots.llm_calls || 0})`;
  if (elMcpSub) elMcpSub.textContent = `${mcpSec} ث (${tots.mcp_calls || 0})`;
  if (elFinSub) elFinSub.textContent = `${finSec} ث`;
  if (elSrvSub) elSrvSub.textContent = `${((tots.server_ms || 0) / 1000).toFixed(1)} ث`;

  // رسم القيجات والخط الزمني وأعمدة التكلفة والتوكنات لكل نموذج
  _ltRenderGauges(snap, tots);
  _ltRenderLineChart(events);
  _ltRenderModelsBarChart(snap, events);
  _ltRenderEventsTable(events);
}

function _ltRenderGauges(snap, tots) {
  const dark = (typeof _maIsDark === 'function') ? _maIsDark() : false;
  const txtCol = dark ? '#e5e0d5' : '#2f2922';
  const trackCol = dark ? 'rgba(255,255,255,0.12)' : 'rgba(120,100,70,0.16)';

  const totalLiveMs = Math.max(1, Number(snap.elapsed_ms) || 1);
  const orLiveMs = Number(tots.openrouter_live_ms ?? tots.openrouter_ms ?? 0);
  const mcpLiveMs = Number(tots.mcp_live_ms ?? tots.mcp_ms ?? 0);
  const orPct = Math.min(100, Math.round((orLiveMs / totalLiveMs) * 100));
  const mcpPct = Math.min(100, Math.round((mcpLiveMs / totalLiveMs) * 100));
  const prog = Math.min(100, Math.max(0, Number(snap.progress_pct) || 0));

  const mkGauge = (domId, val, color, subId, subText) => {
    const ch = _ltGetOrInitChart(domId);
    if (ch) {
      ch.setOption({
        backgroundColor: 'transparent',
        series: [{
          type: 'gauge',
          startAngle: 205,
          endAngle: -25,
          min: 0, max: 100,
          radius: '92%',
          progress: { show: true, width: 12, roundCap: true, itemStyle: { color } },
          pointer: { show: false },
          axisLine: { roundCap: true, lineStyle: { width: 12, color: [[1, trackCol]] } },
          axisTick: { show: false },
          splitLine: { show: false },
          axisLabel: { show: false },
          detail: {
            valueAnimation: true,
            offsetCenter: [0, '8%'],
            fontSize: 24,
            fontWeight: 800,
            color: txtCol,
            formatter: '{value}%',
          },
          data: [{ value: val }],
        }],
      });
    }
    const sub = document.getElementById(subId);
    if (sub) sub.textContent = subText;
  };

  mkGauge('ltGaugeProgress', prog, snap.status === 'error' ? '#dc2626' : '#16a34a',
    'ltGaugeProgressSub', `${_ltStageArabic(snap.current_stage)} · جولة ${snap.active_round || 1}`);
  mkGauge('ltGaugeOrShare', orPct, '#2563eb',
    'ltGaugeOrShareSub', `${(orLiveMs / 1000).toFixed(1)} ث عبر ${tots.llm_calls || 0} نداء`);
  mkGauge('ltGaugeMcpShare', mcpPct, '#b8963c',
    'ltGaugeMcpShareSub', `${(mcpLiveMs / 1000).toFixed(1)} ث عبر ${tots.mcp_calls || 0} أداة`);
}

function _ltRenderLineChart(events) {
  const ch = _ltGetOrInitChart('ltChartLine');
  if (!ch) return;
  const dark = (typeof _maIsDark === 'function') ? _maIsDark() : false;
  const txtCol = dark ? '#e5e0d5' : '#2f2922';
  const gridCol = dark ? 'rgba(255,255,255,0.10)' : 'rgba(120,100,70,0.16)';

  const xLabels = [];
  const orLatSeries = [];
  const mcpLatSeries = [];
  const cumTokSeries = [];
  let runningTok = 0;

  events.forEach((ev, idx) => {
    const tLabel = `${((Number(ev.ts_ms) || 0) / 1000).toFixed(1)}ث`;
    const shortTag = ev.tool ? ev.tool : (ev.action === 'llm_response' ? `OR#${ev.round || idx}` : _ltStageArabic(ev.stage));
    xLabels.push(`${tLabel}\n${shortTag}`);
    const latSec = Number(((Number(ev.latency_ms) || 0) / 1000).toFixed(2));
    if (ev.stage === 'openrouter' && ev.action === 'llm_response') {
      orLatSeries.push(latSec);
      mcpLatSeries.push(null);
    } else if (ev.stage === 'mcp' && ev.action === 'mcp_done') {
      orLatSeries.push(null);
      mcpLatSeries.push(latSec);
    } else {
      orLatSeries.push(ev.stage === 'finalize' && ev.action === 'finalize_done' ? latSec : 0);
      mcpLatSeries.push(null);
    }
    if (typeof ev.cum_tokens === 'number' && ev.cum_tokens > runningTok) {
      runningTok = ev.cum_tokens;
    }
    cumTokSeries.push(runningTok);
  });

  ch.setOption({
    backgroundColor: 'transparent',
    animationDuration: 220,
    tooltip: { trigger: 'axis' },
    legend: { top: 0, textStyle: { color: txtCol, fontFamily: 'inherit', fontSize: 11.5 } },
    grid: { left: 18, right: 24, top: 34, bottom: 44, containLabel: true },
    xAxis: {
      type: 'category',
      data: xLabels.length ? xLabels : ['0.0ث'],
      axisLabel: { color: txtCol, fontSize: 10, interval: 'auto' },
    },
    yAxis: [
      {
        type: 'value',
        name: 'زمن الخطوة (ث)',
        nameTextStyle: { color: txtCol, fontSize: 11 },
        axisLabel: { color: txtCol },
        splitLine: { lineStyle: { color: gridCol } },
      },
      {
        type: 'value',
        name: 'التوكنات التراكمية',
        nameTextStyle: { color: txtCol, fontSize: 11 },
        axisLabel: { color: txtCol },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: 'زمن OpenRouter / التوثيق (ث)',
        type: 'line',
        smooth: true,
        connectNulls: true,
        symbolSize: 8,
        data: orLatSeries.length ? orLatSeries : [0],
        lineStyle: { color: '#2563eb', width: 2.5 },
        itemStyle: { color: '#2563eb' },
        areaStyle: { color: 'rgba(37, 99, 235, 0.14)' },
      },
      {
        name: 'زمن الشاملة MCP (ث)',
        type: 'line',
        smooth: true,
        connectNulls: true,
        symbolSize: 8,
        data: mcpLatSeries.length ? mcpLatSeries : [0],
        lineStyle: { color: '#16a34a', width: 2.5 },
        itemStyle: { color: '#16a34a' },
        areaStyle: { color: 'rgba(22, 163, 74, 0.13)' },
      },
      {
        name: 'التوكنات التراكمية',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbolSize: 6,
        data: cumTokSeries.length ? cumTokSeries : [0],
        lineStyle: { color: '#b8963c', width: 2, type: 'dashed' },
        itemStyle: { color: '#b8963c' },
      },
    ],
  });
}

const _LT_MODEL_COLORS = [
  '#2563eb', // أزرق
  '#0d9488', // فيروزي
  '#d97706', // كهرماني
  '#7c3aed', // بنفسجي
  '#e11d48', // قرمزي
  '#16a34a', // أخضر
  '#ea580c', // برتقالي
  '#0891b2', // سماوي
  '#c026d3', // أرجواني
  '#4f46e5', // نيلي
];

function _ltHexToRgba(hex, alpha) {
  const h = String(hex || '#2563eb').replace('#', '');
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h;
  const n = parseInt(full, 16);
  if (!Number.isFinite(n)) return `rgba(37, 99, 235, ${alpha})`;
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function _ltShortModelLabel(modelId) {
  const raw = String(modelId || '').trim();
  if (!raw) return 'نموذج غير محدد';
  if (typeof cleanModelDisplayName === 'function') {
    const c = cleanModelDisplayName(raw);
    if (c) return c;
  }
  return raw.split('/').pop() || raw;
}

function _ltFmtCompactTok(n) {
  const v = Number(n) || 0;
  if (v >= 1000000) return `${(v / 1000000).toFixed(2)}M`;
  if (v >= 1000) return `${(v / 1000).toFixed(1)}K`;
  return String(Math.round(v));
}

function _ltFmtUsdShort(v) {
  const n = Number(v) || 0;
  if (n <= 0) return '$0';
  if (n >= 0.1) return `$${n.toFixed(3)}`;
  if (n >= 0.0001) return `$${n.toFixed(4)}`;
  return '<$0.0001';
}

function _ltAggregateModelMetrics(snap, events) {
  const byModel = new Map();
  const ensureEntry = (modelId, shortFallback) => {
    const key = String(modelId || shortFallback || 'unknown').trim() || 'unknown';
    if (!byModel.has(key)) {
      byModel.set(key, {
        id: key,
        name: _ltShortModelLabel(modelId || shortFallback || key),
        calls: 0,
        prompt_tokens: 0,
        completion_tokens: 0,
        total_tokens: 0,
        cost_usd: 0,
      });
    }
    return byModel.get(key);
  };

  const evs = Array.isArray(events) ? events : [];
  for (const ev of evs) {
    if (!ev) continue;
    const isLlm = ev.action === 'llm_response' || ev.stage === 'openrouter';
    const pt = Number(ev.prompt_tokens) || 0;
    const ct = Number(ev.completion_tokens) || 0;
    const tt = Number(ev.total_tokens) || (pt + ct);
    const directCost = Number(ev.cost_usd) || 0;
    if (!isLlm && tt <= 0 && directCost <= 0) continue;
    if (ev.action !== 'llm_response' && tt <= 0 && directCost <= 0) continue;

    const mid = ev.model || ev.model_short || (snap && (snap.current_model || snap.current_model_short)) || 'unknown';
    const rec = ensureEntry(mid, ev.model_short);
    rec.calls += 1;
    rec.prompt_tokens += pt;
    rec.completion_tokens += ct;
    rec.total_tokens += tt;

    if (directCost > 0) {
      rec.cost_usd += directCost;
    } else if (pt > 0 || ct > 0) {
      const rates = _ltLookupModelPricing(mid);
      if (rates) {
        rec.cost_usd += pt * rates.pTok + ct * rates.cTok;
      }
    }
  }

  // احتياط للرحلات التي لم تُسجّل تفاصيل الحدث الفردي لكنها تحمل إجماليات في snap.totals
  const tots = (snap && snap.totals) || {};
  if (byModel.size === 0 && ((Number(tots.total_tokens) || 0) > 0 || (Number(tots.cost_usd) || 0) > 0 || (snap && snap.current_model))) {
    const mid = (snap && (snap.current_model || snap.current_model_short)) || 'النموذج النشط';
    const rec = ensureEntry(mid, snap && snap.current_model_short);
    rec.calls = Number(tots.llm_calls) || 1;
    rec.prompt_tokens = Number(tots.prompt_tokens) || 0;
    rec.completion_tokens = Number(tots.completion_tokens) || 0;
    rec.total_tokens = Number(tots.total_tokens) || (rec.prompt_tokens + rec.completion_tokens);
    rec.cost_usd = _ltComputeTraceCost(snap).usd;
  }

  // إظهار النماذج المشاركة المعلنة في models_used حتى قبل عودة ردّها الأول أثناء البث الحي
  const usedArr = Array.isArray(snap && snap.models_used) ? snap.models_used : [];
  for (const m of usedArr) {
    if (m) ensureEntry(m, null);
  }

  return Array.from(byModel.values())
    .map((r) => ({ ...r, cost_usd: Number((r.cost_usd || 0).toFixed(6)) }))
    .sort((a, b) => (b.cost_usd - a.cost_usd) || (b.total_tokens - a.total_tokens));
}

function _ltRenderModelsBarChart(snap, events) {
  const ch = _ltGetOrInitChart('ltChartModelsBar');
  const legendEl = document.getElementById('ltModelsColorLegend');
  if (!ch) return;

  const dark = (typeof _maIsDark === 'function') ? _maIsDark() : false;
  const txtCol = dark ? '#e5e0d5' : '#2f2922';
  const gridCol = dark ? 'rgba(255,255,255,0.10)' : 'rgba(120,100,70,0.16)';

  const rows = _ltAggregateModelMetrics(snap, events);
  if (legendEl) {
    if (!rows.length) {
      legendEl.innerHTML = '<span class="lt-model-chip"><span class="lt-model-chip-sub">بانتظار رصد استدعاءات النماذج…</span></span>';
    } else {
      legendEl.innerHTML = rows.map((r, i) => {
        const col = _LT_MODEL_COLORS[i % _LT_MODEL_COLORS.length];
        const sar = (r.cost_usd * 3.75).toFixed(r.cost_usd * 3.75 >= 0.01 ? 2 : 4);
        return `<span class="lt-model-chip" title="${_ltEscape(r.id)}">
          <span class="lt-model-dot" style="background:${col};"></span>
          <span>${_ltEscape(r.name)}</span>
          <span class="lt-model-chip-sub">· ${_ltFmtCompactTok(r.total_tokens)} توكن · ${_ltFmtUsdShort(r.cost_usd)} (${sar} ر.س)${r.calls > 1 ? ` · ${r.calls} نداء` : ''}</span>
        </span>`;
      }).join('');
    }
  }

  const names = rows.length ? rows.map((r) => r.name) : ['بانتظار النموذج…'];
  const tokenData = rows.length
    ? rows.map((r, i) => {
        const col = _LT_MODEL_COLORS[i % _LT_MODEL_COLORS.length];
        return {
          value: r.total_tokens,
          itemStyle: { color: col, borderRadius: [6, 6, 0, 0] },
        };
      })
    : [{ value: 0, itemStyle: { color: _LT_MODEL_COLORS[0], borderRadius: [6, 6, 0, 0] } }];

  const costData = rows.length
    ? rows.map((r, i) => {
        const col = _LT_MODEL_COLORS[i % _LT_MODEL_COLORS.length];
        return {
          value: Number(r.cost_usd.toFixed(6)),
          itemStyle: {
            color: _ltHexToRgba(col, dark ? 0.45 : 0.32),
            borderColor: col,
            borderWidth: 2,
            borderRadius: [6, 6, 0, 0],
            decal: {
              symbol: 'rect',
              dashArrayX: [1, 0],
              dashArrayY: [3, 4],
              rotation: Math.PI / 4,
              color: col,
            },
          },
        };
      })
    : [{ value: 0, itemStyle: { color: _ltHexToRgba(_LT_MODEL_COLORS[0], 0.35), borderColor: _LT_MODEL_COLORS[0], borderWidth: 2, borderRadius: [6, 6, 0, 0] } }];

  ch.setOption({
    backgroundColor: 'transparent',
    animationDuration: 260,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const idx = params && params[0] ? params[0].dataIndex : 0;
        const r = rows[idx];
        if (!r) return 'بانتظار بيانات النماذج…';
        const col = _LT_MODEL_COLORS[idx % _LT_MODEL_COLORS.length];
        const sar = (r.cost_usd * 3.75).toFixed(r.cost_usd * 3.75 >= 0.01 ? 2 : 4);
        return `
          <div style="direction:rtl;text-align:right;line-height:1.7;min-width:200px;">
            <div style="display:flex;align-items:center;gap:6px;font-weight:800;margin-bottom:4px;">
              <span style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${col};"></span>
              <span>${_ltEscape(r.name)}</span>
            </div>
            <div style="font-size:11px;opacity:0.72;direction:ltr;text-align:right;margin-bottom:4px;">${_ltEscape(r.id)}</div>
            <div>🔹 التوكنات: <strong>${r.total_tokens.toLocaleString()}</strong> <span style="font-size:11px;opacity:0.8;">(${r.prompt_tokens.toLocaleString()}↑ / ${r.completion_tokens.toLocaleString()}↓)</span></div>
            <div>💲 التكلفة: <strong>$${r.cost_usd.toFixed(4)}</strong> <span style="font-size:11px;opacity:0.8;">(${sar} ر.س)</span></div>
            <div>📡 عدد النداءات: <strong>${r.calls}</strong></div>
          </div>`;
      },
    },
    legend: {
      top: 0,
      textStyle: { color: txtCol, fontFamily: 'inherit', fontSize: 11.5 },
      data: ['التوكنات (عمود مصمت)', 'التكلفة $ (عمود مخطّط)'],
    },
    grid: { left: 22, right: 26, top: 40, bottom: 38, containLabel: true },
    xAxis: {
      type: 'category',
      data: names,
      axisLabel: {
        color: txtCol,
        fontSize: 11.5,
        fontWeight: 700,
        interval: 0,
        formatter: (v) => (String(v).length > 22 ? `${String(v).slice(0, 21)}…` : v),
      },
    },
    yAxis: [
      {
        type: 'value',
        name: 'التوكنات',
        nameTextStyle: { color: txtCol, fontSize: 11 },
        axisLabel: { color: txtCol, formatter: (v) => _ltFmtCompactTok(v) },
        splitLine: { lineStyle: { color: gridCol } },
      },
      {
        type: 'value',
        name: 'التكلفة ($)',
        nameTextStyle: { color: txtCol, fontSize: 11 },
        axisLabel: { color: txtCol, formatter: (v) => _ltFmtUsdShort(v) },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: 'التوكنات (عمود مصمت)',
        type: 'bar',
        yAxisIndex: 0,
        barMaxWidth: 38,
        barGap: '22%',
        data: tokenData,
        label: {
          show: true,
          position: 'top',
          color: txtCol,
          fontSize: 10.5,
          fontWeight: 700,
          formatter: (p) => (p.value > 0 ? _ltFmtCompactTok(p.value) : ''),
        },
      },
      {
        name: 'التكلفة $ (عمود مخطّط)',
        type: 'bar',
        yAxisIndex: 1,
        barMaxWidth: 38,
        data: costData,
        label: {
          show: true,
          position: 'top',
          color: txtCol,
          fontSize: 10.5,
          fontWeight: 700,
          formatter: (p) => (p.value > 0 ? _ltFmtUsdShort(p.value) : ''),
        },
      },
    ],
  }, true);
}

function _ltRenderEventsTable(events) {
  const tbody = document.getElementById('ltEventsBody');
  const cntEl = document.getElementById('ltEventsCount');
  if (cntEl) cntEl.textContent = `${events.length} حدث`;
  if (!tbody) return;
  const maxLat = Math.max(200, ...events.map((e) => Number(e.latency_ms) || 0));
  tbody.innerHTML = events.map((ev) => {
    const latMs = Number(ev.latency_ms) || 0;
    const barW = latMs > 0 ? Math.max(6, Math.round((latMs / maxLat) * 80)) : 0;
    const barCol = ev.stage === 'openrouter' ? '#2563eb'
      : (ev.stage === 'mcp' ? '#16a34a' : (ev.stage === 'finalize' ? '#7c3aed' : '#b8963c'));
    const latTxt = latMs > 0 ? `${(latMs / 1000).toFixed(2)} ث` : '—';
    const tokTxt = ev.total_tokens ? `${Number(ev.total_tokens).toLocaleString()}` : '—';
    const actorTxt = ev.tool ? `🔧 ${ev.tool}${ev.cached ? ' [CACHE]' : ''}` : (ev.model_short || '—');
    const detTxt = ev.detail ? `<div style="font-size:11px;opacity:0.75;margin-top:2px;">${_ltEscape(ev.detail)}</div>` : '';
    return `
      <tr>
        <td style="font-family:monospace;white-space:nowrap;">${_ltFmtClock(ev.ts_ms || 0)}</td>
        <td><span class="lt-stage-badge lt-stage-${_ltEscape(ev.stage || 'server')}">${_ltEscape(_ltStageArabic(ev.stage))}</span></td>
        <td>${_ltEscape(ev.label || '')}${detTxt}</td>
        <td style="direction:ltr;text-align:right;font-size:11.5px;">${_ltEscape(actorTxt)}</td>
        <td style="white-space:nowrap;">
          <div class="lt-wf-bar-wrap">
            ${barW ? `<span class="lt-wf-bar" style="width:${barW}px;background:${barCol};"></span>` : ''}
            <span>${latTxt}</span>
          </div>
        </td>
        <td style="font-variant-numeric:tabular-nums;">${tokTxt}</td>
      </tr>`;
  }).join('');
}

window.createLiveTraceId = createLiveTraceId;
window.attachLiveTraceInline = attachLiveTraceInline;
window.detachLiveTraceInline = detachLiveTraceInline;
window.openLiveTraceModal = openLiveTraceModal;
window.openSavedMessageTrace = openSavedMessageTrace;
window.closeLiveTraceModal = closeLiveTraceModal;

// ===== محرك الموشن جرافيك التعليمي داخل المحادثة (v1.16.19: 10 أنماط موشن + طولي/عرضي + مجلد أصوات + تقطيع وتوليد الصور) =====
const _MG_FALLBACK_STYLES = [
  { id: 'flat_kinetic_mix', name_ar: 'مزيج مسطح + حركي (موصى به)', name_en: 'Flat 2D + Kinetic Mix', icon: '🎯', summary_ar: 'الجمع المتوازن بين الفيكتور المسطح والخطوط الحركية — الأكثر ملاءمةً للشروحات الحديثة.', default_asset_mode: 'vector_svg' },
  { id: 'flat_2d', name_ar: 'فلات ثنائي الأبعاد (Flat 2D)', name_en: 'Flat Design / 2D', icon: '🎨', summary_ar: 'أشكال هندسية نظيفة وألوان متناغمة بلا تعقيد مع حركة سلسة ومريحة للعين.', default_asset_mode: 'vector_svg' },
  { id: 'minimal', name_ar: 'مينيمال بسيط (Minimal)', name_en: 'Minimal Motion Graphics', icon: '◻️', summary_ar: 'مساحات بيضاء واسعة وخطوط رفيعة وتركيز بصري حاد على فكرة واحدة في كل مشهد.', default_asset_mode: 'icons_cards' },
  { id: 'kinetic_typography', name_ar: 'تايبوجرافي متحرك (Kinetic)', name_en: 'Kinetic Typography', icon: '🔤', summary_ar: 'النص العربي نفسه هو البطل: كلمات كبيرة متزامنة مع الإيقاع والصوت.', default_asset_mode: 'vector_svg' },
  { id: 'animated_infographics', name_ar: 'إنفوجرافيك متحرك (Infographics)', name_en: 'Animated Infographics', icon: '📊', summary_ar: 'أرقام وبيانات وجداول وخطوط زمنية وخرائط تتحول إلى قصة بصرية تفاعلية.', default_asset_mode: 'icons_cards' },
  { id: 'character_based', name_ar: 'شخصيات متحركة (Character-Based)', name_en: 'Character-Based Animation', icon: '🧑', summary_ar: 'شخصيات توضيحية مقصوصة بخلفية شفافة تشرح القصة وتقرّب المعنى للمشاهد.', default_asset_mode: 'ai_cutout' },
  { id: 'motion_3d', name_ar: 'موشن ثلاثي الأبعاد (3D Motion)', name_en: '3D Motion Graphics', icon: '🧊', summary_ar: 'مجسمات وإضاءة سينمائية بعمق بصري ومشاهد ثلاثية الأبعاد مولّدة بالذكاء الاصطناعي.', default_asset_mode: 'ai_realistic' },
  { id: 'collage_cutout', name_ar: 'كولاج وقصاصات (Collage & Cutout)', name_en: 'Collage & Cutout', icon: '✂️', summary_ar: 'صور وعناصر تُقصّ تلقائيًا كقصاصات ورقية بحواف بيضاء وطابع فني إبداعي.', default_asset_mode: 'ai_cutout' },
  { id: 'whiteboard', name_ar: 'سبورة بيضاء (Whiteboard)', name_en: 'Whiteboard Animation', icon: '✏️', summary_ar: 'أسلوب الرسم التخطيطي بالقلم على سبورة تعليمية للشروحات الأكاديمية والشرعية.', default_asset_mode: 'vector_svg' },
  { id: 'ui_saas', name_ar: 'واجهات وتطبيقات (UI / SaaS)', name_en: 'UI / SaaS Animation', icon: '💻', summary_ar: 'بطاقات نوافذ ونقرات ومؤشرات تفاعلية لشرح الأنظمة والخطوات التطبيقية.', default_asset_mode: 'icons_cards' },
  { id: 'cinematic_video_bg', name_ar: 'خلفيات فيديو متحركة تحت الشرح (AI Video BG)', name_en: 'Cinematic AI Video Backgrounds', icon: '🎥', summary_ar: 'مقاطع فيديو سينمائية مولّدة بالذكاء الاصطناعي تطابق سياق الشرح تحت النصوص العربية (مع تصوير جميع الكائنات الحية من الخلف حتمًا).', default_asset_mode: 'ai_video_bg' },
];
const _MG_FALLBACK_ASSET_MODES = [
  { id: 'auto', name_ar: 'تلقائي حسب نوع الموشن', icon: '✨', desc_ar: 'يختار تلقائيًا الأنسب للنمط (فيكتور أو أيقونات أو قصاصات مقصوصة أو صور حقيقية أو خلفيات فيديو AI).' },
  { id: 'vector_svg', name_ar: 'فيكتور ورسوم متجهة (SVG)', icon: '📐', desc_ar: 'رسوم متجهة حادة وخرائط ومخططات نظيفة وسريعة بلا صور نقطية.' },
  { id: 'icons_cards', name_ar: 'أيقونات وبطاقات نظيفة', icon: '🧩', desc_ar: 'أيقونات SVG وبطاقات إنفوجرافيك وواجهات UI متناسقة وسريعة.' },
  { id: 'ai_cutout', name_ar: 'توليد وتقطيع صور شفافة (Cutout PNG)', icon: '✂️', desc_ar: 'توليد العناصر والشخصيات بنموذج الصور ثم تفريغ خلفيتها وتقطيعها تلقائيًا كقصاصات.' },
  { id: 'ai_realistic', name_ar: 'صور حقيقية ومشاهد AI', icon: '🖼️', desc_ar: 'توليد خلفيات ومشاهد واقعية أو ثلاثية الأبعاد عالية الدقة بنموذج الصور المختار.' },
  { id: 'ai_video_bg', name_ar: 'خلفيات فيديو متحركة بالذكاء الاصطناعي (MP4)', icon: '🎥', desc_ar: 'توليد مقاطع فيديو خلفية سينمائية تطابق سياق كل مشهد وتعمل تحت الشرح (جميع الكائنات الحية تُصوَّر من الخلف حتمًا دون استثناء).' },
];
const _MG_FALLBACK_VIDEO_MODELS = [
  { id: 'black-forest-labs/flux-3-1-video', label: 'Flux 3.1 Video (فائق السرعة ~20 ثانية — موصى به)' },
  { id: 'google/gemini-omni-1.2-flash', label: 'Google Gemini Omni 1.2 Flash (شامل: فيديو + صوت + كتابة)' },
  { id: 'google/veo-3.1-fast', label: 'Google Veo 3.1 Fast (سريع واحترافي)' },
  { id: 'bytedance/seedance-2.5-flash', label: 'Seedance 2.5 Flash (سينمائي سريع)' },
  { id: 'google/veo-3.1-lite', label: 'Google Veo 3.1 Lite (اقتصادي وسريع)' },
  { id: 'bytedance/seedance-2.0-fast', label: 'Seedance 2.0 Fast (حركة ناعمة)' },
  { id: 'alibaba/wan-3.0', label: 'Alibaba Wan 3.0 (أجواء درامية)' },
  { id: 'minimax/hailuo-3', label: 'MiniMax Hailuo 3 (مؤثرات سينمائية)' },
  { id: 'x-ai/grok-imagine-video-1.5-lite', label: 'Grok Imagine Video 1.5 Lite' },
  { id: 'google/veo-3.1', label: 'Google Veo 3.1 (أعلى جودة سينمائية)' },
];
const _MG_FALLBACK_OMNI_MODELS = [
  { id: 'google/gemini-omni-1.2-flash', label: 'Google Gemini Omni 1.2 Flash (فيديو صامت نقي حتى 15ث/مقطع + كتابة وتعليق Algieba — موصى به)' },
  { id: 'black-forest-labs/flux-3-1-video', label: 'Flux 3.1 Video (سريع ~20ث · فيديو صامت حتى 20ث/مقطع + كتابة وتعليق Algieba)' },
  { id: 'google/gemini-omni-1.1-flash', label: 'Google Gemini Omni 1.1 Flash (فيديو صامت حتى 10ث/مقطع + كتابة وتعليق Algieba)' },
];

let _mgSfxAudioPlayer = null;
function _mgCollectImageModels() {
  const presets = [
    { id: 'gpt54', label: 'GPT-5.4 Image 2 (الأدق للتقطيع والصور الواقعية)' },
    { id: 'gemini', label: 'Gemini 3 Pro Image (سريع وتفاصيل غنية)' },
    { id: 'gpt', label: 'GPT Image 2.6 Sunburst' },
  ];
  const seen = new Set(presets.map(p => p.id));
  const raw = Array.isArray(window.openrouterModelsList) ? window.openrouterModelsList : [];
  for (const m of raw) {
    const id = String(m && (m.id || m) || '').trim();
    if (!id || seen.has(id)) continue;
    const outMod = Array.isArray(m?.architecture?.output_modalities) ? m.architecture.output_modalities : [];
    const low = id.toLowerCase();
    const isImg = outMod.includes('image') || /(image|flux|imagen|ideogram|recraft|seedream|dall-e|riverflow)/.test(low);
    if (isImg) {
      seen.add(id);
      presets.push({ id, label: `${m.name || id} (${id})` });
    }
  }
  return presets;
}

async function openMotionGraphicsModal(idx, btn) {
  const existing = document.getElementById('mgOptionsModal');
  if (existing) existing.remove();

  const overlay = document.createElement('div');
  overlay.id = 'mgOptionsModal';
  overlay.style.cssText = 'position:fixed;inset:0;z-index:10050;background:rgba(2,10,8,0.66);display:flex;align-items:center;justify-content:center;padding:14px;backdrop-filter:blur(5px);';
  overlay.innerHTML = `
    <div style="width:min(640px,97vw);max-height:90vh;overflow-y:auto;background:var(--bg-card,#fff);color:var(--text-primary,#1e293b);border:1px solid var(--border-subtle,#e2e8f0);border-radius:18px;padding:20px;direction:rtl;box-shadow:0 24px 64px rgba(0,0,0,0.38);">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;position:sticky;top:-20px;background:var(--bg-card,#fff);padding:6px 0 10px;border-bottom:1px solid var(--border-subtle,#e2e8f0);z-index:2;">
        <div>
          <h3 style="margin:0;font-size:17px;">🎬 استوديو الموشن والفيديو الشامل</h3>
          <div style="font-size:11.5px;color:var(--text-muted,#64748b);margin-top:2px;">فيديو شامل Gemini Omni 1.2 Flash · 11 نمط موشن · خلفيات فيديو AI · طولي/عرضي</div>
        </div>
        <button type="button" id="mgCloseBtn" style="border:0;background:transparent;font-size:22px;cursor:pointer;color:inherit;line-height:1;">×</button>
      </div>

      <div style="display:flex;flex-direction:column;gap:14px;font-size:13.5px;">
        <!-- 0. اختيار المسار الرئيسي: موشن جرافيك vs فيديو شامل Gemini Omni -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
          <button type="button" class="mg-mode-btn" data-mode="motion" style="padding:10px 11px;border-radius:11px;border:2px solid #0f766e;background:rgba(15,118,110,0.13);color:inherit;cursor:pointer;font-weight:800;text-align:center;">
            🎬 استوديو الموشن (11 نمطًا)
            <div style="font-size:11px;font-weight:500;opacity:0.82;margin-top:2px;">كولاج · فلات · سبورة · خلفيات فيديو AI</div>
          </button>
          <button type="button" class="mg-mode-btn" data-mode="omni" style="padding:10px 11px;border-radius:11px;border:1.5px solid rgba(217,119,6,0.45);background:rgba(217,119,6,0.06);color:inherit;cursor:pointer;font-weight:800;text-align:center;">
            🌟 فيديو صامت متوازٍ + شرح عربي (Gemini Omni)
            <div style="font-size:11px;font-weight:500;opacity:0.82;margin-top:2px;">مقاطع صامتة بلا موسيقى + كتابة وتعليق Algieba</div>
          </button>
        </div>

        <!-- 1. مقاس الشاشة: طولي / عرضي -->
        <div>
          <strong style="display:block;margin-bottom:6px;">📐 مقاس الشاشة:</strong>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
            <button type="button" class="mg-aspect-btn" data-aspect="16:9" style="padding:10px 12px;border-radius:10px;border:2px solid #0f766e;background:rgba(15,118,110,0.12);color:inherit;cursor:pointer;font-weight:700;text-align:center;">
              📺 عرضي (16:9)
              <div style="font-size:11px;font-weight:500;opacity:0.8;margin-top:2px;">يوتيوب · عروض · شاشات</div>
            </button>
            <button type="button" class="mg-aspect-btn" data-aspect="9:16" style="padding:10px 12px;border-radius:10px;border:1.5px solid var(--border-subtle,#cbd5e1);background:var(--bg-surface,#f8fafc);color:inherit;cursor:pointer;font-weight:700;text-align:center;">
              📱 طولي (9:16)
              <div style="font-size:11px;font-weight:500;opacity:0.8;margin-top:2px;">ريلز · شورتس · تيك توك</div>
            </button>
          </div>
        </div>

        <!-- 2. نوع الموشن (الأنماط الـ 11) -->
        <div>
          <strong style="display:block;margin-bottom:6px;">🎨 نوع الموشن (11 نمطًا — يشمل خلفيات الفيديو المتحركة AI):</strong>
          <select id="mgStyleSel" style="width:100%;padding:9px 11px;border-radius:10px;border:1.5px solid #0f766e;background:var(--bg-surface,#f8fafc);color:inherit;font-weight:700;font-size:13.5px;"></select>
          <div id="mgStyleDesc" style="margin-top:6px;padding:8px 11px;border-radius:9px;background:rgba(15,118,110,0.08);border:1px solid rgba(15,118,110,0.22);font-size:12px;line-height:1.55;"></div>
        </div>

        <!-- 3. تقطيع وإنشاء الصور والأيقونات وخلفيات الفيديو -->
        <div style="padding:12px;border-radius:12px;border:1px solid var(--border-subtle,#e2e8f0);background:var(--bg-surface,rgba(0,0,0,0.02));display:flex;flex-direction:column;gap:9px;">
          <strong style="display:block;">✂️ الخامات البصرية (فيكتور / أيقونات / مقصوصة / صور حقيقية / خلفيات فيديو AI):</strong>
          <select id="mgAssetModeSel" style="width:100%;padding:8px 10px;border-radius:9px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-weight:600;"></select>
          <div id="mgAssetModeDesc" style="font-size:11.8px;color:var(--text-muted,#64748b);line-height:1.5;"></div>
          <div id="mgImgModelWrap" style="display:flex;flex-direction:column;gap:5px;">
            <label style="font-size:12.5px;font-weight:700;">نموذج توليد الصور (عند اختيار صور حقيقية أو قصاصات مقصوصة أو تلقائي):</label>
            <select id="mgImgModelSel" style="width:100%;padding:7px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;"></select>
          </div>
          <div id="mgVideoModelWrap" style="display:none;flex-direction:column;gap:6px;padding:9px 10px;border-radius:10px;background:rgba(217,119,6,0.08);border:1px solid rgba(217,119,6,0.34);">
            <label style="font-size:12.5px;font-weight:700;">🎥 نموذج توليد مقاطع الفيديو الخلفية (AI Video BG):</label>
            <select id="mgVideoModelSel" style="width:100%;padding:7px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-weight:600;"></select>
            <div style="font-size:11.5px;line-height:1.55;color:#92400e;font-weight:700;">🔒 توجيه حتمي لازم في جميع الفيديوهات دون استثناء: تُولَّد الخلفيات المتحركة مطابقة لسياق الشرح، وجميع الكائنات الحية تُصوَّر من الخلف فقط لا من الأمام أبدًا.</div>
          </div>
        </div>

        <!-- 4. مجلد الأصوات المخصص للحركة (SFX Folder) -->
        <div style="padding:12px;border-radius:12px;border:1px solid var(--border-subtle,#e2e8f0);background:var(--bg-surface,rgba(0,0,0,0.02));display:flex;flex-direction:column;gap:9px;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:700;">
              <input type="checkbox" id="mgSfxChk" checked />
              <span>🔊 مؤثرات الحركة من مجلد الأصوات (SFX Folder)</span>
            </label>
            <span id="mgSfxCountBadge" style="font-size:11.5px;padding:3px 9px;border-radius:999px;background:rgba(15,118,110,0.14);color:#0f766e;font-weight:700;">جارٍ الفحص...</span>
          </div>
          <div id="mgSfxBody" style="display:flex;flex-direction:column;gap:8px;">
            <div id="mgSfxChips" style="display:flex;flex-wrap:wrap;gap:6px;max-height:92px;overflow-y:auto;padding:6px;border-radius:8px;background:var(--bg-card,#fff);border:1px dashed var(--border-subtle,#cbd5e1);font-size:11.5px;"></div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <label class="btn-msg-export" style="cursor:pointer;margin:0;font-size:12px;">
                📤 رفع أصوات للمجلد (.wav/.mp3/.m4a)
                <input type="file" id="mgSfxUploadInp" accept=".wav,.mp3,.ogg,.m4a,.aac,.flac,audio/*" multiple style="display:none;" />
              </label>
              <span id="mgSfxUploadStatus" style="font-size:11.5px;color:var(--text-muted,#64748b);"></span>
            </div>
            <div style="display:flex;gap:6px;align-items:center;">
              <input type="text" id="mgSfxCustomFolderInp" placeholder="مسار مجلد أصوات محلي اختياري (مثل ~/Desktop/Sound Effects)" style="flex:1;padding:7px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-size:12px;direction:ltr;text-align:left;" />
              <button type="button" id="mgSfxSaveFolderBtn" class="btn-msg-export" style="font-size:12px;white-space:nowrap;">📂 حفظ المجلد</button>
            </div>
          </div>
        </div>

        <!-- 5. خطوات العمل الاحترافي (البريف · المراجع البصرية Reference · نموذج التنفيذ) -->
        <div id="mgDirectorPanel" style="padding:12px;border-radius:12px;border:1.5px solid rgba(15,118,110,0.38);background:rgba(15,118,110,0.05);display:flex;flex-direction:column;gap:10px;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;">
            <strong>🎯 خطوات الإخراج الاحترافي الـ 5 (تُنفَّذ كاملةً دون عينة 20%):</strong>
            <span style="font-size:11px;color:#0f766e;font-weight:700;">1 بريف ← 2 مشاهد ← 3 خامات ← 4 برومبت ← 5 تنفيذ ومراجعة</span>
          </div>
          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-size:12.5px;font-weight:700;">🤖 نموذج التنفيذ والمراجعة الآلية (الخطوة 5):</span>
            <select id="mgCoderModelSel" style="padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-weight:600;">
              <option value="anthropic/claude-opus-5.5">Claude Opus 5.5 (الأعلى احترافية — موصى به)</option>
              <option value="anthropic/claude-sonnet-5.5">Claude Sonnet 5.5 (متوازن وسريع)</option>
              <option value="google/gemini-4-carbon">Gemini 4 Carbon</option>
              <option value="google/gemini-3.8-flash">Gemini 3.8 Flash (فائق السرعة)</option>
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-size:12.5px;font-weight:700;">📝 توجيهات البريف الإبداعي (الخطوة 1 — اختياري):</span>
            <textarea id="mgBriefNotesInp" rows="2" placeholder="اختياري: حدد الجمهور أو النبرة أو ما تمنعه/تريده... مثلاً: كولاج تحريري متنوع المشاهد بلا تكرار طابع بريدي أو بولارويد موحد" style="width:100%;padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-size:12.5px;resize:vertical;font-family:inherit;"></textarea>
          </label>
          <div style="display:flex;flex-direction:column;gap:6px;">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
              <label style="display:flex;align-items:center;gap:6px;cursor:pointer;font-size:12.5px;font-weight:700;">
                <input type="checkbox" id="mgUseRefsChk" checked />
                <span>🖼️ مجلد المرجع البصري — Reference (الخطوة 3 — اختياري)</span>
              </label>
              <label class="btn-msg-export" style="cursor:pointer;margin:0;font-size:11.5px;">
                📤 رفع صور مرجعية (.png/.jpg/.webp)
                <input type="file" id="mgRefUploadInp" accept=".png,.jpg,.jpeg,.webp,image/*" multiple style="display:none;" />
              </label>
            </div>
            <div id="mgRefList" style="display:flex;flex-wrap:wrap;gap:6px;font-size:11.5px;"></div>
            <span id="mgRefStatus" style="font-size:11px;color:var(--text-muted,#64748b);"></span>
          </div>
        </div>

        <!-- 6. لوحة الفيديو المتوازي الصامت + الشرح العربي (Gemini Omni 1.2 Flash) -->
        <div id="mgOmniPanel" style="display:none;padding:12px;border-radius:12px;border:1.5px solid rgba(217,119,6,0.48);background:rgba(217,119,6,0.08);flex-direction:column;gap:9px;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;">
            <strong>🌟 فيديو صامت متوازٍ + كتابة وتعليق عربي (Algieba):</strong>
            <span style="font-size:11px;color:#b45309;font-weight:800;">تجزئة السيناريو ← إرسال المقاطع الصامتة دفعةً واحدة ← تركيب الكتابة والصوت</span>
          </div>
          <div style="display:grid;grid-template-columns:2fr 1fr;gap:8px;">
            <label style="display:flex;flex-direction:column;gap:4px;">
              <span style="font-size:12px;font-weight:700;">🤖 نموذج توليد مقاطع الفيديو الصامتة:</span>
              <select id="mgOmniModelSel" style="padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-weight:600;"></select>
            </label>
            <label style="display:flex;flex-direction:column;gap:4px;">
              <span style="font-size:12px;font-weight:700;">🎞️ عدد الأجزاء:</span>
              <select id="mgOmniPartsSel" style="padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-weight:600;">
                <option value="0">تلقائي (3–5 أجزاء)</option>
                <option value="2">جزآن (~30ث)</option>
                <option value="3">3 أجزاء (~45ث)</option>
                <option value="4">4 أجزاء (~60ث)</option>
                <option value="5">5 أجزاء (~75ث)</option>
                <option value="6">6 أجزاء (~90ث)</option>
              </select>
            </label>
          </div>
          <label style="display:flex;flex-direction:column;gap:4px;">
            <span style="font-size:12px;font-weight:700;">📝 توجيه بصري إضافي للخلفيات (اختياري):</span>
            <textarea id="mgOmniBriefInp" rows="2" placeholder="اختياري: صف الجو البصري... مثلاً: أجواء غامضة بأدخنة وحبال معقدة وصحراء قاحلة وأماكن مظلمة عند الحديث عن السحر" style="width:100%;padding:7px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-card,#fff);color:inherit;font-size:12.5px;resize:vertical;font-family:inherit;"></textarea>
          </label>
          <div style="font-size:11.5px;line-height:1.55;color:#92400e;font-weight:700;">🔒 قواعد حتمية: مقاطع الفيديو صامتة 100% (بلا موسيقى ولا كتابة مشوّهة داخل الفيديو)، جميع الكائنات الحية تُصوَّر من الخلف فقط لا من الأمام، والكتابة العربية الدقيقة والتعليق الصوتي الفصيح (Algieba) تُركَّب فوقها بدقة متزامنة.</div>
        </div>

        <!-- 7. الهوية + المحرك + التعليق الصوتي -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
          <label style="display:flex;flex-direction:column;gap:5px;">
            <strong>الهوية اللونية:</strong>
            <select id="mgThemeSel" style="padding:8px 10px;border-radius:8px;border:1px solid var(--border-subtle,#cbd5e1);background:var(--bg-surface,#f8fafc);color:inherit;">
              <option value="emerald_gold">زمردي ذهبي تراثي</option>
              <option value="academic_navy">أزرق أكاديمي حديث</option>
              <option value="parchment_light">مخطوطة نهارية</option>
            </select>
          </label>
          <label style="display:flex;flex-direction:column;gap:5px;">
            <strong>محرك الإخراج:</strong>
            <select id="mgEngineSel" style="padding:8px 10px;border-radius:8px;border:1.5px solid #0f766e;background:var(--bg-surface,#f8fafc);color:inherit;font-weight:700;">
              <option value="ai_director">🎬 الإخراج الاحترافي بـ 5 مراحل (بريف ← برومبت ← كود ومراجعة · 1080p)</option>
              <option value="omni_all_in_one">🌟 فيديو صامت متوازٍ (Gemini Omni / Flux) + كتابة وتعليق Algieba (بلا موسيقى · 1080p)</option>
              <option value="motion_styles_studio">✨ استوديو الأنماط السريع (11 نمطًا مستقلًا · 1080p)</option>
              <option value="hyperframes_studio">📊 القالب الإنفوجرافي الكلاسيكي (النظام القديم)</option>
              <option value="instant">⚡ الوضع الفوري (720p)</option>
            </select>
          </label>
        </div>

        <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
          <input type="checkbox" id="mgAudioChk" checked />
          <span>🎙️ توليد تعليق صوتي عربي متزامن مع المشاهد (Algieba)</span>
        </label>
      </div>

      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px;padding-top:12px;border-top:1px solid var(--border-subtle,#e2e8f0);">
        <button type="button" id="mgCancelBtn" class="btn-msg-export">إلغاء</button>
        <button type="button" id="mgStartBtn" class="btn-msg-export" style="background:#0f766e;color:#fff;border-color:#0f766e;font-weight:700;padding:8px 18px;">🎬 إنشاء الموشن جرافيك</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);

  let selectedAspect = '16:9';
  let stylesList = _MG_FALLBACK_STYLES;
  let assetModesList = _MG_FALLBACK_ASSET_MODES;

  const close = () => {
    if (_mgSfxAudioPlayer) { try { _mgSfxAudioPlayer.pause(); } catch (e) {} }
    overlay.remove();
  };
  overlay.querySelector('#mgCloseBtn').onclick = close;
  overlay.querySelector('#mgCancelBtn').onclick = close;
  overlay.addEventListener('click', (e) => { if (e.target === overlay) close(); });

  // تبديل طولي / عرضي
  const aspectBtns = Array.from(overlay.querySelectorAll('.mg-aspect-btn'));
  const paintAspectBtns = () => {
    aspectBtns.forEach(b => {
      const active = b.dataset.aspect === selectedAspect;
      b.style.border = active ? '2px solid #0f766e' : '1.5px solid var(--border-subtle,#cbd5e1)';
      b.style.background = active ? 'rgba(15,118,110,0.14)' : 'var(--bg-surface,#f8fafc)';
    });
  };
  aspectBtns.forEach(b => {
    b.onclick = () => { selectedAspect = b.dataset.aspect || '16:9'; paintAspectBtns(); };
  });

  const styleSel = overlay.querySelector('#mgStyleSel');
  const styleDesc = overlay.querySelector('#mgStyleDesc');
  const assetSel = overlay.querySelector('#mgAssetModeSel');
  const assetDesc = overlay.querySelector('#mgAssetModeDesc');
  const imgWrap = overlay.querySelector('#mgImgModelWrap');
  const imgModelSel = overlay.querySelector('#mgImgModelSel');
  const videoWrap = overlay.querySelector('#mgVideoModelWrap');
  const videoModelSel = overlay.querySelector('#mgVideoModelSel');
  const sfxChk = overlay.querySelector('#mgSfxChk');
  const sfxBody = overlay.querySelector('#mgSfxBody');
  const sfxChips = overlay.querySelector('#mgSfxChips');
  const sfxBadge = overlay.querySelector('#mgSfxCountBadge');
  const sfxUploadInp = overlay.querySelector('#mgSfxUploadInp');
  const sfxUploadStatus = overlay.querySelector('#mgSfxUploadStatus');
  const sfxFolderInp = overlay.querySelector('#mgSfxCustomFolderInp');
  const sfxSaveFolderBtn = overlay.querySelector('#mgSfxSaveFolderBtn');
  const engineSel = overlay.querySelector('#mgEngineSel');
  const directorPanel = overlay.querySelector('#mgDirectorPanel');
  const omniPanel = overlay.querySelector('#mgOmniPanel');
  const omniModelSel = overlay.querySelector('#mgOmniModelSel');
  const omniPartsSel = overlay.querySelector('#mgOmniPartsSel');
  const omniBriefInp = overlay.querySelector('#mgOmniBriefInp');
  const coderModelSel = overlay.querySelector('#mgCoderModelSel');
  const briefNotesInp = overlay.querySelector('#mgBriefNotesInp');
  const useRefsChk = overlay.querySelector('#mgUseRefsChk');
  const refUploadInp = overlay.querySelector('#mgRefUploadInp');
  const refListEl = overlay.querySelector('#mgRefList');
  const refStatusEl = overlay.querySelector('#mgRefStatus');
  const startBtn = overlay.querySelector('#mgStartBtn');

  const fillOmniModels = (oList) => {
    const models = (Array.isArray(oList) && oList.length) ? oList : _MG_FALLBACK_OMNI_MODELS;
    if (omniModelSel) {
      omniModelSel.innerHTML = models.map(m => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join('');
    }
  };
  fillOmniModels(_MG_FALLBACK_OMNI_MODELS);

  const modeBtns = Array.from(overlay.querySelectorAll('.mg-mode-btn'));
  const syncDirectorPanelVis = () => {
    const eng = engineSel ? engineSel.value : 'ai_director';
    const isOmni = eng === 'omni_all_in_one';
    if (directorPanel) directorPanel.style.display = (eng === 'ai_director') ? 'flex' : 'none';
    if (omniPanel) omniPanel.style.display = isOmni ? 'flex' : 'none';
    modeBtns.forEach(mb => {
      const act = (mb.dataset.mode === 'omni') ? isOmni : !isOmni;
      mb.style.border = act ? (isOmni ? '2px solid #d97706' : '2px solid #0f766e') : '1.5px solid var(--border-subtle,#cbd5e1)';
      mb.style.background = act ? (isOmni ? 'rgba(217,119,6,0.16)' : 'rgba(15,118,110,0.14)') : 'var(--bg-surface,#f8fafc)';
    });
    if (startBtn) {
      startBtn.textContent = isOmni
        ? '🌟 إنشاء الفيديو الصامت المتوازي + الشرح العربي'
        : '🎬 إنشاء الموشن جرافيك';
    }
  };
  modeBtns.forEach(mb => {
    mb.onclick = () => {
      if (!engineSel) return;
      engineSel.value = (mb.dataset.mode === 'omni') ? 'omni_all_in_one' : 'ai_director';
      syncDirectorPanelVis();
      if (mb.dataset.mode === 'omni' && omniPanel) {
        try { omniPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); } catch (e) {}
      }
    };
  });
  if (engineSel) engineSel.onchange = syncDirectorPanelVis;
  syncDirectorPanelVis();

  const renderRefList = (refs) => {
    const arr = Array.isArray(refs) ? refs : [];
    if (!arr.length) {
      refListEl.innerHTML = '<span style="opacity:0.72;">لا توجد صور مرجعية مرفوعة بعد (اختياري — يُكتفى بتوجيهات النمط والبريف).</span>';
      return;
    }
    refListEl.innerHTML = arr.map(r => `
      <span style="display:inline-flex;align-items:center;gap:6px;padding:3px 8px;border-radius:8px;background:var(--bg-card,#fff);border:1px solid var(--border-subtle,#cbd5e1);">
        <img src="${escapeHtml(r.url)}" alt="" style="width:28px;height:28px;object-fit:cover;border-radius:4px;" />
        <span style="max-width:130px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(r.name)}</span>
        <button type="button" class="mg-ref-del" data-name="${escapeHtml(r.name)}" style="border:0;background:transparent;cursor:pointer;color:#dc2626;font-weight:800;padding:0 2px;" title="حذف المرجع">×</button>
      </span>
    `).join('');
    refListEl.querySelectorAll('.mg-ref-del').forEach(db => {
      db.onclick = async () => {
        try {
          const r = await fetch(`/api/chat/motion-graphics/reference/${encodeURIComponent(db.dataset.name)}`, { method: 'DELETE' });
          const d = await r.json().catch(() => ({}));
          if (r.ok && d.references) renderRefList(d.references);
        } catch (e) {}
      };
    });
  };
  renderRefList([]);

  if (refUploadInp) {
    refUploadInp.onchange = async () => {
      const fl = Array.from(refUploadInp.files || []);
      if (!fl.length) return;
      refStatusEl.textContent = '⏳ جارٍ رفع الصور المرجعية...';
      const fd = new FormData();
      fl.forEach(f => fd.append('files', f));
      try {
        const r = await fetch('/api/chat/motion-graphics/reference/upload', { method: 'POST', body: fd });
        const d = await r.json().catch(() => ({}));
        if (!r.ok || d.status !== 'ok') throw new Error(d.detail || 'فشل الرفع');
        refStatusEl.textContent = `✅ رُفع ${(d.saved || []).length} ملف إلى مجلد Reference`;
        if (d.references) renderRefList(d.references);
      } catch (err) {
        refStatusEl.textContent = `❌ ${err.message}`;
      } finally {
        refUploadInp.value = '';
      }
    };
  }

  const fillImageModels = () => {
    const models = _mgCollectImageModels();
    imgModelSel.innerHTML = models.map(m => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join('');
  };
  fillImageModels();

  const fillVideoModels = (vList) => {
    const models = (Array.isArray(vList) && vList.length) ? vList : _MG_FALLBACK_VIDEO_MODELS;
    if (videoModelSel) {
      videoModelSel.innerHTML = models.map(m => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join('');
    }
  };
  fillVideoModels(_MG_FALLBACK_VIDEO_MODELS);

  const updateStyleAndAssetUi = () => {
    const st = stylesList.find(x => x.id === styleSel.value) || stylesList[0];
    const am = assetModesList.find(x => x.id === assetSel.value) || assetModesList[0];
    const recMode = assetModesList.find(x => x.id === (st && st.default_asset_mode));
    styleDesc.innerHTML = `${st ? `${st.icon || ''} <strong>${escapeHtml(st.name_ar)}</strong> — ${escapeHtml(st.summary_ar)}` : ''}${recMode ? `<div style="margin-top:3px;opacity:0.85;">الأصول المقترحة تلقائيًا لهذا النمط: <strong>${recMode.icon || ''} ${escapeHtml(recMode.name_ar)}</strong></div>` : ''}`;
    assetDesc.textContent = am ? (am.desc_ar || '') : '';
    const effective = (am && am.id === 'auto') ? (st && st.default_asset_mode || 'vector_svg') : (am && am.id || 'vector_svg');
    const needsVideoModel = (st && st.id === 'cinematic_video_bg') || effective === 'ai_video_bg';
    const needsImgModel = !needsVideoModel && (effective === 'ai_cutout' || effective === 'ai_realistic');
    imgWrap.style.display = needsImgModel ? 'flex' : 'none';
    if (videoWrap) videoWrap.style.display = needsVideoModel ? 'flex' : 'none';
  };

  const populateSelects = () => {
    const prevStyle = styleSel.value;
    const prevAsset = assetSel.value;
    styleSel.innerHTML = stylesList.map(s => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.icon || '')} ${escapeHtml(s.name_ar)} — ${escapeHtml(s.name_en || '')}</option>`).join('');
    assetSel.innerHTML = assetModesList.map(a => `<option value="${escapeHtml(a.id)}">${escapeHtml(a.icon || '')} ${escapeHtml(a.name_ar)}</option>`).join('');
    if (prevStyle && stylesList.some(s => s.id === prevStyle)) styleSel.value = prevStyle;
    if (prevAsset && assetModesList.some(a => a.id === prevAsset)) assetSel.value = prevAsset;
    updateStyleAndAssetUi();
  };
  populateSelects();
  styleSel.onchange = updateStyleAndAssetUi;
  assetSel.onchange = updateStyleAndAssetUi;
  sfxChk.onchange = () => { sfxBody.style.display = sfxChk.checked ? 'flex' : 'none'; };

  const renderSfxList = (sfxObj) => {
    const files = (sfxObj && Array.isArray(sfxObj.files)) ? sfxObj.files : [];
    const customCount = files.filter(f => f.scope === 'custom').length;
    const userCount = files.filter(f => f.scope === 'user').length;
    const builtinCount = files.filter(f => f.scope === 'builtin').length;
    sfxBadge.textContent = `${files.length} صوت جاهز (${builtinCount} مُدمج${userCount ? ` · ${userCount} مرفوع` : ''}${customCount ? ` · ${customCount} من مجلدك` : ''})`;
    if (sfxObj && typeof sfxObj.custom_folder === 'string') {
      sfxFolderInp.value = sfxObj.custom_folder;
    }
    if (!files.length) {
      sfxChips.innerHTML = '<span style="opacity:0.7;">لا توجد ملفات صوتية بعد.</span>';
      return;
    }
    const scopeLbl = { custom: 'مجلدك', user: 'مرفوع', builtin: 'مُدمج' };
    sfxChips.innerHTML = files.map(f => `
      <span style="display:inline-flex;align-items:center;gap:4px;padding:3px 8px;border-radius:999px;background:rgba(15,118,110,0.10);border:1px solid rgba(15,118,110,0.28);">
        <button type="button" class="mg-sfx-play" data-scope="${escapeHtml(f.scope)}" data-name="${escapeHtml(f.name)}" style="border:0;background:transparent;cursor:pointer;padding:0;color:inherit;font-size:11.5px;" title="استماع سريع">▶ ${escapeHtml(f.name)}</button>
        <span style="font-size:10px;opacity:0.72;">(${scopeLbl[f.scope] || f.scope})</span>
        ${f.scope === 'user' ? `<button type="button" class="mg-sfx-del" data-name="${escapeHtml(f.name)}" style="border:0;background:transparent;cursor:pointer;color:#dc2626;font-weight:800;padding:0 2px;" title="حذف الصوت">×</button>` : ''}
      </span>
    `).join('');
    sfxChips.querySelectorAll('.mg-sfx-play').forEach(pb => {
      pb.onclick = () => {
        const url = `/api/chat/motion-graphics/sfx/preview/${encodeURIComponent(pb.dataset.scope)}/${encodeURIComponent(pb.dataset.name)}`;
        if (_mgSfxAudioPlayer) { try { _mgSfxAudioPlayer.pause(); } catch (e) {} }
        _mgSfxAudioPlayer = new Audio(url);
        _mgSfxAudioPlayer.play().catch(() => {});
      };
    });
    sfxChips.querySelectorAll('.mg-sfx-del').forEach(db => {
      db.onclick = async () => {
        try {
          const r = await fetch(`/api/chat/motion-graphics/sfx/${encodeURIComponent(db.dataset.name)}`, { method: 'DELETE' });
          const d = await r.json().catch(() => ({}));
          if (r.ok && d.sfx) renderSfxList(d.sfx);
        } catch (e) {}
      };
    });
  };

  // تحميل خيارات السيرفر + محتويات مجلد الأصوات + المراجع البصرية ونماذج التنفيذ
  fetch('/api/chat/motion-graphics/options').then(r => r.json()).then(d => {
    if (d && d.status === 'ok') {
      if (Array.isArray(d.styles) && d.styles.length) stylesList = d.styles;
      if (Array.isArray(d.asset_modes) && d.asset_modes.length) assetModesList = d.asset_modes;
      populateSelects();
      if (d.sfx) renderSfxList(d.sfx);
      if (Array.isArray(d.references)) renderRefList(d.references);
      if (Array.isArray(d.coder_models) && d.coder_models.length && coderModelSel) {
        coderModelSel.innerHTML = d.coder_models.map(m => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join('');
      }
      if (Array.isArray(d.video_models) && d.video_models.length) {
        fillVideoModels(d.video_models);
      }
      if (Array.isArray(d.omni_models) && d.omni_models.length) {
        fillOmniModels(d.omni_models);
      }
    }
  }).catch(() => { sfxBadge.textContent = 'المجلد المُدمج جاهز'; });

  // تحديث قائمة نماذج الصور من OpenRouter في الخلفية إن لم تكن محمّلة
  if (!Array.isArray(window.openrouterModelsList) || !window.openrouterModelsList.length) {
    fetch('/api/openrouter/models').then(r => r.json()).then(d => {
      const list = Array.isArray(d) ? d : (Array.isArray(d && d.models) ? d.models : []);
      if (list.length) {
        window.openrouterModelsList = list;
        fillImageModels();
      }
    }).catch(() => {});
  }

  sfxUploadInp.onchange = async () => {
    const fl = Array.from(sfxUploadInp.files || []);
    if (!fl.length) return;
    sfxUploadStatus.textContent = '⏳ جارٍ رفع الأصوات...';
    const fd = new FormData();
    fl.forEach(f => fd.append('files', f));
    try {
      const r = await fetch('/api/chat/motion-graphics/sfx/upload', { method: 'POST', body: fd });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.status !== 'ok') throw new Error(d.detail || 'فشل الرفع');
      sfxUploadStatus.textContent = `✅ رُفع ${(d.saved || []).length} ملف صوتي للمجلد`;
      if (d.sfx) renderSfxList(d.sfx);
    } catch (err) {
      sfxUploadStatus.textContent = `❌ ${err.message}`;
    } finally {
      sfxUploadInp.value = '';
    }
  };

  sfxSaveFolderBtn.onclick = async () => {
    const custom_folder = (sfxFolderInp.value || '').trim();
    sfxSaveFolderBtn.disabled = true;
    try {
      const r = await fetch('/api/chat/motion-graphics/sfx/folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ custom_folder }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.status !== 'ok') throw new Error(d.detail || 'تعذر حفظ المجلد');
      if (d.sfx) renderSfxList(d.sfx);
      if (typeof showToast === 'function') showToast(custom_folder ? '📂 تم ربط مجلد أصوات الحركة بنجاح' : 'تمت العودة إلى مجلد الأصوات الافتراضي');
    } catch (err) {
      if (typeof showToast === 'function') showToast(`تعذر حفظ مجلد الأصوات: ${err.message}`, true);
    } finally {
      sfxSaveFolderBtn.disabled = false;
    }
  };

  overlay.querySelector('#mgStartBtn').onclick = () => {
    const motionStyle = styleSel.value || 'flat_kinetic_mix';
    const assetMode = assetSel.value || 'auto';
    const engine = overlay.querySelector('#mgEngineSel').value || 'ai_director';
    const theme = overlay.querySelector('#mgThemeSel').value || 'emerald_gold';
    const withAudio = !!overlay.querySelector('#mgAudioChk').checked;
    const withSfx = !!sfxChk.checked;
    const imageModel = imgModelSel.value || 'gpt54';
    const videoModel = videoModelSel ? (videoModelSel.value || 'black-forest-labs/flux-3-1-video') : 'black-forest-labs/flux-3-1-video';
    const omniModel = omniModelSel ? (omniModelSel.value || 'google/gemini-omni-1.2-flash') : 'google/gemini-omni-1.2-flash';
    const omniPartsRaw = omniPartsSel ? parseInt(omniPartsSel.value || '0', 10) : 0;
    const omniParts = (omniPartsRaw >= 2 && omniPartsRaw <= 6) ? omniPartsRaw : undefined;
    const sfxFolderPath = (sfxFolderInp.value || '').trim();
    const coderModel = coderModelSel ? (coderModelSel.value || 'anthropic/claude-opus-5.5') : 'anthropic/claude-opus-5.5';
    const briefNotes = (engine === 'omni_all_in_one' && omniBriefInp && (omniBriefInp.value || '').trim())
      ? (omniBriefInp.value || '').trim()
      : (briefNotesInp ? (briefNotesInp.value || '').trim() : '');
    const useReferences = useRefsChk ? !!useRefsChk.checked : true;
    const stObj = stylesList.find(x => x.id === motionStyle);
    const effectiveMode = assetMode === 'auto' ? (stObj && stObj.default_asset_mode || 'vector_svg') : assetMode;
    const withAiImages = effectiveMode === 'ai_cutout' || effectiveMode === 'ai_realistic';
    close();
    runGenerateMotionGraphics(idx, btn, {
      engine,
      aspect: selectedAspect,
      theme,
      motionStyle,
      assetMode,
      sfxFolderPath,
      coderModel,
      videoModel,
      omniModel,
      omniParts,
      briefNotes,
      useReferences,
      withAudio,
      withSfx,
      withAiImages,
      imageModel,
    });
  };
}

async function runGenerateMotionGraphics(idx, btn, opts = {}) {
  const session = (typeof chatSessions !== 'undefined' ? chatSessions : []).find(s => s.id === activeSessionId);
  const msg = session && session.messages ? session.messages[idx] : null;
  if (!msg || !msg.content) {
    if (typeof showToast === 'function') showToast('لا توجد إجابة لتوليد الموشن جرافيك منها', true);
    return;
  }
  const origLabel = btn ? btn.innerHTML : '';
  const chosenEngine = opts.engine || 'ai_director';
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = chosenEngine === 'omni_all_in_one'
      ? '⏳ جارٍ إرسال المقاطع الصامتة دفعةً واحدة + توليد صوت Algieba وتركيب الكتابة العربية...'
      : (chosenEngine === 'ai_director'
        ? '⏳ جارٍ الإخراج (1 بريف ← 2 مشاهد ← 3 خامات ← 4 برومبت ← 5 كود ومراجعة)...'
        : '⏳ جارٍ إخراج الموشن...');
  }
  try {
    let apiKey = '';
    try { apiKey = (typeof readProviderKeys === 'function' ? readProviderKeys().openrouter : '') || ''; } catch (e) {}
    const res = await fetch('/api/chat/motion-graphics', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: msg.content,
        title: session.title || '',
        engine: chosenEngine,
        aspect: opts.aspect || '16:9',
        theme: opts.theme || 'emerald_gold',
        motion_style: opts.motionStyle || 'flat_kinetic_mix',
        asset_mode: opts.assetMode || 'auto',
        sfx_folder_path: opts.sfxFolderPath || undefined,
        coder_model: opts.coderModel || 'anthropic/claude-opus-5.5',
        video_model: opts.videoModel || 'black-forest-labs/flux-3-1-video',
        omni_model: opts.omniModel || 'google/gemini-omni-1.2-flash',
        omni_parts: opts.omniParts || undefined,
        brief_notes: opts.briefNotes || '',
        use_references: opts.useReferences !== false,
        with_audio: opts.withAudio !== false,
        with_sfx: opts.withSfx !== false,
        with_ai_images: !!opts.withAiImages,
        image_model: opts.imageModel || 'gpt54',
        api_key: apiKey,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.status !== 'ok') {
      throw new Error(data.detail || data.message || 'تعذر توليد الموشن جرافيك');
    }
    msg.motion_graphics = {
      motion_id: data.motion_id,
      engine: data.engine || chosenEngine,
      director_mode: data.director_mode || '',
      coder_model: data.coder_model || '',
      omni_model: data.omni_model || '',
      has_artifacts: !!data.has_artifacts,
      audit_passed: data.audit_passed,
      auto_fixed: !!data.auto_fixed,
      title: data.title,
      discipline: data.discipline,
      aspect: data.aspect,
      theme: data.theme,
      motion_style: data.motion_style || opts.motionStyle || 'flat_kinetic_mix',
      motion_style_ar: data.motion_style_ar || '',
      asset_mode: data.asset_mode || opts.assetMode || 'auto',
      ai_images_count: data.ai_images_count || 0,
      ai_videos_count: data.ai_videos_count || 0,
      sfx_files_used: Array.isArray(data.sfx_files_used) ? data.sfx_files_used : [],
      html_url: data.html_url,
      audio_url: data.audio_url || '',
      total_duration: data.total_duration,
      scenes_count: data.scenes_count,
      video_url: data.video_url || '',
    };
    if (typeof saveChatSessions === 'function') saveChatSessions();
    if (typeof renderSessionMessages === 'function') renderSessionMessages(activeSessionId);
    if (typeof showToast === 'function') showToast(`🎬 اكتمل الموشن جرافيك (${data.motion_style_ar || ''} · ${data.scenes_count} مشاهد)`);
  } catch (err) {
    if (typeof showToast === 'function') showToast(`تعذر توليد الموشن جرافيك: ${err.message}`, true);
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = origLabel || '🎬 موشن جرافيك'; }
  }
}

async function openMotionPipelineArtifacts(idx) {
  const session = (typeof chatSessions !== 'undefined' ? chatSessions : []).find(s => s.id === activeSessionId);
  const msg = session && session.messages ? session.messages[idx] : null;
  const mg = msg && msg.motion_graphics;
  if (!mg || !mg.motion_id) return;
  try {
    const res = await fetch(`/api/chat/motion-graphics/artifacts/${encodeURIComponent(mg.motion_id)}`);
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.status !== 'ok') throw new Error(data.detail || 'تعذر قراءة وثائق المشروع');

    const prev = document.getElementById('mgArtifactsModal');
    if (prev) prev.remove();
    const overlay = document.createElement('div');
    overlay.id = 'mgArtifactsModal';
    overlay.style.cssText = 'position:fixed;inset:0;z-index:10060;background:rgba(2,10,8,0.72);display:flex;align-items:center;justify-content:center;padding:16px;backdrop-filter:blur(4px);';

    const sbText = data.storyboard ? JSON.stringify(data.storyboard, null, 2) : '—';
    const auditText = data.audit_report ? JSON.stringify(data.audit_report, null, 2) : '—';
    const tabs = [
      { id: 'brief', label: '1️⃣ البريف', content: data.brief_md || '—', dir: 'rtl' },
      { id: 'storyboard', label: '2️⃣ المشاهد والسكربت', content: sbText, dir: 'rtl' },
      { id: 'prompt', label: '4️⃣ البرومبت الهندسي', content: data.production_prompt || '—', dir: 'ltr' },
      { id: 'audit', label: '5️⃣ تقرير المراجعة الآلية', content: auditText, dir: 'ltr' },
    ];
    let activeTab = 'brief';

    overlay.innerHTML = `
      <div style="width:min(860px,96vw);max-height:88vh;display:flex;flex-direction:column;background:var(--bg-card,#fff);color:var(--text-primary,#1e293b);border:1px solid var(--border-subtle,#e2e8f0);border-radius:16px;padding:18px;direction:rtl;box-shadow:0 24px 64px rgba(0,0,0,0.4);">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding-bottom:10px;border-bottom:1px solid var(--border-subtle,#e2e8f0);">
          <div>
            <h3 style="margin:0;font-size:16px;">📋 وثائق الإخراج الاحترافي الـ 5</h3>
            <div style="font-size:11.5px;opacity:0.75;margin-top:2px;">النموذج: ${escapeHtml(data.coder_model || '—')} · الوضع: ${escapeHtml(data.director_mode || data.engine || '—')}</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <button type="button" id="mgArtCopyBtn" class="btn-msg-export">📋 نسخ التبويب الحالي</button>
            <button type="button" id="mgArtCloseBtn" style="border:0;background:transparent;font-size:22px;cursor:pointer;color:inherit;">×</button>
          </div>
        </div>
        <div id="mgArtTabs" style="display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 10px;"></div>
        <pre id="mgArtPre" style="flex:1;overflow:auto;margin:0;padding:14px;border-radius:10px;background:var(--bg-surface,#0f172a);color:var(--text-primary,#e2e8f0);font-size:12.5px;line-height:1.65;white-space:pre-wrap;word-break:break-word;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;"></pre>
      </div>
    `;
    document.body.appendChild(overlay);
    const tabsEl = overlay.querySelector('#mgArtTabs');
    const preEl = overlay.querySelector('#mgArtPre');
    const renderTab = () => {
      const cur = tabs.find(t => t.id === activeTab) || tabs[0];
      tabsEl.innerHTML = tabs.map(t => `
        <button type="button" class="btn-msg-export" data-tid="${t.id}" style="${t.id === activeTab ? 'background:#0f766e;color:#fff;border-color:#0f766e;font-weight:700;' : ''}">${t.label}</button>
      `).join('');
      tabsEl.querySelectorAll('button').forEach(b => {
        b.onclick = () => { activeTab = b.dataset.tid; renderTab(); };
      });
      preEl.style.direction = cur.dir;
      preEl.style.textAlign = cur.dir === 'ltr' ? 'left' : 'right';
      preEl.textContent = cur.content;
    };
    renderTab();
    overlay.querySelector('#mgArtCloseBtn').onclick = () => overlay.remove();
    overlay.addEventListener('click', (e) => { if (e.target === overlay) overlay.remove(); });
    overlay.querySelector('#mgArtCopyBtn').onclick = async () => {
      try {
        await navigator.clipboard.writeText(preEl.textContent || '');
        if (typeof showToast === 'function') showToast('📋 تم نسخ المحتوى إلى الحافظة');
      } catch (e) {}
    };
  } catch (err) {
    if (typeof showToast === 'function') showToast(`تعذر عرض الوثائق: ${err.message}`, true);
  }
}

async function exportMotionGraphicsVideo(idx, btn) {
  const session = (typeof chatSessions !== 'undefined' ? chatSessions : []).find(s => s.id === activeSessionId);
  const msg = session && session.messages ? session.messages[idx] : null;
  const mg = msg && msg.motion_graphics;
  if (!mg || !mg.motion_id) return;
  const orig = btn ? btn.innerHTML : '';
  if (btn) { btn.disabled = true; btn.innerHTML = '⏳ جارٍ تصدير MP4 (قد يستغرق دقيقة)...'; }
  try {
    const res = await fetch('/api/chat/motion-graphics/video', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ motion_id: mg.motion_id, fps: (mg.engine === 'ai_director' || mg.engine === 'hyperframes_studio' || mg.engine === 'motion_styles_studio') ? 30 : 24 }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data.status !== 'ok' || !data.video_url) {
      throw new Error(data.detail || data.message || 'فشل تصدير الفيديو');
    }
    mg.video_url = data.video_url;
    if (typeof saveChatSessions === 'function') saveChatSessions();
    if (typeof renderSessionMessages === 'function') renderSessionMessages(activeSessionId);
    if (typeof showToast === 'function') showToast('✅ تم تصدير فيديو MP4 بنجاح وجاهز للتحميل!');
  } catch (err) {
    if (typeof showToast === 'function') showToast(`فشل تصدير MP4: ${err.message}`, true);
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = orig || '🎥 تصدير فيديو MP4'; }
  }
}

window.openMotionGraphicsModal = openMotionGraphicsModal;
window.runGenerateMotionGraphics = runGenerateMotionGraphics;
window.openMotionPipelineArtifacts = openMotionPipelineArtifacts;
window.exportMotionGraphicsVideo = exportMotionGraphicsVideo;
