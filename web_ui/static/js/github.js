/**
 * =============================================================================
 * github.js — خدمة ربط حساب GitHub والنشر العام/الخاص داخل تطبيق «المغني»
 * =============================================================================
 * - ربط حساب GitHub في تبويب «الخدمات ← GitHub» عبر Personal Access Token
 * - عرض مستودعات المستخدم (عامة وخاصة) وتعيين المستودع والخصوصية الافتراضية
 * - نافذة نشر موحّدة لرفع:
 *   1) السمات (SKILL.md + template.html + sima.json + README.md)
 *   2) الأنماط البصرية وقوالب الطباعة (JSON + حزمة ZIP كاملة بالخطوط والخلفيات)
 *   3) مجموعات الوكلاء وأنماط البحث (منزوعة المفاتيح السرية تلقائيًا)
 *   4) أي نص أو ملف مخصّص يريد المستخدم مشاركته مع الجمهور أو حفظه في مستودعه
 *   مع خيار واضح لكل عملية نشر: عام (Public) أو خاص (Private)
 */

const GH_LOGO_SVG = '<svg class="gh-logo-ico" viewBox="0 0 24 24" aria-hidden="true"><use href="#alm-github-mark"></use></svg>';

const githubState = {
  connected: false,
  hasToken: false,
  user: null,
  repos: [],
  defaultRepo: 'almoghni-library',
  defaultPrivate: false,
  loaded: false,
  publishKind: 'sima',
  publishSimaDraft: null,
  publishCustomFile: null, // { name, base64, size }
  publishPrivate: false,
  busy: false,
};

