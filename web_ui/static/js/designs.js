/* تبويب «تصاميم»: فكرة قصيرة → بحث في كتب «تعليق وشرح مختصر» المعتمدة
   بنموذج ثابت (Gemini 3.8 Flash) يصوغ توجيه صورة بهوية المغني →
   توليد الصورة بنموذج ثابت عبر OpenRouter وختمها بشعار المغني. */
const DESIGN_TEXT_MODEL = 'google/gemini-3.8-flash';
const DESIGNS_STORE_KEY = 'almujtahed_designs_v1';
let designMessages = [];
let designBusy = false;
let designsInitDone = false;

function designBooksUnion() {
  const books = new Set();
  try {
    (SELECTION_RESEARCH_KINDS || []).forEach(kind => (kind.books || []).forEach(b => books.add(b)));
  } catch (e) { /* chat.js لم يُحمّل بعد */ }
  return [...books];
}

/* فحص الطلب وتصنيفه إلى فنّه: كلمات مفتاحية مرجحة لكل فن من فنون
   «تعليق وشرح مختصر»، فيُحصر البحث في كتب الفن الغالب (أو فنّين
   متقاربين) بدل الكتب كلها — دقة أعلى وبحث أسرع. */
const DESIGN_KIND_KEYWORDS = {
  tafsir: ['تفسير', 'قوله تعالى', 'سورة', 'المفسر', 'تأويل الآية', 'آيات القرآن', 'سبب النزول'],
  fiqh: ['فقه', 'حكم شرعي', 'الصلاة', 'الصيام', 'الزكاة', 'الحج', 'الطلاق', 'الزواج', 'البيع', 'الميراث', 'الطهارة', 'المذهب', 'المالكية', 'الشافعية', 'الحنفية', 'الحنابلة', 'مسألة فقهية', 'العبادات', 'المعاملات', 'الأحكام'],
  aqeeda: ['عقيدة', 'التوحيد', 'الإيمان والكفر', 'الشرك', 'البدعة', 'الأسماء والصفات', 'القضاء والقدر', 'أهل السنة', 'المعتزلة', 'الأشاعرة'],
  hadith: ['شرح حديث', 'حديث نبوي', 'قال رسول الله', 'رواه البخاري في صحيحه', 'رواه مسلم', 'أحاديث الأحكام', 'فوائد الحديث'],
  takhrij: ['تخريج', 'درجة الحديث', 'صححه', 'ضعفه', 'إسناد الحديث', 'رجال الإسناد', 'علل الحديث', 'حسن صحيح'],
  usul: ['أصول الفقه', 'قاعدة فقهية', 'مقاصد الشريعة', 'القياس', 'الإجماع', 'الاستحسان', 'سد الذرائع', 'المصلحة المرسلة'],
  language: ['معنى كلمة', 'في اللغة', 'اشتقاق', 'غريب الحديث', 'إعراب', 'البلاغة', 'النحو', 'الصرف', 'معجم'],
  tarikh: ['تاريخ', 'معركة', 'غزوة', 'الدولة', 'الخليفة', 'الفتوحات', 'الأندلس', 'العثمانية', 'الأموية', 'العباسية', 'حصار', 'العصور', 'وقعة'],
  sira: ['سيرة', 'ترجمة', 'تراجم', 'مناقب', 'طلب الحديث', 'طلب العلم', 'رحلة الإمام', 'شيوخه', 'تلاميذه', 'وفاة', 'مولده', 'نشأته', 'ابن تيمية', 'ابن خلدون', 'الإمام البخاري', 'الإمام الشافعي', 'الإمام مالك', 'ابن حنبل', 'الغزالي', 'النووي', 'الذهبي', 'ابن كثير', 'رحلة'],
  mudun: ['مدينة', 'أين تقع', 'البلدان', 'جغرافيا', 'معالم المدينة', 'أحياء المدينة', 'أسوار المدينة'],
  fatawa: ['فتوى', 'فتاوى', 'يفتي', 'المفتي', 'أفتى']
};

