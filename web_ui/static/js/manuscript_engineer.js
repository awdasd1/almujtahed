// =============================================================================
// 📜 مهندس المخطوطات باللوحات التتابعية والعقد التحقيقي (Manuscript Project Engineer — v1.15.53)
// يجمع 8 خطوات تتابعية مضبوطة + استطلاع كتب المؤلف + أداتَي التحقيق الحتميتين + خطوة الضبط النهائي
// =============================================================================

(function () {
  const MS_STEPS = [
    { id: 1, short: 'الهوية والمؤلف' },
    { id: 2, short: 'النسخ والقراء' },
    { id: 3, short: 'التخريج والتراجم' },
    { id: 4, short: 'الموازاة والزمن' },
    { id: 5, short: 'الحاشية والإخراج' },
    { id: 6, short: 'توزيع النماذج' },
    { id: 7, short: 'الضبط النهائي' },
    { id: 8, short: 'العقد التحقيقي' },
  ];

  const VISION_MODELS = [
    { id: '~google/gemini-pro-latest', label: 'Gemini Pro Latest (رؤية متقدمة)' },
    { id: 'google/gemini-4-carbon', label: 'Gemini Carbon (رؤية سريعة ودقيقة)' },
    { id: 'google/gemini-4-hydrogen', label: 'Gemini Hydrogen (رؤية فائقة)' },
    { id: 'google/gemini-3.1-pro-preview', label: 'Gemini 3.1 Pro (رؤية متوازنة)' },
    { id: '~anthropic/claude-sonnet-latest', label: 'Claude Sonnet Latest (رؤية عالية)' },
    { id: 'google/gemini-3.8-flash', label: 'Gemini 3.8 Flash (رؤية اقتصادية)' },
  ];

  const STAGE2_MODELS = [
    { id: 'google/gemini-4-hydrogen', label: 'Gemini Hydrogen — قيادي فائق' },
    { id: 'google/gemini-4-carbon', label: 'Gemini Carbon — تنفيذي دقيق' },
    { id: 'meta/muse-wonder', label: 'Muse Wonder — نقدي ورقابي' },
    { id: 'google/gemini-3.8-flash', label: 'Gemini 3.8 Flash — باحث ومخرّج سريع' },
    { id: 'google/gemini-4-argon', label: 'Gemini Argon — تحليلي متزن' },
    { id: '~anthropic/claude-sonnet-latest', label: 'Claude Sonnet Latest' },
  ];

  const DISCIPLINES = [
    { id: 'fiqh', icon: '⚖️', label: 'الفقه وأصوله' },
    { id: 'aqeedah', icon: '🕌', label: 'العقيدة والفرق' },
    { id: 'tafsir', icon: '📖', label: 'التفسير وعلوم القرآن' },
    { id: 'hadith', icon: '📜', label: 'الحديث وعلومه والعلل' },
    { id: 'lugha', icon: '✍️', label: 'اللغة والنحو والأدب' },
    { id: 'tarikh', icon: '🕰️', label: 'التاريخ والسير والتراجم' },
    { id: 'mixed', icon: '📚', label: 'مختلط الفنون' },
  ];

  function esc(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function freshState() {
    return {
      step: 1,
      compileBusy: false,
      probeBusy: false,
      probeResult: null,
      compiled: null,
      spec: {
        manuscript_title: '',
        author: '',
        discipline: 'fiqh',
        focus: '',
        copies_count: 'multi',
        script_quality: 'medium',
        reader1_model: '~google/gemini-pro-latest',
        reader2_model: 'google/gemini-4-carbon',
        hadith_scope: 'grade',
        tarajim_scope: 'obscure',
        lugha_scope: 'gharib_shir',
        tafsir_level: 'light',
        aqeedah_level: 'light',
        enable_parallel: true,
        death_max: '',
        footnote_style: 'concise',
        quote_format: 'verbatim_brackets',
        folio_markers: true,
        modern_punctuation: true,
        leader_model: 'google/gemini-4-hydrogen',
        assistant_model: 'google/gemini-4-carbon',
        monitor_model: 'meta/muse-wonder',
        specialist_model: 'google/gemini-3.8-flash',
        final_adjustments: '',
      },
    };
  }

  let st = freshState();

  function openManuscriptEngineer() {
    st = freshState();
    const modal = document.getElementById('msEngineerModal');
    if (!modal) return;
    modal.style.display = 'flex';
    render();
  }

  function closeManuscriptEngineer() {
    const modal = document.getElementById('msEngineerModal');
    if (modal) modal.style.display = 'none';
  }

  function render() {
    const stepper = document.getElementById('msEngineerStepper');
    const body = document.getElementById('msEngineerBody');
    const footer = document.getElementById('msEngineerFooter');
    if (!body) return;

    if (stepper) {
      stepper.innerHTML = `<div class="mcpe-stepper">${MS_STEPS.map(s => {
        const cls = s.id === st.step ? 'is-current' : (s.id < st.step ? 'is-done' : '');
        return `<button type="button" class="mcpe-step-pill ${cls}" onclick="msEngJump(${s.id})">
          <span class="mcpe-step-num">${s.id}</span><span>${s.short}</span>
        </button>`;
      }).join('')}</div>`;
    }

    body.innerHTML = renderStep(st.step);

    if (footer) {
      if (st.step < 8) {
        const hasAdj = !!(st.spec.final_adjustments || '').trim();
        footer.innerHTML = `
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button type="button" class="btn-secondary-action" onclick="${st.step === 1 ? 'closeManuscriptEngineer()' : 'msEngPrev()'}">${st.step === 1 ? 'إلغاء' : '→ السابق'}</button>
            ${st.step === 1 ? `<button type="button" class="btn-secondary-action" onclick="closeManuscriptEngineer(); openLegacyManuscriptsChat();" title="الاستوديو الحواري القديم">الوضع الحواري القديم</button>` : ''}
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button type="button" class="btn-primary-action" id="msEngNextBtn" onclick="msEngNext()">
              ${st.step === 7 ? (hasAdj ? 'تطبيق الضبط وبناء العقد التحقيقي ⚡' : 'بناء بطاقة العقد التحقيقي والفريق ⚡') : '← التالي'}
            </button>
          </div>`;
      } else {
        const ready = !!st.compiled && !st.compileBusy;
        footer.innerHTML = `
          <button type="button" class="btn-secondary-action" onclick="msEngJump(7)">→ تعديل الضبط النهائي</button>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button type="button" class="btn-secondary-action" ${ready ? '' : 'disabled'} onclick="msEngFinalize(true)">💬 حفظ وفتح محادثة بالفريق</button>
            <button type="button" class="btn-primary-action" ${ready ? '' : 'disabled'} onclick="msEngFinalize(false)">📜 حفظ واعتماد في تبويب المخطوطات</button>
          </div>`;
      }
    }
  }

  function renderStep(step) {
    const sp = st.spec;
    switch (step) {
      case 1:
        return `
          <div class="mcpe-step-head">
            <h3>1. هوية المخطوط والمؤلف</h3>
            <p>حدّد عنوان المخطوط ومؤلفه وفنّه العلمي ليضبط المهندس المظان وكتب الموازاة وتوجيهات الفريق.</p>
          </div>
          <div class="mcpe-form-grid">
            <label class="mcpe-field">
              <span>عنوان المخطوط (اختياري إن كان مجهولًا):</span>
              <input type="text" class="form-input" value="${esc(sp.manuscript_title)}" placeholder="مثال: رسالة في أحكام المساجد أو شرح مختصر الخرقي" oninput="msEngSet('manuscript_title', this.value)">
            </label>
            <label class="mcpe-field">
              <span>اسم المؤلف أو شهرته:</span>
              <div style="display:flex; gap:8px;">
                <input type="text" class="form-input" style="flex:1;" value="${esc(sp.author)}" placeholder="مثال: ابن قدامة أو النووي أو السيوطي" oninput="msEngSet('author', this.value)">
                <button type="button" class="btn-secondary-action" onclick="msEngProbeAuthor()" ${st.probeBusy ? 'disabled' : ''}>
                  ${st.probeBusy ? '⏳ جارٍ البحث…' : '🔎 استطلاع كتبه'}
                </button>
              </div>
            </label>
          </div>
          ${st.probeResult ? `
            <div class="mcpe-final-applied-card" style="margin-top:8px;">
              <div class="mcpe-final-applied-head">
                <strong>📚 حصيلة استطلاع «${esc(st.probeResult.author)}» في الشاملة:</strong>
                <span>${st.probeResult.author_books_count || 0} كتابًا للموازاة · ${st.probeResult.attribution_hits_count || 0} موضعًا ببليوغرافيًا</span>
              </div>
              ${(st.probeResult.author_books || []).length ? `
                <div style="font-size:12px; color:var(--text-main); line-height:1.7;">
                  ${(st.probeResult.author_books || []).slice(0, 8).map(b => `<span>📖 ${esc(b.title)}</span>`).join(' · ')}
                </div>` : '<div style="font-size:12px;">لم يُعثر على كتب مطابقة لهذا الاسم في الشاملة (يمكن تعديل الصيغة أو إضافة الكتب في الضبط النهائي).</div>'}
            </div>` : ''}
          <div style="margin-top:14px;">
            <div style="font-weight:700; font-size:13px; margin-bottom:8px;">فنّ المخطوط:</div>
            <div class="mcpe-cards-grid cols-3">
              ${DISCIPLINES.map(d => `
                <button type="button" class="mcpe-choice-card ${sp.discipline === d.id ? 'is-selected' : ''}" onclick="msEngSetDiscipline('${d.id}')">
                  <span class="mcpe-choice-icon">${d.icon}</span>
                  <strong>${d.label}</strong>
                </button>`).join('')}
            </div>
          </div>
          <label class="mcpe-field" style="margin-top:12px;">
            <span>محور التركيز الخاص بهذا المخطوط (اختياري):</span>
            <input type="text" class="form-input" value="${esc(sp.focus)}" placeholder="مثال: ضبط نقول المؤلف عن المتقدمين ومقارنتها بكتابه الكبير" oninput="msEngSet('focus', this.value)">
          </label>`;

      case 2:
        return `
          <div class="mcpe-step-head">
            <h3>2. النسخ الخطية والقراء الثلاثة (المرحلة الأولى)</h3>
            <p>القراء الأول والثاني يقتصران حتميًا على نماذج الرؤية البصرية، والقارئ الثالث ثابت دائمًا على <code>Flash Lite</code>.</p>
          </div>
          <div style="font-weight:700; font-size:13px; margin-bottom:8px;">عدد النسخ الخطية المتوفرة:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'single', icon: '📄', label: 'نسخة وحيدة (فريدة)', desc: 'تركيز شديد على كشف التصحيف والسقط بقرينة السياق وكتب المؤلف.' },
              { id: 'two', icon: '📑', label: 'نسختان خطيتان', desc: 'اعتماد النسخة الأم وإثبات الفروق المؤثرة للنسخة الثانية.' },
              { id: 'multi', icon: '📚', label: '3 نسخ خطية فأكثر', desc: 'مقابلة كاملة وإثبات الفروق الجوهرية برموز النسخ في الهامش.' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.copies_count === o.id ? 'is-selected' : ''}" onclick="msEngSet('copies_count','${o.id}',true)">
                <span class="mcpe-choice-icon">${o.icon}</span>
                <strong>${o.label}</strong>
                <small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <div style="font-weight:700; font-size:13px; margin:14px 0 8px;">حالة الخط والتصوير:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'clear', icon: '✨', label: 'خط واضح وتصوير جيد' },
              { id: 'medium', icon: '🔍', label: 'متوسط — فيه بعض الإشكال' },
              { id: 'hard', icon: '⚠️', label: 'صعب — طمس ورطوبة وسقط' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.script_quality === o.id ? 'is-selected' : ''}" onclick="msEngSet('script_quality','${o.id}',true)">
                <span class="mcpe-choice-icon">${o.icon}</span>
                <strong>${o.label}</strong>
              </button>`).join('')}
          </div>
          <div class="mcpe-form-grid" style="margin-top:14px;">
            <label class="mcpe-field">
              <span>نموذج القارئ الأول (بصري):</span>
              <select class="form-select" onchange="msEngSet('reader1_model', this.value)">
                ${VISION_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.reader1_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
            <label class="mcpe-field">
              <span>نموذج القارئ الثاني (بصري مقارن):</span>
              <select class="form-select" onchange="msEngSet('reader2_model', this.value)">
                ${VISION_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.reader2_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
          </div>
          <div class="mcpe-final-refine-bar" style="margin-top:10px;">
            <span>🔒 <strong>القارئ الثالث (ثابت إلزامي):</strong> <code>google/gemini-3.1-flash-lite</code> — ووسم تعذّر القراءة السببي <code>[غير مقروء: طمس/رطوبة/...]</code> مفعّل حتميًا.</span>
          </div>`;

      case 3:
        return `
          <div class="mcpe-step-head">
            <h3>3. ضوابط التخريج والتراجم واللغة (المرحلة الثانية)</h3>
            <p>اضبط حدود كل وكيل متخصص لمنع الحشو وضمان التزام الفريق بمنهج المحققين.</p>
          </div>
          <div style="font-weight:700; font-size:13px; margin-bottom:6px;">حدود تخريج الأحاديث والآثار:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'brief', label: 'عزو فقط', desc: 'المصدر والجزء والصفحة والرقم بلا أسانيد.' },
              { id: 'grade', label: 'عزو + درجة مختصرة (موصى به)', desc: 'عزو مع الدرجة من كتب التخريج، والصحيحان يُكتفى بعزوهما.' },
              { id: 'full', label: 'تخريج موسّع', desc: 'العزو والدرجة والشواهد والمتابعات عند الحاجة.' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.hadith_scope === o.id ? 'is-selected' : ''}" onclick="msEngSet('hadith_scope','${o.id}',true)">
                <strong>${o.label}</strong><small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <div style="font-weight:700; font-size:13px; margin:12px 0 6px;">حدود تراجم الأعلام:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'obscure', label: 'المغمورون والمؤثرون فقط (موصى به)', desc: '٣–٥ أسطر للمغمورين ومن يتوقف عليهم المعنى.' },
              { id: 'key', label: 'الأعلام والرواة المحوريون', desc: 'ترجمة موجزة بالاسم الكامل والمذهب والوفاة.' },
              { id: 'all', label: 'كل علم ورد في المتن', desc: 'ترجمة كل علم (غير الأنبياء والخلفاء الأربعة).' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.tarajim_scope === o.id ? 'is-selected' : ''}" onclick="msEngSet('tarajim_scope','${o.id}',true)">
                <strong>${o.label}</strong><small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <div style="font-weight:700; font-size:13px; margin:12px 0 6px;">حدود اللغة والغريب والأشعار:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'gharib', label: 'الغريب والتصحيف فقط', desc: 'ضبط اللفظ المشكل والغريب من المعاجم.' },
              { id: 'gharib_shir', label: 'غريب + عزو الأشعار (موصى به)', desc: 'ضبط الغريب والتصحيف مع نسبة الأبيات لقائليها.' },
              { id: 'full', label: 'ضبط لغوي ونحوي موسّع', desc: 'الغريب والأشعار والأمثال والتوجيه النحوي.' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.lugha_scope === o.id ? 'is-selected' : ''}" onclick="msEngSet('lugha_scope','${o.id}',true)">
                <strong>${o.label}</strong><small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <div class="mcpe-form-grid" style="margin-top:12px;">
            <label class="mcpe-field">
              <span>مستوى وكيل التفسير:</span>
              <select class="form-select" onchange="msEngSet('tafsir_level', this.value)">
                <option value="strong" ${sp.tafsir_level === 'strong' ? 'selected' : ''}>قوي (مخطوط تفسير أو استدلالات قرآنية واسعة)</option>
                <option value="light" ${sp.tafsir_level === 'light' ? 'selected' : ''}>خفيف (عند الحاجة فقط)</option>
                <option value="off" ${sp.tafsir_level === 'off' ? 'selected' : ''}>معطّل (الاكتفاء بوكيل عزو الآيات)</option>
              </select>
            </label>
            <label class="mcpe-field">
              <span>مستوى وكيل العقيدة:</span>
              <select class="form-select" onchange="msEngSet('aqeedah_level', this.value)">
                <option value="strong" ${sp.aqeedah_level === 'strong' ? 'selected' : ''}>قوي (مخطوط عقدي أو فيه مسائل كلامية)</option>
                <option value="light" ${sp.aqeedah_level === 'light' ? 'selected' : ''}>خفيف (تنبيه موجز عند الحاجة)</option>
                <option value="off" ${sp.aqeedah_level === 'off' ? 'selected' : ''}>معطّل</option>
              </select>
            </label>
          </div>`;

      case 4:
        return `
          <div class="mcpe-step-head">
            <h3>4. الموازاة ونسبة الكتاب والسقف الزمني</h3>
            <p>تفعيل أداتَي التحقيق الحتميتين: <strong>موازاة كتب المؤلف ونسبة الكتاب</strong> و<strong>حاشية المحقق الموثَّقة</strong>.</p>
          </div>
          <label class="mcpe-toggle-row" style="display:flex; align-items:flex-start; gap:10px; padding:12px 14px; border:1px solid var(--border-color); border-radius:10px; background:var(--bg-card); cursor:pointer;">
            <input type="checkbox" ${sp.enable_parallel ? 'checked' : ''} onchange="msEngSet('enable_parallel', this.checked, true)" style="margin-top:4px;">
            <div>
              <strong>✅ تفعيل وكيل وأداة موازاة كلام المؤلف بكتبه ونسبة الكتاب</strong>
              <div style="font-size:12.3px; color:var(--text-muted); margin-top:3px;">يُقارن عبارات اللوحات بسائر كتب المؤلف في الشاملة لكشف التصحيف والسقط بقرينة أسلوبه، ويتحقق من نسبة المخطوط في كتب الببليوغرافيا (كشف الظنون، إيضاح المكنون، هدية العارفين، الأعلام، معجم المؤلفين).</div>
            </div>
          </label>
          <div style="font-weight:700; font-size:13px; margin:14px 0 8px;">السقف الزمني لمصادر التحقيق (وفاة المؤلفين):</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { val: '', label: 'شامل لجميع العصور (موصى به للتحقيق)', desc: 'يتيح كتب التخريج والتراجم والببليوغرافيا المتأخرة.' },
              { val: '1000', label: 'حتى سنة 1000هـ', desc: 'حصر المظان في أمهات التراث القديم.' },
              { val: '500', label: 'المتقدمون (حتى 500هـ)', desc: 'الاعتماد على المصادر المبكرة فقط.' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${String(sp.death_max || '') === o.val ? 'is-selected' : ''}" onclick="msEngSet('death_max','${o.val}',true)">
                <strong>${o.label}</strong><small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <label class="mcpe-field" style="margin-top:10px; max-width:280px;">
            <span>أو أدخل سنة وفاة هجرية مخصصة (اختياري):</span>
            <input type="number" class="form-input" value="${esc(sp.death_max)}" placeholder="مثال: 852" oninput="msEngSet('death_max', this.value)">
          </label>`;

      case 5:
        return `
          <div class="mcpe-step-head">
            <h3>5. أسلوب الحاشية والإخراج التحقيقي</h3>
            <p>ضبط صيغة الحواشي والنقول الحرفية وإثبات فواصل اللوحات والإملاء.</p>
          </div>
          <div style="font-weight:700; font-size:13px; margin-bottom:8px;">أسلوب الحاشية:</div>
          <div class="mcpe-cards-grid cols-3">
            ${[
              { id: 'concise', icon: '✂️', label: 'مختصرة (منهج المحققين)', desc: 'مركّزة ومباشرة بلا حشو ولا استطراد.' },
              { id: 'balanced', icon: '⚖️', label: 'متوسطة محرّرة', desc: 'توازن بين الإيجاز وبيان المراد والمصدر.' },
              { id: 'academic', icon: '🎓', label: 'موسّعة أكاديمية', desc: 'مناسبة للرسائل الجامعية وتفصيل الفروق والموازاة.' },
            ].map(o => `
              <button type="button" class="mcpe-choice-card ${sp.footnote_style === o.id ? 'is-selected' : ''}" onclick="msEngSet('footnote_style','${o.id}',true)">
                <span class="mcpe-choice-icon">${o.icon}</span>
                <strong>${o.label}</strong><small>${o.desc}</small>
              </button>`).join('')}
          </div>
          <div class="mcpe-form-grid" style="margin-top:14px;">
            <label class="mcpe-field">
              <span>صيغة توثيق النقول:</span>
              <select class="form-select" onchange="msEngSet('quote_format', this.value)">
                <option value="verbatim_brackets" ${sp.quote_format === 'verbatim_brackets' ? 'selected' : ''}>النص الحرفي بين ﴿ ﴾ + (نصًا)، والمعنى يبدأ بـ«أي:»</option>
                <option value="standard_citations" ${sp.quote_format === 'standard_citations' ? 'selected' : ''}>تمييز قياسي بين «انظر» للحرفي و«ينظر» للمعنى</option>
              </select>
            </label>
          </div>
          <div style="display:flex; flex-direction:column; gap:8px; margin-top:12px;">
            <label style="display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer;">
              <input type="checkbox" ${sp.folio_markers ? 'checked' : ''} onchange="msEngSet('folio_markers', this.checked)">
              <span>إثبات فواصل اللوحات داخل المتن المحقّق (مثل <code>[1/أ]</code>، <code>[1/ب]</code>)</span>
            </label>
            <label style="display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer;">
              <input type="checkbox" ${sp.modern_punctuation ? 'checked' : ''} onchange="msEngSet('modern_punctuation', this.checked)">
              <span>ضبط الإملاء القياسي الحديث وعلامات الترقيم وتقسيم الفقرات (مع حفظ رسم المصحف للآيات)</span>
            </label>
          </div>`;

      case 6:
        return `
          <div class="mcpe-step-head">
            <h3>6. توزيع نماذج فريق التحقيق</h3>
            <p>التوزيع المعتمد افتراضيًا مضبوط للسرعة والدقة والجودة الرقابية، ويمكنك تعديل أي دور حسب رغبتك.</p>
          </div>
          <div class="mcpe-form-grid">
            <label class="mcpe-field">
              <span>مدير التحقيق والمعتمِد:</span>
              <select class="form-select" onchange="msEngSet('leader_model', this.value)">
                ${STAGE2_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.leader_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
            <label class="mcpe-field">
              <span>مساعد مدير التحقيق:</span>
              <select class="form-select" onchange="msEngSet('assistant_model', this.value)">
                ${STAGE2_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.assistant_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
            <label class="mcpe-field">
              <span>المراقب (مدقق الجودة):</span>
              <select class="form-select" onchange="msEngSet('monitor_model', this.value)">
                ${STAGE2_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.monitor_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
            <label class="mcpe-field">
              <span>الوكلاء المتخصصون (تخريج/تراجم/لغة/موازاة):</span>
              <select class="form-select" onchange="msEngSet('specialist_model', this.value)">
                ${STAGE2_MODELS.map(m => `<option value="${esc(m.id)}" ${sp.specialist_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
              </select>
            </label>
          </div>`;

      case 7: {
        const curAdj = sp.final_adjustments || '';
        return `
          <div class="mcpe-step-head">
            <h3>7. 🎯 الضبط النهائي لمشروع التحقيق (اختياري)</h3>
            <p>هل لديك أي إضافة أو تعليق أو طلب للضبط النهائي لمشروع التحقيق؟</p>
          </div>
          <div class="mcpe-final-box">
            <p class="mcpe-final-lead">
              اكتب ما تريده بحرّية تامة وسيدرجه <strong>مهندس المخطوطات</strong> في موضعه المناسب داخل الفريق:
              إضافة كتب مظان محددة، تعديل ضابط التخريج أو التراجم، إضافة وكيل متخصص لفنّ فرعي، أو تشديد قاعدة قراءة/حاشية معيّنة.
            </p>
            <div class="mcpe-final-chips">
              <button type="button" class="mcpe-final-chip" onclick="msEngAddHint('أضف الكتب التالية إلى مظان التحقيق: ')">📚 إضافة كتب مظان</button>
              <button type="button" class="mcpe-final-chip" onclick="msEngAddHint('عدّل توجيه مدير التحقيق ليراعي: ')">🧭 تعديل توجيه المدير</button>
              <button type="button" class="mcpe-final-chip" onclick="msEngAddHint('أضف وكيلًا متخصصًا في: ')">➕ إضافة وكيل تخصصي</button>
              <button type="button" class="mcpe-final-chip" onclick="msEngAddHint('رموز النسخ الخطية المعتمدة في الهامش هي: ')">🔖 رموز النسخ الخطية</button>
              <button type="button" class="mcpe-final-chip" onclick="msEngAddHint('احذف أو قلّص من الفريق: ')">✂️ حذف/تقليص عنصر</button>
            </div>
            <textarea
              id="msEngFinalAdjInput"
              class="mcpe-final-textarea"
              rows="6"
              placeholder="مثال: أضف كتاب «المغني» و«الشرح الكبير» لمظان الموازاة، واجعل رمز النسخة الأم (أ) والنسخة الثانية (ب)، ولا تترجم للصحابة المشهورين، وزد العناية بضبط أسماء المواضع والبلدان..."
              oninput="msEngSetFinalAdj(this.value)"
            >${esc(curAdj)}</textarea>
            <div class="mcpe-final-foot">
              <span>💡 إن لم يكن لديك تعديل إضافي اترك الحقل فارغًا واضغط «بناء بطاقة العقد التحقيقي والفريق».</span>
              ${curAdj.trim() ? `<button type="button" class="btn-secondary-action" style="padding:4px 10px; font-size:12px;" onclick="msEngSetFinalAdj(''); document.getElementById('msEngFinalAdjInput').value='';">مسح النص</button>` : ''}
            </div>
          </div>`;
      }

      case 8: {
        if (st.compileBusy) {
          const hasAdj = !!(sp.final_adjustments || '').trim();
          return `<div class="mcpe-loading-center">⚙️ ${hasAdj ? 'جارٍ تطبيق طلب الضبط النهائي وإدراجه في مواضعه وتجميع فريق تحقيق المخطوط…' : 'جارٍ تجميع فريق تحقيق المخطوط ومطابقة كتب المظان وبناء بطاقة العقد التحقيقي…'}</div>`;
        }
        if (!st.compiled || !st.compiled.contract_summary) {
          return `<div class="mcpe-loading-center">اضغط «بناء بطاقة العقد التحقيقي» للمعاينة.</div>`;
        }
        const cs = st.compiled.contract_summary;
        const agents = (st.compiled.agent_group && st.compiled.agent_group.agents) || [];
        const stage1 = agents.filter(a => a.stage === 1);
        const stage2 = agents.filter(a => a.stage !== 1);
        return `
          <div class="mcpe-contract-card">
            <div class="mcpe-contract-banner">
              <div>
                <span class="mcpe-badge-ok">📜 بطاقة العقد التحقيقي الموحّد</span>
                <h3>${esc(cs.title)}</h3>
              </div>
              <div class="mcpe-contract-meta">
                <span>👁️ المرحلة 1: ${cs.stage1_count} قراء ومدقق</span>
                <span>🔬 المرحلة 2: ${cs.stage2_count} وكلاء تحقيق</span>
                <span>📚 ${cs.total_books} كتابًا محقّقًا</span>
                ${cs.author_books_count ? `<span>✍️ ${cs.author_books_count} من كتب المؤلف</span>` : ''}
              </div>
            </div>

            <div class="mcpe-contract-grid">
              <div><strong>الفن:</strong> ${esc(cs.discipline_ar)}</div>
              <div><strong>المؤلف:</strong> ${esc(cs.author || 'يُستكشف من النص والببليوغرافيا')}</div>
              <div><strong>السقف الزمني:</strong> ${cs.death_max ? `حتى ${cs.death_max}هـ` : 'شامل لجميع العصور'}</div>
              <div><strong>أدوات التحقيق الحتمية:</strong> موازاة كتب المؤلف ونسبة الكتاب + حاشية المحقق الموثّقة</div>
              <div style="grid-column: 1 / -1;"><strong>التخريج:</strong> ${esc(cs.hadith_rule)}</div>
              <div style="grid-column: 1 / -1;"><strong>التراجم:</strong> ${esc(cs.tarajim_rule)}</div>
              <div style="grid-column: 1 / -1;"><strong>اللغة والحاشية:</strong> ${esc(cs.lugha_rule)} · ${esc(cs.footnote_rule)}</div>
            </div>

            ${(cs.final_adjustments_applied && cs.final_adjustments_applied.length) ? `
              <div class="mcpe-final-applied-card">
                <div class="mcpe-final-applied-head">
                  <strong>✅ تعديلات الضبط النهائي التي أدرجها مهندس المخطوطات:</strong>
                  <button type="button" class="btn-secondary-action" style="padding:3px 10px; font-size:11.5px;" onclick="msEngJump(7)">✏️ تعديل الضبط النهائي</button>
                </div>
                <ul>${cs.final_adjustments_applied.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
              </div>` : `
              <div class="mcpe-final-refine-bar">
                <span>🎯 هل ترغب بإضافة كتاب مظنة أو تعديل ضابط قبل اعتماد الفريق؟</span>
                <button type="button" class="btn-secondary-action" style="padding:4px 12px; font-size:12px;" onclick="msEngJump(7)">+ إضافة ضبط نهائي</button>
              </div>`}

            <div style="margin-top:12px;">
              <div style="font-weight:700; font-size:13px; margin-bottom:6px;">👁️ وكلاء المرحلة الأولى (قراءة اللوحات والمقابلة):</div>
              <div class="mcpe-agents-list">
                ${stage1.map(a => `
                  <div class="mcpe-agent-row">
                    <div><strong>${esc(a.name)}</strong><div style="font-size:11.5px; color:var(--text-muted);">${esc(a.desc)}</div></div>
                    <span class="param-badge" style="direction:ltr;">${esc(a.model)}</span>
                  </div>`).join('')}
              </div>
            </div>

            <div style="margin-top:12px;">
              <div style="font-weight:700; font-size:13px; margin-bottom:6px;">🔬 وكلاء المرحلة الثانية (التحقيق العلمي والموازاة والحواشي):</div>
              <div class="mcpe-agents-list">
                ${stage2.map(a => `
                  <div class="mcpe-agent-row" style="${a.enabled === false ? 'opacity:0.5;' : ''}">
                    <div>
                      <strong>${esc(a.name)}</strong> ${a.enabled === false ? '<span style="color:#b91c1c; font-size:11px;">(معطّل)</span>' : ''}
                      <div style="font-size:11.5px; color:var(--text-muted);">${esc(a.desc)}</div>
                    </div>
                    <div style="display:flex; gap:6px; align-items:center; flex-wrap:wrap;">
                      <span class="param-badge" style="direction:ltr;">${esc(a.model)}</span>
                      ${(a.books && a.books.length) ? `<span class="param-badge">📚 ${a.books.length} كتابًا</span>` : ''}
                    </div>
                  </div>`).join('')}
              </div>
            </div>
          </div>`;
      }
    }
    return '';
  }

  async function msEngProbeAuthor() {
    const auth = (st.spec.author || '').trim();
    if (!auth) {
      if (typeof showToast === 'function') showToast('اكتب اسم المؤلف أولًا للاستطلاع');
      return;
    }
    st.probeBusy = true;
    render();
    try {
      const qs = new URLSearchParams({ author: auth, title: (st.spec.manuscript_title || '').trim() });
      const res = await fetch('/api/projects/manuscript-engineer/author-probe?' + qs.toString());
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر الاستطلاع');
      st.probeResult = data;
    } catch (e) {
      if (typeof showToast === 'function') showToast('تعذر استطلاع كتب المؤلف: ' + (e.message || e));
    } finally {
      st.probeBusy = false;
      render();
    }
  }

  async function msEngCompile() {
    st.step = 8;
    st.compileBusy = true;
    render();
    try {
      const apiKey = (typeof getActiveOpenRouterKey === 'function') ? getActiveOpenRouterKey() : '';
      const res = await fetch('/api/projects/manuscript-engineer/compile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ spec: st.spec, api_key: apiKey }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'تعذر تجميع فريق المخطوط');
      st.compiled = data;
    } catch (e) {
      if (typeof showToast === 'function') showToast('تعذر تجميع فريق المخطوط: ' + (e.message || e));
      st.step = 7;
    } finally {
      st.compileBusy = false;
      render();
    }
  }

  async function msEngFinalize(launchChat) {
    if (!st.compiled) return;
    const { agent_group, project } = st.compiled;
    try {
      // 1) حفظ مجموعة المخطوطات في قاعدة البيانات وتنشيطها في الذاكرة الحية
      const gRes = await fetch('/api/agent-groups', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(agent_group),
      });
      if (!gRes.ok) throw new Error('تعذر حفظ مجموعة تحقيق المخطوطات');

      if (Array.isArray(window.agentGroups)) {
        const ix = window.agentGroups.findIndex(g => g.id === agent_group.id);
        if (ix >= 0) window.agentGroups[ix] = agent_group;
        else window.agentGroups.unshift(agent_group);
      }
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem('almujtahed_ms_active_group', agent_group.id);
      }
      if (typeof renderAgentGroupsList === 'function') renderAgentGroupsList();
      if (typeof populateChatAgentGroupsDropdown === 'function') populateChatAgentGroupsDropdown();

      // 2) حفظ المشروع ضمن المشاريع البحثية أيضًا
      try {
        const listRes = await fetch('/api/projects');
        const listData = await listRes.json().catch(() => ({}));
        const curList = Array.isArray(listData.projects) ? listData.projects : (Array.isArray(listData) ? listData : []);
        const updated = [project, ...curList.filter(p => p && p.id !== project.id)];
        await fetch('/api/projects', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ projects: updated }),
        });
        if (typeof loadProjects === 'function') loadProjects();
      } catch (_pe) {}

      closeManuscriptEngineer();

      if (launchChat) {
        if (typeof showToast === 'function') showToast(`💬 تم حفظ فريق التحقيق «${agent_group.name}» وفتح المحادثة`);
        if (typeof switchTab === 'function') switchTab('chat');
        setTimeout(() => {
          if (typeof selectChatAgentGroup === 'function') selectChatAgentGroup(agent_group.id);
        }, 120);
      } else {
        if (typeof showToast === 'function') showToast(`📜 تم حفظ واعتماد «${agent_group.name}» في تبويب تحقيق المخطوطات`);
        if (typeof switchTab === 'function') switchTab('manuscripts');
        setTimeout(() => {
          if (typeof msLoadGroups === 'function') {
            Promise.resolve(msLoadGroups()).then(() => {
              if (typeof msSetActiveGroup === 'function') msSetActiveGroup(agent_group.id);
            });
          } else if (typeof msSetActiveGroup === 'function') {
            msSetActiveGroup(agent_group.id);
          }
        }, 150);
      }
    } catch (e) {
      if (typeof showToast === 'function') showToast('تعذر حفظ فريق التحقيق: ' + (e.message || e));
    }
  }

  // تعريض الواجهات عالميًا
  window.openManuscriptEngineer = openManuscriptEngineer;
  window.closeManuscriptEngineer = closeManuscriptEngineer;
  window.openLegacyManuscriptsChat = function () {
    if (typeof openProjectPlanningModal === 'function') {
      openProjectPlanningModal('new');
      setTimeout(() => {
        if (typeof chooseArchitectProjectKind === 'function') chooseArchitectProjectKind('manuscripts');
      }, 60);
    }
  };
  window.msEngJump = function (n) {
    if (n === 8) { msEngCompile(); return; }
    st.step = Math.max(1, Math.min(7, Number(n) || 1));
    render();
  };
  window.msEngPrev = function () {
    if (st.step > 1) { st.step -= 1; render(); }
  };
  window.msEngNext = function () {
    if (st.step === 7) { msEngCompile(); return; }
    st.step = Math.min(8, st.step + 1);
    render();
  };
  window.msEngSet = function (k, v, rerender) {
    st.spec[k] = v;
    if (rerender) render();
  };
  window.msEngSetDiscipline = function (d) {
    st.spec.discipline = d;
    if (d === 'tafsir') st.spec.tafsir_level = 'strong';
    if (d === 'aqeedah') st.spec.aqeedah_level = 'strong';
    render();
  };
  window.msEngSetFinalAdj = function (v) {
    st.spec.final_adjustments = String(v || '');
    const btn = document.getElementById('msEngNextBtn');
    if (btn && st.step === 7) {
      btn.textContent = st.spec.final_adjustments.trim()
        ? 'تطبيق الضبط وبناء العقد التحقيقي ⚡'
        : 'بناء بطاقة العقد التحقيقي والفريق ⚡';
    }
  };
  window.msEngAddHint = function (prefix) {
    const el = document.getElementById('msEngFinalAdjInput');
    const cur = (st.spec.final_adjustments || '').trim();
    const next = cur ? `${cur}\n- ${prefix}` : `- ${prefix}`;
    st.spec.final_adjustments = next;
    if (el) { el.value = next; el.focus(); el.selectionStart = el.selectionEnd = next.length; }
    window.msEngSetFinalAdj(next);
  };
  window.msEngProbeAuthor = msEngProbeAuthor;
  window.msEngFinalize = msEngFinalize;
})();