function _ghEsc(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function _ghToast(msg) {
  if (typeof showToast === 'function') showToast(msg);
  else console.log('[GitHub]', msg);
}

function _ghToggleModal(id, show) {
  const modal = document.getElementById(id);
  if (!modal) return null;
  if (show && modal.parentElement !== document.body) document.body.appendChild(modal);
  modal.hidden = !show;
  modal.classList.toggle('open', !!show);
  return modal;
}

const _GH_AR_MAP = {
  'ا':'a','أ':'a','إ':'i','آ':'a','ى':'a','ة':'h','ب':'b','ت':'t','ث':'th','ج':'j','ح':'h','خ':'kh',
  'د':'d','ذ':'dh','ر':'r','ز':'z','س':'s','ش':'sh','ص':'s','ض':'d','ط':'t','ظ':'z','ع':'a','غ':'gh',
  'ف':'f','ق':'q','ك':'k','ل':'l','م':'m','ن':'n','ه':'h','و':'w','ؤ':'w','ي':'y','ئ':'y','ء':'',
  '٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9',
};

function _ghSlugify(str, fallback = 'item') {
  const s = String(str || '').trim().toLowerCase()
    .replace(/[^\w\u0600-\u06ff-]+/g, '-')
    .replace(/-{2,}/g, '-')
    .replace(/^-+|-+$/g, '');
  return (s.slice(0, 64) || fallback);
}

function _ghAsciiSlug(str, fallback = 'almoghni-skill') {
  const raw = String(str || '').trim().toLowerCase().replace(/[\u064b-\u065f\u0670\u0640]/g, '');
  let out = '';
  for (const ch of raw) {
    if (_GH_AR_MAP[ch] !== undefined) out += _GH_AR_MAP[ch];
    else if ((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch === '-' || ch === '_') out += ch;
    else out += '-';
  }
  const clean = out.replace(/[^a-z0-9_-]+/g, '-').replace(/-{2,}/g, '-').replace(/^[-_]+|[-_]+$/g, '');
  return (clean.slice(0, 56) || fallback);
}

// =============================================================================
// 1) حالة الربط في تبويب «الخدمات ← GitHub»
// =============================================================================
async function initGithubService(verify = false) {
  try {
    const res = await fetch(`/api/github/status${verify ? '?verify=1' : ''}`, { cache: 'no-store' });
    const data = await res.json();
    githubState.connected = !!data.connected;
    githubState.hasToken = !!data.has_token;
    githubState.user = data.user || null;
    githubState.defaultRepo = data.default_repo || 'almoghni-library';
    githubState.defaultPrivate = !!data.default_private;
    githubState.loaded = true;
    renderGithubServicePanel();
    if (githubState.connected && !githubState.repos.length) {
      refreshGithubRepos(false).catch(() => {});
    }
    return data;
  } catch (e) {
    renderGithubServicePanel();
    return null;
  }
}
window.initGithubService = initGithubService;

function renderGithubServicePanel() {
  const badge = document.getElementById('githubStatusBadge');
  const subtabPill = document.getElementById('subtabGithubBadge');
  const profileBox = document.getElementById('githubAccountProfileBox');
  const disconnectBtn = document.getElementById('githubDisconnectBtn');
  const defRepoInput = document.getElementById('githubDefaultRepoInput');
  const visPublicBtn = document.getElementById('githubDefVisPublic');
  const visPrivateBtn = document.getElementById('githubDefVisPrivate');

  if (badge) {
    if (githubState.connected && githubState.user?.login) {
      badge.textContent = `متصل ✓ @${githubState.user.login}`;
      badge.style.background = 'rgba(16, 185, 129, 0.15)';
      badge.style.color = '#10b981';
      badge.style.borderColor = '#10b981';
    } else {
      badge.textContent = 'غير مربوط';
      badge.style.background = 'rgba(156, 163, 175, 0.15)';
      badge.style.color = '#9ca3af';
      badge.style.borderColor = '#4b5563';
    }
  }
  if (subtabPill) {
    if (githubState.connected && githubState.user?.login) {
      subtabPill.textContent = `@${githubState.user.login}`;
      subtabPill.hidden = false;
    } else {
      subtabPill.hidden = true;
    }
  }
  if (profileBox) {
    if (githubState.connected && githubState.user?.login) {
      const u = githubState.user;
      profileBox.hidden = false;
      profileBox.innerHTML = `
        <div class="gh-profile-card">
          ${u.avatar_url ? `<img src="${_ghEsc(u.avatar_url)}" alt="${_ghEsc(u.login)}" class="gh-profile-avatar">` : `<div class="gh-profile-avatar-fallback">${GH_LOGO_SVG}</div>`}
          <div style="flex:1;min-width:180px;">
            <div style="font-weight:800;font-size:14.5px;">${_ghEsc(u.name || u.login)} <span style="font-weight:500;color:var(--text-muted);direction:ltr;display:inline-block;">@${_ghEsc(u.login)}</span></div>
            <div style="font-size:12.5px;color:var(--text-muted);margin-top:2px;">
              🌍 مستودعات عامة: <strong>${u.public_repos ?? 0}</strong> · 🔒 مستودعات خاصة: <strong>${u.private_repos ?? 0}</strong>
              ${Array.isArray(u.scopes) && u.scopes.length ? ` · الصلاحيات: <code>${_ghEsc(u.scopes.join(', '))}</code>` : ''}
            </div>
          </div>
          <a href="${_ghEsc(u.html_url || ('https://github.com/' + u.login))}" target="_blank" rel="noopener noreferrer" class="btn-secondary-action sima-btn-sm">فتح حسابي ↗</a>
        </div>
      `;
    } else {
      profileBox.hidden = true;
      profileBox.innerHTML = '';
    }
  }
  if (disconnectBtn) disconnectBtn.hidden = !githubState.hasToken;
  if (defRepoInput && !defRepoInput.matches(':focus')) {
    defRepoInput.value = githubState.defaultRepo || 'almoghni-library';
  }
  if (visPublicBtn) visPublicBtn.classList.toggle('is-active', !githubState.defaultPrivate);
  if (visPrivateBtn) visPrivateBtn.classList.toggle('is-active', !!githubState.defaultPrivate);
}

function toggleGithubTokenVisibility() {
  const input = document.getElementById('githubTokenInput');
  if (input) input.type = input.type === 'password' ? 'text' : 'password';
}
window.toggleGithubTokenVisibility = toggleGithubTokenVisibility;

function setGithubDefaultVisibility(isPrivate) {
  githubState.defaultPrivate = !!isPrivate;
  renderGithubServicePanel();
  if (githubState.connected) {
    saveGithubDefaults(false);
  }
}
window.setGithubDefaultVisibility = setGithubDefaultVisibility;

async function saveGithubDefaults(showNotification = true) {
  const repoEl = document.getElementById('githubDefaultRepoInput');
  const defaultRepo = (repoEl?.value || githubState.defaultRepo || 'almoghni-library').trim();
  try {
    const res = await fetch('/api/github/prefs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        default_repo: defaultRepo,
        default_private: !!githubState.defaultPrivate,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر حفظ التفضيلات');
    githubState.defaultRepo = data.default_repo || defaultRepo;
    githubState.defaultPrivate = !!data.default_private;
    renderGithubServicePanel();
    if (showNotification) _ghToast('تم حفظ تفضيلات مستودع GitHub الافتراضية ✅');
  } catch (err) {
    if (showNotification) _ghToast('خطأ: ' + err.message);
  }
}
window.saveGithubDefaults = saveGithubDefaults;

async function connectGithubAccount() {
  const tokenInput = document.getElementById('githubTokenInput');
  const repoInput = document.getElementById('githubDefaultRepoInput');
  const btn = document.getElementById('githubConnectBtn');
  const token = (tokenInput?.value || '').trim();
  const defaultRepo = (repoInput?.value || githubState.defaultRepo || 'almoghni-library').trim();

  if (!token && !githubState.hasToken) {
    _ghToast('أدخل رمز دخول GitHub (Personal Access Token) أولًا');
    tokenInput?.focus();
    return;
  }
  if (btn) btn.disabled = true;
  _ghToast('⏳ جارٍ التحقق من حساب GitHub وربطه...');
  try {
    const res = await fetch('/api/github/connect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        token,
        default_repo: defaultRepo,
        default_private: !!githubState.defaultPrivate,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر ربط حساب GitHub');
    githubState.connected = true;
    githubState.hasToken = true;
    githubState.user = data.user || null;
    githubState.repos = Array.isArray(data.repos) ? data.repos : [];
    githubState.defaultRepo = data.default_repo || defaultRepo;
    githubState.defaultPrivate = !!data.default_private;
    if (tokenInput) tokenInput.value = '';
    renderGithubServicePanel();
    renderGithubReposList();
    _ghToast(`✅ تم ربط حساب GitHub (@${githubState.user?.login || ''}) بنجاح!`);
  } catch (err) {
    _ghToast('❌ ' + err.message);
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.connectGithubAccount = connectGithubAccount;

async function testGithubConnection() {
  const tokenInput = document.getElementById('githubTokenInput');
  const rawToken = (tokenInput?.value || '').trim();
  if (rawToken) {
    return connectGithubAccount();
  }
  if (!githubState.hasToken) {
    _ghToast('أدخل رمز دخول GitHub أولًا لاختبار الاتصال');
    tokenInput?.focus();
    return;
  }
  _ghToast('⏳ جارٍ فحص الاتصال بحساب GitHub...');
  const data = await initGithubService(true);
  if (data && data.connected) {
    _ghToast(`✅ الاتصال ناجح بحساب @${data.user?.login || ''}`);
    refreshGithubRepos(false).catch(() => {});
  } else {
    _ghToast('❌ ' + (data?.error || 'فشل التحقق من الاتصال بحساب GitHub'));
  }
}
window.testGithubConnection = testGithubConnection;

async function disconnectGithubAccount() {
  if (!confirm('هل تريد فصل حساب GitHub وحذف رمز الدخول من حسابك في المغني؟')) return;
  try {
    await fetch('/api/github/disconnect', { method: 'POST' });
    githubState.connected = false;
    githubState.hasToken = false;
    githubState.user = null;
    githubState.repos = [];
    renderGithubServicePanel();
    renderGithubReposList();
    _ghToast('تم فصل حساب GitHub بنجاح');
  } catch (err) {
    _ghToast('تعذر فصل الحساب: ' + err.message);
  }
}
window.disconnectGithubAccount = disconnectGithubAccount;

async function refreshGithubRepos(notify = true) {
  if (!githubState.hasToken && !githubState.connected) return [];
  const box = document.getElementById('githubReposListBox');
  if (box && notify) box.innerHTML = '<div style="padding:14px;color:var(--text-muted);font-size:13px;">⏳ جارٍ جلب مستودعات حسابك من GitHub...</div>';
  try {
    const res = await fetch('/api/github/repos', { cache: 'no-store' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر جلب المستودعات');
    githubState.repos = Array.isArray(data.repos) ? data.repos : [];
    renderGithubReposList();
    _ghPopulatePublishRepoSelect();
    if (notify) _ghToast(`تم تحديث ${githubState.repos.length} مستودعًا من حسابك`);
    return githubState.repos;
  } catch (err) {
    if (box) box.innerHTML = `<div style="padding:12px;color:#b91c1c;font-size:13px;">❌ ${_ghEsc(err.message)}</div>`;
    return [];
  }
}
window.refreshGithubRepos = refreshGithubRepos;

function renderGithubReposList() {
  const box = document.getElementById('githubReposListBox');
  if (!box) return;
  if (!githubState.connected) {
    box.innerHTML = '<div style="padding:16px;text-align:center;color:var(--text-muted);font-size:13px;">اربط حسابك على GitHub أعلاه لاستعراض مستودعاتك والنشر المباشر إليها.</div>';
    return;
  }
  if (!githubState.repos.length) {
    box.innerHTML = '<div style="padding:16px;text-align:center;color:var(--text-muted);font-size:13px;">لا توجد مستودعات بعد — يمكنك كتابة اسم أي مستودع جديد عند النشر وسينشئه المغني تلقائيًا (عامًا أو خاصًا).</div>';
    return;
  }
  box.innerHTML = githubState.repos.slice(0, 24).map(r => `
    <div class="gh-repo-row">
      <div style="flex:1;min-width:180px;">
        <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap;">
          <a href="${_ghEsc(r.html_url)}" target="_blank" rel="noopener noreferrer" style="font-weight:800;font-size:13.5px;color:var(--text-main);text-decoration:none;">${_ghEsc(r.full_name || r.name)} ↗</a>
          <span class="gh-vis-pill ${r.private ? 'is-private' : 'is-public'}">${r.private ? '🔒 خاص' : '🌍 عام'}</span>
        </div>
        ${r.description ? `<div style="font-size:12px;color:var(--text-muted);margin-top:3px;">${_ghEsc(r.description)}</div>` : ''}
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button type="button" class="btn-secondary-action sima-btn-sm" onclick="syncRepoClaudeMarketplace('${_ghEsc(r.name)}')" title="إنشاء أو تحديث ملف .claude-plugin/marketplace.json ليقبل Claude Desktop هذا المستودع فورًا">⚡ تهيئة لكلود</button>
        <button type="button" class="btn-secondary-action sima-btn-sm" onclick="openGithubPublishModal({ kind: 'custom', repoName: '${_ghEsc(r.name)}', private: ${r.private ? 'true' : 'false'} })">⬆️ نشر هنا</button>
      </div>
    </div>
  `).join('');
}

async function syncRepoClaudeMarketplace(repoName) {
  if (!githubState.connected) {
    _ghToast('اربط حسابك على GitHub أولًا');
    return;
  }
  _ghToast(`⏳ جارٍ تهيئة ملف .claude-plugin/marketplace.json للمستودع ${repoName}...`);
  try {
    const res = await fetch('/api/github/sync-marketplace', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_name: repoName }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر تهيئة فهرس Claude Marketplace');
    _ghToast(`✅ تم تجهيز ${data.full_name} لـ Claude Desktop (${data.plugins_count} مهارة)! أضف رابطه في Add Marketplace.`);
  } catch (err) {
    _ghToast('❌ ' + err.message);
  }
}
window.syncRepoClaudeMarketplace = syncRepoClaudeMarketplace;

function goToGithubServicesTab() {
  closeGithubPublishModal();
  if (typeof switchMainTab === 'function') switchMainTab('providers');
  if (typeof switchProviderSubtab === 'function') switchProviderSubtab('github');
  setTimeout(() => document.getElementById('githubTokenInput')?.focus(), 150);
}
window.goToGithubServicesTab = goToGithubServicesTab;

// =============================================================================
// 2) نافذة النشر الموحدة إلى GitHub (السمات + الأنماط + الوكلاء + أي ملف/نص)
// =============================================================================
function _ghPopulatePublishRepoSelect(preferredRepo = '') {
  const sel = document.getElementById('ghPubRepoSelect');
  if (!sel) return;
  const want = String(preferredRepo || document.getElementById('ghPubRepoName')?.value || githubState.defaultRepo || 'almoghni-library').trim();
  const opts = ['<option value="__new__">➕ إنشاء مستودع جديد بالاسم أدناه</option>'];
  githubState.repos.forEach(r => {
    const badge = r.private ? '🔒 خاص' : '🌍 عام';
    opts.push(`<option value="${_ghEsc(r.name)}" data-private="${r.private ? '1' : '0'}">${_ghEsc(r.name)} (${badge})</option>`);
  });
  sel.innerHTML = opts.join('');
  if (githubState.repos.some(r => r.name === want)) {
    sel.value = want;
  } else {
    sel.value = '__new__';
  }
}

function onGhPubRepoSelectChange() {
  const sel = document.getElementById('ghPubRepoSelect');
  const inp = document.getElementById('ghPubRepoName');
  if (!sel || !inp) return;
  if (sel.value && sel.value !== '__new__') {
    inp.value = sel.value;
    const match = githubState.repos.find(r => r.name === sel.value);
    if (match) setGhPublishVisibility(!!match.private);
  }
}
window.onGhPubRepoSelectChange = onGhPubRepoSelectChange;

function setGhPublishVisibility(isPrivate) {
  githubState.publishPrivate = !!isPrivate;
  const pubBtn = document.getElementById('ghPubVisPublic');
  const prvBtn = document.getElementById('ghPubVisPrivate');
  if (pubBtn) pubBtn.classList.toggle('is-active', !githubState.publishPrivate);
  if (prvBtn) prvBtn.classList.toggle('is-active', !!githubState.publishPrivate);
}
window.setGhPublishVisibility = setGhPublishVisibility;

function _ghSimaEligible(s) {
  if (typeof _simaPublishRights === 'function') {
    return _simaPublishRights(s);
  }
  if (!s) return { can_publish: false, reason: 'السمة غير موجودة' };
  if (s.builtin) return { can_publish: false, status: 'builtin_original', reason: 'السمات الأساسية المدمجة لا تُرفع كما هي؛ طوّر نسخة مشتقّة أولًا.' };
  if (s.derived_from) return { can_publish: true, status: 'user_derived', requires_attribution: true, attribution: s.derived_from, reason: '' };
  if (String(s.category || '').toLowerCase() === 'imported' || String(s.source_url || '').trim()) {
    return { can_publish: false, status: 'imported_original', reason: 'حفظًا لحقوق المؤلف الأصلي، لا تُعاد مشاركة سمة مستوردة كما هي.' };
  }
  return { can_publish: true, status: 'user_original', requires_attribution: false, reason: '' };
}

function _ghUpdateAttributionNotice() {
  const banner = document.getElementById('ghPubAttributionBanner');
  if (!banner) return;
  if (githubState.publishKind !== 'sima') {
    banner.hidden = true;
    banner.innerHTML = '';
    return;
  }
  let target = githubState.publishSimaDraft;
  if (!target) {
    const sel = document.getElementById('ghPubSimaSelect');
    const id = sel?.value || '';
    target = (typeof simatState !== 'undefined' && Array.isArray(simatState.items))
      ? simatState.items.find(s => s.id === id)
      : null;
  }
  const derived = target?.derived_from || target?.publish_rights?.attribution;
  if (derived && typeof derived === 'object') {
    banner.hidden = false;
    banner.innerHTML = `⚖️ <strong>إسناد آلي إلزامي لحفظ الحقوق:</strong> ستُوثَّق هذه النسخة المطوَّرة بالإشارة إلى الأصل «${_ghEsc(derived.original_name || '')}» للمؤلف <strong>${_ghEsc(derived.original_author || '')}</strong>${derived.original_source_url ? ` (<a href="${_ghEsc(derived.original_source_url)}" target="_blank" rel="noopener noreferrer" style="color:var(--accent-clay);text-decoration:underline;">المصدر الأصلي ↗</a>)` : ''} داخل <code>SKILL.md</code> و<code>README.md</code> و<code>sima.json</code>.`;
  } else {
    banner.hidden = true;
    banner.innerHTML = '';
  }
}
window._ghUpdateAttributionNotice = _ghUpdateAttributionNotice;

async function _ghPopulateSimaSelect(selectedId = '') {
  const sel = document.getElementById('ghPubSimaSelect');
  if (!sel) return;
  let items = (typeof simatState !== 'undefined' && Array.isArray(simatState.items) && simatState.items.length)
    ? simatState.items
    : [];
  if (!items.length && typeof loadSimatList === 'function') {
    try { items = await loadSimatList(); } catch (e) {}
  }
  const eligible = items.filter(s => _ghSimaEligible(s).can_publish);
  if (!eligible.length) {
    sel.innerHTML = '<option value="">لا توجد سمات من إنشائك أو مطوَّرة بعد — أنشئ سمة أو اضغط «تطوير نسخة»</option>';
    _ghUpdateAttributionNotice();
    return;
  }
  sel.innerHTML = eligible.map(s => {
    const tag = s.derived_from ? ' (🔀 مطوَّرة بإسناد)' : '';
    return `<option value="${_ghEsc(s.id)}">${_ghEsc(s.icon || '✨')} ${_ghEsc(s.name)}${tag}</option>`;
  }).join('');
  if (selectedId && eligible.some(s => s.id === selectedId)) sel.value = selectedId;
  _ghSyncDefaultPath();
  _ghUpdateAttributionNotice();
}

async function _ghPopulateAgentGroupSelect(selectedId = '') {
  const sel = document.getElementById('ghPubGroupSelect');
  if (!sel) return;
  let groups = (typeof agentGroups !== 'undefined' && Array.isArray(agentGroups)) ? agentGroups : [];
  if (!groups.length) {
    try {
      const res = await fetch('/api/agent-groups', { cache: 'no-store' });
      const data = await res.json();
      groups = Array.isArray(data.groups) ? data.groups : (Array.isArray(data) ? data : []);
    } catch (e) {}
  }
  if (!groups.length) {
    sel.innerHTML = '<option value="">لا توجد مجموعات وكلاء محفوظة</option>';
    return;
  }
  sel.innerHTML = groups.map(g => `<option value="${_ghEsc(g.id)}">🤖 ${_ghEsc(g.name || g.id)}</option>`).join('');
  if (selectedId && groups.some(g => g.id === selectedId)) sel.value = selectedId;
  _ghSyncDefaultPath();
}

function _ghSyncDefaultPath() {
  const kind = githubState.publishKind;
  const pathEl = document.getElementById('ghPubPathInput');
  const titleEl = document.getElementById('ghPubTitleInput');
  if (!pathEl) return;
  if (kind === 'sima') {
    const draft = githubState.publishSimaDraft;
    if (draft && draft.name) {
      const slug = _ghAsciiSlug(draft.slug || draft.name, 'custom-sima');
      pathEl.value = `skills/${slug}`;
      if (titleEl && !titleEl.value) titleEl.value = draft.name;
      return;
    }
    const sel = document.getElementById('ghPubSimaSelect');
    const id = sel?.value || '';
    const item = (typeof simatState !== 'undefined' && Array.isArray(simatState.items))
      ? simatState.items.find(s => s.id === id)
      : null;
    const slug = _ghAsciiSlug(item?.slug || item?.id || item?.name || 'sima', 'almoghni-sima');
    pathEl.value = `skills/${slug}`;
    if (titleEl && item?.name) titleEl.value = item.name;
  } else if (kind === 'visual_template') {
    const name = (typeof currentVisualTemplateName === 'function' ? currentVisualTemplateName() : '') || 'almoghni-visual-style';
    if (titleEl && !titleEl.value) titleEl.value = name;
    pathEl.value = `styles/visual/${_ghSlugify(titleEl?.value || name, 'visual-style')}`;
  } else if (kind === 'print_template') {
    const name = (document.getElementById('printTemplateName')?.value || '').trim() || 'قالب طباعة المغني';
    if (titleEl && !titleEl.value) titleEl.value = name;
    pathEl.value = `styles/print/${_ghSlugify(titleEl?.value || name, 'print-style')}`;
  } else if (kind === 'agent_group') {
    const sel = document.getElementById('ghPubGroupSelect');
    const txt = sel?.options?.[sel.selectedIndex]?.textContent?.replace(/^🤖\s*/, '') || 'agent-group';
    if (titleEl && !titleEl.value) titleEl.value = txt;
    pathEl.value = `agents/${_ghSlugify(titleEl?.value || txt, 'agent-group')}`;
  } else {
    const fname = githubState.publishCustomFile?.name || `${_ghSlugify(titleEl?.value || 'shared-note', 'shared-note')}.md`;
    pathEl.value = `shared/${fname}`;
  }
}

function setGhPublishKind(kind, opts = {}) {
  const k = ['sima', 'visual_template', 'print_template', 'agent_group', 'custom'].includes(kind) ? kind : 'custom';
  githubState.publishKind = k;
  const sel = document.getElementById('ghPubKindSelect');
  if (sel && sel.value !== k) sel.value = k;

  const simaWrap = document.getElementById('ghPubSimaWrap');
  const groupWrap = document.getElementById('ghPubGroupWrap');
  const styleHint = document.getElementById('ghPubStyleHint');
  const customWrap = document.getElementById('ghPubCustomWrap');
  const draftBanner = document.getElementById('ghPubDraftBanner');

  if (simaWrap) simaWrap.hidden = (k !== 'sima' || !!githubState.publishSimaDraft);
  if (draftBanner) {
    draftBanner.hidden = !(k === 'sima' && !!githubState.publishSimaDraft);
    if (k === 'sima' && githubState.publishSimaDraft) {
      draftBanner.textContent = `✨ سيتم رفع مسودة السمة الحالية: «${githubState.publishSimaDraft.name || 'سمة جديدة'}» (بملف SKILL.md والقالب الكامل).`;
    }
  }
  if (groupWrap) groupWrap.hidden = (k !== 'agent_group');
  if (styleHint) {
    styleHint.hidden = !(k === 'visual_template' || k === 'print_template');
    if (k === 'visual_template') {
      styleHint.textContent = '🎨 سيُجمع النمط البصري الحالي (الألوان، الخطوط، الخلفية، الشعار + حزمة ZIP كاملة) ويُرفع مباشرةً إلى مستودعك ليتمكن الآخرون من استيراده.';
    } else if (k === 'print_template') {
      styleHint.textContent = '🖨️ سيُجمع نمط الطباعة الحالي (خطوط العناوين والمتن والحواشي، الهوامش، الخلفية + حزمة ZIP كاملة) ويُرفع إلى مستودعك.';
    }
  }
  if (customWrap) customWrap.hidden = (k !== 'custom');

  if (k === 'sima' && !githubState.publishSimaDraft) _ghPopulateSimaSelect(opts.simaId || '');
  if (k === 'agent_group') _ghPopulateAgentGroupSelect(opts.groupId || '');
  _ghSyncDefaultPath();
  _ghUpdateAttributionNotice();
}
window.setGhPublishKind = setGhPublishKind;

function handleGhCustomFilePick(event) {
  const file = event?.target?.files?.[0];
  const label = document.getElementById('ghPubCustomFileLabel');
  if (!file) return;
  if (file.size > 20 * 1024 * 1024) {
    _ghToast('حجم الملف يتجاوز 20 ميجابايت');
    event.target.value = '';
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    const dataUrl = String(reader.result || '');
    const b64 = dataUrl.includes(',') ? dataUrl.split(',', 2)[1] : '';
    githubState.publishCustomFile = { name: file.name, base64: b64, size: file.size };
    if (label) label.textContent = `📎 ${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB)`;
    _ghSyncDefaultPath();
  };
  reader.readAsDataURL(file);
}
window.handleGhCustomFilePick = handleGhCustomFilePick;

function clearGhCustomFile() {
  githubState.publishCustomFile = null;
  const label = document.getElementById('ghPubCustomFileLabel');
  const inp = document.getElementById('ghPubCustomFileInput');
  if (label) label.textContent = '';
  if (inp) inp.value = '';
  _ghSyncDefaultPath();
}
window.clearGhCustomFile = clearGhCustomFile;

async function openGithubPublishModal(opts = {}) {
  const modal = _ghToggleModal('githubPublishModal', true);
  if (!modal) return;
  const bodyEl = modal.querySelector('.modal-body');
  if (bodyEl) bodyEl.scrollTop = 0;

  if (!githubState.loaded || !githubState.connected) {
    await initGithubService(false);
  }
  if (githubState.connected && !githubState.repos.length) {
    await refreshGithubRepos(false).catch(() => {});
  }

  githubState.publishSimaDraft = opts.draft || null;
  githubState.publishCustomFile = null;

  const notConnBox = document.getElementById('ghPubNotConnectedBox');
  const connPill = document.getElementById('ghPubConnectedPill');
  const formWrap = document.getElementById('ghPubFormWrap');
  const resultBox = document.getElementById('ghPubResultBox');
  const submitBtn = document.getElementById('ghPubSubmitBtn');
  const repoInp = document.getElementById('ghPubRepoName');
  const titleInp = document.getElementById('ghPubTitleInput');
  const descInp = document.getElementById('ghPubDescInput');
  const contentInp = document.getElementById('ghPubCustomContent');
  const commitInp = document.getElementById('ghPubCommitMsg');
  const updVisCb = document.getElementById('ghPubUpdateVisCb');
  const fileLabel = document.getElementById('ghPubCustomFileLabel');

  const isConn = !!githubState.connected;
  if (resultBox) { resultBox.hidden = true; resultBox.innerHTML = ''; }
  if (notConnBox) notConnBox.hidden = isConn;
  if (connPill) {
    connPill.hidden = !(isConn && githubState.user?.login);
    if (isConn && githubState.user?.login) {
      connPill.textContent = `✓ @${githubState.user.login}`;
    }
  }
  if (formWrap) formWrap.style.opacity = isConn ? '1' : '0.55';
  if (submitBtn) submitBtn.disabled = !isConn;
  if (titleInp) titleInp.value = opts.title || '';
  if (descInp) descInp.value = opts.description || '';
  if (contentInp) contentInp.value = opts.content || '';
  if (commitInp) commitInp.value = '';
  if (updVisCb) updVisCb.checked = false;
  if (fileLabel) fileLabel.textContent = '';

  const initRepo = opts.repoName || githubState.defaultRepo || 'almoghni-library';
  if (repoInp) repoInp.value = initRepo;
  _ghPopulatePublishRepoSelect(initRepo);
  const initPrivate = (typeof opts.private === 'boolean') ? opts.private : !!githubState.defaultPrivate;
  setGhPublishVisibility(initPrivate);
  setGhPublishKind(opts.kind || 'sima', opts);
}
window.openGithubPublishModal = openGithubPublishModal;

function closeGithubPublishModal() {
  _ghToggleModal('githubPublishModal', false);
}
window.closeGithubPublishModal = closeGithubPublishModal;

async function _blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const s = String(reader.result || '');
      resolve(s.includes(',') ? s.split(',', 2)[1] : '');
    };
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}

async function submitGithubPublish() {
  if (githubState.busy) return;
  if (!githubState.connected) {
    await initGithubService(false);
  }
  if (!githubState.connected) {
    _ghToast('اربط حسابك على GitHub أولًا من تبويب الخدمات ← GitHub');
    return;
  }

  const kind = githubState.publishKind;
  const repoName = (document.getElementById('ghPubRepoName')?.value || '').trim();
  const path = (document.getElementById('ghPubPathInput')?.value || '').trim();
  const title = (document.getElementById('ghPubTitleInput')?.value || '').trim();
  const description = (document.getElementById('ghPubDescInput')?.value || '').trim();
  const commitMessage = (document.getElementById('ghPubCommitMsg')?.value || '').trim();
  const updateVisibility = !!document.getElementById('ghPubUpdateVisCb')?.checked;
  const btn = document.getElementById('ghPubSubmitBtn');
  const resultBox = document.getElementById('ghPubResultBox');

  if (!repoName) {
    _ghToast('أدخل اسم المستودع على GitHub أولًا');
    return;
  }

  const payload = {
    kind,
    repo_name: repoName,
    private: !!githubState.publishPrivate,
    update_visibility: updateVisibility,
    path,
    title,
    description,
    commit_message: commitMessage,
  };

  githubState.busy = true;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ الرفع إلى GitHub...'; }
  if (resultBox) {
    resultBox.hidden = false;
    resultBox.innerHTML = '<div style="font-size:13px;color:var(--text-muted);">⏳ جارٍ تجهيز الملفات ورفعها إلى مستودعك على GitHub...</div>';
  }

  try {
    if (kind === 'sima') {
      if (githubState.publishSimaDraft) {
        payload.sima = githubState.publishSimaDraft;
      } else {
        const sid = document.getElementById('ghPubSimaSelect')?.value || '';
        if (!sid) throw new Error('اختر السمة المراد رفعها أولًا');
        payload.sima_id = sid;
      }
    } else if (kind === 'visual_template') {
      const name = title || (typeof currentVisualTemplateName === 'function' ? currentVisualTemplateName() : 'نمط بصري');
      if (typeof visualTemplatePayload !== 'function') throw new Error('تعذر قراءة بيانات النمط البصري الحالي');
      const tpl = visualTemplatePayload(name);
      payload.template_payload = tpl;
      try {
        const zRes = await fetch('/api/visual/template/export', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(tpl),
        });
        if (zRes.ok) {
          payload.zip_base64 = await _blobToBase64(await zRes.blob());
          payload.zip_filename = `${_ghSlugify(name, 'visual-style')}.zip`;
        }
      } catch (e) {}
    } else if (kind === 'print_template') {
      const name = title || (document.getElementById('printTemplateName')?.value || '').trim() || 'قالب طباعة المغني';
      if (typeof collectPrintTemplateSettings !== 'function') throw new Error('تعذر قراءة إعدادات نمط الطباعة الحالي');
      const settings = collectPrintTemplateSettings();
      payload.template_payload = { app: 'almoghni-print-template', name, settings };
      try {
        const zRes = await fetch('/api/print/template/export', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, settings }),
        });
        if (zRes.ok) {
          payload.zip_base64 = await _blobToBase64(await zRes.blob());
          payload.zip_filename = `${_ghSlugify(name, 'print-style')}.zip`;
        }
      } catch (e) {}
    } else if (kind === 'agent_group') {
      const gid = document.getElementById('ghPubGroupSelect')?.value || '';
      if (!gid) throw new Error('اختر مجموعة الوكلاء المراد نشرها');
      payload.group_id = gid;
    } else {
      const content = document.getElementById('ghPubCustomContent')?.value || '';
      if (githubState.publishCustomFile?.base64) {
        payload.content_base64 = githubState.publishCustomFile.base64;
        payload.filename = githubState.publishCustomFile.name;
      } else if (content.trim()) {
        payload.content = content;
        payload.filename = `${_ghSlugify(title || 'shared-item', 'shared-item')}.md`;
      } else {
        throw new Error('اكتب نصًا أو اختر ملفًا لرفعه إلى مستودعك');
      }
    }

    const res = await fetch('/api/github/publish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'تعذر الرفع إلى GitHub');

    githubState.defaultRepo = data.repo || repoName;
    githubState.defaultPrivate = !!data.private;
    const shareUrl = data.folder_url || data.primary_file_url || data.repo_url;
    const visLabel = data.private ? '🔒 خاص (Private)' : '🌍 عام (Public — متاح للجمهور)';
    const filesCount = Array.isArray(data.uploaded_files) ? data.uploaded_files.length : 1;

    if (resultBox) {
      resultBox.hidden = false;
      const attrHtml = data.attribution
        ? `<div style="font-size:12px;color:#0f6e56;margin-top:5px;">⚖️ تم توثيق الإسناد آليًا للأصل: <strong>${_ghEsc(data.attribution.original_name || '')}</strong> (${_ghEsc(data.attribution.original_author || '')})</div>`
        : '';
      const mktHtml = data.claude_marketplace_ready
        ? `<div style="font-size:12px;color:#0f6e56;margin-top:5px;">🤖 تم إنشاء/تحديث <code>.claude-plugin/marketplace.json</code> تلقائيًا (${data.marketplace_plugins_count || 1} مهارة) — جاهز للإضافة مباشرةً في <strong>Claude Desktop ← Add Marketplace</strong> عبر رابط المستودع!</div>`
        : '';
      resultBox.innerHTML = `
        <div class="gh-publish-success">
          <div style="font-weight:800;color:#0f6e56;font-size:14px;">✅ تم الرفع بنجاح إلى مستودعك على GitHub!</div>
          <div style="font-size:12.5px;color:var(--text-muted);margin-top:4px;">
            المستودع: <strong dir="ltr">${_ghEsc(data.full_name)}</strong> · الخصوصية: <strong>${visLabel}</strong> · رُفع ${filesCount} ملف${data.created_repo ? ' (أُنشئ المستودع تلقائيًا ✨)' : ''}
          </div>
          ${attrHtml}
          ${mktHtml}
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <a href="${_ghEsc(shareUrl)}" target="_blank" rel="noopener noreferrer" class="btn-primary-gradient sima-btn-sm">فتح على GitHub ↗</a>
            <a href="${_ghEsc(data.repo_url)}" target="_blank" rel="noopener noreferrer" class="btn-secondary-action sima-btn-sm">${GH_LOGO_SVG} المستودع كاملًا</a>
            <button type="button" class="btn-secondary-action sima-btn-sm" onclick="copyGithubShareLink('${_ghEsc(shareUrl)}')">📋 نسخ رابط السمة للمغني</button>
            ${data.claude_marketplace_ready ? `<button type="button" class="btn-secondary-action sima-btn-sm" onclick="copyGithubShareLink('${_ghEsc(data.repo_url)}')">🤖 نسخ رابط Claude Marketplace</button>` : ''}
          </div>
        </div>
      `;
      resultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    _ghToast(`✅ تم الرفع إلى ${data.full_name} بنجاح!`);
    refreshGithubRepos(false).catch(() => {});
  } catch (err) {
    if (resultBox) {
      resultBox.hidden = false;
      resultBox.innerHTML = `<div style="color:#b91c1c;font-size:13px;font-weight:700;">❌ ${_ghEsc(err.message)}</div>`;
      resultBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
    _ghToast('❌ ' + err.message);
  } finally {
    githubState.busy = false;
    if (btn) { btn.disabled = false; btn.innerHTML = `${GH_LOGO_SVG} رفع ونشر إلى GitHub الآن`; }
  }
}
window.submitGithubPublish = submitGithubPublish;

async function copyGithubShareLink(url) {
  try {
    await navigator.clipboard.writeText(url);
    _ghToast('📋 تم نسخ رابط GitHub للمشاركة والاستيراد');
  } catch (e) {
    prompt('انسخ رابط GitHub:', url);
  }
}
window.copyGithubShareLink = copyGithubShareLink;

// اختصارات مريحة للاستدعاء من تبويب السمات وإعدادات الأنماط
function publishSimaToGithub(simaId) {
  const item = (typeof simatState !== 'undefined' && Array.isArray(simatState.items))
    ? simatState.items.find(s => s.id === simaId)
    : null;
  if (item) {
    const r = _ghSimaEligible(item);
    if (!r.can_publish) {
      _ghToast('⚖️ ' + (r.reason || 'لا يمكن رفع هذه السمة كما هي حفظًا لحقوق المؤلف الأصلي'));
      return;
    }
  }
  openGithubPublishModal({ kind: 'sima', simaId });
}
window.publishSimaToGithub = publishSimaToGithub;

function publishDraftSimaToGithub(draft) {
  if (!draft || !draft.name || !draft.instructions) {
    _ghToast('أكمل اسم السمة وتعليماتها قبل الرفع إلى GitHub');
    return;
  }
  const r = _ghSimaEligible(draft);
  if (!r.can_publish) {
    _ghToast('⚖️ ' + (r.reason || 'لا يمكن رفع هذه السمة كما هي حفظًا لحقوق المؤلف الأصلي'));
    return;
  }
  openGithubPublishModal({ kind: 'sima', draft, title: draft.name, description: draft.description || '' });
}
window.publishDraftSimaToGithub = publishDraftSimaToGithub;

document.addEventListener('DOMContentLoaded', () => {
  initGithubService(false).catch(() => {});
});