function normalizeDesignText(text) {
  return String(text || '')
    .replace(/[ً-ٰٟ]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .toLowerCase();
}

function classifyDesignKinds(idea) {
  let kinds = [];
  try { kinds = SELECTION_RESEARCH_KINDS || []; } catch (e) { kinds = []; }
  if (!kinds.length) return { kinds: [], label: 'الكتب المعتمدة', books: designBooksUnion(), angles: '' };
  const text = normalizeDesignText(idea);
  const scored = kinds.map(kind => {
    let score = 0;
    (DESIGN_KIND_KEYWORDS[kind.id] || []).forEach(phrase => {
      if (text.includes(normalizeDesignText(phrase))) score += phrase.length >= 5 ? 3 : 2;
    });
    return { kind, score };
  }).filter(item => item.score > 0).sort((a, b) => b.score - a.score);

  let chosen;
  if (!scored.length) {
    chosen = kinds;
  } else if (scored.length === 1 || scored[0].score - scored[1].score >= 2) {
    chosen = [scored[0].kind];
  } else {
    chosen = scored.filter(item => item.score >= scored[0].score - 2).slice(0, 2).map(item => item.kind);
  }
  const books = [...new Set(chosen.flatMap(kind => kind.books || []))];
  const label = chosen.length === kinds.length ? 'كل الفنون المعتمدة' : chosen.map(kind => `${kind.icon} ${kind.label}`).join(' + ');
  return { kinds: chosen, label, books, angles: chosen.map(kind => kind.angle).join('؛ ') };
}

const DESIGN_KIND_STATE_KEY = 'almujtahed_designs_kinds_v1';
let designKindState = { auto: true, selected: [] };

function loadDesignKindState() {
  try {
    const raw = localStorage.getItem(DESIGN_KIND_STATE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      designKindState = {
        auto: parsed.auto !== false,
        selected: Array.isArray(parsed.selected) ? parsed.selected : []
      };
    }
  } catch (e) { /* حالة افتراضية */ }
  return designKindState;
}

function saveDesignKindState() {
  try { localStorage.setItem(DESIGN_KIND_STATE_KEY, JSON.stringify(designKindState)); } catch (e) {}
}

/* تحديد الكتب كتابًا كتابًا: إضافات وحذوفات المستخدم فوق نطاق الفنون */
const DESIGN_BOOKS_STATE_KEY = 'almujtahed_designs_books_v1';
let designBooksState = { added: [], removed: [] };

function loadDesignBooksState() {
  try {
    const raw = localStorage.getItem(DESIGN_BOOKS_STATE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      designBooksState = {
        added: Array.isArray(parsed.added) ? parsed.added : [],
        removed: Array.isArray(parsed.removed) ? parsed.removed : []
      };
    }
  } catch (e) { /* حالة افتراضية */ }
  return designBooksState;
}

function saveDesignBooksState() {
  try { localStorage.setItem(DESIGN_BOOKS_STATE_KEY, JSON.stringify(designBooksState)); } catch (e) {}
}

function designScopeBasisBooks() {
  loadDesignKindState();
  const kinds = designKindsList();
  if (!designKindState.auto && designKindState.selected.length) {
    return [...new Set(kinds.filter(k => designKindState.selected.includes(k.id)).flatMap(k => k.books || []))];
  }
  return designBooksUnion();
}

function effectiveDesignBooks(baseBooks) {
  loadDesignBooksState();
  const removed = new Set(designBooksState.removed);
  const seen = new Set();
  const result = [];
  [...(baseBooks || []), ...designBooksState.added].forEach(book => {
    if (!removed.has(book) && !seen.has(book)) { seen.add(book); result.push(book); }
  });
  return result;
}

function isDesignBooksCustomized() {
  loadDesignBooksState();
  return designBooksState.added.length > 0 || designBooksState.removed.length > 0;
}

function setDesignBookSelected(book, selected) {
  loadDesignBooksState();
  if (selected) {
    designBooksState.removed = designBooksState.removed.filter(b => b !== book);
    if (!designScopeBasisBooks().includes(book) && !designBooksState.added.includes(book)) {
      designBooksState.added.push(book);
    }
  } else {
    designBooksState.added = designBooksState.added.filter(b => b !== book);
    if (!designBooksState.removed.includes(book)) designBooksState.removed.push(book);
  }
  saveDesignBooksState();
  renderDesignBooksChips();
  renderDesignBooksList();
  document.querySelectorAll('#designBooksLibrary input[data-book]').forEach(box => {
    if (box.getAttribute('data-book') === book) box.checked = selected;
  });
  updateDesignBooksButton();
}

function setAllDesignBooks(selected) {
  loadDesignBooksState();
  const all = designBooksUnion();
  if (selected) {
    const basis = new Set(designScopeBasisBooks());
    designBooksState.removed = designBooksState.removed.filter(b => !all.includes(b));
    designBooksState.added = [...new Set([...designBooksState.added, ...all.filter(b => !basis.has(b))])];
  } else {
    designBooksState.added = [];
    designBooksState.removed = [...all];
  }
  saveDesignBooksState();
  renderDesignBooksChips();
  renderDesignBooksList();
  const effective = effectiveDesignBooks(designScopeBasisBooks());
  document.querySelectorAll('#designBooksLibrary input[data-book]').forEach(box => {
    box.checked = effective.includes(box.getAttribute('data-book'));
  });
  updateDesignBooksButton();
  if (typeof showToast === 'function') showToast(selected ? `حُدّدت كل كتب القائمة المعتمدة (${all.length} كتابًا)` : 'أُلغي تحديد كل الكتب');
}

function selectAllLibraryDesignBooks() {
  const box = document.getElementById('designBooksLibrary');
  if (!box) return;
  const titles = [...box.querySelectorAll('input[data-book]')].map(b => b.getAttribute('data-book')).filter(Boolean);
  if (!titles.length) return;
  loadDesignBooksState();
  const basis = new Set(designScopeBasisBooks());
  designBooksState.removed = designBooksState.removed.filter(b => !titles.includes(b));
  titles.forEach(t => { if (!basis.has(t) && !designBooksState.added.includes(t)) designBooksState.added.push(t); });
  saveDesignBooksState();
  renderDesignBooksChips();
  renderDesignBooksList();
  box.querySelectorAll('input[data-book]').forEach(b => { b.checked = true; });
  updateDesignBooksButton();
  if (typeof showToast === 'function') showToast(`أُضيفت كل نتائج الشاملة الظاهرة (${titles.length} كتابًا) إلى نطاق البحث`);
}

function renderDesignBooksChips() {
  const chips = document.getElementById('designBooksChips');
  const count = document.getElementById('designBooksSelectedCount');
  if (!chips) return;
  const effective = effectiveDesignBooks(designScopeBasisBooks());
  if (count) count.textContent = effective.length;
  chips.innerHTML = effective.length
    ? effective.map(b => `<span class="design-book-sel-chip">${escapeHtml(b)}<button type="button" data-remove-book="${escapeHtml(b)}" title="حذف من نطاق البحث" aria-label="حذف ${escapeHtml(b)}">×</button></span>`).join('')
    : '<span class="design-books-chips-empty">لا كتب محددة — حدّد كتابًا من القائمة بالأسفل</span>';
}

function renderDesignBooksList() {
  const list = document.getElementById('designBooksList');
  if (!list) return;
  const query = normalizeDesignText(document.getElementById('designBooksSearch')?.value || '');
  const words = query.split(/\s+/).filter(Boolean);
  const effective = effectiveDesignBooks(designScopeBasisBooks());
  const html = designKindsList().map(kind => {
    const books = (kind.books || []).filter(b => !words.length || words.every(w => normalizeDesignText(b).includes(w)));
    if (!books.length) return '';
    return `<div class="design-books-kind-head">${kind.icon} ${kind.label}</div>` + books.map(b =>
      `<label class="design-kind-item"><input type="checkbox" data-book="${escapeHtml(b)}" ${effective.includes(b) ? 'checked' : ''}><span>${escapeHtml(b)}</span></label>`
    ).join('');
  }).join('');
  list.innerHTML = html || '<div class="design-books-chips-empty">لا نتائج مطابقة في القائمة المعتمدة</div>';
}

let designLibrarySearchTimer = null;
let designLibrarySearchToken = 0;

function renderDesignBooksLibrary() {
  const box = document.getElementById('designBooksLibrary');
  if (!box) return;
  const query = (document.getElementById('designBooksSearch')?.value || '').trim();
  if (query.length < 2) { box.innerHTML = ''; return; }
  box.innerHTML = '<div class="design-books-kind-head">📚 من مكتبة الشاملة</div><div class="design-books-chips-empty">جارٍ البحث في المكتبة...</div>';
  if (designLibrarySearchTimer) clearTimeout(designLibrarySearchTimer);
  designLibrarySearchTimer = setTimeout(async () => {
    const token = ++designLibrarySearchToken;
    try {
      const resp = await fetch(`/api/books/search?q=${encodeURIComponent(query)}&limit=30`);
      const data = await resp.json().catch(() => ({}));
      if (token !== designLibrarySearchToken) return;
      const books = Array.isArray(data.books) ? data.books : [];
      if (!books.length) {
        box.innerHTML = '<div class="design-books-kind-head">📚 من مكتبة الشاملة</div><div class="design-books-chips-empty">لا نتائج في مكتبة الشاملة لهذا البحث — جرّب كلمات أقل أو عنوانًا أدق</div>';
        return;
      }
      const effective = effectiveDesignBooks(designScopeBasisBooks());
      box.innerHTML = '<div class="design-books-kind-head">📚 من مكتبة الشاملة — حدّد كتابًا لإضافته إلى نطاق البحث <button type="button" class="design-mini-btn" data-lib-select-all>☑️ تحديد الكل</button></div>' + books.map(b => {
        const meta = [b.author, (b.death && b.death !== '—') ? `ت ${b.death}` : '', b.category_name].filter(Boolean).join(' — ');
        return `<label class="design-kind-item"><input type="checkbox" data-book="${escapeHtml(b.title)}" ${effective.includes(b.title) ? 'checked' : ''}><span>${escapeHtml(b.title)}${meta ? ` <small style="color:var(--text-muted)">${escapeHtml(meta)}</small>` : ''}</span></label>`;
      }).join('');
    } catch (e) {
      if (token !== designLibrarySearchToken) return;
      box.innerHTML = '<div class="design-books-kind-head">📚 من مكتبة الشاملة</div><div class="design-books-chips-empty">تعذر البحث في المكتبة الآن</div>';
    }
  }, 280);
}

function updateDesignBooksButton() {
  const btn = document.getElementById('designBooksBtn');
  if (!btn) return;
  const count = effectiveDesignBooks(designScopeBasisBooks()).length;
  btn.textContent = `📚 تصفح الكتب (${count} محددًا${isDesignBooksCustomized() ? ' • معدّلة يدويًا ✋' : ''})`;
}

function initDesignBooksPicker() {
  loadDesignBooksState();
  const btn = document.getElementById('designBooksBtn');
  const panel = document.getElementById('designBooksPanel');
  if (!btn || !panel) return;
  renderDesignBooksChips();
  renderDesignBooksList();
  updateDesignBooksButton();
  if (btn.dataset.wired) return;
  btn.dataset.wired = '1';
  btn.addEventListener('click', (event) => {
    event.stopPropagation();
    panel.hidden = !panel.hidden;
    if (!panel.hidden) { renderDesignBooksChips(); renderDesignBooksList(); updateDesignBooksButton(); }
  });
  panel.addEventListener('click', (event) => event.stopPropagation());
  document.addEventListener('click', () => { panel.hidden = true; });
  const chips = document.getElementById('designBooksChips');
  if (chips) chips.addEventListener('click', (event) => {
    const removeBtn = event.target.closest('[data-remove-book]');
    if (removeBtn) setDesignBookSelected(removeBtn.getAttribute('data-remove-book'), false);
  });
  const list = document.getElementById('designBooksList');
  if (list) list.addEventListener('change', (event) => {
    const box = event.target.closest('input[data-book]');
    if (box) setDesignBookSelected(box.getAttribute('data-book'), box.checked);
  });
  const library = document.getElementById('designBooksLibrary');
  if (library) library.addEventListener('change', (event) => {
    const box = event.target.closest('input[data-book]');
    if (box) setDesignBookSelected(box.getAttribute('data-book'), box.checked);
  });
  if (library) library.addEventListener('click', (event) => {
    if (event.target.closest('[data-lib-select-all]')) selectAllLibraryDesignBooks();
  });
  const search = document.getElementById('designBooksSearch');
  if (search) search.addEventListener('input', () => { renderDesignBooksList(); renderDesignBooksLibrary(); });
  const reset = document.getElementById('designBooksReset');
  if (reset) reset.addEventListener('click', () => {
    designBooksState = { added: [], removed: [] };
    saveDesignBooksState();
    renderDesignBooksChips();
    renderDesignBooksList();
    updateDesignBooksButton();
    if (typeof showToast === 'function') showToast('أُعيد تعيين تحديد الكتب إلى نطاق الفنون');
  });
  const selectAll = document.getElementById('designBooksSelectAll');
  if (selectAll) selectAll.addEventListener('click', () => setAllDesignBooks(true));
  const selectNone = document.getElementById('designBooksSelectNone');
  if (selectNone) selectNone.addEventListener('click', () => setAllDesignBooks(false));
}

function designKindsList() {
  try { return SELECTION_RESEARCH_KINDS || []; } catch (e) { return []; }
}

function updateDesignKindButton() {
  const btn = document.getElementById('designKindBtn');
  if (typeof updateDesignBooksButton === 'function') updateDesignBooksButton();
  if (!btn) return;
  const kinds = designKindsList();
  if (designKindState.auto || !designKindState.selected.length) {
    btn.textContent = designKindState.auto ? '🔍 نطاق البحث: تلقائي' : '🎯 نطاق البحث: يدوي (كل الفنون)';
    return;
  }
  const chosen = kinds.filter(k => designKindState.selected.includes(k.id));
  const bookCount = new Set(chosen.flatMap(k => k.books || [])).size;
  btn.textContent = `🎯 نطاق البحث: ${chosen.map(k => k.label).join(' + ')} (${bookCount} كتابًا)`;
}

function initDesignKindPicker() {
  loadDesignKindState();
  const grid = document.getElementById('designKindGrid');
  const autoBox = document.getElementById('designKindAuto');
  const btn = document.getElementById('designKindBtn');
  const panel = document.getElementById('designKindPanel');
  if (!grid || !btn || !panel) return;
  if (autoBox) autoBox.checked = !!designKindState.auto;
  grid.innerHTML = designKindsList().map(kind =>
    `<label class="design-kind-item"><input type="checkbox" value="${kind.id}" ${designKindState.selected.includes(kind.id) ? 'checked' : ''} ${designKindState.auto ? 'disabled' : ''}><span>${kind.icon} ${kind.label} (${(kind.books || []).length})</span></label>`
  ).join('');
  updateDesignKindButton();
  if (btn.dataset.wired) return;
  btn.dataset.wired = '1';
  btn.addEventListener('click', (event) => {
    event.stopPropagation();
    panel.hidden = !panel.hidden;
  });
  panel.addEventListener('click', (event) => event.stopPropagation());
  document.addEventListener('click', () => { panel.hidden = true; });
  if (autoBox) autoBox.addEventListener('change', () => {
    designKindState.auto = autoBox.checked;
    saveDesignKindState();
    grid.querySelectorAll('input[type="checkbox"]').forEach(box => { box.disabled = designKindState.auto; });
    updateDesignKindButton();
  });
  grid.addEventListener('change', () => {
    designKindState.selected = [...grid.querySelectorAll('input[type="checkbox"]:checked')].map(box => box.value);
    saveDesignKindState();
    updateDesignKindButton();
  });
}

function resolveDesignScope(idea) {
  loadDesignKindState();
  const kinds = designKindsList();
  if (!designKindState.auto) {
    const chosen = designKindState.selected.length
      ? kinds.filter(kind => designKindState.selected.includes(kind.id))
      : kinds;
    if (chosen.length) {
      return {
        kinds: chosen,
        label: (designKindState.selected.length
          ? chosen.map(kind => `${kind.icon} ${kind.label}`).join(' + ')
          : 'كل الفنون') + ' (يدوي)',
        books: effectiveDesignBooks([...new Set(chosen.flatMap(kind => kind.books || []))]),
        angles: chosen.map(kind => kind.angle).join('؛ ')
      };
    }
  }
  const classified = classifyDesignKinds(idea);
  classified.books = effectiveDesignBooks(classified.books);
  return classified;
}

const DESIGN_IMAGE_MODE_KEY = 'almujtahed_designs_imagemode_v1';
function designImageMode() {
  const sel = document.getElementById('designImageMode');
  if (sel && ['with', 'without', 'none'].includes(sel.value)) return sel.value;
  try { const saved = localStorage.getItem(DESIGN_IMAGE_MODE_KEY); return ['without', 'none'].includes(saved) ? saved : 'with'; } catch (e) { return 'with'; }
}

/* نموذج رسم الصور من «النماذج الافتراضية» في إعدادات المنظومة وحدها */
function designImageModelChoice() {
  return (typeof defaultModel === 'function' ? defaultModel('image') : 'gpt54');
}

/* 🎨 ألوان التصاميم: ألوان صورة (افتراضية/مخصصة بثلاثة ألوان ونسب سيادة) وألوان خطوط،
   محفوظة حتى يغيّرها المستخدم وتُمرَّر صراحة إلى توجيه صانع الصور */
const DESIGN_COLORS_KEY = 'almujtahed_designs_colors_v1';
const DESIGN_COLORS_DEFAULT = {
  mode: 'default',
  img: [
    { hex: '#16324a', pct: 60 },
    { hex: '#2e7d74', pct: 25 },
    { hex: '#e2725b', pct: 15 }
  ],
  fonts: { title: '#f7f2e7', sub: '#e2725b', body: '#f7f2e7' }
};
let designColorsState = JSON.parse(JSON.stringify(DESIGN_COLORS_DEFAULT));

function designHex(value, fallback) {
  return /^#[0-9a-fA-F]{6}$/.test(String(value || '')) ? String(value).toLowerCase() : fallback;
}

function loadDesignColors() {
  try {
    const raw = localStorage.getItem(DESIGN_COLORS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      const d = DESIGN_COLORS_DEFAULT;
      designColorsState = {
        mode: parsed.mode === 'custom' ? 'custom' : 'default',
        img: [0, 1, 2].map(i => ({
          hex: designHex(parsed.img && parsed.img[i] && parsed.img[i].hex, d.img[i].hex),
          pct: Math.min(100, Math.max(0, parseInt(parsed.img && parsed.img[i] && parsed.img[i].pct, 10) || 0))
        })),
        fonts: {
          title: designHex(parsed.fonts && parsed.fonts.title, d.fonts.title),
          sub: designHex(parsed.fonts && parsed.fonts.sub, d.fonts.sub),
          body: designHex(parsed.fonts && parsed.fonts.body, d.fonts.body)
        }
      };
    }
  } catch (e) { /* حالة افتراضية */ }
  return designColorsState;
}

function saveDesignColors() {
  try { localStorage.setItem(DESIGN_COLORS_KEY, JSON.stringify(designColorsState)); } catch (e) {}
}

/* لوحة الألوان الإنجليزية الموجهة لصانع الصور: الافتراضية هي هوية المغني الثابتة */
function designPaletteEn() {
  loadDesignColors();
  if (designColorsState.mode !== 'custom') {
    return 'Modern editorial cartography combined with Andalusian manuscript warmth. Strictly use: deep ocean navy, muted teal, slate gray, ivory sand, and vibrant coral-orange accents. Absolutely avoid standard black-and-gold or dark vintage fantasy themes.';
  }
  const [a, b, c] = designColorsState.img;
  return 'Modern editorial cartography combined with Andalusian manuscript warmth. Strictly use this user-defined color palette and honor its proportions across the whole design (backgrounds, shapes, ornaments and highlights): dominant color '
    + `${a.hex} covering about ${a.pct}% of the design, secondary color ${b.hex} covering about ${b.pct}%, accent color ${c.hex} covering about ${c.pct}%. `
    + 'Absolutely avoid standard black-and-gold or dark vintage fantasy themes.';
}

function updateDesignColorsButton() {
  const btn = document.getElementById('designColorsBtn');
  if (!btn) return;
  btn.textContent = designColorsState.mode === 'custom' ? '🎨 الألوان: مخصصة' : '🎨 الألوان: افتراضية';
}

function initDesignColorsPicker() {
  loadDesignColors();
  const btn = document.getElementById('designColorsBtn');
  const panel = document.getElementById('designColorsPanel');
  if (!btn || !panel) return;
  const rows = document.getElementById('designImgColorRows');
  const syncFromState = () => {
    panel.querySelectorAll('input[name="designImgColorMode"]').forEach(r => { r.checked = r.value === designColorsState.mode; });
    designColorsState.img.forEach((c, i) => {
      const sw = document.getElementById('designImgColor' + (i + 1));
      const rg = document.getElementById('designImgPct' + (i + 1));
      const val = document.getElementById('designImgPctVal' + (i + 1));
      if (sw) sw.value = c.hex;
      if (rg) rg.value = c.pct;
      if (val) val.textContent = c.pct + '%';
    });
    const ft = document.getElementById('designFontTitle');
    const fs = document.getElementById('designFontSub');
    const fb = document.getElementById('designFontBody');
    if (ft) ft.value = designColorsState.fonts.title;
    if (fs) fs.value = designColorsState.fonts.sub;
    if (fb) fb.value = designColorsState.fonts.body;
    if (rows) rows.classList.toggle('is-disabled', designColorsState.mode !== 'custom');
    updateDesignColorsButton();
  };
  syncFromState();
  if (btn.dataset.wired) return;
  btn.dataset.wired = '1';
  btn.addEventListener('click', (event) => {
    event.stopPropagation();
    panel.hidden = !panel.hidden;
  });
  panel.addEventListener('click', (event) => event.stopPropagation());
  document.addEventListener('click', () => { panel.hidden = true; });
  panel.querySelectorAll('input[name="designImgColorMode"]').forEach(r => {
    r.addEventListener('change', () => {
      designColorsState.mode = r.value === 'custom' ? 'custom' : 'default';
      saveDesignColors();
      syncFromState();
    });
  });
  designColorsState.img.forEach((c, i) => {
    const sw = document.getElementById('designImgColor' + (i + 1));
    const rg = document.getElementById('designImgPct' + (i + 1));
    if (sw) sw.addEventListener('input', () => {
      designColorsState.img[i].hex = sw.value;
      saveDesignColors();
    });
    if (rg) rg.addEventListener('input', () => {
      designColorsState.img[i].pct = parseInt(rg.value, 10) || 0;
      const val = document.getElementById('designImgPctVal' + (i + 1));
      if (val) val.textContent = designColorsState.img[i].pct + '%';
      saveDesignColors();
    });
  });
  [['designFontTitle', 'title'], ['designFontSub', 'sub'], ['designFontBody', 'body']].forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('input', () => {
      designColorsState.fonts[key] = el.value;
      saveDesignColors();
    });
  });
}

