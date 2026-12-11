// =============================================================================
// منظومة المغني - الكود الأساسي (app.js)
// إدارة التبويبات، الإعدادات، والسمات البصرية
// =============================================================================

// المفاتيح في التخزين المحلي (LocalStorage)
const STORAGE_KEYS = {
  SETTINGS: 'almojtahed_settings',
  THEME: 'almojtahed_theme',
  FONT_SIZE: 'almojtahed_text_size',
  ACTIVE_TAB: 'almojtahed_active_tab',
};

function ownerStorageKey(base) {
  const owner = window._almoghniOwner || 'pending';
  return `${base}::${owner}`;
}

function readProviderKeys() {
  try {
    return JSON.parse(localStorage.getItem(ownerStorageKey('almojtahed_provider_keys')) || '{}');
  } catch (e) {
    return {};
  }
}

function writeProviderKeys(keys) {
  localStorage.setItem(ownerStorageKey('almojtahed_provider_keys'), JSON.stringify(keys || {}));
}

function readTavilyKey() {
  return localStorage.getItem(ownerStorageKey('almojtahed_tavily_key')) || '';
}

function writeTavilyKey(key) {
  localStorage.setItem(ownerStorageKey('almojtahed_tavily_key'), key || '');
}

window.almoghniIdentity = fetch('/api/auth/status')
  .then((res) => res.json())
  .then((data) => {
    window._almoghniOwner = data.owner_id || '';
    document.body.classList.toggle('is-admin', data.role === 'admin');
    return data;
  })
  .catch(() => ({}));

// الإعدادات الافتراضية
const DEFAULT_SETTINGS = {
  themePreset: 'sand',
  activeThemeId: 'sand',
  savedVisualThemes: [],
  fontFamily: "'Amiri', 'Noto Naskh Arabic', 'Lotus Linotype', serif",
  fontHeading: 'google:Amiri',
  fontSubheading: 'google:Amiri',
  fontTabs: 'google:Amiri',
  fontTabsSize: 16,
  fontApp: 'google:Amiri',
  fontReading: 'google:Noto Naskh Arabic',
  printH1Font: 'google:Amiri', printH1Size: 25, printH1Weight: 700, printH1Color: '',
  printH2Font: 'google:Amiri', printH2Size: 19, printH2Weight: 700, printH2Color: '',
  printBodyFont: 'google:Amiri', printBodySize: 18, printBodyWeight: 400, printBodyColor: '',
  printFnFont: 'google:Amiri', printFnSize: 11.5, printFnWeight: 400, printFnColor: '',
  printQuranFont: 'google:Amiri', printQuranSize: 19, printQuranWeight: 700, printQuranColor: '',
  printHadithFont: 'google:Amiri', printHadithSize: 18, printHadithWeight: 600, printHadithColor: '',
  printQuoteFont: 'google:Amiri', printQuoteSize: 18, printQuoteWeight: 400, printQuoteColor: '',
  printSepWidth: 30,
  printBgUrl: '', printBgMode: 'cover', printBgSize: 100, printBgOpacity: 15,
  msBgUrl: '', msBgMode: 'cover', msBgSize: 100, msBgOpacity: 55, msBgBlur: 0,
  msCardColor: '#fdfaf4', msCardOpacity: 12, msBorderColor: '#c9c2b8', msBorderOpacity: 55,
  msTitleFont: 'google:Amiri', msTitleSize: 22, msTitleColor: '',
  msTextFont: '', msTextSize: 15, msTextColor: '',
  defaultModels: {
    stt: 'google/gemini-4-neon',
    tts: 'google/gemini-3.8-flash-lite-tts',
    msReader1: '~google/gemini-pro-latest',
    msReader2: 'google/gemini-4-carbon',
    msReader3: 'google/gemini-3.1-flash-lite',
    msAuditor: 'google/gemini-4-argon',
    pageReader: 'google/gemini-4-neon',
    embedding: 'baai/bge-m3',
    image: 'openai/gpt-5.4-image-2'
  },
  textSize: 19,
  providers: {
    claude: '',
    google: '',
    deepseek: '',
    openai: '',
    openrouter: ''
  },
  modelParams: {
    systemPrompt: `أنت "المغني"، باحث تراثي وعالم فقهي رقمي دقيق متصل بالمكتبة الشاملة الكاملة. استند بدقة إلى النصوص الموثقة من كتب التراث، واذكر اسم الكتاب، والمؤلف، والجزء والصفحة بدقة مع الالتزام بالحياد العلمي والأمانة في النقل.`,
    temperature: 0.2,
    topK: 40,
    repPenalty: 1.1,
    maxTokens: 65536,
    contextTokens: 1048576,
    customGeneration: false
  }
};

let currentSettings = { ...DEFAULT_SETTINGS };

// ===== بوابة مجلد الحفظ الآمن عند أول تنصيب =====
async function checkWorkspaceGate() {
  try {
    const res = await fetch('/api/workspace/status');
    const data = await res.json();
    if (data && data.required) {
      const gate = document.getElementById('workspaceGate');
      if (gate) gate.style.display = 'flex';
      _watchWorkspaceGate();
    }
  } catch (e) { /* خادم قديم بلا هذه الخاصية */ }
}

function _watchWorkspaceGate() {
  // بوابة ظاهرة على صفحة قديمة (خادم أُعيد تشغيله وقام مُهيأً أثناء
  // الانتظار) لا تبقى ميتة: متى قام الخادم بالمجلد المحفوظ أعدنا
  // التحميل من أنفسنا إلى التطبيق الكامل.
  if (window.__wsGateWatch) return;
  window.__wsGateWatch = setInterval(async () => {
    try {
      const st = await (await fetch('/api/workspace/status')).json();
      if (st && st.configured) {
        clearInterval(window.__wsGateWatch);
        location.reload();
      }
    } catch (e) { /* خادم ما زال يعيد التشغيل */ }
  }, 5000);
}

function _workspaceBusy(busy, text) {
  const pick = document.getElementById('workspacePickBtn');
  const set = document.getElementById('workspaceSetBtn');
  const msg = document.getElementById('workspaceGateMsg');
  if (pick) { pick.disabled = busy; pick.style.opacity = busy ? .55 : ''; }
  if (set) { set.disabled = busy; set.style.opacity = busy ? .55 : ''; }
  if (msg && text !== undefined) { msg.style.color = '#5b4a2f'; msg.textContent = text; }
}

async function _workspaceSaved(data) {
  const msg = document.getElementById('workspaceGateMsg');
  const input = document.getElementById('workspacePathInput');
  if (input && data && data.path) input.value = data.path;
  if (msg) { msg.style.color = '#166534'; msg.textContent = `حُفظ المجلد: ${data?.path || ''} — يُعاد تشغيل المغني الآن...`; }
  // لا تُعد التحميل إلا من خادم جديد فعلًا (بصمة إقلاع مختلفة وبالمسار
  // المحفوظ نفسه)؛ قراءة الجاهزية من الخادم القديم قبل موته كانت تحمل
  // الصفحة في فجوة إعادة التشغيل فتعلق على شاشة الانتظار. الصبر هنا
  // مقصود: أول إقلاع بعد حفظ المجلد قد يطول دقائق (استيراد المكتبات
  // وإحماء جسر الشاملة)، فلا استسلام مبكر ولا إعادة تحميل في الفراغ.
  const bootBefore = window.__workspaceBootBefore || '';
  for (let i = 0; i < 240; i++) {
    await new Promise(r => setTimeout(r, 1000));
    try {
      const res = await fetch('/api/workspace/status');
      const st = await res.json();
      if (st && st.configured && st.boot && st.boot !== bootBefore
          && (!data?.path || st.path === data.path)) {
        location.reload();
        return true;
      }
    } catch (e) { /* يُعاد التشغيل */ }
    if (msg && i > 0 && i % 20 === 0) {
      msg.style.color = '#5b4a2f';
      msg.textContent = `حُفظ المجلد: ${data?.path || ''} — ما زال المغني يُعيد الإقلاع (${i} ثانية)... أول إقلاع قد يستغرق بضع دقائق، لا تغلق التطبيق.`;
    }
  }
  _workspaceBusy(false);
  if (msg) {
    msg.style.color = '#991b1b';
    msg.textContent = 'تأخرت عودة المغني أكثر من المعتاد. مجلدك محفوظ؛ أغلق التطبيق وافتحه من جديد وستدخل عليه مباشرة.';
  }
  return false;
}

async function _captureBootBefore() {
  try {
    const st = await (await fetch('/api/workspace/status')).json();
    window.__workspaceBootBefore = st.boot || '';
  } catch (e) { window.__workspaceBootBefore = ''; }
}

function _pickFolderViaHost(promptText) {
  // حوار نظامي تملكه نافذة التطبيق نفسها (ويندوز WebView2 / ماك
  // WKWebView): يظهر أمامها فورًا وبتركيز صحيح. يعيد null عند غياب
  // الجسر (متصفح عادي) فيُستخدم منتقي الخادم احتياطًا، و'' عند
  // إلغاء المستخدم. منتقي الخادم القديم (عملية Tk فرعية بلا نافذة
  // مالكة) كان ينفتح خلف نافذة التطبيق فيُحسب تعليقًا.
  if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.almoghni) {
    return chooseNativeFolder(promptText);
  }
  if (window.chrome && window.chrome.webview && typeof window.chrome.webview.postMessage === 'function') {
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
    });
  }
  return Promise.resolve(null);
}

function _workspacePicked(path) {
  const msg = document.getElementById('workspaceGateMsg');
  const input = document.getElementById('workspacePathInput');
  // اختيار فقط: لا حفظ ولا إنشاء قبل تأكيد المستخدم صراحة
  if (input && path) input.value = path;
  _workspaceBusy(false);
  if (msg) {
    msg.style.color = '#166534';
    msg.textContent = `المجلد المختار: ${path} — راجعه ثم اضغط «حفظ المجلد» للتأكيد. لن يُنشأ أي مجلد ولن يُحفظ شيء قبل التأكيد.`;
  }
  document.getElementById('workspaceSetBtn')?.focus();
}

async function pickWorkspaceFolder() {
  const msg = document.getElementById('workspaceGateMsg');
  _workspaceBusy(true, 'افتح نافذة اختيار المجلد الظاهرة أمامك وحدّد المجلد ثم اضغط موافق...');
  try {
    const hosted = await _pickFolderViaHost('اختر مجلد الحفظ الآمن لأعمال المغني');
    if (hosted !== null) {
      if (!hosted) throw new Error('أُلغي الاختيار أو تعذّر فتح نافذة المجلدات');
      _workspacePicked(hosted);
      return;
    }
    const res = await fetch('/api/workspace/pick', { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'تعذر اختيار المجلد');
    _workspacePicked(data.path);
  } catch (err) {
    _workspaceBusy(false);
    if (msg) { msg.style.color = '#991b1b'; msg.textContent = err.message; }
  }
}

async function setWorkspaceFolderManual() {
  const input = document.getElementById('workspacePathInput');
  const msg = document.getElementById('workspaceGateMsg');
  const path = (input?.value || '').trim();
  if (!path) { if (msg) msg.textContent = 'اكتب مسار المجلد أولًا'; return; }
  await _captureBootBefore();
  _workspaceBusy(true, 'جارٍ حفظ المجلد...');
  let data = null;
  try {
    const res = await fetch('/api/workspace/set', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path })
    });
    data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'تعذّر حفظ المجلد');
  } catch (err) {
    if (data === null) {
      // ضاع الاتصال في لحظة إعادة التشغيل نفسها: الحفظ قد يكون وصل
      // الخادم وردّه لم يصلنا. لا نحكم بالفشل قبل مطاردة الخادم
      // الجديد بالمسار نفسه حتى يقوم أو تنفد المهلة.
      await _workspaceSaved({ path });
      return;
    }
    _workspaceBusy(false);
    if (msg) {
      msg.style.color = '#991b1b';
      msg.textContent = (err && err.name === 'TypeError')
        ? 'تعذّر الاتصال بخادم المغني في هذه اللحظة — انتظر ثواني ثم حاول مجددًا.'
        : (err.message || 'تعذّر حفظ المجلد');
    }
    return;
  }
  await _workspaceSaved(data);
}

async function refreshWorkspacePathLabel() {
  const el = document.getElementById('workspaceCurrentPath');
  if (!el) return;
  try {
    const res = await fetch('/api/workspace/status');
    const data = await res.json();
    el.textContent = data.path || 'غير محدد بعد';
  } catch (e) { el.textContent = ''; }
}

async function changeWorkspaceFolder() {
  const confirmed = await showConfirmDialog({
    title: 'تغيير مجلد الحفظ الآمن',
    message: 'سيُعاد تشغيل المغني ثم يطلب منك تحديد مجلد الحفظ من جديد. بيانات المجلد الحالي لا تُحذف، وإن أعدت تحديده عادت أعماله كاملة.',
    confirmText: 'نعم، تغيير المجلد',
    cancelText: 'إلغاء',
    icon: 'folder-open'
  });
  if (!confirmed) return;
  await _captureBootBefore();
  try {
    const res = await fetch('/api/workspace/reset', { method: 'POST' });
    if (!res.ok) throw new Error('تعذر بدء التغيير');
    showToast('يُعاد التشغيل الآن لتحديد المجلد الجديد — قد يستغرق أول إقلاع بضع دقائق');
    // صبر حتى خادم جديد فعلًا يطلب التحديد؛ لا إعادة تحميل في الفراغ.
    for (let i = 0; i < 240; i++) {
      await new Promise(r => setTimeout(r, 1000));
      try {
        const st = await (await fetch('/api/workspace/status')).json();
        if (st && st.required && st.boot
            && st.boot !== window.__workspaceBootBefore) {
          location.reload();
          return;
        }
      } catch (e) { /* يُعاد التشغيل */ }
    }
    showToast('تأخرت عودة المغني؛ أغلق التطبيق وافتحه وسيطلب منك تحديد المجلد');
  } catch (err) {
    showToast(err.message);
  }
}

// تهيئة التطبيق عند اكتمال تحميل الصفحة
document.addEventListener('DOMContentLoaded', () => {
  checkWorkspaceGate();
  refreshWorkspacePathLabel();
  loadSettings();
  initTheme();
  applyVisualLab();
  initThemeSelects();
  setupEventListeners();
  initFontSystem();

  // استعادة التبويب النشط من الـ URL hash أو التخزين المحلي (البوابة الافتراضية: مهندس المشاريع 1.10.995)
  const hashTab = (window.location.hash || '').replace('#', '');
  const savedTab = hashTab || localStorage.getItem(STORAGE_KEYS.ACTIVE_TAB) || 'projects';
  if (['projects', 'search', 'chat', 'agents', 'manuscripts', 'providers', 'tools', 'archive', 'compare', 'reading', 'designs'].includes(savedTab)) {
    switchMainTab(savedTab);
  } else {
    switchMainTab('projects');
  }
});

// =============================================================================
// إدارة التبويبات الرئيسية (Main Navigation Tabs)
// =============================================================================
function switchMainTab(tabName) {
  if (tabName === 'members' && !document.body.classList.contains('is-admin')) return;
  // إخفاء كافة الألواح
  document.querySelectorAll('.tab-pane').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('.nav-tab-btn').forEach(el => el.classList.remove('active'));

  // تفعيل اللوح المطلوب والزر المقابل
  if (tabName === 'search') {
    document.getElementById('paneSearch').classList.add('active');
    document.getElementById('tabNavSearch').classList.add('active');
  } else if (tabName === 'chat') {
    document.getElementById('paneChat').classList.add('active');
    document.getElementById('tabNavChat').classList.add('active');
    if (typeof syncChatModelDropdown === 'function') {
      syncChatModelDropdown();
    }
    if (typeof updateChatHybridToggleUI === 'function') {
      updateChatHybridToggleUI();
    }
    if (typeof renderChatAssistantTools === 'function') {
      renderChatAssistantTools();
    }
  } else if (tabName === 'compare') {
    const pane = document.getElementById('paneCompare');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavCompare');
    if (btn) btn.classList.add('active');
    if (typeof initCompareTab === 'function') initCompareTab();
  } else if (tabName === 'agents') {
    document.getElementById('paneAgents').classList.add('active');
    document.getElementById('tabNavAgents').classList.add('active');
    if (typeof renderGroupsTable === 'function') {
      renderGroupsTable();
    }
  } else if (tabName === 'projects') {
    const pane = document.getElementById('paneProjects');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavProjects');
    if (btn) btn.classList.add('active');
    if (typeof initProjectsTab === 'function') {
      initProjectsTab();
    }
  } else if (tabName === 'manuscripts') {
    const pane = document.getElementById('paneManuscripts');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavManuscripts');
    if (btn) btn.classList.add('active');
    if (typeof initManuscriptsTab === 'function') {
      initManuscriptsTab();
    }
  } else if (tabName === 'reading') {
    const pane = document.getElementById('paneReading');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavReading');
    if (btn) btn.classList.add('active');
    if (typeof initReadingTab === 'function') {
      initReadingTab();
    }
  } else if (tabName === 'designs') {
    const pane = document.getElementById('paneDesigns');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavDesigns');
    if (btn) btn.classList.add('active');
    if (typeof initDesignsTab === 'function') {
      initDesignsTab();
    }
  } else if (tabName === 'tools') {
    const pane = document.getElementById('paneTools');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavTools');
    if (btn) btn.classList.add('active');
    if (typeof initToolsTab === 'function') {
      initToolsTab();
    }
  } else if (tabName === 'simat') {
    const pane = document.getElementById('paneSimat');
    if (pane) pane.classList.add('active');
    const btn = document.getElementById('tabNavSimat');
    if (btn) btn.classList.add('active');
    if (typeof initSimatTab === 'function') {
      initSimatTab();
    }
  } else if (tabName === 'providers') {
    document.getElementById('paneProviders').classList.add('active');
    document.getElementById('tabNavProviders').classList.add('active');
  } else if (tabName === 'archive') {
    document.getElementById('paneArchive').classList.add('active');
    document.getElementById('tabNavArchive').classList.add('active');
    if (typeof loadArchiveCenter === 'function') {
      loadArchiveCenter();
    }
  } else if (tabName === 'members') {
    const pane = document.getElementById('paneMembers');
    const btn = document.getElementById('tabNavMembers');
    if (pane) pane.classList.add('active');
    if (btn) btn.classList.add('active');
    if (typeof loadMembersPanel === 'function') loadMembersPanel();
  }

  localStorage.setItem(STORAGE_KEYS.ACTIVE_TAB, tabName);
}

// =============================================================================
// السمات البصرية وتبديل الألوان (Claude Theme & Fonts)
// =============================================================================
const THEME_ORDER = ['sand', 'ink', 'oasis', 'silk', 'charcoal', 'marine', 'north-sand', 'lilac', 'marshmallow'];
const THEME_META = {
  sand: { label: 'الرملي', icon: 'sun' },
  ink: { label: 'الحبر', icon: 'square' },
  oasis: { label: 'الواحة', icon: 'leaf' },
  silk: { label: 'الحرير', icon: 'sparkles' },
  charcoal: { label: 'الفحمي', icon: 'gem' },
  marine: { label: 'البحري', icon: 'waves' },
  'north-sand': { label: 'رمال الشمال', icon: 'sun-medium' },
  lilac: { label: 'ليلك', icon: 'flower-2' },
  marshmallow: { label: 'مارشملو', icon: 'candy' },
};

function normalizeTheme(preset) {
  const map = {
    sand: 'sand',
    ink: 'ink',
    oasis: 'oasis',
    silk: 'silk',
    charcoal: 'charcoal',
    marine: 'marine',
    'north-sand': 'north-sand',
    lilac: 'lilac',
    marshmallow: 'marshmallow',
    light: 'sand',
    'claude-warm': 'sand',
    dark: 'ink',
    'claude-dark': 'ink',
    manuscript: 'oasis',
  };
  return map[preset] || 'sand';
}

function cloneVisualData(value) {
  try { return JSON.parse(JSON.stringify(value)); } catch (e) { return value; }
}

function listSavedVisualThemes() {
  if (!Array.isArray(currentSettings.savedVisualThemes)) currentSettings.savedVisualThemes = [];
  return currentSettings.savedVisualThemes;
}

function findSavedVisualTheme(id) {
  return listSavedVisualThemes().find((item) => item && item.id === id) || null;
}

function themeCycleIds() {
  return THEME_ORDER.concat(listSavedVisualThemes().map((item) => item.id).filter(Boolean));
}

function snapshotVisualFonts() {
  return {
    heading: currentSettings.fontHeading || '',
    subheading: currentSettings.fontSubheading || '',
    tabs: currentSettings.fontTabs || '',
    tabsSize: tabsFontSize(),
    app: currentSettings.fontApp || '',
    reading: currentSettings.fontReading || '',
  };
}

function applyVisualFonts(fonts) {
  if (!fonts || typeof fonts !== 'object') return;
  if (fonts.heading) currentSettings.fontHeading = fonts.heading;
  if (fonts.subheading) currentSettings.fontSubheading = fonts.subheading;
  if (fonts.tabs) currentSettings.fontTabs = fonts.tabs;
  if (fonts.tabsSize) currentSettings.fontTabsSize = tabsFontSizeValue(fonts.tabsSize);
  if (fonts.app) currentSettings.fontApp = fonts.app;
  if (fonts.reading) currentSettings.fontReading = fonts.reading;
  if (typeof populateFontSelects === 'function') populateFontSelects();
  if (typeof applyFontRoles === 'function') applyFontRoles();
}

function fillSavedThemeOptions() {
  const select = document.getElementById('themePresetSelect');
  if (!select) return;
  const previous = select.value;
  select.querySelectorAll('option[data-saved-theme], optgroup[data-saved-themes]').forEach((el) => el.remove());
  const saved = listSavedVisualThemes();
  if (saved.length) {
    const group = document.createElement('optgroup');
    group.label = 'قوالب محفوظة';
    group.dataset.savedThemes = '1';
    saved.forEach((item) => {
      if (!item || !item.id) return;
      const option = document.createElement('option');
      option.value = item.id;
      option.textContent = item.name || 'قالب محفوظ';
      option.dataset.savedTheme = '1';
      group.appendChild(option);
    });
    select.appendChild(group);
  }
  const current = currentSettings.activeThemeId || previous || currentSettings.themePreset;
  if ([...select.options].some((opt) => opt.value === current)) select.value = current;
  select.dispatchEvent(new CustomEvent('theme-select-sync'));
}

function currentThemeLabel(id) {
  const saved = findSavedVisualTheme(id);
  if (saved) return saved.name || 'قالب محفوظ';
  const meta = THEME_META[normalizeTheme(id)];
  return meta ? meta.label : 'الرملي';
}

function initTheme() {
  fillSavedThemeOptions();
  const storedId = localStorage.getItem(STORAGE_KEYS.THEME) || currentSettings.activeThemeId || currentSettings.themePreset || 'sand';
  applyVisualThemePreset(storedId, { silent: true, keepLab: true });

  const savedSize = localStorage.getItem(STORAGE_KEYS.FONT_SIZE) || 19;
  updateTextSize(savedSize, false);
}

function toggleTheme() {
  const order = themeCycleIds();
  const current = currentSettings.activeThemeId
    || localStorage.getItem(STORAGE_KEYS.THEME)
    || normalizeTheme(document.documentElement.getAttribute('data-theme'));
  const index = order.indexOf(current);
  const next = order[(index < 0 ? 0 : index + 1) % order.length];
  applyVisualThemePreset(next);
}

function updateThemeIcon(theme) {
  const btn = document.getElementById('themeToggleBtn');
  if (!btn) return;
  const saved = findSavedVisualTheme(theme);
  const meta = THEME_META[normalizeTheme(theme)];
  const icon = saved ? 'palette' : (meta && meta.icon) || 'sun';
  const label = currentThemeLabel(theme);
  btn.innerHTML = `<i data-lucide="${icon}" class="icon" id="themeIconSun" aria-hidden="true"></i>`;
  btn.title = `الثيم الحالي: ${label} — انقر للتبديل`;
  if (typeof window.refreshLucideIcons === 'function') {
    window.refreshLucideIcons();
  } else if (window.lucide && typeof lucide.createIcons === 'function') {
    lucide.createIcons({ attrs: { 'stroke-width': 1.75, class: 'icon' } });
  }
}

function applyNamedThemePackage(baseTheme, lab, options = {}) {
  const theme = normalizeTheme(baseTheme);
  ['--bg-canvas', '--bg-surface', '--accent-clay'].forEach((name) => {
    document.documentElement.style.removeProperty(name);
  });
  document.documentElement.setAttribute('data-theme', theme);
  currentSettings.themePreset = theme;
  if (!options.keepLab) {
    currentSettings.visualLab = lab ? cloneVisualData(lab) : null;
    applyManuscriptsFromLab(currentSettings.visualLab);
  }
  if (typeof applyVisualLab === 'function') applyVisualLab();
  if (!options.keepLab) {
    if (currentSettings.visualLab) writeVisualLabForm(currentSettings.visualLab);
    else if (typeof seedVisualLabForm === 'function') seedVisualLabForm();
  }
}

function applyVisualThemePreset(preset, options = {}) {
  const saved = findSavedVisualTheme(preset);
  const id = saved ? saved.id : normalizeTheme(preset);
  if (saved) {
    applyNamedThemePackage(saved.themePreset, saved.visualLab, options);
    if (!options.keepLab) {
      applyVisualFonts(saved.fonts);
      if (saved.textSize) updateTextSize(saved.textSize, true);
    }
  } else {
    applyNamedThemePackage(id, null, options);
  }
  currentSettings.activeThemeId = id;
  localStorage.setItem(STORAGE_KEYS.THEME, id);
  fillSavedThemeOptions();
  const select = document.getElementById('themePresetSelect');
  if (select && select.value !== id) select.value = id;
  if (select) select.dispatchEvent(new CustomEvent('theme-select-sync'));
  updateThemeIcon(id);
  if (!options.keepLab) persistFontSettings();
  if (!options.silent && typeof showToast === 'function') {
    showToast(`تم التبديل إلى ثيم ${currentThemeLabel(id)}`);
  }
}

