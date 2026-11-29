/* نافذة «تصميم» في الترويسة: اسم وألوان ودرجة وخلفية → Gemini 3.5 Flash
   يبني لوحة الألوان، وGPT Image 2.6 Sunburst يولّد زخرفة الخلفية ويعيد
   تلوين شعار brand-mark.png باللون السائد، ثم يُعتمد التصميم ثيمًا محفوظًا. */
let themeDesignBusy = false;

function openThemeDesignModal() {
  const overlay = document.getElementById('themeDesignOverlay');
  if (!overlay) return;
  const name = document.getElementById('tdName');
  if (name) name.value = '';
  const result = document.getElementById('tdResult');
  if (result) result.hidden = true;
  themeDesignSetStatus('');
  overlay.hidden = false;
  themeDesignBgKindChanged();
  themeDesignColorSourceChanged();
  if (name) name.focus();
}

function themeDesignColorSource() {
  return document.querySelector('input[name="tdColorSource"]:checked')?.value || 'text';
}

function themeDesignColorSourceChanged() {
  const source = themeDesignColorSource();
  const textInput = document.getElementById('tdColorsText');
  if (textInput) textInput.disabled = source !== 'text';
  ['tdColor1', 'tdColor2', 'tdColor3'].forEach((id) => {
    const input = document.getElementById(id);
    if (input) input.disabled = source !== 'pickers';
  });
  const imageInput = document.getElementById('tdColorImage');
  if (imageInput) imageInput.disabled = source !== 'image';
  const toggle = (id, enabled) => {
    const row = document.getElementById(id);
    if (row) row.classList.toggle('theme-design-source-disabled', !enabled);
  };
  toggle('tdColorsTextRow', source === 'text');
  toggle('tdColorPickersRow', source === 'pickers');
  toggle('tdColorImageRow', source === 'image');
}

function closeThemeDesignModal() {
  if (themeDesignBusy) return;
  const overlay = document.getElementById('themeDesignOverlay');
  if (overlay) overlay.hidden = true;
}

function themeDesignBgKind() {
  return document.querySelector('input[name="tdBgKind"]:checked')?.value || 'islamic';
}

function themeDesignBgKindChanged() {
  const row = document.getElementById('tdBgUploadRow');
  if (row) row.hidden = themeDesignBgKind() !== 'custom';
}

function themeDesignFileLabel(inputId, labelId) {
  const input = document.getElementById(inputId);
  const label = document.getElementById(labelId);
  if (!label) return;
  const file = input && input.files && input.files[0];
  label.textContent = file ? file.name : 'لم يُختر ملف';
}

function themeDesignSetStatus(text) {
  const el = document.getElementById('tdStatus');
  if (!el) return;
  el.hidden = !text;
  el.textContent = text || '';
}

function themeDesignShowResult(data) {
  const box = document.getElementById('tdResult');
  const paletteEl = document.getElementById('tdPalette');
  if (!box || !paletteEl) return;
  const p = data.palette || {};
  const chips = [
    ['السائد', p.dominant], ['الثاني', p.secondary], ['التمييز', p.accent],
    ['الخلفية', p.background], ['الحاوية', p.surface], ['النص', p.textMain],
  ].filter(([, hex]) => hex);
  paletteEl.innerHTML = chips.map(([label, hex]) =>
    `<span class="theme-design-chip"><i style="background:${hex}"></i>${label} ${hex}</span>`).join('');
  const bg = document.getElementById('tdBgPreview');
  if (bg) {
    if (data.background_url) { bg.src = data.background_url; bg.hidden = false; }
    else { bg.removeAttribute('src'); bg.hidden = true; }
  }
  const logo = document.getElementById('tdLogoPreview');
  if (logo) {
    if (data.logo_url) { logo.src = data.logo_url; logo.hidden = false; }
    else { logo.removeAttribute('src'); logo.hidden = true; }
  }
  box.hidden = false;
}