let designTransferLocked = false;
function setDesignTransferLock(locked) {
  designTransferLocked = !!locked;
  const input = document.getElementById('designIdeaInput');
  if (input) {
    input.readOnly = designTransferLocked;
    input.classList.toggle('design-idea-locked', designTransferLocked);
  }
  ['designKindBtn', 'designBooksBtn', 'designColorsBtn'].forEach(id => {
    const btn = document.getElementById(id);
    if (btn) btn.disabled = designTransferLocked;
  });
  if (designTransferLocked) {
    const kindPanel = document.getElementById('designKindPanel');
    if (kindPanel) kindPanel.hidden = true;
    const booksPanel = document.getElementById('designBooksPanel');
    if (booksPanel) booksPanel.hidden = true;
    const colorsPanel = document.getElementById('designColorsPanel');
    if (colorsPanel) colorsPanel.hidden = true;
  }
  const note = document.getElementById('designTransferLockNote');
  if (note) note.hidden = !designTransferLocked;
}

function buildDirectDesignPrompt(text, imageMode) {
  const modeRule = imageMode === 'none'
    ? 'Text-only Arabic typographic poster — absolutely no images, no illustrations, no photographs, no drawings, no icons, no scenery, no buildings, no maps, no people, no animals, no pictorial elements of any kind; only elegant Arabic calligraphy and typography, flat geometric ornament and solid color backgrounds.'
    : imageMode === 'without'
      ? 'Absolutely no people, no human figures, no animals, no birds, no living beings of any kind, and no silhouettes of living creatures — only maps, architecture, inanimate objects, geometric ornament and Arabic calligraphy.'
      : 'Any people shown strictly and entirely from the back, no faces, no side profiles, in dignified historical clothing.';
  loadDesignColors();
  const fonts = designColorsState.fonts;
  return [
    'Create a beautiful, highly detailed Arabic heritage infographic poster (editorial design, print quality).',
    `The poster must display the following Arabic text prominently and render it exactly as written, character for character, with perfect legibility and no distorted characters:\n"""\n${text}\n"""`,
    `Typography: the first line as the main title in bold Almarai (Google Fonts) in the exact color ${fonts.title}; subheadings in bold Almarai in the exact color ${fonts.sub}; the remaining text and the source line in elegant Amiri (Google Fonts) in the exact color ${fonts.body}, crisp and perfectly readable.`,
    'Visual identity: ' + designPaletteEn(),
    modeRule,
    'No logos, no watermarks, and no English text inside the image.'
  ].join('\n');
}

async function runDirectDesignGeneration(idea, aspect, imageMode, imageModel) {
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}
  const apiKey = savedKeys.openrouter || '';
  const prompt = buildDirectDesignPrompt(idea, imageMode);
  startDesignTimer('نص منقول من محادثة — يُرسل مباشرة إلى نموذج الصورة دون صياغة توجيه وسيطة...');
  const imgResp = await fetch('/api/designs/image', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt, aspect, api_key: apiKey, image_model: imageModel || 'gpt' })
  });
  const imgData = await imgResp.json().catch(() => ({}));
  if (!imgResp.ok) throw new Error(imgData.detail || 'تعذر توليد الصورة');
  designMessages.push({
    role: 'assistant',
    prompt,
    image_url: imgData.image_url || '',
    file_name: imgData.file_name || '',
    title: imgData.title || '',
    branded: !!imgData.branded,
    aspect,
    image_mode: ['without', 'none'].includes(imageMode) ? imageMode : 'with',
    image_model: imgData.model || '',
    discipline: '📌 منقول من المحادثة — إرسال مباشر',
    cost_usd: (typeof imgData.cost_usd === 'number') ? imgData.cost_usd : null,
    duration_s: (typeof imgData.duration_s === 'number') ? imgData.duration_s : null,
    collapsed: false,
    books: []
  });
  saveDesignMessages();
  stopDesignTimer();
  renderDesignMessages();
  loadDesignBalance();
}