function initThemeSelects() {
  if (window.__themeSelectsReady) return;
  window.__themeSelectsReady = true;

  const menu = document.createElement('div');
  menu.className = 'theme-select-menu';
  menu.hidden = true;
  menu.setAttribute('role', 'listbox');
  document.body.appendChild(menu);

  let openSelect = null;
  let activeIndex = -1;

  function hookSelectSync() {
    ['value', 'selectedIndex'].forEach((prop) => {
      const desc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, prop);
      if (!desc || !desc.set || desc.set.__themeWrapped) return;
      const wrapped = function (next) {
        desc.set.call(this, next);
        this.dispatchEvent(new CustomEvent('theme-select-sync'));
      };
      wrapped.__themeWrapped = true;
      Object.defineProperty(HTMLSelectElement.prototype, prop, {
        get: desc.get,
        set: wrapped,
        configurable: true,
      });
    });
  }

  function optionButtons() {
    return [...menu.querySelectorAll('.theme-select-option:not(:disabled)')];
  }

  function closeMenu() {
    menu.hidden = true;
    menu.replaceChildren();
    menu.style.width = '';
    menu.style.minWidth = '';
    menu.style.top = '';
    menu.style.left = '';
    if (openSelect) {
      const wrap = openSelect.closest('.theme-select');
      if (wrap) wrap.classList.remove('is-open');
      const trigger = wrap && wrap.querySelector('.theme-select-trigger');
      if (trigger) trigger.setAttribute('aria-expanded', 'false');
    }
    openSelect = null;
    activeIndex = -1;
    if (typeof hideModelHoverCard === 'function') hideModelHoverCard();
  }

  function syncLabel(select) {
    const wrap = select.closest('.theme-select');
    if (!wrap) return;
    const label = wrap.querySelector('.theme-select-label');
    const trigger = wrap.querySelector('.theme-select-trigger');
    const selected = select.selectedOptions[0];
    if (label) {
      label.textContent = selected ? selected.textContent.trim() : '';
      const stack = selected && selected.dataset.fontStack;
      if (stack) label.style.setProperty('font-family', stack, 'important');
      else label.style.removeProperty('font-family');
    }
    if (trigger) trigger.disabled = select.disabled;
  }

  function menuZFor(el) {
    let z = 101500;
    for (let n = el; n && n !== document.documentElement; n = n.parentElement) {
      const num = parseInt(getComputedStyle(n).zIndex, 10);
      if (Number.isFinite(num) && num > z) z = num;
    }
    return z + 20;
  }
  function placeMenu(trigger) {
    const rect = trigger.getBoundingClientRect();
    menu.style.setProperty('z-index', String(menuZFor(trigger)), 'important');
    menu.style.width = 'max-content';
    menu.style.minWidth = Math.max(rect.width, 160) + 'px';
    menu.style.maxWidth = 'min(440px, calc(100vw - 16px))';
    menu.hidden = false;
    const width = Math.min(menu.offsetWidth, window.innerWidth - 16);
    menu.style.width = width + 'px';
    const height = Math.min(menu.scrollHeight, 360);
    const spaceBelow = window.innerHeight - rect.bottom;
    const top = spaceBelow < height + 12 && rect.top > height
      ? rect.top - height - 6
      : rect.bottom + 6;
    const left = Math.min(Math.max(8, rect.left), window.innerWidth - width - 8);
    menu.style.top = Math.max(8, top) + 'px';
    menu.style.left = left + 'px';
  }

  function paintMenu(select) {
    menu.replaceChildren();
    const addOption = (option) => {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'theme-select-option';
      item.textContent = option.textContent.trim() || option.value;
      if (option.dataset.fontStack) {
        item.style.setProperty('font-family', option.dataset.fontStack, 'important');
      }
      item.disabled = option.disabled;
      item.setAttribute('role', 'option');
      if (option.selected) item.classList.add('is-selected');
      if (select.dataset.modelPicker === '1' && option.value) {
        item.dataset.modelId = option.value;
        item.dataset.modelName = option.textContent.trim();
      }
      item.addEventListener('click', () => {
        if (option.disabled) return;
        const changed = select.value !== option.value;
        select.value = option.value;
        if (changed) select.dispatchEvent(new Event('change', { bubbles: true }));
        closeMenu();
      });
      if (select.id === 'themePresetSelect' && option.dataset.savedTheme === '1' && !option.disabled) {
        const row = document.createElement('div');
        row.className = 'theme-select-row';
        row.appendChild(item);
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'theme-select-delete';
        del.textContent = '🗑';
        del.title = `حذف النمط «${option.textContent.trim()}»`;
        del.setAttribute('aria-label', del.title);
        del.addEventListener('click', (event) => {
          event.stopPropagation();
          closeMenu();
          if (typeof deleteSavedVisualTheme === 'function') deleteSavedVisualTheme(option.value);
        });
        row.appendChild(del);
        menu.appendChild(row);
        return;
      }
      menu.appendChild(item);
    };
    [...select.children].forEach((node) => {
      if (node.tagName === 'OPTGROUP') {
        const title = document.createElement('div');
        title.className = 'theme-select-group';
        title.textContent = node.label;
        menu.appendChild(title);
        [...node.children].forEach(addOption);
      } else if (node.tagName === 'OPTION') {
        addOption(node);
      }
    });
  }

  function openMenu(select) {
    if (select.disabled) return;
    if (openSelect === select && !menu.hidden) {
      closeMenu();
      return;
    }
    closeMenu();
    openSelect = select;
    const wrap = select.closest('.theme-select');
    const trigger = wrap.querySelector('.theme-select-trigger');
    wrap.classList.add('is-open');
    trigger.setAttribute('aria-expanded', 'true');
    paintMenu(select);
    placeMenu(trigger);
    const buttons = optionButtons();
    const current = menu.querySelector('.theme-select-option.is-selected');
    activeIndex = current ? buttons.indexOf(current) : 0;
    if (buttons[activeIndex]) buttons[activeIndex].classList.add('is-active');
  }

  function moveActive(step) {
    const buttons = optionButtons();
    if (!buttons.length) return;
    if (buttons[activeIndex]) buttons[activeIndex].classList.remove('is-active');
    activeIndex = (activeIndex + step + buttons.length) % buttons.length;
    buttons[activeIndex].classList.add('is-active');
    buttons[activeIndex].scrollIntoView({ block: 'nearest' });
  }

  function enhanceSelect(select) {
    if (!select || select.dataset.themeSelect === '1') return;
    if (select.multiple || select.size > 1 || select.hidden) return;
    const inline = select.getAttribute('style') || '';
    if (/display\s*:\s*none/i.test(inline)) return;
    select.dataset.themeSelect = '1';

    const wrap = document.createElement('div');
    wrap.className = 'theme-select';
    const fluid = select.classList.contains('form-select')
      || select.classList.contains('form-select-sm')
      || select.classList.contains('chat-graph-kind-fixed')
      || select.classList.contains('chat-echart-kind-fixed')
      || select.classList.contains('chat-islamap-kind-fixed')
      || /width\s*:\s*100%/i.test(inline);
    if (fluid) wrap.classList.add('is-fluid');

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'theme-select-trigger';
    trigger.setAttribute('aria-haspopup', 'listbox');
    trigger.setAttribute('aria-expanded', 'false');
    const label = document.createElement('span');
    label.className = 'theme-select-label';
    const chevron = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    chevron.setAttribute('viewBox', '0 0 24 24');
    chevron.setAttribute('class', 'theme-select-chevron');
    chevron.setAttribute('aria-hidden', 'true');
    chevron.innerHTML = '<path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>';
    trigger.append(label, chevron);

    select.classList.add('theme-select-native');
    select.tabIndex = -1;
    select.parentNode.insertBefore(wrap, select);
    wrap.append(trigger, select);
    syncLabel(select);

    trigger.addEventListener('click', () => openMenu(select));
    trigger.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        event.stopPropagation();
        if (menu.hidden || openSelect !== select) openMenu(select);
        else moveActive(event.key === 'ArrowDown' ? 1 : -1);
      } else if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        event.stopPropagation();
        if (menu.hidden || openSelect !== select) openMenu(select);
        else {
          const buttons = optionButtons();
          if (buttons[activeIndex]) buttons[activeIndex].click();
        }
      } else if (event.key === 'Escape') {
        closeMenu();
      }
    });
    select.addEventListener('theme-select-sync', () => syncLabel(select));
    select.addEventListener('change', () => syncLabel(select));
    select.addEventListener('focus', () => trigger.focus());

    const observer = new MutationObserver(() => {
      syncLabel(select);
      if (openSelect === select) paintMenu(select);
    });
    observer.observe(select, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'label'] });
  }

  hookSelectSync();
  document.querySelectorAll('select').forEach(enhanceSelect);
  new MutationObserver((records) => {
    records.forEach((record) => {
      record.addedNodes.forEach((node) => {
        if (node.nodeType !== 1) return;
        if (node.matches && node.matches('select')) enhanceSelect(node);
        if (node.querySelectorAll) node.querySelectorAll('select').forEach(enhanceSelect);
      });
    });
  }).observe(document.body, { childList: true, subtree: true });

  document.addEventListener('click', (event) => {
    if (!openSelect) return;
    const wrap = openSelect.closest('.theme-select');
    if (wrap.contains(event.target) || menu.contains(event.target)) return;
    closeMenu();
  });
  document.addEventListener('keydown', (event) => {
    if (!openSelect || menu.hidden) return;
    if (event.key === 'Escape') closeMenu();
  });
  window.addEventListener('resize', closeMenu);
  window.addEventListener('scroll', (event) => {
    if (menu.contains(event.target)) return;
    closeMenu();
  }, true);
}

/* خطوط القرآن الكريم برواياتها (مجمع الملك فهد KFGQPC) — ملفات مدمجة
   في التطبيق تحت static/fonts/quran، وتتصدر قوائم الخطوط قبل خطوط
   جوجل. الاسم الداخلي (family) مأخوذ من جدول الاسم داخل كل ملف،
   والوزن المتاح فعليًا لكل خط هو ما في حقل weights. */
const QURAN_FONT_CATALOG = [
  { family: 'KFGQPC Hafs V3', label: 'حفص عن عاصم', file: 'hafs.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Nastaleeq', label: 'حفص عن عاصم – نستعليق', file: 'hafs-nastaliq.otf', format: 'opentype', weights: '400' },
  { family: 'KFGQPC Warsh V3', label: 'ورش عن نافع المدني', file: 'warsh.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Qalun V3', label: 'قالون عن نافع المدني', file: 'qalun.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Shubah V3', label: 'شعبة عن عاصم الكوفي', file: 'shubah.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Bazzi V3', label: 'البزي عن ابن كثير المكي', file: 'bazzi.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Susi V3', label: 'السوسي عن أبي عمرو البصري', file: 'susi.ttf', format: 'truetype', weights: '400' },
  { family: 'KFGQPC Douri Uthmanic Script', label: 'الدوري عن أبي عمرو البصري', file: 'duri.ttf', format: 'truetype', weights: '400' },
];
window.QURAN_FONT_CATALOG = QURAN_FONT_CATALOG;

const GOOGLE_FONT_CATALOG = [
  { family: 'Amiri', label: 'أميري', weights: '400;700', generic: 'serif' },
  { family: 'Amiri Quran', label: 'أميري قرآن', weights: '400', generic: 'serif' },
  { family: 'Noto Naskh Arabic', label: 'نوتو نسخ', weights: '400;500;600;700', generic: 'serif' },
  { family: 'Noto Sans Arabic', label: 'نوتو سانس', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Noto Kufi Arabic', label: 'نوتو كوفي', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Scheherazade New', label: 'شهرزاد', weights: '400;700', generic: 'serif' },
  { family: 'Lateef', label: 'لطيف', weights: '400;700', generic: 'serif' },
  { family: 'Markazi Text', label: 'مركزي', weights: '400;500;600;700', generic: 'serif' },
  { family: 'Aref Ruqaa', label: 'عارف رقعة', weights: '400;700', generic: 'serif' },
  { family: 'Mirza', label: 'ميرزا', weights: '400;500;600;700', generic: 'serif' },
  { family: 'Cairo', label: 'القاهرة', weights: '400;600;700', generic: 'sans-serif' },
  { family: 'Tajawal', label: 'تجوال', weights: '400;500;700', generic: 'sans-serif' },
  { family: 'Almarai', label: 'المراعي', weights: '400;700', generic: 'sans-serif' },
  { family: 'IBM Plex Sans Arabic', label: 'آي بي إم بليكس', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Readex Pro', label: 'ريدكس', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'El Messiri', label: 'المسيري', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Changa', label: 'تشانغا', weights: '400;600;700', generic: 'sans-serif' },
  { family: 'Mada', label: 'مدى', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Harmattan', label: 'هرمتان', weights: '400;700', generic: 'sans-serif' },
  { family: 'Kufam', label: 'كوفام', weights: '400;600;700', generic: 'sans-serif' },
  { family: 'Reem Kufi', label: 'ريم كوفي', weights: '400;600;700', generic: 'sans-serif' },
  { family: 'Lemonada', label: 'ليمونادة', weights: '400;600;700', generic: 'sans-serif' },
  { family: 'Rubik', label: 'روبيك', weights: '400;500;600;700', generic: 'sans-serif' },
  { family: 'Lalezar', label: 'لاله‌زار', weights: '400', generic: 'serif' },
  { family: 'Rakkas', label: 'رقّاص', weights: '400', generic: 'serif' },
  { family: 'Katibeh', label: 'كتيبة', weights: '400', generic: 'serif' },
];

const FONT_ROLE_FIELDS = {
  tabs: { key: 'fontTabs', selectId: 'fontTabsSelect', previewId: 'fontTabsPreview' },
  heading: { key: 'fontHeading', selectId: 'fontHeadingSelect', previewId: 'fontHeadingPreview' },
  subheading: { key: 'fontSubheading', selectId: 'fontSubheadingSelect', previewId: 'fontSubheadingPreview' },
  app: { key: 'fontApp', selectId: 'fontAppSelect', previewId: 'fontAppPreview' },
  reading: { key: 'fontReading', selectId: 'fontReadingSelect', previewId: 'fontReadingPreview' },
};

let customFonts = [];
let customFontsReady = false;

function cssFontFamily(name) {
  return `'${String(name).replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`;
}

function stackForFontChoice(choice) {
  if (!choice || choice === 'system') {
    return "-apple-system, BlinkMacSystemFont, 'Segoe UI', Tahoma, sans-serif";
  }
  if (String(choice).startsWith('google:')) {
    const family = String(choice).slice(7);
    const meta = GOOGLE_FONT_CATALOG.find((font) => font.family === family);
    return `${cssFontFamily(family)}, 'Noto Naskh Arabic', ${meta ? meta.generic : 'serif'}`;
  }
  if (String(choice).startsWith('quran:')) {
    const family = String(choice).slice(6);
    return `${cssFontFamily(family)}, 'Amiri Quran', 'Noto Naskh Arabic', serif`;
  }
  if (String(choice).startsWith('custom:')) {
    const filename = String(choice).slice(7);
    const font = customFonts.find((item) => item.filename === filename);
    const family = font ? font.family : filename.replace(/\.[^.]+$/, '');
    return `${cssFontFamily(family)}, 'Noto Naskh Arabic', serif`;
  }
  return "'Amiri', 'Noto Naskh Arabic', serif";
}

function migrateFontSettings(settings) {
  if (!settings || typeof settings !== 'object') return;
  if (!settings.fontTabs) settings.fontTabs = settings.fontApp || 'google:Amiri';
  if (!settings.fontSubheading) settings.fontSubheading = settings.fontHeading || 'google:Amiri';
  const hasRoles = settings.fontHeading && settings.fontApp && settings.fontReading;
  if (hasRoles) return;
  const legacy = String(settings.fontFamily || '');
  const system = /apple-system|BlinkMacSystemFont/.test(legacy);
  if (!settings.fontHeading) settings.fontHeading = system ? 'system' : 'google:Amiri';
  if (!settings.fontApp) settings.fontApp = system ? 'system' : 'google:Amiri';
  if (!settings.fontReading) settings.fontReading = 'google:Noto Naskh Arabic';
}

function ensureGoogleFontsStylesheet() {
  if (document.getElementById('almoghni-google-fonts') || document.querySelector('link[href*="/static/css/local_fonts.css"]')) return;
  const link = document.createElement('link');
  link.id = 'almoghni-google-fonts';
  link.rel = 'stylesheet';
  link.href = '/static/css/local_fonts.css';
  document.head.appendChild(link);
}

/* تسجيل وجوه خطوط القرآن الكريم المدمجة بكل أوزانها المتاحة */
function ensureQuranFontFaces() {
  if (document.getElementById('almoghni-quran-fonts')) return;
  const style = document.createElement('style');
  style.id = 'almoghni-quran-fonts';
  style.textContent = QURAN_FONT_CATALOG.map((font) => {
    const family = cssFontFamily(font.family);
    return String(font.weights).split(';').map((w) => {
      const weight = parseInt(w, 10) || 400;
      return `@font-face{font-family:${family};src:url('/static/fonts/quran/${font.file}') format('${font.format}');font-weight:${weight};font-style:normal;font-display:swap;}`;
    }).join('\n');
  }).join('\n');
  document.head.appendChild(style);
}

/* مجموعة «خطوط القرآن الكريم» تتصدر أي قائمة خطوط قبل خطوط جوجل */
function appendQuranFontGroup(select) {
  const group = document.createElement('optgroup');
  group.label = 'خطوط القرآن الكريم';
  QURAN_FONT_CATALOG.forEach((font) => {
    const value = `quran:${font.family}`;
    appendFontOption(group, value, font.label, stackForFontChoice(value));
  });
  select.appendChild(group);
}

/* أوزان أي اختيار خط — حتى تُعرض عند اختياره أوزانه هو لا غير */
const FONT_WEIGHT_LABELS = { 100: 'نحيف 100', 200: 'خفيف جدًا 200', 300: 'خفيف 300', 400: 'عادي 400', 500: 'متوسط 500', 600: 'شبه عريض 600', 700: 'عريض 700', 800: 'ثقيل 800', 900: 'أسود 900' };
function fontChoiceWeights(choice) {
  const value = String(choice || '');
  if (!value || value === 'system') return [300, 400, 500, 600, 700, 800];
  if (value.startsWith('google:')) {
    const meta = GOOGLE_FONT_CATALOG.find((font) => font.family === value.slice(7));
    return meta ? meta.weights.split(';').map((w) => parseInt(w, 10)).filter(Boolean) : [400, 700];
  }
  if (value.startsWith('quran:')) {
    const meta = QURAN_FONT_CATALOG.find((font) => font.family === value.slice(6));
    return meta ? meta.weights.split(';').map((w) => parseInt(w, 10)).filter(Boolean) : [400];
  }
  if (value.startsWith('custom:')) {
    const chosen = customFonts.find((font) => font.filename === value.slice(7));
    if (!chosen) return [400];
    const weights = [...new Set(customFonts.filter((font) => font.family === chosen.family).map((font) => parseInt(font.weight, 10) || 400))];
    return weights.sort((a, b) => a - b);
  }
  return [400, 700];
}

function ensureCustomFontFaces() {
  let style = document.getElementById('almoghni-custom-fonts');
  if (!style) {
    style = document.createElement('style');
    style.id = 'almoghni-custom-fonts';
    document.head.appendChild(style);
  }
  style.textContent = customFonts.map((font) => {
    const family = cssFontFamily(font.family);
    const url = String(font.url || '').replace(/'/g, '%27');
    const weight = parseInt(font.weight, 10) || 400;
    // كل ملف يُسجَّل بوزنه الحقيقي تحت اسم عائلته الداخلي، فيجتمع
    // العادي والغامق للعائلة الواحدة (كـ Traditional Arabic) اسمًا
    // واحدًا يطابق ما يعرفه وورد — لا عائلات وهمية بأسماء الملفات
    return `@font-face{font-family:${family};src:url('${url}') format('${font.format || 'truetype'}');font-weight:${weight};font-style:${font.italic ? 'italic' : 'normal'};font-display:swap;}`;
  }).join('\n');
}

function applyFontFamily(font) {
  currentSettings.fontHeading = font && String(font).includes('apple-system') ? 'system' : 'google:Amiri';
  applyFontRoles();
}

function tabsFontSizeValue(value) {
  const size = parseFloat(value);
  return Math.max(12, Math.min(28, Number.isFinite(size) ? size : 16));
}

function tabsFontSize() {
  return tabsFontSizeValue(currentSettings.fontTabsSize);
}

function updateTabsFontSize(size, save = true) {
  currentSettings.fontTabsSize = tabsFontSizeValue(size);
  applyFontRoles();
  if (!save) return;
  persistFontSettings();
  const saved = typeof findSavedVisualTheme === 'function' ? findSavedVisualTheme(currentSettings.activeThemeId) : null;
  if (saved) saved.fonts = snapshotVisualFonts();
}

function applyFontRoles() {
  const root = document.documentElement;
  root.style.setProperty('--font-tabs', stackForFontChoice(currentSettings.fontTabs || currentSettings.fontApp));
  root.style.setProperty('--font-tabs-size', `${tabsFontSize()}px`);
  const tabsSlider = document.getElementById('fontTabsSize');
  const tabsSize = tabsFontSize();
  if (tabsSlider) tabsSlider.value = String(tabsSize);
  const tabsLabel = document.getElementById('fontTabsSizeVal');
  if (tabsLabel) tabsLabel.textContent = `${tabsSize} بكسل`;
  root.style.setProperty('--font-heading', stackForFontChoice(currentSettings.fontHeading));
  root.style.setProperty('--font-subheading', stackForFontChoice(currentSettings.fontSubheading || currentSettings.fontHeading));
  root.style.setProperty('--font-app', stackForFontChoice(currentSettings.fontApp));
  root.style.setProperty('--font-reading', stackForFontChoice(currentSettings.fontReading));
  updateFontPreviews();
  applyChatPrintTypography();
}

function updateFontPreviews() {
  Object.values(FONT_ROLE_FIELDS).forEach((field) => {
    const preview = document.getElementById(field.previewId);
    if (!preview) return;
    preview.style.setProperty('font-family', stackForFontChoice(currentSettings[field.key]), 'important');
    if (field.key === 'fontTabs') preview.style.setProperty('font-size', `${tabsFontSize()}px`, 'important');
  });
}

/* تسمية الخط الخاص: عند اشتراك ملفين في عائلة واحدة يُميَّزان بالنمط */
function customFontLabel(font) {
  const shared = customFonts.filter((f) => f.family === font.family).length > 1;
  if (!shared) return font.family;
  return `${font.family} (${(parseInt(font.weight, 10) >= 600) ? 'غامق' : 'عادي'})`;
}

function appendFontOption(parent, value, label, stack) {
  const option = document.createElement('option');
  option.value = value;
  option.textContent = label;
  option.dataset.fontStack = stack;
  parent.appendChild(option);
}

function populateFontSelects() {
  Object.values(FONT_ROLE_FIELDS).forEach((field) => {
    const select = document.getElementById(field.selectId);
    if (!select) return;
    const selected = currentSettings[field.key] || select.value;
    select.replaceChildren();

    appendFontOption(select, 'system', 'خط النظام', stackForFontChoice('system'));

    appendQuranFontGroup(select);

    const googleGroup = document.createElement('optgroup');
    googleGroup.label = 'خطوط جوجل';
    GOOGLE_FONT_CATALOG.forEach((font) => {
      const value = `google:${font.family}`;
      appendFontOption(googleGroup, value, font.label, stackForFontChoice(value));
    });
    select.appendChild(googleGroup);

    if (customFonts.length) {
      const customGroup = document.createElement('optgroup');
      customGroup.label = 'خطوط خاصة';
      customFonts.forEach((font) => {
        const value = `custom:${font.filename}`;
        appendFontOption(customGroup, value, customFontLabel(font), stackForFontChoice(value));
      });
      select.appendChild(customGroup);
    }

    const known = [...select.options].some((option) => option.value === selected);
    const waitingForCustom = String(selected).startsWith('custom:') && !customFontsReady;
    if (known) {
      select.value = selected;
    } else if (!waitingForCustom) {
      select.value = field.key === 'fontReading' ? 'google:Noto Naskh Arabic' : 'google:Amiri';
      currentSettings[field.key] = select.value;
    }
    select.dispatchEvent(new CustomEvent('theme-select-sync'));
  });
  updateFontPreviews();
  populatePrintFontSelects();
  populateMsVisual();
}

function persistFontSettings() {
  localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(currentSettings));
}

function handleFontRoleChange(role, value) {
  const field = FONT_ROLE_FIELDS[role];
  if (!field) return;
  currentSettings[field.key] = value;
  persistFontSettings();
  applyFontRoles();
}

/* ================= النماذج الافتراضية =================
   مرجع واحد في «إعدادات المنظومة» تقرأ منه كل المواضع: نسخ الصوت،
   تحويل النص إلى صوت، قراء المخطوطات والمدقق، قارئ الصفحات المصورة،
   ورسم الصور — ولا اختيار نموذج في مواضع الاستعمال بعد اليوم. */
const DEFAULT_MODEL_DEFS = {
  stt: { def: 'google/gemini-4-neon', label: 'نموذج تحويل الصوت إلى نص', selectId: 'dmSttSelect', descId: 'dmSttDesc', group: 'نماذج تقبل الصوت وتخرج نصًا فقط' },
  tts: { def: 'google/gemini-3.8-flash-lite-tts', label: 'نموذج تحويل النص إلى صوت', selectId: 'dmTtsSelect', descId: 'dmTtsDesc', group: 'نماذج تخرج صوتًا فقط' },
  msReader1: { def: '~google/gemini-pro-latest', label: 'القارئ الأول', selectId: 'dmMsReader1Select', descId: 'dmMsReader1Desc', group: 'نماذج رؤية تقرأ الصور فقط' },
  msReader2: { def: 'google/gemini-4-carbon', label: 'القارئ الثاني', selectId: 'dmMsReader2Select', descId: 'dmMsReader2Desc', group: 'نماذج رؤية تقرأ الصور فقط' },
  msReader3: { def: 'google/gemini-3.1-flash-lite', label: 'القارئ الثالث', selectId: 'dmMsReader3Select', descId: 'dmMsReader3Desc', group: 'نماذج رؤية تقرأ الصور فقط' },
  msAuditor: { def: 'google/gemini-4-argon', label: 'المدقق', selectId: 'dmMsAuditorSelect', descId: 'dmMsAuditorDesc', group: 'نماذج رؤية تقرأ الصور فقط' },
  pageReader: { def: 'google/gemini-4-neon', label: 'نموذج قراءة الصفحات المصورة', selectId: 'dmPageReaderSelect', descId: 'dmPageReaderDesc', group: 'نماذج رؤية تقرأ الصور فقط' },
  embedding: { def: 'baai/bge-m3', label: 'نموذج الفهرسة الدلالية', selectId: 'dmEmbeddingSelect', descId: 'dmEmbeddingDesc', group: 'نماذج التضمين (Embeddings) فقط' },
  image: { def: 'openai/gpt-5.4-image-2', label: 'نموذج رسم الصور', selectId: 'dmImageSelect', descId: 'dmImageDesc', group: 'نماذج تخرج صورًا فقط' },
};
/* قيم صورة قديمة بمفاتيح مختصرة تُرحَّل إلى معرّفات OpenRouter الكاملة */
const DM_IMAGE_LEGACY = {
  gpt: 'openai/gpt-image-2.6-sunburst',
  muse: 'meta/muse-image',
  gemini: 'google/gemini-3-pro-image-preview',
  gpt54: 'openai/gpt-5.4-image-2',
};
const DM_FALLBACK_NAMES = {
  'openai/gpt-5.4-image-2': 'GPT-5.4 Image 2',
  'openai/gpt-image-2.6-sunburst': 'GPT Image',
  'meta/muse-image': 'Meta Muse Image',
  'google/gemini-3-pro-image-preview': 'Gemini 3 Pro Image',
  'baai/bge-m3': 'BAAI BGE-M3',
  'google/gemini-4-neon': 'Gemini 4 Neon',
  'google/gemini-3.8-flash-lite-tts': 'Gemini 3.8 Flash Lite TTS',
};

function defaultModel(key) {
  const defs = DEFAULT_MODEL_DEFS[key];
  if (!defs) return '';
  const saved = (currentSettings && currentSettings.defaultModels) || {};
  let value = String(saved[key] || defs.def);
  if (key === 'image' && DM_IMAGE_LEGACY[value]) value = DM_IMAGE_LEGACY[value];
  return value;
}
window.defaultModel = defaultModel;

function dmModelDisplayName(id) {
  const clean = String(id || '').replace(/^~/, '');
  const rec = (window.openrouterModelsList || []).find((m) => m.id === clean);
  if (rec) return rec.name || rec.id;
  return DM_FALLBACK_NAMES[clean] || String(id || '');
}

/* حصر قائمة كل قسم بنوعه في كتالوج OpenRouter (مدخلات/مخرجات النموذج) */
function dmCatalogModels(key) {
  const all = (Array.isArray(window.openrouterModelsList) ? window.openrouterModelsList : []).filter((m) => m && m.id);
  const outs = (m) => (Array.isArray(m.output_modalities) && m.output_modalities.length ? m.output_modalities : ['text']);
  const ins = (m) => (Array.isArray(m.input_modalities) && m.input_modalities.length ? m.input_modalities : ['text']);
  if (key === 'embedding') return all.filter((m) => outs(m).includes('embeddings') || /(^|\/)[^/]*embed|bge|e5-|voyage|instructor|embedding/i.test(m.id));
  if (key === 'image') return all.filter((m) => outs(m).includes('image') && !outs(m).includes('text'));
  if (key === 'tts') return all.filter((m) => outs(m).includes('audio'));
  if (key === 'stt') return all.filter((m) => ins(m).includes('audio') && outs(m).includes('text'));
  if (key === 'msReader1' || key === 'msReader2' || key === 'msReader3' || key === 'msAuditor' || key === 'pageReader') {
    return all.filter((m) => ins(m).includes('image') && outs(m).includes('text'));
  }
  return all.filter((m) => outs(m).includes('text'));
}

function dmUpdateDesc(key) {
  const defs = DEFAULT_MODEL_DEFS[key];
  const el = document.getElementById(defs.descId);
  if (!el) return;
  const id = defaultModel(key);
  const rec = (window.openrouterModelsList || []).find((m) => m.id === String(id).replace(/^~/, ''));
  const plain = (typeof plainModelDescription === 'function') ? plainModelDescription : (t) => String(t || '');
  const desc = rec ? plain(rec.description || '') : '';
  el.textContent = desc ? `${dmModelDisplayName(id)} — ${desc}` : `${dmModelDisplayName(id)} (${id})`;
}

function populateDefaultModelSelects() {
  Object.keys(DEFAULT_MODEL_DEFS).forEach((key) => {
    const defs = DEFAULT_MODEL_DEFS[key];
    const select = document.getElementById(defs.selectId);
    if (!select) return;
    const current = defaultModel(key);
    select.replaceChildren();
    const defGroup = document.createElement('optgroup');
    defGroup.label = 'النموذج الافتراضي';
    const defOpt = document.createElement('option');
    defOpt.value = defs.def;
    defOpt.textContent = `${dmModelDisplayName(defs.def)} — افتراضي`;
    defGroup.appendChild(defOpt);
    select.appendChild(defGroup);
    let models = dmCatalogModels(key);
    if (key !== 'embedding' && key !== 'image' && typeof modelsWithSuggestedFirst === 'function' && models.length) {
      models = modelsWithSuggestedFirst(models, false);
    }
    const seen = new Set([defs.def]);
    const group = document.createElement('optgroup');
    group.label = models.length ? `${defs.group} (${models.length})` : `${defs.group} (تُجلب من كتالوج OpenRouter عند فتح التبويب)`;
    models.forEach((m) => {
      if (seen.has(m.id)) return;
      seen.add(m.id);
      const option = document.createElement('option');
      option.value = m.id;
      option.textContent = m.name || m.id;
      group.appendChild(option);
    });
    select.appendChild(group);
    if (current && !seen.has(current)) {
      const option = document.createElement('option');
      option.value = current;
      option.textContent = `${dmModelDisplayName(current)} (المحفوظ حاليًا)`;
      defGroup.appendChild(option);
    }
    select.value = current;
    dmUpdateDesc(key);
  });
}

async function ensureDefaultModelCatalog() {
  if (!Array.isArray(window.openrouterModelsList) || !window.openrouterModelsList.length) {
    try {
      let apiKey = '';
      try { apiKey = (readProviderKeys() || {}).openrouter || ''; } catch (e) {}
      const res = await fetch(`/api/openrouter/models${apiKey ? '?api_key=' + encodeURIComponent(apiKey) : ''}`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data.models) && data.models.length) window.openrouterModelsList = data.models;
      }
    } catch (e) { /* تبقى القوائم بالافتراضي والمحفوظ */ }
  }
  populateDefaultModelSelects();
}