function themeDesignBuildLab(palette, data) {
  const base = (typeof currentSettings !== 'undefined' && currentSettings.visualLab)
    ? cloneVisualData(currentSettings.visualLab)
    : (typeof readVisualLabForm === 'function' ? readVisualLabForm() : { schema: 2 });
  const p = palette || {};
  const light = {
    fill: p.surface, fillAlpha: 100,
    border: p.border, borderAlpha: 100, width: 1,
  };
  const mid = {
    fill: p.mid, fillAlpha: 100,
    border: p.borderHover, borderAlpha: 100, width: 1,
  };
  const darkBox = p.tone === 'dark'
    ? { fill: p.surface, fillAlpha: 100, border: p.borderHover, borderAlpha: 100, width: 1 }
    : { fill: p.textMain, fillAlpha: 92, border: p.textMain, borderAlpha: 100, width: 1 };
  const lab = {
    ...base,
    schema: 2,
    buttons: {
      fill: p.dominant, fillAlpha: 100,
      text: p.buttonText || '#ffffff', textAlpha: 100,
      secondaryFill: p.surface, secondaryFillAlpha: 100,
      secondaryText: p.textMain, secondaryTextAlpha: 100,
      secondaryBorder: p.border, secondaryBorderAlpha: 100,
      secondaryWidth: 1,
    },
    background: {
      ...(base.background || {}),
      mode: 'solid',
      color: p.background, alpha: 100,
      colors: [p.background, p.mid, p.surface, p.border, p.dominant],
      alphas: [100, 100, 100, 100, 100],
      count: 3,
      imageUrl: data.background_url || '',
      imageOpacity: data.background_url ? 10 : 0,
      imageFit: 'contain',
      imageSize: 100,
      imageBlur: 0,
    },
    containers: {
      light,
      mid,
      dark: darkBox,
      header: { fill: '#ffffff', fillAlpha: 0 },
      chat: { fill: '#ffffff', fillAlpha: 50 },
    },
    fontColors: {
      tabs: { color: p.textMuted, alpha: 100 },
      heading: { color: p.textMain, alpha: 100 },
      subheading: { color: p.textMain, alpha: 100 },
      reading: { color: p.textMain, alpha: 100 },
    },
    emerald: {
      accent: p.secondary, accentAlpha: 100,
      hover: p.secondary, hoverAlpha: 100,
      light: p.mid, lightAlpha: 100,
      subtle: p.secondary, subtleAlpha: 12,
    },
    palette: {
      clay: p.dominant, clayAlpha: 100,
      hover: p.dominant, hoverAlpha: 100,
      light: p.mid, lightAlpha: 100,
      subtle: p.dominant, subtleAlpha: 14,
      main: p.textMain, mainAlpha: 100,
      muted: p.textMuted, mutedAlpha: 100,
      faint: p.textFaint, faintAlpha: 100,
      deep: p.textMain, deepAlpha: 100,
      canvas: p.background, canvasAlpha: 100,
      glass: p.surface, glassAlpha: 92,
    },
    logoUrl: data.logo_url || '',
    manuscripts: base.manuscripts || (typeof currentManuscriptsBlock === 'function' ? currentManuscriptsBlock() : undefined),
  };
  if (!lab.manuscripts) delete lab.manuscripts;
  return lab;
}

function themeDesignSaveAsTheme(name, lab) {
  const snapshot = {
    themePreset: typeof normalizeTheme === 'function'
      ? normalizeTheme(document.documentElement.getAttribute('data-theme') || currentSettings.themePreset || 'sand')
      : 'sand',
    visualLab: cloneVisualData(lab),
    fonts: typeof snapshotVisualFonts === 'function' ? snapshotVisualFonts() : {},
    textSize: parseInt(localStorage.getItem(STORAGE_KEYS.FONT_SIZE) || currentSettings.textSize || '19', 10) || 19,
  };
  const list = listSavedVisualThemes();
  let rec = list.find((item) => item && item.name === name);
  if (!rec) {
    rec = { id: `saved:${Date.now().toString(36)}`, name };
    currentSettings.savedVisualThemes = list.concat([rec]);
  }
  rec.themePreset = snapshot.themePreset;
  rec.visualLab = snapshot.visualLab;
  rec.fonts = snapshot.fonts;
  rec.textSize = snapshot.textSize;
  return rec;
}