function designSystemPrompt(imageMode, booksList) {
  const noLiving = imageMode === 'without';
  const textOnly = imageMode === 'none';
  loadDesignColors();
  const fonts = designColorsState.fonts;
  const customPalette = designColorsState.mode === 'custom';
  const [pc1, pc2, pc3] = designColorsState.img;
  const bookNames = (Array.isArray(booksList) ? booksList : []).filter(Boolean);
  return [
    'أنت مهندس توجيهات صور (Prompt Engineer) لتبويب «تصاميم» في تطبيق المغني للبحث التراثي.',
    'مهمتك الوحيدة: تحويل فكرة المستخدم إلى توجيه توليد صورة واحد (Image Prompt) بالإنجليزية فقط، جاهز للإرسال مباشرة إلى نموذج توليد صور، مستندًا إلى الشواهد المرفقة من كتب التراث المعتمدة — لا تخترع وقائع أو أماكن أو تواريخ لا تدعمها الشواهد.',
    `قيد صارم لا يُتجاوز مطلقًا: لا تستعمل إلا الشواهد المرفقة المستخرجة من الكتب المحددة التالية حصرًا${bookNames.length ? ': ' + bookNames.join('؛ ') : ''}. ممنوع منعًا باتًا أي معلومة أو اسم علم أو مكان أو تاريخ من خارج هذه الشواهد أو من ذاكرتك ومعارفك العامة، وممنوع نسبة قول أو واقعة إلى كتاب غير وارد في هذه القائمة، فإن لم تسعفك الشواهد في تفصيل ما فاحذفه من التوجيه ولا تستكمله من عندك.`,
    'أخرج التوجيه وحده في فقرة واحدة متصلة، بلا مقدمة ولا شرح ولا عناوين ولا علامات تنقيط عربية، ثم فقرة المصادر كما في نهاية هذه التعليمات.',
    'يجب أن يتضمن التوجيه حتمًا هذه العناصر:',
    textOnly
      ? '1) نوع العمل: ملصق طباعي نصي فاخر (Arabic typographic poster) يعتمد كليًا على الخط العربي وتوزيع النصوص والعناوين والزخارف الهندسية المسطحة — لا مشاهد ولا خرائط مرسومة ولا أي عناصر تصويرية، بل تكوين نصي أنيق بخلفية موحّدة اللون أو زخرفة هندسية خفيفة.'
      : '1) نوع العمل: highly detailed historical infographic / documentary illustration مناسب لموضوع الفكرة (خريطة رحلة، خط زمني، مشهد تاريخي موثق...) بحسب ما تدعمه الشواهد.',
    `2) خطوط الصورة العربية: العنوان الرئيسي والعناوين الفرعية داخل الصورة بخط المراعي (Almarai — Google Fonts) بالوزن العريض، وبقية النصوص العربية (الشروح والتسميات والقوائم والتعليقات) بخط الأميري (Amiri — Google Fonts) الأنيق. اختر عنوانًا عربيًا دقيقًا للفكرة واكتبه في التوجيه بحروف عربية حرفيًا بين علامتي تنصيص، مثل: The main title reads clearly in Arabic: "رحلة الإمام البخاري لطلب الحديث", set in bold Almarai (Google Fonts) in the exact color ${fonts.title}; subheadings in bold Almarai in the exact color ${fonts.sub}; all other Arabic text, labels and captions in Amiri (Google Fonts) in the exact color ${fonts.body} — crisp, perfectly legible, with no distorted characters.`,
    customPalette
      ? `3) لوحة ألوان مخصصة فرضها المستخدم ويلزم الالتزام بها حرفيًا في التوجيه الإنجليزي برموزها ونسبها: اللون السائد ${pc1.hex} بنسبة ${pc1.pct}٪ تقريبًا من مساحة التصميم (خلفيات وأشكال وزخارف)، واللون الثاني ${pc2.hex} بنسبة ${pc2.pct}٪، ولون التمييز ${pc3.hex} بنسبة ${pc3.pct}٪ — مع تجنب الأسود والذهبي القياسي وسمات الفانتازيا الداكنة.`
      : '3) هوية المغني البصرية الثابتة: Modern editorial cartography combined with Andalusian manuscript warmth. Strictly use: deep ocean navy, muted teal, slate gray, ivory sand, and vibrant coral-orange accents. Absolutely avoid standard black-and-gold or dark vintage fantasy themes.',
    textOnly
      ? '4) بلا صور مطلقًا: ممنوع أي عنصر تصويري مهما كان — لا رسوم ولا صور فوتوغرافية ولا أيقونات ولا مشاهد طبيعية ولا مبانٍ ولا خرائط مرسومة ولا أشخاص ولا حيوانات ولا أي كائنات أو أشياء مصوَّرة. التصميم نصي خالص: خط عربي وعناوين ونصوص موزعة ببراعة مع زخارف هندسية مسطحة وخلفية لونية، ويجب أن يتضمن التوجيه الإنجليزي حرفيًا عبارة بهذا المعنى: Text-only Arabic typographic poster — absolutely no images, no illustrations, no photographs, no drawings, no icons, no scenery, no buildings, no maps, no people, no animals, no pictorial elements of any kind; only elegant Arabic calligraphy and typography, flat geometric ornament and solid color backgrounds.'
      : noLiving
      ? '4) ممنوع منعًا باتًا ظهور أي كائن حي في التصميم: لا أشخاص ولا بشر ولا حيوانات ولا طيور ولا أي كائنات حية إطلاقًا — لا من الأمام ولا من الخلف ولا حتى ظلال أو صور ظلية (silhouettes) لكائنات حية. اعتمد فقط على الخرائط والعمارة والعناصر الجامدة والزخارف الهندسية والخط العربي، ويجب أن يتضمن التوجيه الإنجليزي حرفيًا عبارة بهذا المعنى: Absolutely no people, no human figures, no animals, no birds, no living beings of any kind, and no silhouettes of living creatures — only maps, architecture, inanimate objects, geometric ornament and Arabic calligraphy.'
      : '4) الأشخاص إن ظهروا: من الخلف تمامًا (strictly and entirely from the back)، بلا وجوه ولا ملامح جانبية، بملابس تاريخية موقرة.',
    '5) تفاصيل موثقة من الشواهد: أسماء الأماكن والأعلام والمسارات كما وردت، بمؤشرات جغرافية نظيفة وخطوط مسار مرجانية مضيئة عند الحاجة.',
    '6) بلا أي شعارات أو علامات مائية داخل الصورة (الشعار يضيفه التطبيق لاحقًا)، وبلا نصوص إنجليزية داخل الصورة سوى أسماء الأماكن على الخريطة عند الحاجة.',
    `7) إلزام نموذج الرسم بذكر المصادر على التصميم نفسه: يجب أن يتضمن توجيهك الإنجليزي حرفيًا مطالبةَ نموذجِ الرسم بإظهار سطر مصادر في أسفل التصميم يبدأ بكلمة «المصادر:» متبوعة بأسماء الكتب التي أخذتَ منها معلومات التوجيه فعلًا — بأسمائها العربية كما وردت في الشواهد — بخط الأميري ولون النصوص، مثل أن تكتب في التوجيه: The poster must display at its bottom a clearly legible sources line in Arabic beginning with "المصادر:" followed by the exact Arabic titles of the books actually used.`,
    'صيغة الإخراج الإلزامية: فقرة التوجيه الإنجليزية أولًا وحدها، ثم سطر فارغ، ثم سطر مستقل: «المصادر التي اعتمدتها:» ثم عدّد تحته بنقاط تبدأ بشرطة (-) كلَّ كتاب أخذتَ منه معلومة في التوجيه فعلًا، بصيغة: - «اسم الكتاب» — اسم المؤلف. لا تذكر في هذا التعداد كتابًا لم تستعمله ولو كان ضمن الكتب المحددة، ولا تكتب شيئًا بعد هذا القسم.'
  ].join('\n');
}

/* فصل فقرة توجيه الصورة عن قسم «المصادر التي اعتمدتها» المنقّط في رد نموذج الصياغة */
function splitDesignPromptSources(raw) {
  const text = String(raw || '');
  const m = text.match(/\n\s*(?:📚\s*)?المصادر(?:\s+التي\s+اعتمدتها)?\s*[:：]?\s*\n/);
  if (!m) return { promptText: text.trim(), sources: [] };
  const head = text.slice(0, m.index).trim();
  const tail = text.slice(m.index + m[0].length);
  const sources = tail.split('\n')
    .map(s => s.trim())
    .filter(s => /^[-–•*·]/.test(s))
    .map(s => s.replace(/^[-–•*·]\s*/, '').trim())
    .filter(Boolean);
  return { promptText: head, sources };
}

function loadDesignMessages() {
  try {
    const raw = localStorage.getItem(DESIGNS_STORE_KEY);
    designMessages = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(designMessages)) designMessages = [];
  } catch (e) { designMessages = []; }
}

function saveDesignMessages() {
  try { localStorage.setItem(DESIGNS_STORE_KEY, JSON.stringify(designMessages.slice(-30))); } catch (e) {}
}

function designAspectLabel(aspect) {
  return aspect === '9:16' ? '📱 طولي 9:16' : '🖥️ عرضي 16:9';
}

const DESIGN_SAR_RATE = 3.75;
function fmtUsd(value) {
  if (value == null || isNaN(value)) return '—';
  return '$' + Number(value).toFixed(Number(value) < 1 ? 4 : 2);
}
function fmtSar(value) {
  if (value == null || isNaN(value)) return '—';
  return (Number(value) * DESIGN_SAR_RATE).toFixed(2) + ' ر.س';
}
function fmtDesignDuration(seconds) {
  if (seconds == null || isNaN(seconds)) return '—';
  const total = Math.max(0, Math.round(seconds));
  return Math.floor(total / 60) + ':' + String(total % 60).padStart(2, '0');
}

let designTimerId = null;
let designTimerStart = 0;
function startDesignTimer(label) {
  designTimerStart = Date.now();
  setDesignStatus(label);
  stopDesignTimerOnly();
  designTimerId = setInterval(() => {
    const el = document.getElementById('designTimerTick');
    if (el) el.textContent = fmtDesignDuration((Date.now() - designTimerStart) / 1000);
  }, 250);
}
function stopDesignTimerOnly() {
  if (designTimerId) { clearInterval(designTimerId); designTimerId = null; }
}
function stopDesignTimer() {
  stopDesignTimerOnly();
  setDesignStatus('');
}

function renderDesignMessages() {
  const box = document.getElementById('designMessages');
  if (!box) return;
  if (!designMessages.length) {
    box.innerHTML = '';
    return;
  }
  box.innerHTML = designMessages.map((msg, idx) => {
    if (msg.role === 'user') {
      return `<div class="design-msg design-msg-user"><div class="design-bubble">${escapeHtml(msg.text || '')}</div></div>`;
    }
    const books = (msg.books || []).slice(0, 8).map(b => `<span class="design-book-chip">${escapeHtml(b)}</span>`).join('');
    const costChip = msg.cost_usd != null
      ? `<span class="design-chip">💲 التكلفة: ${fmtUsd(msg.cost_usd)} (${fmtSar(msg.cost_usd)})</span>` : '';
    const durChip = msg.duration_s != null
      ? `<span class="design-chip">⏱️ مدة التوليد: ${fmtDesignDuration(msg.duration_s)}</span>` : '';
    const publishChip = msg.publish?.status
      ? `<span class="design-chip">${msg.publish.status === 'scheduled' ? '🗓️' : '📤'} ${escapeHtml(msg.publish.label || msg.publish.status)}</span>` : '';
    const modelChip = msg.image_model
      ? `<span class="design-chip">${String(msg.image_model).includes('muse') ? '✨ Meta Muse Image' : String(msg.image_model).includes('gemini') ? '🌟 Gemini 3 Pro Image' : String(msg.image_model).includes('gpt-5.4') ? '🚀 GPT-5.4 Image 2' : '🖼️ GPT Image'}</span>` : '';
    return `<div class="design-msg design-msg-assistant"><div class="design-card">
      <div class="design-card-head">
        <div class="design-card-info">
          ${msg.title ? `<span class="design-title">🖼️ ${escapeHtml(msg.title)}</span>` : ''}
          <span class="design-chip">${designAspectLabel(msg.aspect || '16:9')}</span>
          <span class="design-chip">${msg.image_mode === 'none' ? '📝 بلا صور مطلقًا' : msg.image_mode === 'without' ? '🚫 بلا أي كائن حي' : '🖼️ بصور'}</span>
          ${modelChip}
          ${msg.discipline ? `<span class="design-chip">🔍 ${escapeHtml(msg.discipline)}</span>` : ''}
          ${msg.branded ? '<span class="design-chip">🟢 مختوم بشعار المغني</span>' : '<span class="design-chip">الشعار غير مطبوع (راجع التثبيت)</span>'}
          ${costChip}${durChip}
          ${msg.file_name ? `<span class="design-chip">📄 ${escapeHtml(msg.file_name)}</span>` : ''}
          ${publishChip}
        </div>
        <div class="design-card-actions">
          ${msg.image_url ? `<button type="button" class="design-mini-btn" data-design-action="fold" data-idx="${idx}">${msg.collapsed ? '👁️ عرض الصورة' : '🙈 طي الصورة'}</button>` : ''}
          ${msg.image_url ? `<button type="button" class="design-mini-btn" data-design-action="zoom" data-idx="${idx}">🔍 تكبير</button>` : ''}
          ${msg.image_url ? `<button type="button" class="design-mini-btn" data-design-action="share" data-idx="${idx}">🔗 مشاركة</button>` : ''}
          ${msg.image_url ? `<button type="button" class="design-mini-btn" data-design-action="animate" data-idx="${idx}">🎬 تحريك</button>` : ''}
          ${msg.video_url ? `<button type="button" class="design-mini-btn" data-design-action="publish-video" data-idx="${idx}">📤 نشر الفيديو</button>` : ''}
          ${msg.image_url ? `<button type="button" class="design-mini-btn" data-design-action="publish" data-idx="${idx}">📤 نشر</button>` : ''}
          ${msg.image_url ? `<a class="design-download" href="${escapeHtml(msg.image_url)}" download>⬇️ تنزيل</a>` : ''}
          <button type="button" class="design-mini-btn" data-design-action="archive" data-idx="${idx}">🗄️ أرشفة</button>
          ${msg.image_url ? `<button type="button" class="design-mini-btn design-danger" data-design-action="delete" data-idx="${idx}">🗑️ حذف نهائي</button>` : ''}
        </div>
      </div>
      ${msg.image_url && !msg.collapsed ? `<img class="design-image" src="${escapeHtml(msg.image_url)}" alt="تصميم المغني" loading="lazy" data-design-zoom="${idx}" title="انقر للتكبير">` : ''}
      ${msg.video_url ? `<video class="design-video" controls playsinline preload="metadata" src="${escapeHtml(msg.video_url)}"></video>` : ''}
      ${books ? `<div class="design-books">📚 من كتب: ${books}</div>` : ''}
      ${msg.sources && msg.sources.length ? `<div class="design-sources"><div class="design-sources-title">📚 المصادر التي اعتمدها نموذج الصياغة:</div><ul>${msg.sources.map(s => `<li>${escapeHtml(s)}</li>`).join('')}</ul></div>` : ''}
      ${msg.prompt ? `<details class="design-prompt"><summary>توجيه الصورة الذي أُرسل للنموذج</summary><p dir="ltr">${escapeHtml(msg.prompt)}</p></details>` : ''}
    </div></div>`;
  }).join('');
  box.scrollTop = box.scrollHeight;
}