function handleDefaultModelChange(key, value) {
  if (!DEFAULT_MODEL_DEFS[key] || !value) return;
  currentSettings.defaultModels = { ...(currentSettings.defaultModels || {}), [key]: value };
  persistFontSettings();
  dmUpdateDesc(key);
}

function resetDefaultModel(key) {
  const defs = DEFAULT_MODEL_DEFS[key];
  if (!defs) return;
  currentSettings.defaultModels = { ...(currentSettings.defaultModels || {}), [key]: defs.def };
  persistFontSettings();
  const select = document.getElementById(defs.selectId);
  if (select) select.value = defs.def;
  dmUpdateDesc(key);
  if (typeof showToast === 'function') showToast(`عاد ${defs.label} إلى الافتراضي: ${key === 'image' ? defs.def : dmModelDisplayName(defs.def)}`);
}
window.handleDefaultModelChange = handleDefaultModelChange;
window.resetDefaultModel = resetDefaultModel;
window.populateDefaultModelSelects = populateDefaultModelSelects;

/* تبويب «الطباعة»: خطوط ورقة الطباعة المقسّمة وعرض خطها الفاصل */
const PRINT_FONT_FIELDS = {
  h1: { selectId: 'printH1FontSelect', key: 'printH1Font', sizeKey: 'printH1Size', weightKey: 'printH1Weight', styleKey: 'printH1Style', colorKey: 'printH1Color', previewId: 'printH1Preview', label: 'العناوين الرئيسة' },
  h2: { selectId: 'printH2FontSelect', key: 'printH2Font', sizeKey: 'printH2Size', weightKey: 'printH2Weight', styleKey: 'printH2Style', colorKey: 'printH2Color', previewId: 'printH2Preview', label: 'العناوين الفرعية' },
  body: { selectId: 'printBodyFontSelect', key: 'printBodyFont', sizeKey: 'printBodySize', weightKey: 'printBodyWeight', styleKey: 'printBodyStyle', colorKey: 'printBodyColor', previewId: 'printBodyPreview', label: 'المتن' },
  fn: { selectId: 'printFnFontSelect', key: 'printFnFont', sizeKey: 'printFnSize', weightKey: 'printFnWeight', styleKey: 'printFnStyle', colorKey: 'printFnColor', previewId: 'printFnPreview', label: 'الحاشية' },
  quran: { selectId: 'printQuranFontSelect', key: 'printQuranFont', sizeKey: 'printQuranSize', weightKey: 'printQuranWeight', styleKey: 'printQuranStyle', colorKey: 'printQuranColor', previewId: 'printQuranPreview', label: 'الآيات' },
  hadith: { selectId: 'printHadithFontSelect', key: 'printHadithFont', sizeKey: 'printHadithSize', weightKey: 'printHadithWeight', styleKey: 'printHadithStyle', colorKey: 'printHadithColor', previewId: 'printHadithPreview', label: 'الأحاديث' },
  quote: { selectId: 'printQuoteFontSelect', key: 'printQuoteFont', sizeKey: 'printQuoteSize', weightKey: 'printQuoteWeight', styleKey: 'printQuoteStyle', colorKey: 'printQuoteColor', previewId: 'printQuotePreview', label: 'الأقوال المنقولة نصًا' }
};

/* قائمة وزن كل قسم طباعة لا تعرض إلا أوزان الخط المختار فيه فعلًا */
function syncPrintWeightOptions(field) {
  const weightSelect = document.getElementById(field.weightKey);
  if (!weightSelect) return;
  const weights = fontChoiceWeights(currentSettings[field.key]);
  const current = parseInt(currentSettings[field.weightKey], 10) || 400;
  weightSelect.replaceChildren();
  weights.forEach((w) => {
    const option = document.createElement('option');
    option.value = String(w);
    option.textContent = FONT_WEIGHT_LABELS[w] || `وزن ${w}`;
    weightSelect.appendChild(option);
  });
  const effective = weights.includes(current) ? current : (weights.includes(400) ? 400 : weights[0]);
  weightSelect.value = String(effective);
  currentSettings[field.weightKey] = effective;
  const styleSelect = document.getElementById(field.styleKey);
  if (styleSelect) styleSelect.value = effective >= 600 ? 'bold' : 'normal';
}

function populatePrintFontSelects() {
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    const select = document.getElementById(field.selectId);
    if (!select) return;
    const selected = currentSettings[field.key] || select.value;
    select.replaceChildren();
    appendFontOption(select, 'system', 'خط النظام', stackForFontChoice('system'));
    appendQuranFontGroup(select);
    const googleGroup = document.createElement('optgroup');
    googleGroup.label = 'خطوط جوجل';
    GOOGLE_FONT_CATALOG.forEach((font) => {
      const value = `google:${font.family}`;
      appendFontOption(googleGroup, value, font.label, stackForFontChoice(value));
    });
    select.appendChild(googleGroup);
    if (customFonts.length) {
      const customGroup = document.createElement('optgroup');
      customGroup.label = 'خطوط خاصة';
      customFonts.forEach((font) => {
        const value = `custom:${font.filename}`;
        appendFontOption(customGroup, value, customFontLabel(font), stackForFontChoice(value));
      });
      select.appendChild(customGroup);
    }
    const known = [...select.options].some((option) => option.value === selected);
    const waitingForCustom = String(selected).startsWith('custom:') && !customFontsReady;
    if (known) select.value = selected;
    else if (!waitingForCustom) { select.value = 'google:Amiri'; currentSettings[field.key] = select.value; }
    select.dispatchEvent(new CustomEvent('theme-select-sync'));
    const sizeInput = document.getElementById(field.sizeKey);
    if (sizeInput) sizeInput.value = currentSettings[field.sizeKey];
    syncPrintWeightOptions(field);
    const styleSelect = document.getElementById(field.styleKey);
    if (styleSelect) styleSelect.value = (parseInt(currentSettings[field.weightKey], 10) >= 600) ? 'bold' : 'normal';
    const colorInput = document.getElementById(field.colorKey);
    if (colorInput) colorInput.value = /^#[0-9a-f]{6}$/i.test(currentSettings[field.colorKey] || '') ? currentSettings[field.colorKey] : '#111111';
  });
  const sep = document.getElementById('printSepWidth');
  if (sep) sep.value = String(currentSettings.printSepWidth || 30);
  populatePrintBackground();
  updatePrintPreviews();
}

/* خلفية ورقة الطباعة: صورة خلف نص كل صفحة، بنمط عرض وحجم وشفافية */
function populatePrintBackground() {
  const mode = document.getElementById('printBgMode');
  if (mode) mode.value = currentSettings.printBgMode || 'cover';
  const size = document.getElementById('printBgSize');
  if (size) size.value = String(currentSettings.printBgSize ?? 100);
  const sizeVal = document.getElementById('printBgSizeVal');
  if (sizeVal) sizeVal.textContent = `${toArabicDigits(currentSettings.printBgSize ?? 100)}٪`;
  const opacity = document.getElementById('printBgOpacity');
  if (opacity) opacity.value = String(currentSettings.printBgOpacity ?? 15);
  const opacityVal = document.getElementById('printBgOpacityVal');
  if (opacityVal) opacityVal.textContent = `${toArabicDigits(currentSettings.printBgOpacity ?? 15)}٪`;
  const thumb = document.getElementById('printBgThumb');
  if (thumb) {
    if (currentSettings.printBgUrl) {
      thumb.src = currentSettings.printBgUrl;
      thumb.style.display = 'block';
    } else {
      thumb.removeAttribute('src');
      thumb.style.display = 'none';
    }
  }
  const removeBtn = document.getElementById('printBgRemove');
  if (removeBtn) removeBtn.style.display = currentSettings.printBgUrl ? '' : 'none';
}

function toArabicDigits(value) {
  return String(value).replace(/[0-9]/g, (d) => '٠١٢٣٤٥٦٧٨٩'[+d]);
}

async function uploadPrintBackground(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/print/background', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.url) {
      showToast(apiErrorDetail(data, 'تعذر رفع صورة الخلفية'));
      return;
    }
    currentSettings.printBgUrl = data.url;
    persistFontSettings();
    populatePrintBackground();
    showToast('تم تعيين صورة خلفية ورقة الطباعة');
  } catch (error) {
    showToast('تعذر رفع صورة الخلفية');
  }
}

async function removePrintBackground() {
  try {
    await fetch('/api/print/background', { method: 'DELETE' });
  } catch (error) {}
  currentSettings.printBgUrl = '';
  persistFontSettings();
  populatePrintBackground();
  showToast('تم حذف صورة خلفية ورقة الطباعة');
}

/* الواجهة البصرية لتبويب تحقيق المخطوطات */
function msHex(value, fallback) {
  return /^#[0-9a-f]{6}$/i.test(value || '') ? value : fallback;
}

function applyMsVisual() {
  const pane = document.getElementById('paneManuscripts');
  if (!pane) return;
  const s = currentSettings;
  const mode = s.msBgMode || 'cover';
  const size = Math.max(40, Math.min(250, parseInt(s.msBgSize, 10) || 100));
  const repeat = mode === 'repeat' ? 'repeat' : mode === 'repeat-x' ? 'repeat-x' : mode === 'repeat-y' ? 'repeat-y' : 'no-repeat';
  const bgSize = mode === 'contain' ? 'contain' : (mode === 'cover' ? 'cover' : (mode === 'center' ? 'auto' : size + '%'));
  const image = String(s.msBgUrl || '').trim();
  pane.style.setProperty('--ms-bg-image', image ? `url("${image}")` : 'none');
  pane.style.setProperty('--ms-bg-size', bgSize);
  pane.style.setProperty('--ms-bg-repeat', repeat);
  pane.style.setProperty('--ms-bg-zoom', String(size / 100));
  pane.style.setProperty('--ms-bg-opacity', image ? String((parseInt(s.msBgOpacity, 10) || 0) / 100) : '0');
  pane.style.setProperty('--ms-bg-blur', `${Math.max(0, Math.min(24, parseInt(s.msBgBlur, 10) || 0))}px`);
  pane.style.setProperty('--ms-title-font', stackForFontChoice(s.msTitleFont || 'google:Amiri'));
  pane.style.setProperty('--ms-title-size', `${Math.max(14, Math.min(40, parseInt(s.msTitleSize, 10) || 22))}px`);
  const textFont = s.msTextFont ? stackForFontChoice(s.msTextFont) : '';
  pane.style.setProperty('--ms-text-size', `${Math.max(12, Math.min(28, parseInt(s.msTextSize, 10) || 15))}px`);
  if (textFont) pane.style.setProperty('--ms-text-font', textFont);
  else pane.style.removeProperty('--ms-text-font');
  const textColor = msHex(s.msTextColor, '');
  if (textColor) pane.style.setProperty('--ms-text-color', textColor);
  else pane.style.removeProperty('--ms-text-color');
  const titleColor = msHex(s.msTitleColor, '');
  if (titleColor) pane.style.setProperty('--ms-title-color', titleColor);
  else pane.style.removeProperty('--ms-title-color');
  const preview = document.getElementById('msTitlePreview');
  if (preview) {
    preview.style.setProperty('font-family', stackForFontChoice(s.msTitleFont || 'google:Amiri'), 'important');
    preview.style.setProperty('font-size', pane.style.getPropertyValue('--ms-title-size'), 'important');
    preview.style.setProperty('color', titleColor || textColor || '', 'important');
  }
  const textPreview = document.getElementById('msTextPreview');
  if (textPreview) {
    textPreview.style.setProperty('font-family', textFont || 'inherit', 'important');
    textPreview.style.setProperty('font-size', pane.style.getPropertyValue('--ms-text-size'), 'important');
    textPreview.style.setProperty('color', textColor || '', 'important');
  }
}

function populateMsVisual() {
  const s = currentSettings;
  const setVal = (id, value) => { const el = document.getElementById(id); if (el) el.value = value; };
  const setTxt = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
  setVal('msBgMode', s.msBgMode || 'cover');
  setVal('msBgOpacity', String(s.msBgOpacity ?? 55));
  setTxt('msBgOpacityVal', `${toArabicDigits(s.msBgOpacity ?? 55)}٪`);
  setVal('msBgSize', String(s.msBgSize ?? 100));
  setTxt('msBgSizeVal', `${toArabicDigits(s.msBgSize ?? 100)}٪`);
  setVal('msBgBlur', String(s.msBgBlur ?? 0));
  setTxt('msBgBlurVal', `${toArabicDigits(s.msBgBlur ?? 0)} بكسل`);
  setVal('msCardColor', msHex(s.msCardColor, '#fdfaf4'));
  setVal('msCardOpacity', String(s.msCardOpacity ?? 12));
  setTxt('msCardOpacityVal', `${toArabicDigits(s.msCardOpacity ?? 12)}٪`);
  setVal('msBorderColor', msHex(s.msBorderColor, '#c9c2b8'));
  setVal('msBorderOpacity', String(s.msBorderOpacity ?? 55));
  setTxt('msBorderOpacityVal', `${toArabicDigits(s.msBorderOpacity ?? 55)}٪`);
  setVal('msTitleSize', String(s.msTitleSize ?? 22));
  setTxt('msTitleSizeVal', `${toArabicDigits(s.msTitleSize ?? 22)} بكسل`);
  setVal('msTextSize', String(s.msTextSize ?? 15));
  setTxt('msTextSizeVal', `${toArabicDigits(s.msTextSize ?? 15)} بكسل`);
  setVal('msTextColor', msHex(s.msTextColor, '#2A221A'));
  setVal('msTitleColor', msHex(s.msTitleColor, '#1C1611'));
  fillMsFontSelect('msTitleFontSelect', s.msTitleFont || 'google:Amiri', false);
  fillMsFontSelect('msTextFontSelect', s.msTextFont || '', true);
  const thumb = document.getElementById('msBgThumb');
  if (thumb) {
    if (s.msBgUrl) {
      thumb.src = s.msBgUrl;
      thumb.style.display = 'block';
    } else {
      thumb.removeAttribute('src');
      thumb.style.display = 'none';
    }
  }
  const removeBtn = document.getElementById('msBgRemove');
  if (removeBtn) removeBtn.style.display = s.msBgUrl ? '' : 'none';
  applyMsVisual();
}

function fillMsFontSelect(selectId, selected, allowCurrent) {
  const select = document.getElementById(selectId);
  if (!select) return;
  select.replaceChildren();
  if (allowCurrent) appendFontOption(select, '', 'خط الواجهة الحالي', 'inherit');
  appendFontOption(select, 'system', 'خط النظام', stackForFontChoice('system'));
  appendQuranFontGroup(select);
  const googleGroup = document.createElement('optgroup');
  googleGroup.label = 'خطوط جوجل';
  GOOGLE_FONT_CATALOG.forEach((font) => {
    appendFontOption(googleGroup, `google:${font.family}`, font.label, stackForFontChoice(`google:${font.family}`));
  });
  select.appendChild(googleGroup);
  if (customFonts.length) {
    const customGroup = document.createElement('optgroup');
    customGroup.label = 'خطوط خاصة';
    customFonts.forEach((font) => {
      appendFontOption(customGroup, `custom:${font.filename}`, customFontLabel(font), stackForFontChoice(`custom:${font.filename}`));
    });
    select.appendChild(customGroup);
  }
  if ([...select.options].some((option) => option.value === selected)) select.value = selected;
  select.dispatchEvent(new CustomEvent('theme-select-sync'));
}

function currentManuscriptsBlock() {
  const s = currentSettings;
  return {
    bgUrl: s.msBgUrl || '',
    bgMode: s.msBgMode || 'cover',
    bgSize: s.msBgSize ?? 100,
    bgOpacity: s.msBgOpacity ?? 55,
    bgBlur: s.msBgBlur ?? 0,
    titleFont: s.msTitleFont || 'google:Amiri',
    titleSize: s.msTitleSize ?? 22,
    titleColor: s.msTitleColor || '',
  };
}

function applyManuscriptsFromLab(lab) {
  const m = lab && lab.manuscripts;
  currentSettings.msBgUrl = (m && m.bgUrl) || '';
  currentSettings.msBgMode = (m && m.bgMode) || 'cover';
  currentSettings.msBgSize = (m && m.bgSize) ?? 100;
  currentSettings.msBgOpacity = (m && m.bgOpacity) ?? 55;
  currentSettings.msBgBlur = (m && m.bgBlur) ?? 0;
  currentSettings.msTitleFont = (m && m.titleFont) || 'google:Amiri';
  currentSettings.msTitleSize = (m && m.titleSize) ?? 22;
  currentSettings.msTitleColor = (m && m.titleColor) || '';
  if (typeof populateMsVisual === 'function') populateMsVisual();
}

function rememberManuscriptsOnTheme() {
  const block = currentManuscriptsBlock();
  if (currentSettings.visualLab) currentSettings.visualLab.manuscripts = block;
  const saved = typeof findSavedVisualTheme === 'function' ? findSavedVisualTheme(currentSettings.activeThemeId) : null;
  if (saved && saved.visualLab) saved.visualLab.manuscripts = block;
}

function adoptManuscriptsIntoActiveTheme() {
  let changed = false;
  if (currentSettings.visualLab && !currentSettings.visualLab.manuscripts) {
    currentSettings.visualLab.manuscripts = currentManuscriptsBlock();
    changed = true;
  }
  const saved = typeof findSavedVisualTheme === 'function' ? findSavedVisualTheme(currentSettings.activeThemeId) : null;
  if (saved && saved.visualLab && !saved.visualLab.manuscripts) {
    saved.visualLab.manuscripts = currentManuscriptsBlock();
    changed = true;
  }
  if (changed) persistFontSettings();
}

function manuscriptImageShared(url) {
  const name = String(url || '').split('?')[0].split('/').pop();
  if (!name) return false;
  return (currentSettings.savedVisualThemes || []).some((theme) => {
    if (!theme || theme.id === currentSettings.activeThemeId) return false;
    const other = theme.visualLab && theme.visualLab.manuscripts && theme.visualLab.manuscripts.bgUrl;
    return String(other || '').split('?')[0].endsWith('/' + name);
  });
}

async function forgetManuscriptImage(url) {
  if (!url || manuscriptImageShared(url)) return;
  const name = String(url).split('?')[0].split('/').pop();
  if (!name) return;
  const endpoint = String(url).includes('/ms-background/')
    ? '/api/manuscripts/background'
    : `/api/visual/background?name=${encodeURIComponent(name)}`;
  try { await fetch(endpoint, { method: 'DELETE' }); } catch (error) {}
}

function handleMsSetting(key, value) {
  const numeric = ['msBgOpacity', 'msBgSize', 'msBgBlur', 'msCardOpacity', 'msBorderOpacity', 'msTitleSize', 'msTextSize'];
  currentSettings[key] = numeric.includes(key) ? parseInt(value, 10) : value;
  if (key === 'msTextColor' || key === 'msTitleColor') {
    const el = document.getElementById(key);
    if (el) el.value = msHex(value, key === 'msTitleColor' ? '#1C1611' : '#2A221A');
  }
  persistFontSettings();
  rememberManuscriptsOnTheme();
  applyMsVisual();
}

function handleMsRange(key, value, unit) {
  handleMsSetting(key, value);
  const val = document.getElementById(`${key}Val`);
  if (val) val.textContent = `${toArabicDigits(value)}${unit}`;
}

async function uploadMsBackground(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/manuscripts/background', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.url) {
      showToast(apiErrorDetail(data, 'تعذر رفع صورة الخلفية'));
      return;
    }
    const previous = currentSettings.msBgUrl;
    currentSettings.msBgUrl = data.url;
    persistFontSettings();
    rememberManuscriptsOnTheme();
    populateMsVisual();
    if (previous && previous !== data.url) forgetManuscriptImage(previous);
    showToast('تم تعيين صورة خلفية تبويب المخطوطات');
  } catch (error) {
    showToast('تعذر رفع صورة الخلفية');
  }
}

async function removeMsBackground() {
  const previous = currentSettings.msBgUrl;
  currentSettings.msBgUrl = '';
  persistFontSettings();
  rememberManuscriptsOnTheme();
  populateMsVisual();
  forgetManuscriptImage(previous);
    showToast('يستخدم قسم المخطوطات خلفية هذا الثيم');
}

async function uploadMsTitleFont(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/fonts/upload', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.font) {
      showToast(apiErrorDetail(data, 'تعذر رفع الخط'));
      return;
    }
    try { await loadCustomFonts(); } catch (error) {}
    currentSettings.msTitleFont = `custom:${data.font.filename}`;
    persistFontSettings();
    rememberManuscriptsOnTheme();
    populateFontSelects();
    showToast('تم حفظ الخط وتعيينه لعناوين قسم المخطوطات');
  } catch (error) {
    showToast('تعذر رفع الخط');
  }
}

async function uploadMsTextFont(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/fonts/upload', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.font) {
      showToast(apiErrorDetail(data, 'تعذر رفع الخط'));
      return;
    }
    try { await loadCustomFonts(); } catch (error) {}
    currentSettings.msTextFont = `custom:${data.font.filename}`;
    persistFontSettings();
    populateFontSelects();
    showToast('تم حفظ الخط وتعيينه لنصوص قسم المخطوطات');
  } catch (error) {
    showToast('تعذر رفع الخط');
  }
}

/* قوالب الطباعة: تصدير قالب كامل (إعدادات وخطوط وخلفيات) في حزمة ZIP
   للمشاركة أو التحميل، واستيراده لتنصيبه كاملًا */
function collectPrintTemplateSettings() {
  const out = {};
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    out[field.key] = currentSettings[field.key];
    out[field.sizeKey] = currentSettings[field.sizeKey];
    out[field.weightKey] = currentSettings[field.weightKey];
    out[field.colorKey] = currentSettings[field.colorKey];
  });
  ['printSepWidth', 'printBgUrl', 'printBgMode', 'printBgSize', 'printBgOpacity'].forEach((key) => {
    out[key] = currentSettings[key];
  });
  return out;
}

async function buildPrintTemplateFile() {
  const nameInput = document.getElementById('printTemplateName');
  const name = (nameInput && nameInput.value.trim()) || 'قالب طباعة المغني';
  const response = await fetch('/api/print/template/export', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, settings: collectPrintTemplateSettings() })
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(apiErrorDetail(data, 'تعذر تصدير القالب'));
  }
  const blob = await response.blob();
  const safe = name.replace(/[\\/:*?"<>|]/g, ' ').replace(/\s+/g, ' ').trim() || 'almoghni-print-template';
  return new File([blob], `${safe}.zip`, { type: 'application/zip' });
}

function downloadPrintTemplateFile(file) {
  const url = URL.createObjectURL(file);
  const a = document.createElement('a');
  a.href = url;
  a.download = file.name;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 120000);
}

async function exportPrintTemplate() {
  try {
    const file = await buildPrintTemplateFile();
    downloadPrintTemplateFile(file);
    showToast('تم تحميل قالب الطباعة كاملًا (إعدادات وخطوط وخلفية)');
  } catch (error) {
    showToast(error.message || 'تعذر تصدير القالب');
  }
}

async function sharePrintTemplate() {
  try {
    const file = await buildPrintTemplateFile();
    const payload = { files: [file], title: file.name };
    if (typeof navigator.share === 'function' && (typeof navigator.canShare !== 'function' || navigator.canShare(payload))) {
      await navigator.share(payload);
      return;
    }
    downloadPrintTemplateFile(file);
    showToast('مشاركة النظام غير متاحة هنا — تم تحميل القالب بدلًا منها');
  } catch (error) {
    if (error && error.name === 'AbortError') return;
    showToast(error.message || 'تعذرت مشاركة القالب');
  }
}

async function importPrintTemplate(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/print/template/import', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.settings) {
      showToast(apiErrorDetail(data, 'تعذر استيراد القالب'));
      return;
    }
    const allowed = new Set(Object.keys(collectPrintTemplateSettings()));
    Object.entries(data.settings).forEach(([key, value]) => {
      if (allowed.has(key)) currentSettings[key] = value;
    });
    persistFontSettings();
    try { await loadCustomFonts(); } catch (error) {}
    populateFontSelects();
    const nameInput = document.getElementById('printTemplateName');
    if (nameInput && data.name) nameInput.value = data.name;
    showToast(`تم تنصيب قالب «${data.name || 'الطباعة'}» كاملًا بخطوطه وخلفيته وألوانه`);
  } catch (error) {
    showToast('تعذر استيراد القالب');
  }
}

function updatePrintPreviews() {
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    const preview = document.getElementById(field.previewId);
    if (!preview) return;
    preview.style.setProperty('font-family', stackForFontChoice(currentSettings[field.key]), 'important');
    preview.style.setProperty('font-size', `${Math.max(10, Math.min(34, parseFloat(currentSettings[field.sizeKey]) || 14))}px`, 'important');
    preview.style.setProperty('font-weight', String(currentSettings[field.weightKey] || 400), 'important');
    const color = currentSettings[field.colorKey];
    if (/^#[0-9a-f]{6}$/i.test(color || '')) preview.style.setProperty('color', color, 'important');
    else preview.style.removeProperty('color');
  });
  applyChatPrintTypography();
}

/* جواب النموذج في المحادثة يأخذ خطوط ألوان تبويب «الطباعة» وأحجامها وأوزانها:
   عنوان رئيس، عنوان فرعي، متن، حاشية، آية، حديث، وقول منقول. */
