// =============================================================================
// منظومة المغني - إدارة مجموعات الوكلاء المساعدين (agents.js)
// تنظيم الوكلاء في مجموعات، إنشاء وتكرار وحذف المجموعات، وإدارة النماذج بداخلها
// =============================================================================

const AGENT_GROUPS_STORAGE_KEY = 'almojtahed_agent_groups';
const LEGACY_AGENTS_STORAGE_KEY = 'almojtahed_sub_agents';

// قائمة الوكلاء الافتراضية التراثية المتخصصة
const DEFAULT_AGENTS = [
  {
    id: 'agent_fiqh',
    name: 'وكيل الفقه وأصوله',
    desc: 'متخصص في تحرير الفروع الفقهية على المذاهب الأربعة، وتخريج الفروع على الأصول، والقواعد والضوابط الفقهية.',
    enabled: true,
    systemPrompt: 'أنت وكيل الفقه وأصوله في منظومة المغني. مهمتك استخراج المسائل الفقهية وتحرير المعتمد في المذاهب الأربعة مع عزو كل قول لكتابه وصفحته بدقة تامة.',
    temp: 0.15,
    topK: 40,
    repPenalty: 1.1,
    maxTokens: 32768,
    poolSize: 300
  },
  {
    id: 'agent_hadith',
    name: 'وكيل الحديث والرجال',
    desc: 'متخصص في تخريج الأحاديث، وتتبع الأسانيد، والحكم على الرواة من كتب الجرح والتعديل وكتب العلل.',
    enabled: true,
    systemPrompt: 'أنت وكيل الحديث والرجال في منظومة المغني. مهمتك تخريج الأحاديث النبوية وبيان طرقها وأحكام أئمة الصنعة كالبخاري وأبي حاتم وابن حجر.',
    temp: 0.1,
    topK: 30,
    repPenalty: 1.15,
    maxTokens: 32768,
    poolSize: 400
  },
  {
    id: 'agent_tafsir',
    name: 'وكيل التفسير وعلوم القرآن',
    desc: 'متخصص في تحرير أقوال المفسرين بالمأثور وبالدراية، وأسباب النزول، وغريب القرآن والقراءات.',
    enabled: true,
    systemPrompt: 'أنت وكيل التفسير وعلوم القرآن في منظومة المغني. مهمتك جمع تفاسير الآيات من الطبري والقرطبي وابن كثير وغيرهم مع بيان وجوه الإعراب والمعاني.',
    temp: 0.2,
    topK: 40,
    repPenalty: 1.1,
    maxTokens: 32768,
    poolSize: 250
  },
  {
    id: 'agent_history',
    name: 'وكيل التاريخ والتراجم',
    desc: 'متخصص في توثيق وفيات العلماء، وأخبار الأمصار، والأحداث التاريخية وسير الأعلام والملوك.',
    enabled: true,
    systemPrompt: 'أنت وكيل التاريخ والتراجم في منظومة المغني. مهمتك استخراج تراجم الأعلام من تاريخ دمشق وسير أعلام النبلاء والبداية والنهاية.',
    temp: 0.25,
    topK: 50,
    repPenalty: 1.05,
    maxTokens: 65536,
    poolSize: 200
  }
];

let agentGroups = [];

// مزامنة قطعية ثنائية الاتجاه بين المتغير الداخلي و window.agentGroups
try {
  Object.defineProperty(window, 'agentGroups', {
    get() { return agentGroups; },
    set(val) { agentGroups = Array.isArray(val) ? val : []; },
    configurable: true
  });
} catch (e) {
  window.agentGroups = agentGroups;
}

let currentActiveGroupId = null;

// إن فُتحت البطاقة من تبويب آخر (تحقيق المخطوطات) نُعيد ذلك التبويب وموضع التمرير عند الإغلاق
let agentCardReturn = null;
function markAgentCardReturn(tab) {
  const groupsEl = document.getElementById('agentGroupsSection');
  const detailEl = document.getElementById('groupAgentsDetailSection');
  agentCardReturn = {
    tab: tab || '',
    // تبويب التحقيق يتمرر داخليًا تحت الهيدر، فموضعه من حاويته لا من النافذة
    y: tab === 'manuscripts' ? (document.getElementById('paneManuscripts')?.scrollTop || 0) : window.scrollY,
    groupId: currentActiveGroupId,
    groupsDisplay: groupsEl ? groupsEl.style.display : '',
    detailDisplay: detailEl ? detailEl.style.display : '',
  };
}
function clearAgentCardReturn() { agentCardReturn = null; }

// التوافقية العكسية للقوائم العامة
let subAgentsList = [];

// دالة حماية النصوص
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

document.addEventListener('DOMContentLoaded', () => {
  loadAgentGroups();
  renderGroupsTable();
});

// =============================================================================
// إدارة المجموعات (Agent Groups Management)
// =============================================================================

// تحميل المجموعات من التخزين المحلي وخادم المنظومة
async function loadAgentGroups() {
  await (window.almoghniIdentity || Promise.resolve());
  try {
    const rawGroups = localStorage.getItem(ownerStorageKey(AGENT_GROUPS_STORAGE_KEY));
    if (rawGroups) {
      agentGroups = JSON.parse(rawGroups);
    }
  } catch (e) {
    console.error('Error reading local agent groups:', e);
  }

  // ملف الخادم هو المرجع بعد الأرشفة والاسترجاع، بما في ذلك القائمة الفارغة
  let storedOnServer = false;
  let serverChecked = false;
  try {
    const res = await fetch('/api/agent-groups');
    if (res.ok) {
      serverChecked = true;
      const serverGroups = await res.json();
      storedOnServer = res.headers.get('X-Agent-Groups-Stored') === '1';
      if (Array.isArray(serverGroups) && (storedOnServer || serverGroups.length > 0)) {
        agentGroups = serverGroups;
        localStorage.setItem(ownerStorageKey(AGENT_GROUPS_STORAGE_KEY), JSON.stringify(agentGroups));
      }
    }
  } catch (err) {
    console.warn('Could not fetch server agent groups:', err);
  }

  // وكلاء محفوظون في هذا الجهاز ولم يصلوا الخادم بعد: يُرفعون الآن إلى قاعدة بيانات العضو
  if (serverChecked && !storedOnServer && Array.isArray(agentGroups) && agentGroups.length > 0) {
    saveAgentGroups();
  }

  syncSubAgentsList();
  window.agentGroups = agentGroups;
  if (typeof populateChatAgentGroupsDropdown === 'function') {
    populateChatAgentGroupsDropdown();
  }
  if (typeof renderGroupsTable === 'function') {
    renderGroupsTable();
  }
}

// حفظ المجموعات في التخزين المحلي وخادم المنظومة
function saveAgentGroups(updatedGroups = null) {
  try {
    if (updatedGroups && Array.isArray(updatedGroups)) {
      agentGroups = updatedGroups;
    } else if (window.agentGroups && Array.isArray(window.agentGroups) && window.agentGroups.length > 0) {
      agentGroups = window.agentGroups;
    }
    window.agentGroups = agentGroups;
    localStorage.setItem(ownerStorageKey(AGENT_GROUPS_STORAGE_KEY), JSON.stringify(agentGroups));
    syncSubAgentsList();
    if (typeof populateChatAgentGroupsDropdown === 'function') {
      populateChatAgentGroupsDropdown();
    }
    if (typeof renderGroupsTable === 'function') {
      renderGroupsTable();
    }
    // حفظ دائم في قاعدة بيانات العضو على الخادم لحماية البيانات عند مسح الكاش
    fetch('/api/agent-groups', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(agentGroups)
    }).then((res) => {
      if (!res.ok && typeof showToast === 'function') {
        showToast('تعذر حفظ الوكلاء على الخادم. تحقق من تسجيل الدخول ثم أعد المحاولة');
      }
    }).catch(err => console.warn('Sync agent groups to server error:', err));
  } catch (e) {
    console.error('Error saving agent groups:', e);
  }
}

// مزامنة قائمة subAgentsList لضمان توافق الشات وإعدادات النماذج
function clearAgentGroupsFromApp() {
  agentGroups = [];
  currentActiveGroupId = null;
  subAgentsList = [];
  try {
    localStorage.setItem(ownerStorageKey(AGENT_GROUPS_STORAGE_KEY), '[]');
    localStorage.removeItem(LEGACY_AGENTS_STORAGE_KEY);
  } catch (e) {}
  window.agentGroups = [];
  if (typeof populateChatAgentGroupsDropdown === 'function') populateChatAgentGroupsDropdown();
  if (typeof renderGroupsTable === 'function') renderGroupsTable();
}

function syncSubAgentsList() {
  if (currentActiveGroupId) {
    const curGroup = agentGroups.find(g => g.id === currentActiveGroupId);
    subAgentsList = curGroup && curGroup.agents ? curGroup.agents : [];
  } else if (agentGroups.length > 0 && agentGroups[0].agents) {
    subAgentsList = agentGroups[0].agents;
  } else {
    subAgentsList = [];
  }
  // حفظ نسخة متوافقة
  try {
    localStorage.setItem(LEGACY_AGENTS_STORAGE_KEY, JSON.stringify(subAgentsList));
  } catch (e) {}
}