function setDesignStatus(text) {
  const el = document.getElementById('designLiveStatus');
  if (!el) return;
  if (!text) { el.hidden = true; el.innerHTML = ''; return; }
  el.hidden = false;
  el.innerHTML = `<div class="design-status">⏳ ${escapeHtml(text)} <span class="design-timer" id="designTimerTick">0:00</span></div>`;
}

async function loadDesignBalance() {
  const el = document.getElementById('designBalance');
  if (!el) return;
  try {
    // نفس مصدر وصيغة رصيد تبويب المحادثات تمامًا: أرصدة حساب OpenRouter
    let apiKey = '';
    try { apiKey = readProviderKeys().openrouter || ''; } catch (e) {}
    const resp = await fetch(`/api/openrouter/credits?api_key=${encodeURIComponent(apiKey)}`);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || '');
    const remUsd = Number(data.remaining_credits_usd);
    const remSar = Number(data.remaining_credits_sar);
    if (isNaN(remUsd)) throw new Error('بيانات رصيد ناقصة');
    el.textContent = `💰 الرصيد الحالي: $${remUsd.toFixed(2)} | ${remSar.toFixed(2)} ﷼`;
    el.title = `إجمالي الرصيد المشحون: ${fmtUsd(Number(data.total_credits_usd))} • إجمالي المستخدم: ${fmtUsd(Number(data.total_usage_usd))} (${fmtSar(Number(data.total_usage_usd))})`;
  } catch (e) {
    el.textContent = '💰 الرصيد الحالي: تعذر الجلب';
  }
}

async function runDesignGeneration(idea, aspect, scope, imageMode, imageModel) {
  const books = scope.books.length ? scope.books : designBooksUnion();
  let savedKeys = {};
  try { savedKeys = readProviderKeys(); } catch (e) {}
  const apiKey = savedKeys.openrouter || '';

  startDesignTimer(`فُحص الطلب: ${scope.label} — يبحث Gemini 3.8 Flash في ${books.length} كتابًا ويصوغ توجيه الصورة...`);
  const chatResp = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model: DESIGN_TEXT_MODEL,
      provider: 'openrouter',
      api_key: apiKey,
      library_only: true,
      library_query: idea.slice(0, 800),
      selected_books: books,
      extraction_capacity: 10,
      witness_limit: 10,
      context_tokens: 64000,
      messages: [{ role: 'user', content: `فكرة التصميم: ${idea}\nصِغ توجيه الصورة الآن وفق تعليماتك.` }],
      system_prompt: designSystemPrompt(imageMode, books) + (scope.angles ? `\nزاوية تركيز هذا الطلب بحسب فنّه المصنَّف (${scope.label}): ${scope.angles} — ركّز تفاصيل التوجيه الموثقة على هذه الزاوية.` : ''),
      temperature: 0.3,
      providers: savedKeys,
      agent_group: null
    })
  });
  const chatData = await chatResp.json().catch(() => ({}));
  if (!chatResp.ok) throw new Error(chatData.detail || 'تعذرت صياغة التوجيه');
  const rawReply = String(chatData.reply || '').replace(/```[a-z]*|```/gi, '').trim();
  // فقرة التوجيه وحدها تذهب لنموذج الرسم، وقسم المصادر المنقّط يُحفظ ويُعرض على البطاقة
  const { promptText: prompt, sources: promptSources } = splitDesignPromptSources(rawReply);
  if (prompt.length < 40) throw new Error('جاء توجيه الصورة فارغًا أو قصيرًا — أعد المحاولة');

  const witnessBooks = [...new Set((chatData.witnesses || []).map(w => w.book_title || w.title || w.book || '').filter(Boolean))];

  setDesignStatus('يولّد نموذج الصورة التصميم الآن — قد يستغرق نحو دقيقة...');
  const imgResp = await fetch('/api/designs/image', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt, aspect, api_key: apiKey, image_model: imageModel || 'gpt' })
  });
  const imgData = await imgResp.json().catch(() => ({}));
  if (!imgResp.ok) throw new Error(imgData.detail || 'تعذر توليد الصورة');

  designMessages.push({
    role: 'assistant',
    prompt,
    image_url: imgData.image_url || '',
    file_name: imgData.file_name || '',
    title: imgData.title || '',
    branded: !!imgData.branded,
    aspect,
    image_mode: ['without', 'none'].includes(imageMode) ? imageMode : 'with',
    image_model: imgData.model || '',
    discipline: scope.label,
    cost_usd: (typeof imgData.cost_usd === 'number') ? imgData.cost_usd : null,
    duration_s: (typeof imgData.duration_s === 'number') ? imgData.duration_s : null,
    collapsed: false,
    sources: promptSources,
    books: witnessBooks
  });
  saveDesignMessages();
  stopDesignTimer();
  renderDesignMessages();
  loadDesignBalance();
}

async function submitDesignIdea(event) {
  if (event) event.preventDefault();
  if (designBusy) return;
  const input = document.getElementById('designIdeaInput');
  const idea = (input?.value || '').trim();
  if (idea.length < 3) { if (typeof showToast === 'function') showToast('اكتب فكرة التصميم أولًا'); return; }
  const aspect = document.querySelector('input[name="designAspect"]:checked')?.value || '16:9';
  const imageMode = designImageMode();
  const imageModel = designImageModelChoice();
  const locked = designTransferLocked;
  let scope = null;
  if (!locked) {
    scope = resolveDesignScope(idea);
    if (!scope.books.length) {
      if (typeof showToast === 'function') showToast('لا كتب في نطاق البحث — أضف كتابًا واحدًا على الأقل من «📚 تصفح الكتب»');
      return;
    }
  }
  const userMsg = { role: 'user', text: idea };
  designMessages.push(userMsg);
  saveDesignMessages();
  renderDesignMessages();
  if (!locked) input.value = '';
  designBusy = true;
  const btn = document.getElementById('designSendBtn');
  if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ التوليد...'; }
  try {
    if (locked) {
      await runDirectDesignGeneration(idea, aspect, imageMode, imageModel);
    } else {
      await runDesignGeneration(idea, aspect, scope, imageMode, imageModel);
    }
    // بعد إنشاء الصورة بنجاح يُحذف طلب المستخدم تلقائيًا — تبقى البطاقة وحدها
    const reqIdx = designMessages.indexOf(userMsg);
    if (reqIdx >= 0) {
      designMessages.splice(reqIdx, 1);
      saveDesignMessages();
      renderDesignMessages();
    }
    if (locked) {
      setDesignTransferLock(false);
      input.value = '';
    }
  } catch (err) {
    stopDesignTimer();
    if (typeof showToast === 'function') showToast(err.message || 'تعذر توليد التصميم');
    const statusEl = document.getElementById('designLiveStatus');
    if (statusEl) {
      statusEl.hidden = false;
      statusEl.innerHTML = `<div class="design-status design-status-error">⚠️ ${escapeHtml(err.message || 'تعذر توليد التصميم')}</div>`;
    }
  } finally {
    designBusy = false;
    if (btn) { btn.disabled = false; btn.textContent = '🎨 توليد التصميم'; }
  }
}

async function shareDesignImage(msg) {
  try {
    const resp = await fetch(msg.image_url);
    const blob = await resp.blob();
    const file = new File([blob], msg.file_name || 'تصميم-المغني.png', { type: blob.type || 'image/png' });
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], title: msg.title || 'تصميم المغني' });
      return;
    }
    if (navigator.clipboard && window.ClipboardItem) {
      await navigator.clipboard.write([new ClipboardItem({ [blob.type || 'image/png']: blob })]);
      if (typeof showToast === 'function') showToast('نُسخت الصورة — الصقها أين تريد مشاركتها');
      return;
    }
    throw new Error('المشاركة غير مدعومة في هذا المتصفح — استخدم زر التنزيل');
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    if (typeof showToast === 'function') showToast(err.message || 'تعذرت المشاركة');
  }
}

const AYRSHARE_PLATFORMS_UI = [
  ['instagram', '📸 إنستغرام'], ['twitter', '𝕏 إكس'], ['facebook', '📘 فيسبوك'],
  ['threads', '🧵 ثريدز'], ['telegram', '✈️ تيليغرام'], ['linkedin', '💼 لينكدإن'],
  ['tiktok', '🎵 تيك توك'], ['youtube', '▶️ يوتيوب'], ['pinterest', '📌 بينترست'],
  ['bluesky', '🦋 بلوسكاي'], ['reddit', '👽 ريديت'], ['snapchat', '👻 سناب شات'], ['gmb', '📍 نشاط جوجل']
];
const DESIGN_PUBLISH_PLATFORMS_KEY = 'almujtahed_designs_platforms_v1';
const DESIGN_PUBLISH_ACCOUNTS_KEY = 'almujtahed_designs_accounts_v1';
const DESIGN_PUBLISH_PROVIDER_KEY = 'almujtahed_designs_provider_v1';
let designPublishIdx = -1;
let designPublishTextJob = null;
let designPublishImageJob = null;

function designPublishProvider() {
  return document.querySelector('input[name="designPublishProvider"]:checked')?.value
    || localStorage.getItem(DESIGN_PUBLISH_PROVIDER_KEY) || 'zernio';
}

function platformLabelAr(platform) {
  const found = AYRSHARE_PLATFORMS_UI.find(([id]) => id === platform);
  return found ? found[1] : platform;
}