function applyChatPrintTypography() {
  const s = currentSettings || {};
  const num = (v, d, min, max) => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : d;
  };
  const hex = (v) => (/^#[0-9a-f]{6}$/i.test(v || '') ? String(v) : '');
  const paint = (v) => (hex(v) ? `color:${hex(v)} !important;` : '');
  const h1Size = num(s.printH1Size, 25, 10, 44);
  const h1W = Math.round(num(s.printH1Weight, 700, 100, 900));
  const h2Size = num(s.printH2Size, 19, 9, 36);
  const h2W = Math.round(num(s.printH2Weight, 700, 100, 900));
  const bodySize = num(s.printBodySize, 18, 10, 30);
  const bodyW = Math.round(num(s.printBodyWeight, 400, 100, 900));
  const fnSize = num(s.printFnSize, 11.5, 7, 20);
  const fnW = Math.round(num(s.printFnWeight, 400, 100, 900));
  const quranSize = num(s.printQuranSize, 19, 10, 30);
  const quranW = Math.round(num(s.printQuranWeight, 700, 100, 900));
  const hadithSize = num(s.printHadithSize, 18, 10, 30);
  const hadithW = Math.round(num(s.printHadithWeight, 600, 100, 900));
  const quoteSize = num(s.printQuoteSize, 18, 10, 30);
  const quoteW = Math.round(num(s.printQuoteWeight, 400, 100, 900));
  const h1 = stackForFontChoice(s.printH1Font || 'google:Amiri');
  const h2 = stackForFontChoice(s.printH2Font || 'google:Amiri');
  const body = stackForFontChoice(s.printBodyFont || 'google:Amiri');
  const fn = stackForFontChoice(s.printFnFont || 'google:Amiri');
  const quran = stackForFontChoice(s.printQuranFont || 'google:Amiri');
  const hadith = stackForFontChoice(s.printHadithFont || 'google:Amiri');
  const quote = stackForFontChoice(s.printQuoteFont || 'google:Amiri');
  const scope = '.message-bubble.assistant .message-content';
  const css = `
    ${scope} .chat-academic,
    ${scope} > p,
    ${scope} > ul,
    ${scope} > ol:not(.chat-fn-list),
    ${scope} > blockquote {
      font-family: ${body} !important;
      font-size: ${bodySize}pt !important;
      font-weight: ${bodyW} !important;
      ${paint(s.printBodyColor)}
    }
    ${scope} .chat-academic p {
      font-family: inherit;
      font-size: inherit;
      font-weight: inherit;
      color: inherit;
    }
    ${scope} > h1,
    ${scope} .chat-academic > h1,
    ${scope} .chat-academic > p:has(> b:only-child):first-of-type {
      font-family: ${h1} !important;
      font-size: ${h1Size}pt !important;
      font-weight: ${h1W} !important;
      text-indent: 0 !important;
      ${paint(s.printH1Color)}
    }
    ${scope} > h2,
    ${scope} > h3,
    ${scope} > h4,
    ${scope} .chat-academic > h2,
    ${scope} .chat-academic > h3,
    ${scope} .chat-academic > h4,
    ${scope} .chat-academic > p:has(> b:only-child) {
      font-family: ${h2} !important;
      font-size: ${h2Size}pt !important;
      font-weight: ${h2W} !important;
      text-indent: 0 !important;
      ${paint(s.printH2Color)}
    }
    ${scope} .chat-academic > p:has(> b:only-child):first-of-type {
      font-family: ${h1} !important;
      font-size: ${h1Size}pt !important;
      font-weight: ${h1W} !important;
      ${paint(s.printH1Color)}
    }
    ${scope} .chat-academic > p:has(> b:only-child) > b {
      font-family: inherit !important;
      font-size: inherit !important;
      font-weight: inherit !important;
      color: inherit !important;
    }
    ${scope} ol.chat-fn-list,
    ${scope} ol.chat-fn-list li,
    ${scope} .footnote-list,
    ${scope} .footnote-item,
    ${scope} p.footnote-line {
      font-family: ${fn} !important;
      font-size: ${fnSize}pt !important;
      font-weight: ${fnW} !important;
      ${paint(s.printFnColor)}
    }
    ${scope} .quran-verse,
    ${scope} .scholar-quote-quran {
      font-family: ${quran} !important;
      font-size: ${quranSize}pt !important;
      font-weight: ${quranW} !important;
      ${paint(s.printQuranColor)}
    }
    ${scope} .hadith-text,
    ${scope} .scholar-quote-hadith {
      font-family: ${hadith} !important;
      font-size: ${hadithSize}pt !important;
      font-weight: ${hadithW} !important;
      ${paint(s.printHadithColor)}
    }
    ${scope} .quoted-text,
    ${scope} .scholar-quote-saying {
      font-family: ${quote} !important;
      font-size: ${quoteSize}pt !important;
      font-weight: ${quoteW} !important;
      ${paint(s.printQuoteColor)}
    }
    ${scope} .scholar-quote-label {
      display: none !important;
    }
    ${scope} a.chat-fn-ref,
    ${scope} a.chat-fn-back {
      font-size: 0.72em !important;
    }
  `;
  let node = document.getElementById('chat-print-typography');
  if (!node) {
    node = document.createElement('style');
    node.id = 'chat-print-typography';
    document.head.appendChild(node);
  }
  node.textContent = css;
}

function handlePrintColorReset(colorKey, inputId) {
  currentSettings[colorKey] = '';
  persistFontSettings();
  const input = document.getElementById(inputId || colorKey);
  if (input) input.value = '#111111';
  updatePrintPreviews();
}

function handlePrintFontChange(role, value) {
  const field = PRINT_FONT_FIELDS[role];
  if (!field) return;
  currentSettings[field.key] = value;
  persistFontSettings();
  updatePrintPreviews();
}

function handlePrintSetting(key, value) {
  const numeric = parseFloat(value);
  currentSettings[key] = Number.isFinite(numeric) ? numeric : value;
  // عند تغيير خط قسم تُعاد بناء قائمة وزنه بأوزان هذا الخط وحده
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    if (field.key === key) syncPrintWeightOptions(field);
  });
  // مزامنة «نمط الخط» مع الوزن متى تغيّر الوزن من قائمته
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    if (field.weightKey === key) {
      const styleSelect = document.getElementById(field.styleKey);
      if (styleSelect) styleSelect.value = (parseInt(value, 10) >= 600) ? 'bold' : 'normal';
    }
  });
  persistFontSettings();
  updatePrintPreviews();
}

/* نمط الخط: عادي (٤٠٠) أو غامق (٧٠٠) — اختصار صريح لوزن الخط */
function handlePrintStyleChange(role, value) {
  const field = PRINT_FONT_FIELDS[role];
  if (!field) return;
  const weight = value === 'bold' ? '700' : '400';
  const weightSelect = document.getElementById(field.weightKey);
  if (weightSelect) weightSelect.value = weight;
  handlePrintSetting(field.weightKey, weight);
}

function handlePrintBgRange(key, value) {
  handlePrintSetting(key, value);
  const val = document.getElementById(`${key}Val`);
  if (val) val.textContent = `${toArabicDigits(value)}٪`;
}

/* رفع خط خاص بموضع طباعة بعينه: يُحفظ في مجلد fonts ويُعيَّن مباشرة
   لذلك الموضع (عناوين رئيسة/فرعية/متن/حاشية) */
async function uploadPrintFont(event, role) {
  const field = PRINT_FONT_FIELDS[role];
  const input = event.target;
  const files = [...(input.files || [])];
  input.value = '';
  if (!field || !files.length) return;
  let lastAdded = null;
  const errors = [];
  for (const file of files) {
    const body = new FormData();
    body.append('file', file);
    try {
      const response = await fetch('/api/fonts/upload', { method: 'POST', body });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.font) {
        errors.push(apiErrorDetail(data, `تعذر رفع ${file.name}`));
        continue;
      }
      lastAdded = data.font;
    } catch (error) {
      errors.push(`تعذر رفع ${file.name}`);
    }
  }
  if (!lastAdded) {
    if (errors.length) showToast(errors[0]);
    return;
  }
  try { await loadCustomFonts(); } catch (error) {}
  currentSettings[field.key] = `custom:${lastAdded.filename}`;
  persistFontSettings();
  populateFontSelects();
  updatePrintPreviews();
  showToast(`تم حفظ الخط وتعيينه لخط ${field.label} في الطباعة`);
}

function renderCustomFontsList() {
  const list = document.getElementById('customFontsList');
  if (!list) return;
  list.replaceChildren();
  if (!customFonts.length) {
    const empty = document.createElement('div');
    empty.className = 'custom-fonts-empty';
    empty.textContent = 'لا توجد خطوط خاصة بعد. ارفع ملفاً أو ضعه في مجلد web_ui/fonts.';
    list.appendChild(empty);
    return;
  }
  customFonts.forEach((font) => {
    const row = document.createElement('div');
    row.className = 'custom-font-row';
    const meta = document.createElement('div');
    meta.className = 'custom-font-meta';
    const name = document.createElement('div');
    name.className = 'custom-font-name';
    name.textContent = customFontLabel(font);
    name.style.setProperty('font-family', stackForFontChoice(`custom:${font.filename}`), 'important');
    const file = document.createElement('div');
    file.className = 'custom-font-file';
    const sizeKb = Math.max(1, Math.round((font.size || 0) / 1024));
    file.textContent = `${font.filename} · ${sizeKb.toLocaleString()} ك.ب`;
    meta.append(name, file);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'btn-flat-secondary';
    remove.textContent = 'حذف';
    remove.addEventListener('click', () => deleteCustomFont(font.filename));
    row.append(meta, remove);
    list.appendChild(row);
  });
}

async function loadCustomFonts() {
  const response = await fetch('/api/fonts');
  if (!response.ok) throw new Error('تعذر قراءة مجلد الخطوط');
  const data = await response.json();
  customFonts = Array.isArray(data.fonts) ? data.fonts : [];
  customFontsReady = true;
  ensureCustomFontFaces();
  renderCustomFontsList();
}

async function initFontSystem() {
  migrateFontSettings(currentSettings);
  ensureQuranFontFaces();
  ensureGoogleFontsStylesheet();
  applyFontRoles();
  populateFontSelects();
  try {
    await loadCustomFonts();
    populateFontSelects();
    applyFontRoles();
  } catch (error) {
    console.error(error);
  }
}

function apiErrorDetail(data, fallback) {
  if (data && typeof data.detail === 'string') return data.detail;
  return fallback;
}

function rememberCustomFonts(fonts) {
  const known = new Set(customFonts.map((font) => font.filename));
  fonts.forEach((font) => {
    if (!font || !font.filename || known.has(font.filename)) return;
    customFonts.push(font);
    known.add(font.filename);
  });
  customFontsReady = true;
  ensureCustomFontFaces();
  renderCustomFontsList();
  populateFontSelects();
  applyFontRoles();
}

async function uploadCustomFonts(event) {
  const input = event.target;
  const files = [...(input.files || [])];
  input.value = '';
  if (!files.length) return;
  const added = [];
  const errors = [];
  for (const file of files) {
    const body = new FormData();
    body.append('file', file);
    try {
      const response = await fetch('/api/fonts/upload', { method: 'POST', body });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.font) {
        errors.push(apiErrorDetail(data, `تعذر رفع ${file.name}`));
        continue;
      }
      added.push(data.font);
    } catch (error) {
      errors.push(`تعذر رفع ${file.name}`);
    }
  }
  if (added.length) rememberCustomFonts(added);
  try {
    await loadCustomFonts();
    populateFontSelects();
    applyFontRoles();
  } catch (error) {
    if (!added.length) errors.push('تعذرت قراءة مجلد الخطوط. أعد تشغيل خادم المنظومة ثم أعد الرفع.');
  }
  if (added.length) {
    showToast(added.length === 1 ? 'تم حفظ الخط في مجلد fonts' : `تم حفظ ${added.length} خطوط في مجلد fonts`);
  } else if (errors.length) {
    showToast(errors[0]);
  }
}

async function deleteCustomFont(filename) {
  try {
    const response = await fetch('/api/fonts/' + encodeURIComponent(filename), { method: 'DELETE' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      showToast(apiErrorDetail(data, 'تعذر حذف الخط'));
      return;
    }
  } catch (error) {
    showToast('تعذر حذف الخط');
    return;
  }
  Object.values(FONT_ROLE_FIELDS).forEach((field) => {
    if (currentSettings[field.key] === `custom:${filename}`) {
      currentSettings[field.key] = field.key === 'fontReading' ? 'google:Noto Naskh Arabic' : 'google:Amiri';
    }
  });
  Object.values(PRINT_FONT_FIELDS).forEach((field) => {
    if (currentSettings[field.key] === `custom:${filename}`) {
      currentSettings[field.key] = 'google:Amiri';
    }
  });
  if (currentSettings.msTitleFont === `custom:${filename}`) currentSettings.msTitleFont = 'google:Amiri';
  if (currentSettings.msTextFont === `custom:${filename}`) currentSettings.msTextFont = '';
  persistFontSettings();
  try {
    await loadCustomFonts();
  } catch (error) {
    customFonts = customFonts.filter((font) => font.filename !== filename);
    ensureCustomFontFaces();
    renderCustomFontsList();
  }
  populateFontSelects();
  applyFontRoles();
  showToast('تم حذف الخط من مجلد fonts');
}

function updateTextSize(size, save = true) {
  document.documentElement.style.setProperty('--text-passage-size', size + 'px');
  const valEl = document.getElementById('textSizeValue');
  if (valEl) valEl.textContent = size + 'px';
  const slider = document.getElementById('textSizeSlider');
  if (slider && slider.value != size) slider.value = size;

  // تحديث النصوص المعروضة
  document.querySelectorAll('.result-text').forEach(el => {
    el.style.fontSize = size + 'px';
  });

  if (save) localStorage.setItem(STORAGE_KEYS.FONT_SIZE, size);
}

// =============================================================================
// نافذة الإعدادات الشاملة (Settings Modal)
// =============================================================================
function localExportSize(bytes) {
  const value = Number(bytes) || 0;
  const gb = value / 1073741824;
  if (gb >= 1) return gb.toFixed(2) + ' جيجا';
  return Math.max(0, Math.round(value / 1048576)) + ' ميجا';
}

function chooseNativeFolder(prompt) {
  const bridge = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.almoghni;
  if (!bridge) return Promise.resolve(null);
  return new Promise((resolve) => {
    window.__almoghniPick = (path) => {
      window.__almoghniPick = null;
      resolve(typeof path === 'string' ? path : '');
    };
    bridge.postMessage({ action: 'chooseFolder', prompt: prompt || 'اختر المجلد' });
  });
}

function openLocalExportModal() {
  const modal = document.getElementById('localExportModal');
  if (!modal) return;
  modal.style.display = 'flex';
  modal.classList.add('open');
  const close = document.getElementById('localExportClose');
  if (close) close.hidden = true;
}

function closeLocalExportModal() {
  const modal = document.getElementById('localExportModal');
  if (!modal) return;
  modal.style.display = 'none';
  modal.classList.remove('open');
}

function paintLocalExport(data) {
  const done = data.state === 'done';
  const failed = data.state === 'error';
  const expected = Number(data.expected) || 0;
  const received = Number(data.received) || 0;
  let pct = 0;
  if (done) pct = 100;
  else if (expected > 0) pct = Math.min(99, Math.round(received / expected * 100));
  const fill = document.getElementById('localExportFill');
  const track = document.getElementById('localExportTrack');
  const percent = document.getElementById('localExportPercent');
  const message = document.getElementById('localExportMessage');
  const detail = document.getElementById('localExportDetail');
  const close = document.getElementById('localExportClose');
  if (fill) fill.style.width = pct + '%';
  if (track) track.setAttribute('aria-valuenow', String(pct));
  if (percent) percent.textContent = pct + '%';
  if (message) {
    message.textContent = failed
      ? (data.error || data.message || 'تعذر النسخ')
      : (data.message || (done ? 'اكتمل' : 'جاري النسخ'));
  }
  if (detail) {
    detail.textContent = !failed && expected > 0
      ? localExportSize(done ? expected : received) + ' من ' + localExportSize(expected)
      : '';
  }
  if (close) close.hidden = !(done || failed);
}

async function exportLocalBundle() {
  const accepted = await showConfirmDialog({
    title: 'تأكيد التصدير',
    message: 'ستُصدَّر المكتبة الشاملة إلى مجلد. قد يستغرق ذلك عدة دقائق حسب سرعة القرص.',
    confirmText: 'تصدير',
    cancelText: 'إلغاء',
    danger: false,
    icon: 'hard-drive'
  });
  if (!accepted) return;
  await runLocalBundle('export');
}

async function runLocalBundle(kind) {
  const exporting = kind === 'export';
  const button = document.getElementById(exporting ? 'localBundleBtn' : 'localImportBtn');
  if (button) button.disabled = true;
  const title = document.getElementById('localExportTitle');
  if (title) title.textContent = exporting ? 'تصدير النسخة المحلية' : 'استيراد النسخة المحلية';
  try {
    const folder = await chooseNativeFolder(exporting ? 'اختر مجلد حفظ النسخة المحلية' : 'اختر مجلد النسخة المحلية');
    if (folder === '') return;
    const res = await fetch(exporting ? '/api/local-bundle/export' : '/api/local-bundle/import', {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: folder || '' }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'تعذر بدء النسخ');
    if (data.state === 'cancelled') return;
    openLocalExportModal();
    paintLocalExport(data.state ? data : { state: 'copying', received: 0, expected: 0, message: exporting ? 'جاري تصدير النسخة المحلية' : 'جاري استيراد النسخة المحلية' });
    if (data.state === 'error') return;
    await watchLocalBundleExport();
  } catch (err) {
    openLocalExportModal();
    paintLocalExport({ state: 'error', error: err.message || 'تعذر النسخ' });
  } finally {
    if (button) button.disabled = false;
  }
}

async function watchLocalBundleExport() {
  for (let step = 0; step < 172800; step += 1) {
    await new Promise((resolve) => setTimeout(resolve, 1000));
    const res = await fetch('/api/local-bundle/status', { credentials: 'include' });
    const data = await res.json().catch(() => ({}));
    if (data.state === 'cancelled' || data.state === 'idle') {
      closeLocalExportModal();
      return;
    }
    paintLocalExport(data);
    if (data.state === 'done' || data.state === 'error') return;
  }
}

function openSettingsModal() {
  syncSettingsToUI();
  loadCustomFonts()
    .then(() => {
      populateFontSelects();
      applyFontRoles();
    })
    .catch(() => {});
  if (typeof updateAuxiliaryModelsList === 'function') {
    updateAuxiliaryModelsList();
  }
  document.getElementById('settingsModalOverlay').classList.add('open');
  syncSettingsPreview();
}

function closeSettingsModal() {
  const overlay = document.getElementById('settingsModalOverlay');
  overlay.classList.remove('open');
  overlay.classList.remove('is-preview-clear');
}

function syncSettingsPreview() {
  const overlay = document.getElementById('settingsModalOverlay');
  const visual = document.getElementById('setPaneVisual');
  if (!overlay || !visual) return;
  const clear = overlay.classList.contains('open') && visual.style.display !== 'none';
  overlay.classList.toggle('is-preview-clear', clear);
}

function handleModalOverlayClick(e) {
  if (e.target.id === 'settingsModalOverlay') {
    closeSettingsModal();
  }
}

function switchSettingsTab(tabKey) {
  if (tabKey === 'msvisual') tabKey = 'visual';
  // إخفاء محتوى التبويبات وإلغاء تنشيط الأزرار
  document.querySelectorAll('.settings-pane').forEach(el => el.style.display = 'none');
  document.querySelectorAll('.settings-tab-btn').forEach(el => el.classList.remove('active'));

  // الخريطة بين المفاتيح والألواح
  const map = {
    'visual': { pane: 'setPaneVisual', btn: 'setNavVisual' },
    'providers': { pane: 'setPaneProviders', btn: 'setNavProviders' },
    'modelParams': { pane: 'setPaneModelParams', btn: 'setNavModelParams' },
    'auxiliary': { pane: 'setPaneAuxiliary', btn: 'setNavAuxiliary' },
    'defaultModels': { pane: 'setPaneDefaultModels', btn: 'setNavDefaultModels' },
    'print': { pane: 'setPanePrint', btn: 'setNavPrint' }
  };

  const target = map[tabKey];
  if (target) {
    const pane = document.getElementById(target.pane);
    const btn = document.getElementById(target.btn);
    if (pane) pane.style.display = 'flex';
    if (btn) btn.classList.add('active');
  }
  if (tabKey === 'defaultModels' && typeof ensureDefaultModelCatalog === 'function') ensureDefaultModelCatalog();
  syncSettingsPreview();
}

// قراءة الإعدادات من التخزين وحقنها في الحقول
function setContextTokens(value) {
  const allowed = [131072, 262144, 524288, 1048576, 2097152];
  const parsed = parseInt(value, 10);
  const next = allowed.includes(parsed) ? parsed : 1048576;
  localStorage.setItem('almojtahed_context_tokens', String(next));
  if (!currentSettings.modelParams) currentSettings.modelParams = {};
  currentSettings.modelParams.contextTokens = next;
  ['chatContextSelect', 'paramContextTokens', 'compareContextSelect', 'architectContextSelect'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = String(next);
  });
}
function currentContextTokens() {
  const parsed = parseInt(localStorage.getItem('almojtahed_context_tokens') || document.getElementById('chatContextSelect')?.value || '1048576', 10);
  return Number.isFinite(parsed) ? parsed : 1048576;
}
window.setContextTokens = setContextTokens;
window.currentContextTokens = currentContextTokens;

const WITNESS_COUNT_ALLOWED = [10, 30, 50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000];

function witnessCountTier(count) {
  if (count >= 500) return 'witness-danger';
  if (count >= 200) return 'witness-warn';
  return 'witness-safe';
}

function setWitnessCount(value) {
  const parsed = parseInt(value, 10);
  const next = WITNESS_COUNT_ALLOWED.includes(parsed) ? parsed : 50;
  localStorage.setItem('almojtahed_witness_count', String(next));
  const btn = document.getElementById('witnessDdBtn');
  const label = document.getElementById('witnessDdValue');
  if (label) label.textContent = String(next);
  if (btn) {
    btn.classList.remove('witness-safe', 'witness-warn', 'witness-danger');
    btn.classList.add(witnessCountTier(next));
  }
  document.querySelectorAll('#witnessDdMenu .witness-dd-item').forEach((item) => {
    item.classList.toggle('is-selected', parseInt(item.dataset.value, 10) === next);
  });
  closeWitnessDropdown();
}

function currentWitnessCount() {
  const parsed = parseInt(localStorage.getItem('almojtahed_witness_count') || '50', 10);
  return WITNESS_COUNT_ALLOWED.includes(parsed) ? parsed : 50;
}
window.setWitnessCount = setWitnessCount;
window.currentWitnessCount = currentWitnessCount;

// سقف وفاة المؤلف الذي يحدده الباحث (هـ)؛ فارغ = بلا سقف زمني (بحث مفتوح)
function currentDeathMax() {
  const parsed = parseInt(localStorage.getItem('almojtahed_death_max') || '', 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}
window.currentDeathMax = currentDeathMax;
// فنون البحث المستهدفة التي يعلنها الباحث؛ فارغ = توزيع عام متوازن
function currentIntentGenres() {
  const v = (localStorage.getItem('almojtahed_intent') || '').trim();
  return v ? v.split(',').map(s => s.trim()).filter(Boolean) : null;
}
window.currentIntentGenres = currentIntentGenres;
document.addEventListener('DOMContentLoaded', () => {
  const sel = document.getElementById('deathMaxSelect');
  if (sel) sel.value = localStorage.getItem('almojtahed_death_max') || '';
  const isel = document.getElementById('intentSelect');
  if (isel) isel.value = localStorage.getItem('almojtahed_intent') || '';
});

function closeWitnessDropdown() {
  const menu = document.getElementById('witnessDdMenu');
  const btn = document.getElementById('witnessDdBtn');
  if (menu) menu.hidden = true;
  if (btn) btn.setAttribute('aria-expanded', 'false');
}

function toggleWitnessDropdown(event) {
  if (event) event.stopPropagation();
  const menu = document.getElementById('witnessDdMenu');
  const btn = document.getElementById('witnessDdBtn');
  if (!menu) return;
  const opening = menu.hidden;
  menu.hidden = !opening;
  if (btn) btn.setAttribute('aria-expanded', opening ? 'true' : 'false');
}
window.toggleWitnessDropdown = toggleWitnessDropdown;
window.closeWitnessDropdown = closeWitnessDropdown;

document.addEventListener('click', (event) => {
  const wrap = document.getElementById('witnessDropdown');
  if (wrap && !wrap.contains(event.target)) closeWitnessDropdown();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') closeWitnessDropdown();
});

function loadSettings() {
  let stored = false;
  try {
    const raw = localStorage.getItem(STORAGE_KEYS.SETTINGS);
    if (raw) {
      stored = true;
      const parsed = JSON.parse(raw);
      delete parsed.providers;
      migrateFontSettings(parsed);
      if (parsed.visualLab && parsed.visualLab.schema !== 2) delete parsed.visualLab;
      currentSettings = { ...DEFAULT_SETTINGS, ...parsed, providers: {} };
    }
  } catch (e) {
    console.error('Error reading settings from localStorage:', e);
  }
  adoptManuscriptsIntoActiveTheme();
  applyMsVisual();
  // بذرة الضبط المشحونة مع النسخة الافتراضية (خطوط وألوان وصور): تُزرع
  // عند أول تشغيل بلا ضبط محفوظ، وتُرقّي مظهر التنصيبات القائمة التي
  // سبقتها (seedVersion أقدم أو بلا نمط «الافتراضي») — المظهر فقط،
  // فالمفاتيح ومعلمات النموذج وضبط المستخدم اللاحق لا تُمسّ.
  if (!window.__almoghniSeedSettingsTried) {
    window.__almoghniSeedSettingsTried = true;
    fetch('/static/default_settings.json').then(r => (r.ok ? r.json() : null)).then(seed => {
      if (!seed) return;
      if (seed.visualLab && seed.visualLab.schema !== 2) delete seed.visualLab;
      const seedVer = seed.seedVersion || 0;
      let storedNow = null;
      try { storedNow = JSON.parse(localStorage.getItem(STORAGE_KEYS.SETTINGS) || 'null'); } catch (e) { }
      if (!storedNow) {
        delete seed.providers;
        currentSettings = { ...DEFAULT_SETTINGS, ...seed, providers: {} };
      } else {
        const hasDefaultTheme = (storedNow.savedVisualThemes || []).some(t => t && t.name === 'الافتراضي');
        if ((storedNow.seedVersion || 0) >= seedVer && hasDefaultTheme) return;
        const merged = { ...storedNow };
        Object.keys(seed).forEach(k => {
          if (k !== 'providers' && k !== 'modelParams') merged[k] = seed[k];
        });
        merged.seedVersion = seedVer;
        currentSettings = { ...DEFAULT_SETTINGS, ...merged, providers: {} };
      }
      try { localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(currentSettings)); } catch (e) { }
      applyMsVisual();
      if (typeof applyVisualLab === 'function') applyVisualLab();
      if (typeof syncSettingsToUI === 'function') syncSettingsToUI();
    }).catch(() => { });
  }
}

// عكس الإعدادات على عناصر واجهة المستخدم في Modal
function syncSettingsToUI() {
  // المزودون والمفاتيح
  const p = readProviderKeys();
  if (document.getElementById('apiKeyClaude')) document.getElementById('apiKeyClaude').value = p.claude || '';
  if (document.getElementById('apiKeyGoogle')) document.getElementById('apiKeyGoogle').value = p.google || '';
  if (document.getElementById('apiKeyDeepSeek')) document.getElementById('apiKeyDeepSeek').value = p.deepseek || '';
  if (document.getElementById('apiKeyOpenAI')) document.getElementById('apiKeyOpenAI').value = p.openai || '';
  if (document.getElementById('apiKeyOpenRouter')) document.getElementById('apiKeyOpenRouter').value = p.openrouter || '';

  // معلمات النموذج
  const m = currentSettings.modelParams || {};
  if (document.getElementById('systemPromptInput')) document.getElementById('systemPromptInput').value = m.systemPrompt || '';
  if (document.getElementById('paramTemperature')) {
    document.getElementById('paramTemperature').value = m.temperature ?? 0.2;
    document.getElementById('valTemp').textContent = m.temperature ?? 0.2;
  }
  if (document.getElementById('paramTopK')) {
    document.getElementById('paramTopK').value = m.topK ?? 40;
    document.getElementById('valTopK').textContent = m.topK ?? 40;
  }
  if (document.getElementById('paramRepPenalty')) {
    document.getElementById('paramRepPenalty').value = m.repPenalty ?? 1.1;
    document.getElementById('valRepPenalty').textContent = m.repPenalty ?? 1.1;
  }
  if (document.getElementById('paramMaxTokens')) {
    document.getElementById('paramMaxTokens').value = m.maxTokens ?? 65536;
    document.getElementById('valMaxTokens').textContent = Number(m.maxTokens ?? 65536).toLocaleString() + ' توكن';
  }
  if (typeof setContextTokens === 'function') setContextTokens(m.contextTokens || 1048576);
  if (typeof setWitnessCount === 'function') setWitnessCount(currentWitnessCount());
  applyCustomGenerationState();
  if (typeof syncVisualLabForm === 'function') syncVisualLabForm();
}

function applyCustomGenerationState() {
  const on = !!currentSettings.modelParams?.customGeneration;
  const btn = document.getElementById('btnCustomGeneration');
  if (btn) btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  const hint = document.getElementById('customGenerationHint');
  if (hint) {
    hint.textContent = on
      ? 'التخصيص مفعّل. هذا الموجه وهذه المعلمات وحدها تصل إلى النموذج الأساسي في الشات، بلا التوجيه القياسي.'
      : 'التخصيص معطّل. الشات يعمل بالتوجيه القياسي داخل المنظومة، وتبقى الحرارة و top_k بيدك دائماً.';
  }
  const pane = document.getElementById('setPaneModelParams');
  if (pane) pane.classList.toggle('is-custom-off', !on);
  ['systemPromptInput', 'paramRepPenalty', 'paramMaxTokens', 'paramContextTokens'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.disabled = !on;
  });
  // الحرارة و top_k للنموذج الرئيسي: تعمل في الحالتين، لا تنتظر تفعيل التخصيص.
  ['paramTemperature', 'paramTopK'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.disabled = false;
  });
}