// رسم جدول المجموعات
function renderGroupsTable() {
  const tbody = document.getElementById('agentGroupsTableBody');
  if (!tbody) return;

  if (agentGroups.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="4" class="groups-empty-state">
          <p style="font-size: 14px; margin-bottom: 12px;">لا توجد مجموعات حالياً. ابدأ بإنشاء أول مجموعة لتنظيم وكلائك المساعدين.</p>
          <button type="button" class="btn-flat-primary" onclick="openCreateGroupModal()" style="margin: 0 auto;">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>
            <span>إنشاء مجموعة جديدة</span>
          </button>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = agentGroups.map((group) => {
    const count = group.agents ? group.agents.length : 0;
    const isMcpTeam = (group.dispatch_engine || '').toLowerCase() === 'mcp';
    const engineBadge = isMcpTeam
      ? `<span style="display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:700;padding:2px 8px;border-radius:999px;background:rgba(16,185,129,0.12);color:#059669;border:1px solid rgba(16,185,129,0.35);margin-right:6px;">⚡ MCP المغني السريع</span>`
      : '';
    return `
      <tr id="row_${group.id}">
        <td>
          <div class="group-name-cell" onclick="openGroupAgents('${group.id}')" title="انقر لعرض وتحرير وكلاء هذه المجموعة">
            <span class="group-icon-avatar">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/></svg>
            </span>
            <span>${escapeHtml(group.name)}</span>
            ${engineBadge}
          </div>
        </td>
        <td>
          <div class="group-desc-cell">${escapeHtml(group.desc)}</div>
        </td>
        <td style="text-align: center;">
          <span class="group-badge-count">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 1 0-16 0"/></svg>
            <span>${count} وكيل</span>
          </span>
        </td>
        <td style="text-align: center;">
          <div class="group-actions-cell">
            <!-- زر تحرير (أيقونة): يفتح صفحة إدارة الوكلاء بداخلها وهي الصفحة الحالية -->
            <button type="button" class="action-icon-btn btn-edit-group" onclick="openGroupAgents('${group.id}')" title="تحرير المجموعة وإنشاء النماذج بداخلها">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
            </button>

            <!-- زر تكرار المجموعة (أيقونة) -->
            <button type="button" class="action-icon-btn btn-duplicate-group" onclick="duplicateGroup('${group.id}')" title="تكرار المجموعة مع كافة وكلائها">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect width="13" height="13" x="9" y="9" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
            </button>

            <!-- زر مشاركة المجموعة عبر مشاركة النظام القياسية (ويندوز / ماك) -->
            <button type="button" class="action-icon-btn btn-share-group" onclick="shareSingleGroup('${group.id}')" title="مشاركة المجموعة عبر مشاركة النظام القياسية (ويندوز وماك)">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>
            </button>

            <!-- زر تصدير المجموعة (أيقونة) -->
            <button type="button" class="action-icon-btn btn-export-group" onclick="exportSingleGroup('${group.id}')" title="تصدير هذه المجموعة مع كافة وكلائها كملف JSON">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>
            </button>

            <!-- زر حذف المجموعة (أيقونة) -->
            <button type="button" class="action-icon-btn btn-delete-group" onclick="deleteGroup('${group.id}')" title="حذف المجموعة">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>
            </button>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

// فتح نافذة إنشاء مجموعة جديدة
function openCreateGroupModal() {
  document.getElementById('editGroupId').value = '';
  document.getElementById('groupModalTitle').textContent = 'إنشاء مجموعة وكلاء جديدة';
  document.getElementById('groupNameInput').value = '';
  document.getElementById('groupDescInput').value = '';
  document.getElementById('groupModalSubmitBtn').textContent = 'إنشاء';
  document.getElementById('agentGroupModalOverlay').classList.add('open');
  
  setTimeout(() => {
    document.getElementById('groupNameInput')?.focus();
  }, 100);
}

// إغلاق نافذة المجموعة
function closeGroupModal() {
  document.getElementById('agentGroupModalOverlay').classList.remove('open');
}

function handleGroupModalOverlayClick(e) {
  if (e.target.id === 'agentGroupModalOverlay') {
    closeGroupModal();
  }
}

// حفظ أو إنشاء المجموعة من النافذة
function saveGroupFromModal() {
  const id = document.getElementById('editGroupId').value;
  const name = document.getElementById('groupNameInput').value.trim();
  const desc = document.getElementById('groupDescInput').value.trim();

  if (!name) {
    showToast('يرجى تحديد اسم المجموعة');
    document.getElementById('groupNameInput')?.focus();
    return;
  }

  if (!desc) {
    showToast('يرجى كتابة وصف المجموعة');
    document.getElementById('groupDescInput')?.focus();
    return;
  }

  if (id) {
    // تعديل مجموعة قائمة
    const idx = agentGroups.findIndex(g => g.id === id);
    if (idx !== -1) {
      agentGroups[idx].name = name;
      agentGroups[idx].desc = desc;
      showToast(`تم تحديث مجموعة "${name}" بنجاح`);
    }
  } else {
    // إنشاء مجموعة جديدة
    const newGroup = {
      id: 'group_' + Date.now(),
      name: name,
      desc: desc,
      agents: []
    };
    agentGroups.push(newGroup);
    showToast(`تم إنشاء مجموعة "${name}" بنجاح`);
  }

  saveAgentGroups();
  renderGroupsTable();
  closeGroupModal();
}

// تكرار مجموعة
function duplicateGroup(groupId) {
  const original = agentGroups.find(g => g.id === groupId);
  if (!original) return;

  const cloned = JSON.parse(JSON.stringify(original));
  cloned.id = 'group_' + Date.now();
  cloned.name = original.name + ' (نسخة)';
  
  // تجديد معرفات الوكلاء المنسوخين لتفادي التكرار
  if (cloned.agents && Array.isArray(cloned.agents)) {
    cloned.agents.forEach(a => {
      a.id = 'agent_' + Date.now() + '_' + Math.random().toString(36).substring(2, 6);
    });
  }

  agentGroups.push(cloned);
  saveAgentGroups();
  renderGroupsTable();
  showToast(`تم تكرار مجموعة "${cloned.name}" بنجاح`);
}

// حذف مجموعة
async function deleteGroup(groupId) {
  const group = agentGroups.find(g => g.id === groupId);
  if (!group) return;

  const agentCount = group.agents ? group.agents.length : 0;
  const msg = agentCount > 0 
    ? `هل أنت متأكد من حذف مجموعة «${group.name}»؟ سيتم حذف كافة الوكلاء (${agentCount} وكيل) التابعين لها نهائياً.`
    : `هل أنت متأكد من حذف مجموعة «${group.name}» نهائياً؟`;

  const confirmed = await showConfirmDialog({
    title: 'تأكيد حذف مجموعة الوكلاء',
    message: msg,
    confirmText: 'نعم، احذف المجموعة',
    cancelText: 'إلغاء',
    danger: true,
    icon: 'trash-2'
  });

  if (confirmed) {
    agentGroups = agentGroups.filter(g => g.id !== groupId);
    if (currentActiveGroupId === groupId) {
      showAgentGroupsView();
    }
    saveAgentGroups();
    renderGroupsTable();
    showToast(`تم حذف مجموعة "${group.name}" بنجاح`);
  }
}

// دالة مساعدة لتنزيل ملفات JSON
function downloadAgentJsonFile(filename, dataObj) {
  const jsonStr = JSON.stringify(dataObj, null, 2);
  const blob = new Blob([jsonStr], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 120000);
}

// 1. تصدير مجموعة وكلاء كاملة كملف JSON
function exportSingleGroup(groupId) {
  const group = agentGroups.find(g => g.id === groupId);
  if (!group) {
    if (typeof showToast === 'function') showToast('المجموعة غير موجودة لتصديرها', true);
    return;
  }
  const cleanName = (group.name || 'group').slice(0, 40).replace(/[^a-zA-Z0-9\u0600-\u06FF_-]/g, '_');
  const filename = `agent_group_${cleanName}_${new Date().toISOString().split('T')[0]}.json`;
  const exportPayload = {
    app: 'almojtahed_system',
    version: '2.0',
    type: 'almojtahed_agent_group',
    exported_at: new Date().toISOString(),
    group: group,
    id: group.id,
    name: group.name,
    desc: group.desc,
    agents: group.agents || []
  };
  downloadAgentJsonFile(filename, exportPayload);
  if (typeof showToast === 'function') {
    showToast(`📤 تم تصدير مجموعة «${group.name}» (${(group.agents || []).length} وكلاء) بنجاح!`);
  }
}

// 1.ب. مشاركة مجموعة وكلاء عبر المشاركة القياسية للنظام (ويندوز / ماك)
async function shareSingleGroup(groupId) {
  const group = agentGroups.find(g => g.id === groupId);
  if (!group) {
    if (typeof showToast === 'function') showToast('المجموعة غير موجودة لمشاركتها', true);
    return;
  }
  const cleanName = (group.name || 'group').slice(0, 40).replace(/[^a-zA-Z0-9\u0600-\u06FF_-]/g, '_');
  const filename = `agent_group_${cleanName}_${new Date().toISOString().split('T')[0]}.json`;
  const exportPayload = {
    app: 'almojtahed_system',
    version: '2.0',
    type: 'almojtahed_agent_group',
    exported_at: new Date().toISOString(),
    group: group,
    id: group.id,
    name: group.name,
    desc: group.desc,
    agents: group.agents || []
  };
  const jsonStr = JSON.stringify(exportPayload, null, 2);
  let file = null;
  try {
    file = new File([jsonStr], filename, { type: 'application/json;charset=utf-8' });
  } catch (_e) {
    file = new Blob([jsonStr], { type: 'application/json;charset=utf-8' });
    file.name = filename;
  }
  if (typeof window.presentSystemShareSheet === 'function') {
    await window.presentSystemShareSheet({
      title: `مجموعة وكلاء: ${group.name}`,
      text: `مجموعة وكلاء المغني «${group.name}» (${(group.agents || []).length} وكيلًا)`,
      files: [file]
    });
  } else {
    downloadAgentJsonFile(filename, exportPayload);
    if (typeof showToast === 'function') showToast(`تم حفظ ملف المجموعة «${group.name}» لمشاركته`);
  }
}
window.shareSingleGroup = shareSingleGroup;

// 2. تصدير المجموعة النشطة حالياً
function exportCurrentActiveGroup() {
  if (!currentActiveGroupId) {
    const first = agentGroups[0];
    if (first) exportSingleGroup(first.id);
    return;
  }
  exportSingleGroup(currentActiveGroupId);
}

// 3. تصدير وكيل مفرد كملف JSON
function exportSingleAgent(agentId) {
  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
  const agents = currentGroup && currentGroup.agents ? currentGroup.agents : subAgentsList;
  const agent = agents.find(a => a.id === agentId);
  if (!agent) {
    if (typeof showToast === 'function') showToast('الوكيل غير موجود لتصديره', true);
    return;
  }
  const cleanName = (agent.name || 'agent').slice(0, 40).replace(/[^a-zA-Z0-9\u0600-\u06FF_-]/g, '_');
  const filename = `agent_${cleanName}_${new Date().toISOString().split('T')[0]}.json`;
  const exportPayload = {
    app: 'almojtahed_system',
    version: '2.0',
    type: 'almojtahed_single_agent',
    exported_at: new Date().toISOString(),
    agent: agent,
    ...agent
  };
  downloadAgentJsonFile(filename, exportPayload);
  if (typeof showToast === 'function') {
    showToast(`📤 تم تصدير الوكيل «${agent.name}» كملف JSON بنجاح!`);
  }
}

// 4. استيراد مجموعة وكلاء أو وكيل مفرد
function triggerImportAgentFile() {
  const input = document.getElementById('agentImportFileInput');
  if (input) {
    input.value = '';
    input.click();
  }
}

async function handleAgentFileImport(event) {
  const file = event.target.files?.[0];
  if (!file) return;

  const reader = new FileReader();
  reader.onload = async function (e) {
    try {
      const imported = JSON.parse(e.target.result);
      if (!imported) throw new Error('الملف فارغ');

      // أ) استيراد مجموعة كاملة
      if (imported.type === 'almojtahed_agent_group' || (imported.agents && Array.isArray(imported.agents) && imported.name)) {
        const groupData = imported.group || imported;
        const newGroup = {
          id: groupData.id || `group_${Date.now()}`,
          name: groupData.name || 'مجموعة وكلاء مستوردة',
          desc: groupData.desc || 'مجموعة مستوردة من ملف JSON',
          agents: Array.isArray(groupData.agents) ? groupData.agents : []
        };
        const existingIdx = agentGroups.findIndex(g => g.id === newGroup.id);
        if (existingIdx !== -1) {
          agentGroups[existingIdx] = newGroup;
        } else {
          agentGroups.push(newGroup);
        }
        saveAgentGroups();
        renderGroupsTable();
        if (typeof showToast === 'function') {
          showToast(`📥 تم استيراد مجموعة «${newGroup.name}» بنجاح!`);
        }
        return;
      }

      // ب) استيراد وكيل مفرد
      if (imported.type === 'almojtahed_single_agent' || imported.systemPrompt || imported.system_prompt || imported.role) {
        const agentData = imported.agent || imported;
        const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
        if (!currentGroup) {
          throw new Error('لا توجد مجموعة نشطة لإضافة الوكيل إليها');
        }
        if (!currentGroup.agents) currentGroup.agents = [];

        const newAgent = {
          ...agentData,
          id: agentData.id || `agent_${Date.now()}`,
          name: agentData.name || 'وكيل مستورد'
        };

        const existingAgentIdx = currentGroup.agents.findIndex(a => a.id === newAgent.id);
        if (existingAgentIdx !== -1) {
          currentGroup.agents[existingAgentIdx] = newAgent;
        } else {
          currentGroup.agents.push(newAgent);
        }
        saveAgentGroups();
        renderAgentsGrid();
        renderGroupsTable();
        if (typeof showToast === 'function') {
          showToast(`📥 تم استيراد الوكيل «${newAgent.name}» إلى مجموعة «${currentGroup.name}» بنجاح!`);
        }
        return;
      }

      // ج) مصفوفة مجموعات أو وكلاء
      if (Array.isArray(imported)) {
        let importedCount = 0;
        imported.forEach(item => {
          if (item && item.agents && Array.isArray(item.agents)) {
            agentGroups.push(item);
            importedCount++;
          }
        });
        if (importedCount > 0) {
          saveAgentGroups();
          renderGroupsTable();
          if (typeof showToast === 'function') {
            showToast(`📥 تم استيراد ${importedCount} مجموعات بنجاح!`);
          }
          return;
        }
      }

      throw new Error('صيغة الملف غير مدعومة');
    } catch (err) {
      console.error('Import error:', err);
      if (typeof showToast === 'function') {
        showToast('تعذر استيراد الملف: ' + (err.message || 'صيغة غير صالحة'), true);
      }
    }
  };
  reader.readAsText(file, 'utf-8');
}

// =============================================================================
// فتح صفحة وكلاء المجموعة (الصفحة الحالية لإنشاء النماذج)
// =============================================================================

function openGroupAgents(groupId) {
  const group = agentGroups.find(g => g.id === groupId);
  if (!group) return;

  currentActiveGroupId = groupId;
  subAgentsList = group.agents || [];

  // إخفاء جدول المجموعات وعرض صفحة الوكلاء
  document.getElementById('agentGroupsSection').style.display = 'none';
  document.getElementById('groupAgentsDetailSection').style.display = 'block';

  // تحديث عناوين وبيانات المجموعة
  const titleEl = document.getElementById('currentGroupTitle');
  const descEl = document.getElementById('currentGroupDesc');
  const breadcrumbEl = document.getElementById('currentGroupBreadcrumb');

  if (titleEl) titleEl.textContent = `وكلاء: ${group.name}`;
  if (descEl) descEl.textContent = group.desc;
  if (breadcrumbEl) breadcrumbEl.textContent = `مجموعة: ${group.name}`;

  renderAgentsGrid();
}

// العودة إلى جدول المجموعات
function showAgentGroupsView() {
  currentActiveGroupId = null;
  document.getElementById('groupAgentsDetailSection').style.display = 'none';
  document.getElementById('agentGroupsSection').style.display = 'block';
  renderGroupsTable();
}

// =============================================================================
// إدارة الوكلاء داخل المجموعة الحالية (Agent Cards Grid)
// =============================================================================

function cleanAgentModelTitle(modelId) {
  if (!modelId) return 'النموذج الافتراضي';
  if (modelId.includes('sonnet')) return 'Claude Sonnet';
  if (modelId.includes('deepseek-r1')) return 'DeepSeek R1';
  if (modelId.includes('gemini-2.5-pro')) return 'Gemini 2.5 Pro';
  if (modelId.includes('gpt-4o-mini')) return 'GPT-4o Mini';
  if (modelId.includes('gpt-4o')) return 'GPT-4o';
  if (modelId.includes('o3-mini')) return 'o3-mini';
  if (modelId.includes('local')) return 'المحلي (Offline)';
  const parts = modelId.split('/');
  return parts[parts.length - 1];
}

function getThinkingText(level) {
  if (level === 'low') return 'منخفض';
  if (level === 'high') return 'عالي (عميق)';
  if (level === 'max') return 'أقصى';
  return 'متوسط';
}

function renderAgentsGrid() {
  const grid = document.getElementById('agentsCardsGrid');
  if (!grid) return;

  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId);
  const agents = currentGroup && currentGroup.agents ? currentGroup.agents : subAgentsList;

  if (agents.length === 0) {
    grid.innerHTML = `
      <div style="grid-column: 1 / -1; text-align: center; padding: 48px 20px; background: var(--bg-surface); border: 1px dashed var(--border-subtle); border-radius: var(--radius-md);">
        <p style="font-size: 14px; color: var(--text-muted); margin: 0;">لا يوجد وكلاء في هذه المجموعة بعد.</p>
      </div>
    `;
    return;
  }

  grid.innerHTML = agents.map((agent) => {
    if (agent.kind === 'mcp') {
      const tools = Array.isArray(agent.tools) ? agent.tools : [];
      return `
      <div class="agent-card" id="card_${agent.id}">
        <div class="agent-card-header">
          <div class="agent-title-row">
            <span class="agent-name">${escapeHtml(agent.name)}</span>
            <span class="chat-agent-scope-badge">MCP</span>
          </div>
        </div>
        <p class="agent-desc">${escapeHtml(agent.url || '')}</p>
        <div class="agent-params-badge-grid">
          ${agent.model ? `<span class="param-badge" style="color: var(--accent-clay); border-color: rgba(197, 160, 89, 0.4); font-weight: 600;">🤖 ${cleanAgentModelTitle(agent.model)}</span>` : ''}
          <span class="param-badge">🧠 تفكير: ${getThinkingText(agent.thinking || 'medium')}</span>
          <span class="param-badge">${tools.length} فروع محددة</span>
        </div>
        <div style="font-size: 12px; color: var(--text-light); background: var(--bg-canvas); padding: 8px 10px; border-radius: var(--radius-sm); border: 1px dashed var(--border-subtle); margin-top: 6px; line-height: 1.5; max-height: 64px; overflow-y: auto;">
          ${escapeHtml(tools.map(tool => tool.name).join('، ') || 'بلا فروع')}
        </div>
        <div class="agent-card-footer">
          <button type="button" class="btn-flat-secondary" onclick="openAddMcpModal('${agent.id}')" style="font-size: 12.5px; padding: 4px 12px;">تعديل</button>
        </div>
      </div>`;
    }
    const booksList = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.books && Array.isArray(agent.books)) ? agent.books : [];
    const scopeCount = booksList.length;
    const scopeLabel = scopeCount > 0 ? `نطاق: ${scopeCount} كتب` : 'نطاق: جميع كتب الشاملة';
    const promptText = agent.systemPrompt || agent.system_prompt || '';
    const contextVal = agentContextTokens(agent);

    const isDirectorCard = !!(agent.is_director || agent.role === 'director' || agent.kind === 'director');
    const isToolsMgrCard = (agent.role === 'tools_manager' || agent.kind === 'tools_manager');
    const isAdvisorCard = (agent.role === 'advisor' || agent.kind === 'advisor');
    const rolePill = isDirectorCard
      ? '<span class="param-badge" style="background:rgba(197,160,89,0.16); color:#9a6f1f; border-color:rgba(197,160,89,0.55); font-weight:700;">👑 مدير المشروع</span>'
      : isToolsMgrCard
      ? '<span class="param-badge" style="background:rgba(16,185,129,0.12); color:#047857; border-color:rgba(16,185,129,0.45); font-weight:700;">🧰 مدير الأدوات</span>'
      : isAdvisorCard
      ? '<span class="param-badge" style="background:rgba(139,92,246,0.12); color:#6d28d9; border-color:rgba(139,92,246,0.4); font-weight:700;">🎓 مستشار تحكيم</span>'
      : '';

    return `
      <div class="agent-card" id="card_${agent.id}" style="${isDirectorCard ? 'border-color:rgba(197,160,89,0.65); box-shadow:0 4px 16px rgba(197,160,89,0.12);' : ''}">
        <div class="agent-card-header">
          <div class="agent-title-row" style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
            <span class="agent-name">${escapeHtml(agent.name)}</span>
            ${rolePill}
          </div>
        </div>

        <p class="agent-desc">${escapeHtml(agent.desc || 'وكيل استخراج نصوص الشاملة')}</p>

        <!-- شبكة شارات المعلمات والنماذج والنطاق المخصص -->
        <div class="agent-params-badge-grid">
          <span class="param-badge" style="color: var(--accent-clay); border-color: rgba(197, 160, 89, 0.4); font-weight: 600;">
            🤖 ${cleanAgentModelTitle(agent.model)}
          </span>
          <span class="param-badge">
            🧠 تفكير: ${getThinkingText(agent.thinking || 'medium')}
          </span>
          <span class="param-badge" style="${scopeCount > 0 ? 'color: #3b82f6; border-color: rgba(59, 130, 246, 0.4); font-weight: 600;' : ''}">
            📚 ${scopeLabel}
          </span>
          <span class="param-badge">حرارة: ${agent.temp ?? 0.2}</span>
          <span class="param-badge">Top-K: ${agent.topK ?? agent.top_k ?? 40}</span>
          <span class="param-badge">سياق: ${Number(contextVal).toLocaleString()}</span>
          ${(agent.use_mcp || (currentGroup && (currentGroup.dispatch_engine || '').toLowerCase() === 'mcp' && !agent.is_director && agent.role !== 'director' && agent.role !== 'planner')) ? `
          <span class="param-badge" style="color: #059669; border-color: rgba(16, 185, 129, 0.45); background: rgba(16, 185, 129, 0.08); font-weight: 700;">
            ⚡ عدسة MCP المغني${Array.isArray(agent.mcp_tools) && agent.mcp_tools.length ? ` (${agent.mcp_tools.length} أدوات)` : ''}
          </span>` : `
          <span class="param-badge" style="color: var(--accent-clay); border-color: var(--accent-clay);">
            استرجاع مباشر (${agent.topK ?? agent.top_k ?? 40} نص)
          </span>`}
        </div>

        <!-- التوجيه التخصصي المحدد من المهندس -->
        <div style="font-size: 12px; color: var(--text-light); background: var(--bg-canvas); padding: 8px 10px; border-radius: var(--radius-sm); border: 1px dashed var(--border-subtle); margin-top: 6px; line-height: 1.5; max-height: 64px; overflow-y: auto;">
          <strong style="color: var(--accent-clay);">💬 التوجيه:</strong> ${escapeHtml(promptText || 'استخراج نصوص المسألة بدقة مع أرقام الأجزاء والصفحات.')}
        </div>

        ${scopeCount > 0 ? `
          <div style="font-size: 11.5px; color: var(--text-secondary); background: rgba(59, 130, 246, 0.05); border: 1px solid rgba(59, 130, 246, 0.18); padding: 6px 10px; border-radius: var(--radius-sm); margin-top: 6px; max-height: 52px; overflow-y: auto;">
            <strong style="color: #2563eb;">📚 الكتب المحددة (${scopeCount}):</strong> ${escapeHtml(booksList.join('، '))}
          </div>
        ` : ''}

        <div class="agent-card-footer">
          <button type="button" class="btn-flat-secondary" onclick="editAgent('${agent.id}')" style="font-size: 12.5px; padding: 4px 14px;">
            تعديل
          </button>
        </div>
      </div>
    `;
  }).join('');
}

// تفعيل أو تعطيل وكيل معين داخل المجموعة الحالية
function toggleAgentActive(id, isChecked) {
  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
  if (!currentGroup || !currentGroup.agents) return;

  const agent = currentGroup.agents.find(a => a.id === id);
  if (agent) {
    agent.enabled = isChecked;
    agent.active = isChecked;
    saveAgentGroups();
    showToast(`تم ${isChecked ? 'تفعيل' : 'تعطيل'} ${agent.name}`);
  }
}

// حذف وكيل من المجموعة الحالية
async function deleteAgent(id) {
  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
  if (!currentGroup || !currentGroup.agents) return;

  const agent = currentGroup.agents.find(a => a.id === id);
  if (!agent) return;

  const confirmed = await showConfirmDialog({
    title: 'تأكيد حذف الوكيل',
    message: `هل أنت متأكد من رغبتك في حذف الوكيل «${agent.name}» من هذه المجموعة؟`,
    confirmText: 'نعم، احذف الوكيل',
    cancelText: 'إلغاء',
    danger: true,
    icon: 'user-x'
  });

  if (confirmed) {
    currentGroup.agents = currentGroup.agents.filter(a => a.id !== id);
    saveAgentGroups();
    renderAgentsGrid();
    showToast('تم حذف الوكيل بنجاح');
  }
}

// =============================================================================
// إدارة قائمة النماذج في نافذة إنشاء / تعديل الوكيل
// =============================================================================

function populateAgentModelDropdown(targetModelId = null) {
  const customListEl = document.getElementById('agentCustomModelOptionsList');
  const triggerTextEl = document.getElementById('agentCustomModelTriggerText');
  const hiddenInput = document.getElementById('agentSelectedModelId');
  if (!customListEl) return;

  const activeProvider = localStorage.getItem(ownerStorageKey('almojtahed_active_provider')) || 'openrouter';
  const selectedModelId = targetModelId || hiddenInput?.value || 'anthropic/claude-3.7-sonnet';

  const groups = [];

  if (activeProvider === 'openrouter') {
    const modelsList = (window.openrouterModelsList && window.openrouterModelsList.length > 0) 
      ? window.openrouterModelsList 
      : ((typeof openrouterModelsList !== 'undefined' && openrouterModelsList.length > 0) ? openrouterModelsList : []);

    if (modelsList.length > 0) {
      const suggested = window.SUGGESTED_MODELS || [];
      const parts = typeof partitionMediaModels === 'function'
        ? partitionMediaModels(modelsList)
        : { text: modelsList, image: [], video: [] };
      const ordered = typeof modelsWithSuggestedFirst === 'function'
        ? modelsWithSuggestedFirst(parts.text, true)
        : parts.text;
      const priorityModels = ordered.slice(0, suggested.length);
      const otherModels = ordered.slice(suggested.length);

      groups.push({
        title: '⭐ النماذج المقترحة',
        models: priorityModels
      });

      if (otherModels.length > 0) {
        groups.push({
          title: `📋 كافة نماذج OpenRouter المتاحة (${otherModels.length} نموذج)`,
          models: otherModels
        });
      }
      if (parts.image.length > 0) {
        groups.push({ title: `🖼️ نماذج الصور (${parts.image.length})`, models: parts.image });
      }
      if (parts.video.length > 0) {
        groups.push({ title: `🎬 نماذج الفيديو (${parts.video.length})`, models: parts.video });
      }
    } else {
      // جلب النماذج الحية في الخلفية تلقائياً إذا لم تكن محملة بعد
      fetch('/api/openrouter/models')
        .then(res => res.json())
        .then(data => {
          if (data && data.models && data.models.length > 0) {
            window.openrouterModelsList = data.models;
            if (typeof openrouterModelsList !== 'undefined') openrouterModelsList = data.models;
            populateAgentModelDropdown(targetModelId || document.getElementById('agentSelectedModelId')?.value);
          }
        })
        .catch(e => console.warn('Background models fetch:', e));

      groups.push({
        title: '⭐ النماذج المقترحة',
        models: window.SUGGESTED_MODELS || []
      });
    }
  } else {
    const presets = (typeof PROVIDER_MODELS_PRESETS !== 'undefined' && PROVIDER_MODELS_PRESETS[activeProvider]) || [];
    const providerTitle = typeof getProviderLabel === 'function' ? getProviderLabel(activeProvider) : activeProvider;
    groups.push({
      title: `نماذج ${providerTitle}`,
      models: presets
    });
  }

  groups.push({
    title: 'المحلي (Offline)',
    models: [
      { id: 'local-almojtahed-8b', name: 'Almoghni 8B (المحلي المكمم - بدون إنترنت)' }
    ]
  });

  let selectedName = '';
  let customListHtml = '';

  groups.forEach(g => {
    customListHtml += `<div class="model-group-title">${g.title}</div>`;
    g.models.forEach(m => {
      const isSelected = m.id === selectedModelId;
      const modelDisplayName = m.name || m.id;
      if (isSelected) {
        selectedName = modelDisplayName;
      }
      const tag = typeof getModelTag === 'function' ? getModelTag(m.id) : '';

      customListHtml += `
        <div class="custom-model-item ${isSelected ? 'active' : ''}" 
             data-model-id="${m.id}" 
             data-model-name="${modelDisplayName.replace(/"/g, '&quot;')}"
             data-model-tag="${tag}"
             onclick="selectCustomAgentModel('${m.id}', '${modelDisplayName.replace(/'/g, "\\'")}')">
          <span class="custom-model-item-name" title="${m.id}">${modelDisplayName}</span>
          ${tag ? `<span class="custom-model-item-tag">${tag}</span>` : ''}
        </div>
      `;
    });
  });

  customListEl.innerHTML = customListHtml;

  if (hiddenInput) {
    hiddenInput.value = selectedModelId;
  }
  if (triggerTextEl) {
    triggerTextEl.textContent = selectedName || selectedModelId || 'اختر نموذجاً...';
    triggerTextEl.title = selectedModelId;
  }
}

// فتح وإغلاق قائمة نماذج الوكيل
function toggleAgentModelDropdown(event) {
  if (event) event.stopPropagation();
  const wrapper = document.getElementById('agentCustomModelWrapper');
  if (!wrapper) return;

  const isOpen = wrapper.classList.toggle('open');
  if (isOpen) {
    const input = document.getElementById('agentModelSearchInput');
    if (input) {
      setTimeout(() => {
        input.focus();
        input.select();
      }, 50);
    }
  }
}

function closeAgentModelDropdown() {
  const wrapper = document.getElementById('agentCustomModelWrapper');
  if (wrapper) wrapper.classList.remove('open');
  if (typeof hideModelHoverCard === 'function') hideModelHoverCard();
}

function clearAgentModelSearch() {
  const input = document.getElementById('agentModelSearchInput');
  if (input) {
    input.value = '';
    filterAgentCustomModels('');
    input.focus();
  }
}

function filterAgentCustomModels(query) {
  const container = document.getElementById('agentCustomModelOptionsList');
  if (!container) return;

  const q = (query || '').trim().toLowerCase();
  const items = container.querySelectorAll('.custom-model-item');
  const groups = container.querySelectorAll('.model-group-title');

  let visibleCount = 0;
  items.forEach(item => {
    const id = (item.getAttribute('data-model-id') || '').toLowerCase();
    const name = (item.getAttribute('data-model-name') || '').toLowerCase();
    const tag = (item.getAttribute('data-model-tag') || '').toLowerCase();
    const match = !q || id.includes(q) || name.includes(q) || tag.includes(q);
    item.style.display = match ? 'flex' : 'none';
    if (match) visibleCount++;
  });

  groups.forEach(group => {
    let nextEl = group.nextElementSibling;
    let hasVisibleInGroup = false;
    while (nextEl && !nextEl.classList.contains('model-group-title')) {
      if (nextEl.classList.contains('custom-model-item') && nextEl.style.display !== 'none') {
        hasVisibleInGroup = true;
        break;
      }
      nextEl = nextEl.nextElementSibling;
    }
    group.style.display = (!q || hasVisibleInGroup) ? 'block' : 'none';
  });
}

function selectCustomAgentModel(modelId, modelName) {
  const hiddenInput = document.getElementById('agentSelectedModelId');
  if (hiddenInput) hiddenInput.value = modelId;

  const triggerText = document.getElementById('agentCustomModelTriggerText');
  if (triggerText) {
    triggerText.textContent = modelName;
    triggerText.title = modelId;
  }

  const container = document.getElementById('agentCustomModelOptionsList');
  if (container) {
    container.querySelectorAll('.custom-model-item').forEach(el => {
      if (el.getAttribute('data-model-id') === modelId) {
        el.classList.add('active');
      } else {
        el.classList.remove('active');
      }
    });
  }

  closeAgentModelDropdown();
  if (typeof syncThinkingControls === 'function') syncThinkingControls();
}

// إغلاق قائمة نماذج الوكيل عند النقر خارجها
document.addEventListener('click', function(e) {
  const wrapper = document.getElementById('agentCustomModelWrapper');
  if (wrapper && wrapper.classList.contains('open')) {
    if (!wrapper.contains(e.target)) {
      closeAgentModelDropdown();
    }
  }
  const mcpWrapper = document.getElementById('mcpCustomModelWrapper');
  if (mcpWrapper && mcpWrapper.classList.contains('open')) {
    if (!mcpWrapper.contains(e.target)) {
      closeMcpModelDropdown();
    }
  }
});

// =============================================================================
// فتح نافذة إضافة / تعديل وكيل
// =============================================================================

function agentContextTokens(agent) {
  const explicit = parseInt(agent?.context_tokens || agent?.contextTokens || 0, 10);
  return explicit >= 131072 ? explicit : 1048576;
}

function openAddAgentModal() {
  document.getElementById('editAgentId').value = '';
  document.getElementById('agentModalTitle').textContent = 'إضافة وكيل مساعد جديد';
  document.getElementById('agentNameInput').value = '';
  document.getElementById('agentDescInput').value = '';
  document.getElementById('agentPromptInput').value = '';
  document.getElementById('agentTempInput').value = '0.2';
  document.getElementById('agentTopKInput').value = '40';
  document.getElementById('agentRepInput').value = '1.1';
  document.getElementById('agentTokensInput').value = '1048576';
  document.getElementById('agentPoolInput').value = '250';
  document.getElementById('agentTopRerankInput').value = '40';

  // تعيين النموذج الافتراضي وقائمة النماذج والتفكير
  document.getElementById('agentSelectedModelId').value = 'anthropic/claude-3.7-sonnet';
  document.getElementById('agentThinkingSelect').value = 'medium';
  const _smNew = document.getElementById('agentSearchModeSelect');
  if (_smNew) _smNew.value = 'hybrid';
  const _dirNew = document.getElementById('agentDirectorInput');
  if (_dirNew) _dirNew.checked = false;
  populateAgentModelDropdown('anthropic/claude-3.7-sonnet');

  const deathEl = document.getElementById('agentDeathMaxInput');
  if (deathEl) deathEl.value = '';

  // تعيين نطاق الكتب لجميع كتب الشاملة
  window._currentAgentBooks = [];
  const label = document.getElementById('agentScopeSelectorLabel');
  const badge = document.getElementById('agentScopeSelectedBadge');
  const clearBtn = document.getElementById('btnClearAgentScope');
  if (label) label.textContent = 'جميع كتب الشاملة (8,589 كتاباً)';
  if (badge) badge.style.display = 'none';
  if (clearBtn) clearBtn.style.display = 'none';

  document.getElementById('agentModalOverlay').classList.add('open');
}

function handleAgentRerankCheckChange() {
  // دالة متوافقة لا تقوم بشيء بعد إزالة Reranker
}

function editAgent(id) {
  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
  if (!currentGroup || !currentGroup.agents) return;

  const agent = currentGroup.agents.find(a => a.id === id);
  if (!agent) return;
  if (agent.kind === 'mcp') {
    openAddMcpModal(agent.id);
    return;
  }

  document.getElementById('editAgentId').value = agent.id;
  document.getElementById('agentModalTitle').textContent = `تعديل ${agent.name}`;
  document.getElementById('agentNameInput').value = agent.name;
  document.getElementById('agentDescInput').value = agent.desc;
  document.getElementById('agentPromptInput').value = agent.systemPrompt || agent.system_prompt || '';
  document.getElementById('agentTempInput').value = agent.temp ?? 0.2;
  document.getElementById('agentTopKInput').value = agent.topK ?? agent.top_k ?? 40;
  document.getElementById('agentRepInput').value = agent.repPenalty ?? 1.1;
  document.getElementById('agentTokensInput').value = agentContextTokens(agent);
  document.getElementById('agentPoolInput').value = agent.poolSize || agent.pool_size || 250;
  document.getElementById('agentTopRerankInput').value = agent.topK || agent.top_k || agent.topRerank || agent.top_rerank || 40;
  const _sm = document.getElementById('agentSearchModeSelect');
  if (_sm) _sm.value = agent.search_mode || ((agent.use_hybrid === false) ? 'semantic' : 'hybrid');
  const _dir = document.getElementById('agentDirectorInput');
  if (_dir) _dir.checked = !!(agent.is_director || agent.role === 'director' || agent.kind === 'director');
  const _tm = document.getElementById('agentToolsManagerInput');
  if (_tm) _tm.checked = (agent.role === 'tools_manager' || agent.kind === 'tools_manager');
  const _pl = document.getElementById('agentPlannerInput');
  if (_pl) _pl.checked = (agent.role === 'planner' || agent.kind === 'planner' || agent.role === 'research_planner' || agent.kind === 'research_planner');

  // تعيين النموذج ومستوى التفكير المخزنين
  const modelToSet = agent.model || 'anthropic/claude-3.7-sonnet';
  document.getElementById('agentSelectedModelId').value = modelToSet;
  document.getElementById('agentThinkingSelect').value = agent.thinking || 'medium';
  populateAgentModelDropdown(modelToSet);

  const deathEl = document.getElementById('agentDeathMaxInput');
  if (deathEl) {
    const d = agent.death_max != null ? Number(agent.death_max) : NaN;
    deathEl.value = Number.isFinite(d) && d > 0 ? String(d) : '';
  }

  // تعيين نطاق الكتب المخزن مع فحص البدائل
  const currentBooks = (agent.booksScope && Array.isArray(agent.booksScope)) ? agent.booksScope : (agent.books && Array.isArray(agent.books)) ? agent.books : [];
  window._currentAgentBooks = [...currentBooks];
  const label = document.getElementById('agentScopeSelectorLabel');
  const badge = document.getElementById('agentScopeSelectedBadge');
  const clearBtn = document.getElementById('btnClearAgentScope');

  if (window._currentAgentBooks.length === 0) {
    if (label) label.textContent = 'جميع كتب الشاملة (8,589 كتاباً)';
    if (badge) badge.style.display = 'none';
    if (clearBtn) clearBtn.style.display = 'none';
  } else if (window._currentAgentBooks.length === 1) {
    if (label) label.textContent = window._currentAgentBooks[0];
    if (badge) {
      badge.textContent = '1';
      badge.style.display = 'inline-block';
    }
    if (clearBtn) clearBtn.style.display = 'inline-block';
  } else {
    if (label) label.textContent = `محدد: ${window._currentAgentBooks.length} كتب`;
    if (badge) {
      badge.textContent = window._currentAgentBooks.length;
      badge.style.display = 'inline-block';
    }
    if (clearBtn) clearBtn.style.display = 'inline-block';
  }

  document.getElementById('agentModalOverlay').classList.add('open');
}

function closeAgentModal() {
  document.getElementById('agentModalOverlay').classList.remove('open');
  if (typeof window.onAgentModalClosed === 'function') window.onAgentModalClosed();
  if (!agentCardReturn) return;
  const ret = agentCardReturn;
  agentCardReturn = null;
  currentActiveGroupId = ret.groupId;
  const groupsEl = document.getElementById('agentGroupsSection');
  const detailEl = document.getElementById('groupAgentsDetailSection');
  if (groupsEl) groupsEl.style.display = ret.groupsDisplay;
  if (detailEl) detailEl.style.display = ret.detailDisplay;
  syncSubAgentsList();
  if (ret.tab === 'manuscripts' && typeof msSyncGroupFromEditor === 'function') msSyncGroupFromEditor(ret.y);
}

function handleAgentModalOverlayClick(e) {
  if (e.target.id === 'agentModalOverlay') {
    closeAgentModal();
  }
}

function openAddMcpModal(agentId) {
  const urlInput = document.getElementById('mcpUrlInput');
  const nameInput = document.getElementById('mcpNameInput');
  const status = document.getElementById('mcpVerifyStatus');
  const block = document.getElementById('mcpAdoptBlock');
  const list = document.getElementById('mcpToolList');
  const hidden = document.getElementById('editMcpId');
  window._mcpInspectTools = [];
  if (status) status.textContent = '';
  if (block) block.style.display = 'none';
  if (list) list.innerHTML = '';
  const group = agentGroups.find(item => item.id === currentActiveGroupId);
  const existing = agentId && group ? (group.agents || []).find(item => item.id === agentId && item.kind === 'mcp') : null;
  if (hidden) hidden.value = existing ? existing.id : '';
  if (urlInput) urlInput.value = existing ? (existing.url || '') : '';
  if (nameInput) nameInput.value = existing ? (existing.name || '') : '';
  const authInput = document.getElementById('mcpAuthTokenInput');
  if (authInput) authInput.value = existing ? (existing.auth_token || '') : '';
  document.getElementById('mcpModalTitle').textContent = existing ? `تعديل ${existing.name}` : 'إضافة MCP جديد';
  const thinkSel = document.getElementById('mcpThinkingSelect');
  if (thinkSel) thinkSel.value = (existing && existing.thinking) || 'medium';
  const ctxSel = document.getElementById('mcpContextSelect');
  if (ctxSel) {
    let v = String((existing && (existing.context_tokens || existing.contextTokens)) || 1048576);
    if (![...ctxSel.options].some(o => o.value === v)) v = '1048576';
    ctxSel.value = v;
  }
  const hiddenModel = document.getElementById('mcpSelectedModelId');
  if (hiddenModel) hiddenModel.value = (existing && existing.model) || '';
  populateMcpTargetGroupSelect(group ? group.id : null);
  populateMcpModelDropdown((existing && existing.model) || '');
  document.getElementById('mcpModalOverlay').classList.add('open');
  if (existing && Array.isArray(existing.tools) && existing.tools.length) {
    window._mcpInspectTools = existing.tools.slice();
    renderMcpToolChoices(existing.tools, new Set(existing.tools.map(tool => tool.name)));
  }
}

function closeMcpModal() {
  document.getElementById('mcpModalOverlay')?.classList.remove('open');
}

// نموذج خادم MCP: القائمة القياسية نفسها بفلترتها كما في منتقي نموذج الوكيل؛
// النموذج المختار هنا هو ما يقود أدوات هذا الخادم ويجيب عنه في المحادثات.
function populateMcpModelDropdown(targetModelId = null) {
  const listEl = document.getElementById('mcpCustomModelList');
  const hidden = document.getElementById('mcpSelectedModelId');
  const triggerText = document.getElementById('mcpCustomModelTriggerText');
  if (!listEl) return;
  let selectedModelId = targetModelId || (hidden ? hidden.value : '') || '';
  const activeProvider = (typeof ownerStorageKey === 'function'
    ? localStorage.getItem(ownerStorageKey('almojtahed_active_provider'))
    : localStorage.getItem('almojtahed_active_provider')) || 'openrouter';

  const getOrModels = () => {
    if (Array.isArray(window.openrouterModelsList) && window.openrouterModelsList.length) {
      return window.openrouterModelsList;
    }
    if (typeof openrouterModelsList !== 'undefined' && Array.isArray(openrouterModelsList) && openrouterModelsList.length) {
      window.openrouterModelsList = openrouterModelsList;
      return openrouterModelsList;
    }
    return [];
  };

  const build = () => {
    const modelsList = getOrModels();
    const suggested = window.SUGGESTED_MODELS || [];
    const presets = (typeof PROVIDER_MODELS_PRESETS !== 'undefined' && PROVIDER_MODELS_PRESETS[activeProvider]) || [];

    if (!selectedModelId) {
      if (activeProvider !== 'openrouter' && presets.length) {
        selectedModelId = presets[0].id;
      } else if (suggested.length) {
        selectedModelId = suggested[0].id;
      } else if (modelsList.length) {
        selectedModelId = modelsList[0].id;
      }
    }

    let html = '';
    let selectedName = '';
    const renderGroup = (title, models) => {
      if (!models || !models.length) return;
      html += `<div class="model-group-title">${title}</div>`;
      models.forEach(m => {
        if (!m || !m.id) return;
        const name = m.name || m.id;
        if (m.id === selectedModelId && !selectedName) selectedName = name;
        const tag = typeof getModelTag === 'function' ? getModelTag(m.id) : '';
        const safeId = String(m.id).replace(/'/g, "\\'");
        const safeName = String(name).replace(/'/g, "\\'");
        html += `<div class="custom-model-item ${m.id === selectedModelId ? 'active' : ''}" data-model-id="${escapeHtml(m.id)}" data-model-name="${escapeHtml(name)}" data-model-tag="${escapeHtml(tag)}" onclick="selectMcpAgentModel('${safeId}', '${safeName}')"><span class="custom-model-item-name" title="${escapeHtml(m.id)}">${escapeHtml(name)}</span>${tag ? `<span class="custom-model-item-tag">${escapeHtml(tag)}</span>` : ''}</div>`;
      });
    };

    if (activeProvider === 'openrouter') {
      if (modelsList.length) {
        const parts = typeof partitionMediaModels === 'function'
          ? partitionMediaModels(modelsList) : { text: modelsList, image: [], video: [] };
        const ordered = typeof modelsWithSuggestedFirst === 'function'
          ? modelsWithSuggestedFirst(parts.text, true) : parts.text;
        const priorityCount = Math.max(suggested.length, 8);
        renderGroup('⭐ النماذج المقترحة', ordered.slice(0, priorityCount));
        renderGroup(`📋 كافة نماذج OpenRouter المتاحة (${ordered.length} نموذج)`, ordered.slice(priorityCount));
      } else {
        renderGroup('⭐ النماذج المقترحة', suggested);
      }
    } else {
      const providerTitle = typeof getProviderLabel === 'function' ? getProviderLabel(activeProvider) : activeProvider;
      renderGroup(`نماذج ${providerTitle}`, presets);
      if (suggested.length) renderGroup('⭐ نماذج OpenRouter المقترحة', suggested);
    }

    renderGroup('المحلي (Offline)', [
      { id: 'local-almojtahed-8b', name: 'Almoghni 8B (المحلي المكمم - بدون إنترنت)' }
    ]);

    listEl.innerHTML = html || '<div class="custom-model-item"><span class="custom-model-item-name">لا نماذج متاحة</span></div>';
    if (hidden && selectedModelId) hidden.value = selectedModelId;
    if (triggerText) {
      triggerText.textContent = selectedName || selectedModelId || 'اختر نموذجاً...';
      triggerText.title = selectedModelId || '';
    }
  };

  build();
  if (activeProvider === 'openrouter' && !modelsListReady()) {
    fetch('/api/openrouter/models')
      .then(r => r.json())
      .then(d => {
        if (d && Array.isArray(d.models) && d.models.length) {
          window.openrouterModelsList = d.models;
          if (typeof openrouterModelsList !== 'undefined') openrouterModelsList = d.models;
          build();
        }
      })
      .catch(() => {});
  }
}

function modelsListReady() {
  return !!((Array.isArray(window.openrouterModelsList) && window.openrouterModelsList.length)
    || (typeof openrouterModelsList !== 'undefined' && Array.isArray(openrouterModelsList) && openrouterModelsList.length));
}

function toggleMcpModelDropdown(event) {
  if (event) event.stopPropagation();
  const wrapper = document.getElementById('mcpCustomModelWrapper');
  if (!wrapper) return;
  const listEl = document.getElementById('mcpCustomModelList');
  if (listEl && !listEl.querySelector('.custom-model-item[data-model-id]')) {
    populateMcpModelDropdown(document.getElementById('mcpSelectedModelId')?.value || '');
  }
  const isOpen = wrapper.classList.toggle('open');
  if (isOpen) {
    const input = document.getElementById('mcpModelSearchInput');
    if (input) setTimeout(() => { input.focus(); input.select(); }, 50);
  }
}

function closeMcpModelDropdown() {
  const wrapper = document.getElementById('mcpCustomModelWrapper');
  if (wrapper) wrapper.classList.remove('open');
}

function filterMcpModelDropdown(query) {
  const container = document.getElementById('mcpCustomModelList');
  if (!container) return;
  const q = (query || '').trim().toLowerCase();
  container.querySelectorAll('.custom-model-item').forEach(item => {
    const id = (item.getAttribute('data-model-id') || '').toLowerCase();
    const name = (item.getAttribute('data-model-name') || '').toLowerCase();
    const tag = (item.getAttribute('data-model-tag') || '').toLowerCase();
    item.style.display = (!q || id.includes(q) || name.includes(q) || tag.includes(q)) ? 'flex' : 'none';
  });
  container.querySelectorAll('.model-group-title').forEach(group => {
    let nextEl = group.nextElementSibling;
    let hasVisible = false;
    while (nextEl && !nextEl.classList.contains('model-group-title')) {
      if (nextEl.classList.contains('custom-model-item') && nextEl.style.display !== 'none') { hasVisible = true; break; }
      nextEl = nextEl.nextElementSibling;
    }
    group.style.display = (!q || hasVisible) ? 'block' : 'none';
  });
}

function selectMcpAgentModel(modelId, modelName) {
  const hidden = document.getElementById('mcpSelectedModelId');
  if (hidden) hidden.value = modelId;
  const triggerText = document.getElementById('mcpCustomModelTriggerText');
  if (triggerText) {
    triggerText.textContent = modelName;
    triggerText.title = modelId;
  }
  const container = document.getElementById('mcpCustomModelList');
  if (container) {
    container.querySelectorAll('.custom-model-item').forEach(el => {
      el.classList.toggle('active', el.getAttribute('data-model-id') === modelId);
    });
  }
  closeMcpModelDropdown();
}

function populateMcpTargetGroupSelect(preferredGroupId = null) {
  const sel = document.getElementById('mcpTargetGroupSelect');
  if (!sel) return;
  const groups = Array.isArray(agentGroups) ? agentGroups : [];
  const chosenId = preferredGroupId || currentActiveGroupId || (groups[0] && groups[0].id) || '';
  if (!groups.length) {
    sel.innerHTML = '<option value="__new_default__">مجموعة خوادم MCP والوكلاء (تُنشأ تلقائيًا)</option>';
    return;
  }
  sel.innerHTML = groups.map(g => {
    const label = g.name || g.id;
    const count = Array.isArray(g.agents) ? g.agents.length : 0;
    return `<option value="${escapeHtml(g.id)}" ${g.id === chosenId ? 'selected' : ''}>${escapeHtml(label)} (${count} وكيل)</option>`;
  }).join('');
  if (chosenId && groups.some(g => g.id === chosenId)) {
    sel.value = chosenId;
  }
}

function renderMcpToolChoices(tools, selected) {
  const list = document.getElementById('mcpToolList');
  const block = document.getElementById('mcpAdoptBlock');
  if (block) block.style.display = 'block';
  populateMcpTargetGroupSelect();
  const modelListEl = document.getElementById('mcpCustomModelList');
  if (!modelListEl || !modelListEl.querySelector('.custom-model-item[data-model-id]')) {
    populateMcpModelDropdown(document.getElementById('mcpSelectedModelId')?.value || '');
  }
  if (!list) return;
  list.innerHTML = (tools || []).map(tool => {
    const descAr = tool.description_ar || '';
    const descRaw = tool.description || '';
    const shownDesc = descAr || descRaw;
    const origTitle = (descAr && descRaw && descAr !== descRaw) ? ` title="${escapeHtml(descRaw)}"` : '';
    return `
    <label style="display: flex; gap: 8px; align-items: flex-start; padding: 4px 0; font-size: 13px;"${origTitle}>
      <input type="checkbox" value="${escapeHtml(tool.name)}" ${selected.has(tool.name) ? 'checked' : ''}>
      <span><strong>${escapeHtml(tool.name)}</strong><br><span style="color: var(--text-muted);">${escapeHtml(shownDesc)}</span></span>
    </label>`;
  }).join('') || '<p>لا توجد فروع في هذا الخادم.</p>';
}

function useInternalMcp() {
  const input = document.getElementById('mcpUrlInput');
  if (input) input.value = window.location.origin + '/mcp';
  const nameInput = document.getElementById('mcpNameInput');
  if (nameInput && !nameInput.value.trim()) nameInput.value = 'المغني';
  verifyMcpUrl();
}

async function verifyMcpUrl() {
  const url = (document.getElementById('mcpUrlInput')?.value || '').trim();
  const status = document.getElementById('mcpVerifyStatus');
  const button = document.getElementById('mcpVerifyBtn');
  if (!url) {
    showToast('ضع رابط خادم MCP');
    return;
  }
  if (button) button.disabled = true;
  if (status) status.textContent = 'جارٍ التحقق من الرابط...';
  const control = new AbortController();
  const timer = setTimeout(() => control.abort(), 45000);
  try {
    const _orKey = (typeof readProviderKeys === 'function' ? (readProviderKeys()?.openrouter || '') : '') || '';
    const authToken = (document.getElementById('mcpAuthTokenInput')?.value || '').trim();
    const response = await fetch('/api/mcp/inspect', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, auth_token: authToken, api_key: _orKey, translate: true }),
      signal: control.signal
    });
    const data = await response.json();
    if (!response.ok || data.status === 'error') {
      if (status) {
        status.textContent = data.error || 'تعذر قراءة الخادم';
        if (data.auth_required) {
          document.getElementById('mcpAuthTokenInput')?.focus();
        }
      }
      return;
    }
    window._mcpInspectTools = data.tools || [];
    if (!window._mcpInspectTools.length) {
      if (status) status.textContent = 'اتصل الرابط لكن الخادم لم يرجع أي فرع. تأكد أنه خادم MCP يعمل.';
      return;
    }
    renderMcpToolChoices(window._mcpInspectTools, new Set(window._mcpInspectTools.map(tool => tool.name)));
    if (status) status.textContent = `تم العثور على ${window._mcpInspectTools.length} فرع${data.translated ? ' (مترجمة للعربية 🌐)' : ''}. حدّد ما تريد ثم سمِّه.`;
  } catch (e) {
    if (status) status.textContent = e && e.name === 'AbortError'
      ? 'انتهت مهلة الاتصال بالخادم دون رد. تحقق من الرابط ثم أعد المحاولة.'
      : 'تعذر الاتصال بالخادم';
  } finally {
    clearTimeout(timer);
    if (button) button.disabled = false;
  }
}

function adoptMcpBranches() {
  const targetGroupId = document.getElementById('mcpTargetGroupSelect')?.value || currentActiveGroupId || '';
  let group = agentGroups.find(item => item.id === targetGroupId)
    || agentGroups.find(item => item.id === currentActiveGroupId)
    || agentGroups[0];
  if (!group) {
    group = {
      id: 'group_mcp_' + Date.now(),
      name: 'مجموعة خوادم MCP والوكلاء',
      desc: 'مجموعة وكلاء وخوادم MCP المعتمدة',
      agents: []
    };
    agentGroups.push(group);
  }
  if (!group.agents) group.agents = [];
  const name = (document.getElementById('mcpNameInput')?.value || '').trim();
  const url = (document.getElementById('mcpUrlInput')?.value || '').trim();
  const chosen = [...document.querySelectorAll('#mcpToolList input:checked')].map(box =>
    (window._mcpInspectTools || []).find(tool => tool.name === box.value)
  ).filter(Boolean);
  if (!name) {
    showToast('سمِّ هذه الفروع، مثل: وكيل كتب السنة');
    document.getElementById('mcpNameInput')?.focus();
    return;
  }
  if (!chosen.length) {
    showToast('حدّد فرعاً واحداً على الأقل');
    return;
  }
  const id = document.getElementById('editMcpId')?.value || ('mcp_agent_' + Date.now());
  const selectedModel = document.getElementById('mcpSelectedModelId')?.value
    || (window.SUGGESTED_MODELS && window.SUGGESTED_MODELS[0] && window.SUGGESTED_MODELS[0].id)
    || 'anthropic/claude-3.7-sonnet';
  const record = {
    id,
    kind: 'mcp',
    name,
    url,
    auth_token: (document.getElementById('mcpAuthTokenInput')?.value || '').trim(),
    tools: chosen,
    model: selectedModel,
    thinking: document.getElementById('mcpThinkingSelect')?.value || 'medium',
    context_tokens: parseInt(document.getElementById('mcpContextSelect')?.value || '1048576', 10) || 1048576,
    desc: `فروع MCP: ${chosen.map(tool => tool.name).join('، ')}`,
    enabled: true,
    active: true,
    books: [],
    booksScope: []
  };
  const index = group.agents.findIndex(agent => agent.id === id);
  if (index === -1) group.agents.push(record);
  else group.agents[index] = { ...group.agents[index], ...record };
  saveAgentGroups();
  if (currentActiveGroupId === group.id) {
    renderAgentsGrid();
  }
  closeMcpModal();
  showToast(`تم اعتماد «${name}» في مجموعة «${group.name || 'الوكلاء'}» بنجاح ✅`);
}

// حفظ الوكيل داخل المجموعة المحددة
function saveAgentFromModal() {
  if (window._rdAssistantMode && typeof window.rdSaveAssistantFromAgentModal === 'function') {
    window.rdSaveAssistantFromAgentModal();
    return;
  }
  const currentGroup = agentGroups.find(g => g.id === currentActiveGroupId) || agentGroups[0];
  if (!currentGroup) return;
  if (!currentGroup.agents) currentGroup.agents = [];

  const id = document.getElementById('editAgentId').value;
  const name = document.getElementById('agentNameInput').value.trim();
  const desc = document.getElementById('agentDescInput').value.trim();
  const prompt = document.getElementById('agentPromptInput').value.trim();
  const model = document.getElementById('agentSelectedModelId')?.value || 'anthropic/claude-3.7-sonnet';
  const thinking = document.getElementById('agentThinkingSelect')?.value || 'medium';
  const booksScope = [...(window._currentAgentBooks || [])];
  const deathMax = (typeof parseScopeDeathYear === 'function')
    ? parseScopeDeathYear(document.getElementById('agentDeathMaxInput')?.value)
    : (parseInt(document.getElementById('agentDeathMaxInput')?.value, 10) || null);

  if (!name) {
    showToast('يرجى تحديد اسم الوكيل');
    return;
  }

  const _isDirector = !!document.getElementById('agentDirectorInput')?.checked;
  const _isToolsManager = !!document.getElementById('agentToolsManagerInput')?.checked && !_isDirector;
  const _isPlanner = !!document.getElementById('agentPlannerInput')?.checked && !_isDirector && !_isToolsManager;
  const _searchMode = document.getElementById('agentSearchModeSelect')?.value || 'hybrid';
  const agentData = {
    is_director: _isDirector,
    role: _isDirector ? 'director' : (_isToolsManager ? 'tools_manager' : (_isPlanner ? 'planner' : '')),
    search_mode: _searchMode,
    use_hybrid: _searchMode !== 'semantic',
    extract_count: parseInt(document.getElementById('agentTopRerankInput').value || document.getElementById('agentTopKInput').value || 40),
    id: id || ('agent_' + Date.now()),
    name: name,
    desc: desc || 'وكيل تراثي مساعد',
    model: model,
    thinking: thinking,
    books: booksScope,
    booksScope: booksScope,
    death_max: deathMax || null,
    scope_summary: booksScope.join('، ') || 'كامل مصادر الشاملة',
    enabled: true,
    active: true,
    systemPrompt: prompt,
    system_prompt: prompt,
    temp: parseFloat(document.getElementById('agentTempInput').value || 0.2),
    topK: parseInt(document.getElementById('agentTopKInput').value || 40),
    top_k: parseInt(document.getElementById('agentTopKInput').value || 40),
    repPenalty: parseFloat(document.getElementById('agentRepInput').value || 1.1),
    context_tokens: parseInt(document.getElementById('agentTokensInput').value || 1048576),
    maxTokens: 65536,
    max_tokens: 65536,
    poolSize: parseInt(document.getElementById('agentPoolInput').value || 250),
    pool_size: parseInt(document.getElementById('agentPoolInput').value || 250),
    topK: parseInt(document.getElementById('agentTopRerankInput').value || document.getElementById('agentTopKInput').value || 40),
    top_k: parseInt(document.getElementById('agentTopRerankInput').value || document.getElementById('agentTopKInput').value || 40)
  };

  if (id) {
    const idx = currentGroup.agents.findIndex(a => a.id === id);
    if (idx !== -1) {
      currentGroup.agents[idx] = { ...currentGroup.agents[idx], ...agentData };
    }
  } else {
    currentGroup.agents.push(agentData);
  }

  // تثبيت دور وكيل الخطة أو نزعه صراحة عند التعديل (لا يبقى من حفظ سابق)
  const _savedPlannerAgent = currentGroup.agents.find(a => a.id === (id || agentData.id));
  if (_savedPlannerAgent) {
    if (_isPlanner) {
      _savedPlannerAgent.role = 'planner';
      _savedPlannerAgent.kind = 'planner';
    } else if (_savedPlannerAgent.role === 'planner' || _savedPlannerAgent.kind === 'planner' ||
               _savedPlannerAgent.role === 'research_planner' || _savedPlannerAgent.kind === 'research_planner') {
      _savedPlannerAgent.role = '';
      _savedPlannerAgent.kind = '';
    }
  }

  // قائد واحد في المجموعة: نزع القيادة عن غير المعيّن
  if (_isDirector) {
    const savedId = id || agentData.id;
    (currentGroup.agents || []).forEach(a => {
      if (a.id !== savedId && (a.is_director || a.role === 'director')) {
        a.is_director = false;
        if (a.role === 'director') a.role = '';
      }
    });
  }

  // مدير أدوات واحد في المجموعة: نزع الدور عن غير المعيّن
  if (_isToolsManager) {
    const savedId = id || agentData.id;
    (currentGroup.agents || []).forEach(a => {
      if (a.id !== savedId && (a.role === 'tools_manager' || a.kind === 'tools_manager')) {
        a.role = '';
        if (a.kind === 'tools_manager') a.kind = '';
      }
    });
  }

  // وكيل خطة واحد في المجموعة: نزع الدور عن غير المعيّن
  if (_isPlanner) {
    agentData.kind = 'planner';
    const savedId = id || agentData.id;
    (currentGroup.agents || []).forEach(a => {
      if (a.id !== savedId && (a.role === 'planner' || a.kind === 'planner' ||
          a.role === 'research_planner' || a.kind === 'research_planner')) {
        a.role = '';
        if (a.kind === 'planner' || a.kind === 'research_planner') a.kind = '';
      }
    });
  }

  saveAgentGroups();
  renderAgentsGrid();
  closeAgentModal();
  showToast('تم حفظ إعدادات الوكيل المساعد بنجاح');
  // إن فُتحت البطاقة من قائمة المحادثة حدّث قائمتها وشارة القيادة فورًا
  if (typeof populateSubAgentsDropdown === 'function') populateSubAgentsDropdown(currentGroup.id);
  if (typeof refreshDirectorAuthorityUI === 'function') refreshDirectorAuthorityUI();
}

// =============================================================================
// تصدير للدوال العامة
// =============================================================================
window.loadAgentGroups = loadAgentGroups;
window.openAgentEditorForGroup = function (groupId, agentId) {
  currentActiveGroupId = groupId;
  if (typeof loadAgentGroups === 'function' && (!agentGroups || !agentGroups.length)) loadAgentGroups();
  editAgent(agentId);
};
window.saveAgentGroups = saveAgentGroups;
window.renderGroupsTable = renderGroupsTable;
window.openCreateGroupModal = openCreateGroupModal;
window.closeGroupModal = closeGroupModal;
window.handleGroupModalOverlayClick = handleGroupModalOverlayClick;
window.saveGroupFromModal = saveGroupFromModal;
window.duplicateGroup = duplicateGroup;
window.deleteGroup = deleteGroup;
window.openGroupAgents = openGroupAgents;
window.showAgentGroupsView = showAgentGroupsView;
window.renderAgentsGrid = renderAgentsGrid;
window.toggleAgentActive = toggleAgentActive;
window.deleteAgent = deleteAgent;
window.openAddAgentModal = openAddAgentModal;
window.useInternalMcp = useInternalMcp;
window.openAddMcpModal = openAddMcpModal;
window.openMcpModal = openAddMcpModal;
window.toggleMcpModelDropdown = toggleMcpModelDropdown;
window.filterMcpModelDropdown = filterMcpModelDropdown;
window.selectMcpAgentModel = selectMcpAgentModel;
window.populateMcpModelDropdown = populateMcpModelDropdown;
window.closeMcpModal = closeMcpModal;
window.verifyMcpUrl = verifyMcpUrl;
window.adoptMcpBranches = adoptMcpBranches;
window.editAgent = editAgent;
window.markAgentCardReturn = markAgentCardReturn;
window.clearAgentCardReturn = clearAgentCardReturn;
window.closeAgentModal = closeAgentModal;
window.handleAgentModalOverlayClick = handleAgentModalOverlayClick;
window.handleAgentRerankCheckChange = handleAgentRerankCheckChange;
// فتح نافذة تحديد نطاق كتب الوكيل
function openAgentSearchScopeModal() {
  if (typeof openSearchScopeModal === 'function') {
    openSearchScopeModal('agent');
  } else if (window.openSearchScopeModal) {
    window.openSearchScopeModal('agent');
  } else {
    const modal = document.getElementById('searchScopeModal');
    if (modal) {
      modal.style.zIndex = '3000';
      modal.style.display = 'flex';
      modal.classList.add('open');
    }
  }
}

// إلغاء نطاق كتب الوكيل والعودة لجميع الكتب
function resetAgentSearchScope(event) {
  if (event) event.stopPropagation();
  window._currentAgentBooks = [];
  const label = document.getElementById('agentScopeSelectorLabel');
  const badge = document.getElementById('agentScopeSelectedBadge');
  const clearBtn = document.getElementById('btnClearAgentScope');
  if (label) label.textContent = 'جميع كتب الشاملة (8,589 كتاباً)';
  if (badge) badge.style.display = 'none';
  if (clearBtn) clearBtn.style.display = 'none';
  showToast('تمت إعادة نطاق الوكيل إلى جميع كتب الشاملة');
}

window.openAgentSearchScopeModal = openAgentSearchScopeModal;
window.resetAgentSearchScope = resetAgentSearchScope;
window.populateAgentModelDropdown = populateAgentModelDropdown;
window.toggleAgentModelDropdown = toggleAgentModelDropdown;
window.closeAgentModelDropdown = closeAgentModelDropdown;
window.clearAgentModelSearch = clearAgentModelSearch;
window.filterAgentCustomModels = filterAgentCustomModels;
window.selectCustomAgentModel = selectCustomAgentModel;
window.exportSingleGroup = exportSingleGroup;
window.exportCurrentActiveGroup = exportCurrentActiveGroup;
window.exportSingleAgent = exportSingleAgent;
window.triggerImportAgentFile = triggerImportAgentFile;
window.handleAgentFileImport = handleAgentFileImport;