function designCaptionDraft(msg) {
  const tags = ['#المغني'];
  const disc = String(msg.discipline || '').replace(/\(يدوي\)|مسترجعة من المجلد/g, '').trim();
  disc.split('+').forEach(part => {
    const word = part.replace(/[^\u0600-\u06FF ]/g, '').trim().replace(/\s+/g, '');
    if (word.length > 1) tags.push('#' + word);
  });
  tags.push('#تراث', '#تاريخ_إسلامي');
  return `${msg.title || 'تصميم من المغني'}\n\n📚 تصميم موثّق من كتب التراث — عبر تطبيق «المغني»\n${[...new Set(tags)].join(' ')}`;
}

function designScheduleDateTime() {
  const d = document.getElementById('designPublishDateOnly')?.value || '';
  const t = document.getElementById('designPublishTimeOnly')?.value || '';
  if (!d || !t) return null;
  const dt = new Date(`${d}T${t}`);
  return Number.isNaN(dt.getTime()) ? null : dt;
}

function setDesignScheduleFields(dt) {
  const pad = n => String(n).padStart(2, '0');
  const dateEl = document.getElementById('designPublishDateOnly');
  const timeEl = document.getElementById('designPublishTimeOnly');
  if (dateEl) dateEl.value = `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}`;
  if (timeEl) timeEl.value = `${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function ensureDesignScheduleDefaults() {
  if (designScheduleDateTime()) { updateDesignScheduleSummary(); return; }
  const dt = new Date(Date.now() + 60 * 60 * 1000);
  dt.setMinutes(Math.ceil(dt.getMinutes() / 5) * 5, 0, 0);
  setDesignScheduleFields(dt);
  updateDesignScheduleSummary();
}

function fmtDesignDateTime(dt, timeZone) {
  const opts = timeZone ? { timeZone } : {};
  const date = new Intl.DateTimeFormat('ar', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', ...opts }).format(dt);
  const time = new Intl.DateTimeFormat('ar', { hour: 'numeric', minute: '2-digit', ...opts }).format(dt);
  return `${date} — الساعة ${time}`;
}

function updateDesignScheduleSummary() {
  const el = document.getElementById('designPublishScheduleSummary');
  if (!el) return;
  const dt = designScheduleDateTime();
  if (!dt) {
    el.textContent = '🗓️ حدّد تاريخ النشر ووقته ليظهر هنا الموعد النهائي بصيغته المحلية والعالمية.';
    el.classList.remove('is-past');
    return;
  }
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'توقيت جهازك';
  const past = dt.getTime() <= Date.now();
  el.classList.toggle('is-past', past);
  el.innerHTML = `${past ? '⚠️ هذا الموعد في الماضي — ' : '🗓️ سيُنشر: '}<b>${escapeHtml(fmtDesignDateTime(dt))}</b> بتوقيت جهازك (${escapeHtml(tz)})<br>🌍 بالتوقيت العالمي UTC: <b dir="ltr">${escapeHtml(fmtDesignDateTime(dt, 'UTC'))} UTC</b> — وهو الموعد الوحيد الذي تستلمه البوابة، فلا أثر لفروق المناطق الزمنية.`;
}

async function refreshDesignPortalSync() {
  const el = document.getElementById('designPublishSync');
  if (!el) return;
  const provider = designPublishProvider();
  const name = provider === 'zernio' ? 'Zernio' : 'Ayrshare';
  el.textContent = `🛰️ جارٍ فحص ساعة بوابة ${name}...`;
  try {
    const resp = await fetch(`/api/designs/portal-time?provider=${encodeURIComponent(provider)}`);
    const data = await resp.json().catch(() => ({}));
    if (!data.connected) { el.textContent = ''; return; }
    if (!data.portal_now_utc || data.offset_seconds == null) {
      el.textContent = '🛰️ تعذر قراءة ساعة البوابة الآن — الجدولة نفسها تُرسل بالتوقيت العالمي UTC فلا تتأثر.';
      return;
    }
    const off = Number(data.offset_seconds);
    const portalLocal = new Date(data.portal_now_utc);
    const when = Number.isNaN(portalLocal.getTime()) ? data.portal_now_utc : fmtDesignDateTime(portalLocal);
    if (Math.abs(off) <= 120) {
      el.innerHTML = `🛰️ ساعة بوابة ${name} الآن: <b>${escapeHtml(when)}</b> بتوقيتك — الفرق عن ساعة جهازك <span class="is-ok">${Math.abs(off)} ثانية فقط ✅ متطابقتان، وموعدك سيصل البوابة كما حددته تمامًا.</span>`;
    } else {
      const mins = Math.round(Math.abs(off) / 60);
      el.innerHTML = `🛰️ ساعة بوابة ${name} الآن: <b>${escapeHtml(when)}</b> بتوقيتك — <span class="is-warn">⚠️ ساعة جهازك تختلف عن البوابة بنحو ${mins} دقيقة؛ صحّح ساعة جهازك (أو فعّل «التاريخ والوقت التلقائي») قبل الجدولة حتى لا ينزاح الموعد.</span>`;
    }
  } catch (e) {
    el.textContent = '';
  }
}

async function refreshDesignPublishTargets() {
  const provider = designPublishProvider();
  const grid = document.getElementById('designPublishPlatforms');
  const label = document.getElementById('designPublishTargetsLabel');
  const keyRow = document.getElementById('designPublishKeyRow');
  if (!grid) return;
  grid.innerHTML = '<div class="design-empty">جارٍ جلب وجهات النشر...</div>';
  try {
    if (provider === 'zernio') {
      const resp = await fetch('/api/designs/zernio-accounts');
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.detail || 'تعذر جلب حسابات Zernio');
      keyRow.hidden = !!data.connected;
      label.textContent = 'حسابات Zernio المرتبطة:';
      if (!data.connected) {
        grid.innerHTML = '';
        return;
      }
      const accounts = data.accounts || [];
      if (!accounts.length) {
        grid.innerHTML = '<div class="design-empty">لا حسابات اجتماعية مرتبطة في Zernio بعد — اربطها من لوحة Zernio ثم «تحديث القائمة».</div>';
        return;
      }
      let savedAccounts = [];
      try { savedAccounts = JSON.parse(localStorage.getItem(DESIGN_PUBLISH_ACCOUNTS_KEY) || '[]'); } catch (e) {}
      grid.innerHTML = accounts.map(acc =>
        `<label class="design-kind-item"><input type="checkbox" value="${escapeHtml(acc.id)}" data-platform="${escapeHtml(acc.platform)}" ${savedAccounts.includes(acc.id) ? 'checked' : ''}><span>${platformLabelAr(acc.platform)} — ${escapeHtml(acc.label)}</span></label>`
      ).join('');
    } else {
      const resp = await fetch('/api/designs/ayrshare-status');
      const data = await resp.json().catch(() => ({}));
      keyRow.hidden = !!data.connected;
      label.textContent = 'الشبكات (المرتبطة بحسابك في Ayrshare):';
      let savedPlatforms = [];
      try { savedPlatforms = JSON.parse(localStorage.getItem(DESIGN_PUBLISH_PLATFORMS_KEY) || '[]'); } catch (e) {}
      grid.innerHTML = AYRSHARE_PLATFORMS_UI.map(([id, text]) =>
        `<label class="design-kind-item"><input type="checkbox" value="${id}" ${savedPlatforms.includes(id) ? 'checked' : ''}><span>${text}</span></label>`
      ).join('');
    }
  } catch (err) {
    grid.innerHTML = `<div class="design-empty">⚠️ ${escapeHtml(err.message || 'تعذر جلب الوجهات')}</div>`;
  }
}

async function _setDesignPublishVideo(videoUrl, captionText) {
  const vidEl = document.getElementById('designPublishVideo');
  const dlBtn = document.getElementById('designPublishDownloadBtn');
  if (videoUrl) {
    if (vidEl) {
      vidEl.src = String(videoUrl);
      vidEl.hidden = false;
    }
    if (dlBtn) {
      const firstLine = String(captionText || '').split('\n')[0].trim().slice(0, 60);
      const safeName = (firstLine || 'فيديو-المغني').replace(/[\\/:*?"<>|]+/g, '-').replace(/\s+/g, ' ').trim();
      dlBtn.href = String(videoUrl);
      dlBtn.setAttribute('download', `${safeName || 'فيديو-المغني'}.mp4`);
      dlBtn.hidden = false;
      dlBtn.style.display = 'inline-flex';
      dlBtn.style.alignItems = 'center';
      dlBtn.style.justifyContent = 'center';
      dlBtn.style.gap = '6px';
    }
  } else {
    if (vidEl) {
      try { vidEl.pause(); } catch (e) {}
      vidEl.removeAttribute('src');
      vidEl.hidden = true;
    }
    if (dlBtn) {
      dlBtn.href = '#';
      dlBtn.hidden = true;
      dlBtn.style.display = 'none';
    }
  }
}

function openDesignPublish(idx) {
  const msg = designMessages[idx];
  if (!msg || !msg.image_url) return;
  ensureDesignPublishWired();
  designPublishTextJob = null;
  designPublishImageJob = null;
  designPublishIdx = idx;
  const overlay = document.getElementById('designPublishOverlay');
  if (!overlay) return;
  _setDesignPublishVideo(null);
  const imgEl = document.getElementById('designPublishImg');
  imgEl.style.display = '';
  imgEl.src = msg.image_url;
  document.getElementById('designPublishSubmit').textContent = '📤 نشر التصميم';
  document.getElementById('designPublishCaption').value = designCaptionDraft(msg);
  const savedProvider = localStorage.getItem(DESIGN_PUBLISH_PROVIDER_KEY) || 'zernio';
  document.querySelectorAll('input[name="designPublishProvider"]').forEach(radio => {
    radio.checked = radio.value === savedProvider;
  });
  const result = document.getElementById('designPublishResult');
  result.hidden = true;
  result.textContent = '';
  overlay.hidden = false;
  const isSchedule = document.querySelector('input[name="designPublishWhen"]:checked')?.value === 'schedule';
  const panel = document.getElementById('designPublishSchedulePanel');
  if (panel) panel.hidden = !isSchedule;
  if (isSchedule) { ensureDesignScheduleDefaults(); refreshDesignPortalSync(); }
  refreshDesignPublishTargets();
}

function openDesignTextPublish(text, cb) {
  ensureDesignPublishWired();
  designPublishTextJob = { text: String(text || ''), cb: typeof cb === 'function' ? cb : null };
  designPublishImageJob = null;
  designPublishIdx = -1;
  const overlay = document.getElementById('designPublishOverlay');
  if (!overlay) return;
  _setDesignPublishVideo(null);
  const imgEl = document.getElementById('designPublishImg');
  imgEl.style.display = 'none';
  imgEl.removeAttribute('src');
  document.getElementById('designPublishCaption').value = designPublishTextJob.text;
  document.getElementById('designPublishSubmit').textContent = '📤 نشر النص';
  const savedProvider = localStorage.getItem(DESIGN_PUBLISH_PROVIDER_KEY) || 'zernio';
  document.querySelectorAll('input[name="designPublishProvider"]').forEach(radio => {
    radio.checked = radio.value === savedProvider;
  });
  const result = document.getElementById('designPublishResult');
  result.hidden = true;
  result.textContent = '';
  overlay.hidden = false;
  const isSchedule = document.querySelector('input[name="designPublishWhen"]:checked')?.value === 'schedule';
  const panel = document.getElementById('designPublishSchedulePanel');
  if (panel) panel.hidden = !isSchedule;
  if (isSchedule) { ensureDesignScheduleDefaults(); refreshDesignPortalSync(); }
  refreshDesignPublishTargets();
}

function openDesignImagePublish(imageUrl, captionText, cb) {
  if (!imageUrl) return;
  ensureDesignPublishWired();
  designPublishTextJob = null;
  designPublishImageJob = { image_url: String(imageUrl), media_kind: 'image', cb: typeof cb === 'function' ? cb : null };
  designPublishIdx = -1;
  const overlay = document.getElementById('designPublishOverlay');
  if (!overlay) return;
  _setDesignPublishVideo(null);
  const imgEl = document.getElementById('designPublishImg');
  imgEl.style.display = '';
  imgEl.src = designPublishImageJob.image_url;
  document.getElementById('designPublishCaption').value = String(captionText || '');
  document.getElementById('designPublishSubmit').textContent = '📤 نشر التصميم';
  const savedProvider = localStorage.getItem(DESIGN_PUBLISH_PROVIDER_KEY) || 'zernio';
  document.querySelectorAll('input[name="designPublishProvider"]').forEach(radio => {
    radio.checked = radio.value === savedProvider;
  });
  const result = document.getElementById('designPublishResult');
  result.hidden = true;
  result.textContent = '';
  overlay.hidden = false;
  const isSchedule = document.querySelector('input[name="designPublishWhen"]:checked')?.value === 'schedule';
  const panel = document.getElementById('designPublishSchedulePanel');
  if (panel) panel.hidden = !isSchedule;
  if (isSchedule) { ensureDesignScheduleDefaults(); refreshDesignPortalSync(); }
  refreshDesignPublishTargets();
}

function openDesignVideoPublish(videoUrl, captionText, cb) {
  if (!videoUrl) return;
  ensureDesignPublishWired();
  designPublishTextJob = null;
  designPublishImageJob = { image_url: String(videoUrl), media_kind: 'video', cb: typeof cb === 'function' ? cb : null };
  designPublishIdx = -1;
  const overlay = document.getElementById('designPublishOverlay');
  if (!overlay) return;
  const imgEl = document.getElementById('designPublishImg');
  imgEl.style.display = 'none';
  imgEl.removeAttribute('src');
  _setDesignPublishVideo(videoUrl, captionText);
  document.getElementById('designPublishCaption').value = String(captionText || '');
  document.getElementById('designPublishSubmit').textContent = '📤 نشر الفيديو';
  const savedProvider = localStorage.getItem(DESIGN_PUBLISH_PROVIDER_KEY) || 'zernio';
  document.querySelectorAll('input[name="designPublishProvider"]').forEach(radio => {
    radio.checked = radio.value === savedProvider;
  });
  const result = document.getElementById('designPublishResult');
  result.hidden = true;
  result.textContent = '';
  overlay.hidden = false;
  const isSchedule = document.querySelector('input[name="designPublishWhen"]:checked')?.value === 'schedule';
  const panel = document.getElementById('designPublishSchedulePanel');
  if (panel) panel.hidden = !isSchedule;
  if (isSchedule) { ensureDesignScheduleDefaults(); refreshDesignPortalSync(); }
  refreshDesignPublishTargets();
}

async function submitDesignPublish() {
  const textJob = designPublishTextJob;
  const imageJob = designPublishImageJob;
  const msg = (textJob || imageJob) ? null : designMessages[designPublishIdx];
  if (!textJob && !imageJob && !msg) return;
  const provider = designPublishProvider();
  const caption = document.getElementById('designPublishCaption').value;
  const checked = [...document.querySelectorAll('#designPublishPlatforms input[type="checkbox"]:checked')];
  const result = document.getElementById('designPublishResult');
  const showResult = (html) => { result.hidden = false; result.innerHTML = html; };
  if (!checked.length) { showResult('⚠️ اختر وجهة نشر واحدة على الأقل'); return; }
  const platforms = checked.map(b => provider === 'zernio' ? (b.getAttribute('data-platform') || b.value) : b.value);
  const accountIds = provider === 'zernio' ? checked.map(b => b.value) : [];
  try {
    localStorage.setItem(provider === 'zernio' ? DESIGN_PUBLISH_ACCOUNTS_KEY : DESIGN_PUBLISH_PLATFORMS_KEY,
      JSON.stringify(provider === 'zernio' ? accountIds : platforms));
  } catch (e) {}
  const when = document.querySelector('input[name="designPublishWhen"]:checked')?.value || 'now';
  let schedule = null;
  if (when === 'schedule') {
    const dt = designScheduleDateTime();
    if (!dt) { showResult('⚠️ حدّد تاريخ الجدولة ووقتها'); return; }
    if (dt.getTime() <= Date.now()) { showResult('⚠️ موعد الجدولة في الماضي — اختر وقتًا لاحقًا'); return; }
    schedule = dt.toISOString();
  }
  const submitBtn = document.getElementById('designPublishSubmit');
  submitBtn.disabled = true;
  submitBtn.textContent = '⏳ جارٍ الرفع والنشر...';
  try {
    const resp = await fetch('/api/designs/publish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(textJob
        ? { text_only: true, image_url: '', caption, platforms, provider, account_ids: accountIds, schedule }
        : { image_url: imageJob ? imageJob.image_url : msg.image_url, media_kind: imageJob ? (imageJob.media_kind || 'image') : 'image', caption, platforms, provider, account_ids: accountIds, schedule })
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || 'تعذر النشر');
    const platformNames = platforms.map(p => platformLabelAr(p)).join('، ');
    const okLinks = (data.post_ids || []).filter(p => p.status === 'success')
      .map(p => p.postUrl ? `<a href="${escapeHtml(p.postUrl)}" target="_blank" rel="noopener">${escapeHtml(platformLabelAr(p.platform))}</a>` : escapeHtml(platformLabelAr(p.platform))).join('، ');
    const errText = (data.errors || []).map(e => `${escapeHtml(platformLabelAr(e.platform || ''))}: ${escapeHtml(e.message || '')}`).join('<br>');
    let publishObj = null;
    if (data.status === 'scheduled') {
      const localWhen = schedule ? fmtDesignDateTime(new Date(schedule)) : '';
      publishObj = { status: 'scheduled', label: `مجدول: ${platformNames}${localWhen ? ' — ' + localWhen : ''}` };
      let confirm = `🗓️ جُدول النشر بنجاح على: ${escapeHtml(platformNames)}`;
      if (data.scheduled_for_utc) {
        const utcDt = new Date(data.scheduled_for_utc);
        if (!Number.isNaN(utcDt.getTime())) {
          confirm += `<br>⏱️ الموعد الذي استلمته البوابة: <b>${escapeHtml(fmtDesignDateTime(utcDt))}</b> بتوقيتك = <b dir="ltr">${escapeHtml(fmtDesignDateTime(utcDt, 'UTC'))} UTC</b>`;
        }
      }
      if (data.portal_offset_seconds != null) {
        const off = Math.abs(Number(data.portal_offset_seconds));
        confirm += off <= 120
          ? `<br>🛰️ ساعة البوابة مطابقة لساعة جهازك (الفرق ${off} ث) ✅`
          : `<br>🛰️ تنبيه: فرق ساعة البوابة عن جهازك ${Math.round(off / 60)} دقيقة — راجع ساعة جهازك`;
      }
      showResult(confirm);
    } else if ((data.post_ids || []).length) {
      publishObj = { status: 'published', label: `${data.status === 'partial' ? 'نُشر جزئيًا' : 'نُشر'}: ${platformNames}` };
      showResult(`✅ نُشر على: ${okLinks || escapeHtml(platformNames)}${errText ? '<br>⚠️ ' + errText : ''}`);
    } else {
      showResult(`⚠️ لم يتم النشر${errText ? '<br>' + errText : ''}`);
      return;
    }
    if (textJob) {
      if (textJob.cb) textJob.cb(publishObj);
    } else if (imageJob) {
      if (imageJob.cb) imageJob.cb(publishObj);
    } else if (msg) {
      msg.publish = publishObj;
      saveDesignMessages();
      renderDesignMessages();
    }
    loadDesignBalance();
  } catch (err) {
    showResult('⚠️ ' + escapeHtml(err.message || 'تعذر النشر'));
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = textJob ? '📤 نشر النص' : '📤 نشر التصميم';
  }
}

function openDesignLightbox(url) {
  const box = document.getElementById('designLightbox');
  const img = document.getElementById('designLightboxImg');
  if (!box || !img || !url) return;
  img.src = url;
  box.hidden = false;
}

function closeDesignLightbox() {
  const box = document.getElementById('designLightbox');
  if (box) box.hidden = true;
}

async function animateDesignImage(idx, btn) {
  const msg = designMessages[idx];
  if (!msg || !msg.image_url) return;
  if (msg.video_url && !window.confirm('يوجد فيديو لهذه الصورة. هل تريد توليد مقطع جديد؟')) return;
  let journeyText = `${msg.image_url || ''} ${msg.title || ''}`;
  try { journeyText = decodeURIComponent(journeyText); } catch (e) {}
  const journey = /بخاري/.test(journeyText) || /طلب[\s-]*الحديث/.test(journeyText);
  const ask = journey
    ? 'ستُبنى حركة الرحلة على اللوحة: يسير الرجل على الخط، يضاء اسم كل مدينة، وتظهر صورة أشهر معلم فيها، مع صوت الريح. يستغرق ذلك أقل من دقيقة ولا يستهلك رصيد OpenRouter.'
    : 'سيُحرَّك هذا التصميم كمقطع قصير يبدأ من الصورة نفسها. يستهلك ذلك رصيد OpenRouter وقد يستغرق بضع دقائق، والنصوص قد تتحرك قليلًا.';
  if (!window.confirm(ask)) return;
  const original = btn ? btn.textContent : '';
  if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ التحريك…'; }
  startDesignTimer(journey
    ? 'جارٍ بناء حركة الرحلة: سير على الخط وإضاءة المدن'
    : 'جارٍ تحويل التصميم إلى فيديو. قد يستغرق هذا دقائق');
  try {
    let apiKey = '';
    try { apiKey = readProviderKeys().openrouter || ''; } catch (e) {}
    const resp = await fetch('/api/designs/animate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_url: msg.image_url, api_key: apiKey })
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || !data.video_url) throw new Error(data.detail || 'تعذر التحريك');
    msg.video_url = data.video_url;
    msg.video_model = data.model || '';
    saveDesignMessages();
    renderDesignMessages();
    if (typeof showToast === 'function') showToast('🎬 الفيديو جاهز تحت الصورة');
  } catch (err) {
    if (typeof showToast === 'function') showToast(err.message || 'تعذر التحريك', 8000);
  } finally {
    stopDesignTimer();
    if (btn) { btn.disabled = false; btn.textContent = original || '🎬 تحريك'; }
  }
}

async function onDesignCardAction(event) {
  const zoomImg = event.target.closest('[data-design-zoom]');
  if (zoomImg) {
    const msg = designMessages[Number(zoomImg.getAttribute('data-design-zoom'))];
    if (msg) openDesignLightbox(msg.image_url);
    return;
  }
  const btn = event.target.closest('[data-design-action]');
  if (!btn) return;
  const idx = Number(btn.getAttribute('data-idx'));
  const msg = designMessages[idx];
  if (!msg) return;
  const action = btn.getAttribute('data-design-action');
  if (action === 'zoom') {
    openDesignLightbox(msg.image_url);
  } else if (action === 'publish') {
    openDesignPublish(idx);
  } else if (action === 'publish-video') {
    if (typeof openDesignVideoPublish === 'function') openDesignVideoPublish(msg.video_url, msg.title || '');
  } else if (action === 'animate') {
    animateDesignImage(idx, btn);
  } else if (action === 'fold') {
    msg.collapsed = !msg.collapsed;
    saveDesignMessages();
    renderDesignMessages();
  } else if (action === 'share') {
    shareDesignImage(msg);
  } else if (action === 'archive') {
    designMessages.splice(idx, 1);
    saveDesignMessages();
    renderDesignMessages();
    if (typeof showToast === 'function') showToast('أُرشفت الصورة — باقية في المجلد ويمكن استرجاعها');
  } else if (action === 'delete') {
    if (!window.confirm('حذف نهائي؟ ستُمسح الصورة من مجلد التصاميم كليًا ولا يمكن استرجاعها.')) return;
    try {
      const resp = await fetch('/api/designs/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image_url: msg.image_url })
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.detail || 'تعذر الحذف');
      designMessages.splice(idx, 1);
      saveDesignMessages();
      renderDesignMessages();
      if (typeof showToast === 'function') showToast('حُذفت الصورة نهائيًا من المجلد');
    } catch (err) {
      if (typeof showToast === 'function') showToast(err.message || 'تعذر الحذف');
    }
  }
}

async function openDesignRestore() {
  const overlay = document.getElementById('designRestoreOverlay');
  const list = document.getElementById('designRestoreList');
  if (!overlay || !list) return;
  overlay.hidden = false;
  list.innerHTML = '<div class="design-empty">جارٍ قراءة مجلد التصاميم...</div>';
  try {
    const resp = await fetch('/api/designs/list');
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || 'تعذر قراءة المجلد');
    const inChat = new Set(designMessages.map(m => m.image_url).filter(Boolean));
    const items = (data.items || []).filter(item => !inChat.has(item.image_url));
    if (!items.length) {
      list.innerHTML = '<div class="design-empty">لا صور إضافية في المجلد خارج المحادثة الحالية.</div>';
      return;
    }
    list.innerHTML = items.map(item => {
      const date = new Date(item.modified * 1000).toLocaleString('ar-EG');
      const size = item.size > 1048576 ? (item.size / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(item.size / 1024)) + ' KB';
      return `<label class="design-restore-item">
        <input type="checkbox" value="${escapeHtml(item.image_url)}" data-title="${escapeHtml(item.title || '')}" data-name="${escapeHtml(item.file_name || '')}">
        <img src="${escapeHtml(item.image_url)}" alt="" loading="lazy">
        <span class="design-restore-meta"><strong>${escapeHtml(item.title || item.file_name)}</strong><small>${escapeHtml(item.file_name)} • ${size} • ${escapeHtml(date)}</small></span>
      </label>`;
    }).join('');
  } catch (err) {
    list.innerHTML = `<div class="design-empty">⚠️ ${escapeHtml(err.message || 'تعذر قراءة المجلد')}</div>`;
  }
}

function applyDesignRestore() {
  const boxes = document.querySelectorAll('#designRestoreList input[type="checkbox"]:checked');
  if (!boxes.length) {
    if (typeof showToast === 'function') showToast('حدد صورة واحدة على الأقل');
    return;
  }
  boxes.forEach(box => {
    designMessages.push({
      role: 'assistant',
      prompt: '',
      image_url: box.value,
      file_name: box.getAttribute('data-name') || '',
      title: box.getAttribute('data-title') || '',
      branded: true,
      aspect: '16:9',
      discipline: '♻️ مسترجعة من المجلد',
      cost_usd: null,
      duration_s: null,
      collapsed: false,
      books: []
    });
  });
  saveDesignMessages();
  renderDesignMessages();
  document.getElementById('designRestoreOverlay').hidden = true;
  if (typeof showToast === 'function') showToast('استُرجعت الصور المحددة إلى المحادثة');
}

function ensureDesignPublishWired() {
  /* توصيل معالجات نافذة النشر مرة واحدة — تُستدعى عند كل فتح حتى تعمل
     النافذة ولو فُتحت من المحادثات قبل زيارة تبويب «نشر» أصلًا */
  const overlay = document.getElementById('designPublishOverlay');
  if (!overlay || overlay.dataset.wired) return;
  overlay.dataset.wired = '1';
  const publishClose = document.getElementById('designPublishClose');
  const hidePublish = () => { _setDesignPublishVideo(null); overlay.hidden = true; overlay.style.removeProperty('display'); };
  if (publishClose) publishClose.addEventListener('click', hidePublish);
  overlay.addEventListener('click', (event) => { if (event.target === overlay) hidePublish(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !overlay.hidden) hidePublish(); });
  const publishSubmit = document.getElementById('designPublishSubmit');
  if (publishSubmit) publishSubmit.addEventListener('click', submitDesignPublish);
  document.querySelectorAll('input[name="designPublishWhen"]').forEach(radio => {
    radio.addEventListener('change', () => {
      const panel = document.getElementById('designPublishSchedulePanel');
      const isSchedule = document.querySelector('input[name="designPublishWhen"]:checked')?.value === 'schedule';
      if (panel) panel.hidden = !isSchedule;
      if (isSchedule) { ensureDesignScheduleDefaults(); refreshDesignPortalSync(); }
    });
  });
  ['designPublishDateOnly', 'designPublishTimeOnly'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('change', updateDesignScheduleSummary);
  });
  document.querySelectorAll('[data-schedule-preset]').forEach(btn => {
    btn.addEventListener('click', () => {
      const kind = btn.getAttribute('data-schedule-preset');
      let dt;
      if (kind === 'hour') {
        dt = new Date(Date.now() + 60 * 60 * 1000);
        dt.setMinutes(Math.ceil(dt.getMinutes() / 5) * 5, 0, 0);
      } else {
        dt = new Date();
        dt.setDate(dt.getDate() + 1);
        dt.setHours(kind === 'tomorrow-pm' ? 18 : 9, 0, 0, 0);
      }
      setDesignScheduleFields(dt);
      updateDesignScheduleSummary();
    });
  });
  const goServices = document.getElementById('designPublishGoServices');
  if (goServices) goServices.addEventListener('click', () => {
    overlay.hidden = true;
    if (typeof switchMainTab === 'function') switchMainTab('providers');
    setTimeout(() => {
      const card = document.getElementById('socialKeysCard');
      if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 120);
  });
  document.querySelectorAll('input[name="designPublishProvider"]').forEach(radio => {
    radio.addEventListener('change', () => {
      try { localStorage.setItem(DESIGN_PUBLISH_PROVIDER_KEY, designPublishProvider()); } catch (e) {}
      refreshDesignPublishTargets();
      const panel = document.getElementById('designPublishSchedulePanel');
      if (panel && !panel.hidden) refreshDesignPortalSync();
    });
  });
  const publishRefresh = document.getElementById('designPublishRefresh');
  if (publishRefresh) publishRefresh.addEventListener('click', refreshDesignPublishTargets);
}

function initDesignsTab() {
  loadDesignMessages();
  renderDesignMessages();
  loadDesignBalance();
  initDesignKindPicker();
  initDesignBooksPicker();
  initDesignColorsPicker();
  if (typeof initTextsTab === 'function') initTextsTab();
  if (designsInitDone) return;
  designsInitDone = true;
  const messagesBox = document.getElementById('designMessages');
  if (messagesBox) messagesBox.addEventListener('click', onDesignCardAction);
  const balanceBtn = document.getElementById('designBalanceBtn');
  if (balanceBtn) balanceBtn.addEventListener('click', loadDesignBalance);
  const folderBtn = document.getElementById('designOpenFolderBtn');
  if (folderBtn) folderBtn.addEventListener('click', async () => {
    try {
      const resp = await fetch('/api/designs/open-folder', { method: 'POST' });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(data.detail || 'تعذر فتح المجلد');
      if (typeof showToast === 'function') showToast('فُتح مجلد الصور: ' + (data.folder || ''));
    } catch (err) {
      if (typeof showToast === 'function') showToast(err.message || 'تعذر فتح المجلد');
    }
  });
  const restoreBtn = document.getElementById('designRestoreBtn');
  if (restoreBtn) restoreBtn.addEventListener('click', openDesignRestore);
  const restoreClose = document.getElementById('designRestoreClose');
  if (restoreClose) restoreClose.addEventListener('click', () => { document.getElementById('designRestoreOverlay').hidden = true; });
  const restoreOverlay = document.getElementById('designRestoreOverlay');
  if (restoreOverlay) restoreOverlay.addEventListener('click', (event) => { if (event.target === restoreOverlay) restoreOverlay.hidden = true; });
  const restoreApply = document.getElementById('designRestoreApply');
  if (restoreApply) restoreApply.addEventListener('click', applyDesignRestore);
  const clearBtn = document.getElementById('designClearBtn');
  if (clearBtn) clearBtn.addEventListener('click', () => {
    if (!designMessages.length) { if (typeof showToast === 'function') showToast('المحادثة فارغة أصلًا'); return; }
    if (!window.confirm('مسح محادثة التصاميم كلها؟ تبقى الصور في المجلد ويمكن استرجاعها منه.')) return;
    designMessages = [];
    saveDesignMessages();
    renderDesignMessages();
    if (typeof showToast === 'function') showToast('مُسحت المحادثة — الصور باقية في المجلد');
  });
  ensureDesignPublishWired();
  const lightbox = document.getElementById('designLightbox');
  if (lightbox) lightbox.addEventListener('click', (event) => { if (event.target !== document.getElementById('designLightboxImg')) closeDesignLightbox(); });
  const lightboxClose = document.getElementById('designLightboxClose');
  if (lightboxClose) lightboxClose.addEventListener('click', closeDesignLightbox);
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') closeDesignLightbox(); });
  const modeSel = document.getElementById('designImageMode');
  if (modeSel) {
    try { const savedMode = localStorage.getItem(DESIGN_IMAGE_MODE_KEY); if (['with', 'without', 'none'].includes(savedMode)) modeSel.value = savedMode; } catch (e) {}
    modeSel.addEventListener('change', () => { try { localStorage.setItem(DESIGN_IMAGE_MODE_KEY, modeSel.value); } catch (e) {} });
  }
  const form = document.getElementById('designComposer');
  if (form) form.addEventListener('submit', submitDesignIdea);
  const input = document.getElementById('designIdeaInput');
  if (input) {
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        submitDesignIdea(event);
      }
    });
  }
}

window.initDesignsTab = initDesignsTab;
window.submitDesignIdea = submitDesignIdea;
window.openDesignTextPublish = openDesignTextPublish;
window.openDesignImagePublish = openDesignImagePublish;
window.openDesignVideoPublish = openDesignVideoPublish;

// نافذة النشر مشتركة بين تبويبَي «نشر» و«المحادثات» (نشر التعليق المختصر) —
// تُنقل إلى جذر الصفحة حتى لا يحجبها أي تبويب أو قسم مخفي
(function relocatePublishOverlayToBody() {
  const overlay = document.getElementById('designPublishOverlay');
  if (overlay && overlay.parentElement !== document.body) document.body.appendChild(overlay);
})();