function toggleCustomGeneration() {
  currentSettings.modelParams = currentSettings.modelParams || {};
  currentSettings.modelParams.customGeneration = !currentSettings.modelParams.customGeneration;
  localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(currentSettings));
  applyCustomGenerationState();
}
window.toggleCustomGeneration = toggleCustomGeneration;
window.applyCustomGenerationState = applyCustomGenerationState;

// حفظ كافة الإعدادات
function saveAllSettings() {
  const providers = {
    claude: document.getElementById('apiKeyClaude')?.value.trim() || '',
    google: document.getElementById('apiKeyGoogle')?.value.trim() || '',
    deepseek: document.getElementById('apiKeyDeepSeek')?.value.trim() || '',
    openai: document.getElementById('apiKeyOpenAI')?.value.trim() || '',
    openrouter: document.getElementById('apiKeyOpenRouter')?.value.trim() || '',
  };
  writeProviderKeys({ ...readProviderKeys(), ...providers });
  fetch('/api/config/providers', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(providers)
  }).catch(() => {});
  currentSettings.providers = {};

  Object.values(FONT_ROLE_FIELDS).forEach((field) => {
    const select = document.getElementById(field.selectId);
    if (select && select.value) currentSettings[field.key] = select.value;
  });
  applyFontRoles();

  currentSettings.modelParams = {
    systemPrompt: document.getElementById('systemPromptInput')?.value.trim() || '',
    temperature: parseFloat(document.getElementById('paramTemperature')?.value ?? '0.2'),
    topK: parseInt(document.getElementById('paramTopK')?.value || 40),
    repPenalty: parseFloat(document.getElementById('paramRepPenalty')?.value || 1.1),
    maxTokens: parseInt(document.getElementById('paramMaxTokens')?.value || 65536),
    contextTokens: (typeof currentContextTokens === 'function') ? currentContextTokens() : 1048576,
    customGeneration: !!currentSettings.modelParams?.customGeneration,
  };

  localStorage.setItem(STORAGE_KEYS.SETTINGS, JSON.stringify(currentSettings));
  closeSettingsModal();
  showToast('تم حفظ كافة الإعدادات بنجاح');
}

const LAB_VARS = [
  '--lab-page-bg', '--lab-btn-fill', '--lab-btn-text', '--lab-btn2-fill', '--lab-btn2-text',
  '--lab-btn2-border', '--lab-btn2-width', '--lab-light-width', '--lab-light-border',
  '--lab-mid-width', '--lab-mid-border', '--lab-dark-bg', '--lab-dark-width', '--lab-dark-border',
  '--lab-header-bg', '--lab-chat-bg',
  '--lab-color-tabs', '--lab-color-heading', '--lab-color-sub', '--lab-color-reading',
  '--accent-emerald', '--emerald-hover', '--emerald-light', '--emerald-subtle', '--wash-b',
  '--accent-clay', '--accent-hover', '--accent-light', '--accent-subtle', '--wash-a',
  '--text-main', '--text-muted', '--text-light', '--ink-deep', '--glass',
  '--bg-canvas', '--bg-surface', '--bg-surface-hover', '--bg-muted', '--border-subtle', '--border-hover',
  '--btn-bg', '--btn-text',
  '--lab-page-image', '--lab-image-opacity', '--lab-image-size', '--lab-image-blur', '--lab-page-shield',
];

let visualLabBinding = false;

function mixHex(hex, toward, amount) {
  const parse = (value) => {
    const raw = String(value || '').replace('#', '');
    const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw.padEnd(6, '0').slice(0, 6);
    return [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16) || 0);
  };
  const from = parse(hex);
  const to = parse(toward);
  const ratio = Math.max(0, Math.min(1, Number(amount) || 0));
  const mixed = from.map((channel, index) => Math.round(channel + (to[index] - channel) * ratio));
  return `#${mixed.map((n) => n.toString(16).padStart(2, '0')).join('')}`;
}

function labRgba(hex, alphaPercent) {
  const raw = String(hex || '#000000').replace('#', '');
  const full = raw.length === 3 ? raw.split('').map((c) => c + c).join('') : raw.padEnd(6, '0').slice(0, 6);
  const r = parseInt(full.slice(0, 2), 16) || 0;
  const g = parseInt(full.slice(2, 4), 16) || 0;
  const b = parseInt(full.slice(4, 6), 16) || 0;
  const alpha = Math.max(0, Math.min(100, Number(alphaPercent) || 0)) / 100;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function parseCssColor(value) {
  const text = String(value || '').trim();
  const match = text.match(/rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,\s/]+([\d.]+))?/);
  if (match) {
    const hex = [match[1], match[2], match[3]].map((n) => Number(n).toString(16).padStart(2, '0')).join('');
    const channel = match[4] == null ? 1 : parseFloat(match[4]);
    const alpha = channel <= 1 ? Math.round(channel * 100) : Math.round(channel);
    return { hex: `#${hex}`, alpha };
  }
  if (/^#[0-9a-f]{6}$/i.test(text)) return { hex: text, alpha: 100 };
  return null;
}

function labNum(id, fallback) {
  const el = document.getElementById(id);
  if (!el) return fallback;
  const value = Number(el.value);
  return Number.isFinite(value) ? value : fallback;
}

function labHex(id, fallback) {
  const el = document.getElementById(id);
  return el && /^#[0-9a-f]{6}$/i.test(el.value) ? el.value : fallback;
}

function setLabField(id, value) {
  const el = document.getElementById(id);
  if (!el || value == null) return;
  el.value = value;
  const out = el.dataset && el.dataset.out;
  if (out) {
    const label = document.getElementById(out);
    if (label) label.textContent = `${value}${el.dataset.unit || ''}`;
  }
}

function readVisualLabForm() {
  const stops = [1, 2, 3, 4, 5].map((n) => labHex(`bgStop${n}`, '#F1E9DC'));
  const alphas = [1, 2, 3, 4, 5].map((n) => labNum(`bgStopA${n}`, 100));
  return {
    schema: 2,
    buttons: {
      fill: labHex('btnFill', '#B56A4C'), fillAlpha: labNum('btnFillA', 100),
      text: labHex('btnText', '#FFFFFF'), textAlpha: labNum('btnTextA', 100),
      secondaryFill: labHex('btn2Fill', '#FBF7F0'), secondaryFillAlpha: labNum('btn2FillA', 100),
      secondaryText: labHex('btn2Text', '#2A221A'), secondaryTextAlpha: labNum('btn2TextA', 100),
      secondaryBorder: labHex('btn2Border', '#D6CBB8'), secondaryBorderAlpha: labNum('btn2BorderA', 100),
      secondaryWidth: labNum('btn2Width', 1),
    },
    background: {
      mode: document.getElementById('bgMode')?.value === 'gradient' ? 'gradient' : 'solid',
      color: labHex('bgColor', '#F1E9DC'),
      alpha: labNum('bgAlpha', 100),
      angle: labNum('bgAngle', 180),
      count: Math.max(2, Math.min(5, labNum('bgStops', 3))),
      colors: stops,
      alphas,
      imageUrl: currentSettings.visualLab?.background?.imageUrl || '',
      imageOpacity: labNum('appBgOpacity', 100),
      imageFit: document.getElementById('appBgFit')?.value || 'cover',
      imageSize: labNum('appBgSize', 100),
      imageBlur: labNum('appBgBlur', 0),
    },
    containers: {
      light: { fill: labHex('boxLightFill', '#FBF7F0'), fillAlpha: labNum('boxLightFillA', 100), border: labHex('boxLightBorder', '#D6CBB8'), borderAlpha: labNum('boxLightBorderA', 100), width: labNum('boxLightWidth', 1) },
      mid: { fill: labHex('boxMidFill', '#E7DCCB'), fillAlpha: labNum('boxMidFillA', 100), border: labHex('boxMidBorder', '#BFAE96'), borderAlpha: labNum('boxMidBorderA', 100), width: labNum('boxMidWidth', 1) },
      dark: { fill: labHex('boxDarkFill', '#2A221A'), fillAlpha: labNum('boxDarkFillA', 92), border: labHex('boxDarkBorder', '#1C1611'), borderAlpha: labNum('boxDarkBorderA', 100), width: labNum('boxDarkWidth', 1) },
      header: { fill: labHex('boxHeaderFill', '#FBF7F0'), fillAlpha: labNum('boxHeaderFillA', 92) },
      chat: { fill: labHex('boxChatFill', '#FBF7F0'), fillAlpha: labNum('boxChatFillA', 100) },
    },
    fontColors: {
      tabs: { color: labHex('fontTabsColor', '#6A5C4D'), alpha: labNum('fontTabsAlpha', 100) },
      heading: { color: labHex('fontHeadingColor', '#1C1611'), alpha: labNum('fontHeadingAlpha', 100) },
      subheading: { color: labHex('fontSubColor', '#2A221A'), alpha: labNum('fontSubAlpha', 100) },
      reading: { color: labHex('fontReadingColor', '#2A221A'), alpha: labNum('fontReadingAlpha', 100) },
    },
    emerald: {
      accent: labHex('emAccent', '#2F6F5E'), accentAlpha: labNum('emAccentA', 100),
      hover: labHex('emHover', '#245A4C'), hoverAlpha: labNum('emHoverA', 100),
      light: labHex('emLight', '#E3EFEA'), lightAlpha: labNum('emLightA', 100),
      subtle: labHex('emSubtle', '#2F6F5E'), subtleAlpha: labNum('emSubtleA', 12),
    },
    palette: {
      clay: labHex('clayAccent', '#B56A4C'), clayAlpha: labNum('clayAccentA', 100),
      hover: labHex('clayHover', '#9A5740'), hoverAlpha: labNum('clayHoverA', 100),
      light: labHex('clayLight', '#F2E3DA'), lightAlpha: labNum('clayLightA', 100),
      subtle: labHex('claySubtle', '#B56A4C'), subtleAlpha: labNum('claySubtleA', 14),
      main: labHex('inkMain', '#2A221A'), mainAlpha: labNum('inkMainA', 100),
      muted: labHex('inkMuted', '#6A5C4D'), mutedAlpha: labNum('inkMutedA', 100),
      faint: labHex('inkFaint', '#978675'), faintAlpha: labNum('inkFaintA', 100),
      deep: labHex('inkDeep', '#1C1611'), deepAlpha: labNum('inkDeepA', 100),
      canvas: labHex('panelCanvas', '#F1E9DC'), canvasAlpha: labNum('panelCanvasA', 100),
      glass: labHex('glassFill', '#FBF7F0'), glassAlpha: labNum('glassFillA', 92),
    },
    logoUrl: currentSettings.visualLab?.logoUrl || '',
    manuscripts: currentManuscriptsBlock(),
  };
}

function resolvedPalette(lab) {
  const saved = lab && lab.palette;
  if (saved && saved.clay) return saved;
  const buttons = (lab && lab.buttons) || {};
  const fonts = (lab && lab.fontColors) || {};
  const boxes = (lab && lab.containers) || {};
  const bg = (lab && lab.background) || {};
  const fill = buttons.fill || '#B56A4C';
  const reading = fonts.reading?.color || '#2A221A';
  const heading = fonts.heading?.color || reading;
  return {
    clay: fill, clayAlpha: buttons.fillAlpha ?? 100,
    hover: mixHex(fill, '#000000', 0.2), hoverAlpha: 100,
    light: boxes.light?.fill || mixHex(fill, '#ffffff', 0.82), lightAlpha: boxes.light?.fillAlpha ?? 100,
    subtle: fill, subtleAlpha: 14,
    main: reading, mainAlpha: fonts.reading?.alpha ?? 100,
    muted: mixHex(reading, '#ffffff', 0.38), mutedAlpha: 100,
    faint: mixHex(reading, '#ffffff', 0.58), faintAlpha: 100,
    deep: heading, deepAlpha: fonts.heading?.alpha ?? 100,
    canvas: bg.color || '#F1E9DC', canvasAlpha: 100,
    glass: boxes.header?.fill || boxes.light?.fill || '#FBF7F0', glassAlpha: boxes.header?.fillAlpha ?? 92,
  };
}

function emeraldDefaults() {
  const styles = getComputedStyle(document.documentElement);
  const pick = (name, fallback) => parseCssColor(styles.getPropertyValue(name)) || { hex: fallback, alpha: 100 };
  return {
    accent: pick('--accent-emerald', '#2F6F5E'),
    hover: pick('--emerald-hover', '#245A4C'),
    light: pick('--emerald-light', '#E3EFEA'),
    subtle: pick('--emerald-subtle', '#2F6F5E'),
  };
}

function writeVisualLabForm(lab) {
  if (!lab) return;
  visualLabBinding = true;
  const b = lab.buttons || {};
  setLabField('btnFill', b.fill); setLabField('btnFillA', b.fillAlpha);
  setLabField('btnText', b.text); setLabField('btnTextA', b.textAlpha);
  setLabField('btn2Fill', b.secondaryFill); setLabField('btn2FillA', b.secondaryFillAlpha);
  setLabField('btn2Text', b.secondaryText); setLabField('btn2TextA', b.secondaryTextAlpha);
  setLabField('btn2Border', b.secondaryBorder); setLabField('btn2BorderA', b.secondaryBorderAlpha);
  setLabField('btn2Width', b.secondaryWidth);
  const bg = lab.background || {};
  setLabField('bgMode', bg.mode || 'solid');
  setLabField('bgColor', bg.color); setLabField('bgAlpha', bg.alpha);
  setLabField('bgAngle', bg.angle); setLabField('bgStops', bg.count || 3);
  setLabField('appBgOpacity', bg.imageOpacity ?? 100);
  setLabField('appBgFit', bg.imageFit || 'cover');
  setLabField('appBgSize', bg.imageSize ?? 100);
  setLabField('appBgBlur', bg.imageBlur ?? 0);
  paintAppBackgroundThumb(bg.imageUrl || '');
  (bg.colors || []).forEach((color, index) => setLabField(`bgStop${index + 1}`, color));
  (bg.alphas || []).forEach((alpha, index) => setLabField(`bgStopA${index + 1}`, alpha));
  const boxes = lab.containers || {};
  [['light', 'boxLight'], ['mid', 'boxMid'], ['dark', 'boxDark']].forEach(([key, prefix]) => {
    const box = boxes[key] || {};
    setLabField(`${prefix}Fill`, box.fill); setLabField(`${prefix}FillA`, box.fillAlpha);
    setLabField(`${prefix}Border`, box.border); setLabField(`${prefix}BorderA`, box.borderAlpha);
    setLabField(`${prefix}Width`, box.width);
  });
  const headerBox = boxes.header || {};
  const chatBox = boxes.chat || {};
  setLabField('boxHeaderFill', headerBox.fill || boxes.dark?.fill);
  setLabField('boxHeaderFillA', headerBox.fillAlpha ?? boxes.dark?.fillAlpha);
  setLabField('boxChatFill', chatBox.fill || boxes.light?.fill);
  setLabField('boxChatFillA', chatBox.fillAlpha ?? boxes.light?.fillAlpha);
  const fonts = lab.fontColors || {};
  setLabField('fontTabsColor', fonts.tabs?.color); setLabField('fontTabsAlpha', fonts.tabs?.alpha);
  setLabField('fontHeadingColor', fonts.heading?.color); setLabField('fontHeadingAlpha', fonts.heading?.alpha);
  setLabField('fontSubColor', fonts.subheading?.color); setLabField('fontSubAlpha', fonts.subheading?.alpha);
  setLabField('fontReadingColor', fonts.reading?.color); setLabField('fontReadingAlpha', fonts.reading?.alpha);
  const em = lab.emerald || {};
  const emBase = emeraldDefaults();
  setLabField('emAccent', em.accent || emBase.accent.hex); setLabField('emAccentA', em.accentAlpha ?? emBase.accent.alpha);
  setLabField('emHover', em.hover || emBase.hover.hex); setLabField('emHoverA', em.hoverAlpha ?? emBase.hover.alpha);
  setLabField('emLight', em.light || emBase.light.hex); setLabField('emLightA', em.lightAlpha ?? emBase.light.alpha);
  setLabField('emSubtle', em.subtle || emBase.subtle.hex); setLabField('emSubtleA', em.subtleAlpha ?? emBase.subtle.alpha);
  const palette = resolvedPalette(lab);
  setLabField('clayAccent', palette.clay); setLabField('clayAccentA', palette.clayAlpha);
  setLabField('clayHover', palette.hover); setLabField('clayHoverA', palette.hoverAlpha);
  setLabField('clayLight', palette.light); setLabField('clayLightA', palette.lightAlpha);
  setLabField('claySubtle', palette.subtle); setLabField('claySubtleA', palette.subtleAlpha);
  setLabField('inkMain', palette.main); setLabField('inkMainA', palette.mainAlpha);
  setLabField('inkMuted', palette.muted); setLabField('inkMutedA', palette.mutedAlpha);
  setLabField('inkFaint', palette.faint); setLabField('inkFaintA', palette.faintAlpha);
  setLabField('inkDeep', palette.deep); setLabField('inkDeepA', palette.deepAlpha);
  setLabField('panelCanvas', palette.canvas); setLabField('panelCanvasA', palette.canvasAlpha);
  setLabField('glassFill', palette.glass); setLabField('glassFillA', palette.glassAlpha);
  visualLabBinding = false;
  refreshLabVisibility();
}

function seedVisualLabForm() {
  const styles = getComputedStyle(document.documentElement);
  const pick = (name, fallback) => parseCssColor(styles.getPropertyValue(name)) || parseCssColor(fallback) || { hex: fallback, alpha: 100 };
  const canvas = pick('--bg-canvas', '#F1E9DC');
  const surface = pick('--bg-surface', '#FBF7F0');
  const muted = pick('--bg-muted', '#E7DCCB');
  const border = pick('--border-subtle', '#D6CBB8');
  const borderHover = pick('--border-hover', '#BFAE96');
  const clay = pick('--accent-clay', '#B56A4C');
  const clayHover = pick('--accent-hover', '#9A5740');
  const clayLight = pick('--accent-light', '#F2E3DA');
  const claySubtle = pick('--accent-subtle', '#B56A4C');
  const text = pick('--text-main', '#2A221A');
  const mutedText = pick('--text-muted', '#6A5C4D');
  const faintText = pick('--text-light', '#978675');
  const glass = pick('--glass', '#FBF7F0');
  const ink = pick('--ink-deep', '#1C1611');
  writeVisualLabForm({
    buttons: {
      fill: clay.hex, fillAlpha: 100, text: '#FFFFFF', textAlpha: 100,
      secondaryFill: surface.hex, secondaryFillAlpha: 100, secondaryText: text.hex, secondaryTextAlpha: 100,
      secondaryBorder: border.hex, secondaryBorderAlpha: 100, secondaryWidth: 1,
    },
    background: { mode: 'solid', color: canvas.hex, alpha: 100, angle: 180, count: 3, colors: [canvas.hex, muted.hex, surface.hex, border.hex, clay.hex], alphas: [100, 100, 100, 100, 100] },
    containers: {
      light: { fill: surface.hex, fillAlpha: 100, border: border.hex, borderAlpha: 100, width: 1 },
      mid: { fill: muted.hex, fillAlpha: 100, border: borderHover.hex, borderAlpha: 100, width: 1 },
      dark: { fill: glass.hex, fillAlpha: glass.alpha, border: border.hex, borderAlpha: 100, width: 1 },
      header: { fill: glass.hex, fillAlpha: glass.alpha },
      chat: { fill: surface.hex, fillAlpha: 100 },
    },
    fontColors: {
      tabs: mutedText, heading: ink, subheading: text, reading: text,
    },
    emerald: (() => {
      const em = emeraldDefaults();
      return {
        accent: em.accent.hex, accentAlpha: em.accent.alpha,
        hover: em.hover.hex, hoverAlpha: em.hover.alpha,
        light: em.light.hex, lightAlpha: em.light.alpha,
        subtle: em.subtle.hex, subtleAlpha: em.subtle.alpha,
      };
    })(),
    palette: {
      clay: clay.hex, clayAlpha: 100,
      hover: clayHover.hex, hoverAlpha: 100,
      light: clayLight.hex, lightAlpha: 100,
      subtle: claySubtle.hex, subtleAlpha: claySubtle.alpha,
      main: text.hex, mainAlpha: 100,
      muted: mutedText.hex, mutedAlpha: 100,
      faint: faintText.hex, faintAlpha: 100,
      deep: ink.hex, deepAlpha: 100,
      canvas: canvas.hex, canvasAlpha: 100,
      glass: glass.hex, glassAlpha: glass.alpha,
    },
  });
}

function refreshLabVisibility() {
  const gradient = document.getElementById('bgMode')?.value === 'gradient';
  const count = Math.max(2, Math.min(5, labNum('bgStops', 3)));
  document.querySelectorAll('[data-bg-solid]').forEach((el) => { el.hidden = gradient; });
  document.querySelectorAll('[data-bg-gradient]').forEach((el) => {
    const stop = Number(el.dataset.stop || 0);
    el.hidden = !gradient || (stop > 0 && stop > count);
  });
  const sizeRow = document.getElementById('appBgSizeRow');
  if (sizeRow) sizeRow.hidden = document.getElementById('appBgFit')?.value !== 'scale';
}