async function adoptThemeDesign() {
  if (themeDesignBusy) return;
  const name = (document.getElementById('tdName')?.value || '').trim();
  if (!name) {
    if (typeof showToast === 'function') showToast('اكتب اسم التصميم الذي ترغب إنشاءه');
    return;
  }
  const bgKind = themeDesignBgKind();
  const bgFile = document.getElementById('tdBgImage')?.files?.[0];
  if (bgKind === 'custom' && !bgFile) {
    if (typeof showToast === 'function') showToast('ارفع صورة الخلفية المحددة أولًا');
    return;
  }
  const colorSource = themeDesignColorSource();
  const colorsText = (document.getElementById('tdColorsText')?.value || '').trim();
  const colorFile = document.getElementById('tdColorImage')?.files?.[0];
  if (colorSource === 'text' && !colorsText) {
    if (typeof showToast === 'function') showToast('اكتب الألوان التي تريدها، أو فعّل مربعات الألوان أو رفع صورة');
    return;
  }
  if (colorSource === 'image' && !colorFile) {
    if (typeof showToast === 'function') showToast('ارفع صورة محاكاة الألوان أولًا');
    return;
  }
  const body = new FormData();
  body.append('name', name);
  body.append('color_source', colorSource);
  if (colorSource === 'text') body.append('colors_text', colorsText);
  if (colorSource === 'pickers') {
    body.append('colors_hex', ['tdColor1', 'tdColor2', 'tdColor3']
      .map((id) => document.getElementById(id)?.value || '').filter(Boolean).join(','));
  }
  body.append('tone', document.querySelector('input[name="tdTone"]:checked')?.value || 'light');
  body.append('bg_kind', bgKind);
  if (colorSource === 'image' && colorFile) body.append('color_image', colorFile);
  if (bgKind === 'custom' && bgFile) body.append('bg_image', bgFile);

  const btn = document.getElementById('tdAdoptBtn');
  themeDesignBusy = true;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ جارٍ إنشاء التصميم...'; }
  themeDesignSetStatus('يراجع Gemini 3.5 Flash ألوانك ويبني لوحة التصميم، ثم يولّد GPT Image 2.6 Sunburst الخلفية والشعار باللون السائد...');
  try {
    const response = await fetch('/api/visual/theme-design', { method: 'POST', body });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.palette) {
      throw new Error((typeof apiErrorDetail === 'function' && apiErrorDetail(data, '')) || data.detail || 'تعذر إنشاء التصميم');
    }
    themeDesignShowResult(data);
    const lab = themeDesignBuildLab(data.palette, data);
    const rec = themeDesignSaveAsTheme(data.name || name, lab);
    applyVisualThemePreset(rec.id, { silent: true });
    if (typeof writeVisualLabForm === 'function') writeVisualLabForm(currentSettings.visualLab);
    if (typeof paintAppBackgroundThumb === 'function') paintAppBackgroundThumb(currentSettings.visualLab?.background?.imageUrl || '');
    if (typeof populateMsVisual === 'function') populateMsVisual();
    persistFontSettings();
    const notes = [];
    if (data.background_source === 'uploaded') notes.push('طُبقت صورتك المرفوعة خلفية');
    else if (data.background_url) notes.push('وُلدت زخرفة الخلفية');
    if (data.logo_source === 'model') notes.push('أُعيد تلوين الشعار بالنموذج');
    else if (data.logo_source === 'local-recolor') notes.push('لُوّن الشعار باللون السائد');
    if (typeof showToast === 'function') showToast(`تم اعتماد تصميم «${data.name || name}»${notes.length ? ' — ' + notes.join('، ') : ''}`);
    const nameInput = document.getElementById('tdName');
    if (nameInput) nameInput.value = '';
    themeDesignBusy = false;
    if (btn) { btn.disabled = false; btn.textContent = 'اعتمد'; }
    const overlay = document.getElementById('themeDesignOverlay');
    if (overlay) overlay.hidden = true;
    return;
  } catch (error) {
    themeDesignSetStatus(`تعذر إنشاء التصميم: ${error.message || error}`);
    if (typeof showToast === 'function') showToast(error.message || 'تعذر إنشاء التصميم');
  } finally {
    themeDesignBusy = false;
    if (btn) { btn.disabled = false; btn.textContent = 'اعتمد'; }
  }
}

(function wireThemeDesignOverlay() {
  const overlay = document.getElementById('themeDesignOverlay');
  if (!overlay || overlay.dataset.wired) return;
  overlay.dataset.wired = '1';
  overlay.addEventListener('click', (event) => {
    if (event.target === overlay) closeThemeDesignModal();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !overlay.hidden) closeThemeDesignModal();
  });
})();

window.openThemeDesignModal = openThemeDesignModal;
window.closeThemeDesignModal = closeThemeDesignModal;
window.themeDesignBgKindChanged = themeDesignBgKindChanged;
window.themeDesignColorSourceChanged = themeDesignColorSourceChanged;
window.themeDesignFileLabel = themeDesignFileLabel;
window.adoptThemeDesign = adoptThemeDesign;
