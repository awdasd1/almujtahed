// =============================================================================
// 🧭 مهندس المشاريع الموحّد عبر MCP (Unified MCP Research Engineer — 1.10.995)
// يجمع بين الوضع الآلي والوضع المخصّص (9 لوحات تتابعية ذكية) + مُجمّع فريق MCP
// ويبقي هندسة المخطوطات وهندسة الأبحاث الحالية مستقلتين كما هما.
// =============================================================================

(function () {
  'use strict';

  const RESEARCH_TYPES = [
    { id: 'fiqh', label: 'فقه', icon: '⚖️', hint: 'مسائل فقهية ومذاهب وأدلة' },
    { id: 'hadith', label: 'حديث', icon: '📜', hint: 'تخريج وعلل وأسانيد وشروح' },
    { id: 'tafsir', label: 'تفسير', icon: '📖', hint: 'مأثور وتحليلي وأحكام قرآن' },
    { id: 'aqidah', label: 'عقيدة', icon: '🕌', hint: 'أصول الاعتقاد والفرق والردود' },
    { id: 'usul', label: 'أصول فقه', icon: '🏛️', hint: 'قواعد استنباط ومدارس أصولية' },
    { id: 'qawaid', label: 'قواعد وفروق وأشباه ونظائر ومقاصد', icon: '🧩', hint: 'قواعد كلية وفروق ومقاصد' },
    { id: 'lugha', label: 'لغة وأدب', icon: '🖋️', hint: 'معاجم وغريب ونحو وبلاغة وأدب ومعلقات وتراجم شعراء' },
    { id: 'tarikh', label: 'تاريخ', icon: '🕰️', hint: 'سيرة وتراجم وطبقات وحوليات' },
    { id: 'fatawa', label: 'فتاوى', icon: '📋', hint: 'نوازل وتكييف فقهي وفتاوى' },
    { id: 'custom', label: 'مخصّص', icon: '✨', hint: 'تحديد حر أو جمع عدة فنون' },
  ];

  const TIME_SCOPES = [
    { id: 'heritage_1000', label: 'تراثي أصيل (قبل 1000هـ)', death_max: 1000, desc: 'الأمهات المتقدمة والوسيطة حتى القرن العاشر الهجري' },
    { id: 'heritage_1300', label: 'تراثي شامل (قبل 1300هـ)', death_max: 1300, desc: 'جميع كتب التراث وحواشيه قبل عام 1300هـ' },
    { id: 'contemporary', label: 'معاصر (بعد 1300هـ)', death_max: null, desc: 'الكتب والدراسات والقرارات المعاصرة بعد 1300هـ' },
    { id: 'all', label: 'عام (جميع الأزمنة)', death_max: null, desc: 'مفتوح على جميع العصور دون قيد زمني' },
    { id: 'custom', label: 'مخصّص (نطاق سنة وفاة: من — إلى)', death_max: null, desc: 'حصر الكتب في مؤلفين توفوا ضمن النطاق المحدد (مثل 500 إلى 600هـ، أو حتى سنة معينة)' },
  ];

  const DOMAIN_OPTIONS_MAP = {
    fiqh: {
      title: 'المذاهب الفقهية المستهدفة',
      subtitle: 'اختر مذهبًا أو أكثر أو «مقارن» ليُبنى لكل مذهب وكيل مستقل بكتبه المحققة',
      multi: true,
      options: [
        { id: 'salaf', label: 'فقه السلف (الصحابة والتابعين)', desc: 'المصنفات والموطأ والأوسط والاستذكار' },
        { id: 'hanafi', label: 'حنفي', desc: 'الأصل والمبسوط والبدائع والهداية وفتح القدير والبحر الرائق' },
        { id: 'maliki', label: 'مالكي', desc: 'المدونة والتمهيد والاستذكار والذخيرة ومواهب الجليل' },
        { id: 'shafii', label: 'شافعي', desc: 'الأم والحاوي والمهذب والروضة والتحفة والمغني' },
        { id: 'hanbali', label: 'حنبلي', desc: 'المغني والفروع والإنصاف والإقناع' },
        { id: 'zahiri', label: 'ظاهري', desc: 'المحلى لابن حزم ومراتب الإجماع' },
        { id: 'comparative', label: 'مقارن (جميع المذاهب + السلف + الخلاف)', desc: 'يشمل السلف والمذاهب الخمسة وأسباب الخلاف والإجماع' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة فقهية موسوعية بينية عابرة للعلوم', desc: 'مصفوفة المذاهب والأقوال بالوفيات + ربط بالأصول والقواعد والمقاصد + تقاطع مع الحديث والتفسير واللغة والتاريخ' },
        { id: 'custom', label: 'مخصّص', desc: 'تحديد مقارنة بين مذهبين أو مدرسة بعينها' },
      ],
    },
    hadith: {
      title: 'مسار الدراسة الحديثية (بروح المحدث الكلاسيكي)',
      subtitle: 'حدّد وكلاء الحديث التخصصيين — يُفصل المشروع الحديثي تمامًا عن القالب الفقهي المذهبي',
      multi: true,
      options: [
        { id: 'takhrij', label: 'تخريج وجمع الطرق والأطراف (تحفة الأشراف والدواوين)', desc: 'بناء شجرة الطرق وتحديد المدار وفروق الألفاظ من الأصول' },
        { id: 'rijal', label: 'رجال الأسانيد والجرح والتعديل', desc: 'تقريب التهذيب، تهذيب الكمال، ميزان الاعتدال، الكامل لابن عدي، التاريخ الكبير' },
        { id: 'ilal', label: 'العلل الخفية والتدليس والشذوذ', desc: 'علل الدارقطني، علل ابن أبي حاتم، العلل لأحمد والترمذي، طبقات المدلسين' },
        { id: 'turuq', label: 'الاعتبار والمتابعات والشواهد والتخريج التطبيقي', desc: 'التلخيص الحبير، نصب الراية، البدر المنير، فتح الباري، شرح النووي' },
        { id: 'mustalah', label: 'المصطلح والضوابط الحاكمة للحكم', desc: 'مقدمة ابن الصلاح، تدريب الراوي، فتح المغيث، نزهة النظر، الكفاية' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة حديثية موسوعية عابرة للعلوم', desc: 'بوصلة المدار وفروق الألفاظ ونقد الرجال بالوفيات + غريب الحديث + فقه الحديث وتقاطعه مع التفسير والأصول والتاريخ' },
        { id: 'custom', label: 'مخصّص', desc: 'توجيه حديثي خاص' },
      ],
    },
    tafsir: {
      title: 'اتجاه الدراسة التفسيرية',
      subtitle: 'اختر منهج التفسير المستهدف للآيات ومظانّه',
      multi: true,
      options: [
        { id: 'mathur', label: 'التفسير بالمأثور (الصحابة والتابعون)', desc: 'الطبري وابن كثير والبغوي والدر المنثور' },
        { id: 'analytical', label: 'التفسير التحليلي والبلاغي', desc: 'التحرير والتنوير والبحر المحيط والرازي' },
        { id: 'ahkam', label: 'تفسير آيات الأحكام', desc: 'القرطبي والجصاص وابن العربي' },
        { id: 'ulum', label: 'علوم القرآن (القراءات وأسباب النزول والنسخ)', desc: 'توثيق أسباب النزول وتوجيه القراءات' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة تفسيرية موسوعية عابرة للعلوم السبعة', desc: 'بانوراما الآية عبر التفسير والقراءات والإعراب وأحكام القرآن والفقه والعقيدة والأصول والحديث واللغة والأدب بوفيات المؤلفين' },
        { id: 'custom', label: 'مخصّص', desc: 'تحديد مفسّرين أو محور معيّن' },
      ],
    },
    aqidah: {
      title: 'محور البحث العقدي',
      subtitle: 'حدّد مسار التأصيل العقدي والمقارنة',
      multi: true,
      options: [
        { id: 'salaf_aqidah', label: 'أصول الاعتقاد ومذهب السلف', desc: 'كتب السنة والاعتقاد المسندة والمحققين' },
        { id: 'asma_sifat', label: 'الأسماء والصفات والألوهية', desc: 'التأصيل النقلي والعقلي الموثق' },
        { id: 'sects', label: 'المقالات والفِرَق والردود', desc: 'توثيق أقوال الفرق ومناقشتها علميًا' },
        { id: 'comparative', label: 'مقارن بين المدارس الكلامية والسلفية', desc: 'تحرير محل النزاع والمآخذ العقدية' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة عقدية موسوعية وتتبّع تاريخي عابر للعلوم', desc: 'خريطة المسألة العقدية من كتب السلف المسندة إلى المقالات والردود + الجذر اللغوي + الشواهد القرآنية والحديثية والتاريخية' },
        { id: 'custom', label: 'مخصّص', desc: 'توجيه عقدي خاص' },
      ],
    },
    usul: {
      title: 'المدرسة والمنهج الأصولي',
      subtitle: 'حدّد المدارس الأصولية وربط القاعدة بالفروع',
      multi: true,
      options: [
        { id: 'jumhur', label: 'طريقة الجمهور (المتكلمين)', desc: 'الشافعية والمالكية والحنابلة' },
        { id: 'hanafiyyah', label: 'طريقة الحنفية (الفقهاء)', desc: 'أصول السرخسي والبزدوي وتيسير التحرير' },
        { id: 'comparative', label: 'مقارن مع ثمرة الخلاف وتخريج الفروع', desc: 'تحرير المسألة الأصولية وأثرها الفقهي' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة أصولية موسوعية (الأصل والفرع واللغة والمقاصد)', desc: 'جسر الأصل والفرع بين المتكلمين والحنفية + تخريج الفروع الفقهية + الجذر الدلالي وتقاطعه مع المنطق والتفسير' },
        { id: 'custom', label: 'مخصّص', desc: 'تحديد مدرسة أو مصنّف أصولي' },
      ],
    },
    qawaid: {
      title: 'محور القواعد والفروق والمقاصد',
      subtitle: 'اختر التركيز المنهجي للبحث',
      multi: true,
      options: [
        { id: 'qawaid_kubra', label: 'القواعد الفقهية والضوابط', desc: 'صياغة القاعدة وتأصيلها واستثناءاتها' },
        { id: 'furuq', label: 'الفروق والأشباه والنظائر', desc: 'الفروق للقرافي والأشباه لابن نجيم والسيوطي' },
        { id: 'maqasid', label: 'المقاصد الشرعية والمصالح', desc: 'الموافقات للشاطبي وقواعد الأحكام للعز' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة موسوعية للقاعدة وتطبيقاتها عبر المذاهب والأصول', desc: 'تتبّع نشأة القاعدة وتفريعاتها واستثناءاتها عبر المذاهب الأربعة والأصول والمقاصد' },
        { id: 'custom', label: 'مخصّص', desc: 'تحديد قاعدة أو مقصد معيّن' },
      ],
    },
    lugha: {
      title: 'مسار الدراسة اللغوية',
      subtitle: 'حدّد مجالات اللغة والأدب والشعر المستهدفة',
      multi: true,
      options: [
        { id: 'lexicon', label: 'المعاجم وتقطيع الجذور والغريب', desc: 'لسان العرب والمصباح والنهاية والمقاييس والعين' },
        { id: 'adab', label: 'الأدب والشعر والمعلقات وشروحها', desc: 'الأشعار والدواوين والمعلقات وشروحها (الزوزني، ابن الأنباري، التبريزي، الشيباني) وأبرز كتب الأدب والشواهد (البيان والتبيين، الكامل، العقد الفريد، خزانة الأدب، العمدة)' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة موسوعية بينية عابرة للعلوم (9 مباحث)', desc: 'مسح شامل لبيت شعري أو نص مفرد عبر الدواوين والمعاجم والنحو والبلاغة والفقه والحديث والتفسير والبلدان والنبات والطب والتاريخ (بأدوات بانوراما الشاهد وأطلس الجذر ورادار التقاطع)' },
        { id: 'poets_tabaqat', label: 'تراجم الشعراء وطبقاتهم', desc: 'في البحوث المطوّلة: التعريف بالشاعر (نسبه، مولده، طبقته، أهم أحداث حياته، سنة ومكان وفاته) من طبقات فحول الشعراء والشعر والشعراء ومعجم الشعراء ومعجم الأدباء' },
        { id: 'nahw', label: 'النحو والصرف والتوجيه الإعرابي', desc: 'أمهات النحو وشواهد العرب (سيبويه، الخصائص، مغني اللبيب، ابن عقيل، همع الهوامع)' },
        { id: 'balagha', label: 'البلاغة والبيان والفروق اللغوية', desc: 'المعاني والبيان والفروق (دلائل الإعجاز، أسرار البلاغة، الإيضاح، الصناعتين، الفروق للعسكري)' },
        { id: 'custom', label: 'مخصّص', desc: 'تحديد مبحث لغوي أو أدبي خاص' },
      ],
    },
    tarikh: {
      title: 'مجال الدراسة التاريخية',
      subtitle: 'اختر المحور التاريخي والتحقيقي',
      multi: true,
      options: [
        { id: 'sirah', label: 'السيرة النبوية والمغازي', desc: 'مصادر السيرة المسندة والمحققة' },
        { id: 'tarajim', label: 'التراجم والطبقات والأعلام', desc: 'سير أعلام النبلاء والطبقات وتاريخ الإسلام' },
        { id: 'annals', label: 'الحوليات والوقائع والتحقق الزمني', desc: 'تتبع الحوادث والسنوات ومقارنة الروايات' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة تاريخية حولية وجغرافية موسوعية', desc: 'مثلث التثبّت الحولي (المعاصر قبل المتأخر) + السيرة والطبقات + الجغرافيا والبلدان ونقد الإخباريين' },
        { id: 'custom', label: 'مخصّص', desc: 'حقبة أو قضية تاريخية محددة' },
      ],
    },
    fatawa: {
      title: 'مسار الفتاوى والنوازل',
      subtitle: 'حدّد طبيعة الفتوى والتخريج الفقهي',
      multi: true,
      options: [
        { id: 'nawazil', label: 'نوازل معاصرة وتكييف فقهي', desc: 'التصوير الدقيق والتكييف والتخريج على الأصول' },
        { id: 'madhhab_fatwa', label: 'فتوى مذهبية على المعتمد', desc: 'المعتمد في المذهب وكتب الفتاوى' },
        { id: 'majami', label: 'مقارنة قرارات المجامع الفقهية', desc: 'ربط التأصيل التراثي بقرارات المجامع' },
        { id: 'interdisciplinary_encyclopedic', label: '🌟 دراسة نازلة موسوعية بينية (تكييف + مقاصد + واقع علمي)', desc: 'مصفوفة المذاهب + جسر الأصول والقواعد والمقاصد + رادار التقاطع الطبي/الاقتصادي/التاريخي' },
        { id: 'custom', label: 'مخصّص', desc: 'توجيه خاص بالفتوى' },
      ],
    },
    custom: {
      title: 'التفصيل التخصصي للبحث المخصّص',
      subtitle: 'حدّد المدارس أو المحاور أو الزوايا العلمية التي تريد تغطيتها',
      multi: true,
      options: [
        { id: 'comparative', label: 'منهج مقارن شامل بين الاتجاهات', desc: 'عرض وتحرير وموازنة علمية شاملة' },
        { id: 'custom', label: 'تخصيص حر (اكتب أدناه)', desc: 'توجيه خاص يجمع بين الفنون المطلوبة' },
      ],
    },
  };

  const AUX_SCIENCES = [
    { id: 'lugha', label: 'لغة (غريب وشواهد)', icon: '🖋️' },
    { id: 'takhrij', label: 'تخريج', icon: '📚' },
    { id: 'takhrij_grading', label: 'تخريج وبيان درجة الأحاديث والآثار', icon: '🎯' },
    { id: 'usul', label: 'أصول فقه', icon: '🏛️' },
    { id: 'qawaid', label: 'قواعد وفروق وأشباه ونظائر ومقاصد', icon: '🧩' },
    { id: 'none', label: 'بدون علوم مساعدة', icon: '🚫' },
    { id: 'custom', label: 'مخصّص', icon: '✨' },
  ];

  const PRESETS = [
    {
      id: 'fiqh_comp',
      label: '⚖️ بحث فقهي مقارن محكّم',
      desc: 'تراثي ≤1000هـ · السلف + المذاهب الخمسة + حديث بدرجة + لغة + ترجيح + متن وحواشٍ',
      spec: {
        research_type: 'fiqh', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'balanced',
        domain_options: ['comparative'], aux_sciences: ['lugha', 'takhrij_grading', 'usul'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'footnotes',
      },
    },
    {
      id: 'hadith_ilal',
      label: '📜 دراسة حديثية (تخريج وعلل)',
      desc: 'تراثي ≤1000هـ · الصحيحان والتسعة والعلل والشروح + لغة + ترجيح + متن وحواشٍ',
      spec: {
        research_type: 'hadith', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'balanced',
        domain_options: ['takhrij', 'ilal', 'shuruh'], aux_sciences: ['lugha'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'footnotes',
      },
    },
    {
      id: 'tafsir_full',
      label: '📖 دراسة تفسيرية تحليلية',
      desc: 'تراثي ≤1300هـ · مأثور + تحليلي + أحكام + لغة + تخريج + متن وحواشٍ',
      spec: {
        research_type: 'tafsir', time_scope: 'heritage_1300', death_max: 1300, depth: 'detailed', pace: 'balanced',
        domain_options: ['mathur', 'analytical', 'ahkam'], aux_sciences: ['lugha', 'takhrij_grading'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'footnotes',
      },
    },
    {
      id: 'fatwa_nawazil',
      label: '📋 تحرير نازلة وفتوى معاصرة',
      desc: 'عام (كل الأزمنة) · نوازل وتكييف + قواعد ومقاصد + أصول + سردي منسّق',
      spec: {
        research_type: 'fatawa', time_scope: 'all', death_max: null, depth: 'medium', pace: 'fast',
        domain_options: ['nawazil', 'majami'], aux_sciences: ['qawaid', 'usul'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'narrative',
      },
    },
    {
      id: 'lugha_adab_full',
      label: '🖋️ دراسة لغوية وأدبية وشعرية محكّمة',
      desc: 'تراثي ≤1300هـ · معاجم + أدب ومعلقات وشروحها + تراجم الشعراء وطبقاتهم + نحو وبلاغة + متن وحواشٍ',
      spec: {
        research_type: 'lugha', time_scope: 'heritage_1300', death_max: 1300, depth: 'detailed', pace: 'balanced',
        domain_options: ['lexicon', 'adab', 'poets_tabaqat', 'nahw', 'balagha'], aux_sciences: ['none'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'footnotes',
      },
    },
    {
      id: 'encyclopedic_verse_study',
      label: '🌟 دراسة موسوعية بينية لشاهد شعري أو نص (9 مباحث)',
      desc: 'تراثي ≤1300هـ · بانوراما 7 علوم + أطلس الجذر + رادار التقاطع + إخراج أكاديمي محكّم بالجداول',
      spec: {
        research_type: 'lugha', time_scope: 'heritage_1300', death_max: 1300, depth: 'detailed', pace: 'deep',
        domain_options: ['lexicon', 'adab', 'interdisciplinary_encyclopedic', 'nahw', 'balagha'], aux_sciences: ['takhrij_grading'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_fiqh',
      label: '⚖️ دراسة فقهية مقارنة موسوعية محكّمة',
      desc: 'تراثي ≤1000هـ · مصفوفة السلف والمذاهب الخمسة بالوفيات + أصول وقواعد + حديث بدرجة + إخراج محكّم بالجداول',
      spec: {
        research_type: 'fiqh', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'deep',
        domain_options: ['comparative', 'interdisciplinary_encyclopedic'], aux_sciences: ['lugha', 'takhrij_grading', 'usul', 'qawaid'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_tafsir',
      label: '📖 دراسة تفسيرية موسوعية عابرة للعلوم السبعة',
      desc: 'تراثي ≤1300هـ · بانوراما الآية (تفسير + قراءات + أحكام + عقيدة + أصول + حديث + لغة) + إخراج محكّم بالجداول',
      spec: {
        research_type: 'tafsir', time_scope: 'heritage_1300', death_max: 1300, depth: 'detailed', pace: 'deep',
        domain_options: ['mathur', 'analytical', 'ahkam', 'ulum', 'interdisciplinary_encyclopedic'], aux_sciences: ['lugha', 'takhrij_grading'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_aqidah',
      label: '🕌 دراسة عقدية موسوعية وتتبّع تاريخي للفرق',
      desc: 'تراثي ≤1000هـ · خريطة المسألة العقدية (كتب السلف المسندة + المحققون + المقالات والردود) + إخراج محكّم بالجداول',
      spec: {
        research_type: 'aqidah', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'deep',
        domain_options: ['salaf_aqidah', 'sects', 'comparative', 'interdisciplinary_encyclopedic'], aux_sciences: ['lugha', 'takhrij_grading'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_usul_qawaid',
      label: '🏛️ دراسة أصولية ومقاصدية موسوعية (الأصل والفرع)',
      desc: 'تراثي ≤1000هـ · جسر الأصل والفرع بين المتكلمين والحنفية + تخريج الفروع التطبيقية + إخراج محكّم بالجداول',
      spec: {
        research_type: 'usul', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'deep',
        domain_options: ['jumhur', 'hanafiyyah', 'comparative', 'interdisciplinary_encyclopedic'], aux_sciences: ['qawaid', 'lugha'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_hadith',
      label: '📜 دراسة حديثية موسوعية (المدار + فروق الألفاظ + العلل)',
      desc: 'تراثي ≤1000هـ · بوصلة المدار والرجال + العلل والتدليس + فقه الحديث والغريب + إخراج محكّم بالجداول',
      spec: {
        research_type: 'hadith', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'deep',
        domain_options: ['takhrij', 'rijal', 'ilal', 'turuq', 'interdisciplinary_encyclopedic'], aux_sciences: ['lugha'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
    {
      id: 'encyclopedic_tarikh',
      label: '🕰️ دراسة تاريخية حولية وجغرافية موسوعية',
      desc: 'تراثي ≤1000هـ · مثلث التثبت الحولي (المعاصر قبل المتأخر + الطبقات + البلدان والجغرافيا) + إخراج محكّم بالجداول',
      spec: {
        research_type: 'tarikh', time_scope: 'heritage_1000', death_max: 1000, depth: 'detailed', pace: 'deep',
        domain_options: ['sirah', 'tarajim', 'annals', 'interdisciplinary_encyclopedic'], aux_sciences: ['lugha'],
        allow_tarjih: true, issue_mode: 'specific', output_format: 'academic_refereed',
      },
    },
  ];

  const WIZARD_STEPS = [
    { id: 1, short: 'نوع البحث' },
    { id: 2, short: 'الحد الزمني' },
    { id: 3, short: 'السعة والوتيرة' },
    { id: 4, short: 'التصنيف الذكي' },
    { id: 5, short: 'العلوم المساعدة' },
    { id: 6, short: 'الترجيح' },
    { id: 7, short: 'المقارنة المرجعية' },
    { id: 8, short: 'المقارنة النقدية' },
    { id: 9, short: 'مسائل البحث' },
    { id: 10, short: 'الإخراج' },
    { id: 11, short: 'الضبط النهائي' },
    { id: 12, short: 'العقد البحثي' },
  ];

  const ENGINEER_ARCHITECT_MODELS = [
    { id: '~anthropic/claude-sonnet-latest', label: 'Claude Sonnet 5.5 — موصى به للتراث والإبداع البحثي' },
    { id: 'google/gemini-4-neon', label: 'Gemini 4 Neon — سياق 1M وتفكير عميق وسريع' },
    { id: 'openai/gpt-5', label: 'GPT-5 — تحليل عميق وتخطيط موسّع' },
    { id: 'google/gemini-3.8-flash', label: 'Gemini 3.8 Flash — فائق السرعة' },
  ];

  const COMPARISON_AGENT_MODELS = [
    { id: 'google/gemini-4-neon', label: 'Gemini 4 Neon — موصى به (سياق 1M · عربي تراثي · دقيق وسريع)', ctx: '1,048,576 توكن' },
    { id: '~anthropic/claude-sonnet-latest', label: 'Claude Sonnet 5.5 (سياق 200K · عمق نقدي تراثي)', ctx: '200,000 توكن' },
    { id: 'google/gemini-3.8-flash', label: 'Gemini 3.8 Flash (سياق 1M · فائق السرعة)', ctx: '1,048,576 توكن' },
    { id: 'openai/gpt-5', label: 'GPT-5 (سياق 1M · استدلال عميق)', ctx: '1,000,000 توكن' },
  ];

  let _catalogCache = null;
  let _userDocsCache = [];
  let _uploadPollTimer = null;

  function freshState() {
    return {
      mode: 'select', // 'select' | 'auto' | 'custom'
      step: 1,
      autoMessages: [],
      autoBusy: false,
      autoCreative: null,
      autoBenchOpen: true,
      autoBenchTarget: 'reference_benchmark', // 'reference_benchmark' | 'critical_comparison'
      compiled: null,
      compileBusy: false,
      briefBusy: false,
      shamelaSearchQ: '',
      critShamelaSearchQ: '',
      issueBookSearchQ: '',
      issueAnchorInput: '',
      issueSubInput: '',
      tavilyInput: '',
      critTavilyInput: '',
      userDocTitleInput: '',
      critUserDocTitleInput: '',
      uploadingDocId: null,
      uploadProgressText: '',
      uploadTarget: 'reference_benchmark',
      spec: {
        title: '',
        engineer_model: '~anthropic/claude-sonnet-latest',
        research_type: 'fiqh',
        research_type_custom: '',
        time_scope: 'heritage_1000',
        death_min: null,
        death_max: 1000,
        event_year_min: null,
        event_year_max: null,
        depth: 'detailed',
        pace: 'balanced',
        execution_mode: 'unified_mcp',
        pre_research_plan: true,
        silent_pre_critic: true,
        domain_options: ['comparative'],
        domain_custom: '',
        aux_sciences: ['lugha', 'takhrij_grading'],
        aux_custom: '',
        allow_tarjih: true,
        reference_benchmark: {
          mode: 'auto', // 'auto' | 'custom' | 'none'
          internal_shamela: [],
          external_tavily: [],
          user_docs: [],
        },
        critical_comparison: {
          none: true,
          internal_shamela: [],
          external_tavily: [],
          user_docs: [],
        },
        comparison_agents: {
          reference_benchmark_agent: {
            model: 'google/gemini-4-neon',
            thinking: 'medium',
            context_tokens: 1048576,
          },
          critical_comparison_agent: {
            model: 'google/gemini-4-neon',
            thinking: 'high',
            context_tokens: 1048576,
          },
        },
        issue_mode: 'general',
        issue_title: '',
        issue_briefing: null,
        output_format: 'footnotes',
        final_adjustments: '',
      },
    };
  }

  let st = freshState();

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  async function ensureBooksCatalog() {
    if (Array.isArray(_catalogCache) && _catalogCache.length) return _catalogCache;
    try {
      const r = await fetch('/api/books');
      if (r.ok) _catalogCache = await r.json();
    } catch (_) { _catalogCache = []; }
    return _catalogCache || [];
  }

  async function refreshUserDocs() {
    try {
      const r = await fetch('/api/projects/mcp-engineer/user-docs');
      if (r.ok) {
        const d = await r.json();
        _userDocsCache = d.documents || [];
      }
    } catch (_) { _userDocsCache = []; }
    return _userDocsCache;
  }

  function openMcpResearchEngineer(initialMode = 'select') {
    if (_uploadPollTimer) { clearInterval(_uploadPollTimer); _uploadPollTimer = null; }
    st = freshState();
    st.mode = initialMode || 'select';
    const modal = document.getElementById('mcpEngineerModal');
    if (!modal) return;
    modal.style.display = 'flex';
    renderMcpEngineer();
    refreshUserDocs();
  }

  function closeMcpResearchEngineer() {
    if (_uploadPollTimer) { clearInterval(_uploadPollTimer); _uploadPollTimer = null; }
    if (typeof _closeMcpeModelPicker === 'function') _closeMcpeModelPicker();
    const modal = document.getElementById('mcpEngineerModal');
    if (modal) modal.style.display = 'none';
  }

  function openLegacyResearchArchitect() {
    openMcpResearchEngineer('select');
  }

  function openManuscriptsArchitect() {
    if (typeof window.openManuscriptEngineer === 'function') {
      window.openManuscriptEngineer();
      return;
    }
    if (typeof openProjectPlanningModal === 'function') {
      openProjectPlanningModal('new');
      setTimeout(() => {
        if (typeof chooseArchitectProjectKind === 'function') chooseArchitectProjectKind('manuscripts');
      }, 60);
    }
  }

  function applyPreset(presetId) {
    const p = PRESETS.find(x => x.id === presetId);
    if (!p) return;
    st.spec = Object.assign(freshState().spec, JSON.parse(JSON.stringify(p.spec)));
    st.mode = 'custom';
    st.step = 9; // يقفز مباشرة لتحديد المسألة أو المراجعة مع إمكانية العودة لأي لوحة
    renderMcpEngineer();
    if (typeof showToast === 'function') showToast(`تم تطبيق قالب «${p.label}» — يمكنك تعديل أي لوحة أو كتابة المسألة مباشرة`, 3500);
  }

  function _ensureDualCompBuckets() {
    if (!st.spec.reference_benchmark || typeof st.spec.reference_benchmark !== 'object') {
      st.spec.reference_benchmark = { mode: 'auto', internal_shamela: [], external_tavily: [], user_docs: [] };
    }
    if (!st.spec.critical_comparison || typeof st.spec.critical_comparison !== 'object') {
      st.spec.critical_comparison = { none: true, internal_shamela: [], external_tavily: [], user_docs: [] };
    }
    for (const k of ['internal_shamela', 'external_tavily', 'user_docs']) {
      if (!Array.isArray(st.spec.reference_benchmark[k])) st.spec.reference_benchmark[k] = [];
      if (!Array.isArray(st.spec.critical_comparison[k])) st.spec.critical_comparison[k] = [];
    }
    if (!st.spec.comparison_agents || typeof st.spec.comparison_agents !== 'object') {
      st.spec.comparison_agents = {};
    }
    if (!st.spec.comparison_agents.reference_benchmark_agent) {
      st.spec.comparison_agents.reference_benchmark_agent = { model: 'google/gemini-4-neon', thinking: 'medium', context_tokens: 1048576 };
    }
    if (!st.spec.comparison_agents.critical_comparison_agent) {
      st.spec.comparison_agents.critical_comparison_agent = { model: 'google/gemini-4-neon', thinking: 'high', context_tokens: 1048576 };
    }
    if (!st.spec.engineer_model) {
      st.spec.engineer_model = '~anthropic/claude-sonnet-latest';
    }
  }

  function _renderEngineerModelBar() {
    _ensureDualCompBuckets();
    return `
      <div class="mcpe-eng-model-bar">
        <span>🧠 <strong>نموذج مهندس المشروع الإبداعي</strong> (ذاكرة تراثية وإبداعية لترشيح المؤلفات الخاصة والنصوص المتقاطعة):</span>
        <select class="mcpe-mode-sel" style="min-width:260px;" onchange="mcpEngSetField('engineer_model', this.value, false)">
          ${ENGINEER_ARCHITECT_MODELS.map(m => `<option value="${esc(m.id)}" ${st.spec.engineer_model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
        </select>
      </div>`;
  }

  function _renderComparisonAgentStrip(agentKey) {
    _ensureDualCompBuckets();
    const isRef = agentKey === 'reference_benchmark_agent';
    const ag = st.spec.comparison_agents[agentKey];
    const mInfo = COMPARISON_AGENT_MODELS.find(x => x.id === ag.model) || COMPARISON_AGENT_MODELS[0];
    return `
      <div class="mcpe-comp-agent-strip ${isRef ? 'is-ref' : 'is-crit'}">
        <div class="mcpe-comp-agent-head">
          <strong>${isRef ? '📐 وكيل المقارنة المرجعية المختص (مهندس القدوة والبنش مارك)' : '⚖️ وكيل المقارنة النقدية المختص (المحكّم المقارِن بعد اكتمال البحث)'}</strong>
          <span class="mcpe-count-badge">سياق: ${esc(mInfo.ctx)}</span>
        </div>
        <div class="mcpe-comp-agent-controls">
          <label>
            <span>النموذج المرشّح:</span>
            <select class="mcpe-mode-sel" onchange="mcpEngSetCompAgent('${agentKey}', 'model', this.value)">
              ${COMPARISON_AGENT_MODELS.map(m => `<option value="${esc(m.id)}" ${ag.model === m.id ? 'selected' : ''}>${esc(m.label)}</option>`).join('')}
            </select>
          </label>
          <label>
            <span>درجة التفكير:</span>
            <select class="mcpe-mode-sel" onchange="mcpEngSetCompAgent('${agentKey}', 'thinking', this.value)">
              <option value="high" ${ag.thinking === 'high' ? 'selected' : ''}>عالٍ (موصى به لدقة الملاحظة)</option>
              <option value="medium" ${ag.thinking === 'medium' ? 'selected' : ''}>متوسط (توازن دقة وسرعة)</option>
              <option value="low" ${ag.thinking === 'low' ? 'selected' : ''}>منخفض (سريع)</option>
            </select>
          </label>
        </div>
      </div>`;
  }

  function _renderCreativeSuggestionsCard(cr) {
    if (!cr || typeof cr !== 'object') return '';
    const monos = Array.isArray(cr.special_monographs) ? cr.special_monographs : [];
    const exts = Array.isArray(cr.external_cross_texts) ? cr.external_cross_texts : [];
    const benchs = Array.isArray(cr.recommended_benchmarks) ? cr.recommended_benchmarks : [];
    const insights = Array.isArray(cr.creative_insights) ? cr.creative_insights : [];
    if (!monos.length && !exts.length && !benchs.length && !insights.length) return '';

    return `
      <div class="mcpe-creative-card">
        <div class="mcpe-creative-head">
          <strong>💡 تفطّنات واقتراحات مهندس المشروع الإبداعية (بضغطة واحدة)</strong>
          <small>رصدها المهندس التراثي من ذاكرته العلمية وفحصها حيًّا في فهرس الشاملة بلا قيد زمني</small>
        </div>

        ${monos.length ? `
          <div class="mcpe-creative-sec">
            <div class="mcpe-creative-sec-title">📚 مؤلفات ورسائل مفردة خاصة بالمسألة (ولو معاصرة خارج سقف الوفاة):</div>
            <div class="mcpe-creative-list">
              ${monos.map(b => `
                <div class="mcpe-creative-item">
                  <div class="mcpe-creative-info">
                    <strong>${b.in_shamela ? `#${b.id} ` : ''}${esc(b.title || '')}</strong>
                    ${b.author ? `<span class="mcpe-ib-meta">— ${esc(b.author)}${b.death ? ` (ت ${b.death}هـ)` : ''}</span>` : ''}
                    ${b.why ? `<div class="mcpe-ib-reason">${esc(b.why)}</div>` : ''}
                  </div>
                  <div class="mcpe-creative-btns">
                    ${b.in_shamela ? `
                      <button type="button" class="mcpe-chip-btn" onclick="mcpEngAddDualShamelaBook('critical_comparison', ${b.id}, '${esc(b.title || '').replace(/'/g, "\\'")}')">+ للمقارنة النقدية ⚖️</button>
                      <button type="button" class="mcpe-chip-btn" onclick="mcpEngAddDualShamelaBook('reference_benchmark', ${b.id}, '${esc(b.title || '').replace(/'/g, "\\'")}')">+ كبنش مارك 📐</button>
                    ` : `
                      <button type="button" class="mcpe-chip-btn" onclick="mcpEngQuickAddTavily('critical_comparison', '${esc((b.title || '') + (b.author ? ' ' + b.author : '')).replace(/'/g, "\\'")}')">+ مقارنة خارجية تافيلي 🌐</button>
                    `}
                  </div>
                </div>
              `).join('')}
            </div>
          </div>` : ''}

        ${exts.length ? `
          <div class="mcpe-creative-sec">
            <div class="mcpe-creative-sec-title">🌐 نصوص ومصادر خارجية متقاطعة يستدعيها التراث (عبر تافيلي):</div>
            <div class="mcpe-creative-list">
              ${exts.map(e => {
                const q = String(e.query || e.title || '').trim();
                return `
                  <div class="mcpe-creative-item">
                    <div class="mcpe-creative-info">
                      <strong>${esc(e.title || q)}</strong>
                      ${e.why ? `<div class="mcpe-ib-reason">${esc(e.why)}</div>` : ''}
                    </div>
                    <div class="mcpe-creative-btns">
                      <button type="button" class="mcpe-chip-btn" onclick="mcpEngQuickAddTavily('critical_comparison', '${esc(q).replace(/'/g, "\\'")}')">+ للمقارنة النقدية 🌐</button>
                      <button type="button" class="mcpe-chip-btn" onclick="mcpEngQuickAddTavily('reference_benchmark', '${esc(q).replace(/'/g, "\\'")}')">+ كبنش مارك 📐</button>
                    </div>
                  </div>`;
              }).join('')}
            </div>
          </div>` : ''}

        ${benchs.length ? `
          <div class="mcpe-creative-sec">
            <div class="mcpe-creative-sec-title">📐 مرشّحات القدوة (Benchmark) الأجود لضبط خطة هذا البحث واستيعابه:</div>
            <div class="mcpe-creative-list">
              ${benchs.map(b => `
                <div class="mcpe-creative-item">
                  <div class="mcpe-creative-info">
                    <strong>${b.in_shamela ? `#${b.id} ` : ''}${esc(b.title || '')}</strong>
                    ${b.author ? `<span class="mcpe-ib-meta">— ${esc(b.author)}</span>` : ''}
                    ${b.why ? `<div class="mcpe-ib-reason">${esc(b.why)}</div>` : ''}
                  </div>
                  <div class="mcpe-creative-btns">
                    ${b.in_shamela ? `<button type="button" class="mcpe-chip-btn" onclick="mcpEngAddDualShamelaBook('reference_benchmark', ${b.id}, '${esc(b.title || '').replace(/'/g, "\\'")}')">+ اعتماد كبنش مارك 📐</button>` : ''}
                  </div>
                </div>
              `).join('')}
            </div>
          </div>` : ''}

        ${insights.length ? `
          <div class="mcpe-creative-sec">
            <div class="mcpe-creative-sec-title">⚡ زوايا بحثية إبداعية ومآزق منهجية دقيقة:</div>
            <div class="mcpe-creative-list">
              ${insights.map(ins => `
                <div class="mcpe-creative-item">
                  <div class="mcpe-creative-info"><span>${esc(ins)}</span></div>
                  <div class="mcpe-creative-btns">
                    <button type="button" class="mcpe-chip-btn" onclick="mcpEngQuickAddSubIssue('${esc(ins).replace(/'/g, "\\'")}')">+ إضافة فرع واجب الاستيفاء 🌿</button>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>` : ''}
      </div>`;
  }

  function _renderCompSourceCards(targetKey) {
    _ensureDualCompBuckets();
    const isRef = targetKey === 'reference_benchmark';
    const c = st.spec[targetKey];
    const searchVal = isRef ? st.shamelaSearchQ : st.critShamelaSearchQ;
    const resultsId = isRef ? 'mcpeShamelaResults' : 'mcpeCritShamelaResults';
    const tavVal = isRef ? st.tavilyInput : st.critTavilyInput;
    const tavInpId = isRef ? 'mcpeTavilyInput' : 'mcpeCritTavilyInput';
    const docInpId = isRef ? 'mcpeUserDocTitle' : 'mcpeCritUserDocTitle';
    const docVal = isRef ? st.userDocTitleInput : st.critUserDocTitleInput;

    return `
      <div class="mcpe-comp-grid">
        <!-- 1. من الشاملة -->
        <div class="mcpe-comp-card">
          <div class="mcpe-comp-head">
            <strong>📚 ${isRef ? 'قدوة مرجعية من الشاملة (Benchmark)' : 'كتاب من الشاملة للمقارنة النقدية (بلا قيد زمني)'}</strong>
            <span class="mcpe-count-badge">${c.internal_shamela.length} / 3</span>
          </div>
          <input type="text" class="mcpe-input-sm" value="${esc(searchVal)}" oninput="mcpEngFilterShamelaFor('${targetKey}', this.value)" placeholder="${isRef ? 'ابحث عن كتاب قدوة (مثل: الموسوعة الفقهية الكويتية، بداية المجتهد)…' : 'ابحث عن كتاب للمقارنة النقدية (مثل: عقيدة أهل الإيمان للتويجري)…'}">
          <div class="mcpe-search-results" id="${resultsId}"></div>
          <div class="mcpe-selected-list">
            ${c.internal_shamela.map((b, idx) => `
              <div class="mcpe-sel-item">
                <span>#${b.id} ${esc(b.title)}</span>
                <button type="button" class="mcpe-del-x" onclick="mcpEngRemoveDualComp('${targetKey}', 'internal_shamela', ${idx})">×</button>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- 2. من الإنترنت عبر تافيلي -->
        <div class="mcpe-comp-card">
          <div class="mcpe-comp-head">
            <strong>🌐 ${isRef ? 'قدوة مرجعية من الإنترنت عبر تافيلي' : 'مقارنة نقدية خارجية عبر تافيلي (مثل نصوص التوراة أو أبحاث معاصرة)'}</strong>
            <span class="mcpe-count-badge">${c.external_tavily.length} / 3</span>
          </div>
          <div style="display:flex; gap:6px;">
            <input type="text" class="mcpe-input-sm" id="${tavInpId}" value="${esc(tavVal)}" oninput="mcpEngSyncTavily('${targetKey}', this.value)" placeholder="${isRef ? 'اكتب اسم المرجع أو البحث الخارجي القدوة…' : 'مثال: خلق آدم على صورة الرحمن في التوراة…'}" onkeydown="if(event.key==='Enter'){event.preventDefault(); mcpEngAddDualTavily('${targetKey}');}">
            <button type="button" class="btn-secondary-action" onclick="mcpEngAddDualTavily('${targetKey}')" ${c.external_tavily.length >= 3 ? 'disabled' : ''}>إضافة</button>
          </div>
          <div class="mcpe-selected-list">
            ${c.external_tavily.map((t, idx) => `
              <div class="mcpe-sel-item">
                <span>🌐 ${esc(t)}</span>
                <button type="button" class="mcpe-del-x" onclick="mcpEngRemoveDualComp('${targetKey}', 'external_tavily', ${idx})">×</button>
              </div>
            `).join('')}
          </div>
        </div>

        <!-- 3. مرفوعة من المستخدم PDF / نص -->
        <div class="mcpe-comp-card">
          <div class="mcpe-comp-head">
            <strong>📄 ${isRef ? 'قدوة مرجعية من رفع المستخدم (PDF عبر OCR + متجهات / نص)' : 'بحث/كتاب مرفوع من المستخدم للمقارنة النقدية (PDF / نص)'}</strong>
            <span class="mcpe-count-badge">${c.user_docs.length} / 3</span>
          </div>
          <div class="mcpe-upload-row">
            <input type="text" class="mcpe-input-sm" id="${docInpId}" value="${esc(docVal)}" placeholder="1. اسم الكتاب أو البحث المرفوع…">
            <label class="btn-secondary-action mcpe-file-label">
              <span>2. رفع ملف (PDF / TXT)</span>
              <input type="file" accept=".pdf,.txt,.md" style="display:none;" onchange="mcpEngUploadUserDocFor('${targetKey}', this)">
            </label>
          </div>
          ${st.uploadProgressText && st.uploadTarget === targetKey ? `<div class="mcpe-upload-status">${esc(st.uploadProgressText)}</div>` : ''}
          ${_userDocsCache.length ? `
            <div class="mcpe-reuse-box">
              <small style="color:var(--text-muted);">أو اختر من كتبك المحوّلة والمفهرسة سابقًا:</small>
              <div class="mcpe-reuse-chips">
                ${_userDocsCache.slice(0, 8).map(d => {
                  const picked = c.user_docs.some(x => x.id === d.id);
                  const ready = d.status === 'done';
                  return `<button type="button" class="mcpe-chip-btn ${picked ? 'is-on' : ''}" ${ready ? '' : 'disabled'} onclick="mcpEngToggleDualUserDoc('${targetKey}','${esc(d.id)}','${esc(d.name)}')">
                    ${picked ? '✓ ' : '+ '}${esc(d.name)} ${d.rag_status === 'done' ? '🧠' : ''}
                  </button>`;
                }).join('')}
              </div>
            </div>` : ''}
          <div class="mcpe-selected-list">
            ${c.user_docs.map((u, idx) => `
              <div class="mcpe-sel-item">
                <span>📄 ${esc(u.name)}</span>
                <button type="button" class="mcpe-del-x" onclick="mcpEngRemoveDualComp('${targetKey}', 'user_docs', ${idx})">×</button>
              </div>
            `).join('')}
          </div>
        </div>
      </div>`;
  }

  function _summarizeRefBench(rb) {
    if (!rb || rb.mode === 'none') return 'بدون مقارنة مرجعية';
    const items = [
      ...(rb.internal_shamela || []).map(b => `الشاملة: ${b.title || ('#' + b.id)}`),
      ...(rb.external_tavily || []).map(t => `النت: ${t}`),
      ...(rb.user_docs || []).map(u => `مرفوع: ${u.name || u.id}`),
    ];
    if (items.length) return items.join(' · ');
    return 'تلقائي حسب الفن (مثل الموسوعة الفقهية الكويتية للفقه)';
  }

  function _summarizeCritComp(cc) {
    if (!cc) return 'بدون مقارنة نقدية';
    const items = [
      ...(cc.internal_shamela || []).map(b => `الشاملة: ${b.title || ('#' + b.id)}`),
      ...(cc.external_tavily || []).map(t => `خارجي: ${t}`),
      ...(cc.user_docs || []).map(u => `مرفوع: ${u.name || u.id}`),
    ];
    return items.length ? items.join(' · ') : 'بدون مقارنة نقدية';
  }

  function renderMcpEngineer() {
    const body = document.getElementById('mcpEngineerBody');
    const footer = document.getElementById('mcpEngineerFooter');
    const stepper = document.getElementById('mcpEngineerStepper');
    if (!body) return;
    _ensureDualCompBuckets();

    if (st.mode === 'select') {
      if (stepper) stepper.innerHTML = '';
      body.innerHTML = renderModeSelect();
      if (footer) footer.innerHTML = `<button type="button" class="btn-secondary-action" onclick="closeMcpResearchEngineer()">إغلاق</button>`;
      return;
    }

    if (st.mode === 'auto') {
      if (stepper) {
        stepper.innerHTML = `
          <div class="mcpe-mode-bar">
            <span class="mcpe-pill is-active">🤖 مهندس مشروع الأبحاث العلمية الآلي — حوار ذكي + خطوة البنش مارك والمقارنة النقدية</span>
            <button type="button" class="mcpe-link-btn" onclick="mcpEngSwitchMode('custom')">التحول إلى اللوحات المخصّصة 🎛️</button>
            <button type="button" class="mcpe-link-btn" onclick="mcpEngSwitchMode('select')">تغيير النمط ↩</button>
          </div>`;
      }
      body.innerHTML = renderAutoMode();
      if (footer) {
        const hasSpec = !!st.compiled || !!st.autoHasSpec;
        footer.innerHTML = `
          <button type="button" class="btn-secondary-action" onclick="mcpEngSwitchMode('select')">رجوع</button>
          <div style="display:flex; gap:10px; flex-wrap:wrap;">
            ${st.autoHasSpec ? `<button type="button" class="btn-secondary-action" onclick="mcpEngOpenSpecInWizard()">تعديل الاختيارات في اللوحات 🎛️</button>` : ''}
            <button type="button" class="btn-primary-gradient" ${hasSpec ? '' : 'disabled'} onclick="mcpEngGoToContract()">عرض بطاقة العقد البحثي والانطلاق 🚀</button>
          </div>`;
      }
      if (st.autoBenchOpen) {
        ensureBooksCatalog().then(() => {
          renderShamelaSearchResultsFor(st.autoBenchTarget || 'reference_benchmark');
        });
      }
      return;
    }

    // Custom guided wizard mode
    if (stepper) {
      stepper.innerHTML = `
        <div class="mcpe-stepper">
          ${WIZARD_STEPS.map(ws => {
            const cls = ws.id === st.step ? 'is-current' : (ws.id < st.step ? 'is-done' : '');
            return `<button type="button" class="mcpe-step-pill ${cls}" onclick="mcpEngJumpStep(${ws.id})">
              <span class="mcpe-step-num">${ws.id}</span>
              <span>${ws.short}</span>
            </button>`;
          }).join('')}
        </div>`;
    }

    body.innerHTML = renderWizardStep(st.step);

    if (footer) {
      if (st.step < 12) {
        const hasFinalAdj = !!(st.spec.final_adjustments && st.spec.final_adjustments.trim());
        footer.innerHTML = `
          <button type="button" class="btn-secondary-action" onclick="${st.step === 1 ? "mcpEngSwitchMode('select')" : 'mcpEngPrevStep()'}">
            ${st.step === 1 ? 'تغيير النمط ↩' : 'السابق →'}
          </button>
          <div style="display:flex; gap:10px; align-items:center;">
            <span style="font-size:12px; color:var(--text-muted);">اللوحة ${st.step} من 11</span>
            <button type="button" class="btn-primary-gradient" onclick="mcpEngNextStep()">
              ${st.step === 11 ? (hasFinalAdj ? 'تطبيق الضبط وبناء العقد البحثي ⚡' : 'بناء بطاقة العقد البحثي والفريق ⚡') : '← التالي'}
            </button>
          </div>`;
      } else {
        footer.innerHTML = `
          <button type="button" class="btn-secondary-action" onclick="mcpEngPrevStep()">تعديل الضبط النهائي →</button>
          <div style="display:flex; gap:10px; flex-wrap:wrap;">
            <button type="button" class="btn-secondary-action" ${st.compiled ? '' : 'disabled'} onclick="mcpEngSaveAndLaunch(false)">💾 حفظ المشروع والفريق فقط</button>
            <button type="button" class="btn-primary-gradient" ${st.compiled ? '' : 'disabled'} onclick="mcpEngSaveAndLaunch(true)">🚀 اعتماد وبدء البحث الآن في المحادثة</button>
          </div>`;
      }
    }

    if (st.step === 7) {
      ensureBooksCatalog().then(() => {
        renderShamelaSearchResultsFor('reference_benchmark');
      });
    } else if (st.step === 8) {
      ensureBooksCatalog().then(() => {
        renderShamelaSearchResultsFor('critical_comparison');
      });
    } else if (st.step === 9) {
      ensureBooksCatalog().then(() => {
        const ibox = document.getElementById('mcpeIssueBooksResults');
        if (ibox) renderIssueBookSearchResults();
      });
    }
  }

  function renderModeSelect() {
    return `
      <div class="mcpe-select-wrap">
        <div class="mcpe-hero-note">
          <h3>كيف تريد هندسة بحثك الجديد؟</h3>
          <p>سيبني المهندس فريقًا مخصصًا من وكلاء الشاملة مضبوطًا بالسقف الزمني والمقارنة المرجعية (القدوة/Benchmark) والمقارنة النقدية بعد اكتمال البحث وأسلوب الإخراج.</p>
        </div>

        <div class="mcpe-mode-grid">
          <div class="mcpe-mode-card" onclick="mcpEngSwitchMode('auto')">
            <div class="mcpe-mode-icon">🤖</div>
            <h4>مهندس مشروع الأبحاث العلمية الآلي</h4>
            <p>حاور المهندس بحرية مع خطوة مدمجة لضبط البنش مارك المرجعي (القدوة من الشاملة/النت/ملف مرفوع) والمقارنة النقدية بعد اكتمال البحث.</p>
            <span class="mcpe-mode-cta">ابدأ بالوضع الآلي ←</span>
          </div>

          <div class="mcpe-mode-card is-featured" onclick="mcpEngSwitchMode('custom')">
            <div class="mcpe-mode-badge">الأدق للباحثين</div>
            <div class="mcpe-mode-icon">🎛️</div>
            <h4>مسار مخصّص (لوحات تتابعية ذكية)</h4>
            <p>اختر عبر 10 لوحات منظمة: الفن، الزمن، السعة، التصنيف الذكي، العلوم المساعدة، الترجيح، المقارنة المرجعية (القدوة)، المقارنة النقدية (بعد البحث)، المسألة، والإخراج.</p>
            <span class="mcpe-mode-cta">ابدأ باللوحات المخصّصة ←</span>
          </div>
        </div>

        <div class="mcpe-presets-block">
          <div class="mcpe-section-label">⚡ أو اختر قالبًا بحثيًا جاهزًا (بضغطة واحدة مع إمكانية تعديل أي لوحة):</div>
          <div class="mcpe-presets-grid">
            ${PRESETS.map(p => `
              <button type="button" class="mcpe-preset-btn" onclick="mcpEngApplyPreset('${p.id}')">
                <strong>${esc(p.label)}</strong>
                <small>${esc(p.desc)}</small>
              </button>
            `).join('')}
          </div>
        </div>
      </div>`;
  }

  function renderAutoMode() {
    _ensureDualCompBuckets();
    const rb = st.spec.reference_benchmark;
    const cc = st.spec.critical_comparison;
    const msgsHtml = st.autoMessages.length
      ? st.autoMessages.map(m => `
          <div class="mcpe-chat-msg ${m.role === 'user' ? 'is-user' : 'is-assistant'}">
            <div class="mcpe-chat-role">${m.role === 'user' ? '👤 الباحث' : '🧭 مهندس الأبحاث'}</div>
            <div class="mcpe-chat-text">${esc(m.content).replace(/\n/g, '<br>')}</div>
          </div>
        `).join('')
      : `<div class="mcpe-chat-empty">
          <strong>أهلًا بك في مهندس الأبحاث العلمية الآلي</strong>
          <p>اكتب موضوع بحثك ومطالبه بحرية، واضبط في الخطوة أسفله <strong>المقارنة المرجعية (القدوة / Benchmark)</strong> و<strong>المقارنة النقدية (بعد اكتمال البحث)</strong> سواء من الشاملة أو الإنترنت أو برفع ملفك.</p>
        </div>`;

    const specPreview = st.autoHasSpec ? `
      <div class="mcpe-auto-spec-banner">
        <span>✅ مواصفات العقد المستخلصة: <strong>${esc(st.spec.title || st.spec.issue_title || 'مشروع بحثي')}</strong>
        (الفن: ${esc(typeLabel(st.spec.research_type))} · الوفاة: ${(st.spec.death_min || st.spec.death_max) ? `${st.spec.death_min ? 'من ' + st.spec.death_min + 'هـ ' : ''}${st.spec.death_max ? 'إلى ' + st.spec.death_max + 'هـ' : ''}` : 'مفتوح'}${(st.spec.event_year_min || st.spec.event_year_max) ? ` · الحوادث: ${st.spec.event_year_min || ''}–${st.spec.event_year_max || ''}هـ` : ''} · ${st.spec.allow_tarjih ? 'بترجيح' : 'بلا ترجيح'})</span>
      </div>` : '';

    const activeTab = st.autoBenchTarget || 'reference_benchmark';
    const refCount = rb.internal_shamela.length + rb.external_tavily.length + rb.user_docs.length;
    const critCount = cc.internal_shamela.length + cc.external_tavily.length + cc.user_docs.length;

    const autoBenchStepHtml = `
      <div class="mcpe-comp-card" style="border-color: rgba(184,107,58,0.35);">
        <div class="mcpe-comp-head" style="cursor:pointer;" onclick="mcpEngToggleAutoBench()">
          <strong>📐 خطوة المقارنة المرجعية (البنش مارك القدوة) والمقارنة النقدية</strong>
          <div style="display:flex; gap:6px; align-items:center;">
            <span class="mcpe-count-badge">القدوة: ${rb.mode === 'none' ? 'بدون' : (refCount ? `${refCount} مخصص` : 'تلقائي')}</span>
            <span class="mcpe-count-badge">النقدية: ${critCount ? `${critCount} مصدر` : 'بدون'}</span>
            <span style="font-size:12px;">${st.autoBenchOpen ? '▲' : '▼'}</span>
          </div>
        </div>
        ${st.autoBenchOpen ? `
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin:4px 0 8px;">
            <button type="button" class="mcpe-pill ${activeTab === 'reference_benchmark' ? 'is-active' : ''}" onclick="mcpEngSetAutoBenchTab('reference_benchmark')">📐 المقارنة المرجعية (القدوة / Benchmark)</button>
            <button type="button" class="mcpe-pill ${activeTab === 'critical_comparison' ? 'is-active' : ''}" onclick="mcpEngSetAutoBenchTab('critical_comparison')">⚖️ المقارنة النقدية (بعد اكتمال البحث)</button>
          </div>
          ${activeTab === 'reference_benchmark' ? `
            ${_renderComparisonAgentStrip('reference_benchmark_agent')}
            <div style="font-size:12px; color:var(--text-muted); margin-bottom:6px;">القدوة التي يُقاس عليها ضبط البحث وإتقانه وخطته وفروعه (مثل الموسوعة الفقهية الكويتية للفقه، أو كتاب من الشاملة، أو من الإنترنت، أو من رفعك):</div>
            <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;">
              <button type="button" class="mcpe-pill ${rb.mode === 'auto' && !refCount ? 'is-active' : ''}" onclick="mcpEngSetRefBenchMode('auto')">🎯 تلقائي حسب الفن (الموسوعة الكويتية للفقه…)</button>
              <button type="button" class="mcpe-pill ${rb.mode === 'none' ? 'is-active' : ''}" onclick="mcpEngSetRefBenchMode('none')">🚫 بدون بنش مارك</button>
            </div>
            ${rb.mode !== 'none' ? _renderCompSourceCards('reference_benchmark') : ''}
          ` : `
            ${_renderComparisonAgentStrip('critical_comparison_agent')}
            <div style="font-size:12px; color:var(--text-muted); margin-bottom:6px;">تُعقد تلقائيًا <strong>بعد اكتمال البحث</strong> للمقارنة والنقد في الدقة والاستيعاب والنقول بالواسطة والإطالة وتخريج الأحاديث ودرجتها والقصور والتكرار ومواضع الاستكمال:</div>
            <div style="margin-bottom:8px;">
              <button type="button" class="mcpe-pill ${!critCount ? 'is-active' : ''}" onclick="mcpEngClearCriticalComp()">🚫 بدون مقارنة نقدية</button>
            </div>
            ${_renderCompSourceCards('critical_comparison')}
          `}
        ` : ''}
      </div>`;

    return `
      <div class="mcpe-auto-wrap">
        ${_renderEngineerModelBar()}
        <div class="mcpe-chat-box" id="mcpeAutoChatBox">
          ${msgsHtml}
          ${st.autoBusy ? '<div class="mcpe-loading-line">⏳ مهندس المشروع الإبداعي يدرس مسألتك ويستنبط المؤلفات الخاصة والنصوص المتقاطعة ويبني خطة المشروع…</div>' : ''}
        </div>
        ${specPreview}
        ${_renderCreativeSuggestionsCard(st.autoCreative)}
        <div class="mcpe-auto-input-row">
          <textarea id="mcpeAutoInput" rows="3" placeholder="اكتب كل ما تريده عن بحثك أو أجب على سؤال المهندس…" onkeydown="if(event.key==='Enter' && !event.shiftKey){event.preventDefault(); mcpEngSendAuto();}"></textarea>
          <button type="button" class="btn-primary-gradient" ${st.autoBusy ? 'disabled' : ''} onclick="mcpEngSendAuto()">إرسال للمهندس ✈️</button>
        </div>
        ${autoBenchStepHtml}
      </div>`;
  }

  function typeLabel(id) {
    const f = RESEARCH_TYPES.find(x => x.id === id);
    return f ? f.label : (id || 'فقه');
  }

  function renderWizardStep(step) {
    const sp = st.spec;

    if (step === 1) {
      return `
        <div class="mcpe-step-head">
          <h4>1️⃣ نوع البحث</h4>
          <p>اختر الفن العلمي للبحث — وستتكيّف اللوحة الرابعة (التصنيف الذكي) وفريق الوكلاء تلقائيًا بناءً على اختيارك.</p>
        </div>
        <div class="mcpe-cards-grid cols-3">
          ${RESEARCH_TYPES.map(rt => `
            <button type="button" class="mcpe-choice-card ${sp.research_type === rt.id ? 'is-selected' : ''}" onclick="mcpEngSetType('${rt.id}')">
              <span class="mcpe-ci">${rt.icon}</span>
              <strong>${esc(rt.label)}</strong>
              <small>${esc(rt.hint)}</small>
            </button>
          `).join('')}
        </div>
        ${sp.research_type === 'custom' ? `
          <div class="mcpe-field-box">
            <label>حدّد نوع البحث المطلوب (يمكن الجمع بين عدة فنون مثل: فقه + أصول + مقاصد):</label>
            <input type="text" value="${esc(sp.research_type_custom)}" oninput="mcpEngSetField('research_type_custom', this.value)" placeholder="مثال: دراسة فقهية أصولية مقاصدية مقارنة…">
          </div>` : ''}`;
    }

    if (step === 2) {
      return `
        <div class="mcpe-step-head">
          <h4>2️⃣ حدود البحث الزمنية</h4>
          <p>يُطبَّق سقف الوفاة برمجيًا وحتميًا داخل أدوات البحث في الشاملة فلا يتسلل أي كتاب متأخر عن الحد المختار.</p>
        </div>
        <div class="mcpe-cards-grid cols-2">
          ${TIME_SCOPES.map(ts => `
            <button type="button" class="mcpe-choice-card ${sp.time_scope === ts.id ? 'is-selected' : ''}" onclick="mcpEngSetTime('${ts.id}', ${ts.death_max === null ? 'null' : ts.death_max})">
              <strong>${esc(ts.label)}</strong>
              <small>${esc(ts.desc)}</small>
            </button>
          `).join('')}
        </div>
        ${sp.time_scope === 'custom' ? `
          <div class="mcpe-field-box">
            <label>نطاق سنة الوفاة الهجرية للمؤلفين (بداية ونهاية — يمكن ترك أحدهما مفتوحًا، مثال: من 500 إلى 600هـ):</label>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:6px;">
              <div>
                <small style="display:block;color:var(--text-muted,#64748b);margin-bottom:4px;">من سنة الوفاة (بداية — اختياري):</small>
                <input type="number" min="1" max="1500" value="${esc(sp.death_min || '')}" oninput="mcpEngSetField('death_min', this.value ? parseInt(this.value,10) : null)" placeholder="مثال: 500 (أو اتركه فارغًا)">
              </div>
              <div>
                <small style="display:block;color:var(--text-muted,#64748b);margin-bottom:4px;">إلى سنة الوفاة (نهاية — اختياري):</small>
                <input type="number" min="1" max="1500" value="${esc(sp.death_max || '')}" oninput="mcpEngSetField('death_max', this.value ? parseInt(this.value,10) : null)" placeholder="مثال: 600 أو 1000">
              </div>
            </div>
          </div>` : ''}
        ${sp.research_type === 'tarikh' ? `
          <div class="mcpe-field-box" style="margin-top:12px;border-color:rgba(14,165,233,0.35);">
            <label>📅 نطاق سنوات الحوادث التاريخية في الحوليات (اختياري — منفصل عن وفاة المؤلفين):</label>
            <small style="display:block;color:var(--text-muted,#64748b);margin-bottom:8px;">يُضبط به رصد الحوادث وترتيبها الكرونولوجي مع الرجوع العكسي لمطلع الحولية والشهر (مثل 100 إلى 1000هـ أو 500 إلى 600هـ)، مع بقاء مؤرخي القرون اللاحقة كابن كثير والذهبي والمقريزي وابن إياس متاحين ما لم تُقيَّد وفياتهم أعلاه.</small>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
              <div>
                <small style="display:block;color:var(--text-muted,#64748b);margin-bottom:4px;">من سنة الحادثة (هـ):</small>
                <input type="number" min="1" max="1500" value="${esc(sp.event_year_min || '')}" oninput="mcpEngSetField('event_year_min', this.value ? parseInt(this.value,10) : null)" placeholder="مثال: 100 أو 500">
              </div>
              <div>
                <small style="display:block;color:var(--text-muted,#64748b);margin-bottom:4px;">إلى سنة الحادثة (هـ):</small>
                <input type="number" min="1" max="1500" value="${esc(sp.event_year_max || '')}" oninput="mcpEngSetField('event_year_max', this.value ? parseInt(this.value,10) : null)" placeholder="مثال: 1000 أو 600">
              </div>
            </div>
          </div>` : ''}`;
    }

    if (step === 3) {
      const depths = [
        { id: 'detailed', label: 'مطوّل', icon: '📚', desc: 'استقصاء عميق للأقوال والأدلة والمناقشات والشواهد' },
        { id: 'medium', label: 'متوسط', icon: '📑', desc: 'توازن علمي محكم بين الاستيعاب والتركيز' },
        { id: 'brief', label: 'مختصر', icon: '⚡', desc: 'تحرير مركّز ومكثّف لأهم الأقوال والأدلة والنتيجة' },
      ];
      const paces = [
        { id: 'fast', label: 'سريع (2–3 دقائق)', desc: 'نماذج فائقة السرعة في الجمع مع مدير Claude Sonnet' },
        { id: 'balanced', label: 'متوازن (3–5 دقائق) — موصى به', desc: 'توزيع ذكي بين Flash للمذاهب وClaude Sonnet للحديث والخلاف والمدير' },
        { id: 'deep', label: 'فائق العمق (5–7 دقائق)', desc: 'توسيع الجولات واستعمال Claude Sonnet للوكلاء المحوريين' },
      ];
      const engines = [
        { id: 'unified_mcp', icon: '⚡', label: 'المحرك الموحّد التشاركي — موصى به (الافتراضي)', desc: 'ينطلق جميع الوكلاء التخصصيين المختارين بالتوازي داخل نطاق كتبهم (2/3/4 جولات حسب السعة) لتسليم النموذج القائد شواهدهم المحققة، ثم يحرر القائد البحث بأدوات الشاملة مع القدوة والخطة القبلية والتعقب الصامت.' },
        { id: 'multi_agent', icon: '👥', label: 'فريق الوكلاء المتعددين (خيار متقدم)', desc: 'توزيع العمل على عدة وكلاء تخصصيين متوازين مع مدير مشروع (مناسب للمقارنات المذهبية الواسعة عند الحاجة).' },
      ];
      const curEng = sp.execution_mode || 'unified_mcp';
      const prePlanOn = (sp.pre_research_plan !== false);
      const preCriticOn = (sp.silent_pre_critic !== false);
      return `
        <div class="mcpe-step-head">
          <h4>3️⃣ محرك التنفيذ وسعة البحث</h4>
          <p>اختر محرك البحث الموحد الخفيف (الأسرع والأشمل لجميع الفنون) أو فريق الوكلاء المتعددين، ثم اضبط السعة.</p>
        </div>
        <div class="mcpe-section-label">محرك التنفيذ:</div>
        <div class="mcpe-cards-grid cols-2">
          ${engines.map(e => `
            <button type="button" class="mcpe-choice-card ${curEng === e.id ? 'is-selected' : ''}" onclick="mcpEngSetField('execution_mode', '${e.id}', true)">
              <span class="mcpe-ci">${e.icon}</span>
              <strong>${esc(e.label)}</strong>
              <small>${esc(e.desc)}</small>
            </button>
          `).join('')}
        </div>
        ${curEng === 'unified_mcp' ? `
        <div class="mcpe-cards-grid cols-2" style="margin-top:12px;">
          <button type="button" class="mcpe-choice-card ${prePlanOn ? 'is-selected' : ''}" style="text-align:right;" onclick="mcpEngSetField('pre_research_plan', ${prePlanOn ? 'false' : 'true'}, true)">
            <div class="mcpe-check-row">
              <span>${prePlanOn ? '☑' : '☐'}</span>
              <strong>🧭 خطة ومراسي قبلية + قوالب وأدوات الفن (Gemini 4 Neon)</strong>
            </div>
            <small>يمسح فهارس أمهات الفن في الشاملة (&lt;0.5ث) ويرسم خطة ومراسي المذاهب والأدلة وثمرة الخلاف قبل بدء البحث ليخرج رصينًا من الجولة الأولى.</small>
          </button>
          <button type="button" class="mcpe-choice-card ${preCriticOn ? 'is-selected' : ''}" style="text-align:right;" onclick="mcpEngSetField('silent_pre_critic', ${preCriticOn ? 'false' : 'true'}, true)">
            <div class="mcpe-check-row">
              <span>${preCriticOn ? '☑' : '☐'}</span>
              <strong>🛡️ تعقب علمي صامت قبل العرض (Gemini 4 Neon)</strong>
            </div>
            <small>يدقّق المسودة صامتًا بعد التحرير ويسدّ أي فجوة أو اضطراب نسبة مباشرة من الشاملة قبل العرض — مع بقاء «التعقب العلمي» بعد العرض متاحًا مستقلًا.</small>
          </button>
        </div>` : ''}
        <div class="mcpe-section-label" style="margin-top:16px;">سعة البحث:</div>
        <div class="mcpe-cards-grid cols-3">
          ${depths.map(d => `
            <button type="button" class="mcpe-choice-card ${sp.depth === d.id ? 'is-selected' : ''}" onclick="mcpEngSetField('depth', '${d.id}', true)">
              <span class="mcpe-ci">${d.icon}</span>
              <strong>${esc(d.label)}</strong>
              <small>${esc(d.desc)}</small>
            </button>
          `).join('')}
        </div>
        ${curEng === 'multi_agent' ? `
        <div class="mcpe-section-label" style="margin-top:16px;">وتيرة التشغيل وتوزيع النماذج (لفريق الوكلاء):</div>
        <div class="mcpe-cards-grid cols-3">
          ${paces.map(p => `
            <button type="button" class="mcpe-choice-card ${sp.pace === p.id ? 'is-selected' : ''}" onclick="mcpEngSetField('pace', '${p.id}', true)">
              <strong>${esc(p.label)}</strong>
              <small>${esc(p.desc)}</small>
            </button>
          `).join('')}
        </div>` : ''}`;
    }

    if (step === 4) {
      const cfg = DOMAIN_OPTIONS_MAP[sp.research_type] || DOMAIN_OPTIONS_MAP.custom;
      const sel = sp.domain_options || [];
      return `
        <div class="mcpe-step-head">
          <h4>4️⃣ التصنيف الذكي: ${esc(cfg.title)}</h4>
          <p>${esc(cfg.subtitle)}</p>
        </div>
        <div class="mcpe-cards-grid cols-2">
          ${cfg.options.map(opt => {
            const on = sel.includes(opt.id);
            return `
              <button type="button" class="mcpe-choice-card ${on ? 'is-selected' : ''}" onclick="mcpEngToggleDomain('${opt.id}')">
                <div class="mcpe-check-row">
                  <span>${on ? '☑' : '☐'}</span>
                  <strong>${esc(opt.label)}</strong>
                </div>
                <small>${esc(opt.desc)}</small>
              </button>`;
          }).join('')}
        </div>
        ${sel.includes('custom') ? `
          <div class="mcpe-field-box">
            <label>تحديد التخصيص (مثل: مقارنة بين الحنفية والشافعية فقط، أو مدرسة معينة):</label>
            <input type="text" value="${esc(sp.domain_custom)}" oninput="mcpEngSetField('domain_custom', this.value)" placeholder="اكتب التخصيص المطلوب…">
          </div>` : ''}`;
    }

    if (step === 5) {
      const sel = sp.aux_sciences || [];
      return `
        <div class="mcpe-step-head">
          <h4>5️⃣ العلوم المساعدة (اختيار متعدد)</h4>
          <p>يُنشئ المهندس لكل علم مساعد تختاره وكيلًا متخصصًا بمصادره المعتمدة دون إثقال الفريق بما لا تحتاجه.</p>
        </div>
        <div class="mcpe-cards-grid cols-2">
          ${AUX_SCIENCES.map(a => {
            const on = sel.includes(a.id);
            return `
              <button type="button" class="mcpe-choice-card ${on ? 'is-selected' : ''}" onclick="mcpEngToggleAux('${a.id}')">
                <div class="mcpe-check-row">
                  <span>${on ? '☑' : '☐'}</span>
                  <span>${a.icon}</span>
                  <strong>${esc(a.label)}</strong>
                </div>
              </button>`;
          }).join('')}
        </div>
        ${sel.includes('custom') ? `
          <div class="mcpe-field-box">
            <label>حدّد العلم المساعد المطلوب:</label>
            <input type="text" value="${esc(sp.aux_custom)}" oninput="mcpEngSetField('aux_custom', this.value)" placeholder="مثال: السيرة النبوية، التاريخ الفقهي، علم الرجال…">
          </div>` : ''}`;
    }

    if (step === 6) {
      return `
        <div class="mcpe-step-head">
          <h4>6️⃣ أدوات الذكاء — الإذن للنموذج بالترجيح</h4>
          <p>هل تأذن لمدير المشروع بالترجيح العلمي المؤصل بعد مناقشة الأدلة، أم تريد عرضًا محايدًا للأقوال والأدلة فقط؟</p>
        </div>
        <div class="mcpe-cards-grid cols-2">
          <button type="button" class="mcpe-choice-card ${sp.allow_tarjih === true ? 'is-selected' : ''}" onclick="mcpEngSetField('allow_tarjih', true, true)">
            <span class="mcpe-ci">⚖️</span>
            <strong>نعم — الإذن بالترجيح العلمي</strong>
            <small>يناقش الأدلة والاعتراضات ثم يختم بالقول الراجح ووجه الترجيح المعتمد.</small>
          </button>
          <button type="button" class="mcpe-choice-card ${sp.allow_tarjih === false ? 'is-selected' : ''}" onclick="mcpEngSetField('allow_tarjih', false, true)">
            <span class="mcpe-ci">🧭</span>
            <strong>لا — عرض محايد بلا ترجيح</strong>
            <small>يحرر الأقوال والأدلة والمناقشات بأمانة وتوازن كامل دون ترجيح أي قول.</small>
          </button>
        </div>`;
    }

    if (step === 7) {
      _ensureDualCompBuckets();
      const rb = sp.reference_benchmark;
      const customCnt = rb.internal_shamela.length + rb.external_tavily.length + rb.user_docs.length;
      return `
        <div class="mcpe-step-head">
          <h4>7️⃣ المقارنة المرجعية — القدوة والـ Benchmark (قبل انطلاق البحث)</h4>
          <p>هي <strong>القدوة العلمية</strong> التي يُضبط بها تخطيط البحث وإتقانه واستيعاب فروعه ومظانّه؛ ويُفكّكها وكيل القدوة تلقائيًا وفق أصول القياس المعلّل (<strong>الأصل المرجعي ← الجامع المنهجي الواجب نقله ← إلغاء الفوارق الشكلية</strong> لمنع النسخ الأعمى للقشور). يمكنك اختيارها من <strong>الشاملة</strong> أو من <strong>الإنترنت</strong> أو من <strong>ملف ترفعه</strong>.</p>
        </div>

        <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:12px;">
          <button type="button" class="mcpe-pill ${rb.mode === 'auto' && !customCnt ? 'is-active' : ''}" onclick="mcpEngSetRefBenchMode('auto')">🎯 تلقائي ذكي حسب الفن (الموسوعة الكويتية للفقه / أمهات التفسير…)</button>
          <button type="button" class="mcpe-pill ${rb.mode === 'none' ? 'is-active' : ''}" onclick="mcpEngSetRefBenchMode('none')">🚫 بدون مقارنة مرجعية</button>
        </div>

        ${rb.mode === 'none'
          ? `<div class="mcpe-field-box"><small style="color:var(--text-muted);">لن يُستخدم بنش مارك مرجعي مسبق؛ سيُبنى البحث مباشرة من نطاق الفريق والموضوع.</small></div>`
          : `${_renderComparisonAgentStrip('reference_benchmark_agent')}${_renderCompSourceCards('reference_benchmark')}`}`;
    }

    if (step === 8) {
      _ensureDualCompBuckets();
      const cc = sp.critical_comparison;
      const hasAny = (cc.internal_shamela.length + cc.external_tavily.length + cc.user_docs.length) > 0;
      return `
        <div class="mcpe-step-head">
          <h4>8️⃣ المقارنة النقدية (تُعقد تلقائيًا بعد اكتمال البحث)</h4>
          <p>تعقد مقارنة ونقدًا علميًا محكّمًا <strong>بعد اكتمال البحث</strong> بين بحثنا والمصادر المختارة من حيث: <strong>الدقة · الاستيعاب · النقول بالواسطة · النقول الطويلة من كتاب محدد · عدم تخريج الأحاديث ودرجتها · القصور في المسائل وعدم الشمول · المواضع المكررة · ومواضع يجب استكمالها</strong> (بلا تقييد بسقف الوفاة ولا قاعدة الشاملة وحدها).</p>
        </div>

        <div style="margin-bottom:12px;">
          <button type="button" class="mcpe-pill ${!hasAny ? 'is-active' : ''}" onclick="mcpEngClearCriticalComp()">🚫 بدون مقارنة نقدية</button>
        </div>

        ${_renderComparisonAgentStrip('critical_comparison_agent')}
        ${_renderCompSourceCards('critical_comparison')}`;
    }

    if (step === 9) {
      const br = sp.issue_briefing || {
        issue_title: sp.issue_title || '',
        classification: '',
        issue_summary: '',
        classical_anchors: [],
        sub_issues: [],
        required_hadiths: [],
        required_athars: [],
        suggested_books: [],
      };
      const anchors = Array.isArray(br.classical_anchors) ? br.classical_anchors : [];
      const subs = Array.isArray(br.sub_issues) ? br.sub_issues : [];
      const hadiths = Array.isArray(br.required_hadiths) ? br.required_hadiths : [];
      const athars = Array.isArray(br.required_athars) ? br.required_athars : [];
      const sbooks = Array.isArray(br.suggested_books) ? br.suggested_books : [];
      return `
            <div class="mcpe-step-head">
              <h4>9️⃣ تحديد مسائل البحث</h4>
              <p>اختر هل تريد مشروعًا عامًا يصلح لأي مسألة مستقبلية، أم مشروعًا مخصّصًا لمسألة بعينها مع استطلاع إبداعي عميق لمظانّها وفهارس الشاملة والمؤلفات المفردة والنصوص المتقاطعة.</p>
            </div>
            ${_renderEngineerModelBar()}
        <div class="mcpe-cards-grid cols-2">
          <button type="button" class="mcpe-choice-card ${sp.issue_mode === 'general' ? 'is-selected' : ''}" onclick="mcpEngSetField('issue_mode', 'general', true)">
            <span class="mcpe-ci">🗂️</span>
            <strong>مشروع عام (ينطبق على أي مسألة)</strong>
            <small>يحفظ الفريق والضوابط لتستخدمه في أي مسألة تطرحها لاحقًا.</small>
          </button>
          <button type="button" class="mcpe-choice-card ${sp.issue_mode === 'specific' ? 'is-selected' : ''}" onclick="mcpEngSetField('issue_mode', 'specific', true)">
            <span class="mcpe-ci">🎯</span>
            <strong>مشروع مخصّص (مسألة معيّنة)</strong>
            <small>يفكر المهندس بعمق في المسألة ويستكشف فهارس الشاملة وكتبها المتخصصة، ويمكنك إضافة ألفاظ تراثية وفروع وكتب بنفسك.</small>
          </button>
        </div>
        ${sp.issue_mode === 'specific' ? `
          <div class="mcpe-field-box">
            <label>اسم المسألة المعيّنة:</label>
            <div style="display:flex; gap:8px; flex-wrap:wrap;">
              <input type="text" style="flex:1; min-width:240px;" value="${esc(sp.issue_title)}" oninput="mcpEngSetField('issue_title', this.value)" placeholder="مثال: استلحاق ولد الزنا، أو: حكم التورق، أو: خيار العيب على الفور…">
              <button type="button" class="btn-primary-gradient" ${st.briefBusy ? 'disabled' : ''} onclick="mcpEngRunIssueBrief()">
                ${st.briefBusy ? '⏳ جارٍ الاستطلاع وفحص الفهارس…' : '🔍 استطلاع عميق وفحص فهارس الشاملة'}
              </button>
            </div>
          </div>

          <div class="mcpe-brief-card">
            ${br.classification ? `<div class="mcpe-brief-row"><strong>التصنيف والمظنّة:</strong> ${esc(br.classification)}</div>` : ''}
            ${br.issue_summary ? `<div class="mcpe-brief-row"><strong>التوصيف العلمي:</strong> ${esc(br.issue_summary)}</div>` : ''}

            <div class="mcpe-brief-row">
              <strong>🏷️ الألفاظ التراثية والمصطلحات عند المتقدمين (تُوجّه بها محركات البحث والفريق):</strong>
              <div class="mcpe-inline-add">
                <input type="text" id="mcpeAnchorInp" value="${esc(st.issueAnchorInput || '')}" oninput="mcpEngSyncDraft('issueAnchorInput', this.value)" onkeydown="if(event.key==='Enter'){event.preventDefault();mcpEngAddBriefItem('classical_anchors');}" placeholder="أضف لفظًا تراثيًا (مثال: الولد للفراش، ولد البغي، الدعوى في النسب)…">
                <button type="button" class="btn-flat-secondary" onclick="mcpEngAddBriefItem('classical_anchors')">+ إضافة لفظ</button>
              </div>
              <div class="mcpe-tag-list">
                ${anchors.length ? anchors.map((a, i) => `<span class="mcpe-tag">${esc(a)} <button type="button" onclick="mcpEngDropBriefItem('classical_anchors',${i})">×</button></span>`).join('') : `<small style="color:var(--text-muted);">اضغط «استطلاع عميق» أو أضف ألفاظًا تراثية يدويًا.</small>`}
              </div>
            </div>

            <div class="mcpe-brief-row">
              <strong>🌿 الفروع والمسائل المتصلة بالمسألة:</strong>
              <div class="mcpe-inline-add">
                <input type="text" id="mcpeSubInp" value="${esc(st.issueSubInput || '')}" oninput="mcpEngSyncDraft('issueSubInput', this.value)" onkeydown="if(event.key==='Enter'){event.preventDefault();mcpEngAddBriefItem('sub_issues');}" placeholder="أضف فرعًا متصلًا (مثال: أثر وجود الفراش من عدمه، الميراث بين المستلحِق والمستلحَق)…">
                <button type="button" class="btn-flat-secondary" onclick="mcpEngAddBriefItem('sub_issues')">+ إضافة فرع</button>
              </div>
              <div class="mcpe-tag-list">
                ${subs.length ? subs.map((a, i) => `<span class="mcpe-tag">${esc(a)} <button type="button" onclick="mcpEngDropBriefItem('sub_issues',${i})">×</button></span>`).join('') : `<small style="color:var(--text-muted);">لا توجد فروع مضافة بعد.</small>`}
              </div>
            </div>

            ${(hadiths.length || athars.length) ? `
              <div class="mcpe-brief-row">
                <strong>📜 أحاديث وآثار محورية مرصودة:</strong>
                <div class="mcpe-tag-list">
                  ${hadiths.map((a, i) => `<span class="mcpe-tag">حديث: ${esc(a)} <button type="button" onclick="mcpEngDropBriefItem('required_hadiths',${i})">×</button></span>`).join('')}
                  ${athars.map((a, i) => `<span class="mcpe-tag">أثر: ${esc(a)} <button type="button" onclick="mcpEngDropBriefItem('required_athars',${i})">×</button></span>`).join('')}
                </div>
              </div>` : ''}

            <div class="mcpe-brief-row">
              <strong>📚 مظانّ وكتب خاصة بالمسألة من الشاملة (الكتب المتخصصة، أو ذات الفصول المخصّصة في الفهرس، أو الأكثر توسّعًا):</strong>
              <div class="mcpe-inline-add" style="margin-top:6px;">
                <input type="text" value="${esc(st.issueBookSearchQ || '')}" oninput="mcpEngFilterIssueBooks(this.value)" placeholder="ابحث في فهرس الشاملة لإضافة كتاب متخصص أو مظنّة إضافية للمسألة…">
              </div>
              <div class="mcpe-search-results" id="mcpeIssueBooksResults"></div>
              <div class="mcpe-issue-books-list">
                ${sbooks.length ? sbooks.map((b, i) => `
                  <div class="mcpe-issue-book-item">
                    <div class="mcpe-issue-book-main">
                      <div>
                        <span class="mcpe-ib-badge">${esc(b.reason_badge || 'مظنّة')}</span>
                        <strong>#${b.id} ${esc(b.title)}</strong>
                        ${b.author ? `<span class="mcpe-ib-meta">— ${esc(b.author)}${b.death ? ` (ت ${b.death}هـ)` : ''}</span>` : ''}
                      </div>
                      ${b.reason ? `<div class="mcpe-ib-reason">${esc(b.reason)}</div>` : ''}
                    </div>
                    <button type="button" class="mcpe-del-x" title="إزالة الكتاب" onclick="mcpEngDropBriefItem('suggested_books',${i})">×</button>
                  </div>
                `).join('') : `<small style="color:var(--text-muted);">اضغط «استطلاع عميق وفحص فهارس الشاملة» لترشيح الكتب المتخصصة وذات الفصول المخصّصة، أو ابحث وأضف كتبًا بنفسك.</small>`}
              </div>
            </div>
            ${_renderCreativeSuggestionsCard(br.creative_suggestions)}
          </div>
        ` : ''}`;
    }

    if (step === 10) {
      return `
        <div class="mcpe-step-head">
          <h4>🔟 أسلوب الإخراج النهائي</h4>
          <p>اختر طريقة عرض البحث وضبط الإحالات والاقتباسات.</p>
        </div>
        <div class="mcpe-cards-grid cols-3">
          <button type="button" class="mcpe-choice-card ${sp.output_format === 'academic_refereed' ? 'is-selected' : ''}" onclick="mcpEngSetField('output_format', 'academic_refereed', true)">
            <span class="mcpe-ci">🏛️</span>
            <strong>مشروع بحثي أكاديمي محكّم (موسوعي)</strong>
            <small>قسم منهجي افتتاحي (عنوان + 3 بدائل + إشكالية ودراسات سابقة وجدول الخارطة الهيكلية)، جداول تحليلية ومقارنة منظّمة، خاتمة مصنّفة وتوصيات، وثبت مصادر بوفيات المؤلفين.</small>
          </button>
          <button type="button" class="mcpe-choice-card ${sp.output_format === 'footnotes' ? 'is-selected' : ''}" onclick="mcpEngSetField('output_format', 'footnotes', true)">
            <span class="mcpe-ci">📖</span>
            <strong>متن وحواشٍ (الإخراج الطباعي الأكاديمي)</strong>
            <small>أرقام حواشٍ مرتفعة ⁽١⁾ في المتن، وتوثيق قياسي مختوم في ذيل البحث، جاهز للطباعة وتصدير Word/PDF.</small>
          </button>
          <button type="button" class="mcpe-choice-card ${sp.output_format === 'narrative' ? 'is-selected' : ''}" onclick="mcpEngSetField('output_format', 'narrative', true)">
            <span class="mcpe-ci">📝</span>
            <strong>سردي (Markdown في صف الإجابة)</strong>
            <small>عرض سردي رشيق بماركداون منسّق واقتباسات وأزرار توثيق الشاملة مضبوطة في موضعها.</small>
          </button>
        </div>
        <div class="mcpe-field-box" style="margin-top:14px;">
          <label style="display:flex;align-items:flex-start;gap:10px;cursor:pointer;">
            <input type="checkbox" ${sp.harsh_referee !== false && (sp.harsh_referee === true || sp.output_format === 'academic_refereed' || sp.pace === 'deep') ? 'checked' : ''} onchange="mcpEngSetField('harsh_referee', this.checked, true)" style="margin-top:3px;width:16px;height:16px;">
            <span>
              <strong>⚔️ بوابة «المحكّم القاسي قبل التسليم» (منهج اختبار الحجة)</strong><br>
              <small style="color:var(--text-muted);">قبل عرض البحث لك، يفحص محكّم أكاديمي قاسٍ مسودة مدير المشروع أمام نصوص الشاملة الكاملة لكشف أضعف 3 حلقات استدلالية وأي سوء فهم للسياق أو افتراضات مستترة، ثم يُحصّن المدير البحث ويغلق كل ثغرة.</small>
            </span>
          </label>
        </div>
        <div class="mcpe-field-box" style="margin-top:14px;">
          <label>عنوان المشروع (اختياري — يُولّد تلقائيًا إن تُرك فارغًا):</label>
          <input type="text" value="${esc(sp.title)}" oninput="mcpEngSetField('title', this.value)" placeholder="مثال: مشروع بحث حكم التورق المقارن…">
        </div>`;
    }

    if (step === 11) {
      const faVal = String(sp.final_adjustments || '');
      const quickTemplates = [
        { icon: '📚', label: 'إضافة كتب محددة', text: 'أضف الكتب التالية من الشاملة إلى الوكيل المختص: ' },
        { icon: '✏️', label: 'تعديل توجيه المدير/وكيل', text: 'عدّل توجيه المدير ليلتزم بالتالي: ' },
        { icon: '➕', label: 'إضافة وكيل تخصصي', text: 'أضف وكيلًا تخصصيًا إضافيًا لمهمة: ' },
        { icon: '🔁', label: 'تعديل الجولات والشواهد', text: 'زِد عدد الجولات والشواهد في وكيل: ' },
        { icon: '🛡️', label: 'احترازات وضوابط منهجية', text: 'التزم بالاحترازات المنهجية التالية: ' },
        { icon: '➖', label: 'حذف/تقليص عنصر', text: 'احذف أو استبعد من الفريق/الكتب ما يلي: ' },
      ];
      return `
        <div class="mcpe-step-head">
          <h4>🎯 الضبط النهائي للمشروع (اختياري)</h4>
          <p><strong>هل لديك أي إضافة أو تعليق أو طلب للضبط النهائي للمشروع؟</strong></p>
        </div>
        <div class="mcpe-final-box">
          <p class="mcpe-final-lead">
            اكتب ما تريده بصياغتك الحرة — سيفهم <strong>مهندس المشروع</strong> مرادك بدقة تامة ويدرجه تلقائيًا في موضعه المناسب داخل المشروع:
            سواء بتعديل توجيه المدير أو وكيل معيّن، أو إضافة كتب محددة من الشاملة أو حذفها، أو إضافة وكيل جديد أو حذف وكيل، أو زيادة/إنقاص الجولات والشواهد، أو ضبط شروط التحرير والاحترازات.
          </p>
          <div class="mcpe-final-chips">
            ${quickTemplates.map((qt, i) => `
              <button type="button" class="mcpe-final-chip" onclick="mcpEngAppendFinalHint(${i})">
                <span>${qt.icon}</span><span>${esc(qt.label)}</span>
              </button>
            `).join('')}
          </div>
          <textarea id="mcpeFinalAdjustmentsInput" class="mcpe-final-textarea" rows="6"
            oninput="mcpEngSetFinalAdjustments(this.value)"
            placeholder="مثال:&#10;- أضف كتاب «المغني لابن قدامة» و«المجموع للنووي» لوكلاء الفقه.&#10;- عدّل توجيه المدير ليبدأ بتحرير محل النزاع ثم أقوال المتقدمين قبل المتأخرين، ولا يطيل في التراجم.&#10;- أضف وكيلًا مختصًا بمقاصد الشريعة بـ 4 جولات، واحذف وكيل المذهب الظاهري.&#10;(اتركه فارغًا إن لم تكن لديك إضافات)">${esc(faVal)}</textarea>
          <div class="mcpe-final-foot">
            <span>💡 يمكنك أيضًا العودة لتعديل هذا الضبط أو إضافة تعديلات أخرى بعد معاينة بطاقة العقد البحثي.</span>
            ${faVal.trim() ? `<button type="button" class="mcpe-link-btn" onclick="mcpEngClearFinalAdjustments()">مسح النص</button>` : ''}
          </div>
        </div>`;
    }

    // Step 12 — بطاقة العقد البحثي
    if (st.compileBusy) {
      const hasAdj = !!(st.spec.final_adjustments && st.spec.final_adjustments.trim());
      return `<div class="mcpe-loading-center">⚙️ ${hasAdj ? 'جارٍ تحليل طلب الضبط النهائي وإدراجه في مواضعه داخل المشروع وتجميع فريق البحث…' : 'جارٍ تجميع فريق البحث المفصّل وانتقاء الكتب المحققة وبناء بطاقة العقد البحثي…'}</div>`;
    }
    if (!st.compiled) {
      return `<div class="mcpe-loading-center">اضغط «بناء العقد» للمعاينة.</div>`;
    }
    const cs = st.compiled.contract_summary;
    const dir = cs.director_preview || null;
    const tm = cs.tools_manager_preview || null;
    const refAg = cs.ref_benchmark_agent_preview || null;
    const critAg = cs.crit_compare_agent_preview || null;
    const thinkAr = (t) => t === 'high' ? 'عالي' : (t === 'low' ? 'منخفض' : (t === 'max' ? 'أقصى' : 'متوسط'));
    const ctxAr = (n) => Number(n) >= 1000000 ? '1M توكن' : (Number(n) >= 200000 ? '200K توكن' : `${n || 'واسع'}`);
    return `
      <div class="mcpe-contract-card">
        <div class="mcpe-contract-banner">
          <div>
            <span class="mcpe-badge-ok">✅ بطاقة العقد البحثي الموحّد</span>
            <h3>${esc(cs.title)}</h3>
          </div>
          <div class="mcpe-contract-meta">
            <span>⏱ ${esc(cs.estimated_time)}</span>
            <span>👥 مدير + مدير أدوات + ${cs.agents_count} وكلاء</span>
            <span>🤖 ${cs.models_count || 1} نماذج متنوعة</span>
            <span>📚 ${cs.total_books} كتابًا محقّقًا</span>
          </div>
        </div>

        <div class="mcpe-contract-grid">
          <div><strong>الفن:</strong> ${esc(cs.research_type_ar)}</div>
          <div><strong>الحد الزمني (وفاة المؤلفين):</strong> ${(cs.death_min || cs.death_max) ? `${cs.death_min ? `من ${cs.death_min}هـ ` : ''}${cs.death_max ? `إلى ${cs.death_max}هـ` : 'فصاعدًا'} (مفروض حتميًا)` : (cs.time_scope === 'contemporary' ? 'معاصر (بعد 1300هـ)' : 'عام (جميع الأزمنة)')}</div>
          ${(cs.event_year_min || cs.event_year_max) ? `<div><strong>📅 نطاق الحوادث في الحوليات:</strong> ${cs.event_year_min ? `من سنة ${cs.event_year_min}هـ ` : ''}${cs.event_year_max ? `إلى سنة ${cs.event_year_max}هـ` : ''}</div>` : ''}
          <div><strong>السعة:</strong> ${cs.depth === 'detailed' ? 'مطوّل' : (cs.depth === 'brief' ? 'مختصر' : 'متوسط')}</div>
          <div><strong>الترجيح:</strong> ${cs.allow_tarjih ? 'مأذون بالترجيح العلمي' : 'عرض محايد بلا ترجيح'}</div>
          <div><strong>الإخراج:</strong> ${cs.output_format === 'academic_refereed' ? 'مشروع بحثي أكاديمي محكّم (موسوعي بالجداول)' : (cs.output_format === 'narrative' ? 'سردي (Markdown)' : 'متن وحواشٍ (طباعي أكاديمي)')}</div>
          <div><strong>⚔️ المحكّم القاسي قبل التسليم:</strong> ${cs.harsh_referee ? 'مفعّل (فحص أضعف 3 حلقات وسياق الشاملة وتحصين المسودة)' : 'معطّل'}</div>
          <div><strong>نطاق المسائل:</strong> ${cs.issue_mode === 'specific' && cs.issue_title ? `مسألة معيّنة: «${esc(cs.issue_title)}»` : 'مشروع عام (لأي مسألة)'}</div>
          <div><strong>📐 المقارنة المرجعية (القدوة):</strong> ${esc(_summarizeRefBench(cs.reference_benchmark || st.spec.reference_benchmark))}</div>
          <div><strong>⚖️ المقارنة النقدية (بعد البحث):</strong> ${esc(_summarizeCritComp(cs.critical_comparison || st.spec.critical_comparison))}</div>
        </div>

        ${Array.isArray(cs.final_adjustments_applied) && cs.final_adjustments_applied.length ? `
          <div class="mcpe-final-applied-card">
            <div class="mcpe-final-applied-head">
              <strong>✅ تعديلات الضبط النهائي التي أدرجها مهندس المشروع</strong>
              <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngJumpStep(11)">✏️ تعديل الضبط</button>
            </div>
            <ul>
              ${cs.final_adjustments_applied.map(b => `<li>${esc(b)}</li>`).join('')}
            </ul>
          </div>
        ` : `
          <div class="mcpe-final-refine-bar">
            <span>🎯 هل لديك إضافة أو تعليق أو طلب ضبط نهائي على هذا العقد (تعديل توجيه، إضافة/حذف كتب أو وكلاء…)؟</span>
            <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngJumpStep(11)">+ إضافة ضبط نهائي</button>
          </div>
        `}

        ${(() => {
          const allAgents = (st.compiled.agent_group && Array.isArray(st.compiled.agent_group.agents))
            ? st.compiled.agent_group.agents : [];
          const findIdx = (pred) => allAgents.findIndex(pred);
          const dirIdx = findIdx(a => a && (a.is_director || a.role === 'director'));
          const tmIdx = findIdx(a => a && (a.role === 'tools_manager' || a.kind === 'tools_manager'));
          const refIdx = findIdx(a => a && (a.role === 'reference_benchmark_agent' || a.kind === 'reference_benchmark'));
          const critIdx = findIdx(a => a && (a.role === 'critical_comparison_agent' || a.kind === 'critical_comparison'));
          const specIdxs = allAgents
            .map((a, i) => ({ a, i }))
            .filter(({ a }) => a && !a.is_director && !['director', 'tools_manager', 'reference_benchmark_agent', 'reference_benchmark', 'critical_comparison_agent', 'critical_comparison'].includes(String(a.role || a.kind || '').toLowerCase()));

          const modelShort = (mid) => {
            const clean = String(mid || '').replace(/^~/, '');
            const rec = (window.openrouterModelsList || []).find(m => m && m.id === clean);
            return (rec && rec.name) ? rec.name : (clean || 'اختر نموذجًا...');
          };
          const renderModelBtn = (agIdx, curModel) => `
            <button type="button" class="mcpe-model-btn" onclick="mcpEngOpenAgentModelPicker(event, ${agIdx})" title="اختر النموذج من القائمة المنسدلة مع البحث والفلتر (${esc(curModel || '')})">
              <span>🤖</span>
              <span class="mcpe-model-btn-label">${esc(modelShort(curModel))}</span>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="m6 9 6 6 6-6"/></svg>
            </button>`;
          const renderThinkSel = (agIdx, curVal) => {
            const v = String(curVal || 'medium').toLowerCase();
            return `
              <label class="mcpe-mini-ctrl" title="درجة التفكير الداخلي">
                <span>🧠</span>
                <select onchange="mcpEngUpdateCompiledAgent(${agIdx}, 'thinking', this.value)">
                  <option value="off" ${v === 'off' || v === 'none' ? 'selected' : ''}>بدون</option>
                  <option value="low" ${v === 'low' ? 'selected' : ''}>منخفض</option>
                  <option value="medium" ${v === 'medium' ? 'selected' : ''}>متوسط</option>
                  <option value="high" ${v === 'high' ? 'selected' : ''}>عالٍ</option>
                </select>
              </label>`;
          };
          const renderModeSel = () => '';
          const renderDrawer = (agIdx, ag, allowBooks) => {
            if (!st.expandedAgentIdxs || !st.expandedAgentIdxs[agIdx]) return '';
            const bks = Array.isArray(ag.booksScope || ag.books) ? (ag.booksScope || ag.books) : [];
            const bq = (st.agentBookSearchQ && st.agentBookSearchQ[agIdx]) || '';
            return `
              <div class="mcpe-agent-drawer">
                <div class="mcpe-drawer-grid">
                  <label><span>اسم الوكيل:</span>
                    <input type="text" value="${esc(ag.name || '')}" onchange="mcpEngUpdateCompiledAgent(${agIdx}, 'name', this.value)">
                  </label>
                  <label><span>وصف الدور:</span>
                    <input type="text" value="${esc(ag.desc || '')}" onchange="mcpEngUpdateCompiledAgent(${agIdx}, 'desc', this.value)">
                  </label>
                </div>
                <label class="mcpe-drawer-prompt">
                  <span>التوجيه المنهجي للوكيل (System Prompt):</span>
                  <textarea rows="4" onchange="mcpEngUpdateCompiledAgent(${agIdx}, 'system_prompt', this.value)">${esc(ag.system_prompt || ag.systemPrompt || '')}</textarea>
                </label>
                ${allowBooks ? `
                  <div class="mcpe-drawer-books">
                    <div class="mcpe-drawer-books-head">
                      <span>📚 نطاق الكتب (${bks.length} كتابًا):</span>
                      <input type="text" class="mcpe-drawer-book-search" value="${esc(bq)}" oninput="mcpEngSearchBookForAgent(${agIdx}, this.value)" placeholder="ابحث في فهرس الشاملة لإضافة كتاب لهذا الوكيل…">
                    </div>
                    <div class="mcpe-drawer-book-hits" id="mcpeAgentBookHits_${agIdx}"></div>
                    <div class="mcpe-drawer-books-chips">
                      ${bks.length ? bks.map((b, bi) => `
                        <span class="mcpe-tag">${esc(b)} <button type="button" title="إزالة الكتاب" onclick="mcpEngRemoveAgentBook(${agIdx}, ${bi})">×</button></span>
                      `).join('') : '<small style="color:var(--text-muted);">بلا كتب محددة — يبحث ضمن النطاق العام والحد الزمني.</small>'}
                    </div>
                  </div>` : ''}
              </div>`;
          };

          const dirA = dirIdx >= 0 ? allAgents[dirIdx] : null;
          const tmA = tmIdx >= 0 ? allAgents[tmIdx] : null;
          const refA = refIdx >= 0 ? allAgents[refIdx] : null;
          const critA = critIdx >= 0 ? allAgents[critIdx] : null;

          return `
            ${dirA ? `
              <div class="mcpe-director-box">
                <div class="mcpe-dir-head">
                  <span class="mcpe-role-pill is-dir">👑 مدير المشروع</span>
                  <strong>${esc(dirA.name)}</strong>
                  <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngToggleAgentDrawer(${dirIdx})">${(st.expandedAgentIdxs && st.expandedAgentIdxs[dirIdx]) ? '▲ إخفاء التوجيه' : '✏️ تحرير التوجيه'}</button>
                </div>
                <div class="mcpe-dir-meta mcpe-edit-controls">
                  ${renderModelBtn(dirIdx, dirA.model)}
                  ${renderThinkSel(dirIdx, dirA.thinking)}
                  <label class="mcpe-mini-ctrl" title="عدد الشواهد"><span>📄</span><input type="number" min="0" max="500" value="${Number(dirA.extract_count || 0)}" onchange="mcpEngUpdateCompiledAgent(${dirIdx}, 'extract_count', Number(this.value))"><small>شاهد</small></label>
                  ${renderModeSel(dirIdx, dirA.search_mode)}
                </div>
                ${renderDrawer(dirIdx, dirA, false)}
              </div>` : ''}

            ${tmA ? `
              <div class="mcpe-tm-box">
                <div class="mcpe-dir-head">
                  <span class="mcpe-role-pill is-tm">🧰 مدير الأدوات</span>
                  <strong>${esc(tmA.name)}</strong>
                  <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngToggleAgentDrawer(${tmIdx})">${(st.expandedAgentIdxs && st.expandedAgentIdxs[tmIdx]) ? '▲ إخفاء' : '✏️ تحرير'}</button>
                </div>
                <div class="mcpe-dir-meta mcpe-edit-controls">
                  ${renderModelBtn(tmIdx, tmA.model)}
                  ${renderThinkSel(tmIdx, tmA.thinking)}
                  <label class="mcpe-mini-ctrl" title="عدد الشواهد"><span>📄</span><input type="number" min="0" max="500" value="${Number(tmA.extract_count || 0)}" onchange="mcpEngUpdateCompiledAgent(${tmIdx}, 'extract_count', Number(this.value))"><small>شاهد</small></label>
                  <span>📚 ${(tmA.books || []).length} كتابًا</span>
                </div>
                ${renderDrawer(tmIdx, tmA, true)}
              </div>` : ''}

            ${refA ? `
              <div class="mcpe-comp-preview-box is-ref">
                <div class="mcpe-dir-head">
                  <span class="mcpe-role-pill is-ref">📐 وكيل المقارنة المرجعية</span>
                  <strong>${esc(refA.name)}</strong>
                  <label class="mcpe-toggle-inline"><input type="checkbox" ${(refA.enabled !== false && refA.active !== false) ? 'checked' : ''} onchange="mcpEngUpdateCompiledAgent(${refIdx}, 'enabled', this.checked)"><span>مفعّل</span></label>
                  <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngToggleAgentDrawer(${refIdx})">${(st.expandedAgentIdxs && st.expandedAgentIdxs[refIdx]) ? '▲ إخفاء' : '✏️ التوجيه'}</button>
                </div>
                <div class="mcpe-dir-meta mcpe-edit-controls">
                  ${renderModelBtn(refIdx, refA.model)}
                  ${renderThinkSel(refIdx, refA.thinking)}
                  <span>📏 السياق: <strong>${ctxAr(refA.context_tokens)}</strong></span>
                </div>
                ${renderDrawer(refIdx, refA, false)}
              </div>` : ''}

            ${critA ? `
              <div class="mcpe-comp-preview-box is-crit">
                <div class="mcpe-dir-head">
                  <span class="mcpe-role-pill is-crit">⚖️ وكيل المقارنة النقدية</span>
                  <strong>${esc(critA.name)}</strong>
                  <label class="mcpe-toggle-inline"><input type="checkbox" ${(critA.enabled !== false && critA.active !== false) ? 'checked' : ''} onchange="mcpEngUpdateCompiledAgent(${critIdx}, 'enabled', this.checked)"><span>مفعّل</span></label>
                  <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngToggleAgentDrawer(${critIdx})">${(st.expandedAgentIdxs && st.expandedAgentIdxs[critIdx]) ? '▲ إخفاء' : '✏️ التوجيه'}</button>
                </div>
                <div class="mcpe-dir-meta mcpe-edit-controls">
                  ${renderModelBtn(critIdx, critA.model)}
                  ${renderThinkSel(critIdx, critA.thinking)}
                  <span>📏 السياق: <strong>${ctxAr(critA.context_tokens)}</strong></span>
                </div>
                ${renderDrawer(critIdx, critA, false)}
              </div>` : ''}

            <div class="mcpe-section-label" style="margin-top:14px; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
              <span>👥 الوكلاء التخصصيون (حرّر النموذج، التفكير، الشواهد، الجولات، التوجيه، والكتب كما تشاء):</span>
              <button type="button" class="mcpe-mini-edit-btn is-add" onclick="mcpEngAddCustomCompiledAgent()">+ إضافة وكيل تخصصي</button>
            </div>
            <div class="mcpe-agents-list">
              ${specIdxs.map(({ a, i }) => {
                const isOn = (a.enabled !== false && a.active !== false);
                const defR = cs.depth === 'detailed' ? 4 : (cs.depth === 'brief' ? 2 : 3);
                const effR = Number(a.user_max_rounds || a.max_rounds || defR);
                const bksCnt = (a.booksScope || a.books || []).length;
                return `
                  <div class="mcpe-agent-row mcpe-agent-editable ${isOn ? '' : 'is-disabled'}">
                    <div class="mcpe-agent-top">
                      <div class="mcpe-agent-title-wrap">
                        <input type="checkbox" ${isOn ? 'checked' : ''} title="تفعيل أو تعطيل هذا الوكيل" onchange="mcpEngUpdateCompiledAgent(${i}, 'enabled', this.checked)">
                        <div>
                          <strong>${esc(a.name)}</strong>
                          ${a.desc ? `<div style="font-size:11.5px; color:var(--text-muted); margin-top:2px;">${esc(a.desc)}</div>` : ''}
                        </div>
                      </div>
                      <div class="mcpe-agent-top-actions">
                        <button type="button" class="mcpe-mini-edit-btn" onclick="mcpEngToggleAgentDrawer(${i})">${(st.expandedAgentIdxs && st.expandedAgentIdxs[i]) ? '▲ إغلاق التحرير' : `✏️ التوجيه والكتب (${bksCnt})`}</button>
                        <button type="button" class="mcpe-del-x" title="حذف الوكيل من الفريق" onclick="mcpEngRemoveCompiledAgent(${i})">×</button>
                      </div>
                    </div>
                    <div class="mcpe-agent-pills mcpe-edit-controls">
                      ${renderModelBtn(i, a.model)}
                      ${renderThinkSel(i, a.thinking)}
                      <label class="mcpe-mini-ctrl" title="عدد الشواهد المستهدفة">
                        <span>📄</span>
                        <input type="number" min="0" max="500" value="${Number(a.extract_count || 0)}" onchange="mcpEngUpdateCompiledAgent(${i}, 'extract_count', Number(this.value))">
                        <small>شاهد</small>
                      </label>
                      ${renderModeSel(i, a.search_mode)}
                      <label class="mcpe-mini-ctrl" title="عدد الجولات البحثية لهذا الوكيل (1–9)">
                        <span>🔁</span>
                        <input type="number" min="1" max="9" value="${effR}" onchange="mcpEngUpdateCompiledAgent(${i}, 'rounds', Number(this.value))">
                        <small>جولات</small>
                      </label>
                    </div>
                    ${renderDrawer(i, a, true)}
                  </div>`;
              }).join('')}
            </div>`;
        })()}
      </div>`;
  }

  function renderIssueBookSearchResults() {
    const box = document.getElementById('mcpeIssueBooksResults');
    if (!box) return;
    const q = (st.issueBookSearchQ || '').trim();
    if (q.length < 2) {
      box.innerHTML = '';
      return;
    }
    const dm = st.spec.death_max ? Number(st.spec.death_max) : null;
    const list = (_catalogCache || []).filter(b => {
      if (dm && b.death && Number(b.death) > dm) return false;
      return (b.title || '').includes(q) || (b.author || '').includes(q) || String(b.id) === q;
    }).slice(0, 12);
    if (!list.length) {
      box.innerHTML = `<small style="color:var(--text-muted);">لا توجد نتائج مطابقة${dm ? ` ضمن سقف ${dm}هـ` : ''}.</small>`;
      return;
    }
    box.innerHTML = list.map(b => `
      <button type="button" class="mcpe-book-hit" onclick="mcpEngAddIssueBook(${b.id}, '${esc(b.title).replace(/'/g, "\\'")}', '${esc(b.author || '').replace(/'/g, "\\'")}', ${b.death ? Number(b.death) : 'null'})">
        <span>#${b.id} ${esc(b.title)}</span>
        <small>${esc(b.author || '')}${b.death ? ` (ت ${b.death}هـ)` : ''}</small>
      </button>
    `).join('');
  }

  function ensureBriefingObj() {
    if (!st.spec.issue_briefing || typeof st.spec.issue_briefing !== 'object') {
      st.spec.issue_briefing = {
        issue_title: st.spec.issue_title || '',
        classification: '',
        issue_summary: '',
        classical_anchors: [],
        sub_issues: [],
        required_hadiths: [],
        required_athars: [],
        required_roots: [],
        suggested_books: [],
      };
    }
    return st.spec.issue_briefing;
  }

  function renderShamelaSearchResultsFor(targetKey) {
    const isRef = targetKey === 'reference_benchmark';
    const box = document.getElementById(isRef ? 'mcpeShamelaResults' : 'mcpeCritShamelaResults');
    if (!box) return;
    const q = (isRef ? st.shamelaSearchQ : st.critShamelaSearchQ || '').trim();
    if (q.length < 2) {
      box.innerHTML = `<small style="color:var(--text-muted);">اكتب حرفين على الأقل لتصفية كتب الشاملة…</small>`;
      return;
    }
    const list = (_catalogCache || []).filter(b =>
      (b.title || '').includes(q) || (b.author || '').includes(q) || String(b.id) === q
    ).slice(0, 12);
    if (!list.length) {
      box.innerHTML = `<small style="color:var(--text-muted);">لا توجد نتائج مطابقة.</small>`;
      return;
    }
    box.innerHTML = list.map(b => `
      <button type="button" class="mcpe-book-hit" onclick="mcpEngAddDualShamelaBook('${targetKey}', ${b.id}, '${esc(b.title).replace(/'/g, "\\'")}')">
        <span>#${b.id} ${esc(b.title)}</span>
        <small>${esc(b.author || '')}${b.death ? ` (ت ${b.death}هـ)` : ''}</small>
      </button>
    `).join('');
  }

  async function compileContractNow() {
    st.compileBusy = true;
    st.compiled = null;
    renderMcpEngineer();
    try {
      const r = await fetch('/api/projects/mcp-engineer/compile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mcp_spec: st.spec }),
      });
      if (!r.ok) throw new Error('تعذر تجميع العقد البحثي');
      st.compiled = await r.json();
    } catch (e) {
      if (typeof showToast === 'function') showToast('⚠️ ' + (e.message || 'خطأ في التجميع'), 4000);
    } finally {
      st.compileBusy = false;
      renderMcpEngineer();
    }
  }

  async function runIssueBrief() {
    const title = (st.spec.issue_title || '').trim();
    if (!title) {
      if (typeof showToast === 'function') showToast('اكتب اسم المسألة أولًا', 3000);
      return;
    }
    st.briefBusy = true;
    renderMcpEngineer();
    try {
      const r = await fetch('/api/projects/mcp-engineer/brief-issue', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          issue_title: title,
          research_type: st.spec.research_type,
          time_scope: st.spec.time_scope,
          death_min: st.spec.death_min,
          death_max: st.spec.death_max,
          event_year_min: st.spec.event_year_min,
          event_year_max: st.spec.event_year_max,
          domain_options: st.spec.domain_options,
          reference_benchmark: st.spec.reference_benchmark,
          engineer_model: st.spec.engineer_model,
        }),
      });
      if (!r.ok) throw new Error('تعذر استطلاع المسألة');
      const d = await r.json();
      const prev = st.spec.issue_briefing || {};
      const next = d.briefing || {};
      const mergeUniq = (a, b) => Array.from(new Set([...(Array.isArray(a) ? a : []), ...(Array.isArray(b) ? b : [])]));
      const prevUserBooks = (Array.isArray(prev.suggested_books) ? prev.suggested_books : []).filter(x => x && x.reason_badge === 'إضافة الباحث');
      const nextBooks = Array.isArray(next.suggested_books) ? next.suggested_books : [];
      const mergedBooks = [...prevUserBooks, ...nextBooks.filter(nb => !prevUserBooks.some(pb => Number(pb.id) === Number(nb.id)))];
      st.spec.issue_briefing = Object.assign({}, next, {
        classical_anchors: mergeUniq(prev.classical_anchors, next.classical_anchors),
        sub_issues: mergeUniq(prev.sub_issues, next.sub_issues),
        suggested_books: mergedBooks,
      });
      if (typeof showToast === 'function') showToast('✅ اكتمل الاستطلاع العميق للمسألة ومظانّها', 3000);
    } catch (e) {
      if (typeof showToast === 'function') showToast('⚠️ ' + (e.message || 'تعذر الاستطلاع'), 4000);
    } finally {
      st.briefBusy = false;
      renderMcpEngineer();
    }
  }

  async function sendAutoMessage() {
    const inp = document.getElementById('mcpeAutoInput');
    const txt = (inp ? inp.value : '').trim();
    if (!txt || st.autoBusy) return;
    st.autoMessages.push({ role: 'user', content: txt });
    if (inp) inp.value = '';
    st.autoBusy = true;
    renderMcpEngineer();
    try {
      const r = await fetch('/api/projects/mcp-engineer/auto-plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: st.autoMessages,
          query: txt,
          engineer_model: st.spec.engineer_model,
        }),
      });
      if (!r.ok) throw new Error('تعذر التواصل مع المهندس');
      const d = await r.json();
      st.autoMessages.push({ role: 'assistant', content: d.reply || '' });
      if (d.creative_suggestions && typeof d.creative_suggestions === 'object') {
        st.autoCreative = d.creative_suggestions;
      }
      if (d.mcp_spec && typeof d.mcp_spec === 'object') {
        // الحفاظ على ما اختاره المستخدم يدويًا في خطوة البنش مارك والمقارنة النقدية ونموذج المهندس ووكلاء المقارنة
        const prevRef = st.spec.reference_benchmark;
        const prevCrit = st.spec.critical_comparison;
        const prevEngModel = st.spec.engineer_model;
        const prevCompAgents = st.spec.comparison_agents;
        st.spec = Object.assign(freshState().spec, st.spec, d.mcp_spec);
        if (prevEngModel) st.spec.engineer_model = prevEngModel;
        if (prevCompAgents) st.spec.comparison_agents = prevCompAgents;
        const prevRefCustom = prevRef && ((prevRef.internal_shamela || []).length || (prevRef.external_tavily || []).length || (prevRef.user_docs || []).length || prevRef.mode === 'none');
        if (prevRefCustom) st.spec.reference_benchmark = prevRef;
        const prevCritCustom = prevCrit && ((prevCrit.internal_shamela || []).length || (prevCrit.external_tavily || []).length || (prevCrit.user_docs || []).length);
        if (prevCritCustom) st.spec.critical_comparison = prevCrit;
        _ensureDualCompBuckets();
        st.autoHasSpec = true;
      }
    } catch (e) {
      st.autoMessages.push({ role: 'assistant', content: '⚠️ ' + (e.message || 'حدث خطأ') });
    } finally {
      st.autoBusy = false;
      renderMcpEngineer();
      const box = document.getElementById('mcpeAutoChatBox');
      if (box) box.scrollTop = box.scrollHeight;
    }
  }

  async function uploadUserDocFor(targetKey, inputEl) {
    _ensureDualCompBuckets();
    const isRef = targetKey === 'reference_benchmark';
    const file = inputEl && inputEl.files && inputEl.files[0];
    if (!file) return;
    const titleInp = document.getElementById(isRef ? 'mcpeUserDocTitle' : 'mcpeCritUserDocTitle');
    const draftTitle = isRef ? st.userDocTitleInput : st.critUserDocTitleInput;
    const docName = ((titleInp ? titleInp.value : '') || draftTitle || file.name.replace(/\.[^.]+$/, '')).trim();
    if (!docName) {
      if (typeof showToast === 'function') showToast('اكتب اسم الكتاب أو البحث أولًا', 3000);
      return;
    }
    if (isRef) st.userDocTitleInput = docName; else st.critUserDocTitleInput = docName;
    st.uploadTarget = targetKey;
    st.uploadProgressText = `⏳ جارٍ رفع «${docName}» وتحويله عبر القارئ الضوئي المحدد في الإعدادات…`;
    renderMcpEngineer();
    try {
      const form = new FormData();
      form.append('files', file);
      form.append('name', docName);
      form.append('dpi', '150');
      form.append('scope_mode', 'all');
      if (typeof docOcrSelection === 'function') {
        const ocr = docOcrSelection();
        if (ocr && ocr.engine) form.append('ocr_engine', ocr.engine);
        if (ocr && ocr.model) form.append('ocr_model', ocr.model);
      } else {
        form.append('ocr_engine', localStorage.getItem('almojtahed_ocr_engine') || 'local');
      }
      const res = await fetch('/api/documents/upload', { method: 'POST', body: form });
      if (!res.ok) throw new Error('فشل رفع الملف');
      const data = await res.json();
      const docId = data.id;
      st.uploadingDocId = docId;
      let ragTriggered = false;
      if (_uploadPollTimer) clearInterval(_uploadPollTimer);
      _uploadPollTimer = setInterval(async () => {
        try {
          const pr = await fetch(`/api/documents/${docId}/progress`);
          if (!pr.ok) return;
          const p = await pr.json();
          if (p.status === 'converting' || p.status === 'queued') {
            st.uploadProgressText = `📄 تحويل «${docName}» بالقارئ الضوئي: صفحة ${p.page || 0} من ${p.pages || '؟'}…`;
            renderMcpEngineer();
          } else if (p.status === 'done') {
            if (!ragTriggered && p.rag_status !== 'done' && p.rag_status !== 'building') {
              ragTriggered = true;
              st.uploadProgressText = `🧠 اكتمل التحويل النصي (${p.pages || 0} صفحة) — جارٍ بناء المتجهات للمقارنة الدلالية…`;
              renderMcpEngineer();
              fetch(`/api/documents/${docId}/rag/build`, { method: 'POST' }).catch(() => {});
            } else if (p.rag_status === 'building') {
              st.uploadProgressText = `🧠 بناء المتجهات لـ «${docName}»: ${p.rag_done || 0}/${p.rag_total || '؟'} مقطعًا…`;
              renderMcpEngineer();
            } else {
              clearInterval(_uploadPollTimer); _uploadPollTimer = null;
              st.uploadProgressText = `✅ «${docName}» جاهز ومفهرس بالمتجهات!`;
              const bucket = st.spec[targetKey];
              if (isRef) bucket.mode = 'custom'; else bucket.none = false;
              if (!bucket.user_docs.some(x => x.id === docId) && bucket.user_docs.length < 3) {
                bucket.user_docs.push({ id: docId, name: docName, mode: isRef ? 'silent' : 'explicit' });
              }
              if (isRef) st.userDocTitleInput = ''; else st.critUserDocTitleInput = '';
              await refreshUserDocs();
              renderMcpEngineer();
            }
          } else if (p.status === 'error') {
            clearInterval(_uploadPollTimer); _uploadPollTimer = null;
            st.uploadProgressText = `⚠️ تعذر تحويل الملف: ${p.error || 'خطأ غير متوقع'}`;
            renderMcpEngineer();
          }
        } catch (_) {}
      }, 2000);
    } catch (e) {
      st.uploadProgressText = `⚠️ ${e.message || 'تعذر رفع الملف'}`;
      renderMcpEngineer();
    }
  }

  async function saveAndLaunch(launchNow) {
    if (!st.compiled) return;
    const { agent_group, project, contract_summary } = st.compiled;
    try {
      // 1) حفظ مجموعة الوكلاء MCP الجديدة في قاعدة البيانات والذاكرة الحية
      let groups = [];
      try {
        const gr = await fetch('/api/agent-groups');
        if (gr.ok) {
          const gd = await gr.json();
          groups = Array.isArray(gd) ? gd : (gd.groups || []);
        }
      } catch (_) {}
      groups = groups.filter(g => g && g.id !== agent_group.id);
      groups.unshift(agent_group);
      await fetch('/api/agent-groups', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ groups }),
      });
      if (typeof window.agentGroups !== 'undefined' && Array.isArray(window.agentGroups)) {
        window.agentGroups.unshift(agent_group);
      }
      if (typeof loadAgentGroups === 'function') {
        try { await loadAgentGroups(); } catch (_) {}
      }

      // 2) حفظ المشروع في قائمة المشاريع
      if (typeof saveProjectToStorage === 'function') {
        await saveProjectToStorage(project);
      } else {
        await fetch('/api/projects', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project }),
        });
      }
      if (typeof loadProjectsData === 'function') {
        try { await loadProjectsData(); } catch (_) {}
      }

      closeMcpResearchEngineer();
      if (typeof showToast === 'function') {
        showToast(launchNow ? `🚀 تم بناء الفريق «${agent_group.name}» وفتح المحادثة البحثية` : `💾 تم حفظ المشروع والفريق «${agent_group.name}» بنجاح`, 4500);
      }

      if (!launchNow) return;

      // 3) الانتقال المباشر إلى المحادثة وتهيئتها على الفريق الجديد والضوابط
      if (typeof switchMainTab === 'function') switchMainTab('chat');
      setTimeout(() => {
        try {
          if (typeof createNewChatSession === 'function') {
            createNewChatSession(true, contract_summary.title || agent_group.name);
          }
          // ربط المحادثة بمجموعة الوكلاء الجديدة
          const grpSel = document.getElementById('chatAgentGroupSelect');
          if (grpSel) {
            if (!Array.from(grpSel.options).some(o => o.value === agent_group.id)) {
              const opt = document.createElement('option');
              opt.value = agent_group.id;
              opt.textContent = agent_group.name;
              grpSel.appendChild(opt);
            }
            grpSel.value = agent_group.id;
            grpSel.dispatchEvent(new Event('change'));
          }
          if (typeof localStorage !== 'undefined') {
            localStorage.setItem('almojtahed_selected_group', agent_group.id);
          }
          // ضبط سقف الوفاة وسعة البحث في واجهة المحادثة
          const dmCb = document.getElementById('chatDeathMaxOptCheckbox');
          const dmYr = document.getElementById('chatDeathMaxYearInput');
          if (dmCb && dmYr) {
            if (contract_summary.death_max) {
              dmCb.checked = true;
              dmYr.value = String(contract_summary.death_max);
            } else {
              dmCb.checked = false;
            }
            dmCb.dispatchEvent(new Event('change'));
          }
          if (typeof setChatResearchDepth === 'function' && contract_summary.depth) {
            setChatResearchDepth(contract_summary.depth);
          }
          // مزامنة خيار الطباعة الأكاديمية المنسقة مع الحواشي حسب اختيار العقد
          const pfCb = document.getElementById('chatPrintFormatCheckbox');
          if (pfCb && contract_summary.output_format) {
            pfCb.checked = (contract_summary.output_format === 'footnotes');
            pfCb.dispatchEvent(new Event('change'));
          }
          // تعبئة سؤال المسألة المعيّنة وإطلاقه تلقائيًا إن وُجد
          const chatInp = document.getElementById('chatUserInput');
          if (chatInp && contract_summary.launch_prompt) {
            chatInp.value = contract_summary.launch_prompt;
            chatInp.focus();
            if (typeof sendChatMessage === 'function') {
              setTimeout(() => sendChatMessage(), 350);
            }
          } else if (chatInp) {
            chatInp.placeholder = `فريق «${agent_group.name}» جاهز — اكتب مسألتك هنا…`;
            chatInp.focus();
          }
        } catch (err) {
          console.warn('MCP Engineer launch hook error:', err);
        }
      }, 280);
    } catch (e) {
      if (typeof showToast === 'function') showToast('⚠️ تعذر حفظ العقد: ' + (e.message || ''), 4500);
    }
  }

  // Expose clean window API
  window.openMcpResearchEngineer = openMcpResearchEngineer;
  window.closeMcpResearchEngineer = closeMcpResearchEngineer;
  window.openLegacyResearchArchitect = openLegacyResearchArchitect;
  window.openManuscriptsArchitect = openManuscriptsArchitect;
  window.mcpEngApplyPreset = applyPreset;
  window.mcpEngSwitchMode = function (m) { st.mode = m; if (m === 'custom' && st.step < 1) st.step = 1; renderMcpEngineer(); };
  window.mcpEngJumpStep = function (n) { st.step = n; if (n === 12) compileContractNow(); else renderMcpEngineer(); };
  window.mcpEngPrevStep = function () { if (st.step > 1) { st.step--; renderMcpEngineer(); } };
  window.mcpEngNextStep = function () {
    if (st.step < 11) { st.step++; renderMcpEngineer(); }
    else { st.step = 12; compileContractNow(); }
  };
  window.mcpEngGoToContract = function () { st.mode = 'custom'; st.step = 11; renderMcpEngineer(); };
  window.mcpEngSetFinalAdjustments = function (v) {
    st.spec.final_adjustments = String(v || '');
    const btn = document.querySelector('#mcpEngineerFooter .btn-primary-gradient');
    if (btn && st.step === 11) {
      btn.textContent = st.spec.final_adjustments.trim() ? 'تطبيق الضبط وبناء العقد البحثي ⚡' : 'بناء بطاقة العقد البحثي والفريق ⚡';
    }
  };
  window.mcpEngClearFinalAdjustments = function () {
    st.spec.final_adjustments = '';
    renderMcpEngineer();
  };
  window.mcpEngAppendFinalHint = function (idx) {
    const hints = [
      'أضف الكتب التالية من الشاملة إلى الوكيل المختص: ',
      'عدّل توجيه المدير ليلتزم بالتالي: ',
      'أضف وكيلًا تخصصيًا إضافيًا لمهمة: ',
      'زِد عدد الجولات والشواهد في وكيل: ',
      'التزم بالاحترازات المنهجية التالية: ',
      'احذف أو استبعد من الفريق/الكتب ما يلي: ',
    ];
    const h = hints[idx] || '';
    const cur = String(st.spec.final_adjustments || '').trim();
    st.spec.final_adjustments = cur ? `${cur}\n- ${h}` : `- ${h}`;
    renderMcpEngineer();
    setTimeout(() => {
      const ta = document.getElementById('mcpeFinalAdjustmentsInput');
      if (ta) { ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length); }
    }, 20);
  };
  window.mcpEngOpenSpecInWizard = function () { st.mode = 'custom'; st.step = 1; renderMcpEngineer(); };
  window.mcpEngToggleAutoBench = function () { st.autoBenchOpen = !st.autoBenchOpen; renderMcpEngineer(); };
  window.mcpEngSetAutoBenchTab = function (t) { st.autoBenchTarget = t; renderMcpEngineer(); };
  window.mcpEngSendAuto = sendAutoMessage;
  window.mcpEngRunIssueBrief = runIssueBrief;
  window.mcpEngSaveAndLaunch = saveAndLaunch;
  window.mcpEngSetType = function (t) {
    st.spec.research_type = t;
    const defOpt = (DOMAIN_OPTIONS_MAP[t] && DOMAIN_OPTIONS_MAP[t].options[0]) ? DOMAIN_OPTIONS_MAP[t].options[0].id : 'comparative';
    st.spec.domain_options = t === 'fiqh' ? ['comparative'] : (t === 'lugha' ? ['lexicon', 'adab', 'poets_tabaqat'] : [defOpt]);
    renderMcpEngineer();
  };
  window.mcpEngSetTime = function (id, dm) {
    st.spec.time_scope = id;
    if (id !== 'custom') {
      st.spec.death_min = null;
      st.spec.death_max = dm;
    }
    renderMcpEngineer();
  };
  window.mcpEngSetField = function (k, v, rerender) {
    st.spec[k] = v;
    if (rerender) renderMcpEngineer();
  };
  window.mcpEngToggleDomain = function (id) {
    let arr = Array.isArray(st.spec.domain_options) ? [...st.spec.domain_options] : [];
    if (id === 'comparative') {
      arr = arr.includes('comparative') ? [] : ['comparative'];
    } else {
      arr = arr.filter(x => x !== 'comparative');
      if (arr.includes(id)) arr = arr.filter(x => x !== id);
      else arr.push(id);
    }
    st.spec.domain_options = arr;
    renderMcpEngineer();
  };
  window.mcpEngToggleAux = function (id) {
    let arr = Array.isArray(st.spec.aux_sciences) ? [...st.spec.aux_sciences] : [];
    if (id === 'none') {
      arr = ['none'];
    } else {
      arr = arr.filter(x => x !== 'none');
      if (arr.includes(id)) arr = arr.filter(x => x !== id);
      else arr.push(id);
      if (!arr.length) arr = ['none'];
    }
    st.spec.aux_sciences = arr;
    renderMcpEngineer();
  };
  window.mcpEngSetRefBenchMode = function (mode) {
    _ensureDualCompBuckets();
    st.spec.reference_benchmark.mode = mode;
    if (mode === 'auto' || mode === 'none') {
      st.spec.reference_benchmark.internal_shamela = [];
      st.spec.reference_benchmark.external_tavily = [];
      st.spec.reference_benchmark.user_docs = [];
    }
    renderMcpEngineer();
  };
  window.mcpEngClearCriticalComp = function () {
    st.spec.critical_comparison = { none: true, internal_shamela: [], external_tavily: [], user_docs: [] };
    renderMcpEngineer();
  };
  window.mcpEngFilterShamelaFor = function (targetKey, q) {
    if (targetKey === 'reference_benchmark') st.shamelaSearchQ = q;
    else st.critShamelaSearchQ = q;
    ensureBooksCatalog().then(() => renderShamelaSearchResultsFor(targetKey));
  };
  window.mcpEngAddDualShamelaBook = function (targetKey, id, title) {
    _ensureDualCompBuckets();
    const bucket = st.spec[targetKey];
    if (bucket.internal_shamela.length >= 3) {
      if (typeof showToast === 'function') showToast('الحد الأقصى 3 كتب من الشاملة', 2800);
      return;
    }
    if (bucket.internal_shamela.some(x => x.id === id)) {
      if (typeof showToast === 'function') showToast('هذا الكتاب مضاف مسبقًا', 2200);
      return;
    }
    if (targetKey === 'reference_benchmark') bucket.mode = 'custom';
    else bucket.none = false;
    bucket.internal_shamela.push({ id, title, mode: targetKey === 'reference_benchmark' ? 'silent' : 'explicit' });
    if (typeof showToast === 'function') {
      showToast(targetKey === 'critical_comparison' ? `⚖️ أُضيف «${title}» إلى المقارنة النقدية` : `📐 أُضيف «${title}» إلى المقارنة المرجعية (القدوة)`, 2800);
    }
    renderMcpEngineer();
  };
  window.mcpEngSyncTavily = function (targetKey, v) {
    if (targetKey === 'reference_benchmark') st.tavilyInput = v;
    else st.critTavilyInput = v;
  };
  window.mcpEngAddDualTavily = function (targetKey) {
    _ensureDualCompBuckets();
    const isRef = targetKey === 'reference_benchmark';
    const bucket = st.spec[targetKey];
    const v = String(isRef ? st.tavilyInput : st.critTavilyInput || '').trim();
    if (!v || bucket.external_tavily.length >= 3) return;
    if (isRef) { bucket.mode = 'custom'; st.tavilyInput = ''; }
    else { bucket.none = false; st.critTavilyInput = ''; }
    bucket.external_tavily.push(v);
    renderMcpEngineer();
  };
  window.mcpEngToggleDualUserDoc = function (targetKey, id, name) {
    _ensureDualCompBuckets();
    const isRef = targetKey === 'reference_benchmark';
    const bucket = st.spec[targetKey];
    const idx = bucket.user_docs.findIndex(x => x.id === id);
    if (idx >= 0) {
      bucket.user_docs.splice(idx, 1);
    } else {
      if (bucket.user_docs.length >= 3) {
        if (typeof showToast === 'function') showToast('الحد الأقصى 3 ملفات مرفوعة', 2800);
        return;
      }
      if (isRef) bucket.mode = 'custom'; else bucket.none = false;
      bucket.user_docs.push({ id, name, mode: isRef ? 'silent' : 'explicit' });
    }
    renderMcpEngineer();
  };
  window.mcpEngRemoveDualComp = function (targetKey, listKey, idx) {
    _ensureDualCompBuckets();
    const bucket = st.spec[targetKey];
    if (bucket && Array.isArray(bucket[listKey])) bucket[listKey].splice(idx, 1);
    const total = bucket.internal_shamela.length + bucket.external_tavily.length + bucket.user_docs.length;
    if (!total) {
      if (targetKey === 'reference_benchmark') bucket.mode = 'auto';
      else bucket.none = true;
    }
    renderMcpEngineer();
  };
  window.mcpEngUploadUserDocFor = uploadUserDocFor;
  window.mcpEngSyncDraft = function (k, v) { st[k] = v; };
  window.mcpEngAddBriefItem = function (field) {
    const key = field === 'classical_anchors' ? 'issueAnchorInput' : 'issueSubInput';
    const val = String(st[key] || '').trim();
    if (!val) return;
    const br = ensureBriefingObj();
    if (!Array.isArray(br[field])) br[field] = [];
    if (!br[field].includes(val)) br[field].push(val);
    st[key] = '';
    renderMcpEngineer();
  };
  window.mcpEngFilterIssueBooks = function (q) {
    st.issueBookSearchQ = q;
    renderIssueBookSearchResults();
  };
  window.mcpEngAddIssueBook = function (id, title, author, death) {
    const br = ensureBriefingObj();
    if (!Array.isArray(br.suggested_books)) br.suggested_books = [];
    if (br.suggested_books.some(x => Number(x.id) === Number(id))) return;
    br.suggested_books.unshift({
      id: Number(id),
      title: title || '',
      author: author || '',
      death: death || null,
      reason_badge: 'إضافة الباحث',
      reason: 'كتاب خاص بالمسألة أضافه الباحث يدويًا من فهرس الشاملة',
    });
    st.issueBookSearchQ = '';
    renderMcpEngineer();
  };
  window.mcpEngDropBriefItem = function (field, idx) {
    if (st.spec.issue_briefing && Array.isArray(st.spec.issue_briefing[field])) {
      st.spec.issue_briefing[field].splice(idx, 1);
      renderMcpEngineer();
    }
  };
  window.mcpEngSetCompAgent = function (agentKey, field, val) {
    _ensureDualCompBuckets();
    if (!st.spec.comparison_agents[agentKey]) return;
    st.spec.comparison_agents[agentKey][field] = val;
    if (field === 'model') {
      const mInfo = COMPARISON_AGENT_MODELS.find(x => x.id === val);
      st.spec.comparison_agents[agentKey].context_tokens = (mInfo && mInfo.ctx.includes('200')) ? 200000 : 1048576;
    }
    renderMcpEngineer();
  };
  window.mcpEngQuickAddTavily = function (targetKey, query) {
    _ensureDualCompBuckets();
    const q = String(query || '').trim();
    const bucket = st.spec[targetKey];
    if (!q || !bucket) return;
    if (bucket.external_tavily.includes(q)) {
      if (typeof showToast === 'function') showToast('هذا المصدر مضاف مسبقًا', 2200);
      return;
    }
    if (bucket.external_tavily.length >= 3) {
      if (typeof showToast === 'function') showToast('الحد الأقصى 3 مصادر عبر تافيلي', 2800);
      return;
    }
    if (targetKey === 'reference_benchmark') bucket.mode = 'custom';
    else bucket.none = false;
    bucket.external_tavily.push(q);
    if (typeof showToast === 'function') {
      showToast(targetKey === 'critical_comparison' ? '⚖️ أُضيف المصدر إلى المقارنة النقدية عبر تافيلي' : '📐 أُضيف المصدر إلى المقارنة المرجعية عبر تافيلي', 2800);
    }
    renderMcpEngineer();
  };
  window.mcpEngQuickAddSubIssue = function (text) {
    const val = String(text || '').trim();
    if (!val) return;
    const br = ensureBriefingObj();
    if (!Array.isArray(br.sub_issues)) br.sub_issues = [];
    if (!br.sub_issues.includes(val)) br.sub_issues.push(val);
    if (typeof showToast === 'function') showToast('🌿 أُضيفت الزاوية البحثية كفرع واجب الاستيفاء', 2600);
    renderMcpEngineer();
  };

  // =========================================================================
  // ✏️ تحرير الوكلاء في شاشة المراجعة + قائمة النماذج المنسدلة بالبحث والفلتر
  // =========================================================================
  let _mcpeModelPickerState = { agIdx: -1, provider: 'all', query: '' };

  function _syncCompiledAfterAgentEdit() {
    if (!st.compiled || !st.compiled.agent_group) return;
    const grp = st.compiled.agent_group;
    const agents = Array.isArray(grp.agents) ? grp.agents : [];
    const proj = st.compiled.project || {};
    const cs = st.compiled.contract_summary || {};
    const dir = agents.find(a => a && (a.is_director || a.role === 'director'));
    const refA = agents.find(a => a && (a.role === 'reference_benchmark_agent' || a.kind === 'reference_benchmark'));
    const critA = agents.find(a => a && (a.role === 'critical_comparison_agent' || a.kind === 'critical_comparison'));
    if (dir && proj.director) {
      proj.director.name = dir.name;
      proj.director.model = dir.model;
      proj.director.thinking = dir.thinking;
      proj.director.search_mode = dir.search_mode;
      proj.director.extract_count = dir.extract_count;
      proj.director.system_prompt = dir.system_prompt || dir.systemPrompt || '';
    }
    if (proj.subagents_group) {
      proj.subagents_group.agents = agents;
    }
    const syncCompMeta = (targetContract) => {
      if (!targetContract || typeof targetContract !== 'object') return;
      if (!targetContract.comparison_agents || typeof targetContract.comparison_agents !== 'object') {
        targetContract.comparison_agents = {};
      }
      if (refA) {
        targetContract.comparison_agents.reference_benchmark_agent = Object.assign(
          {}, targetContract.comparison_agents.reference_benchmark_agent || {},
          { name: refA.name, model: refA.model, thinking: refA.thinking, enabled: refA.enabled !== false, system_prompt: refA.system_prompt || '' }
        );
      }
      if (critA) {
        targetContract.comparison_agents.critical_comparison_agent = Object.assign(
          {}, targetContract.comparison_agents.critical_comparison_agent || {},
          { name: critA.name, model: critA.model, thinking: critA.thinking, enabled: critA.enabled !== false, system_prompt: critA.system_prompt || '' }
        );
      }
    };
    syncCompMeta(grp.mcp_contract);
    syncCompMeta(proj.mcp_contract);
    const specs = agents.filter(a => a && !a.is_director && !['director', 'tools_manager', 'reference_benchmark_agent', 'reference_benchmark', 'critical_comparison_agent', 'critical_comparison'].includes(String(a.role || a.kind || '').toLowerCase()));
    const activeSpecs = specs.filter(a => a.enabled !== false && a.active !== false);
    const uniqModels = [...new Set(agents.filter(a => a && a.enabled !== false && a.model).map(a => a.model))];
    const bookSet = new Set();
    agents.forEach(a => (a && (a.booksScope || a.books) || []).forEach(b => bookSet.add(b)));
    cs.agents_count = activeSpecs.length;
    cs.models_count = uniqModels.length;
    cs.unique_models = uniqModels;
    cs.total_books = bookSet.size;
  }

  window.mcpEngUpdateCompiledAgent = function (agIdx, field, val) {
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    if (!Array.isArray(agents) || !agents[agIdx]) return;
    const ag = agents[agIdx];
    if (field === 'enabled') {
      ag.enabled = !!val;
      ag.active = !!val;
    } else if (field === 'extract_count') {
      const n = Math.max(0, Math.min(500, parseInt(val, 10) || 0));
      ag.extract_count = n; ag.top_k = n; ag.topK = n;
    } else if (field === 'rounds') {
      const r = Math.max(1, Math.min(9, parseInt(val, 10) || 2));
      ag.max_rounds = r;
      ag.user_max_rounds = r;
    } else if (field === 'search_mode') {
      ag.search_mode = String(val || 'hybrid');
      ag.use_hybrid = (ag.search_mode !== 'semantic');
    } else if (field === 'system_prompt') {
      ag.system_prompt = String(val || '');
      ag.systemPrompt = String(val || '');
    } else if (field === 'model') {
      ag.model = String(val || '').trim();
    } else {
      ag[field] = val;
    }
    _syncCompiledAfterAgentEdit();
    renderMcpEngineer();
  };

  window.mcpEngToggleAgentDrawer = function (agIdx) {
    if (!st.expandedAgentIdxs) st.expandedAgentIdxs = {};
    st.expandedAgentIdxs[agIdx] = !st.expandedAgentIdxs[agIdx];
    renderMcpEngineer();
  };

  window.mcpEngRemoveCompiledAgent = function (agIdx) {
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    if (!Array.isArray(agents) || !agents[agIdx]) return;
    agents.splice(agIdx, 1);
    st.expandedAgentIdxs = {};
    _syncCompiledAfterAgentEdit();
    renderMcpEngineer();
  };

  window.mcpEngAddCustomCompiledAgent = function () {
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    if (!Array.isArray(agents)) return;
    const cs = st.compiled.contract_summary || {};
    const defR = cs.depth === 'detailed' ? 4 : (cs.depth === 'brief' ? 2 : 3);
    const newAg = {
      id: 'ag_custom_' + Date.now(),
      name: 'وكيل تخصصي مخصّص',
      desc: 'وكيل أضافه الباحث يدويًا بمهمة وكتب مخصّصة',
      model: 'google/gemini-3.8-flash',
      role: 'specialist',
      is_director: false,
      kind: '',
      use_mcp: true,
      enabled: true,
      active: true,
      thinking: 'medium',
      extract_count: 100,
      top_k: 100,
      topK: 100,
      pool_size: 1200,
      poolSize: 1200,
      search_mode: 'hybrid',
      use_hybrid: true,
      temp: 0.2,
      max_tokens: 8192,
      maxTokens: 8192,
      context_tokens: 1048576,
      max_rounds: defR,
      user_max_rounds: defR,
      books: [],
      booksScope: [],
      system_prompt: 'أنت وكيل بحث تخصصي في مكتبة الشاملة. استخرج الشواهد الحرفية الموثّقة بدقة من نطاق كتبك مع الإحالة القياسية: اسم الكتاب (الجزء-الصفحة) بأرقام لاتينية.',
      systemPrompt: 'أنت وكيل بحث تخصصي في مكتبة الشاملة. استخرج الشواهد الحرفية الموثّقة بدقة من نطاق كتبك مع الإحالة القياسية: اسم الكتاب (الجزء-الصفحة) بأرقام لاتينية.',
    };
    agents.push(newAg);
    const idx = agents.length - 1;
    if (!st.expandedAgentIdxs) st.expandedAgentIdxs = {};
    st.expandedAgentIdxs[idx] = true;
    _syncCompiledAfterAgentEdit();
    renderMcpEngineer();
  };

  window.mcpEngRemoveAgentBook = function (agIdx, bookIdx) {
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    if (!Array.isArray(agents) || !agents[agIdx]) return;
    const ag = agents[agIdx];
    const arr = Array.isArray(ag.booksScope) ? [...ag.booksScope] : (Array.isArray(ag.books) ? [...ag.books] : []);
    arr.splice(bookIdx, 1);
    ag.books = arr;
    ag.booksScope = arr;
    _syncCompiledAfterAgentEdit();
    renderMcpEngineer();
  };

  window.mcpEngSearchBookForAgent = async function (agIdx, q) {
    if (!st.agentBookSearchQ) st.agentBookSearchQ = {};
    st.agentBookSearchQ[agIdx] = q || '';
    const box = document.getElementById('mcpeAgentBookHits_' + agIdx);
    if (!box) return;
    const term = String(q || '').trim();
    if (term.length < 2) { box.innerHTML = ''; return; }
    await loadCatalog();
    const dm = (st.compiled && st.compiled.contract_summary && st.compiled.contract_summary.death_max)
      ? Number(st.compiled.contract_summary.death_max) : null;
    const hits = (_catalogCache || []).filter(b => {
      if (dm && b.death && Number(b.death) > dm) return false;
      return (b.title || '').includes(term) || (b.author || '').includes(term) || String(b.id) === term;
    }).slice(0, 10);
    if (!hits.length) {
      box.innerHTML = '<small style="color:var(--text-muted);">لا توجد كتب مطابقة ضمن النطاق.</small>';
      return;
    }
    box.innerHTML = hits.map(b => {
      const lbl = `#${b.id} ${b.title}${b.author ? ' ل' + b.author : ''}`;
      return `<button type="button" class="mcpe-book-hit" onclick="mcpEngAddBookToAgent(${agIdx}, '${esc(lbl).replace(/'/g, "\\'")}')">
        <span>#${b.id} ${esc(b.title)}</span>
        <small>${esc(b.author || '')}${b.death ? ` (ت ${b.death}هـ)` : ''}</small>
      </button>`;
    }).join('');
  };

  window.mcpEngAddBookToAgent = function (agIdx, bookLabel) {
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    if (!Array.isArray(agents) || !agents[agIdx]) return;
    const ag = agents[agIdx];
    const arr = Array.isArray(ag.booksScope) ? [...ag.booksScope] : (Array.isArray(ag.books) ? [...ag.books] : []);
    if (!arr.includes(bookLabel)) arr.push(bookLabel);
    ag.books = arr;
    ag.booksScope = arr;
    if (st.agentBookSearchQ) st.agentBookSearchQ[agIdx] = '';
    _syncCompiledAfterAgentEdit();
    renderMcpEngineer();
  };

  async function _ensureOpenRouterModelsLoaded() {
    if (Array.isArray(window.openrouterModelsList) && window.openrouterModelsList.length > 0) {
      return window.openrouterModelsList;
    }
    try {
      const r = await fetch('/api/openrouter/models');
      if (r.ok) {
        const d = await r.json();
        if (Array.isArray(d.models) && d.models.length) {
          window.openrouterModelsList = d.models;
          return d.models;
        }
      }
    } catch (_) {}
    // احتياطي: القراءة من قائمة نماذج المحادثة إن كانت محملة في DOM
    const sel = document.getElementById('chatModelSelect');
    if (sel && sel.options && sel.options.length > 1) {
      return Array.from(sel.options).filter(o => o.value).map(o => ({
        id: o.value,
        name: o.textContent.trim() || o.value,
      }));
    }
    return [
      { id: 'anthropic/claude-sonnet-5.5', name: 'Claude Sonnet 5.5' },
      { id: 'google/gemini-4-neon', name: 'Gemini 4 Neon' },
      { id: 'google/gemini-3.8-flash', name: 'Gemini 3.8 Flash' },
      { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash' },
      { id: 'openai/gpt-6.1-terra', name: 'GPT-6.1 Terra' },
      { id: 'deepseek/deepseek-r1', name: 'DeepSeek R1' },
    ];
  }

  function _ensureMcpeModelPickerEl() {
    let pop = document.getElementById('mcpeModelPickerPopover');
    if (pop) return pop;
    pop = document.createElement('div');
    pop.id = 'mcpeModelPickerPopover';
    pop.className = 'custom-model-dropdown-menu mcpe-model-picker-popover';
    pop.innerHTML = `
      <div class="model-dropdown-search-box">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
          <circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>
        </svg>
        <input type="text" id="mcpeModelPickerSearch" class="model-dropdown-search-input"
          placeholder="تصفية سريعة: اكتب اسم النموذج أو المزود (claude, gemini, gpt)…"
          autocomplete="off" spellcheck="false">
        <button type="button" class="model-dropdown-search-clear" id="mcpeModelPickerClear" title="مسح">×</button>
      </div>
      <div class="mcpe-mp-chips" id="mcpeModelPickerChips">
        <button type="button" class="mcpe-mp-chip is-active" data-prov="all">الكل</button>
        <button type="button" class="mcpe-mp-chip" data-prov="anthropic">Anthropic</button>
        <button type="button" class="mcpe-mp-chip" data-prov="google">Google</button>
        <button type="button" class="mcpe-mp-chip" data-prov="openai">OpenAI</button>
        <button type="button" class="mcpe-mp-chip" data-prov="deepseek">DeepSeek</button>
        <button type="button" class="mcpe-mp-chip" data-prov="qwen">Qwen</button>
        <button type="button" class="mcpe-mp-chip" data-prov="x-ai">xAI</button>
        <button type="button" class="mcpe-mp-chip" data-prov="free">مجاني</button>
      </div>
      <div class="custom-model-options-list" id="mcpeModelPickerList"></div>
    `;
    document.body.appendChild(pop);

    const inp = pop.querySelector('#mcpeModelPickerSearch');
    const clr = pop.querySelector('#mcpeModelPickerClear');
    inp.addEventListener('input', () => {
      _mcpeModelPickerState.query = inp.value || '';
      clr.style.display = _mcpeModelPickerState.query.trim() ? 'inline-block' : 'none';
      _renderMcpeModelPickerList();
    });
    inp.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        _closeMcpeModelPicker();
      } else if (ev.key === 'Enter') {
        ev.preventDefault();
        const first = pop.querySelector('#mcpeModelPickerList .custom-model-item');
        if (first) first.click();
      }
    });
    clr.addEventListener('click', () => {
      inp.value = '';
      _mcpeModelPickerState.query = '';
      clr.style.display = 'none';
      _renderMcpeModelPickerList();
      inp.focus();
    });
    pop.querySelectorAll('.mcpe-mp-chip').forEach(btn => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        _mcpeModelPickerState.provider = btn.dataset.prov || 'all';
        pop.querySelectorAll('.mcpe-mp-chip').forEach(b => b.classList.toggle('is-active', b === btn));
        _renderMcpeModelPickerList();
      });
    });
    document.addEventListener('click', (ev) => {
      if (pop.style.display === 'flex' && !pop.contains(ev.target) && !ev.target.closest('.mcpe-model-btn')) {
        _closeMcpeModelPicker();
      }
    });
    return pop;
  }

  function _closeMcpeModelPicker() {
    const pop = document.getElementById('mcpeModelPickerPopover');
    if (pop) pop.style.display = 'none';
    if (typeof hideModelHoverCard === 'function') hideModelHoverCard(true);
    _mcpeModelPickerState.agIdx = -1;
  }

  async function _renderMcpeModelPickerList() {
    const listEl = document.getElementById('mcpeModelPickerList');
    if (!listEl) return;
    const all = await _ensureOpenRouterModelsLoaded();
    const agents = st.compiled && st.compiled.agent_group && st.compiled.agent_group.agents;
    const curRaw = (Array.isArray(agents) && agents[_mcpeModelPickerState.agIdx])
      ? String(agents[_mcpeModelPickerState.agIdx].model || '') : '';
    const curClean = curRaw.replace(/^~/, '');
    const q = (_mcpeModelPickerState.query || '').trim().toLowerCase();
    const prov = _mcpeModelPickerState.provider || 'all';

    // استبعاد نماذج الصور/الصوت/التضمين إن توفرت دالة الفرز
    const textOnly = all.filter(m => {
      if (!m || !m.id) return false;
      if (typeof modelOutputKind === 'function' && modelOutputKind(m) !== 'text') return false;
      return true;
    });

    const filtered = textOnly.filter(m => {
      const idLow = String(m.id || '').toLowerCase();
      const nameLow = String(m.name || '').toLowerCase();
      const isFree = idLow.includes(':free') || (m.pricing && Number(m.pricing.prompt) === 0 && Number(m.pricing.completion) === 0);
      if (prov === 'free' && !isFree) return false;
      if (prov !== 'all' && prov !== 'free' && !idLow.startsWith(prov + '/')) return false;
      if (q && !idLow.includes(q) && !nameLow.includes(q)) return false;
      return true;
    });

    if (!filtered.length) {
      const rawCustom = (_mcpeModelPickerState.query || '').trim();
      listEl.innerHTML = `
        <div class="custom-model-empty-msg">
          لا يوجد نموذج مطابق لـ "<strong>${esc(rawCustom)}</strong>"
          ${rawCustom.includes('/') ? `<div style="margin-top:8px;"><button type="button" class="mcpe-mini-edit-btn is-add" onclick="mcpEngSelectPickedModel('${esc(rawCustom).replace(/'/g, "\\'")}')">استخدام المعرّف: ${esc(rawCustom)}</button></div>` : ''}
        </div>`;
      return;
    }

    const groups = new Map();
    filtered.slice(0, 180).forEach(m => {
      const p = String(m.id || '').includes('/') ? String(m.id).split('/')[0] : 'أخرى';
      const label = ({
        anthropic: 'Anthropic — Claude',
        google: 'Google — Gemini',
        openai: 'OpenAI — GPT',
        deepseek: 'DeepSeek',
        qwen: 'Qwen',
        'x-ai': 'xAI — Grok',
        'meta-llama': 'Meta — Llama',
      })[p] || p.toUpperCase();
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(m);
    });

    let html = '';
    groups.forEach((items, gTitle) => {
      html += `<div class="model-group-title">${esc(gTitle)} (${items.length})</div>`;
      items.forEach(m => {
        const isSel = (m.id === curClean || m.id === curRaw);
        const ctxNum = Number(m.context_length || 0);
        const ctxLbl = ctxNum >= 900000 ? '1M' : (ctxNum >= 1000 ? `${Math.round(ctxNum / 1000)}K` : '');
        const isFree = String(m.id).includes(':free') || (m.pricing && Number(m.pricing.prompt) === 0 && Number(m.pricing.completion) === 0);
        const tag = isFree ? 'مجاني' : ctxLbl;
        html += `
          <div class="custom-model-item ${isSel ? 'active' : ''}" data-model-id="${esc(m.id)}" data-model-name="${esc(m.name || m.id)}"
            onclick="mcpEngSelectPickedModel('${esc(m.id).replace(/'/g, "\\'")}')"
            onmouseenter="if(typeof showModelHoverCard==='function') showModelHoverCard(this, '${esc(m.id).replace(/'/g, "\\'")}')"
            onmouseleave="if(typeof hideModelHoverCard==='function') hideModelHoverCard()">
            <span class="custom-model-item-name" title="${esc(m.id)}">${esc(m.name || m.id)}</span>
            ${tag ? `<span class="custom-model-item-tag">${esc(tag)}</span>` : ''}
          </div>`;
      });
    });
    listEl.innerHTML = html;
  }

  window.mcpEngSelectPickedModel = function (modelId) {
    const idx = _mcpeModelPickerState.agIdx;
    _closeMcpeModelPicker();
    if (idx >= 0 && modelId) {
      window.mcpEngUpdateCompiledAgent(idx, 'model', modelId);
    }
  };

  window.mcpEngOpenAgentModelPicker = async function (event, agIdx) {
    if (event) event.stopPropagation();
    const pop = _ensureMcpeModelPickerEl();
    if (pop.style.display === 'flex' && _mcpeModelPickerState.agIdx === agIdx) {
      _closeMcpeModelPicker();
      return;
    }
    _mcpeModelPickerState = { agIdx, provider: 'all', query: '' };
    const inp = pop.querySelector('#mcpeModelPickerSearch');
    const clr = pop.querySelector('#mcpeModelPickerClear');
    if (inp) inp.value = '';
    if (clr) clr.style.display = 'none';
    pop.querySelectorAll('.mcpe-mp-chip').forEach(b => b.classList.toggle('is-active', b.dataset.prov === 'all'));

    const btn = event && event.currentTarget ? event.currentTarget : null;
    pop.style.display = 'flex';
    pop.style.flexDirection = 'column';
    if (btn) {
      const rect = btn.getBoundingClientRect();
      const w = Math.min(390, window.innerWidth - 16);
      const h = 410;
      const spaceBelow = window.innerHeight - rect.bottom;
      const top = (spaceBelow < h + 14 && rect.top > h) ? (rect.top - h - 6) : (rect.bottom + 6);
      const left = Math.min(Math.max(8, rect.right - w), window.innerWidth - w - 8);
      pop.style.width = w + 'px';
      pop.style.top = Math.max(8, top) + 'px';
      pop.style.left = left + 'px';
    }
    const listEl = pop.querySelector('#mcpeModelPickerList');
    if (listEl) listEl.innerHTML = '<div class="custom-model-empty-msg">⏳ جارٍ تحميل قائمة النماذج…</div>';
    await _renderMcpeModelPickerList();
    if (inp) setTimeout(() => inp.focus(), 30);
  };
})();