function applyVisualLab() {
  const root = document.documentElement;
  const lab = currentSettings.visualLab;
  if (!lab) {
    root.removeAttribute('data-visual-lab');
    LAB_VARS.forEach((name) => root.style.removeProperty(name));
    applyThemeLogo('');
    return;
  }
  const buttons = lab.buttons || {};
  const bg = lab.background || {};
  const boxes = lab.containers || {};
  const fonts = lab.fontColors || {};
  const light = boxes.light || {};
  const mid = boxes.mid || {};
  const dark = boxes.dark || {};
  const count = Math.max(2, Math.min(5, Number(bg.count) || 2));
  const colors = Array.isArray(bg.colors) ? bg.colors : [];
  const alphas = Array.isArray(bg.alphas) ? bg.alphas : [];
  const stops = colors.slice(0, count).map((color, index) => {
    const at = count === 1 ? 0 : Math.round((index * 100) / (count - 1));
    return `${labRgba(color, alphas[index] ?? 100)} ${at}%`;
  });
  const page = bg.mode === 'gradient' && stops.length
    ? `linear-gradient(${Number(bg.angle) || 0}deg, ${stops.join(', ')})`
    : labRgba(bg.color, bg.alpha);
  const shieldStops = colors.slice(0, count).map((color, index) => {
    const at = count === 1 ? 0 : Math.round((index * 100) / (count - 1));
    return `${labRgba(color, 100)} ${at}%`;
  });
  const shield = bg.mode === 'gradient' && shieldStops.length
    ? `linear-gradient(${Number(bg.angle) || 0}deg, ${shieldStops.join(', ')})`
    : labRgba(bg.color, 100);
  const set = (name, value) => root.style.setProperty(name, value);
  set('--lab-page-bg', page);
  set('--lab-page-shield', shield);
  const imageUrl = String(bg.imageUrl || '').replace(/["\\\n\r]/g, '');
  const fit = bg.imageFit === 'contain' ? 'contain' : (bg.imageFit === 'scale' ? `${Math.max(20, Math.min(200, Number(bg.imageSize) || 100))}%` : 'cover');
  set('--lab-page-image', imageUrl ? `url("${imageUrl}")` : 'none');
  set('--lab-image-opacity', imageUrl ? String(Math.max(0, Math.min(100, Number(bg.imageOpacity) || 0)) / 100) : '0');
  set('--lab-image-size', fit);
  set('--lab-image-blur', `${Math.max(0, Math.min(24, Number(bg.imageBlur) || 0))}px`);
  set('--lab-btn-fill', labRgba(buttons.fill, buttons.fillAlpha));
  set('--lab-btn-text', labRgba(buttons.text, buttons.textAlpha));
  set('--btn-bg', labRgba(buttons.fill, buttons.fillAlpha));
  set('--btn-text', labRgba(buttons.text, buttons.textAlpha));
  set('--lab-btn2-fill', labRgba(buttons.secondaryFill, buttons.secondaryFillAlpha));
  set('--lab-btn2-text', labRgba(buttons.secondaryText, buttons.secondaryTextAlpha));
  set('--lab-btn2-border', labRgba(buttons.secondaryBorder, buttons.secondaryBorderAlpha));
  set('--lab-btn2-width', `${Number(buttons.secondaryWidth) || 0}px`);
  set('--bg-surface', labRgba(light.fill, light.fillAlpha));
  set('--bg-surface-hover', labRgba(mid.fill, mid.fillAlpha));
  set('--bg-muted', labRgba(mid.fill, mid.fillAlpha));
  set('--border-subtle', labRgba(light.border, light.borderAlpha));
  set('--border-hover', labRgba(mid.border, mid.borderAlpha));
  set('--lab-light-border', labRgba(light.border, light.borderAlpha));
  set('--lab-light-width', `${Number(light.width) || 0}px`);
  set('--lab-mid-border', labRgba(mid.border, mid.borderAlpha));
  set('--lab-mid-width', `${Number(mid.width) || 0}px`);
  set('--lab-dark-bg', labRgba(dark.fill, dark.fillAlpha));
  set('--lab-dark-border', labRgba(dark.border, dark.borderAlpha));
  set('--lab-dark-width', `${Number(dark.width) || 0}px`);
  const header = boxes.header || {};
  const chat = boxes.chat || {};
  set('--lab-header-bg', labRgba(header.fill || dark.fill, header.fillAlpha ?? dark.fillAlpha));
  set('--lab-chat-bg', labRgba(chat.fill || light.fill, chat.fillAlpha ?? light.fillAlpha));
  set('--lab-color-tabs', labRgba(fonts.tabs?.color, fonts.tabs?.alpha));
  set('--lab-color-heading', labRgba(fonts.heading?.color, fonts.heading?.alpha));
  set('--lab-color-sub', labRgba(fonts.subheading?.color, fonts.subheading?.alpha));
  set('--lab-color-reading', labRgba(fonts.reading?.color, fonts.reading?.alpha));
  const em = lab.emerald || {};
  if (em.accent) {
    set('--accent-emerald', labRgba(em.accent, em.accentAlpha ?? 100));
    set('--emerald-hover', labRgba(em.hover || em.accent, em.hoverAlpha ?? 100));
    set('--emerald-light', labRgba(em.light || em.accent, em.lightAlpha ?? 100));
    set('--emerald-subtle', labRgba(em.subtle || em.accent, em.subtleAlpha ?? 12));
    set('--wash-b', labRgba(em.accent, 9));
  } else {
    ['--accent-emerald', '--emerald-hover', '--emerald-light', '--emerald-subtle', '--wash-b'].forEach((name) => root.style.removeProperty(name));
  }
  const palette = resolvedPalette(lab);
  set('--accent-clay', labRgba(palette.clay, palette.clayAlpha ?? 100));
  set('--accent-hover', labRgba(palette.hover || palette.clay, palette.hoverAlpha ?? 100));
  set('--accent-light', labRgba(palette.light || palette.clay, palette.lightAlpha ?? 100));
  set('--accent-subtle', labRgba(palette.subtle || palette.clay, palette.subtleAlpha ?? 14));
  set('--wash-a', labRgba(palette.clay, 10));
  set('--text-main', labRgba(palette.main, palette.mainAlpha ?? 100));
  set('--text-muted', labRgba(palette.muted || palette.main, palette.mutedAlpha ?? 100));
  set('--text-light', labRgba(palette.faint || palette.main, palette.faintAlpha ?? 100));
  set('--ink-deep', labRgba(palette.deep || palette.main, palette.deepAlpha ?? 100));
  set('--glass', labRgba(palette.glass, palette.glassAlpha ?? 92));
  set('--bg-canvas', labRgba(palette.canvas, palette.canvasAlpha ?? 100));
  root.setAttribute('data-visual-lab', 'on');
  applyThemeLogo(lab.logoUrl || '');
}

const DEFAULT_BRAND_MARK = '/static/brand-mark.png?v=1.10.844';

function applyThemeLogo(url) {
  const mark = document.querySelector('.brand-mark');
  if (!mark) return;
  mark.src = url || DEFAULT_BRAND_MARK;
}

function commitVisualLab() {
  if (visualLabBinding) return;
  currentSettings.visualLab = readVisualLabForm();
  applyVisualLab();
  persistFontSettings();
}

function syncVisualLabForm() {
  bindVisualLab();
  if (currentSettings.visualLab) writeVisualLabForm(currentSettings.visualLab);
  else seedVisualLabForm();
}

function bindVisualLab() {
  const pane = document.getElementById('setPaneVisual');
  if (!pane || pane.dataset.labBound) return;
  pane.dataset.labBound = '1';
  const onEdit = (event) => {
    if (visualLabBinding || !event.target.closest('[data-lab-field]')) return;
    const output = event.target.dataset && event.target.dataset.out;
    if (output) {
      const label = document.getElementById(output);
      if (label) label.textContent = `${event.target.value}${event.target.dataset.unit || ''}`;
    }
    refreshLabVisibility();
    commitVisualLab();
  };
  pane.addEventListener('input', onEdit);
  pane.addEventListener('change', onEdit);
}

function resetVisualLab() {
  currentSettings.visualLab = null;
  applyVisualLab();
  seedVisualLabForm();
  persistFontSettings();
  showToast('عادت الألوان إلى الثيم الحالي');
}
window.resetVisualLab = resetVisualLab;
window.applyVisualLab = applyVisualLab;

function paintAppBackgroundThumb(url) {
  const thumb = document.getElementById('appBgThumb');
  const remove = document.getElementById('appBgRemove');
  if (thumb) {
    if (url) {
      thumb.hidden = false;
      thumb.src = url;
    } else {
      thumb.hidden = true;
      thumb.removeAttribute('src');
    }
  }
  if (remove) remove.hidden = !url;
}

async function uploadAppBackground(event) {
  const input = event.target;
  const file = (input.files || [])[0];
  input.value = '';
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  try {
    const response = await fetch('/api/visual/background', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.url) {
      showToast((data && data.detail) || 'تعذر رفع صورة الخلفية');
      return;
    }
    if (!currentSettings.visualLab) commitVisualLab();
    currentSettings.visualLab.background = currentSettings.visualLab.background || {};
    currentSettings.visualLab.background.imageUrl = data.url;
    applyVisualLab();
    persistFontSettings();
    paintAppBackgroundThumb(data.url);
    showToast('تم تعيين صورة الخلفية');
  } catch (error) {
    showToast('تعذر رفع صورة الخلفية');
  }
}

async function removeAppBackground() {
  const current = currentSettings.visualLab?.background?.imageUrl || '';
  const name = String(current).split('?')[0].split('/').pop();
  try {
    const query = name ? `?name=${encodeURIComponent(name)}` : '';
    await fetch(`/api/visual/background${query}`, { method: 'DELETE' });
  } catch (error) {}
  if (currentSettings.visualLab && currentSettings.visualLab.background) {
    currentSettings.visualLab.background.imageUrl = '';
    applyVisualLab();
    persistFontSettings();
  }
  paintAppBackgroundThumb('');
  showToast('أُزيلت صورة الخلفية');
}
window.uploadAppBackground = uploadAppBackground;
window.removeAppBackground = removeAppBackground;

function applyImportedVisualTemplate(custom) {
  if (!custom || typeof custom !== 'object') throw new Error('القالب فارغ');
  if (custom.theme) applyVisualThemePreset(custom.theme, { silent: true });
  if (custom.colors) {
    for (const [k, v] of Object.entries(custom.colors)) {
      if (String(k).startsWith('--') && v) document.documentElement.style.setProperty(k, v);
    }
  }
  if (custom.fonts && typeof custom.fonts === 'object') {
    if (custom.fonts.heading) currentSettings.fontHeading = custom.fonts.heading;
    if (custom.fonts.subheading) currentSettings.fontSubheading = custom.fonts.subheading;
    if (custom.fonts.tabs) currentSettings.fontTabs = custom.fonts.tabs;
    if (custom.fonts.tabsSize) currentSettings.fontTabsSize = tabsFontSizeValue(custom.fonts.tabsSize);
    if (custom.fonts.app) currentSettings.fontApp = custom.fonts.app;
    if (custom.fonts.reading) currentSettings.fontReading = custom.fonts.reading;
    if (typeof populateFontSelects === 'function') populateFontSelects();
    applyFontRoles();
  }
  if (custom.visualLab && typeof custom.visualLab === 'object') {
    currentSettings.visualLab = custom.visualLab;
    applyVisualLab();
    writeVisualLabForm(custom.visualLab);
    paintAppBackgroundThumb(custom.visualLab.background?.imageUrl || '');
    applyManuscriptsFromLab(custom.visualLab);
  }
  persistFontSettings();
  if (custom.textSize) updateTextSize(custom.textSize);
}

function visualTemplatePayload(name) {
  if (typeof commitVisualLab === 'function') commitVisualLab();
  if (currentSettings.visualLab) currentSettings.visualLab.manuscripts = currentManuscriptsBlock();
  const styles = getComputedStyle(document.documentElement);
  const colors = {};
  const remember = (token) => {
    if (!token || !String(token).startsWith('--')) return;
    const value = styles.getPropertyValue(token).trim();
    if (value) colors[token] = value;
  };
  for (const sheet of document.styleSheets) {
    let rules;
    try { rules = sheet.cssRules; } catch { continue; }
    for (const rule of rules || []) {
      if (!rule.style) continue;
      for (let i = 0; i < rule.style.length; i += 1) remember(rule.style[i]);
    }
  }
  for (let i = 0; i < document.documentElement.style.length; i += 1) {
    remember(document.documentElement.style[i]);
  }
  return {
    app: 'almoghni-visual-template',
    name,
    theme: document.documentElement.getAttribute('data-theme') || 'sand',
    textSize: parseInt(localStorage.getItem(STORAGE_KEYS.FONT_SIZE) || '19', 10),
    fonts: {
      heading: currentSettings.fontHeading || '',
      subheading: currentSettings.fontSubheading || '',
      tabs: currentSettings.fontTabs || '',
      tabsSize: tabsFontSize(),
      app: currentSettings.fontApp || '',
      reading: currentSettings.fontReading || '',
    },
    visualLab: currentSettings.visualLab ? cloneVisualData(currentSettings.visualLab) : null,
    colors,
  };
}

function storeImportedTheme(custom) {
  const name = String((custom && custom.name) || '').trim();
  if (!name || !currentSettings.visualLab) return;
  const list = listSavedVisualThemes();
  let rec = list.find((item) => item && item.name === name);
  if (!rec) {
    rec = { id: `saved:${Date.now().toString(36)}`, name };
    currentSettings.savedVisualThemes = list.concat([rec]);
  }
  rec.themePreset = normalizeTheme(custom.theme || currentSettings.themePreset || 'sand');
  rec.visualLab = cloneVisualData(currentSettings.visualLab);
  rec.fonts = snapshotVisualFonts();
  rec.textSize = parseInt(localStorage.getItem(STORAGE_KEYS.FONT_SIZE) || '19', 10);
  currentSettings.activeThemeId = rec.id;
  localStorage.setItem(STORAGE_KEYS.THEME, rec.id);
  fillSavedThemeOptions();
  updateThemeIcon(rec.id);
  persistFontSettings();
}

function currentVisualTemplateName() {
  const saved = findSavedVisualTheme(currentSettings.activeThemeId);
  if (saved && saved.name) return String(saved.name).trim();
  const preset = normalizeTheme(document.documentElement.getAttribute('data-theme') || currentSettings.themePreset || 'sand');
  return (THEME_META[preset] && THEME_META[preset].label) || 'قالب المغني';
}

function safeTemplateFilename(name) {
  return String(name || 'قالب المغني').replace(/[\\/:*?"<>|]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'قالب المغني';
}

async function handleTemplateUpload(e) {
  const file = (e.target.files || [])[0];
  e.target.value = '';
  if (!file) return;
  const filename = file.name.toLowerCase();
  try {
    if (filename.endsWith('.zip')) {
      const body = new FormData();
      body.append('file', file);
      const response = await fetch('/api/visual/template/import', { method: 'POST', body });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.template) {
        showToast(apiErrorDetail(data, 'تعذر استيراد القالب'));
        return;
      }
      applyImportedVisualTemplate(data.template);
      storeImportedTheme(data.template);
      const label = data.name || 'القالب';
      const extras = [data.background_installed ? 'صورة الخلفية' : '', data.logo_installed ? 'الشعار' : '', data.manuscripts_installed ? 'صورة قسم المخطوطات' : ''].filter(Boolean);
      showToast(extras.length ? `تم استيراد قالب «${label}» مع ${extras.join(' و')}` : `تم استيراد قالب «${label}»`);
      return;
    }
    const text = await file.text();
    if (filename.endsWith('.json')) {
      applyImportedVisualTemplate(JSON.parse(text));
      showToast('تم تحميل وتطبيق القالب بنجاح');
    } else if (filename.endsWith('.css')) {
      const style = document.createElement('style');
      style.textContent = text;
      document.head.appendChild(style);
      showToast('تم تطبيق ملف الستايل بنجاح');
    } else {
      showToast('اختر ملف ZIP للقالب');
    }
  } catch (err) {
    showToast('تعذر قراءة ملف التمبلت: ' + err.message);
  }
}

async function exportVisualTemplate() {
  const name = currentVisualTemplateName();
  try {
    const response = await fetch('/api/visual/template/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(visualTemplatePayload(name)),
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      showToast(apiErrorDetail(data, 'تعذر تصدير القالب'));
      return;
    }
    const blob = await response.blob();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `${safeTemplateFilename(name)}.zip`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    showToast(`تم تصدير قالب «${name}»`);
  } catch (error) {
    showToast('تعذر تصدير القالب');
  }
}
window.exportVisualTemplate = exportVisualTemplate;

function currentVisualThemeSnapshot() {
  if (typeof commitVisualLab === 'function') commitVisualLab();
  return {
    themePreset: normalizeTheme(document.documentElement.getAttribute('data-theme') || currentSettings.themePreset || 'sand'),
    visualLab: currentSettings.visualLab ? cloneVisualData(currentSettings.visualLab) : null,
    fonts: snapshotVisualFonts(),
    textSize: parseInt(localStorage.getItem(STORAGE_KEYS.FONT_SIZE) || currentSettings.textSize || '19', 10),
  };
}

async function saveVisualThemeAs() {
  if (typeof showPromptDialog !== 'function') return false;
  const name = await showPromptDialog({
    title: 'حفظ التعديلات باسم',
    message: 'اكتب اسم القالب',
    placeholder: 'مثال: ليلي الهادئ',
    confirmText: 'حفظ',
    cancelText: 'إلغاء',
    icon: 'save',
  });
  if (name == null) return false;
  const trimmed = String(name).trim();
  if (!trimmed) {
    showToast('يرجى كتابة اسم القالب');
    return false;
  }
  const snapshot = currentVisualThemeSnapshot();
  const list = listSavedVisualThemes();
  const existing = list.find((item) => item && item.name === trimmed);
  if (existing) {
    const replace = typeof showConfirmDialog === 'function'
      ? await showConfirmDialog({
          title: 'استبدال القالب',
          message: `يوجد قالب محفوظ باسم «${trimmed}». هل تريد استبداله بهذه التعديلات؟`,
          confirmText: 'استبدال',
          cancelText: 'إلغاء',
          danger: false,
          icon: 'save',
        })
      : true;
    if (!replace) return false;
    existing.themePreset = snapshot.themePreset;
    existing.visualLab = snapshot.visualLab;
    existing.fonts = snapshot.fonts;
    existing.textSize = snapshot.textSize;
    fillSavedThemeOptions();
    applyVisualThemePreset(existing.id, { silent: true });
    showToast(`استُبدل القالب «${trimmed}»`);
    return true;
  }
  const rec = {
    id: `saved:${Date.now().toString(36)}`,
    name: trimmed,
    themePreset: snapshot.themePreset,
    visualLab: snapshot.visualLab,
    fonts: snapshot.fonts,
    textSize: snapshot.textSize,
  };
  currentSettings.savedVisualThemes = list.concat([rec]);
  fillSavedThemeOptions();
  applyVisualThemePreset(rec.id, { silent: true });
  showToast(`حُفظ القالب «${trimmed}» وأُدرج في القائمة`);
  return true;
}
window.saveVisualThemeAs = saveVisualThemeAs;

async function deleteSavedVisualTheme(id) {
  const theme = findSavedVisualTheme(id);
  if (!theme) return;
  const confirmed = typeof showConfirmDialog === 'function'
    ? await showConfirmDialog({
        title: 'حذف النمط',
        message: `سيُحذف النمط «${theme.name}» نهائيًا من قائمة الأنماط. متابعة؟`,
        confirmText: 'حذف',
        cancelText: 'إلغاء',
        danger: true,
        icon: 'trash-2',
      })
    : window.confirm(`حذف النمط «${theme.name}» نهائيًا؟`);
  if (!confirmed) return;
  const wasActive = currentSettings.activeThemeId === id;
  currentSettings.savedVisualThemes = listSavedVisualThemes()
    .filter((item) => item && item.id !== id);
  if (wasActive) {
    applyVisualThemePreset('sand', { silent: true });
  } else {
    fillSavedThemeOptions();
    persistFontSettings();
  }
  if (typeof showToast === 'function') showToast(`حُذف النمط «${theme.name}»`);
}
window.deleteSavedVisualTheme = deleteSavedVisualTheme;

function showThemeSaveChoice(currentName) {
  return new Promise((resolve) => {
    activeDialogResolver = resolve;
    const overlay = getOrCreateDialogOverlay();
    document.getElementById('appDialogTitle').textContent = 'حفظ التغييرات';
    document.getElementById('appDialogMessage').textContent = 'كيف تريد حفظ تعديلات الواجهة البصرية؟';
    document.getElementById('appDialogInputWrapper').style.display = 'none';
    const badge = document.getElementById('appDialogIconBadge');
    badge.className = 'app-dialog-icon-badge primary';
    document.getElementById('appDialogIconContent').innerHTML = '<i data-lucide="save" class="icon"></i>';
    const actions = document.getElementById('appDialogActions');
    actions.innerHTML = `
      <button type="button" class="app-dialog-btn cancel" id="appDialogCancelBtn">
        <span>إلغاء</span>
      </button>
      <button type="button" class="app-dialog-btn cancel" id="appDialogSaveAsBtn">
        <span>حفظ باسم آخر</span>
      </button>
      <button type="button" class="app-dialog-btn confirm-primary" id="appDialogSaveSameBtn">
        <span>${escapeHtml(`حفظ بنفس اسم النمط الحالي (${currentName})`)}</span>
      </button>
    `;
    document.getElementById('appDialogCancelBtn').onclick = () => closeSystemDialog(null);
    document.getElementById('appDialogSaveAsBtn').onclick = () => closeSystemDialog('other');
    document.getElementById('appDialogSaveSameBtn').onclick = () => closeSystemDialog('same');
    overlay.onclick = (e) => {
      if (e.target === overlay) closeSystemDialog(null);
    };
    overlay.classList.add('active');
    if (typeof refreshLucideIcons === 'function') refreshLucideIcons();
  });
}

async function saveVisualChanges() {
  const currentName = currentVisualTemplateName();
  const choice = await showThemeSaveChoice(currentName);
  if (choice === 'other') {
    const saved = await saveVisualThemeAs();
    if (saved && typeof saveAllSettings === 'function') saveAllSettings();
    return;
  }
  if (choice !== 'same') return;
  const snapshot = currentVisualThemeSnapshot();
  const list = listSavedVisualThemes();
  let rec = findSavedVisualTheme(currentSettings.activeThemeId)
    || list.find((item) => item && item.name === currentName);
  if (!rec) {
    rec = { id: `saved:${Date.now().toString(36)}`, name: currentName };
    currentSettings.savedVisualThemes = list.concat([rec]);
  }
  rec.themePreset = snapshot.themePreset;
  rec.visualLab = snapshot.visualLab;
  rec.fonts = snapshot.fonts;
  rec.textSize = snapshot.textSize;
  fillSavedThemeOptions();
  applyVisualThemePreset(rec.id, { silent: true });
  if (typeof saveAllSettings === 'function') saveAllSettings();
}
window.saveVisualChanges = saveVisualChanges;

// عرض رسالة سريعة Toast
function showToast(msg, duration = 3500) {
  let toast = document.getElementById('appGlobalToast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'appGlobalToast';
    document.body.appendChild(toast);
  }
  toast.style.cssText = `
    position: fixed;
    bottom: 30px;
    left: 50%;
    transform: translateX(-50%);
    background: var(--text-main);
    color: var(--btn-text, #FFFFFF);
    padding: 12px 26px;
    border-radius: var(--radius-pill);
    font-family: var(--font-amiri);
    font-size: 15.5px;
    font-weight: 700;
    box-shadow: 0 6px 24px rgba(0,0,0,0.35);
    z-index: 999999 !important;
    opacity: 0;
    transition: opacity 0.25s, transform 0.25s;
    pointer-events: none;
  `;

  toast.textContent = msg;
  toast.style.opacity = '1';
  toast.style.transform = 'translateX(-50%) translateY(0)';

  clearTimeout(toast._timeout);
  toast._timeout = setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(-50%) translateY(8px)';
  }, duration);
}

function setupEventListeners() {
  // اختصارات لوحة المفاتيح
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeSettingsModal();
      closeMaintenanceModal();
      if (typeof closeAgentModal === 'function') closeAgentModal();
    }
  });

  const maintBtn = document.getElementById('systemMaintenanceBtn');
  if (maintBtn) {
    maintBtn.addEventListener('click', (e) => {
      e.preventDefault();
      openMaintenanceModal();
    });
  }
}

// =============================================================================
// مركز الفحص الذاتي والصيانة التلقائية الشاملة للمنظومة
// =============================================================================
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function openMaintenanceModal() {
  const modal = document.getElementById('systemMaintenanceModal');
  if (modal) {
    modal.style.display = 'flex';
    modal.classList.add('active', 'open');
    loadBackupsList();
  }
}

function closeMaintenanceModal() {
  const modal = document.getElementById('systemMaintenanceModal');
  if (modal) {
    modal.style.display = 'none';
    modal.classList.remove('active', 'open');
  }
}

// -----------------------------------------------------------------------------
// مؤشر صحة وموارد السيرفر وتحسين الذاكرة (Server Health & Telemetry)
// -----------------------------------------------------------------------------
let serverHealthPoller = null;

function openServerHealthModal() {
  const modal = document.getElementById('serverHealthModal');
  if (modal) {
    modal.style.display = 'flex';
    modal.classList.add('active', 'open');
    fetchServerHealth(false);
    if (window.lucide && typeof lucide.createIcons === 'function') {
      lucide.createIcons();
    }
  }
}

function closeServerHealthModal() {
  const modal = document.getElementById('serverHealthModal');
  if (modal) {
    modal.style.display = 'none';
    modal.classList.remove('active', 'open');
  }
}

function formatStatCount(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return '—';
  return Math.max(0, Math.trunc(number)).toLocaleString('en-US');
}

function openLibraryStatsModal() {
  const modal = document.getElementById('libraryStatsModal');
  if (!modal) return;
  modal.style.display = 'flex';
  modal.classList.add('active', 'open');
  loadLibraryStats();
  if (window.lucide && typeof lucide.createIcons === 'function') {
    lucide.createIcons();
  }
}

function closeLibraryStatsModal() {
  const modal = document.getElementById('libraryStatsModal');
  if (!modal) return;
  modal.style.display = 'none';
  modal.classList.remove('active', 'open');
}

async function loadLibraryStats() {
  const refreshIcon = document.getElementById('statsRefreshIcon');
  if (refreshIcon) refreshIcon.style.animation = 'spin 0.8s linear infinite';
  try {
    const res = await fetch('/api/stats');
    if (!res.ok) throw new Error('تعذر جلب الإحصائيات');
    const data = await res.json();
    const books = document.getElementById('statBooksCount');
    const texts = document.getElementById('statTextsCount');
    const members = document.getElementById('statMembersCount');
    const membersDetail = document.getElementById('statMembersDetail');
    const textsBadge = document.getElementById('badgeTextsStatus');
    if (books) books.textContent = formatStatCount(data.books);
    if (texts) texts.textContent = data.texts_ready ? formatStatCount(data.texts) : '—';
    if (textsBadge) {
      textsBadge.textContent = data.texts_ready ? 'متصل' : 'غير متصل';
      textsBadge.style.background = data.texts_ready ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.12)';
      textsBadge.style.color = data.texts_ready ? '#10b981' : '#ef4444';
    }
    if (members) members.textContent = formatStatCount(data.members);
    if (membersDetail) {
      const total = Number(data.members_total) || 0;
      const active = Number(data.members) || 0;
      const disabled = Math.max(0, total - active);
      membersDetail.textContent = disabled > 0
        ? `عضو نشط · ${formatStatCount(disabled)} معطّل`
        : 'عضو نشط';
    }
    const projects = document.getElementById('statProjectsCount');
    const chats = document.getElementById('statChatsCount');
    const shares = document.getElementById('statSharesCount');
    if (projects) projects.textContent = formatStatCount(data.projects);
    if (chats) chats.textContent = formatStatCount(data.chats);
    if (shares) shares.textContent = formatStatCount(data.shares);
  } catch (err) {
    const hint = document.getElementById('libraryStatsHint');
    if (hint) hint.textContent = 'تعذر تحديث الإحصائيات';
  } finally {
    if (refreshIcon) refreshIcon.style.animation = '';
  }
}

// تنبيه تنزيل موحّد: أي ملف يُنزَّل من التطبيق (تقرير بحث، سجل قياس،
// مشروع، صورة، جدول...) يعلن نفسه بنافذة باسم الملف وموضعه، فلا تنزيل صامتًا.
(function installDownloadNotifier() {
  if (window._dlNotifierInstalled) return;
  window._dlNotifierInstalled = true;
  function showDownloadNotice(rawName) {
    const name = String(rawName || 'ملف').replace(/[<>&"]/g, '');
    let box = document.getElementById('downloadNoticeBox');
    if (!box) {
      box = document.createElement('div');
      box.id = 'downloadNoticeBox';
      box.style.cssText = 'position:fixed;bottom:22px;inset-inline-start:22px;z-index:99999;background:#1f2937;color:#fff;border:1px solid rgba(255,255,255,.18);border-radius:12px;padding:12px 16px;font-size:13px;line-height:1.8;box-shadow:0 10px 30px rgba(0,0,0,.35);max-width:370px;direction:rtl;font-family:inherit;';
      document.body.appendChild(box);
    }
    box.innerHTML = `⬇️ <b>تم تنزيل الملف بنجاح</b><br><span style="opacity:.88">${name}</span><br><span style="opacity:.62;font-size:12px">ستجده في مجلد التنزيلات (Downloads) في جهازك.</span>`;
    box.style.transition = '';
    box.style.display = 'block';
    box.style.opacity = '1';
    clearTimeout(window._dlNoticeTimer);
    window._dlNoticeTimer = setTimeout(() => {
      box.style.transition = 'opacity .5s';
      box.style.opacity = '0';
      setTimeout(() => { box.style.display = 'none'; }, 520);
    }, 4500);
  }
  window.notifyDownload = showDownloadNotice;
  const origClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function () {
    try {
      const name = this.getAttribute('download') || '';
      const href = this.getAttribute('href') || '';
      if (name || href.startsWith('blob:')) showDownloadNotice(name ? decodeURIComponent(name) : 'ملف');
    } catch (e) { }
    return origClick.apply(this, arguments);
  };
})();

let _researchMetricsCache = null;

function toggleResearchMetrics() {
  const sec = document.getElementById('researchMetricsSection');
  if (!sec) return;
  const show = sec.style.display === 'none';
  sec.style.display = show ? 'block' : 'none';
  if (show) loadResearchMetrics();
}

async function loadResearchMetrics() {
  const summary = document.getElementById('researchMetricsSummary');
  const rows = document.getElementById('researchMetricsRows');
  try {
    const res = await fetch('/api/research-metrics');
    if (!res.ok) throw new Error('unauthorized');
    const data = await res.json();
    _researchMetricsCache = data;
    buildMetricsAdvice(data);
    const s = data.summary || {};
    if (summary) {
      summary.textContent = `بحوث مسجلة: ${s.researches ?? 0} · متوسط الثبوت (ثابت+منقول): ${s.avg_audit_recognition_pct ?? '—'}٪ · وكلاء ساقطون: ${s.agents_failed_total ?? 0} من ${s.agents_total ?? 0} (في ${s.agent_failure_runs ?? 0} بحث) · متوسط المدة: ${s.avg_duration_s ?? '—'} ث · متوسط الحجم: ${s.avg_answer_chars ?? '—'} حرف · دعاوى اتفاق مطلقة: ${s.ijma_unattributed_total ?? 0}`;
    }
    if (rows) {
      const origItems = data.items || [];
      const items = origItems.slice().reverse();
      rows.innerHTML = items.map((it, ri) => {
        const origIdx = origItems.length - 1 - ri;
        const a = it.audit || {};
        const ratio = a.checked ? Math.round(100 * ((a.verified || 0) + (a.relocated || 0)) / a.checked) + '٪' : '—';
        const mins = it.duration_s ? (it.duration_s / 60).toFixed(1) + ' د' : '—';
        const failed = (it.agents_failed || []).length;
        return `<tr style="border-bottom: 1px solid var(--border-subtle);">
          <td style="padding: 6px; max-width: 240px;">${(it.question || '').slice(0, 46)}</td>
          <td style="padding: 6px;">${mins}</td>
          <td style="padding: 6px;">${it.answer_chars ?? '—'}</td>
          <td style="padding: 6px;">${it.witnesses ?? '—'}</td>
          <td style="padding: 6px;">${it.agents_total ?? '—'}</td>
          <td style="padding: 6px; ${failed ? 'color:#ef4444;font-weight:700;' : ''}">${failed}${failed ? ' (' + it.agents_failed.join('، ').slice(0, 40) + ')' : ''}</td>
          <td style="padding: 6px;">${a.checked ?? '—'}</td>
          <td style="padding: 6px;">${a.linked ?? '—'}</td>
          <td style="padding: 6px;">${ratio}</td>
          <td style="padding: 6px;">${a.ijma_unattributed ?? 0}</td>
          <td style="padding: 6px;"><button type="button" class="btn-secondary-action" onclick="downloadResearchReport(${origIdx})" style="font-size: 11px; padding: 4px 9px; white-space: nowrap;">تقرير البحث</button></td></tr>`;
      }).join('') || '<tr><td colspan="11" style="padding: 10px;">لا بحوث مسجلة بعد — يبدأ التسجيل من أول بحث وكلاء منجز.</td></tr>';
    }
  } catch (err) {
    if (summary) summary.textContent = 'تعذر جلب سجل القياس — تأكد من تسجيل الدخول.';
  }
}

function _findAgentConfig(agentName) {
  try {
    const groups = window.agentGroups || JSON.parse(localStorage.getItem('almojtahed_agent_groups') || '[]');
    for (const g of groups || []) {
      for (const ag of g.agents || []) {
        if (ag.name === agentName) return { group: g.name, ...ag };
      }
    }
  } catch (e) { }
  return null;
}

function _agentAlternative(model) {
  return {
    'google/gemini-3.8-flash': '~anthropic/claude-sonnet-latest (أدق تحريرًا وأثبت اتصالًا)',
    'google/gemini-2.5-flash': 'google/gemini-3.8-flash (أقوى جمعًا وتحريرًا)',
    'google/gemini-4-argon': '~anthropic/claude-sonnet-latest (أسرع استجابة وأقل مهلات)',
    'anthropic/claude-opus-5.5': 'openai/gpt-6.1-sol بتفكير high بدل max (الردود الفارغة عند أقصى تفكير تتكرر)',
    '~anthropic/claude-sonnet-latest': 'google/gemini-3.8-flash بسياق أوسع (مليون رمز) إن كانت شواهده كبيرة'
  }[model] || 'نموذج سريع واسع السياق (مليون رمز فأكثر) قوي في الجمع والتلخيص الدقيق';
}

function _agentFixText(name) {
  const cfg = _findAgentConfig(name);
  if (!cfg) return `بدّل نموذجه إلى نموذج سريع واسع السياق قوي في الجمع، وخفّف تفكيره درجة، وقلّل شواهده إلى ٨٠ منتقاة — من بطاقة الوكيل في مجموعته.`;
  const model = cfg.model || 'غير مضبوط';
  const think = cfg.thinking || 'medium';
  const topk = cfg.top_k || cfg.topK || 150;
  const booksN = (cfg.booksScope || cfg.books || []).length;
  let s = `نموذجه الحالي «${model}» بتفكير ${think} وشواهد ${topk}${booksN ? ` ونطاق ${booksN} كتابًا` : ''}. البديل المقترح: ${ _agentAlternative(model)}`;
  if (think === 'max' || think === 'high') s += '؛ مع تخفيف التفكير درجة واحدة لأن المهلات والردود الفارغة تكثر عند التفكير العالي مع الشواهد الكبيرة';
  if (topk > 100) s += `؛ وتقليل الشواهد من ${topk} إلى ٨٠ منتقاة`;
  if (booksN > 25) s += `؛ وتقسيم نطاق كتبه الواسع (${booksN} كتابًا) إلى وكيلين أضيق`;
  return s + ' — يعدَّل من بطاقة الوكيل في مجموعته ثم يعاد البحث.';
}

function researchReportLens(entry) {
  if (typeof window.researchReportLens === 'function' && window.researchReportLens !== researchReportLens) {
    return window.researchReportLens(entry);
  }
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
    discipline: disc, disciplineAr: L.discipline_ar || ar[disc] || 'عام',
    length, lengthAr: L.length_ar || lar[length] || 'متوسط',
    skipMadhhab: L.skip_madhhab_coverage !== false && disc !== 'fiqh',
    skipHadithCore: !!L.skip_hadith_core || !hadithish,
    skipImam: !!L.skip_imam_primary || disc !== 'fiqh',
    skipIjma: !!L.skip_ijma || hadithish,
    charts: !!L.report_charts || length === 'long',
    riskMemo: !!L.report_risk_memo && length === 'long',
    plan: length === 'long',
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
  const sahihaynMissed = lens.hadithish && (a.takhrij_sahihayn_missed || []).length > 0;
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

function downloadResearchReport(idx) {
  const items = (_researchMetricsCache || {}).items || [];
  const it = items[idx];
  if (!it) return;
  const a = it.audit || {};
  const failed = it.agents_failed || [];
  const lensFn = (typeof window.researchReportLens === 'function') ? window.researchReportLens : researchReportLens;
  const verdictFn = (typeof window.researchReportVerdict === 'function') ? window.researchReportVerdict : researchReportVerdict;
  const lens = lensFn(it);
  const { verdict, stampCollapsed, ratio } = verdictFn(a, failed);
  const cell = s => String(s ?? '—').replace(/\s+/g, ' ').replace(/\|/g, '¦').slice(0, 160);
  const L = [];
  L.push('# تقرير بحث — المغني');
  L.push('');
  L.push('| البند | القيمة |', '|---|---|');
  L.push(`| البحث | ${cell(it.question)} |`);
  L.push(`| الفن / الطول | ${lens.disciplineAr} · ${lens.lengthAr} |`);
  L.push(`| المجموعة | ${cell(it.group)} |`);
  L.push(`| المدة | ${it.duration_s ? Math.round(it.duration_s / 60 * 10) / 10 + ' دقيقة' : '—'} |`);
  L.push(`| الحجم | ${it.answer_chars ?? '—'} حرفًا · ${it.witnesses ?? '—'} شاهدًا |`);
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
  if (stampCollapsed) L.push('> انخفاض الثبوت الآلي من انهيار ربط الحواشي؛ لا يُجعل حكمًا بضعف المادة.', '');
  L.push('## الفريق', '');
  L.push(`المرسلون: ${it.agents_total ?? '—'} · الساقطون: ${failed.length}${failed.length ? ' (' + failed.join('، ') + ')' : ''}`);
  const disabledByUser = it.agents_disabled || [];
  if (disabledByUser.length) L.push(`معطّلون بقرارك: ${disabledByUser.join('، ')}`);
  L.push('');
  if (!lens.hadithish || lens.length !== 'concise') {
    L.push('## التوثيق', '');
    L.push(`نقول: ${a.checked ?? '—'} · ثابتة: ${a.verified ?? '—'} · غير ثابتة: ${a.unverified ?? '—'}`
      + (ratio !== null && !stampCollapsed ? ` · النسبة: ${ratio}٪` : ''));
    L.push('');
  }
  const madhhabGaps = lens.skipMadhhab ? [] : (a.madhhab_coverage_gaps || []);
  if (madhhabGaps.length) {
    L.push('### قصور استغراق المذاهب');
    madhhabGaps.forEach(g => L.push(`- ${g.madhhab}: ${g.books} كتابًا / ${g.layers} طبقة`));
    L.push('');
  }
  const coreGaps = lens.skipHadithCore ? [] : (a.hadith_core_gaps || []).filter(g => Number(g.ring || 99) <= (lens.hadithCoreMaxRing || 1));
  if (coreGaps.length) {
    L.push('### فجوات أصول الحديث');
    coreGaps.forEach(g => L.push(`- ${g.work}`));
    L.push('');
  }
  if (lens.hadithish && (a.takhrij_sahihayn_missed || []).length) {
    L.push('### تخريج ناقص من الصحيحين');
    a.takhrij_sahihayn_missed.slice(0, 8).forEach(x => L.push(`- ${x.book || ''} ${x.part || ''}-${x.page || ''}`));
    L.push('');
  }
  if (typeof buildRiskRegisterMd === 'function') {
    L.push(buildRiskRegisterMd(it.risk_events || [], {
      verdict: it.risk_verdict, officer: it.risk_officer, dropLow: true, openOnly: true
    }));
  }
  if (lens.charts) {
    L.push('', '## الرسوم', '', '<div id="rrDashMount"></div>', '');
  }
  if (lens.plan && it.research_plan) L.push('', '## خطة البحث', '', it.research_plan);
  L.push('', '> التقرير بوصلة تنبيه آلية، لا بديل عن قراءة متن البحث.');
  if (typeof showMarkdownReport === 'function') {
    showMarkdownReport(L.join('\n'), 'تقرير-بحث-' + (it.chat_id || idx) + '.md', it);
    return;
  }
  const blob = new Blob(['\ufeff' + L.join('\n')], { type: 'text/markdown;charset=utf-8' });
  const dl = document.createElement('a');
  dl.href = URL.createObjectURL(blob);
  dl.download = 'تقرير-بحث-' + (it.chat_id || idx) + '.md';
  dl.click();
  URL.revokeObjectURL(dl.href);
}

function buildMetricsAdvice(data) {
  const box = document.getElementById('researchMetricsAdvice');
  if (!box) return;
  const items = data.items || [];
  if (!items.length) { box.style.display = 'none'; return; }
  const advice = [];
  // 1) الوكلاء الساقطون: اقتراح مسمى لكل وكيل بنموذجه الحالي
  const failCount = {};
  items.forEach(it => (it.agents_failed || []).forEach(n => { failCount[n] = (failCount[n] || 0) + 1; }));
  Object.entries(failCount).forEach(([name, count]) => {
    const cfg = _findAgentConfig(name);
    const alt = {
      'google/gemini-3.8-flash': '~anthropic/claude-sonnet-latest (أدق تحريرًا وأثبت اتصالًا)',
      'google/gemini-2.5-flash': 'google/gemini-3.8-flash (أقوى جمعًا وتحريرًا)',
      'google/gemini-4-argon': '~anthropic/claude-sonnet-latest (أسرع استجابة وأقل مهلات)',
      'anthropic/claude-opus-5.5': 'openai/gpt-6.1-sol بتفكير high بدل max (الردود الفارغة عند أقصى تفكير تتكرر)',
      '~anthropic/claude-sonnet-latest': 'google/gemini-3.8-flash بسياق أوسع (مليون رمز) إن كانت شواهده كبيرة'
    };
    let line = `🔧 <b>${name}</b> سقط في ${count} بحث: `;
    if (cfg) {
      const model = cfg.model || 'غير مضبوط';
      const think = cfg.thinking || 'medium';
      const topk = cfg.top_k || cfg.topK || 150;
      const booksN = (cfg.booksScope || cfg.books || []).length;
      line += `نموذجه الحالي «${model}» بتفكير ${think} وشواهد ${topk}${booksN ? ` ونطاق ${booksN} كتابًا` : ''}. جرّب: `;
      line += `تبديل النموذج إلى ${alt[model] || 'نموذج سريع واسع السياق (١مليون رمز فأكثر) قوي في الجمع والتلخيص'}؛ `;
      line += think === 'max' || think === 'high' ? 'وتخفيف التفكير درجة واحدة (المهلات تكثر عند التفكير العالي مع الشواهد الكبيرة)؛ ' : '';
      line += topk > 100 ? `وتقليل الشواهد من ${topk} إلى ٨٠ منتقاة؛ ` : '';
      line += booksN > 25 ? `وتقسيم نطاق كتبه الواسع (${booksN}) إلى وكيلين أضيق؛ ` : '';
      line += 'من بطاقة الوكيل في مجموعته.';
    } else {
      line += 'بدّل نموذجه إلى نموذج سريع واسع السياق قوي في الجمع، وخفّف تفكيره درجة، وقلّل شواهده إلى ٨٠ منتقاة من بطاقته.';
    }
    advice.push(line);
  });
  // 2) آخر بحث: مؤشرات تستدعي معالجة
  const last = items[items.length - 1];
  const a = (last && last.audit) || {};
  if (a.checked) {
    const ratio = Math.round(100 * ((a.verified || 0) + (a.relocated || 0)) / a.checked);
    if (ratio < 65) advice.push(`📉 ثبوت آخر بحث ${ratio}٪ (دون عتبة ٦٥٪): راجع يدويًا النقول «غير الثابتة» المهمة في سجل تدقيقه قبل اعتماده، وقلّل شواهد وكلاء المسح الواسع لصالح شواهد أضيق منتقاة في كتب الطبقات.`);
    if (a.linked != null && a.checked && a.linked / a.checked < 0.8) advice.push(`🔗 ربط الحواشي في آخر بحث ${a.linked}/${a.checked} (دون ٨٠٪): أكثر النقول خارج عين التدقيق؛ عالجها بطلب إحالات مرقمة ملاصقة لكل نقل في توجيه المدير.`);
  }
  if ((a.ijma_unattributed || 0) > 0) advice.push(`⚖️ في آخر بحث ${a.ijma_unattributed} دعوى اتفاق مطلقة بلا نسبة: حرّرها بنقل من كتب الإجماع (ابن المنذر، مراتب ابن حزم) أو خفّفها إلى «الجمهور».`);
  if (last && last.duration_s > 1800) advice.push(`⏱ مدة آخر بحث ${Math.round(last.duration_s / 60)} دقيقة: قلّل extract_count لوكلاء الجمع والمسح إلى ١٥٠، وأبقِ العمق لوكلاء التحرير والمناظرة فقط.`);
  if (!advice.length) {
    box.innerHTML = '<b>حلول يدوية مقترحة:</b> لا تنبيهات معالجة على البحوث المسجلة — المؤشرات ضمن العتبات.';
  } else {
    box.innerHTML = '<b>حلول يدوية مقترحة لتجويد البحث (من مؤشرات سجلك):</b><br>' + advice.join('<br>');
  }
  box.style.display = 'block';
}

function exportResearchMetrics() {
  if (!_researchMetricsCache) { loadResearchMetrics(); return; }
  const esc = v => {
    const s = String(v ?? '');
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  };
  const head = ['التاريخ', 'البحث', 'المجموعة', 'نموذج المدير', 'المدة (ثانية)', 'المدة (دقيقة)', 'حروف الجواب', 'الشواهد', 'الشواهد المجمعة', 'الوكلاء', 'عدد الساقطين', 'الوكلاء الساقطون', 'معطّلون قصدًا', 'نقول مفحوصة', 'نقول مربوطة', 'ثابت', 'غير ثابت', 'ثابت في غير موضعه', 'نسبة الثبوت %', 'تنبيهات وسيط', 'دعاوى إجماع', 'اتفاق مطلق بلا نسبة', 'كتب محال إليها', 'قناة دلالية معززة', 'شواهد دلالية'];
  const lines = [head.join(',')];
  (_researchMetricsCache.items || []).forEach(it => {
    const a = it.audit || {};
    const ratio = a.checked ? Math.round(1000 * ((a.verified || 0) + (a.relocated || 0)) / a.checked) / 10 : '';
    lines.push([
      it.ts || '', it.question || '', it.group || '', it.manager_model || '',
      it.duration_s ?? '', it.duration_s ? Math.round(it.duration_s / 6) / 10 : '',
      it.answer_chars ?? '', it.witnesses ?? '', it.citations_collected ?? '',
      it.agents_total ?? '', (it.agents_failed || []).length, (it.agents_failed || []).join('؛ '),
      (it.agents_disabled || []).join('؛ '),
      a.checked ?? '', a.linked ?? '', a.verified ?? '', a.unverified ?? '', a.relocated ?? '',
      ratio, a.tier_warnings ?? '', a.ijma_flags ?? '', a.ijma_unattributed ?? '', a.cited_books ?? '',
      ({ active: 'مفعّلة وباحثة', unavailable: 'مفعّلة وغير متوفرة', disabled: 'معطّلة بقرار الباحث' })[a.semantic_channel] || '', a.semantic_witnesses ?? ''
    ].map(esc).join(','));
  });
  // BOM ليتعرف Excel على العربية (UTF-8) بلا رموز مشوشة
  const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'سجل-قياس-البحوث.csv';
  a.click();
  URL.revokeObjectURL(a.href);
}

function downloadResearchMetricsGuide() {
  const guide = `شرح قراءة «سجل قياس البحوث» في المغني
====================================

ما هذا السجل؟
-------------
سجل قياس البحوث محاسبة آلية تُكتب مع كل بحث ينفّذه فريق وكلاء، بمؤشرات
ثابتة لا تتغير من بحث لآخر، حتى يعرف الباحث قوة البحث الذي بين يديه
بأرقام، وحتى تُقاس جودة المنظومة عبر الإصدارات قياسًا واحدًا لا بانطباعات.

كيف تقرأ الجدول سطرًا سطرًا؟
-----------------------------
كل سطر بحث واحد. والأعمدة:

• التاريخ والبحث والمجموعة ونموذج المدير: تعريف بالبحث والفريق والنموذج
  الذي تولّى التوليف النهائي.

• المدة: زمن البحث كله من إرسال الطلب إلى اكتمال الجواب. بحوث الوكلاء
  الموسوعية تدور غالبًا بين ١٥ و٣٥ دقيقة؛ قصرها جدًا مع حجم كبير علامة
  استعجال تستحق النظر.

• حروف الجواب: طول المتن الخالص تقريبًا. لا علاقة له بالجودة وحده؛ يقارن
  بطلبك: فإن طلبت مختصرًا وخرج مطولًا فهذا خلل انضباط لا ثراء.

• الشواهد: عدد المقاطع الموثقة المعروضة على المدير في التوليف. كثرتها
  بلا ثبوت عالٍ تعني جمعًا واسعًا وانتقاء ضعيفًا.

مؤشرات الفريق (الوكلاء):
------------------------
• الوكلاء: عدد وكلاء الفريق الذين أُرسلوا فعلًا في هذا البحث.

• الساقطون: وكلاء تعذّر وصول تقريرهم التحريري رغم إعادة محاولة الاتصال
  بنموذجهم ثم بنموذج بديل مناظر. «ساقط» لا يعني أن قسمه غائب من البحث؛
  يعني أن قسمه بُني على بطاقات الشواهد المستخرجة من كتبه وعلى بطاقات
  الخلاف والمقارنة، لا على تقرير محرر من الوكيل نفسه. وهو معلن في متن
  البحث وفي ذيله («تنبيه اكتمال الفريق») بأسماء الساقطين.
  القراءة السليمة: ساقط واحد من ستة عشر يُحتمل ويُنتبه لقسمه عند القراءة؛
  ثلاثة فأكثر تعني أن البحث ناقص الأركان ويستحق إعادة توليد لا اعتمادًا.

مؤشرات التدقيق التوثيقي (قلب السجل):
------------------------------------
التدقيق يطابق النقول المنقولة بين «...» في الجواب على صفحات كتبها، وهو
تدقيق غير مدمر: لا يحذف ولا يعدل، بل يحصي وينبه للمراجعة البشرية.

• مفحوص: عدد النقول التي دخلت الفحص أصلًا. ليس كل نقول الجواب؛ فما لم
  يرتبط بحاشيته لم يدخل. فإذا قرأت «مفحوص ٣١» والجواب فيه نقول كثيرة،
  فاعلم أن عين التدقيق لم تصل إلى الباقي، لا أنها حكمت عليه.

• مربوط: من المفحوص، ما رُبط بحاشيته وكتاب إحالته. نسبة المربوط إلى
  المفحوص تقيس وصول التدقيق؛ المستهدف ٨٠٪ فأعلى.

• ثابت: نقل وُجد مطابقًا (حرفيًا أو بفروق تنقيط ورسم) في كتاب إحالته
  وعلى صفحته أو قريبًا منها. هذا أقوى مؤشرات صحة النقل.

• ثابت في غير موضعه: النقل موجود حرفيًا لكن في كتاب آخر من الشواهد أو
  غير صفحة إحالته؛ تنبيه ربط: أعد ضبط الإحالة لا تهم النقل بالبطلان.

• غير ثابت آليًا: لم يُعثر عليه في كتاب إحالته ولا في كتب الشواهد بفحص
  آلي متسامح. ليس حكمًا باختلاقه؛ قد يكون نقلًا بالمعنى أو من طبعة أخرى
  أو بتقديم وتأخير. موضعه: مراجعة بشرية للمواضع المهمة منه قبل الاعتماد
  الأكاديمي، ولا يهمل الجملةَ لأن بعض نقوله لم يثبت.

• نسبة الثبوت: (ثابت + ثابت في غير موضعه) ÷ مفحوص. عتبة الاعتماد
  المقترحة ٦٥٪ فأعلى؛ ودونها يقرأ البحث بوصفه مسودة تحتاج تحققًا،
  ولا سيما إذا اقترنت بسقوط وكلاء.

تنبيهات الضبط:
--------------
• تنبيهات وسيط: نقول قامت حاشيتها على موسوعة مقارنة وحدها سندًا وحيدًا.
  الوسائط مشروعة للمقارنة والضبط بجانب أصل، ممنوعة سندًا وحيدًا لمتن
  حديث أو قول مذهبي. كل تنبيه يعني: هذا النقل يحتاج أصله قبل الاعتماد.

• دعاوى إجماع: مواضع ادعى فيها المتن إجماعًا أو اتفاقًا ولا نقل ظاهر من
  كتب الإجماع في الشواهد. الإجماع أثقل الدعاوى؛ موضعه كتاب الإجماع لا
  انطباع الكاتب.

• اتفاق مطلق بلا نسبة: دعاوى «اتفقوا/باتفاق المذاهب/لا نزاع» المطلقة من
  عند الكاتب بلا نسبة لقائل أو كتاب، ولو وجدت كتب إجماع في البحث.
  تحريرها بنقل موثق أو تخفيفها إلى «الجمهور». المستهدف صفر.

• كتب محال إليها: عدد الكتب المختلفة التي أحالت إليها حواشي الجواب
  فعلًا؛ يقارن بعدد الشواهد ليعرف اتساع قاعدة البحث من ضيقها.

كيف تحكم على بحث من سطره؟ قاعدة سريعة:
--------------------------------------
بحث قوي: ساقطون ٠-١، ثبوت ٦٥٪ فأعلى، مربوط ٨٠٪ فأعلى، اتفاق مطلق صفر.
بحث مقبول بتنبيه: ساقطون ٢، أو ثبوت ٥٠-٦٥٪: اعتمده مسودة وحرر مواضعه
المنبهة (غير الثابت المهم، والوسيط الوحيد، والاتفاق المطلق).
بحث ضعيف: ساقطون ٣ فأكثر أو ثبوت دون ٥٠٪: أعد توليده ولا تعتمده مرجعًا.
وكل حكم من هذه بلا قراءة المتن ناقص؛ فالسجل بوصلة تنبيه لا بديل عن النظر.

حلول يدوية مقترحة:
-------------------
تحت جدول السجل تظهر «حلول يدوية مقترحة» مشتقة من مؤشرات بحوثك نفسها:
لكل وكيل ساقط اقتراح بنموذجه الحالي وبديل مسمى أو موصوف (سريع واسع
السياق قوي في الجمع)، وتخفيف تفكيره درجة، وتقليل شواهده أو تقسيم نطاق
كتبه — تنفذها من بطاقة الوكيل في مجموعته ثم تعيد البحث. ولانخفاض الثبوت
أو الربط أو دعاوى الاتفاق معالجاتها المكتوبة تحت الجدول بعينها.

أين يظهر كل هذا في الجواب نفسه؟
--------------------------------
ذيل كل بحث يحمل «سجل التدقيق الآلي (غير مدمر)» بأرقامه وتغطية طبقات
المذاهب وتنبيهاته، و«تنبيه اكتمال الفريق» إن سقط وكيل. وسجل القياس هنا
يجمع تلك الأرقام عبر بحوثك كلها للمقارنة والتتبع.
`;
  const blob = new Blob(['\ufeff' + guide], { type: 'text/plain;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'شرح-قراءة-سجل-قياس-البحوث.txt';
  a.click();
  URL.revokeObjectURL(a.href);
}

function renderCloudServerCard(cloud) {
  const connected = !!(cloud && cloud.connected);
  const pulseDot = document.getElementById('serverPulseDot');
  const healthBtn = document.getElementById('serverHealthBtn');
  const modalLiveDot = document.getElementById('modalLiveDot');
  const summaryText = document.getElementById('serverHealthSummaryText');
  const iconBox = document.getElementById('cloudServerIconBox');
  const badge = document.getElementById('badgeCloudServerStatus');
  const stateEl = document.getElementById('statCloudServerState');
  const modeEl = document.getElementById('statCloudServerMode');
  const latEl = document.getElementById('statCloudServerLatency');
  const booksEl = document.getElementById('statCloudServerBooks');
  const errEl = document.getElementById('statCloudServerError');

  // الأيقونة العلوية تعكس مباشرة حالة الاتصال بسيرفر المغني السحابي: أخضر إن كان متصلًا وإلا أحمر
  if (pulseDot) {
    pulseDot.className = 'status-pulse-dot ' + (connected ? 'status-green' : 'status-red');
  }
  if (healthBtn) {
    const msPart = connected && cloud.latency_ms ? ` (${cloud.latency_ms}ms)` : '';
    healthBtn.title = connected
      ? `متصل بسيرفر المغني السحابي${msPart} — انقر لعرض حالة السيرفر وموارد الجهاز`
      : 'انقطع الاتصال بسيرفر المغني السحابي — انقر لعرض التفاصيل وموارد الجهاز';
  }
  if (modalLiveDot) {
    modalLiveDot.style.backgroundColor = connected ? '#10b981' : '#ef4444';
  }
  if (summaryText) {
    summaryText.textContent = (cloud && cloud.label) || (connected ? 'متصل بسيرفر المغني السحابي' : 'انقطع الاتصال بسيرفر المغني السحابي');
  }
  if (iconBox) {
    iconBox.style.background = connected ? 'rgba(16, 185, 129, 0.14)' : 'rgba(239, 68, 68, 0.14)';
    iconBox.style.color = connected ? '#10b981' : '#ef4444';
  }
  if (badge) {
    badge.textContent = connected ? 'متصل ⚡' : 'غير متصل ⚠️';
    badge.style.color = connected ? '#10b981' : '#ef4444';
    badge.style.background = connected ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.14)';
  }
  if (stateEl) {
    stateEl.textContent = connected ? 'متصل بسيرفر المغني السحابي ومستقر' : 'انقطع الاتصال بسيرفر المغني السحابي';
    stateEl.style.color = connected ? '#10b981' : '#ef4444';
  }
  if (modeEl) {
    modeEl.textContent = (cloud && cloud.mode_label) || '—';
  }
  if (latEl) {
    latEl.textContent = connected && cloud && cloud.latency_ms ? `${cloud.latency_ms} مللي ثانية` : '—';
  }
  if (booksEl) {
    const bks = Number((cloud && cloud.books_indexed) || 0);
    booksEl.textContent = bks > 0 ? `${bks.toLocaleString('en-US')} كتاب` : '—';
  }
  if (errEl) {
    if (!connected && cloud && cloud.error) {
      errEl.style.display = 'block';
      errEl.textContent = `تفاصيل الانقطاع: ${cloud.error}`;
    } else {
      errEl.style.display = 'none';
      errEl.textContent = '';
    }
  }
}

window._applyCloudServerHealthIndicators = renderCloudServerCard;

async function fetchServerHealth(showToast = false) {
  const refreshIcon = document.getElementById('serverRefreshIcon');
  if (refreshIcon) refreshIcon.style.animation = 'spin 0.8s linear infinite';

  try {
    const url = showToast ? '/api/system/resources?force=1' : '/api/system/resources';
    const res = await fetch(url);
    if (!res.ok) throw new Error('تعذر جلب قراءات السيرفر');
    const data = await res.json();

    // 1. تحديث حالة الاتصال بسيرفر المغني السحابي والأيقونة العلوية
    const cloud = data.cloud_server || {
      connected: data.health_color === 'green',
      color: data.health_color === 'green' ? 'green' : 'red',
      label: data.health_label || (data.health_color === 'green' ? 'متصل بسيرفر المغني السحابي' : 'انقطع الاتصال بسيرفر المغني السحابي'),
    };
    renderCloudServerCard(cloud);
    if (typeof window._syncRemoteShamelaCloudStatus === 'function') {
      window._syncRemoteShamelaCloudStatus(cloud);
    }

    // 2. تحديث قراءات الرام (RAM)
    if (data.memory) {
      const ramPct = data.memory.percent || 0;
      const statRamVal = document.getElementById('statRamVal');
      const badgeRamStatus = document.getElementById('badgeRamStatus');
      const barRam = document.getElementById('barRam');
      const statRamDetail = document.getElementById('statRamDetail');
      const statRamFree = document.getElementById('statRamFree');

      if (statRamVal) statRamVal.textContent = `${data.memory.used_gb} GB (${ramPct}%)`;
      if (badgeRamStatus) {
        badgeRamStatus.textContent = `${ramPct}%`;
        badgeRamStatus.style.color = ramPct > 85 ? '#ef4444' : (ramPct > 75 ? '#f59e0b' : '#10b981');
      }
      if (barRam) {
        barRam.style.width = `${Math.min(100, Math.max(5, ramPct))}%`;
        barRam.style.background = ramPct > 85 ? 'linear-gradient(90deg, #f59e0b, #ef4444)' : 'linear-gradient(90deg, #10b981, #3b82f6)';
      }
      if (statRamDetail) statRamDetail.textContent = `مستخدم: ${data.memory.used_gb} GB من ${data.memory.total_gb} GB`;
      if (statRamFree) statRamFree.textContent = `شاغر: ${data.memory.free_gb} GB`;
    }

    // 3. تحديث قراءات القرص (Disk)
    if (data.disk) {
      const diskPct = data.disk.percent || 0;
      const statDiskVal = document.getElementById('statDiskVal');
      const badgeDiskStatus = document.getElementById('badgeDiskStatus');
      const barDisk = document.getElementById('barDisk');
      const statDiskDetail = document.getElementById('statDiskDetail');
      const statDiskFree = document.getElementById('statDiskFree');

      if (statDiskVal) statDiskVal.textContent = `${data.disk.used_gb} GB (${diskPct}%)`;
      if (badgeDiskStatus) {
        badgeDiskStatus.textContent = `${diskPct}%`;
        badgeDiskStatus.style.color = diskPct > 88 ? '#ef4444' : (diskPct > 80 ? '#f59e0b' : '#10b981');
      }
      if (barDisk) {
        barDisk.style.width = `${Math.min(100, Math.max(5, diskPct))}%`;
        barDisk.style.background = diskPct > 88 ? 'linear-gradient(90deg, #f59e0b, #ef4444)' : 'linear-gradient(90deg, #10b981, #f59e0b)';
      }
      if (statDiskDetail) statDiskDetail.textContent = `مستخدم: ${data.disk.used_gb} GB من ${data.disk.total_gb} GB`;
      if (statDiskFree) statDiskFree.textContent = `شاغر: ${data.disk.free_gb} GB`;
    }

    renderGpuCard(data.gpu || {});

    if (showToast && typeof showAlertDialog === 'function') {
      showAlertDialog({
        title: 'تم تحديث القراءات',
        message: cloud.connected
          ? 'تم التحقق من الاتصال بسيرفر المغني السحابي وتحديث مؤشرات الموارد الحية بنجاح.'
          : 'تم تحديث مؤشرات الموارد، لكن تعذر الاتصال بسيرفر المغني السحابي حاليًا.',
        type: cloud.connected ? 'success' : 'warning'
      });
    }
  } catch (err) {
    console.warn('Server health check notice:', err);
    renderCloudServerCard({
      connected: false,
      color: 'red',
      label: 'انقطع الاتصال بسيرفر المغني',
      error: (err && err.message) || 'تعذر الوصول إلى الخادم',
    });
  } finally {
    if (refreshIcon) refreshIcon.style.animation = '';
  }
}

function renderGpuCard(gpu) {
  const badge = document.getElementById('badgeGpuStatus');
  const name = document.getElementById('statGpuName');
  const memory = document.getElementById('statGpuMemory');
  const util = document.getElementById('statGpuUtil');
  const osName = document.getElementById('statGpuOs');
  const driver = document.getElementById('statGpuDriver');
  const appLink = document.getElementById('statGpuApp');
  const hint = document.getElementById('statGpuHint');
  const usageWrap = document.getElementById('gpuUsageWrap');
  const bar = document.getElementById('barGpu');
  const enableWrap = document.getElementById('gpuEnableWrap');
  const active = !!gpu.app_active;
  const present = !!gpu.present;
  if (badge) {
    badge.textContent = gpu.status_label || 'غير موجود';
    badge.style.color = active ? '#10b981' : (present && gpu.driver_ready ? '#f59e0b' : '#ef4444');
    badge.style.background = active ? 'rgba(16, 185, 129, 0.15)' : 'rgba(148, 163, 184, 0.15)';
  }
  if (name) name.textContent = present ? (gpu.name || 'كرت شاشة') : 'لا يوجد كرت شاشة';
  if (osName) osName.textContent = gpu.os_name || '—';
  if (driver) {
    if (!present) driver.textContent = '—';
    else if (gpu.driver) driver.textContent = gpu.driver_ready ? gpu.driver : `${gpu.driver} · غير مفعّل`;
    else driver.textContent = gpu.driver_ready ? 'مفعّل' : 'غير مفعّل';
  }
  if (appLink) {
    appLink.textContent = active ? 'يعمل مع التطبيق' : (present ? 'لا يعمل مع التطبيق' : '—');
    appLink.style.color = active ? '#10b981' : 'inherit';
    appLink.style.fontWeight = active ? '700' : '400';
  }
  const hasMemory = gpu.memory_total_gb != null && Number.isFinite(Number(gpu.memory_total_gb));
  if (memory) {
    if (hasMemory) memory.textContent = `الذاكرة: ${gpu.memory_used_gb ?? '—'} / ${gpu.memory_total_gb} GB`;
    else if (gpu.cores) memory.textContent = `${gpu.cores} نواة`;
    else memory.textContent = present ? (gpu.vendor || '') : '';
  }
  if (util) {
    util.textContent = gpu.utilization != null && Number.isFinite(Number(gpu.utilization)) ? `الاستخدام ${gpu.utilization}%` : '';
  }
  const percent = gpu.memory_percent == null ? NaN : Number(gpu.memory_percent);
  if (usageWrap) usageWrap.style.display = Number.isFinite(percent) ? 'block' : 'none';
  if (bar && Number.isFinite(percent)) bar.style.width = `${Math.min(100, Math.max(4, percent))}%`;
  if (hint) {
    hint.style.display = gpu.hint ? 'block' : 'none';
    hint.textContent = gpu.hint || '';
  }
  if (enableWrap) enableWrap.hidden = true;
}

async function optimizeServerMemory() {
  const btn = document.getElementById('btnOptimizeServer');
  const feedback = document.getElementById('telemetryFeedbackMsg');
  const originalText = btn ? btn.innerHTML : '';

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = '<span>جاري تنظيف الذاكرة... ⏳</span>';
  }

  try {
    const res = await fetch('/api/system/optimize', { method: 'POST' });
    const data = await res.json();

    if (feedback) {
      feedback.style.display = 'block';
      feedback.style.background = 'rgba(16, 185, 129, 0.12)';
      feedback.style.color = '#10b981';
      feedback.textContent = data.message || 'تم تنظيف الكاش والذاكرة المؤقتة بنجاح!';
      setTimeout(() => { feedback.style.display = 'none'; }, 6000);
    }

    await fetchServerHealth(false);
  } catch (err) {
    if (feedback) {
      feedback.style.display = 'block';
      feedback.style.background = 'rgba(239, 68, 68, 0.12)';
      feedback.style.color = '#ef4444';
      feedback.textContent = 'تعذر إجراء التحسين: ' + err.message;
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = originalText;
      if (window.lucide && typeof lucide.createIcons === 'function') {
        lucide.createIcons();
      }
    }
  }
}


// بدء الفحص الدوري لموارد السيرفر كل 30 ثانية
if (typeof window !== 'undefined') {
  window.addEventListener('DOMContentLoaded', () => {
    fetchServerHealth(false);
    if (!serverHealthPoller) {
      serverHealthPoller = setInterval(() => {
        fetchServerHealth(false);
      }, 30000);
    }
  });
}

// -----------------------------------------------------------------------------
// إدارة واسترجاع النسخ الاحتياطية (Backup & Restore)
// -----------------------------------------------------------------------------
let currentBackupsList = [];

async function loadBackupsList() {
  const select = document.getElementById('backupSelectDropdown');
  const btn = document.getElementById('btnRestoreBackup');
  if (!select) return;

  select.innerHTML = '<option value="">جارٍ فحص وجلب النسخ الاحتياطية... ⏳</option>';
  try {
    const res = await fetch('/api/system/backups');
    if (!res.ok) throw new Error('فشل جلب قائمة النسخ');
    const data = await res.json();
    const backups = data.backups || [];
    currentBackupsList = backups;

    if (backups.length === 0) {
      select.innerHTML = '<option value="">لا توجد نسخ احتياطية محفوظة حالياً</option>';
      if (btn) btn.disabled = true;
      return;
    }

    let html = '';
    backups.forEach((b, idx) => {
      const selected = (idx === 0) ? 'selected' : '';
      html += `<option value="${escapeHtml(b.id)}" ${selected}>${escapeHtml(b.label)}</option>`;
    });
    select.innerHTML = html;
    if (btn) btn.disabled = false;
  } catch (err) {
    console.error('Error loading backups:', err);
    select.innerHTML = `<option value="">خطأ: ${escapeHtml(err.message)}</option>`;
    if (btn) btn.disabled = true;
  }
}

function promptRestoreBackup() {
  const select = document.getElementById('backupSelectDropdown');
  const feedback = document.getElementById('restoreStatusFeedback');
  if (!select || !feedback) return;

  const backupId = select.value;
  if (!backupId) {
    showToast('⚠️ يرجى اختيار نسخة احتياطية من القائمة أولاً');
    return;
  }

  const backupObj = currentBackupsList.find(b => b.id === backupId) || { id: backupId, label: backupId };

  feedback.style.display = 'block';
  feedback.innerHTML = `
    <div style="background: rgba(239, 68, 68, 0.08); border: 1.5px solid rgba(239, 68, 68, 0.35); border-radius: 8px; padding: 16px; margin-top: 6px;">
      <div style="display: flex; align-items: center; gap: 8px; font-weight: 700; color: #ef4444; font-size: 14px; margin-bottom: 6px;">
        <span>⚠️</span>
        <span>تأكيد استرجاع النسخة الاحتياطية:</span>
      </div>
      <div style="font-size: 13px; line-height: 1.6; color: var(--text-main); margin-bottom: 12px;">
        أنت على وشك استرجاع بياناتك إلى: <strong>${escapeHtml(backupObj.label)}</strong>.
        <div style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">
          سيقوم النظام تلقائياً بأخذ نقطة أمان سريعة للوضع الحالي، ثم استبدال ملفات المشاريع والأدوات الحالية بملفات النسخة المحددة.
        </div>
      </div>
      <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap;">
        <button type="button" class="btn-primary-gradient" onclick="executeRestoreBackupNow('${escapeHtml(backupId)}')" style="background: #dc2626; border-color: #b91c1c; padding: 8px 22px; font-size: 13px; font-weight: 700;">
          <span>⏪ نعم، استرجع هذه النسخة الآن</span>
        </button>
        <button type="button" class="btn-secondary-action" onclick="cancelRestoreBackupPrompt()" style="padding: 8px 16px; font-size: 12.5px;">
          <span>إلغاء</span>
        </button>
      </div>
    </div>
  `;
}

function cancelRestoreBackupPrompt() {
  const feedback = document.getElementById('restoreStatusFeedback');
  if (feedback) feedback.style.display = 'none';
}

async function executeRestoreBackupNow(backupId) {
  const feedback = document.getElementById('restoreStatusFeedback');
  const btn = document.getElementById('btnRestoreBackup');
  if (!feedback) return;

  if (btn) btn.disabled = true;
  feedback.style.display = 'block';
  feedback.innerHTML = `
    <div style="text-align: center; padding: 16px; color: var(--accent-gold);">
      <div style="font-size: 24px; margin-bottom: 6px;">⏳</div>
      <div style="font-weight: 700; font-size: 14px;">جارٍ استرجاع النسخة الاحتياطية وإعادة مزامنة الملفات...</div>
    </div>
  `;

  try {
    const res = await fetch('/api/system/restore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ backup_id: backupId })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'فشل استرجاع النسخة الاحتياطية');
    }
    const data = await res.json();

    const filesList = (data.restored_files || []).join('، ');
    feedback.innerHTML = `
      <div style="background: rgba(16, 185, 129, 0.12); border: 1px solid rgba(16, 185, 129, 0.4); border-radius: 8px; padding: 14px 16px;">
        <div style="font-weight: 700; color: #10b981; font-size: 14px; margin-bottom: 4px;">
          ✅ ${escapeHtml(data.message)}
        </div>
        <div style="font-size: 12.5px; color: var(--text-secondary); line-height: 1.6;">
          الملفات المسترجعة: <strong>${escapeHtml(filesList)}</strong>
        </div>
        <div style="font-size: 11.5px; color: var(--text-muted); margin-top: 4px;">
          تم حفظ نقطة أمان قبل الاسترجاع: <code>${escapeHtml(data.pre_restore_backup)}</code>
        </div>
      </div>
    `;

    showToast('🎉 تم استرجاع النسخة الاحتياطية بنجاح!');

    // تحديث فوري للمشاريع والأدوات
    if (typeof loadProjectsList === 'function') loadProjectsList();
    if (typeof loadStoredTools === 'function') loadStoredTools();
    if (typeof loadToolsList === 'function') loadToolsList();
    if (typeof loadTools === 'function') loadTools();

    // تحديث القائمة بعد قليل لظهور نقطة الأمان الجديدة
    setTimeout(loadBackupsList, 1200);
  } catch (err) {
    console.error('Error during restore:', err);
    feedback.innerHTML = `
      <div style="background: rgba(239, 68, 68, 0.12); border: 1px solid rgba(239, 68, 68, 0.4); border-radius: 8px; padding: 14px 16px; color: #ef4444; font-size: 13px;">
        ❌ خطأ أثناء الاسترجاع: ${escapeHtml(err.message)}
      </div>
    `;
  } finally {
    if (btn) btn.disabled = false;
  }
}

function quickSaveCurrentWorkspace() {
  let savedSomething = false;
  try {
    if (typeof saveCardsConfiguration === 'function') {
      saveCardsConfiguration();
      savedSomething = true;
    }
  } catch (e) {
    console.warn('saveCardsConfiguration not applicable:', e);
  }

  try {
    if (typeof saveCurrentProject === 'function') {
      saveCurrentProject();
      savedSomething = true;
    }
  } catch (e) {
    console.warn('saveCurrentProject not applicable:', e);
  }

  // إشعار فوري داخل المودال نفسه
  const feedback = document.getElementById('quickSaveFeedback');
  if (feedback) {
    feedback.style.display = 'inline-flex';
    feedback.innerHTML = '✅ تم حفظ ومزامنة المشروع بنجاح!';
    setTimeout(() => {
      feedback.style.display = 'none';
    }, 4500);
  }

  showToast('💾 تم حفظ كافة إعدادات وبطاقات المشروع المفتوح بنجاح!');
}

async function runSystemDiagnose() {
  const container = document.getElementById('maintenanceResultsContainer');
  const btn = document.getElementById('btnRunDiagnose');
  if (!container) return;

  if (btn) btn.disabled = true;
  container.innerHTML = `
    <div style="text-align: center; padding: 28px; color: var(--accent-gold);">
      <div style="font-size: 24px; margin-bottom: 8px;">⏳</div>
      <div style="font-weight: 700;">جارٍ الفحص والتشخيص الشامل لكافة ملفات وأصول المنظومة...</div>
    </div>
  `;

  try {
    const res = await fetch('/api/system/diagnose');
    if (!res.ok) throw new Error('فشل جلب تقرير الفحص');
    const data = await res.json();

    renderDiagnoseResults(data);
  } catch (err) {
    console.error('Diagnose error:', err);
    container.innerHTML = `<div style="color: #ef4444; padding: 16px; text-align: center;">خطأ أثناء الفحص: ${escapeHtml(err.message)}</div>`;
  } finally {
    if (btn) btn.disabled = false;
  }
}

function runSystemRepair() {
  const container = document.getElementById('maintenanceResultsContainer');
  if (!container) return;

  // عرض بطاقة تأكيد داخلية أنيقة بدلاً من confirm() القياسية للمتصفح
  container.innerHTML = `
    <div style="background: rgba(184, 115, 51, 0.08); border: 1.5px solid var(--accent-clay); border-radius: 8px; padding: 20px; text-align: center; margin-bottom: 14px;">
      <div style="font-size: 32px; margin-bottom: 8px;">🛡️</div>
      <div style="font-size: 16px; font-weight: 700; color: var(--text-main); margin-bottom: 6px;">
        تأكيد بدء الصيانة والإصلاح والنسخ الاحتياطي
      </div>
      <div style="font-size: 13px; color: var(--text-secondary); max-width: 520px; margin: 0 auto 16px; line-height: 1.6;">
        سيقوم النظام فوراً بـ <strong>أخذ نسخة احتياطية كاملة ومؤرخة</strong> لمشاريعك، وترميم الملفات التالفة أو المفقودة، وتحديث الذاكرة المؤقتة لضمان عمل كافة الوظائف.
      </div>
      <div style="display: flex; gap: 12px; justify-content: center; flex-wrap: wrap;">
        <button type="button" class="btn-primary-gradient" onclick="executeSystemRepairNow()" style="padding: 9px 24px; font-weight: 700; font-size: 13.5px;">
          <span>🚀 نعم، ابدأ الصيانة والنسخ الاحتياطي الآن</span>
        </button>
        <button type="button" class="btn-secondary-action" onclick="cancelRepairConfirm()" style="padding: 9px 18px; font-size: 13px;">
          <span>إلغاء</span>
        </button>
      </div>
    </div>
  `;
}

function cancelRepairConfirm() {
  const container = document.getElementById('maintenanceResultsContainer');
  if (!container) return;
  container.innerHTML = `
    <div style="text-align: center; padding: 24px 12px; color: var(--text-muted); font-size: 13px;">
      تم إلغاء إجراء الصيانة. يمكنك الضغط على «فحص وتشخيص النظام» أو «بدء الصيانة والإصلاح» في أي وقت...
    </div>
  `;
}

async function executeSystemRepairNow() {
  const container = document.getElementById('maintenanceResultsContainer');
  const btn = document.getElementById('btnRunRepair');
  if (!container) return;

  if (btn) btn.disabled = true;
  container.innerHTML = `
    <div style="text-align: center; padding: 28px; color: var(--accent-gold);">
      <div style="font-size: 28px; margin-bottom: 8px;">🔄</div>
      <div style="font-weight: 700; font-size: 15px;">جارٍ تأمين النسخة الاحتياطية وإصلاح الملفات وتحديث الذاكرة...</div>
      <div style="font-size: 12.5px; color: var(--text-muted); margin-top: 6px;">يرجى الانتظار لحظات لإتمام الفحص والترميم...</div>
    </div>
  `;

  try {
    const res = await fetch('/api/system/repair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    if (!res.ok) throw new Error('فشلت عملية الإصلاح');
    const data = await res.json();

    renderRepairResults(data);
    showToast('🎉 اكتملت الصيانة والإصلاح والنسخ الاحتياطي بنجاح!');

    // تحديث قائمة نقاط الاستعادة فوراً لظهور النسخة الاحتياطية الجديدة في القائمة
    loadBackupsList();
  } catch (err) {
    console.error('Repair error:', err);
    container.innerHTML = `<div style="color: #ef4444; padding: 16px; text-align: center;">خطأ أثناء الإصلاح: ${escapeHtml(err.message)}</div>`;
  } finally {
    if (btn) btn.disabled = false;
  }
}

function renderDiagnoseResults(data) {
  const container = document.getElementById('maintenanceResultsContainer');
  if (!container) return;

  const isHealthy = data.status === 'healthy';
  const checks = data.checks || [];

  let html = `
    <div style="margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center; background: var(--bg-surface); padding: 12px 16px; border-radius: 8px; border: 1px solid var(--border-subtle);">
      <div>
        <strong style="font-size: 14px; color: ${isHealthy ? '#10b981' : '#f59e0b'};">
          ${isHealthy ? '✅ المنظومة سليمة 100%' : '⚠️ توجد بعض الملاحظات تحتاج صيانة'}
        </strong>
        <div style="font-size: 12px; color: var(--text-muted); margin-top: 3px;">${escapeHtml(data.summary)} - توقيت الفحص: ${escapeHtml(data.timestamp)}</div>
      </div>
    </div>

    <div style="display: flex; flex-direction: column; gap: 8px;">
  `;

  checks.forEach(c => {
    const icon = c.status === 'ok' ? '✅' : (c.status === 'warning' ? '⚠️' : '❌');
    const color = c.status === 'ok' ? '#10b981' : (c.status === 'warning' ? '#f59e0b' : '#ef4444');
    html += `
      <div style="display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: var(--bg-surface); border: 1px solid var(--border-subtle); border-radius: 6px; font-size: 13px;">
        <div>
          <span style="font-size: 11px; background: var(--bg-muted); padding: 2px 8px; border-radius: 10px; color: var(--text-secondary); margin-left: 6px;">${escapeHtml(c.category)}</span>
          <strong style="color: var(--text-main);">${escapeHtml(c.item)}</strong>
          <div style="font-size: 12px; color: var(--text-muted); margin-top: 2px;">${escapeHtml(c.message)}</div>
        </div>
        <span style="font-weight: 700; color: ${color}; white-space: nowrap;">${icon} ${c.status === 'ok' ? 'سليم' : (c.status === 'warning' ? 'تنبيه' : 'خطأ')}</span>
      </div>
    `;
  });

  html += `</div>`;
  container.innerHTML = html;
}

function renderRepairResults(data) {
  const container = document.getElementById('maintenanceResultsContainer');
  if (!container) return;

  const actions = data.actions_taken || [];
  let html = `
    <div style="margin-bottom: 14px; background: rgba(16, 185, 129, 0.1); padding: 12px 16px; border-radius: 8px; border: 1px solid rgba(16, 185, 129, 0.3);">
      <div style="font-weight: 700; color: #10b981; font-size: 14px;">✅ تم إنجاز الصيانة والإصلاح بنجاح!</div>
      <div style="font-size: 12px; color: var(--text-secondary); margin-top: 4px;">مسار النسخة الاحتياطية: <code style="direction: ltr; display: inline-block;">${escapeHtml(data.backup_path)}</code></div>
    </div>
    <div style="font-size: 13px; font-weight: 700; margin-bottom: 8px; color: var(--text-main);">الإجراءات التي تمت:</div>
    <ul style="padding-right: 20px; font-size: 12.5px; line-height: 1.8; color: var(--text-secondary);">
  `;

  actions.forEach(a => {
    html += `<li>${escapeHtml(a)}</li>`;
  });

  html += `</ul>`;
  container.innerHTML = html;
}

// =============================================================================
// نظام نوافذ الحوار والتأكيد الموحدة (Custom Dialog System - Confirm / Alert / Prompt)
// =============================================================================
function getOrCreateDialogOverlay() {
  let overlay = document.getElementById('appSystemDialogOverlay');
  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'appSystemDialogOverlay';
    overlay.className = 'app-dialog-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.innerHTML = `
      <div class="app-dialog-window" id="appSystemDialogWindow" onclick="event.stopPropagation()">
        <div class="app-dialog-header">
          <div class="app-dialog-icon-badge" id="appDialogIconBadge">
            <span id="appDialogIconContent"></span>
          </div>
          <div style="flex: 1; min-width: 0;">
            <div class="app-dialog-title" id="appDialogTitle"></div>
            <div class="app-dialog-message" id="appDialogMessage"></div>
          </div>
        </div>
        <div class="app-dialog-input-wrapper" id="appDialogInputWrapper" style="display: none;">
          <input type="text" class="app-dialog-input" id="appDialogInput" autocomplete="off" />
        </div>
        <div class="app-dialog-actions" id="appDialogActions"></div>
      </div>
    `;
    document.body.appendChild(overlay);
  }
  return overlay;
}

let activeDialogResolver = null;

function closeSystemDialog(resultValue) {
  const overlay = document.getElementById('appSystemDialogOverlay');
  if (overlay) {
    overlay.classList.remove('active');
  }
  if (activeDialogResolver) {
    const resolve = activeDialogResolver;
    activeDialogResolver = null;
    resolve(resultValue);
  }
}

/**
 * نافذة تأكيد أنيقة متجاوبة مع كافة الثيمات (Confirm Dialog)
 * @returns {Promise<boolean>}
 */
function showConfirmDialog(options = {}) {
  const config = typeof options === 'string' ? { message: options } : (options || {});
  const {
    title = 'تأكيد الإجراء',
    message = 'هل أنت متأكد من رغبتك في متابعة هذا الإجراء؟',
    confirmText = 'تأكيد',
    cancelText = 'إلغاء',
    danger = true,
    icon = danger ? 'trash-2' : 'alert-circle'
  } = config;

  return new Promise((resolve) => {
    activeDialogResolver = resolve;
    const overlay = getOrCreateDialogOverlay();

    document.getElementById('appDialogTitle').textContent = title;
    document.getElementById('appDialogMessage').textContent = message;
    document.getElementById('appDialogInputWrapper').style.display = 'none';

    const badge = document.getElementById('appDialogIconBadge');
    badge.className = `app-dialog-icon-badge ${danger ? 'danger' : 'warning'}`;
    const iconContainer = document.getElementById('appDialogIconContent');
    iconContainer.innerHTML = `<i data-lucide="${icon}" class="icon"></i>`;

    const actions = document.getElementById('appDialogActions');
    actions.innerHTML = `
      <button type="button" class="app-dialog-btn cancel" id="appDialogCancelBtn">
        <span>${escapeHtml(cancelText)}</span>
      </button>
      <button type="button" class="app-dialog-btn ${danger ? 'confirm-danger' : 'confirm-primary'}" id="appDialogConfirmBtn">
        <span>${escapeHtml(confirmText)}</span>
      </button>
    `;

    document.getElementById('appDialogCancelBtn').onclick = () => closeSystemDialog(false);
    document.getElementById('appDialogConfirmBtn').onclick = () => closeSystemDialog(true);
    overlay.onclick = (e) => {
      if (e.target === overlay) closeSystemDialog(false);
    };

    overlay.classList.add('active');
    if (typeof refreshLucideIcons === 'function') {
      refreshLucideIcons();
    }
    setTimeout(() => {
      const confirmBtn = document.getElementById('appDialogConfirmBtn');
      if (confirmBtn) confirmBtn.focus();
    }, 50);
  });
}

/**
 * نافذة تنبيه أنيقة متجاوبة مع كافة الثيمات (Alert Dialog)
 * @returns {Promise<void>}
 */
function showAlertDialog(options = {}) {
  const config = typeof options === 'string' ? { message: options } : (options || {});
  const {
    title = 'تنبيه',
    message = '',
    okText = 'حسناً',
    type = 'info',
    icon = type === 'danger' ? 'alert-octagon' : (type === 'warning' ? 'alert-triangle' : 'info')
  } = config;

  return new Promise((resolve) => {
    activeDialogResolver = resolve;
    const overlay = getOrCreateDialogOverlay();

    document.getElementById('appDialogTitle').textContent = title;
    document.getElementById('appDialogMessage').textContent = message;
    document.getElementById('appDialogInputWrapper').style.display = 'none';

    const badge = document.getElementById('appDialogIconBadge');
    badge.className = `app-dialog-icon-badge ${type === 'danger' ? 'danger' : (type === 'warning' ? 'warning' : 'primary')}`;
    const iconContainer = document.getElementById('appDialogIconContent');
    iconContainer.innerHTML = `<i data-lucide="${icon}" class="icon"></i>`;

    const actions = document.getElementById('appDialogActions');
    actions.innerHTML = `
      <button type="button" class="app-dialog-btn confirm-primary" id="appDialogOkBtn">
        <span>${escapeHtml(okText)}</span>
      </button>
    `;

    document.getElementById('appDialogOkBtn').onclick = () => closeSystemDialog(true);
    overlay.onclick = (e) => {
      if (e.target === overlay) closeSystemDialog(true);
    };

    overlay.classList.add('active');
    if (typeof refreshLucideIcons === 'function') {
      refreshLucideIcons();
    }
    setTimeout(() => {
      const okBtn = document.getElementById('appDialogOkBtn');
      if (okBtn) okBtn.focus();
    }, 50);
  });
}

/**
 * نافذة إدخال نص أنيقة متجاوبة مع كافة الثيمات (Prompt Dialog)
 * @returns {Promise<string|null>}
 */
function showPromptDialog(options = {}) {
  const config = typeof options === 'string' ? { message: options } : (options || {});
  const {
    title = 'إدخال بيانات',
    message = '',
    defaultValue = '',
    placeholder = '',
    confirmText = 'موافق',
    cancelText = 'إلغاء',
    icon = 'edit-3'
  } = config;

  return new Promise((resolve) => {
    activeDialogResolver = resolve;
    const overlay = getOrCreateDialogOverlay();

    document.getElementById('appDialogTitle').textContent = title;
    document.getElementById('appDialogMessage').textContent = message;

    const inputWrapper = document.getElementById('appDialogInputWrapper');
    inputWrapper.style.display = 'block';
    const input = document.getElementById('appDialogInput');
    input.value = defaultValue;
    input.placeholder = placeholder;

    const badge = document.getElementById('appDialogIconBadge');
    badge.className = 'app-dialog-icon-badge primary';
    const iconContainer = document.getElementById('appDialogIconContent');
    iconContainer.innerHTML = `<i data-lucide="${icon}" class="icon"></i>`;

    const actions = document.getElementById('appDialogActions');
    actions.innerHTML = `
      <button type="button" class="app-dialog-btn cancel" id="appDialogCancelBtn">
        <span>${escapeHtml(cancelText)}</span>
      </button>
      <button type="button" class="app-dialog-btn confirm-primary" id="appDialogConfirmBtn">
        <span>${escapeHtml(confirmText)}</span>
      </button>
    `;

    const handleConfirm = () => {
      const val = input.value;
      closeSystemDialog(val);
    };

    document.getElementById('appDialogCancelBtn').onclick = () => closeSystemDialog(null);
    document.getElementById('appDialogConfirmBtn').onclick = handleConfirm;

    input.onkeydown = (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        handleConfirm();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        closeSystemDialog(null);
      }
    };

    overlay.onclick = (e) => {
      if (e.target === overlay) closeSystemDialog(null);
    };

    overlay.classList.add('active');
    if (typeof refreshLucideIcons === 'function') {
      refreshLucideIcons();
    }
    setTimeout(() => {
      input.focus();
      input.select();
    }, 60);
  });
}

// دعم إغلاق النافذة بزر Escape
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const overlay = document.getElementById('appSystemDialogOverlay');
    if (overlay && overlay.classList.contains('active')) {
      closeSystemDialog(false);
    }
  }
});

// توجيه alert الافتراضي للمتصفح إلى النافذة المخصصة الأنيقة
window.alert = function (msg) {
  showAlertDialog({ message: String(msg) });
};

window.showConfirmDialog = showConfirmDialog;
window.showAlertDialog = showAlertDialog;
window.showPromptDialog = showPromptDialog;
window.appConfirm = showConfirmDialog;
window.appAlert = showAlertDialog;
window.appPrompt = showPromptDialog;

window.openMaintenanceModal = openMaintenanceModal;
window.closeMaintenanceModal = closeMaintenanceModal;
window.openServerHealthModal = openServerHealthModal;
window.closeServerHealthModal = closeServerHealthModal;
window.openLibraryStatsModal = openLibraryStatsModal;
window.closeLibraryStatsModal = closeLibraryStatsModal;
window.loadLibraryStats = loadLibraryStats;
window.fetchServerHealth = fetchServerHealth;
window.optimizeServerMemory = optimizeServerMemory;
window.quickSaveCurrentWorkspace = quickSaveCurrentWorkspace;
window.runSystemDiagnose = runSystemDiagnose;
window.runSystemRepair = runSystemRepair;
window.executeSystemRepairNow = executeSystemRepairNow;
window.cancelRepairConfirm = cancelRepairConfirm;
window.loadBackupsList = loadBackupsList;
window.promptRestoreBackup = promptRestoreBackup;
window.cancelRestoreBackupPrompt = cancelRestoreBackupPrompt;
window.executeRestoreBackupNow = executeRestoreBackupNow;


