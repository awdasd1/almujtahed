"""
=============================================================================
simat_engine.py — محرك «سمات» (Simat) لتطبيق المغني
=============================================================================
نظام المهارات المعياري المتوافق مع صيغة SKILL.md (Claude Desktop & Cursor Skills):
- تحليل وتصدير ملفات SKILL.md / SIMA.md (YAML Frontmatter + Markdown Body)
- فحص أمني آلي للمهارات المستوردة من GitHub أو الملفات المحلية
- استيراد وبحث مباشر عن المهارات في GitHub (anthropics/skills، awesome-claude-skills...)
- قوالب إخراج HTML عربية تفاعلية مستقلة (RTL) تعمل بلا إنترنت:
  * معاني الكلمات التفاعلية عند النقر (Popover معجمي بالجذر والمعنى والمصدر)
  * التقطيع العروضي التفاعلي لأبيات الشعر (البحر + التفعيلات + شريط الحركات والسكنات)
  * أطلس المقارنة الفقهية التفاعلي
  * بطاقات المذاكرة التفاعلية (Flashcards)
- حقن تدريجي في السياق (Progressive Disclosure) للمحادثات والأبحاث.
"""

from __future__ import annotations

import html
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

try:
    import seecode_scholarly as _seecode_mod
except ImportError:
    from web_ui import seecode_scholarly as _seecode_mod

SEECODE_SCHOLARLY_TEMPLATE = _seecode_mod.SEECODE_SCHOLARLY_TEMPLATE
is_seecode_sima = _seecode_mod.is_seecode_sima
is_seecode_isnad_sima = _seecode_mod.is_seecode_isnad_sima
is_seecode_fiqh_sima = _seecode_mod.is_seecode_fiqh_sima
extract_seecode_spec_json = _seecode_mod.extract_seecode_spec_json
render_seecode_html = _seecode_mod.render_seecode_html


# =============================================================================
# 1) قوالب HTML التفاعلية المستقلة (RTL — تعمل بلا إنترنت 100%)
# =============================================================================

SCHOLARLY_INTERACTIVE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl" data-sima-theme="parchment">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — المغني</title>
<style>
  :root {
    --bg: #f8f4ec;
    --surface: #fffdf8;
    --surface-2: #f2eadc;
    --ink: #1e2421;
    --muted: #5f6863;
    --border: rgba(34, 58, 49, 0.14);
    --accent: #0f6e56;
    --accent-soft: rgba(15, 110, 86, 0.10);
    --gold: #b88424;
    --gold-soft: rgba(184, 132, 36, 0.13);
    --ayah-bg: #eef7f2;
    --hadith-bg: #fdf6e7;
    --verse-bg: #f4f1fb;
    --verse-accent: #5b3ea6;
    --shadow: 0 12px 34px rgba(18, 34, 28, 0.08);
    --font-size: 18px;
  }
  [data-sima-theme="light"] {
    --bg: #f6f8fa;
    --surface: #ffffff;
    --surface-2: #eef2f6;
    --ink: #161d24;
    --muted: #586573;
    --border: rgba(22, 29, 36, 0.12);
    --ayah-bg: #edf8f3;
    --hadith-bg: #fff8eb;
    --verse-bg: #f4f3ff;
  }
  [data-sima-theme="night"] {
    --bg: #0f1614;
    --surface: #16211e;
    --surface-2: #1d2c28;
    --ink: #edf3ef;
    --muted: #9fb0a8;
    --border: rgba(237, 243, 239, 0.12);
    --accent: #38c195;
    --accent-soft: rgba(56, 193, 149, 0.16);
    --gold: #eab955;
    --gold-soft: rgba(234, 185, 85, 0.15);
    --ayah-bg: rgba(56, 193, 149, 0.11);
    --hadith-bg: rgba(234, 185, 85, 0.10);
    --verse-bg: rgba(149, 128, 255, 0.11);
    --verse-accent: #b8a3ff;
    --shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: "Amiri", "Traditional Arabic", "Almarai", "Geeza Pro", system-ui, serif;
    line-height: 1.95;
    font-size: var(--font-size);
    transition: background 0.25s ease, color 0.25s ease;
  }
  .sima-topbar {
    position: sticky;
    top: 0;
    z-index: 40;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    padding: 10px 20px;
    background: color-mix(in srgb, var(--surface) 92%, transparent);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--border);
    font-family: "Almarai", "Geeza Pro", system-ui, sans-serif;
  }
  .sima-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 800;
    font-size: 14px;
    color: var(--accent);
  }
  .sima-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--accent-soft);
    color: var(--accent);
    font-size: 12px;
    font-weight: 700;
  }
  .sima-controls {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .sima-btn {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--ink);
    border-radius: 9px;
    padding: 6px 11px;
    font-size: 12.5px;
    font-family: inherit;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.16s ease;
  }
  .sima-btn:hover { border-color: var(--accent); color: var(--accent); transform: translateY(-1px); }
  .sima-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .sima-search {
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--ink);
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 12.5px;
    font-family: inherit;
    width: 170px;
    outline: none;
  }
  .sima-search:focus { border-color: var(--accent); background: var(--surface); }

  .sima-layout {
    max-width: 1180px;
    margin: 26px auto 64px;
    padding: 0 18px;
    display: grid;
    grid-template-columns: 245px minmax(0, 1fr);
    gap: 24px;
    align-items: start;
  }
  @media (max-width: 900px) {
    .sima-layout { grid-template-columns: 1fr; }
    .sima-aside { position: static !important; }
  }
  .sima-aside {
    position: sticky;
    top: 72px;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 16px;
    box-shadow: var(--shadow);
    font-family: "Almarai", "Geeza Pro", system-ui, sans-serif;
  }
  .sima-aside h4 {
    margin: 0 0 10px;
    font-size: 13.5px;
    color: var(--accent);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .sima-toc {
    list-style: none;
    padding: 0;
    margin: 0 0 14px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    max-height: 44vh;
    overflow-y: auto;
  }
  .sima-toc a {
    display: block;
    text-decoration: none;
    color: var(--muted);
    font-size: 13px;
    padding: 5px 8px;
    border-radius: 8px;
    transition: all 0.15s ease;
  }
  .sima-toc a:hover { background: var(--accent-soft); color: var(--accent); }
  .sima-stats {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
    border-top: 1px dashed var(--border);
    padding-top: 12px;
  }
  .sima-stat {
    background: var(--surface-2);
    border-radius: 10px;
    padding: 8px 10px;
    text-align: center;
  }
  .sima-stat strong { display: block; font-size: 17px; color: var(--accent); }
  .sima-stat span { font-size: 11px; color: var(--muted); }

  .sima-article {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 36px 40px;
    box-shadow: var(--shadow);
  }
  @media (max-width: 640px) { .sima-article { padding: 22px 18px; } }
  .sima-hero {
    border-bottom: 2px solid var(--gold-soft);
    padding-bottom: 20px;
    margin-bottom: 26px;
    position: relative;
  }
  .sima-hero-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 999px;
    background: var(--gold-soft);
    color: var(--gold);
    font-family: "Almarai", sans-serif;
    font-size: 12px;
    font-weight: 800;
    margin-bottom: 10px;
  }
  .sima-hero h1 {
    margin: 0 0 8px;
    font-size: 2em;
    line-height: 1.4;
    color: var(--ink);
  }
  .sima-hero-sub {
    margin: 0;
    color: var(--muted);
    font-size: 0.88em;
    font-family: "Almarai", sans-serif;
  }
  .sima-hint-bar {
    margin-top: 14px;
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    font-family: "Almarai", sans-serif;
    font-size: 12px;
    color: var(--muted);
  }
  .sima-hint-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    border-radius: 8px;
    background: var(--surface-2);
  }

  .sima-body h2 {
    margin: 1.6em 0 0.65em;
    font-size: 1.38em;
    color: var(--accent);
    border-right: 4px solid var(--gold);
    padding-right: 12px;
    scroll-margin-top: 84px;
  }
  .sima-body h3 {
    margin: 1.3em 0 0.5em;
    font-size: 1.15em;
    color: var(--ink);
    scroll-margin-top: 84px;
  }
  .sima-body p { margin: 0 0 1em; text-align: justify; }

  /* بطاقات النصوص الشرعية والفوائد */
  .ayah-box {
    background: var(--ayah-bg);
    border: 1px solid color-mix(in srgb, var(--accent) 28%, transparent);
    border-right: 4px solid var(--accent);
    border-radius: 14px;
    padding: 14px 18px;
    margin: 16px 0;
    font-size: 1.12em;
    text-align: center;
  }
  .hadith-box {
    background: var(--hadith-bg);
    border: 1px solid color-mix(in srgb, var(--gold) 32%, transparent);
    border-right: 4px solid var(--gold);
    border-radius: 14px;
    padding: 14px 18px;
    margin: 16px 0;
  }
  .benefit-box, .ikhtilaf-box {
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-right: 4px solid var(--accent);
    border-radius: 14px;
    padding: 14px 18px;
    margin: 16px 0;
  }
  .ikhtilaf-box { border-right-color: var(--verse-accent); }

  /* معاني الكلمات التفاعلية عند الضغط */
  .lex {
    display: inline;
    cursor: pointer;
    color: var(--accent);
    font-weight: 700;
    background: var(--accent-soft);
    padding: 1px 6px;
    border-radius: 6px;
    border-bottom: 2px dotted var(--accent);
    transition: all 0.15s ease;
  }
  .lex:hover, .lex.is-open {
    background: var(--accent);
    color: #fff;
    border-bottom-color: transparent;
  }

  /* شارات الإحالات والمصادر التفاعلية */
  .ref-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    cursor: pointer;
    font-family: "Almarai", sans-serif;
    font-size: 0.72em;
    font-weight: 700;
    padding: 1px 9px;
    border-radius: 999px;
    background: var(--gold-soft);
    color: var(--gold);
    border: 1px solid color-mix(in srgb, var(--gold) 35%, transparent);
    vertical-align: middle;
    margin: 0 2px;
    transition: all 0.15s ease;
  }
  .ref-chip:hover { background: var(--gold); color: #fff; }

  /* بطاقة البيت الشعري والتقطيع العروضي التفاعلي */
  .verse {
    background: var(--verse-bg);
    border: 1px solid color-mix(in srgb, var(--verse-accent) 26%, transparent);
    border-right: 4px solid var(--verse-accent);
    border-radius: 16px;
    padding: 16px 20px;
    margin: 18px 0;
    transition: box-shadow 0.2s ease;
  }
  .verse:hover { box-shadow: 0 8px 24px rgba(91, 62, 166, 0.12); }
  .verse-lines {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 14px;
    font-size: 1.18em;
    font-weight: 700;
    text-align: center;
  }
  @media (max-width: 640px) {
    .verse-lines { grid-template-columns: 1fr; gap: 6px; }
    .verse-star { display: none; }
  }
  .verse-star { color: var(--verse-accent); opacity: 0.65; font-size: 0.85em; }
  .verse-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px dashed color-mix(in srgb, var(--verse-accent) 28%, transparent);
    font-family: "Almarai", sans-serif;
  }
  .verse-bahr-badge {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 12px;
    font-weight: 800;
    padding: 3px 10px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--verse-accent) 16%, transparent);
    color: var(--verse-accent);
  }
  .verse-toggle-btn {
    border: 1px solid color-mix(in srgb, var(--verse-accent) 42%, transparent);
    background: var(--surface);
    color: var(--verse-accent);
    border-radius: 9px;
    padding: 5px 12px;
    font-size: 12px;
    font-family: inherit;
    font-weight: 800;
    cursor: pointer;
    transition: all 0.16s ease;
  }
  .verse-toggle-btn:hover, .verse.is-open .verse-toggle-btn {
    background: var(--verse-accent);
    color: #fff;
  }
  .verse-arud-panel {
    display: none;
    margin-top: 12px;
    padding: 14px 16px;
    border-radius: 12px;
    background: var(--surface);
    border: 1px solid var(--border);
    font-family: "Almarai", sans-serif;
    font-size: 13.5px;
    line-height: 1.8;
    animation: simaFade 0.2s ease;
  }
  .verse.is-open .verse-arud-panel { display: block; }
  .arud-row { margin-bottom: 9px; }
  .arud-row:last-child { margin-bottom: 0; }
  .arud-label { font-weight: 800; color: var(--verse-accent); margin-left: 6px; }
  .arud-feet {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    margin-top: 6px;
  }
  .arud-foot {
    padding: 4px 11px;
    border-radius: 8px;
    background: var(--verse-bg);
    border: 1px solid color-mix(in srgb, var(--verse-accent) 28%, transparent);
    font-family: "Amiri", serif;
    font-size: 16px;
    font-weight: 700;
    color: var(--ink);
  }
  .arud-symbols {
    display: inline-flex;
    flex-wrap: wrap;
    gap: 4px;
    direction: rtl;
    margin-top: 4px;
  }
  .arud-sym-h {
    display: inline-flex; align-items: center; justify-content: center;
    width: 22px; height: 22px; border-radius: 6px;
    background: rgba(15, 110, 86, 0.14); color: var(--accent); font-weight: 800; font-size: 13px;
  }
  .arud-sym-s {
    display: inline-flex; align-items: center; justify-content: center;
    width: 22px; height: 22px; border-radius: 6px;
    background: rgba(184, 132, 36, 0.16); color: var(--gold); font-weight: 800; font-size: 13px;
  }
  .arud-sym-sep { width: 10px; }

  /* نافذة المعجم المنبثقة الأنيقة */
  .sima-popover {
    position: fixed;
    z-index: 100;
    max-width: 340px;
    min-width: 240px;
    background: var(--surface);
    color: var(--ink);
    border: 1.5px solid var(--accent);
    border-radius: 16px;
    padding: 14px 16px;
    box-shadow: 0 20px 48px rgba(10, 26, 20, 0.24);
    font-family: "Almarai", sans-serif;
    display: none;
    animation: simaFade 0.16s ease;
  }
  .sima-popover.visible { display: block; }
  .sima-pop-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 8px;
    margin-bottom: 8px;
  }
  .sima-pop-word { font-size: 18px; font-weight: 800; color: var(--accent); font-family: "Amiri", serif; }
  .sima-pop-root {
    font-size: 11.5px; font-weight: 700; padding: 2px 9px; border-radius: 999px;
    background: var(--gold-soft); color: var(--gold);
  }
  .sima-pop-close {
    border: none; background: transparent; color: var(--muted); cursor: pointer; font-size: 16px; padding: 2px 6px;
  }
  .sima-pop-meaning { font-size: 13.5px; line-height: 1.75; margin: 0 0 8px; }
  .sima-pop-src { font-size: 11.5px; color: var(--muted); border-top: 1px dashed var(--border); padding-top: 6px; }

  /* درج معجم الصفحة الكامل */
  .sima-glossary-drawer {
    margin-top: 28px;
    border-top: 2px dashed var(--border);
    padding-top: 20px;
    font-family: "Almarai", sans-serif;
  }
  .sima-glossary-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
    gap: 10px;
    margin-top: 12px;
  }
  .sima-glossary-item {
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 12px;
    font-size: 13px;
  }
  .sima-glossary-item strong { color: var(--accent); font-size: 15px; font-family: "Amiri", serif; }
  mark.sima-hit { background: #fde047; color: #111; padding: 0 3px; border-radius: 4px; }

  @keyframes simaFade { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  @media print {
    .sima-topbar, .sima-aside, .sima-hint-bar, .verse-toggle-btn, .sima-popover { display: none !important; }
    .sima-layout { display: block; margin: 0; padding: 0; }
    .sima-article { box-shadow: none; border: none; padding: 0; }
    .verse-arud-panel { display: block !important; }
  }
</style>
</head>
<body>
  <header class="sima-topbar">
    <div class="sima-brand">
      <span>✨ سمات المغني</span>
      <span class="sima-pill">{{SIMA_NAME}}</span>
    </div>
    <div class="sima-controls">
      <input class="sima-search" id="simaSearchInput" type="search" placeholder="ابحث داخل الصفحة...">
      <button class="sima-btn" id="btnToggleAllArud" type="button">🎵 فتح كل التقطيعات</button>
      <button class="sima-btn" id="btnFontMinus" type="button" title="تصغير الخط">أ-</button>
      <button class="sima-btn" id="btnFontPlus" type="button" title="تكبير الخط">أ+</button>
      <button class="sima-btn active" data-theme-pick="parchment" type="button">ورق</button>
      <button class="sima-btn" data-theme-pick="light" type="button">نهاري</button>
      <button class="sima-btn" data-theme-pick="night" type="button">ليلي</button>
      <button class="sima-btn" onclick="window.print()" type="button">🖨️ طباعة</button>
    </div>
  </header>

  <div class="sima-layout">
    <aside class="sima-aside">
      <h4><span>📑 فهرس البحث</span></h4>
      <ul class="sima-toc" id="simaToc"></ul>
      <div class="sima-stats">
        <div class="sima-stat"><strong id="statLex">0</strong><span>كلمة مشروحة</span></div>
        <div class="sima-stat"><strong id="statVerse">0</strong><span>بيت مقطّع عروضيًا</span></div>
      </div>
    </aside>

    <main class="sima-article">
      <div class="sima-hero">
        <div class="sima-hero-badge">📜 إخراج تفاعلي · {{DATE}}</div>
        <h1>{{TITLE}}</h1>
        <p class="sima-hero-sub">{{SUBTITLE}}</p>
        <div class="sima-hint-bar">
          <span class="sima-hint-chip">💡 انقر على أي <strong style="color:var(--accent)">كلمة مظلّلة</strong> لعرض جذرها ومعناها المعجمي</span>
          <span class="sima-hint-chip">🎵 انقر <strong>«تقطيع عروضي»</strong> تحت أي بيت شعر لكشف بحره وتفعيلاته وحركاته</span>
        </div>
      </div>

      <article class="sima-body" id="simaBody">
        {{CONTENT}}
      </article>

      <section class="sima-glossary-drawer" id="simaGlossarySection" style="display:none;">
        <h3 style="margin:0;color:var(--accent);">📖 معجم الكلمات المشروحة في هذه الصفحة</h3>
        <div class="sima-glossary-grid" id="simaGlossaryGrid"></div>
      </section>
    </main>
  </div>

  <div class="sima-popover" id="simaPopover" role="dialog" aria-live="polite">
    <div class="sima-pop-head">
      <div>
        <span class="sima-pop-word" id="popWord"></span>
        <span class="sima-pop-root" id="popRoot"></span>
      </div>
      <button class="sima-pop-close" id="popClose" type="button" aria-label="إغلاق">✕</button>
    </div>
    <p class="sima-pop-meaning" id="popMeaning"></p>
    <div class="sima-pop-src" id="popSrc"></div>
  </div>

<script>
(function () {
  const body = document.getElementById('simaBody');
  const toc = document.getElementById('simaToc');
  const pop = document.getElementById('simaPopover');
  let activeLex = null;

  // 1) بناء فهرس العناوين تلقائيًا
  const headings = body.querySelectorAll('h2, h3');
  if (headings.length) {
    headings.forEach((h, idx) => {
      if (!h.id) h.id = 'sec-' + (idx + 1);
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = '#' + h.id;
      a.textContent = (h.tagName === 'H3' ? '↳ ' : '') + h.textContent.trim();
      li.appendChild(a);
      toc.appendChild(li);
    });
  } else {
    toc.innerHTML = '<li style="font-size:12px;color:var(--muted)">محتوى متصل</li>';
  }

  // 2) تهيئة بطاقات الأبيات الشعرية والتقطيع العروضي التفاعلي
  function renderPatternHtml(pattern) {
    if (!pattern) return '';
    return Array.from(pattern).map(ch => {
      if (ch === '/' || ch === '١' || ch === '1') return '<span class="arud-sym-h" title="متحرك">/</span>';
      if (ch === '0' || ch === 'o' || ch === 'O' || ch === '٥' || ch === '٠') return '<span class="arud-sym-s" title="ساكن">0</span>';
      if (ch === ' ') return '<span class="arud-sym-sep"></span>';
      return '<span style="padding:0 3px;color:var(--muted)">' + ch + '</span>';
    }).join('');
  }

  const verses = body.querySelectorAll('.verse');
  document.getElementById('statVerse').textContent = verses.length;
  verses.forEach((v) => {
    const raw = v.innerHTML.trim();
    const bahr = v.dataset.bahr || 'شعر عربي';
    const taqti = v.dataset.taqti || '';
    const pattern = v.dataset.pattern || '';
    const kitaba = v.dataset.kitaba || '';
    const notes = v.dataset.notes || '';
    const parts = raw.split(/\s*\*{2,3}\s*|\s*\|\s*/);
    const linesHtml = parts.length >= 2
      ? `<div class="verse-lines"><span>${parts[0]}</span><span class="verse-star">❖</span><span>${parts.slice(1).join(' ')}</span></div>`
      : `<div class="verse-lines" style="grid-template-columns:1fr;"><span>${raw}</span></div>`;
    const feetHtml = taqti
      ? `<div class="arud-feet">${taqti.split(/\s+/).filter(Boolean).map(f => `<span class="arud-foot">${f}</span>`).join('')}</div>`
      : '';
    v.innerHTML = `
      ${linesHtml}
      <div class="verse-bar">
        <span class="verse-bahr-badge">🎼 بحر ${bahr}</span>
        <button type="button" class="verse-toggle-btn">🎵 تقطيع عروضي</button>
      </div>
      <div class="verse-arud-panel">
        ${kitaba ? `<div class="arud-row"><span class="arud-label">الكتابة العروضية:</span><span>${kitaba}</span></div>` : ''}
        ${feetHtml ? `<div class="arud-row"><span class="arud-label">التفعيلات:</span>${feetHtml}</div>` : ''}
        ${pattern ? `<div class="arud-row"><span class="arud-label">الحركات والسكنات:</span><div class="arud-symbols">${renderPatternHtml(pattern)}</div></div>` : ''}
        ${notes ? `<div class="arud-row"><span class="arud-label">الزحاف والعلّة والفائدة:</span><span>${notes}</span></div>` : ''}
      </div>
    `;
    const btn = v.querySelector('.verse-toggle-btn');
    btn.addEventListener('click', () => {
      const open = v.classList.toggle('is-open');
      btn.textContent = open ? '🔼 إخفاء التقطيع' : '🎵 تقطيع عروضي';
    });
  });

  // زر فتح/إغلاق كل التقطيعات
  const allBtn = document.getElementById('btnToggleAllArud');
  let allOpen = false;
  allBtn.addEventListener('click', () => {
    allOpen = !allOpen;
    verses.forEach(v => {
      v.classList.toggle('is-open', allOpen);
      const b = v.querySelector('.verse-toggle-btn');
      if (b) b.textContent = allOpen ? '🔼 إخفاء التقطيع' : '🎵 تقطيع عروضي';
    });
    allBtn.textContent = allOpen ? '🔼 إغلاق كل التقطيعات' : '🎵 فتح كل التقطيعات';
  });

  // 3) تهيئة معاني الكلمات والإحالات التفاعلية المنبثقة
  function showPopover(target, word, root, meaning, src) {
    if (activeLex) activeLex.classList.remove('is-open');
    activeLex = target;
    target.classList.add('is-open');
    document.getElementById('popWord').textContent = word;
    const rootEl = document.getElementById('popRoot');
    rootEl.textContent = root ? ('الجذر: ' + root) : '';
    rootEl.style.display = root ? 'inline-block' : 'none';
    document.getElementById('popMeaning').textContent = meaning || 'لا يتوفر شرح إضافي.';
    const srcEl = document.getElementById('popSrc');
    srcEl.textContent = src ? ('📚 المصدر: ' + src) : '';
    srcEl.style.display = src ? 'block' : 'none';

    pop.classList.add('visible');
    const r = target.getBoundingClientRect();
    const pw = pop.offsetWidth || 300;
    const ph = pop.offsetHeight || 150;
    let left = Math.max(12, Math.min(window.innerWidth - pw - 12, r.left + r.width / 2 - pw / 2));
    let top = r.bottom + 10;
    if (top + ph > window.innerHeight - 12) top = Math.max(12, r.top - ph - 10);
    pop.style.left = left + 'px';
    pop.style.top = top + 'px';
  }

  function closePopover() {
    pop.classList.remove('visible');
    if (activeLex) { activeLex.classList.remove('is-open'); activeLex = null; }
  }

  const lexNodes = body.querySelectorAll('.lex');
  document.getElementById('statLex').textContent = lexNodes.length;
  const glossaryMap = new Map();
  lexNodes.forEach((el) => {
    const word = el.textContent.trim();
    const root = el.dataset.root || '';
    const meaning = el.dataset.meaning || el.getAttribute('title') || '';
    const src = el.dataset.src || '';
    if (word && meaning && !glossaryMap.has(word)) glossaryMap.set(word, { root, meaning, src });
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      showPopover(el, word, root, meaning, src);
    });
  });

  body.querySelectorAll('.ref-chip').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.stopPropagation();
      const book = el.dataset.book || el.textContent.trim();
      const loc = el.dataset.loc || '';
      const note = el.dataset.note || 'إحالة علمية موثّقة داخل البحث.';
      showPopover(el, book, loc, note, 'توثيق المصادر');
    });
  });

  if (glossaryMap.size) {
    document.getElementById('simaGlossarySection').style.display = 'block';
    const grid = document.getElementById('simaGlossaryGrid');
    glossaryMap.forEach((info, word) => {
      const card = document.createElement('div');
      card.className = 'sima-glossary-item';
      card.innerHTML = `<strong>${word}</strong> ${info.root ? `<span style="font-size:11px;color:var(--gold)">(${info.root})</span>` : ''}<div style="margin-top:4px;color:var(--ink)">${info.meaning}</div>${info.src ? `<div style="margin-top:4px;font-size:11px;color:var(--muted)">📚 ${info.src}</div>` : ''}`;
      grid.appendChild(card);
    });
  }

  document.getElementById('popClose').addEventListener('click', closePopover);
  document.addEventListener('click', (e) => { if (!pop.contains(e.target)) closePopover(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closePopover(); });

  // 4) تبديل الثيم وحجم الخط والبحث الحي
  document.querySelectorAll('[data-theme-pick]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.documentElement.setAttribute('data-sima-theme', btn.dataset.themePick);
      document.querySelectorAll('[data-theme-pick]').forEach(b => b.classList.toggle('active', b === btn));
    });
  });
  let fs = 18;
  document.getElementById('btnFontPlus').addEventListener('click', () => { fs = Math.min(26, fs + 2); document.documentElement.style.setProperty('--font-size', fs + 'px'); });
  document.getElementById('btnFontMinus').addEventListener('click', () => { fs = Math.max(14, fs - 2); document.documentElement.style.setProperty('--font-size', fs + 'px'); });

  const searchInput = document.getElementById('simaSearchInput');
  searchInput.addEventListener('input', () => {
    const q = searchInput.value.trim();
    body.querySelectorAll('mark.sima-hit').forEach(m => m.replaceWith(document.createTextNode(m.textContent)));
    if (q.length < 2) return;
    const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    while (walker.nextNode()) {
      const p = walker.currentNode.parentElement;
      if (p && !p.closest('script,style,.verse-arud-panel')) nodes.push(walker.currentNode);
    }
    const re = new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
    nodes.forEach(n => {
      if (!re.test(n.nodeValue)) return;
      const span = document.createElement('span');
      span.innerHTML = n.nodeValue.replace(re, '<mark class="sima-hit">$1</mark>');
      n.replaceWith(span);
    });
  });
})();
</script>
</body>
</html>
"""


COMPARATIVE_ATLAS_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — أطلس المقارنة الفقهية</title>
<style>
  :root { --bg:#f6f3ec; --card:#fff; --ink:#1d2420; --muted:#5d6661; --accent:#0e6b53; --gold:#b98322; --border:rgba(20,40,32,0.12); }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font-family:"Almarai","Amiri",system-ui,sans-serif; line-height:1.85; padding:24px 16px 60px; }
  .wrap { max-width:1040px; margin:0 auto; }
  .hero { background:linear-gradient(135deg,#0f4c3a,#186e56); color:#fff; border-radius:20px; padding:28px 30px; margin-bottom:20px; box-shadow:0 16px 36px rgba(15,76,58,0.18); }
  .hero h1 { margin:6px 0 8px; font-family:"Amiri",serif; font-size:30px; }
  .hero p { margin:0; opacity:0.9; font-size:14.5px; }
  .filters { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:18px; }
  .f-btn { border:1px solid var(--border); background:var(--card); color:var(--ink); border-radius:999px; padding:7px 14px; font-weight:700; font-size:13px; cursor:pointer; }
  .f-btn.active { background:var(--accent); color:#fff; border-color:var(--accent); }
  .madhhab-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(290px,1fr)); gap:14px; margin:16px 0; }
  .madhhab-card { background:var(--card); border:1px solid var(--border); border-top:4px solid var(--accent); border-radius:16px; padding:18px 20px; box-shadow:0 8px 22px rgba(0,0,0,0.05); }
  .madhhab-card h3 { margin:0 0 8px; color:var(--accent); font-size:18px; }
  .tarjih-box { background:#fff8e8; border:1.5px solid rgba(185,131,34,0.45); border-right:5px solid var(--gold); border-radius:16px; padding:20px 22px; margin-top:20px; }
  .lex { cursor:pointer; color:var(--accent); font-weight:700; border-bottom:2px dotted var(--accent); background:rgba(14,107,83,0.08); padding:0 5px; border-radius:5px; }
  .pop { position:fixed; z-index:99; max-width:320px; background:#fff; border:1.5px solid var(--accent); border-radius:14px; padding:12px 14px; box-shadow:0 18px 40px rgba(0,0,0,0.2); display:none; }
  .pop.show { display:block; }
</style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div style="font-size:12px;font-weight:700;opacity:0.85;">⚖️ سمات المغني · أطلس المقارنة الفقهية · {{DATE}}</div>
      <h1>{{TITLE}}</h1>
      <p>{{SUBTITLE}}</p>
    </header>
    <div class="filters" id="mFilters"></div>
    <main id="atlasBody">{{CONTENT}}</main>
  </div>
  <div class="pop" id="lexPop"></div>
<script>
(function(){
  const cards = document.querySelectorAll('.madhhab-card');
  const fBar = document.getElementById('mFilters');
  if (cards.length) {
    const names = ['الكل'];
    cards.forEach(c => { const n = c.dataset.madhhab || (c.querySelector('h3')?.textContent || '').trim(); if (n && !names.includes(n)) names.push(n); });
    names.forEach((n, i) => {
      const b = document.createElement('button'); b.className = 'f-btn' + (i===0?' active':''); b.textContent = n;
      b.onclick = () => {
        fBar.querySelectorAll('.f-btn').forEach(x => x.classList.toggle('active', x===b));
        cards.forEach(c => {
          const cn = c.dataset.madhhab || (c.querySelector('h3')?.textContent || '').trim();
          c.style.display = (n === 'الكل' || cn === n) ? '' : 'none';
        });
      };
      fBar.appendChild(b);
    });
  }
  const pop = document.getElementById('lexPop');
  document.querySelectorAll('.lex').forEach(el => {
    el.addEventListener('click', e => {
      e.stopPropagation();
      pop.innerHTML = `<strong style="color:var(--accent);font-size:16px;">${el.textContent}</strong>${el.dataset.root?` <small style="color:var(--gold)">(${el.dataset.root})</small>`:''}<p style="margin:6px 0 0;font-size:13.5px;">${el.dataset.meaning||''}</p>`;
      pop.classList.add('show');
      const r = el.getBoundingClientRect();
      pop.style.left = Math.max(12, Math.min(window.innerWidth-332, r.left)) + 'px';
      pop.style.top = (r.bottom + 8) + 'px';
    });
  });
  document.addEventListener('click', () => pop.classList.remove('show'));
})();
</script>
</body>
</html>
"""


FLASHCARDS_STUDY_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — بطاقات المذاكرة التفاعلية</title>
<style>
  :root { --bg:#f4f7f6; --card:#fff; --ink:#17221f; --muted:#5a6964; --accent:#0f6e56; --gold:#c48b28; --border:rgba(15,110,86,0.16); }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font-family:"Almarai",system-ui,sans-serif; padding:24px 16px 60px; }
  .wrap { max-width:960px; margin:0 auto; }
  .top { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; background:var(--card); border:1px solid var(--border); border-radius:18px; padding:20px 24px; margin-bottom:20px; }
  .top h1 { margin:0; font-family:"Amiri",serif; color:var(--accent); font-size:28px; }
  .prog { font-weight:800; color:var(--gold); font-size:14px; }
  .fc-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:16px; }
  .flashcard { perspective:1000px; min-height:210px; cursor:pointer; }
  .fc-inner { position:relative; width:100%; height:100%; min-height:210px; transition:transform 0.5s; transform-style:preserve-3d; }
  .flashcard.flipped .fc-inner { transform:rotateY(180deg); }
  .fc-face { position:absolute; inset:0; backface-visibility:hidden; border-radius:16px; padding:18px 20px; display:flex; flex-direction:column; justify-content:space-between; border:1px solid var(--border); box-shadow:0 8px 22px rgba(0,0,0,0.06); }
  .fc-front { background:var(--card); }
  .fc-back { background:linear-gradient(135deg,#0f6e56,#155243); color:#fff; transform:rotateY(180deg); }
  .fc-tag { font-size:11.5px; font-weight:800; color:var(--gold); }
  .fc-q { font-family:"Amiri",serif; font-size:20px; font-weight:700; line-height:1.6; }
  .fc-a { font-size:14.5px; line-height:1.8; }
  .fc-foot { display:flex; justify-content:space-between; align-items:center; font-size:12px; opacity:0.85; }
  .master-btn { border:1px solid rgba(255,255,255,0.5); background:rgba(255,255,255,0.16); color:#fff; border-radius:8px; padding:4px 10px; font-family:inherit; font-weight:700; cursor:pointer; }
  .flashcard.mastered .fc-front { border-color:#10b981; background:#ecfdf5; }
</style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <div style="font-size:12px;color:var(--muted);font-weight:700;">🎓 سمات المغني · بطاقات المذاكرة والمراجعة · {{DATE}}</div>
        <h1>{{TITLE}}</h1>
      </div>
      <div class="prog" id="fcProg">أُتقن: 0 / 0</div>
    </div>
    <div class="fc-grid" id="fcContainer">{{CONTENT}}</div>
  </div>
<script>
(function(){
  const cards = document.querySelectorAll('.flashcard');
  const prog = document.getElementById('fcProg');
  function update() {
    const done = document.querySelectorAll('.flashcard.mastered').length;
    prog.textContent = `أُتقن: ${done} / ${cards.length}`;
  }
  cards.forEach((c, idx) => {
    const q = c.dataset.q || (c.querySelector('.q')?.textContent || c.textContent).trim();
    const a = c.dataset.a || (c.querySelector('.a')?.textContent || '').trim();
    const tag = c.dataset.tag || ('بطاقة #' + (idx+1));
    c.innerHTML = `<div class="fc-inner">
      <div class="fc-face fc-front"><div class="fc-tag">✦ ${tag}</div><div class="fc-q">${q}</div><div class="fc-foot"><span>انقر لقلب البطاقة ↻</span></div></div>
      <div class="fc-face fc-back"><div class="fc-tag" style="color:#fde68a;">الإجابة</div><div class="fc-a">${a}</div><div class="fc-foot"><span>انقر للعودة</span><button type="button" class="master-btn">✓ أتقنتها</button></div></div>
    </div>`;
    c.addEventListener('click', (e) => {
      if (e.target.closest('.master-btn')) {
        e.stopPropagation();
        c.classList.toggle('mastered');
        update();
        return;
      }
      c.classList.toggle('flipped');
    });
  });
  update();
})();
</script>
</body>
</html>
"""


WHATSAPP_BENEFITS_STORY_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl" data-overlay="emerald">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — بطاقة فوائد للواتساب</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Almarai:wght@400;700;800&family=Amiri:wght@400;700&display=swap">
<style>
  :root {
    --grad: linear-gradient(175deg, rgba(6, 46, 36, 0.72) 0%, rgba(10, 68, 53, 0.80) 48%, rgba(7, 29, 25, 0.94) 100%);
    --gold: #f0c76e;
    --card-bg: rgba(255, 255, 255, 0.11);
    --card-border: rgba(240, 199, 110, 0.34);
  }
  [data-overlay="navy"] {
    --grad: linear-gradient(175deg, rgba(11, 27, 56, 0.74) 0%, rgba(17, 45, 86, 0.82) 50%, rgba(7, 17, 38, 0.95) 100%);
    --gold: #f5cd78;
    --card-border: rgba(245, 205, 120, 0.36);
  }
  [data-overlay="burgundy"] {
    --grad: linear-gradient(175deg, rgba(68, 16, 28, 0.74) 0%, rgba(92, 24, 38, 0.82) 50%, rgba(36, 9, 17, 0.95) 100%);
    --gold: #f4cc82;
    --card-border: rgba(244, 204, 130, 0.36);
  }
  [data-overlay="night"] {
    --grad: linear-gradient(175deg, rgba(12, 14, 20, 0.72) 0%, rgba(20, 24, 34, 0.84) 50%, rgba(8, 10, 16, 0.96) 100%);
    --gold: #e8c474;
    --card-border: rgba(232, 196, 116, 0.34);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    min-height: 100vh;
    background: #0d1413;
    color: #fff;
    font-family: "Almarai", system-ui, sans-serif;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 16px 14px 36px;
    gap: 14px;
  }
  .story-toolbar {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    flex-wrap: wrap;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 999px;
    padding: 6px 12px;
    backdrop-filter: blur(10px);
  }
  .story-btn {
    border: 1px solid rgba(255, 255, 255, 0.22);
    background: rgba(255, 255, 255, 0.08);
    color: #fff;
    border-radius: 999px;
    padding: 5px 12px;
    font-family: "Almarai", sans-serif;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.16s ease;
  }
  .story-btn:hover, .story-btn.active {
    background: var(--gold);
    color: #111;
    border-color: var(--gold);
  }
  .story-stage {
    width: min(432px, 95vw);
    aspect-ratio: 9 / 16;
    position: relative;
    border-radius: 28px;
    overflow: hidden;
    box-shadow: 0 28px 68px rgba(0, 0, 0, 0.58);
    border: 1.5px solid rgba(240, 199, 110, 0.35);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 28px 24px 22px;
    background: #0d2b24;
  }
  .story-bg {
    position: absolute;
    inset: 0;
    background-image: url('{{AI_IMAGE_URL}}');
    background-size: cover;
    background-position: center;
    transform: scale(1.03);
    z-index: 0;
  }
  .story-overlay {
    position: absolute;
    inset: 0;
    background: var(--grad);
    z-index: 1;
  }
  .story-frame {
    position: absolute;
    inset: 12px;
    border: 1px solid rgba(240, 199, 110, 0.28);
    border-radius: 20px;
    pointer-events: none;
    z-index: 2;
  }
  .story-content {
    position: relative;
    z-index: 3;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 14px;
  }
  .story-head {
    text-align: center;
    padding-top: 6px;
  }
  .story-kicker {
    display: inline-block;
    padding: 4px 14px;
    border-radius: 999px;
    background: rgba(240, 199, 110, 0.16);
    border: 1px solid rgba(240, 199, 110, 0.42);
    color: var(--gold);
    font-family: "Almarai", sans-serif;
    font-size: 11.5px;
    font-weight: 800;
    margin-bottom: 10px;
  }
  .story-head h1 {
    margin: 0;
    font-family: "Almarai", sans-serif;
    font-size: 22px;
    font-weight: 800;
    line-height: 1.45;
    color: #fff;
    text-shadow: 0 2px 12px rgba(0, 0, 0, 0.45);
  }
  .story-sub {
    margin: 6px 0 0;
    font-family: "Almarai", sans-serif;
    font-size: 12px;
    color: rgba(255, 255, 255, 0.80);
  }
  .story-benefits {
    display: flex;
    flex-direction: column;
    gap: 12px;
    flex: 1;
    justify-content: center;
  }
  .benefit-item {
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-right: 4px solid var(--gold);
    border-radius: 16px;
    padding: 13px 15px;
    backdrop-filter: blur(10px);
    box-shadow: 0 10px 24px rgba(0, 0, 0, 0.22);
  }
  .benefit-item h3 {
    margin: 0 0 6px;
    font-family: "Almarai", sans-serif;
    font-size: 14.5px;
    font-weight: 800;
    color: var(--gold);
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .benefit-num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--gold);
    color: #10241d;
    font-family: "Almarai", sans-serif;
    font-size: 12.5px;
    font-weight: 800;
    flex-shrink: 0;
  }
  .benefit-item p {
    margin: 0;
    font-family: "Amiri", serif;
    font-size: 18px;
    line-height: 1.7;
    color: rgba(255, 255, 255, 0.96);
  }
  .story-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-family: "Almarai", sans-serif;
    font-size: 11px;
    color: rgba(255, 255, 255, 0.78);
    border-top: 1px solid rgba(240, 199, 110, 0.24);
    padding-top: 10px;
  }
  .story-foot strong { color: var(--gold); }
  @media print {
    body { background: #fff; padding: 0; }
    .story-toolbar { display: none !important; }
    .story-stage { box-shadow: none; border-radius: 0; }
  }
</style>
</head>
<body>
  <div class="story-toolbar">
    <button type="button" class="story-btn active" data-pick="emerald">زمردي</button>
    <button type="button" class="story-btn" data-pick="navy">كحلي ملكي</button>
    <button type="button" class="story-btn" data-pick="burgundy">عنابي تراثي</button>
    <button type="button" class="story-btn" data-pick="night">ليلي هادئ</button>
    <label style="font-size:11.5px;display:inline-flex;align-items:center;gap:5px;color:rgba(255,255,255,.85);">
      التعتيم
      <input id="overlayOpacity" type="range" min="45" max="100" value="92" style="width:70px;accent-color:#f0c76e;">
    </label>
    <button type="button" class="story-btn" onclick="window.print()">🖨️ طباعة / PDF</button>
  </div>

  <section class="story-stage" id="storyStage">
    <div class="story-bg"></div>
    <div class="story-overlay" id="storyOverlay"></div>
    <div class="story-frame"></div>
    <div class="story-content">
      <header class="story-head">
        <span class="story-kicker">✦ فوائد منتقاة · 9:16 ✦</span>
        <h1>{{TITLE}}</h1>
        <p class="story-sub">{{SUBTITLE}}</p>
      </header>
      <main class="story-benefits">
        {{CONTENT}}
      </main>
      <footer class="story-foot">
        <span><strong>المغني</strong> · {{SIMA_NAME}}</span>
        <span>{{DATE}}</span>
      </footer>
    </div>
  </section>

<script>
(function(){
  document.querySelectorAll('[data-pick]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.documentElement.setAttribute('data-overlay', btn.dataset.pick);
      document.querySelectorAll('[data-pick]').forEach(b => b.classList.toggle('active', b === btn));
    });
  });
  const slider = document.getElementById('overlayOpacity');
  const overlay = document.getElementById('storyOverlay');
  if (slider && overlay) {
    slider.addEventListener('input', () => { overlay.style.opacity = (Number(slider.value) / 100).toFixed(2); });
  }
})();
</script>
</body>
</html>
"""


TEARDOWN_3D_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{TITLE}} — محاكي التفكيك ثلاثي الأبعاد (المغني)</title>
<style>
  :root {
    --bg: #eef0f2;
    --bg-deep: #dfe2e6;
    --surface: rgba(255, 255, 255, 0.88);
    --surface-solid: #ffffff;
    --ink: #161a1e;
    --muted: #58616a;
    --border: rgba(22, 26, 30, 0.11);
    --accent: #c84b31;
    --accent-soft: rgba(200, 75, 49, 0.12);
    --teal: #0f6e56;
    --shadow: 0 14px 36px rgba(15, 23, 32, 0.10);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 100%; height: 100%; overflow: hidden;
    background: linear-gradient(180deg, #f3f3f4 0%, #e9eaec 52%, #e3e4e6 100%);
    color: var(--ink);
    font-family: "Cairo", "Almarai", "Segoe UI", Tahoma, sans-serif;
    user-select: none;
  }
  #stageWrap {
    position: fixed; inset: 0; z-index: 1; cursor: grab;
  }
  #stageWrap:active { cursor: grabbing; }
  canvas#glCanvas { width: 100%; height: 100%; display: block; }

  /* --- الشريط العلوي --- */
  .td-topbar {
    position: fixed; top: 14px; right: 16px; left: 16px; z-index: 10;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    pointer-events: none;
  }
  .td-brand-card, .td-top-actions {
    pointer-events: auto;
    background: var(--surface);
    backdrop-filter: blur(12px);
    border: 1px solid var(--border);
    border-radius: 14px;
    box-shadow: var(--shadow);
  }
  .td-brand-card {
    padding: 7px 12px; max-width: 410px;
    display: flex; align-items: center; gap: 9px;
  }
  .td-badge {
    background: var(--accent); color: #fff;
    font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
    white-space: nowrap;
  }
  .td-title { font-size: 13.5px; font-weight: 900; line-height: 1.2; color: var(--ink); }
  .td-sub { font-size: 10.5px; color: var(--muted); margin-top: 1px; line-height: 1.25; }
  .td-top-actions {
    padding: 4px 5px; display: flex; align-items: center; gap: 4px; flex-wrap: wrap;
  }
  .td-btn {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    font-family: inherit; font-size: 11px; font-weight: 700;
    padding: 5px 9px; border-radius: 8px; cursor: pointer;
    transition: all 0.18s ease; display: inline-flex; align-items: center; gap: 4px;
  }
  .td-btn:hover { border-color: var(--accent); color: var(--accent); }
  .td-btn.active {
    background: var(--accent); color: #fff; border-color: var(--accent);
    box-shadow: 0 3px 10px rgba(200, 75, 49, 0.24);
  }
  .td-btn.tour-on {
    background: var(--teal); color: #fff; border-color: var(--teal);
  }

  /* --- اللوحة اليمنى الرشيقة (التحكم والتفكيك والأجزاء — تترك 78% من الشاشة للمجسّم) --- */
  .td-dock-right {
    position: fixed; top: 64px; right: 10px; bottom: 10px; width: 204px; z-index: 10;
    display: flex; flex-direction: column; gap: 6px;
    pointer-events: none; transition: opacity 0.2s, transform 0.2s;
  }
  .td-panel {
    pointer-events: auto;
    background: rgba(255, 255, 255, 0.80);
    backdrop-filter: blur(12px);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 9px 10px;
    box-shadow: 0 8px 24px rgba(17, 24, 39, 0.08);
  }
  .td-panel-title {
    font-size: 11px; font-weight: 800; color: var(--muted);
    margin-bottom: 6px; display: flex; align-items: center; justify-content: space-between;
  }
  .td-slider-row { margin-bottom: 7px; }
  .td-slider-row:last-child { margin-bottom: 0; }
  .td-slider-head {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 11px; font-weight: 700; margin-bottom: 2px;
  }
  .td-slider-val { color: var(--accent); font-weight: 900; font-variant-numeric: tabular-nums; }
  input[type="range"].td-range {
    width: 100%; accent-color: var(--accent); cursor: pointer; height: 5px;
  }
  .td-seg-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; }
  .td-cam-row { display: grid; grid-template-columns: repeat(2, 1fr); gap: 4px; margin-top: 6px; }
  .td-seg-btn {
    border: 1px solid var(--border); background: var(--surface-solid); color: var(--ink);
    font-family: inherit; font-size: 10.5px; font-weight: 700;
    padding: 4px 4px; border-radius: 7px; cursor: pointer; transition: all 0.15s;
  }
  .td-seg-btn:hover { border-color: var(--accent); }
  .td-seg-btn.active { background: var(--ink); color: #fff; border-color: var(--ink); }

  .td-sub-list {
    display: flex; flex-direction: column; gap: 4px;
    max-height: 260px; overflow-y: auto; padding-left: 2px;
  }
  .td-sub-btn {
    width: 100%; text-align: right;
    border: 1px solid var(--border); background: rgba(255,255,255,0.92);
    border-radius: 8px; padding: 6px 8px; cursor: pointer;
    font-family: inherit; transition: all 0.16s;
    display: flex; align-items: center; justify-content: space-between; gap: 6px;
  }
  .td-sub-btn:hover { border-color: var(--accent); transform: translateX(-2px); }
  .td-sub-btn.active {
    background: var(--accent-soft); border-color: var(--accent);
    box-shadow: inset 3px 0 0 var(--accent);
  }
  .td-sub-name { font-size: 11px; font-weight: 800; color: var(--ink); display: block; }
  .td-sub-role { font-size: 9.5px; color: var(--muted); display: block; margin-top: 1px; line-height: 1.25; }
  .td-dot {
    width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0;
    border: 1.5px solid rgba(0,0,0,0.18);
  }

  /* --- اللوحة اليسرى الرشيقة (القراءات الحية والرسم البياني + بطاقة الشرح) --- */
  .td-dock-left {
    position: fixed; top: 64px; left: 10px; width: 198px; z-index: 10;
    display: flex; flex-direction: column; gap: 6px;
    pointer-events: none; transition: opacity 0.2s, transform 0.2s;
  }
  body.td-hud-hidden .td-dock-right,
  body.td-hud-hidden .td-dock-left,
  body.td-hud-hidden .td-hint { opacity: 0; pointer-events: none; transform: translateY(8px); }
  .td-gauges {
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 5px;
  }
  .td-gauge {
    background: rgba(243, 239, 230, 0.65);
    border: 1px solid var(--border);
    border-radius: 8px; padding: 5px 7px;
  }
  .td-g-lbl { font-size: 9.5px; font-weight: 700; color: var(--muted); line-height: 1.2; }
  .td-g-val {
    font-size: 14px; font-weight: 900; color: var(--ink);
    font-variant-numeric: tabular-nums; line-height: 1.15; margin-top: 2px;
  }
  .td-g-unit { font-size: 9.5px; font-weight: 700; color: var(--accent); margin-right: 2px; }
  #telemetryChart {
    width: 100%; height: 56px; display: block;
    background: rgba(255, 255, 255, 0.65);
    border: 1px solid var(--border); border-radius: 8px; margin-top: 6px;
  }
  .td-info-card {
    border-right: 3px solid var(--accent);
  }
  .td-info-title { font-size: 11.5px; font-weight: 900; color: var(--accent); margin-bottom: 3px; }
  .td-info-body { font-size: 10.5px; line-height: 1.5; color: var(--ink); max-height: 115px; overflow-y: auto; }

  /* --- تلميح تفاعلي سفلي --- */
  .td-hint {
    position: fixed; bottom: 10px; left: 50%; transform: translateX(-50%); z-index: 9;
    background: rgba(27, 34, 32, 0.72); color: #faf7f0;
    font-size: 10.5px; font-weight: 700; padding: 4px 12px; border-radius: 999px;
    pointer-events: none; white-space: nowrap; transition: opacity 0.2s;
  }
  .td-hotspot-layer {
    position: fixed; inset: 0; z-index: 6; pointer-events: none; overflow: hidden;
  }
  .td-hotspot-svg {
    position: fixed; inset: 0; width: 100%; height: 100%; z-index: 5; pointer-events: none;
  }
  .td-pin {
    position: absolute; transform: translate(-50%, -50%);
    pointer-events: auto; cursor: pointer;
    display: inline-flex; align-items: center; gap: 5px;
    background: rgba(255, 255, 255, 0.90); color: var(--ink);
    border: 1px solid rgba(27, 34, 32, 0.18); border-radius: 7px;
    padding: 3px 8px 3px 6px; font-size: 10.5px; font-weight: 800;
    box-shadow: 0 3px 12px rgba(24, 30, 28, 0.12);
    white-space: nowrap; transition: background 0.15s, color 0.15s, opacity 0.2s;
  }
  .td-pin:hover, .td-pin.active {
    background: var(--accent); color: #fff; border-color: var(--accent);
  }
  .td-pin-dot {
    width: 6px; height: 6px; border-radius: 50%; background: var(--accent);
    flex-shrink: 0;
  }
  .td-pin:hover .td-pin-dot, .td-pin.active .td-pin-dot {
    background: #fff;
  }
  .td-error-box {
    position: fixed; inset: 0; z-index: 99; display: none;
    align-items: center; justify-content: center; padding: 24px;
    background: var(--bg); text-align: center;
  }
  .td-error-card {
    max-width: 480px; background: #fff; border: 1px solid var(--border);
    border-radius: 16px; padding: 24px; box-shadow: var(--shadow);
  }
  @media (max-width: 820px) {
    .td-dock-left { display: none; }
    .td-dock-right { width: 230px; }
  }
</style>
</head>
<body>
  <div id="stageWrap"><canvas id="glCanvas"></canvas></div>
  <svg id="hotspotSvg" class="td-hotspot-svg"></svg>
  <div id="hotspotLayer" class="td-hotspot-layer"></div>

  <header class="td-topbar">
    <div class="td-brand-card">
      <span class="td-badge" id="tdBadge">تفكيك 3D</span>
      <div>
        <div class="td-title" id="tdTitle">{{TITLE}}</div>
        <div class="td-sub" id="tdSub">{{SUBTITLE}}</div>
      </div>
    </div>
    <div class="td-top-actions">
      <button type="button" class="td-btn active" id="btnPlayPause">⏸ إيقاف</button>
      <button type="button" class="td-btn active" id="btnLabels" title="إظهار/إخفاء تسميات الأجزاء">🏷 التسميات</button>
      <button type="button" class="td-btn active" id="btnStudioAO" title="تفعيل/تعطيل الظلال التلامسية العميقة GTAO">✨ GTAO</button>
      <button type="button" class="td-btn tour-on" id="btnAutoTour">🎯 جولة</button>
      <button type="button" class="td-btn" id="btnHudToggle" title="إخفاء/إظهار الألواح الجانبية">👁 عرض كامل</button>
      <button type="button" class="td-btn" id="btnReset">↺ ضبط</button>
    </div>
  </header>

  <aside class="td-dock-right">
    <div class="td-panel">
      <div class="td-panel-title"><span>⚙️ التفكيك والقطع والتحكم</span></div>
      <div class="td-slider-row">
        <div class="td-slider-head">
          <span>مقياس التفكيك (Explode)</span>
          <span class="td-slider-val" id="explodeVal">0%</span>
        </div>
        <input type="range" class="td-range" id="explodeSlider" min="0" max="100" value="0">
      </div>
      <div class="td-slider-row">
        <div class="td-slider-head">
          <span>مشرط القطع المقطعي (Section Cut)</span>
          <span class="td-slider-val" id="cutVal">0%</span>
        </div>
        <input type="range" class="td-range" id="cutSlider" min="0" max="100" value="0">
      </div>
      <div class="td-slider-row">
        <div class="td-slider-head">
          <span id="inputLabel">سرعة التشغيل</span>
          <span class="td-slider-val" id="speedVal">1.0×</span>
        </div>
        <input type="range" class="td-range" id="speedSlider" min="0" max="250" value="100">
      </div>
      <div class="td-seg-row" style="margin-top:10px;">
        <button type="button" class="td-seg-btn" data-mode="solid">مصمت</button>
        <button type="button" class="td-seg-btn active" data-mode="cutaway">قطاع شفاف</button>
        <button type="button" class="td-seg-btn" data-mode="xray">أشعة سينية</button>
      </div>
      <div class="td-cam-row">
        <button type="button" class="td-seg-btn active" data-cam="iso">منظور رئيسي</button>
        <button type="button" class="td-seg-btn" data-cam="inside">قطاع داخلي</button>
        <button type="button" class="td-seg-btn" data-cam="top">علوي</button>
        <button type="button" class="td-seg-btn" data-cam="side">جانبي</button>
      </div>
    </div>

    <div class="td-panel" style="flex:1;min-height:0;display:flex;flex-direction:column;">
      <div class="td-panel-title">
        <span>🧩 الأنظمة والأجزاء الفرعية</span>
        <span id="subCountBadge"></span>
      </div>
      <div class="td-sub-list" id="subList"></div>
    </div>
  </aside>

  <aside class="td-dock-left">
    <div class="td-panel">
      <div class="td-panel-title">
        <span>📊 القراءات اللحظية الحية</span>
        <span id="chartTitle" style="color:var(--accent);font-weight:800;"></span>
      </div>
      <div class="td-gauges" id="gaugesGrid"></div>
      <canvas id="telemetryChart" width="240" height="78"></canvas>
    </div>

    <div class="td-panel td-info-card">
      <div class="td-info-title" id="infoTitle">الآلة الكاملة</div>
      <div class="td-info-body" id="infoBody">اسحب بالماوس لتدوير المجسّم ثلاثي الأبعاد، أو حرّك شريط التفكيك، أو اختر أي جزء من القائمة اليمنى لعزله وفحص آلية عمله.</div>
    </div>
  </aside>

  <div class="td-hint" id="tdHint">🖱️ اسحب للتدوير · عجلة الماوس للتكبير · اختر أي جزء للتشريح والتركيز</div>

  <div class="td-error-box" id="errBox">
    <div class="td-error-card">
      <h2 style="margin-bottom:8px;color:#c84b31;">تعذّر تشغيل محرك العرض ثلاثي الأبعاد</h2>
      <p id="errMsg" style="font-size:14px;color:#5a635f;line-height:1.7;"></p>
    </div>
  </div>

<script type="application/json" id="teardown-spec">{{TEARDOWN_SPEC_JSON}}</script>
<script src="/static/js/three.min.js"></script>
<script id="teardown-custom-build">{{TEARDOWN_BUILD_JS}}</script>
<script>
(function(){
  function showErr(msg){
    window.__TD_ERROR__ = msg;
    if (window.console && console.error) console.error('[Teardown 3D]', msg);
    var b = document.getElementById('errBox');
    var m = document.getElementById('errMsg');
    if (m) m.textContent = msg;
    if (b) b.style.display = 'flex';
  }
  if (typeof window.THREE === 'undefined') {
    showErr('لم يتم العثور على مكتبة three.min.js المحلية (/static/js/three.min.js). يرجى فتح المحاكي داخل تطبيق المغني.');
    return;
  }

  var spec = {};
  try {
    var rawSpec = (document.getElementById('teardown-spec') || {}).textContent || '{}';
    spec = JSON.parse(rawSpec);
  } catch (e) {
    spec = {};
  }

  var canvas = document.getElementById('glCanvas');
  var Addons = window.THREE_ADDONS || {};
  var hasPostProc = !!(Addons.EffectComposer && Addons.RenderPass && Addons.GTAOPass && Addons.OutputPass && Addons.Pass);
  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: !hasPostProc,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance'
    });
  } catch (e) {
    showErr('المتصفح الحالي لا يدعم WebGL اللازم للعرض ثلاثي الأبعاد.');
    return;
  }
  var maxDpr = Math.min(window.devicePixelRatio || 1, 2);
  renderer.setPixelRatio(maxDpr);
  if ('outputColorSpace' in renderer && THREE.SRGBColorSpace) {
    renderer.outputColorSpace = THREE.SRGBColorSpace;
  } else {
    renderer.outputEncoding = THREE.sRGBEncoding;
  }
  // Khronos PBR Neutral Tone Mapping (Three.js r186) — exact factory whites, gloss-blacks & metals
  renderer.toneMapping = (THREE.NeutralToneMapping != null) ? THREE.NeutralToneMapping : THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = (THREE.VSMShadowMap != null) ? THREE.VSMShadowMap : THREE.PCFSoftShadowMap;
  renderer.localClippingEnabled = true;

  var scene = new THREE.Scene();

  // خلفية استوديو فوتوغرافي متدرجة عموديًا (elvarofficial/teardown stage.js)
  (function setupStudioBackdrop(){
    var bgC = document.createElement('canvas');
    bgC.width = 4; bgC.height = 512;
    var g = bgC.getContext('2d');
    var grd = g.createLinearGradient(0, 0, 0, 512);
    grd.addColorStop(0.0, '#f3f3f4');
    grd.addColorStop(0.55, '#e9eaec');
    grd.addColorStop(1.0, '#e3e4e6');
    g.fillStyle = grd;
    g.fillRect(0, 0, 4, 512);
    var bgTex = new THREE.CanvasTexture(bgC);
    if ('colorSpace' in bgTex && THREE.SRGBColorSpace) bgTex.colorSpace = THREE.SRGBColorSpace;
    else bgTex.encoding = THREE.sRGBEncoding;
    scene.background = bgTex;
  })();

  // بيئة استوديو HDR حقيقية عبر PMREMGenerator + 4 لوحات إضاءة Softboxes عالية السطوع
  try {
    var pmrem = new THREE.PMREMGenerator(renderer);
    var envScene = new THREE.Scene();
    envScene.background = new THREE.Color('#d9dadd');
    function addSoftbox(w, h, pos, lookAt, k) {
      var m = new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1).multiplyScalar(k), side: THREE.DoubleSide });
      var p = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
      p.position.set(pos[0], pos[1], pos[2]);
      p.lookAt(lookAt[0], lookAt[1], lookAt[2]);
      envScene.add(p);
    }
    addSoftbox(12, 12, [0, 14, 2], [0, 0, 0], 2.6);
    addSoftbox(3, 14, [-12, 4, 6], [0, 0, 0], 3.4);
    addSoftbox(3, 14, [12, 4, -4], [0, 0, 0], 2.2);
    addSoftbox(18, 2, [0, 2, 14], [0, 0, 0], 1.6);
    var envFloor = new THREE.Mesh(
      new THREE.CircleGeometry(40, 32),
      new THREE.MeshBasicMaterial({ color: '#c9cacd', side: THREE.DoubleSide })
    );
    envFloor.rotation.x = -Math.PI / 2;
    envFloor.position.y = -3.5;
    envScene.add(envFloor);
    scene.environment = pmrem.fromScene(envScene, 0.02).texture;
    if ('environmentIntensity' in scene) scene.environmentIntensity = 1.0;
    pmrem.dispose();
  } catch (envErr) {}

  // عدسة تليفوتوغرافية احترافية (FOV = 26°) مطابقة لاستوديو Teardown
  var camera = new THREE.PerspectiveCamera(26, window.innerWidth / window.innerHeight, 0.08, 140);

  // إضاءة استوديو عالية الدقة مع VSM Soft Shadows (4096×4096)
  var hemi = new THREE.HemisphereLight('#ffffff', '#cfd0d3', 0.68);
  scene.add(hemi);

  var keyLight = new THREE.DirectionalLight('#ffffff', 2.15);
  keyLight.position.set(-6.5, 14.5, 8.5);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(4096, 4096);
  keyLight.shadow.camera.near = 1;
  keyLight.shadow.camera.far = 46;
  var d = 8.5;
  keyLight.shadow.camera.left = -d; keyLight.shadow.camera.right = d;
  keyLight.shadow.camera.top = d; keyLight.shadow.camera.bottom = -d;
  keyLight.shadow.radius = 12;
  keyLight.shadow.blurSamples = 20;
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.02;
  scene.add(keyLight);

  var rimLight = new THREE.DirectionalLight('#f4f8ff', 0.55);
  rimLight.position.set(8.5, 6.0, -7.5);
  scene.add(rimLight);

  // مستوى القطع المقطعي الحقيقي ثلاثي الأبعاد (Real 3D Section-Cut Clipping Plane)
  var clipPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 12);
  var cutTarget = 0.0;
  var cutCur = 0.0;

  // أرضية التقاط الظل الناعمة مع polygonOffset (مطابقة لـ stage.js)
  var floorY = typeof spec.floor_y === 'number' ? spec.floor_y : -2.6;
  var shadowFloor = new THREE.Mesh(
    new THREE.PlaneGeometry(44, 44),
    new THREE.ShadowMaterial({ color: '#5d636c', opacity: 0.25, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8 })
  );
  shadowFloor.rotation.x = -Math.PI / 2;
  shadowFloor.position.y = floorY;
  shadowFloor.receiveShadow = true;
  scene.add(shadowFloor);

  var grid = new THREE.GridHelper(24, 24, 0xc8cdd4, 0xdfe3e8);
  grid.position.y = floorY - 0.006;
  grid.material.opacity = 0.34;
  grid.material.transparent = true;
  scene.add(grid);

  // خط المعالجة اللاحقة السينمائي (EffectComposer + 8× MSAA + GTAOPass + OutputPass)
  var composer = null;
  var gtaoPass = null;
  var gtaoEnabled = true;
  var lastGtaoClipped = false;
  if (hasPostProc) {
    try {
      var rt = new THREE.WebGLRenderTarget(
        Math.max(4, window.innerWidth),
        Math.max(4, window.innerHeight),
        { type: THREE.HalfFloatType, samples: 8 }
      );
      composer = new Addons.EffectComposer(renderer, rt);
      composer.addPass(new Addons.RenderPass(scene, camera));

      function makeTogglePass(fn) {
        var p = new Addons.Pass();
        p.needsSwap = false;
        p.render = function() { fn(); };
        return p;
      }
      function aoSkip(show) {
        shadowFloor.visible = show;
        grid.visible = show;
      }
      gtaoPass = new Addons.GTAOPass(scene, camera, Math.max(4, window.innerWidth), Math.max(4, window.innerHeight));
      gtaoPass.output = Addons.GTAOPass.OUTPUT.Default;
      gtaoPass.blendIntensity = 0.72;
      gtaoPass.updateGtaoMaterial({
        radius: 0.32,
        distanceExponent: 1.4,
        thickness: 0.65,
        scale: 1.0,
        samples: 16,
        distanceFallOff: 1.0,
        screenSpaceRadius: false
      });
      gtaoPass.updatePdMaterial({
        lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 6, rings: 2, samples: 16
      });
      composer.addPass(makeTogglePass(function(){ aoSkip(false); }));
      composer.addPass(gtaoPass);
      composer.addPass(makeTogglePass(function(){ aoSkip(true); }));
      composer.addPass(new Addons.OutputPass());
    } catch (postErr) {
      composer = null;
      gtaoPass = null;
    }
  }

  // --- مكتبة الأشكال الهندسية والعضوية ثلاثية الأبعاد عالية الدقة (Precision CAD & Sculpting Kit) ---
  function makeHelicalGearGeo(teeth, rOut, rRoot, width, helix, holeR) {
    teeth = Math.max(6, Math.min(72, Math.round(teeth || 16)));
    rOut = rOut || 1.0;
    rRoot = rRoot || (rOut * 0.82);
    width = width || 0.24;
    helix = typeof helix === 'number' ? helix : 0;
    holeR = typeof holeR === 'number' ? holeR : (rRoot * 0.34);
    var shape = new THREE.Shape();
    var step = (Math.PI * 2) / teeth;
    for (var i = 0; i < teeth; i++) {
      var a0 = i * step;
      var a1 = a0 + step * 0.18;
      var a2 = a0 + step * 0.30;
      var a3 = a0 + step * 0.56;
      var a4 = a0 + step * 0.68;
      if (i === 0) shape.moveTo(Math.cos(a0) * rRoot, Math.sin(a0) * rRoot);
      else shape.lineTo(Math.cos(a0) * rRoot, Math.sin(a0) * rRoot);
      shape.lineTo(Math.cos(a1) * rRoot, Math.sin(a1) * rRoot);
      shape.lineTo(Math.cos(a2) * rOut, Math.sin(a2) * rOut);
      shape.lineTo(Math.cos(a3) * rOut, Math.sin(a3) * rOut);
      shape.lineTo(Math.cos(a4) * rRoot, Math.sin(a4) * rRoot);
    }
    shape.closePath();
    if (holeR > 0.03 && holeR < rRoot * 0.86) {
      var hole = new THREE.Path();
      hole.absarc(0, 0, holeR, 0, Math.PI * 2, true);
      shape.holes.push(hole);
    }
    var bev = Math.min(0.024, width * 0.12);
    var geo = new THREE.ExtrudeGeometry(shape, {
      depth: width,
      steps: Math.abs(helix) > 0.001 ? 6 : 1,
      bevelEnabled: true,
      bevelThickness: bev,
      bevelSize: bev * 0.85,
      bevelSegments: 2
    });
    geo.translate(0, 0, -width / 2);
    if (Math.abs(helix) > 0.001) {
      var pos = geo.attributes.position;
      for (var vi = 0; vi < pos.count; vi++) {
        var vx = pos.getX(vi), vy = pos.getY(vi), vz = pos.getZ(vi);
        var ang = (vz / Math.max(0.01, width)) * helix;
        var ca = Math.cos(ang), sa = Math.sin(ang);
        pos.setXY(vi, vx * ca - vy * sa, vx * sa + vy * ca);
      }
      pos.needsUpdate = true;
      geo.computeVertexNormals();
    }
    return geo;
  }

  function makeGearGeo(outerR, innerR, depth, teeth) {
    return makeHelicalGearGeo(teeth || 14, outerR || 1.0, (outerR || 1.0) * 0.82, depth || 0.24, 0, innerR || 0.28);
  }

  function makeHelixSpringGeo(r, wireR, turns, height, segs) {
    r = r || 0.18; wireR = wireR || 0.026; turns = turns || 6; height = height || 0.55; segs = segs || 96;
    var pts = [];
    for (var i = 0; i <= segs; i++) {
      var u = i / segs;
      var a = u * turns * Math.PI * 2;
      pts.push(new THREE.Vector3(Math.cos(a) * r, (u - 0.5) * height, Math.sin(a) * r));
    }
    var curve = new THREE.CatmullRomCurve3(pts);
    return new THREE.TubeGeometry(curve, segs, wireR, 10, false);
  }

  function makeHollowRingGeo(outerR, innerR, height, segs) {
    outerR = outerR || 0.75; innerR = innerR || 0.58; height = height || 1.5; segs = segs || 40;
    var shape = new THREE.Shape();
    shape.absarc(0, 0, outerR, 0, Math.PI * 2, false);
    var hole = new THREE.Path();
    hole.absarc(0, 0, Math.min(innerR, outerR * 0.94), 0, Math.PI * 2, true);
    shape.holes.push(hole);
    var geo = new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false, curveSegments: segs });
    geo.rotateX(Math.PI / 2);
    geo.translate(0, height / 2, 0);
    return geo;
  }

  function makeBevelBoxGeo(w, h, d, r) {
    w = w || 1; h = h || 1; d = d || 1;
    r = Math.min(r || 0.06, Math.min(w, h) * 0.35);
    var hw = w / 2, hh = h / 2;
    var s = new THREE.Shape();
    s.moveTo(-hw + r, -hh);
    s.lineTo(hw - r, -hh);
    s.quadraticCurveTo(hw, -hh, hw, -hh + r);
    s.lineTo(hw, hh - r);
    s.quadraticCurveTo(hw, hh, hw - r, hh);
    s.lineTo(-hw + r, hh);
    s.quadraticCurveTo(-hw, hh, -hw, hh - r);
    s.lineTo(-hw, -hh + r);
    s.quadraticCurveTo(-hw, -hh, -hw + r, -hh);
    var bev = Math.min(r * 0.5, d * 0.14);
    var depthCore = Math.max(0.01, d - bev * 2);
    var geo = new THREE.ExtrudeGeometry(s, {
      depth: depthCore, bevelEnabled: true, bevelThickness: bev, bevelSize: bev, bevelSegments: 3
    });
    geo.translate(0, 0, -depthCore / 2);
    return geo;
  }

  function makeTaperedTubeGeo(pts3d, rStart, rEnd, tubularSegs, radialSegs) {
    tubularSegs = tubularSegs || 28; radialSegs = radialSegs || 12;
    rStart = rStart || 0.12; rEnd = typeof rEnd === 'number' ? rEnd : (rStart * 0.25);
    var vecs = pts3d.map(function(v){
      return v instanceof THREE.Vector3 ? v : new THREE.Vector3(v[0]||0, v[1]||0, v[2]||0);
    });
    var curve = new THREE.CatmullRomCurve3(vecs);
    var frames = curve.computeFrenetFrames(tubularSegs, false);
    var positions = [], normals = [], indices = [];
    for (var i = 0; i <= tubularSegs; i++) {
      var u = i / tubularSegs;
      var P = curve.getPointAt(u);
      var N = frames.normals[i], B = frames.binormals[i];
      var rad = rStart + (rEnd - rStart) * u;
      for (var j = 0; j <= radialSegs; j++) {
        var v = (j / radialSegs) * Math.PI * 2;
        var cv = Math.cos(v), sv = Math.sin(v);
        var nx = cv * N.x + sv * B.x;
        var ny = cv * N.y + sv * B.y;
        var nz = cv * N.z + sv * B.z;
        positions.push(P.x + rad * nx, P.y + rad * ny, P.z + rad * nz);
        normals.push(nx, ny, nz);
      }
    }
    var stride = radialSegs + 1;
    for (var i2 = 0; i2 < tubularSegs; i2++) {
      for (var j2 = 0; j2 < radialSegs; j2++) {
        var a = i2 * stride + j2;
        var b = (i2 + 1) * stride + j2;
        var c = (i2 + 1) * stride + (j2 + 1);
        var d2 = i2 * stride + (j2 + 1);
        indices.push(a, b, d2, b, c, d2);
      }
    }
    var g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
    g.setIndex(indices);
    return g;
  }

  function makeDomeGeo(r, h) {
    r = r || 1.2; h = h || 1.2;
    var pts = [];
    for (var i = 0; i <= 16; i++) {
      var u = i / 16;
      var ang = u * Math.PI * 0.5;
      pts.push(new THREE.Vector2(Math.cos(ang) * r, Math.sin(ang) * h));
    }
    return new THREE.LatheGeometry(pts, 32);
  }

  // --- مولّد النحت العضوي والتشريحي متعدد المقاطع (Parametric Super-Ellipsoid Loft + Vertex Colors + Granular Keels) ---
  // مستوحى من أسلوب elvarofficial/teardown (body.js): يبني أغلفة عضوية وهياكل هندسية ناعمة متصلة بلا حواف حادة أو مكعبات بدائية
  function makeLoftGeo(sections, opts) {
    opts = opts || {};
    if (!Array.isArray(sections) || sections.length < 2) {
      return new THREE.SphereGeometry(0.5, 24, 18);
    }
    var na = Math.max(8, Math.min(96, Math.round(opts.na || 36)));
    var nx = Math.max(4, Math.min(120, Math.round(opts.nx || 36)));
    var axis = opts.axis || 'x';
    var modFn = typeof opts.mod === 'function' ? opts.mod : null;
    var colFn = typeof opts.color === 'function' ? opts.color : null;
    var x0 = sections[0].x;
    var x1 = sections[sections.length - 1].x;
    var dir = x1 >= x0 ? 1 : -1;
    var pos = [];
    var cols = colFn ? [] : null;
    var idx = [];
    var tmpCol = new THREE.Color();

    function evalSection(xv) {
      var i = 0;
      while (i < sections.length - 2 && (xv - sections[i + 1].x) * dir > 0) i++;
      var p = sections[i], q = sections[i + 1];
      var denom = (q.x - p.x);
      var u = Math.abs(denom) > 1e-6 ? Math.max(0, Math.min(1, (xv - p.x) / denom)) : 0;
      var k = u * u * (3 - 2 * u) * 0.5 + u * 0.5;
      function f(name, defVal) {
        var pv = (p[name] != null) ? p[name] : defVal;
        var qv = (q[name] != null) ? q[name] : defVal;
        return pv + (qv - pv) * k;
      }
      return {
        w: Math.max(0.0005, f('w', 0.5)),
        t: Math.max(0.0005, f('t', f('w', 0.5))),
        b: Math.max(0.0005, f('b', f('t', f('w', 0.5)))),
        y: f('y', 0),
        n: Math.max(0.5, f('n', 2))
      };
    }

    function pushPt(along, up, side) {
      if (axis === 'z') pos.push(side, up, along);
      else if (axis === 'y') pos.push(side, along, up);
      else pos.push(along, up, side);
    }

    function pushCol(u, a, xv) {
      if (!cols) return;
      var cv = colFn(u, a, xv);
      if (cv && cv.isColor) tmpCol.copy(cv);
      else tmpCol.set(cv != null ? cv : 0xffffff);
      cols.push(tmpCol.r, tmpCol.g, tmpCol.b);
    }

    for (var i = 0; i <= nx; i++) {
      var u = i / nx;
      var xv = x0 + (x1 - x0) * u;
      var s = evalSection(xv);
      var e = 2.0 / s.n;
      for (var j = 0; j <= na; j++) {
        var a = ((j % na) / na) * Math.PI * 2;
        var c = Math.cos(a), d = Math.sin(a);
        var r = modFn ? modFn(u, a, xv) : 1.0;
        var up = s.y + (d > 0 ? s.t : s.b) * (d < 0 ? -1 : (d > 0 ? 1 : 0)) * Math.pow(Math.abs(d), e) * r;
        var side = s.w * (c < 0 ? -1 : (c > 0 ? 1 : 0)) * Math.pow(Math.abs(c), e) * r;
        pushPt(xv, up, side);
        pushCol(u, a, xv);
      }
    }

    for (var i2 = 0; i2 < nx; i2++) {
      for (var j2 = 0; j2 < na; j2++) {
        var a0 = i2 * (na + 1) + j2;
        var b0 = a0 + na + 1;
        if (dir > 0) idx.push(a0, b0, a0 + 1, b0, b0 + 1, a0 + 1);
        else idx.push(a0, a0 + 1, b0, b0, a0 + 1, b0 + 1);
      }
    }

    if (opts.cap !== false) {
      var caps = [[0, dir > 0], [nx, dir < 0]];
      for (var ci = 0; ci < caps.length; ci++) {
        var row = caps[ci][0], flip = caps[ci][1];
        var capX = row ? x1 : x0;
        var cs = evalSection(capX);
        var cIdx = pos.length / 3;
        pushPt(capX, cs.y, 0);
        pushCol(row / nx, 0, capX);
        var o = row * (na + 1);
        for (var j3 = 0; j3 < na; j3++) {
          if (flip) idx.push(cIdx, o + j3, o + j3 + 1);
          else idx.push(cIdx, o + j3 + 1, o + j3);
        }
      }
    }

    var g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    if (cols) g.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
    g.setIndex(idx);
    g.computeVertexNormals();
    // تنعيم خط اللحام الطولي لإزالة أي حافة تظليل مرئية
    var nAttr = g.attributes.normal;
    for (var si = 0; si <= nx; si++) {
      var ia = si * (na + 1), ib = ia + na;
      var nv = new THREE.Vector3(
        nAttr.getX(ia) + nAttr.getX(ib),
        nAttr.getY(ia) + nAttr.getY(ib),
        nAttr.getZ(ia) + nAttr.getZ(ib)
      ).normalize();
      nAttr.setXYZ(ia, nv.x, nv.y, nv.z);
      nAttr.setXYZ(ib, nv.x, nv.y, nv.z);
    }
    return g;
  }

  // مولّد حوافّ وأضلاع محبّبة (Granular Keels / Ribs) لاستخدامه داخل kit.G.loft(..., { mod })
  function makeKeelsMod(angles, amp, beads, width) {
    angles = Array.isArray(angles) ? angles : [0.5, 1.57, 2.64];
    amp = typeof amp === 'number' ? amp : 0.08;
    beads = typeof beads === 'number' ? beads : 12;
    width = typeof width === 'number' ? width : 0.14;
    function sstep(a, b, x) { var u = Math.min(1, Math.max(0, (x - a) / (b - a))); return u * u * (3 - 2 * u); }
    return function(u, a) {
      var k = 0;
      for (var i = 0; i < angles.length; i++) {
        var d = Math.abs(a - angles[i]);
        d = Math.min(d, Math.PI * 2 - d);
        k = Math.max(k, Math.exp(-Math.pow(d / width, 2)));
      }
      var beadWave = beads > 0 ? (0.55 + 0.45 * Math.sin(u * beads * Math.PI * 2)) : 1.0;
      return 1.0 + amp * k * beadWave * sstep(0, 0.06, u) * sstep(0, 0.06, 1 - u);
    };
  }

  // حلّال كينماتيكا عكسية تحليلي (2-Bone IK) لضمان ملامسة الأرجل والأذرع للأرض بدقة دون طفو أو غوص
  function solveIK2(origin, target, l1, l2, bendUp) {
    var ox = origin[0]||0, oy = origin[1]||0, oz = origin[2]||0;
    var tx = target[0]||0, ty = target[1]||0, tz = target[2]||0;
    var dx = tx - ox, dy = ty - oy, dz = tz - oz;
    var horiz = Math.hypot(dx, dz) || 1e-6;
    var dist = Math.min(Math.hypot(dx, dy, dz), l1 + l2 - 0.004);
    dist = Math.max(Math.abs(l1 - l2) + 0.004, dist);
    var baseAng = Math.atan2(dy, horiz);
    var cosA = Math.max(-1, Math.min(1, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)));
    var sgn = (bendUp === false) ? -1 : 1;
    var a1 = baseAng + sgn * Math.acos(cosA);
    var jHoriz = l1 * Math.cos(a1);
    var jY = oy + l1 * Math.sin(a1);
    var ux = dx / horiz, uz = dz / horiz;
    return {
      origin: [ox, oy, oz],
      joint: [ox + ux * jHoriz, jY, oz + uz * jHoriz],
      end: [tx, ty, tz],
      angle1: a1
    };
  }

  function buildGeometry(p) {
    var sz = Array.isArray(p.size) ? p.size : [1, 1, 1];
    switch (p.type) {
      case 'cylinder':
        return new THREE.CylinderGeometry(sz[0] || 0.5, sz[1] != null ? sz[1] : (sz[0] || 0.5), sz[2] || 1, sz[3] || 32);
      case 'cone':
        return new THREE.ConeGeometry(sz[0] || 0.6, sz[1] || 1.2, sz[2] || 28);
      case 'sphere':
        return new THREE.SphereGeometry(sz[0] || 0.5, 28, 22);
      case 'torus':
        return new THREE.TorusGeometry(sz[0] || 0.6, sz[1] || 0.14, 16, 36);
      case 'ring':
      case 'liner':
        return makeHollowRingGeo(sz[0] || 0.68, sz[1] || 0.56, sz[2] || 1.4);
      case 'gear':
        return makeGearGeo(sz[0] || 0.9, sz[1] || 0.25, sz[2] || 0.22, sz[3] || 14);
      case 'helix':
        return makeHelixSpringGeo(sz[0] || 0.2, sz[1] || 0.03, sz[2] || 6, sz[3] || 0.6, 84);
      case 'dome':
        return makeDomeGeo(sz[0] || 1.2, sz[1] || 1.1);
      case 'tube': {
        var rawPts = Array.isArray(p.points) && p.points.length >= 2 ? p.points : [[0,0,0],[0,1,0],[1,1,0]];
        var vecs = rawPts.map(function(v){ return new THREE.Vector3(v[0]||0, v[1]||0, v[2]||0); });
        var curve = new THREE.CatmullRomCurve3(vecs);
        return new THREE.TubeGeometry(curve, 28, sz[0] || 0.12, 14, false);
      }
      default:
        return makeBevelBoxGeo(sz[0] || 1, sz[1] || 1, sz[2] || 1, 0.04);
    }
  }

  function makePhysicalMat(opts) {
    opts = opts || {};
    var col = new THREE.Color(opts.color != null ? opts.color : '#64748b');
    var isGlass = !!opts.glass || !!opts.housing;
    var mat = new THREE.MeshPhysicalMaterial({
      color: col,
      metalness: typeof opts.metalness === 'number' ? opts.metalness : (isGlass ? 0.0 : 0.45),
      roughness: typeof opts.roughness === 'number' ? opts.roughness : (isGlass ? 0.08 : 0.32),
      clearcoat: typeof opts.clearcoat === 'number' ? opts.clearcoat : (isGlass ? 1.0 : 0.25),
      clearcoatRoughness: typeof opts.clearcoatRoughness === 'number' ? opts.clearcoatRoughness : 0.15,
      envMapIntensity: typeof opts.envMapIntensity === 'number' ? opts.envMapIntensity : (isGlass ? 1.6 : 1.0),
      transparent: isGlass || (typeof opts.opacity === 'number' && opts.opacity < 1) || !!opts.transparent,
      opacity: typeof opts.opacity === 'number' ? opts.opacity : (isGlass ? 0.20 : 1.0),
      emissive: new THREE.Color(opts.emissive || '#000000'),
      emissiveIntensity: typeof opts.emissiveIntensity === 'number' ? opts.emissiveIntensity : 0.0,
      side: opts.side != null ? opts.side : (isGlass ? THREE.DoubleSide : THREE.FrontSide),
      depthWrite: typeof opts.depthWrite === 'boolean' ? opts.depthWrite : !isGlass,
      clippingPlanes: opts.noClip ? [] : [clipPlane],
      clipShadows: !opts.noClip
    });
    mat.userData = {
      baseOpacity: mat.opacity,
      baseTransparent: mat.transparent,
      isGlass: isGlass,
      baseColor: col.clone(),
      baseEmissive: mat.emissive.clone(),
      baseEmissiveIntensity: mat.emissiveIntensity,
      noClip: !!opts.noClip
    };
    return mat;
  }

  function makeMaterial(p) {
    return makePhysicalMat(p);
  }

  // --- بناء الأنظمة الفرعية والأجزاء (يدعم وضع النحت الإجرائي TEARDOWN_BUILD + وضع JSON التوافقي) ---
  var machineRoot = new THREE.Group();
  scene.add(machineRoot);

  var subsystems = [];
  var subMap = {};
  var animatedParts = [];
  var allMeshes = [];
  var flowSystems = [];
  var hotspotPins = [];
  var texLoader = new THREE.TextureLoader();
  var hotspotLayerEl = document.getElementById('hotspotLayer');
  var hotspotSvgEl = document.getElementById('hotspotSvg');
  var showLabels = true;
  var accentHex = spec.accent_color || '#c84b31';
  var customUpdateFn = null;
  var customCameraCfg = null;

  function registerSub(s) {
    if (!s || !s.id) return null;
    if (subMap[s.id]) return subMap[s.id];
    subsystems.push(s);
    var grp = new THREE.Group();
    grp.name = s.id;
    grp.userData = {
      spec: s,
      explodeVec: new THREE.Vector3(
        (s.explode && s.explode[0]) || 0,
        (s.explode && s.explode[1]) || 0,
        (s.explode && s.explode[2]) || 0
      ),
      meshes: []
    };
    machineRoot.add(grp);
    subMap[s.id] = grp;
    return grp;
  }

  function findOwnerSubGroup(obj) {
    if (typeof obj === 'string') return subMap[obj] || (subsystems[0] ? subMap[subsystems[0].id] : null);
    var cur = obj;
    while (cur && cur !== machineRoot) {
      if (cur.userData && cur.userData.meshes) return cur;
      cur = cur.parent;
    }
    return subsystems[0] ? subMap[subsystems[0].id] : null;
  }

  // بناء حزمة الأدوات الفوتوواقعية kit لتمريرها إلى window.TEARDOWN_BUILD(THREE, kit)
  var kitM = {
    blackGloss: makePhysicalMat({ color: 0x15171b, roughness: 0.26, metalness: 0.22, clearcoat: 0.78, clearcoatRoughness: 0.14 }),
    blackMatte: makePhysicalMat({ color: 0x1f2228, roughness: 0.56, metalness: 0.16, clearcoat: 0.18 }),
    steel: makePhysicalMat({ color: 0xd0d4da, roughness: 0.20, metalness: 1.0, clearcoat: 0.15 }),
    alu: makePhysicalMat({ color: 0xe0e4ea, roughness: 0.28, metalness: 0.88, clearcoat: 0.10 }),
    bronze: makePhysicalMat({ color: 0xb98a55, roughness: 0.26, metalness: 0.90 }),
    gold: makePhysicalMat({ color: 0xd8a33a, roughness: 0.22, metalness: 0.92 }),
    copper: makePhysicalMat({ color: 0xb8643c, roughness: 0.28, metalness: 0.88 }),
    ceramic: makePhysicalMat({ color: 0xf4f1eb, roughness: 0.30, metalness: 0.0, clearcoat: 0.65 }),
    glass: makePhysicalMat({ color: 0xffffff, roughness: 0.06, metalness: 0.0, transparent: true, opacity: 0.18, clearcoat: 1.0, envMapIntensity: 1.65, glass: true, depthWrite: false }),
    amberGlass: makePhysicalMat({ color: 0xf59e0b, roughness: 0.10, metalness: 0.04, transparent: true, opacity: 0.44, clearcoat: 0.95, envMapIntensity: 1.4, glass: true, depthWrite: false }),
    chitinDark: makePhysicalMat({ color: 0x1b1510, roughness: 0.32, metalness: 0.16, clearcoat: 0.70, clearcoatRoughness: 0.20 }),
    chitinGold: makePhysicalMat({ color: 0xd89216, roughness: 0.38, metalness: 0.12, clearcoat: 0.48 }),
    wingGlass: makePhysicalMat({ color: 0xeaf4ff, roughness: 0.08, metalness: 0.12, transparent: true, opacity: 0.30, clearcoat: 1.0, envMapIntensity: 1.5, glass: true, depthWrite: false }),
    tissue: makePhysicalMat({ color: 0xc85544, roughness: 0.40, metalness: 0.02, clearcoat: 0.35 }),
    accent: makePhysicalMat({ color: accentHex, roughness: 0.30, metalness: 0.18, clearcoat: 0.60 }),
    custom: function(opts) { return makePhysicalMat(opts); }
  };

  var kit = {
    scene: scene,
    root: machineRoot,
    clipPlane: clipPlane,
    M: kitM,
    G: {
      gear: makeHelicalGearGeo,
      helix: makeHelixSpringGeo,
      ring: makeHollowRingGeo,
      bevelBox: makeBevelBoxGeo,
      taperedTube: makeTaperedTubeGeo,
      dome: makeDomeGeo,
      loft: makeLoftGeo,
      keels: makeKeelsMod,
      ik2: solveIK2,
      lathe: function(pts2d, segs) {
        var v2 = pts2d.map(function(p){
          return p instanceof THREE.Vector2 ? p : new THREE.Vector2(p[0]||0, p[1]||0);
        });
        return new THREE.LatheGeometry(v2, segs || 36);
      },
      extrude: function(shape, depth, bevel) {
        var bev = bevel === false ? 0 : (typeof bevel === 'number' ? bevel : 0.03);
        var g = new THREE.ExtrudeGeometry(shape, {
          depth: depth || 0.2,
          bevelEnabled: bev > 0,
          bevelThickness: bev,
          bevelSize: bev * 0.85,
          bevelSegments: 3,
          curveSegments: 24
        });
        g.translate(0, 0, -(depth || 0.2) / 2);
        return g;
      },
      tube: function(pts3d, radius, tubularSegs, radialSegs) {
        var vecs = pts3d.map(function(v){
          return v instanceof THREE.Vector3 ? v : new THREE.Vector3(v[0]||0, v[1]||0, v[2]||0);
        });
        return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(vecs), tubularSegs || 32, radius || 0.08, radialSegs || 14, false);
      },
      boltCircle: function(parent, rBolt, nBolts, boltR, boltH, mat, axis, offset) {
        var grp = new THREE.Group();
        var bGeo = new THREE.CylinderGeometry(boltR || 0.045, boltR || 0.045, boltH || 0.06, 6);
        for (var i = 0; i < (nBolts || 8); i++) {
          var a = (i / (nBolts || 8)) * Math.PI * 2;
          var x = Math.cos(a) * rBolt, y = Math.sin(a) * rBolt;
          var p = axis === 'x' ? [offset || 0, x, y] : (axis === 'y' ? [x, offset || 0, y] : [x, y, offset || 0]);
          var rot = axis === 'x' ? [0, 0, Math.PI / 2] : (axis === 'z' ? [Math.PI / 2, 0, 0] : [0, 0, 0]);
          kit.add(grp, bGeo, mat || kitM.steel, { pos: p, rot: rot, ownerSub: findOwnerSubGroup(parent) });
        }
        (typeof parent === 'string' ? subMap[parent] : parent).add(grp);
        return grp;
      }
    },
    sub: function(id, cfg) {
      cfg = cfg || {};
      cfg.id = id;
      return registerSub(cfg);
    },
    add: function(parent, geo, mat, opts) {
      var parentObj = typeof parent === 'string' ? subMap[parent] : parent;
      if (!parentObj) parentObj = machineRoot;
      if (!geo) return null;
      // دعم تمرير THREE.Group أو THREE.Mesh أو أي THREE.Object3D مباشرةً عبر kit.add(parent, obj, opts)
      if (geo.isObject3D) {
        var objOpts = (mat && typeof mat === 'object' && !mat.isMaterial) ? mat : (opts || {});
        var objOwnerSub = objOpts.ownerSub || findOwnerSubGroup(parentObj);
        if (objOpts.pos) geo.position.set(objOpts.pos[0]||0, objOpts.pos[1]||0, objOpts.pos[2]||0);
        if (objOpts.rot) geo.rotation.set(objOpts.rot[0]||0, objOpts.rot[1]||0, objOpts.rot[2]||0);
        if (objOpts.scale) {
          if (typeof objOpts.scale === 'number') geo.scale.set(objOpts.scale, objOpts.scale, objOpts.scale);
          else geo.scale.set(objOpts.scale[0]||1, objOpts.scale[1]||1, objOpts.scale[2]||1);
        }
        parentObj.add(geo);
        geo.traverse(function(ch){
          if (ch && ch.isMesh) {
            if (allMeshes.indexOf(ch) === -1) allMeshes.push(ch);
            if (objOwnerSub && objOwnerSub.userData && objOwnerSub.userData.meshes && objOwnerSub.userData.meshes.indexOf(ch) === -1) {
              objOwnerSub.userData.meshes.push(ch);
            }
            if (ch.material && !Array.isArray(ch.material)) {
              if (!ch.material.clippingPlanes || !ch.material.clippingPlanes.length) {
                if (!objOpts.noClip) {
                  ch.material.clippingPlanes = [clipPlane];
                  ch.material.clipShadows = true;
                }
              }
            }
          }
        });
        return geo;
      }
      opts = opts || {};
      var ownerSub = opts.ownerSub || findOwnerSubGroup(parentObj);
      var baseMat = mat || kitM.alu;
      if (typeof baseMat === 'string' || typeof baseMat === 'number') {
        baseMat = makePhysicalMat({ color: baseMat });
      } else if (baseMat && !baseMat.isMaterial && typeof baseMat === 'object') {
        baseMat = makePhysicalMat(baseMat);
      }
      var useMat = baseMat.clone ? baseMat.clone() : baseMat;
      var baseUd = (baseMat.userData || {});
      var isGlass = (typeof opts.glass === 'boolean') ? opts.glass : !!baseUd.isGlass;
      // تفعيل ألوان الرؤوس تلقائيًا عند استخدام kit.G.loft(..., { color }) لإبراز التدرجات التشريحية الحقيقية
      if (geo && geo.attributes && geo.attributes.color) {
        useMat.vertexColors = true;
        if (opts.vertexTint !== true && useMat.color) {
          useMat.color.setHex(0xffffff);
        }
      }
      useMat.clippingPlanes = opts.noClip ? [] : [clipPlane];
      useMat.clipShadows = !opts.noClip;
      if (isGlass) {
        useMat.side = THREE.DoubleSide;
      }
      useMat.userData = {
        baseOpacity: typeof opts.opacity === 'number' ? opts.opacity : (typeof baseUd.baseOpacity === 'number' ? baseUd.baseOpacity : useMat.opacity),
        baseTransparent: baseUd.baseTransparent || useMat.transparent || isGlass,
        isGlass: isGlass,
        baseColor: useMat.color ? useMat.color.clone() : new THREE.Color(0xffffff),
        noClip: !!opts.noClip
      };
      var mesh = new THREE.Mesh(geo, useMat);
      mesh.castShadow = typeof opts.castShadow === 'boolean' ? opts.castShadow : !isGlass;
      mesh.receiveShadow = typeof opts.receiveShadow === 'boolean' ? opts.receiveShadow : true;
      if (opts.pos) mesh.position.set(opts.pos[0]||0, opts.pos[1]||0, opts.pos[2]||0);
      if (opts.rot) mesh.rotation.set(opts.rot[0]||0, opts.rot[1]||0, opts.rot[2]||0);
      if (opts.scale) {
        if (typeof opts.scale === 'number') mesh.scale.set(opts.scale, opts.scale, opts.scale);
        else mesh.scale.set(opts.scale[0]||1, opts.scale[1]||1, opts.scale[2]||1);
      }
      parentObj.add(mesh);
      allMeshes.push(mesh);
      if (ownerSub && ownerSub.userData && ownerSub.userData.meshes) {
        ownerSub.userData.meshes.push(mesh);
      }
      return mesh;
    },
    flow: function(parent, pts3d, opts) {
      opts = opts || {};
      var parentObj = typeof parent === 'string' ? subMap[parent] : parent;
      if (!parentObj) parentObj = machineRoot;
      var ownerSub = findOwnerSubGroup(parentObj);
      var vecs = pts3d.map(function(v){
        return v instanceof THREE.Vector3 ? v : new THREE.Vector3(v[0]||0, v[1]||0, v[2]||0);
      });
      var fCurve = new THREE.CatmullRomCurve3(vecs);
      var grp = new THREE.Group();
      var pCount = Math.max(3, Math.min(36, Math.round(opts.count || 12)));
      var pRad = opts.radius || 0.065;
      var pCol = new THREE.Color(opts.color || accentHex);
      var pGeo = new THREE.SphereGeometry(pRad, 12, 10);
      var droplets = [];
      for (var fi = 0; fi < pCount; fi++) {
        var fMat = makePhysicalMat({
          color: pCol, emissive: pCol, emissiveIntensity: 0.72, roughness: 0.22, metalness: 0.1, noClip: true
        });
        var fm = new THREE.Mesh(pGeo, fMat);
        grp.add(fm);
        droplets.push(fm);
        allMeshes.push(fm);
        if (ownerSub && ownerSub.userData) ownerSub.userData.meshes.push(fm);
      }
      parentObj.add(grp);
      flowSystems.push({ curve: fCurve, droplets: droplets, speed: typeof opts.speed === 'number' ? opts.speed : 0.45 });
      return grp;
    },
    hotspot: function(parent, pos, labelAr, subId, color) {
      var parentObj = typeof parent === 'string' ? subMap[parent] : parent;
      if (!parentObj) parentObj = machineRoot;
      var ownerSub = findOwnerSubGroup(parentObj);
      var sid = subId || (ownerSub ? ownerSub.name : (subsystems[0] ? subsystems[0].id : 'all'));
      var hCol = new THREE.Color(color || accentHex);
      var hMat = makePhysicalMat({ color: hCol, emissive: hCol, emissiveIntensity: 0.45, roughness: 0.25, noClip: true });
      // نقطة ارتكاز دقيقة (2mm studio dot) لا تشوّه المجسّم، تتصل ببطاقة التسمية عبر خط إشارة SVG
      var anchor = new THREE.Mesh(new THREE.SphereGeometry(0.028, 10, 8), hMat);
      anchor.position.set(pos[0]||0, pos[1]||0, pos[2]||0);
      anchor.castShadow = false;
      anchor.receiveShadow = false;
      parentObj.add(anchor);
      allMeshes.push(anchor);
      if (ownerSub && ownerSub.userData) ownerSub.userData.meshes.push(anchor);
      if (hotspotLayerEl) {
        var pinEl = document.createElement('button');
        pinEl.type = 'button';
        pinEl.className = 'td-pin';
        pinEl.dataset.sub = sid;
        pinEl.innerHTML = '<span class="td-pin-dot"></span><span class="td-pin-txt"></span>';
        pinEl.querySelector('.td-pin-txt').textContent = labelAr || sid;
        pinEl.querySelector('.td-pin-dot').style.background = color || accentHex;
        pinEl.addEventListener('click', function(ev){
          ev.stopPropagation();
          selectSubsystem(sid, false);
        });
        hotspotLayerEl.appendChild(pinEl);
        var lineEl = null;
        if (hotspotSvgEl) {
          lineEl = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          lineEl.setAttribute('stroke', color || accentHex);
          lineEl.setAttribute('stroke-width', '1.35');
          lineEl.setAttribute('stroke-opacity', '0.72');
          lineEl.setAttribute('stroke-dasharray', '2.5 2');
          hotspotSvgEl.appendChild(lineEl);
        }
        hotspotPins.push({ mesh: anchor, el: pinEl, lineEl: lineEl, subsystem: sid, color: color || accentHex });
      }
      return anchor;
    },
    setCamera: function(initPos, target, insidePos) {
      customCameraCfg = { init: initPos, target: target || [0, 0, 0], inside: insidePos || null };
    }
  };

  // تشغيل مولّد النحت ثلاثي الأبعاد الإجرائي الحقيقي (TEARDOWN_BUILD) إن وُجد، وإلا العودة لوضع JSON
  var usedCustomBuild = false;
  if (typeof window.TEARDOWN_BUILD === 'function') {
    try {
      var built = window.TEARDOWN_BUILD(THREE, kit) || {};
      if (built.meta && typeof built.meta === 'object') {
        Object.keys(built.meta).forEach(function(k){ spec[k] = built.meta[k]; });
      }
      if (Array.isArray(built.gauges) && built.gauges.length) {
        spec.gauges = built.gauges;
      }
      if (typeof built.update === 'function') {
        customUpdateFn = built.update;
      }
      if (typeof spec.floor_y === 'number') {
        floorY = spec.floor_y;
        shadowFloor.position.y = floorY;
        grid.position.y = floorY - 0.006;
      }
      usedCustomBuild = subsystems.length > 0;
    } catch (buildErr) {
      showErr('خطأ أثناء بناء المجسّم ثلاثي الأبعاد الإجرائي: ' + (buildErr && buildErr.message ? buildErr.message : String(buildErr)));
      return;
    }
  }

  accentHex = spec.accent_color || accentHex;
  document.documentElement.style.setProperty('--accent', accentHex);
  if (spec.title) document.getElementById('tdTitle').textContent = spec.title;
  if (spec.subtitle) document.getElementById('tdSub').textContent = spec.subtitle;
  if (spec.badge_ar) document.getElementById('tdBadge').textContent = spec.badge_ar;
  if (spec.input_label) document.getElementById('inputLabel').textContent = spec.input_label;
  if (spec.chart_label_ar) document.getElementById('chartTitle').textContent = spec.chart_label_ar;

  if (!usedCustomBuild) {
    var specSubs = Array.isArray(spec.subsystems) && spec.subsystems.length ? spec.subsystems : [
      { id: 'main', name_ar: 'الهيكل الرئيسي', role_ar: 'المكوّن الأساسي', detail_ar: 'عرض ثلاثي الأبعاد للآلة.', explode: [0,0,0] }
    ];
    specSubs.forEach(function(s) { registerSub(s); });
  }

  var parts = (!usedCustomBuild && Array.isArray(spec.parts)) ? spec.parts : [];
  parts.forEach(function(p) {
    var targetGrp = subMap[p.subsystem] || subMap[subsystems[0].id];
    var obj;
    if (p.type === 'image_layer') {
      // طبقة صورة واقعية/تشريحية شفافة (PNG RGBA) محمّلة على لوح ثلاثي الأبعاد مع دعم المفصل والتحريك والتفكيك
      var szImg = Array.isArray(p.size) ? p.size : [7.2, 4.8];
      var imgW = szImg[0] || 7.2, imgH = szImg[1] || 4.8;
      var planeGeo = new THREE.PlaneGeometry(imgW, imgH);
      var isGlassImg = !!p.glass || !!p.housing;
      var imgMat = new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: typeof p.opacity === 'number' ? p.opacity : (isGlassImg ? 0.34 : 0.98),
        alphaTest: 0.03,
        side: THREE.DoubleSide,
        depthWrite: !isGlassImg
      });
      imgMat.userData = {
        baseOpacity: imgMat.opacity,
        baseTransparent: true,
        isGlass: isGlassImg,
        isImageLayer: true,
        baseColor: new THREE.Color(0xffffff)
      };
      if (p.image_url) {
        texLoader.load(p.image_url, function(tex){
          if ('colorSpace' in tex && THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
          else tex.encoding = THREE.sRGBEncoding;
          tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy() || 1);
          imgMat.map = tex;
          imgMat.needsUpdate = true;
          if (tex.image && tex.image.width && tex.image.height && !p.lock_aspect) {
            var natRatio = tex.image.width / Math.max(1, tex.image.height);
            var curRatio = imgW / Math.max(0.01, imgH);
            if (Math.abs(natRatio - curRatio) > 0.12) {
              planeMesh.scale.x = natRatio / curRatio;
            }
          }
        });
      }
      var planeMesh = new THREE.Mesh(planeGeo, imgMat);
      planeMesh.renderOrder = isGlassImg ? 4 : 2;
      allMeshes.push(planeMesh);
      targetGrp.userData.meshes.push(planeMesh);

      if (Array.isArray(p.pivot) && p.pivot.length >= 3) {
        obj = new THREE.Group();
        planeMesh.position.set(-(p.pivot[0] || 0), -(p.pivot[1] || 0), -(p.pivot[2] || 0));
        obj.add(planeMesh);
      } else {
        obj = planeMesh;
      }
    } else if (p.type === 'flow_particles') {
      // جسيمات تدفّق ثلاثية الأبعاد حيّة على مسار (رحيق، دم، هواء، وقود، إشارة عصبية)
      var rawFPts = Array.isArray(p.points) && p.points.length >= 2 ? p.points : [[-2, 0, 0.3], [0, 0.4, 0.3], [2, 0, 0.3]];
      var fVecs = rawFPts.map(function(v){ return new THREE.Vector3(v[0]||0, v[1]||0, v[2]||0); });
      var fCurve = new THREE.CatmullRomCurve3(fVecs);
      obj = new THREE.Group();
      var pCount = Math.max(3, Math.min(36, Math.round(p.count || 12)));
      var pRad = (Array.isArray(p.size) ? p.size[0] : p.radius) || 0.085;
      var pCol = new THREE.Color(p.color || accentHex);
      var pGeo = new THREE.SphereGeometry(pRad, 12, 10);
      var droplets = [];
      for (var fi = 0; fi < pCount; fi++) {
        var fMat = new THREE.MeshStandardMaterial({
          color: pCol, emissive: pCol, emissiveIntensity: 0.65, roughness: 0.25, metalness: 0.1
        });
        fMat.userData = { baseOpacity: 1, baseTransparent: false, isGlass: false, baseColor: pCol.clone() };
        var fm = new THREE.Mesh(pGeo, fMat);
        obj.add(fm);
        droplets.push(fm);
        allMeshes.push(fm);
        targetGrp.userData.meshes.push(fm);
      }
      flowSystems.push({
        curve: fCurve,
        droplets: droplets,
        speed: typeof p.speed === 'number' ? p.speed : 0.42
      });
    } else if (p.type === 'hotspot') {
      // دبوس تشريحي تفاعلي ثلاثي الأبعاد مربوط بأقسام البحث العربي
      var hCol = new THREE.Color(p.color || accentHex);
      var hMat = new THREE.MeshStandardMaterial({
        color: hCol, emissive: hCol, emissiveIntensity: 0.7, roughness: 0.25
      });
      hMat.userData = { baseOpacity: 1, baseTransparent: false, isGlass: false, baseColor: hCol.clone() };
      obj = new THREE.Mesh(new THREE.SphereGeometry(0.11, 14, 12), hMat);
      allMeshes.push(obj);
      targetGrp.userData.meshes.push(obj);
      if (hotspotLayerEl) {
        var pinEl = document.createElement('button');
        pinEl.type = 'button';
        pinEl.className = 'td-pin';
        pinEl.dataset.sub = p.subsystem || subsystems[0].id;
        pinEl.innerHTML = '<span class="td-pin-dot"></span><span class="td-pin-txt"></span>';
        pinEl.querySelector('.td-pin-txt').textContent = p.label_ar || (targetGrp.userData.spec && targetGrp.userData.spec.name_ar) || '';
        pinEl.querySelector('.td-pin-dot').style.background = p.color || accentHex;
        pinEl.addEventListener('click', function(ev){
          ev.stopPropagation();
          selectSubsystem(p.subsystem || subsystems[0].id, false);
        });
        hotspotLayerEl.appendChild(pinEl);
        hotspotPins.push({ mesh: obj, el: pinEl, subsystem: p.subsystem || subsystems[0].id });
      }
    } else if (p.type === 'turbine') {
      obj = new THREE.Group();
      var sz = Array.isArray(p.size) ? p.size : [0.35, 1.3, 8, 0.16];
      var hubMat = makeMaterial(p);
      var hub = new THREE.Mesh(new THREE.CylinderGeometry(sz[0]||0.35, sz[0]||0.35, (sz[3]||0.18)*1.5, 20), hubMat);
      hub.rotation.x = Math.PI / 2;
      hub.castShadow = true; hub.receiveShadow = true;
      obj.add(hub);
      allMeshes.push(hub); targetGrp.userData.meshes.push(hub);
      var nBlades = Math.max(3, Math.min(20, Math.round(sz[2] || 8)));
      for (var bi = 0; bi < nBlades; bi++) {
        var bMat = makeMaterial(p);
        var blade = new THREE.Mesh(new THREE.BoxGeometry(sz[1]||1.2, (sz[3]||0.18)*1.4, 0.06), bMat);
        var ang = (bi / nBlades) * Math.PI * 2;
        var pivot = new THREE.Group();
        pivot.rotation.z = ang;
        blade.position.x = (sz[0]||0.35) + (sz[1]||1.2) * 0.45;
        blade.rotation.x = 0.42;
        blade.castShadow = true; blade.receiveShadow = true;
        pivot.add(blade);
        obj.add(pivot);
        allMeshes.push(blade); targetGrp.userData.meshes.push(blade);
      }
    } else {
      var geo = buildGeometry(p);
      var mat = makeMaterial(p);
      obj = new THREE.Mesh(geo, mat);
      obj.castShadow = !mat.userData.isGlass;
      obj.receiveShadow = true;
      allMeshes.push(obj);
      targetGrp.userData.meshes.push(obj);
    }

    var pos = Array.isArray(p.pos) ? p.pos : [0, 0, 0];
    var rot = Array.isArray(p.rot) ? p.rot : [0, 0, 0];
    obj.position.set(pos[0] || 0, pos[1] || 0, pos[2] || 0);
    obj.rotation.set(rot[0] || 0, rot[1] || 0, rot[2] || 0);
    targetGrp.add(obj);

    if (p.motion && p.motion.type) {
      animatedParts.push({
        obj: obj,
        basePos: obj.position.clone(),
        baseRot: obj.rotation.clone(),
        baseScale: obj.scale.clone(),
        motion: p.motion
      });
    }
  });

  // --- معايرة الاستوديو التلقائية لمقياس المجسّم وتأطير الكاميرا (Scale-Invariant Stage + Telephoto Auto-Framing) ---
  var stageScale = 1.0;
  var clipZMin = -4.2, clipZMax = 4.2, clipUnclipped = 14.0;
  var minZoom = 3.2, maxZoom = 24.0, wheelStep = 0.008;
  var measuredBoxInfo = { radius: 4.5, center: [0, 0.3, 0], size: [6, 4, 6], fitDist: 15.0 };
  try {
    machineRoot.updateMatrixWorld(true);
    var mBox = new THREE.Box3().setFromObject(machineRoot);
    if (!mBox.isEmpty() && isFinite(mBox.min.x) && isFinite(mBox.max.x)) {
      var mSize = new THREE.Vector3();
      var mCenter = new THREE.Vector3();
      mBox.getSize(mSize);
      mBox.getCenter(mCenter);
      var mRadius = Math.max(1.2, mSize.length() * 0.5);
      var fovRad = (camera.fov * Math.PI) / 180;
      var fitDist = (mRadius / Math.sin(fovRad * 0.5)) * 1.15;
      measuredBoxInfo = {
        radius: Number(mRadius.toFixed(2)),
        center: [Number(mCenter.x.toFixed(2)), Number(mCenter.y.toFixed(2)), Number(mCenter.z.toFixed(2))],
        size: [Number(mSize.x.toFixed(2)), Number(mSize.y.toFixed(2)), Number(mSize.z.toFixed(2))],
        fitDist: Number(fitDist.toFixed(2))
      };
      stageScale = Math.max(0.6, mRadius / 4.5);
      camera.near = Math.max(0.05, mRadius * 0.008);
      camera.far = Math.max(160, mRadius * 30);
      camera.updateProjectionMatrix();
      minZoom = Math.max(1.6, mRadius * 0.42);
      maxZoom = Math.max(24.0, mRadius * 6.5);
      wheelStep = Math.max(0.008, mRadius * 0.0018);

      clipZMin = mBox.min.z - Math.max(0.4, mSize.z * 0.10);
      clipZMax = mBox.max.z + Math.max(0.4, mSize.z * 0.10);
      clipUnclipped = Math.max(14.0, Math.abs(mBox.max.z) + mRadius * 4.5);
      clipPlane.constant = clipUnclipped;

      if (stageScale > 1.35) {
        var dShadow = Math.max(8.5, mRadius * 2.1);
        keyLight.position.set(mCenter.x - mRadius * 1.45, mCenter.y + mRadius * 3.1, mCenter.z + mRadius * 1.85);
        keyLight.target.position.copy(mCenter);
        scene.add(keyLight.target);
        keyLight.shadow.camera.left = -dShadow;
        keyLight.shadow.camera.right = dShadow;
        keyLight.shadow.camera.top = dShadow;
        keyLight.shadow.camera.bottom = -dShadow;
        keyLight.shadow.camera.near = Math.max(0.5, mRadius * 0.15);
        keyLight.shadow.camera.far = mRadius * 10.5;
        keyLight.shadow.camera.updateProjectionMatrix();

        shadowFloor.scale.set(stageScale, stageScale, 1);
        shadowFloor.position.set(mCenter.x, floorY, mCenter.z);
        grid.scale.set(stageScale, 1, stageScale);
        grid.position.set(mCenter.x, floorY - 0.006 * stageScale, mCenter.z);

        if (gtaoPass && typeof gtaoPass.updateGtaoMaterial === 'function') {
          gtaoPass.updateGtaoMaterial({ radius: 0.32 * Math.min(12, stageScale) });
        }
        hotspotPins.forEach(function(hp){
          if (hp && hp.mesh) hp.mesh.scale.setScalar(Math.min(2.2, Math.max(0.8, stageScale * 0.45)));
        });
      }
    }
  } catch (scaleErr) {}

  // --- الكاميرا المدارية السلسة (Zero-Dependency Orbit & Preset Glide + حماية التأطير التليفوتوغرافي) ---
  var initCam = (customCameraCfg && Array.isArray(customCameraCfg.init)) ? customCameraCfg.init.slice() : (Array.isArray(spec.camera_init) ? spec.camera_init.slice() : [9.5, 5.2, 11.2]);
  var initTarget = (customCameraCfg && Array.isArray(customCameraCfg.target)) ? customCameraCfg.target.slice() : (Array.isArray(spec.target_init) ? spec.target_init.slice() : [0, 0.3, 0]);
  try {
    var curTargetV = new THREE.Vector3(initTarget[0]||0, initTarget[1]||0, initTarget[2]||0);
    var curCamV = new THREE.Vector3(initCam[0]||9.5, initCam[1]||5.2, initCam[2]||11.2);
    var boxCenterV = new THREE.Vector3(measuredBoxInfo.center[0], measuredBoxInfo.center[1], measuredBoxInfo.center[2]);
    if (curTargetV.distanceTo(boxCenterV) > measuredBoxInfo.radius * 1.15) {
      initTarget = [boxCenterV.x, boxCenterV.y, boxCenterV.z];
      curTargetV.copy(boxCenterV);
    }
    var curDist = curCamV.distanceTo(curTargetV);
    if (curDist < measuredBoxInfo.fitDist * 0.72) {
      var dirV = curCamV.clone().sub(curTargetV);
      if (dirV.lengthSq() < 1e-4) dirV.set(0.65, 0.38, 0.75);
      dirV.normalize().multiplyScalar(measuredBoxInfo.fitDist);
      var adjCam = curTargetV.clone().add(dirV);
      initCam = [adjCam.x, adjCam.y, adjCam.z];
    }
  } catch (camFitErr) {}
  var camState = {
    target: new THREE.Vector3(initTarget[0], initTarget[1], initTarget[2]),
    goalTarget: new THREE.Vector3(initTarget[0], initTarget[1], initTarget[2]),
    radius: 11.5, goalRadius: 11.5,
    theta: 0.68, goalTheta: 0.68,
    phi: 1.12, goalPhi: 1.12
  };
  function setCamGoalFromXYZ(cx, cy, cz, tx, ty, tz) {
    tx = tx || 0; ty = ty || 0; tz = tz || 0;
    camState.goalTarget.set(tx, ty, tz);
    var dx = cx - tx, dy = cy - ty, dz = cz - tz;
    var r = Math.max(minZoom * 0.6, Math.sqrt(dx*dx + dy*dy + dz*dz));
    camState.goalRadius = r;
    camState.goalTheta = Math.atan2(dx, dz);
    camState.goalPhi = Math.max(0.18, Math.min(Math.PI * 0.48, Math.acos(Math.max(-1, Math.min(1, dy / r)))));
  }
  setCamGoalFromXYZ(initCam[0], initCam[1], initCam[2], initTarget[0], initTarget[1], initTarget[2]);
  camState.radius = camState.goalRadius;
  camState.theta = camState.goalTheta;
  camState.phi = camState.goalPhi;

  var dragging = false, lastX = 0, lastY = 0;
  var autoTour = true;
  var tourTimer = 0;
  var tourStep = 0;

  function stopAutoTour() {
    if (!autoTour) return;
    autoTour = false;
    var b = document.getElementById('btnAutoTour');
    if (b) { b.classList.remove('tour-on'); b.textContent = '🎯 جولة تلقائية'; }
  }

  var stageWrap = document.getElementById('stageWrap');
  stageWrap.addEventListener('pointerdown', function(e){
    stopAutoTour();
    dragging = true; lastX = e.clientX; lastY = e.clientY;
  });
  window.addEventListener('pointermove', function(e){
    if (!dragging) return;
    var dx = e.clientX - lastX, dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    camState.goalTheta -= dx * 0.0075;
    camState.goalPhi = Math.max(0.18, Math.min(Math.PI * 0.49, camState.goalPhi - dy * 0.0065));
  });
  window.addEventListener('pointerup', function(){ dragging = false; });
  stageWrap.addEventListener('wheel', function(e){
    e.preventDefault();
    stopAutoTour();
    camState.goalRadius = Math.max(minZoom, Math.min(maxZoom, camState.goalRadius + e.deltaY * wheelStep));
  }, { passive: false });

  // --- الحالة التفاعلية ---
  var playing = true;
  var speedMult = 1.0;
  var explodeTarget = 0.0;
  var explodeCur = 0.0;
  var displayMode = 'cutaway';
  var selectedSub = 'all';

  function applyVisualMode() {
    subsystems.forEach(function(s) {
      var grp = subMap[s.id];
      var isSel = (selectedSub === 'all' || selectedSub === s.id);
      grp.userData.meshes.forEach(function(mesh) {
        var m = mesh.material;
        if (!m || !m.userData) return;
        var ud = m.userData;
        if (ud.isImageLayer) {
          m.wireframe = false;
          m.transparent = true;
          if (!isSel) {
            m.opacity = 0.14;
            m.color.setHex(0xffffff);
            m.depthWrite = false;
          } else if (displayMode === 'xray') {
            m.opacity = ud.isGlass ? 0.34 : 0.78;
            m.color.setHex(0x8be9fd);
            m.depthWrite = false;
          } else if (displayMode === 'solid') {
            m.opacity = 0.98;
            m.color.setHex(0xffffff);
            m.depthWrite = !ud.isGlass;
          } else { // cutaway
            m.opacity = ud.isGlass ? 0.28 : 0.98;
            m.color.setHex(0xffffff);
            m.depthWrite = !ud.isGlass;
          }
          m.needsUpdate = true;
          return;
        }
        m.wireframe = (displayMode === 'xray');
        if (!isSel) {
          m.transparent = true;
          m.opacity = 0.14;
          m.depthWrite = false;
        } else if (displayMode === 'xray') {
          m.transparent = true;
          m.opacity = ud.isGlass ? 0.25 : 0.72;
          m.depthWrite = false;
        } else if (displayMode === 'solid') {
          m.transparent = false;
          m.opacity = ud.isGlass ? 0.88 : 1.0;
          m.depthWrite = true;
        } else { // cutaway
          m.transparent = ud.baseTransparent || ud.isGlass;
          m.opacity = ud.isGlass ? 0.22 : ud.baseOpacity;
          m.depthWrite = !ud.isGlass;
        }
        m.needsUpdate = true;
      });
    });
  }

  function selectSubsystem(id, fromTour) {
    if (!fromTour) stopAutoTour();
    selectedSub = id;
    document.querySelectorAll('.td-sub-btn').forEach(function(btn){
      btn.classList.toggle('active', btn.dataset.sub === id);
    });
    if (id === 'all') {
      document.getElementById('infoTitle').textContent = spec.title || 'الآلة الكاملة';
      document.getElementById('infoBody').textContent = spec.overview_ar || 'المنظومة كاملة تعمل بتزامن ميكانيكي حي. حرّك شريط التفكيك أو اختر جزءًا محددًا لعزله.';
      setCamGoalFromXYZ(initCam[0], initCam[1], initCam[2], initTarget[0], initTarget[1], initTarget[2]);
    } else {
      var s = subsystems.find(function(x){ return x.id === id; });
      if (s) {
        document.getElementById('infoTitle').textContent = s.name_ar || id;
        document.getElementById('infoBody').textContent = s.detail_ar || s.role_ar || '';
        if (Array.isArray(s.camera) && s.camera.length >= 3) {
          setCamGoalFromXYZ(s.camera[0], s.camera[1], s.camera[2], s.camera[3]||0, s.camera[4]||0, s.camera[5]||0);
        }
      }
    }
    applyVisualMode();
  }

  // تعبئة قائمة الأنظمة الفرعية
  var subList = document.getElementById('subList');
  document.getElementById('subCountBadge').textContent = subsystems.length + ' أجزاء';
  function addSubBtn(id, name, role, color, active) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'td-sub-btn' + (active ? ' active' : '');
    btn.dataset.sub = id;
    btn.innerHTML = '<div><span class="td-sub-name"></span><span class="td-sub-role"></span></div><span class="td-dot"></span>';
    btn.querySelector('.td-sub-name').textContent = name;
    btn.querySelector('.td-sub-role').textContent = role || '';
    btn.querySelector('.td-dot').style.background = color || accentHex;
    btn.addEventListener('click', function(){ selectSubsystem(id, false); });
    subList.appendChild(btn);
  }
  addSubBtn('all', 'المنظومة كاملة', 'عرض جميع الأجزاء مترابطة', '#0f6e56', true);
  subsystems.forEach(function(s){
    addSubBtn(s.id, s.name_ar || s.id, s.role_ar || '', s.color || accentHex, false);
  });

  // تعبئة لوحة القراءات الحية
  var gauges = Array.isArray(spec.gauges) && spec.gauges.length ? spec.gauges : [
    { label_ar: 'السرعة الزاوية', unit_ar: 'دورة/د', base: 1200, amp: 80, freq: 1, decimals: 0 },
    { label_ar: 'الضغط اللحظي', unit_ar: 'بار', base: 24, amp: 18, freq: 2, decimals: 1 }
  ];
  var gaugesGrid = document.getElementById('gaugesGrid');
  var gaugeValueEls = [];
  gauges.slice(0, 4).forEach(function(g) {
    var card = document.createElement('div');
    card.className = 'td-gauge';
    card.innerHTML = '<div class="td-g-lbl"></div><div class="td-g-val"><span class="v">0</span><span class="td-g-unit"></span></div>';
    card.querySelector('.td-g-lbl').textContent = g.label_ar || '';
    card.querySelector('.td-g-unit').textContent = g.unit_ar || '';
    gaugesGrid.appendChild(card);
    gaugeValueEls.push({ el: card.querySelector('.v'), spec: g });
  });

  // ربط أزرار التحكم
  var explodeSlider = document.getElementById('explodeSlider');
  var cutSlider = document.getElementById('cutSlider');
  var speedSlider = document.getElementById('speedSlider');
  explodeSlider.addEventListener('input', function(){
    stopAutoTour();
    explodeTarget = Number(explodeSlider.value) / 100;
    document.getElementById('explodeVal').textContent = explodeSlider.value + '%';
  });
  if (cutSlider) {
    cutSlider.addEventListener('input', function(){
      stopAutoTour();
      cutTarget = Number(cutSlider.value) / 100;
      document.getElementById('cutVal').textContent = cutSlider.value + '%';
    });
  }
  speedSlider.addEventListener('input', function(){
    speedMult = Number(speedSlider.value) / 100;
    document.getElementById('speedVal').textContent = speedMult.toFixed(1) + '×';
  });
  document.getElementById('btnPlayPause').addEventListener('click', function(){
    playing = !playing;
    this.textContent = playing ? '⏸ إيقاف' : '▶ تشغيل';
    this.classList.toggle('active', playing);
  });
  var btnStudioAO = document.getElementById('btnStudioAO');
  if (btnStudioAO) {
    if (!gtaoPass) btnStudioAO.style.display = 'none';
    btnStudioAO.addEventListener('click', function(){
      gtaoEnabled = !gtaoEnabled;
      if (gtaoPass) gtaoPass.enabled = gtaoEnabled;
      this.classList.toggle('active', gtaoEnabled);
    });
  }
  document.getElementById('btnAutoTour').addEventListener('click', function(){
    autoTour = !autoTour;
    tourTimer = 0;
    this.classList.toggle('tour-on', autoTour);
    this.textContent = autoTour ? '🎯 جولة تلقائية' : '🎯 جولة تلقائية';
  });
  document.getElementById('btnReset').addEventListener('click', function(){
    stopAutoTour();
    explodeSlider.value = '0'; explodeTarget = 0; document.getElementById('explodeVal').textContent = '0%';
    if (cutSlider) { cutSlider.value = '0'; cutTarget = 0; document.getElementById('cutVal').textContent = '0%'; }
    speedSlider.value = '100'; speedMult = 1.0; document.getElementById('speedVal').textContent = '1.0×';
    displayMode = 'cutaway';
    document.querySelectorAll('[data-mode]').forEach(function(b){ b.classList.toggle('active', b.dataset.mode === 'cutaway'); });
    selectSubsystem('all', true);
  });
  document.querySelectorAll('[data-mode]').forEach(function(btn){
    btn.addEventListener('click', function(){
      stopAutoTour();
      displayMode = btn.dataset.mode;
      document.querySelectorAll('[data-mode]').forEach(function(b){ b.classList.toggle('active', b === btn); });
      applyVisualMode();
    });
  });
  var camPresets = {
    iso: initCam,
    inside: (customCameraCfg && Array.isArray(customCameraCfg.inside)) ? customCameraCfg.inside : (Array.isArray(spec.camera_inside) ? spec.camera_inside : [4.6, 2.2, 5.4]),
    top: [0.1, 15.0, 0.2],
    side: [13.5, 2.0, 0.1]
  };
  document.querySelectorAll('[data-cam]').forEach(function(btn){
    btn.addEventListener('click', function(){
      stopAutoTour();
      document.querySelectorAll('[data-cam]').forEach(function(b){ b.classList.toggle('active', b === btn); });
      var c = camPresets[btn.dataset.cam] || initCam;
      setCamGoalFromXYZ(c[0], c[1], c[2], initTarget[0], initTarget[1], initTarget[2]);
    });
  });
  var btnLabels = document.getElementById('btnLabels');
  if (btnLabels) {
    btnLabels.addEventListener('click', function(){
      showLabels = !showLabels;
      btnLabels.classList.toggle('active', showLabels);
      if (hotspotLayerEl) hotspotLayerEl.style.display = showLabels ? '' : 'none';
      if (hotspotSvgEl) hotspotSvgEl.style.display = showLabels ? '' : 'none';
    });
  }
  var btnHudToggle = document.getElementById('btnHudToggle');
  if (btnHudToggle) {
    btnHudToggle.addEventListener('click', function(){
      var hidden = document.body.classList.toggle('td-hud-hidden');
      btnHudToggle.classList.toggle('active', hidden);
      btnHudToggle.textContent = hidden ? '👁 إظهار الألواح' : '👁 عرض كامل';
    });
  }

  // الرسم البياني اللحظي (Canvas)
  var chartCanvas = document.getElementById('telemetryChart');
  var chartCtx = chartCanvas.getContext('2d');
  var chartHistory = [];
  function drawTelemetryChart(sampleNorm) {
    chartHistory.push(Math.max(0.05, Math.min(0.95, sampleNorm)));
    if (chartHistory.length > 72) chartHistory.shift();
    var cw = chartCanvas.width, ch = chartCanvas.height;
    chartCtx.clearRect(0, 0, cw, ch);
    chartCtx.strokeStyle = 'rgba(27,34,32,0.10)';
    chartCtx.lineWidth = 1;
    for (var gy = 18; gy < ch; gy += 20) {
      chartCtx.beginPath(); chartCtx.moveTo(0, gy); chartCtx.lineTo(cw, gy); chartCtx.stroke();
    }
    if (chartHistory.length < 2) return;
    chartCtx.beginPath();
    chartHistory.forEach(function(v, i){
      var x = (i / 71) * cw;
      var y = ch - v * (ch - 14) - 7;
      if (i === 0) chartCtx.moveTo(x, y); else chartCtx.lineTo(x, y);
    });
    chartCtx.strokeStyle = accentHex;
    chartCtx.lineWidth = 2.4;
    chartCtx.stroke();
    chartCtx.lineTo(((chartHistory.length - 1) / 71) * cw, ch);
    chartCtx.lineTo(0, ch);
    chartCtx.closePath();
    chartCtx.fillStyle = 'rgba(200, 75, 49, 0.14)';
    chartCtx.fill();
  }

  function resize() {
    var w = Math.max(4, window.innerWidth), h = Math.max(4, window.innerHeight);
    renderer.setPixelRatio(maxDpr);
    renderer.setSize(w, h, false);
    if (composer) {
      composer.setPixelRatio(maxDpr);
      composer.setSize(w, h);
    }
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();
  selectSubsystem('all', true);

  // حلقة التحديث الرئيسية 60fps
  var simTime = 0;
  var prevTs = performance.now();
  var frameIdx = 0;

  function tick(now) {
    requestAnimationFrame(tick);
    var dt = Math.min(0.05, (now - prevTs) / 1000);
    prevTs = now;
    if (playing) simTime += dt * speedMult;

    // جولة تلقائية ذكية تستعرض التفكيك والأجزاء حتى يتدخل المستخدم
    if (autoTour) {
      tourTimer += dt;
      camState.goalTheta += dt * 0.20;
      if (tourTimer > 4.2) {
        tourTimer = 0;
        tourStep = (tourStep + 1) % (subsystems.length + 2);
        if (tourStep === 0) {
          explodeTarget = 0; explodeSlider.value = '0'; document.getElementById('explodeVal').textContent = '0%';
          selectSubsystem('all', true);
        } else if (tourStep === subsystems.length + 1) {
          selectSubsystem('all', true);
          explodeTarget = 0.78; explodeSlider.value = '78'; document.getElementById('explodeVal').textContent = '78%';
        } else {
          explodeTarget = 0.22; explodeSlider.value = '22'; document.getElementById('explodeVal').textContent = '22%';
          selectSubsystem(subsystems[tourStep - 1].id, true);
        }
      }
    }

    // تقارب سلس للتفكيك ومستوى القطع المقطعي والكاميرا
    explodeCur += (explodeTarget - explodeCur) * Math.min(1, dt * 7);
    cutCur += (cutTarget - cutCur) * Math.min(1, dt * 8);
    clipPlane.constant = (cutCur < 0.005) ? clipUnclipped : (clipZMax - cutCur * (clipZMax - clipZMin));
    subsystems.forEach(function(s){
      var grp = subMap[s.id];
      var ev = grp.userData.explodeVec;
      grp.position.set(ev.x * explodeCur, ev.y * explodeCur, ev.z * explodeCur);
    });

    camState.target.lerp(camState.goalTarget, Math.min(1, dt * 6));
    camState.radius += (camState.goalRadius - camState.radius) * Math.min(1, dt * 6);
    camState.theta += (camState.goalTheta - camState.theta) * Math.min(1, dt * 6);
    camState.phi += (camState.goalPhi - camState.phi) * Math.min(1, dt * 6);
    var sinP = Math.sin(camState.phi);
    camera.position.set(
      camState.target.x + camState.radius * sinP * Math.sin(camState.theta),
      camState.target.y + camState.radius * Math.cos(camState.phi),
      camState.target.z + camState.radius * sinP * Math.cos(camState.theta)
    );
    camera.lookAt(camState.target);

    // تحديث النحت/الحركة الميكانيكية المخصّصة (TEARDOWN_BUILD) إن وُجدت
    var customTelemetry = null;
    if (customUpdateFn) {
      try {
        customTelemetry = customUpdateFn(simTime, {
          dt: dt, playing: playing, speed: speedMult, explode: explodeCur, cut: cutCur, mode: displayMode, selected: selectedSub
        });
      } catch (uErr) {}
    }

    // تحديث الحركة الميكانيكية البارامترية من متغيّر simTime الواحد
    for (var i = 0; i < animatedParts.length; i++) {
      var item = animatedParts[i];
      var m = item.motion;
      var spd = typeof m.speed === 'number' ? m.speed : 2.2;
      var amp = typeof m.amp === 'number' ? m.amp : 0.6;
      var ph = typeof m.phase === 'number' ? m.phase : 0;
      var ang = simTime * spd + ph;
      var o = item.obj;
      switch (m.type) {
        case 'rotate_x': o.rotation.x = item.baseRot.x + ang; break;
        case 'rotate_y': o.rotation.y = item.baseRot.y + ang; break;
        case 'rotate_z': o.rotation.z = item.baseRot.z + ang; break;
        case 'reciprocate_x': o.position.x = item.basePos.x + Math.sin(ang) * amp; break;
        case 'reciprocate_y': o.position.y = item.basePos.y + Math.sin(ang) * amp; break;
        case 'reciprocate_z': o.position.z = item.basePos.z + Math.sin(ang) * amp; break;
        case 'crank_rod':
          o.position.y = item.basePos.y + Math.sin(ang) * amp;
          o.rotation.z = item.baseRot.z + Math.cos(ang) * (m.tilt || 0.24);
          break;
        case 'valve': {
          var lift = Math.max(0, Math.sin(ang) - 0.62) / 0.38;
          o.position.y = item.basePos.y - lift * amp;
          break;
        }
        case 'glow_pulse': {
          var pwr = Math.pow(Math.max(0, Math.sin(ang)), 6);
          if (o.material && o.material.emissiveIntensity != null) {
            o.material.emissiveIntensity = 0.08 + pwr * (m.intensity || 2.2);
          }
          var sc = 0.72 + pwr * 0.42;
          o.scale.set(item.baseScale.x * sc, item.baseScale.y * sc, item.baseScale.z * sc);
          break;
        }
        case 'pulse_scale': {
          var ps = 1.0 + Math.sin(ang) * amp;
          o.scale.set(item.baseScale.x * ps, item.baseScale.y * ps, item.baseScale.z * ps);
          break;
        }
        case 'swing_z':
        case 'flap_z':
          o.rotation.z = item.baseRot.z + Math.sin(ang) * amp;
          break;
        case 'swing_x':
        case 'flap_x':
          o.rotation.x = item.baseRot.x + Math.sin(ang) * amp;
          break;
        case 'flap_y':
          o.rotation.y = item.baseRot.y + Math.sin(ang) * amp;
          break;
        case 'orbit_y': {
          var rad = m.radius || 2.2;
          o.position.x = item.basePos.x + Math.cos(ang) * rad;
          o.position.z = item.basePos.z + Math.sin(ang) * rad;
          break;
        }
      }
    }

    // تحديث جسيمات التدفّق ثلاثية الأبعاد على مساراتها
    for (var fi = 0; fi < flowSystems.length; fi++) {
      var fs = flowSystems[fi];
      var nDrop = fs.droplets.length;
      for (var di = 0; di < nDrop; di++) {
        var u = ((simTime * fs.speed) + (di / nDrop)) % 1.0;
        if (u < 0) u += 1.0;
        var pt = fs.curve.getPointAt(u);
        fs.droplets[di].position.copy(pt);
        var edgeFade = Math.sin(u * Math.PI);
        var sVal = 0.55 + edgeFade * 0.65;
        fs.droplets[di].scale.set(sVal, sVal, sVal);
      }
    }

    // إسقاط الدبابيس التشريحية ثلاثية الأبعاد مع خطوط إشارة SVG وتفادي التداخل التلقائي (Leader-Line Callouts)
    if (hotspotPins.length) {
      var vpW = window.innerWidth, vpH = window.innerHeight;
      var tmpV = new THREE.Vector3();
      var placed = [];
      for (var hi = 0; hi < hotspotPins.length; hi++) {
        var hp = hotspotPins[hi];
        hp.mesh.getWorldPosition(tmpV);
        tmpV.project(camera);
        var visible = showLabels && (tmpV.z > -1 && tmpV.z < 1);
        var ax = (tmpV.x * 0.5 + 0.5) * vpW;
        var ay = (-tmpV.y * 0.5 + 0.5) * vpH;
        if (!visible || ax < 18 || ax > vpW - 18 || ay < 18 || ay > vpH - 18) {
          hp.el.style.display = 'none';
          if (hp.lineEl) hp.lineEl.style.display = 'none';
          continue;
        }
        // دفع بطاقة التسمية خارج المركز قليلًا بمسار نظيف وتفادي تداخل البطاقات المتجاورة
        var lx = ax + (ax >= vpW * 0.5 ? 28 : -28);
        var ly = ay - 26;
        lx = Math.max(225, Math.min(vpW - 225, lx));
        ly = Math.max(72, Math.min(vpH - 42, ly));
        for (var pi = 0; pi < placed.length; pi++) {
          if (Math.abs(lx - placed[pi].x) < 118 && Math.abs(ly - placed[pi].y) < 26) {
            ly = (ly <= placed[pi].y) ? (placed[pi].y - 28) : (placed[pi].y + 28);
            ly = Math.max(72, Math.min(vpH - 42, ly));
          }
        }
        placed.push({ x: lx, y: ly });
        hp.el.style.display = 'inline-flex';
        hp.el.style.left = lx.toFixed(1) + 'px';
        hp.el.style.top = ly.toFixed(1) + 'px';
        hp.el.classList.toggle('active', selectedSub === hp.subsystem);
        var opVal = (selectedSub === 'all' || selectedSub === hp.subsystem) ? '1' : '0.35';
        hp.el.style.opacity = opVal;
        if (hp.lineEl) {
          hp.lineEl.style.display = '';
          hp.lineEl.setAttribute('x1', ax.toFixed(1));
          hp.lineEl.setAttribute('y1', ay.toFixed(1));
          hp.lineEl.setAttribute('x2', lx.toFixed(1));
          hp.lineEl.setAttribute('y2', ly.toFixed(1));
          hp.lineEl.setAttribute('stroke-opacity', opVal === '1' ? '0.72' : '0.22');
        }
      }
    }

    // تحديث القراءات الحية والرسم البياني كل إطارين
    frameIdx++;
    if (frameIdx % 2 === 0) {
      var chartSignal = (customTelemetry && typeof customTelemetry.chart === 'number')
        ? Math.max(0.06, Math.min(0.94, customTelemetry.chart))
        : (0.5 + 0.38 * Math.sin(simTime * 2.4) * Math.min(1.2, speedMult));
      gaugeValueEls.forEach(function(gv, gi) {
        var gs = gv.spec;
        var dec = typeof gs.decimals === 'number' ? gs.decimals : 0;
        if (customTelemetry && Array.isArray(customTelemetry.gauges) && typeof customTelemetry.gauges[gi] === 'number') {
          gv.el.textContent = customTelemetry.gauges[gi].toFixed(dec);
          return;
        }
        var base = typeof gs.base === 'number' ? gs.base : 100;
        var amp = typeof gs.amp === 'number' ? gs.amp : 10;
        var freq = typeof gs.freq === 'number' ? gs.freq : 1.5;
        var ph = typeof gs.phase === 'number' ? gs.phase : gi * 0.7;
        var raw;
        if (gs.scale_with_speed !== false) {
          raw = base * (playing ? Math.max(0.05, speedMult) : 0) + Math.sin(simTime * freq + ph) * amp * Math.min(1.4, speedMult);
        } else {
          raw = base + Math.sin(simTime * freq + ph) * amp;
        }
        if (gs.type === 'pulse') {
          raw = base + Math.pow(Math.max(0, Math.sin(simTime * freq + ph)), 4) * amp * Math.min(1.4, speedMult);
        }
        gv.el.textContent = raw.toFixed(dec);
        if (gi === 1 && !(customTelemetry && typeof customTelemetry.chart === 'number')) {
          chartSignal = Math.max(0.08, Math.min(0.92, (raw - (base - amp)) / Math.max(1, amp * 2.2)));
        }
      });
      drawTelemetryChart(chartSignal);
    }

    renderStudioFrame();
  }

  function renderStudioFrame() {
    if (gtaoPass && gtaoPass.normalMaterial) {
      var needClip = (cutCur >= 0.005);
      if (needClip !== lastGtaoClipped) {
        lastGtaoClipped = needClip;
        gtaoPass.normalMaterial.clippingPlanes = needClip ? [clipPlane] : null;
        gtaoPass.normalMaterial.needsUpdate = true;
      }
    }
    if (composer) {
      try {
        composer.render();
        return;
      } catch (compErr) {
        composer = null;
        gtaoPass = null;
      }
    }
    renderer.render(scene, camera);
  }

  // واجهة تحكم حتمية لمراجعة الجودة البصرية بالمتصفح (Playwright Vision Self-Review)
  window.__TD_CONTROL__ = {
    setView: function(opts) {
      opts = opts || {};
      stopAutoTour();
      if (typeof opts.playing === 'boolean') playing = opts.playing;
      if (typeof opts.time === 'number') simTime = opts.time;
      if (typeof opts.explode === 'number') {
        explodeTarget = explodeCur = opts.explode;
        explodeSlider.value = String(Math.round(opts.explode * 100));
        document.getElementById('explodeVal').textContent = explodeSlider.value + '%';
      }
      if (typeof opts.cut === 'number') {
        cutTarget = cutCur = opts.cut;
        if (cutSlider) {
          cutSlider.value = String(Math.round(opts.cut * 100));
          document.getElementById('cutVal').textContent = cutSlider.value + '%';
        }
      }
      if (opts.mode) {
        displayMode = opts.mode;
        document.querySelectorAll('[data-mode]').forEach(function(b){ b.classList.toggle('active', b.dataset.mode === displayMode); });
        applyVisualMode();
      }
      if (opts.cam && opts.cam.length >= 3) {
        var tgt = opts.target || initTarget;
        setCamGoalFromXYZ(opts.cam[0], opts.cam[1], opts.cam[2], tgt[0]||0, tgt[1]||0, tgt[2]||0);
        camState.target.copy(camState.goalTarget);
        camState.radius = camState.goalRadius;
        camState.theta = camState.goalTheta;
        camState.phi = camState.goalPhi;
      }
      if (opts.hideHud) {
        document.querySelectorAll('.td-topbar,.td-dock-right,.td-dock-left,.td-hint,#hotspotLayer,#hotspotSvg').forEach(function(el){ el.style.display = 'none'; });
      } else {
        document.querySelectorAll('.td-topbar,.td-dock-right,.td-dock-left,.td-hint,#hotspotLayer,#hotspotSvg').forEach(function(el){ el.style.display = ''; });
      }
      // تحديث فوري للمشهد ورسم إطار واحد نظيف
      clipPlane.constant = (cutCur < 0.005) ? clipUnclipped : (clipZMax - cutCur * (clipZMax - clipZMin));
      subsystems.forEach(function(s){
        var grp = subMap[s.id];
        var ev = grp.userData.explodeVec;
        grp.position.set(ev.x * explodeCur, ev.y * explodeCur, ev.z * explodeCur);
      });
      var sinP = Math.sin(camState.phi);
      camera.position.set(
        camState.target.x + camState.radius * sinP * Math.sin(camState.theta),
        camState.target.y + camState.radius * Math.cos(camState.phi),
        camState.target.z + camState.radius * sinP * Math.cos(camState.theta)
      );
      camera.lookAt(camState.target);
      if (customUpdateFn) {
        try { customUpdateFn(simTime, { dt: 0.016, playing: playing, speed: speedMult, explode: explodeCur, cut: cutCur, mode: displayMode, selected: selectedSub }); } catch (e) {}
      }
      renderStudioFrame();
    },
    info: function() {
      return {
        revision: THREE.REVISION,
        hasGTAO: !!gtaoPass,
        subsystems: subsystems.length,
        meshes: allMeshes.length,
        initCam: initCam,
        initTarget: initTarget,
        box: measuredBoxInfo
      };
    }
  };
  window.__TD_READY__ = true;
  requestAnimationFrame(tick);
})();
</script>
</body>
</html>
"""


# =============================================================================
# 2) السمات الأساسية المدمجة في المغني (Built-in Flagship Simat)
# =============================================================================

BUILTIN_SIMAT: List[Dict[str, Any]] = [
    {
        "id": "scholarly-interactive-html",
        "slug": "scholarly-interactive-html",
        "name": "إخراج بحثي تفاعلي (عروض + معاني الكلمات)",
        "icon": "🎨",
        "category": "interactive_html",
        "description": "يحوّل البحث أو الإجابة إلى صفحة HTML عربية فاخرة ملوّنة مع فهرس جانبي، وشرح معاني الكلمات الغريبة عند النقر عليها، وتقطيع عروضي تفاعلي لأبيات الشعر (البحر والتفعيلات والحركات والسكنات).",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني",
        "tags": ["HTML", "عروض", "معاني الكلمات", "إخراج بحثي", "تفاعلي"],
        "source_url": "",
        "instructions": """أنت محرّر إخراج رقمي تراثي خبير في تطبيق «المغني».
مهمتك تحويل النص أو البحث المعطى إلى **محتوى HTML دلالي نظيف** (بدون وسوم <html> أو <head> أو <body> أو <style>، لأن قالب المغني يتولى التصميم والتفاعل بالكامل).

القواعد الإلزامية للإخراج:
1. نظّم المحتوى بعناوين `<h2>` و`<h3>` واضحة وفقرات `<p>` رصينة.
2. ضع الآيات القرآنية داخل `<div class="ayah-box">﴿ ... ﴾</div>` والأحاديث داخل `<div class="hadith-box">...</div>` والفوائد داخل `<div class="benefit-box">...</div>`.
3. **معاني الكلمات التفاعلية (مهم جدًا):** انتقِ أهم الكلمات الغريبة أو المصطلحات العلمية الدقيقة في النص ووسمها هكذا:
   `<span class="lex" data-root="جذر الكلمة" data-meaning="شرح دقيق وميسر للمعنى في السياق" data-src="اسم المعجم أو المصدر">الكلمة</span>`
4. **التقطيع العروضي لأبيات الشعر (مهم جدًا):** لكل بيت شعر يرد في البحث أو تستشهد به، ضعه داخل:
   `<div class="verse" data-bahr="اسم البحر الشعري" data-kitaba="الكتابة العروضية للبيت" data-taqti="التفعيلات مفصولة بمسافات مثل: فَعُولُنْ مَفَاعِيلُنْ فَعُولُنْ مَفَاعِلُنْ" data-pattern="/0/0 /0/0/0 /0/0 /0//0" data-notes="بيان الزحاف أو العلة بإيجاز">صدر البيت *** عجز البيت</div>`
   استخدم `/` للمتحرك و`0` للساكن في `data-pattern`.
5. **الإحالات العلمية:** وسم الإحالات بـ `<span class="ref-chip" data-book="اسم الكتاب" data-loc="الجزء والصفحة" data-note="موضع الشاهد">اسم الكتاب</span>`.
6. أخرج شيفرة HTML الدلالية مباشرةً دون مقدمات إنشائية.""",
        "template_html": SCHOLARLY_INTERACTIVE_TEMPLATE,
        "demo_title": "شواهد البلاغة والفصاحة والعروض في التراث العربي",
        "demo_subtitle": "نموذج حي لسمة الإخراج البحثي التفاعلي: جرّب النقر على الكلمات المظلّلة وزر «تقطيع عروضي»",
        "demo_sample": """<h2>أولًا: جمال البيان وفصاحة الألفاظ</h2>
<p>يُعدّ استحضار <span class="lex" data-root="غ-ر-ب" data-meaning="اللفظ القليل الاستعمال الذي يحتاج إلى كشف معناه في معاجم اللغة" data-src="لسان العرب">غريب اللغة</span> وفهم <span class="lex" data-root="د-ل-ل" data-meaning="ما يُفهم من اللفظ بالوضع أو السياق أو التضمين البلاغي" data-src="التعريفات للجرجاني">الدلالة</span> السياقية من أعظم مفاتيح فهم نصوص الوحي والشعر العربي القديم <span class="ref-chip" data-book="المزهر في علوم اللغة" data-loc="ج 1 ص 184" data-note="باب معرفة الغريب والشاذ">المزهر للسيوطي</span>.</p>
<div class="ayah-box">﴿ وَمَا أَرْسَلْنَا مِن رَّسُولٍ إِلَّا بِلِسَانِ قَوْمِهِ لِيُبَيِّنَ لَهُمْ ﴾</div>
<p>ولم يكن النقد العربي القديم يكتفي بحسن <span class="lex" data-root="س-ب-ك" data-meaning="إحكام نظم الكلمات وتآلفها الصوتي والمعنوي كأنها سبيكة واحدة" data-src="الصناعتين لأبي هلال العسكري">السبك</span>، بل قرن بين صفاء المعنى وإيقاع <span class="lex" data-root="ع-ر-ض" data-meaning="علم يُعرف به صحيح أوزان الشعر العربي وفاسدها وما يعتريها من زحافات وعلل" data-src="الكافي في العروض والقوافي">العروض</span>.</p>

<h2>ثانيًا: شواهد شعرية مع التقطيع العروضي التفاعلي</h2>
<p>قال امرؤ القيس في مطلع معلقته الشهيرة مستوقفًا صاحبيه على <span class="lex" data-root="ط-ل-ل" data-meaning="ما شخص وبقي من آثار الديار بعد رحيل أهلها" data-src="الصحاح للجوهري">الأطلال</span>:</p>
<div class="verse" data-bahr="الطويل" data-kitaba="قفا نبك من ذكرى حبيبن ومنزلِ *** بسقط اللوى بين الدّخول فحوملِ" data-taqti="فَعُولُنْ مَفَاعِيلُنْ فَعُولُنْ مَفَاعِلُنْ *** فَعُولُنْ مَفَاعِيلُنْ فَعُولُنْ مَفَاعِلُنْ" data-pattern="//0/0 //0/0/0 //0/0 //0//0  //0/0 //0/0/0 //0/0 //0//0" data-notes="جاءت العروض والضرب مقبوضتين (مَفَاعِلُنْ) بحذف الخامس الساكن وهو القبض المستحسن في الطويل.">قِفَا نَبْكِ مِنْ ذِكْرَى حَبِيبٍ وَمَنْزِلِ *** بِسِقْطِ اللِّوَى بَيْنَ الدَّخُولِ فَحَوْمَلِ</div>

<p>وقال أبو الطيب المتنبي مفتخرًا بعزيمة <span class="lex" data-root="ه-م-م" data-meaning="علو الإرادة والمضاء نحو معالي الأمور بلا فتور" data-src="تاج العروس">الهمة</span> وسموّ المطلب:</p>
<div class="verse" data-bahr="الطويل" data-kitaba="على قدر أهل العزم تأتي العزائمُ *** وتأتي على قدر الكرام المكارمُ" data-taqti="فَعُولُنْ مَفَاعِيلُنْ فَعُولُنْ مَفَاعِلُنْ *** فَعُولُنْ مَفَاعِيلُنْ فَعُولُنْ مَفَاعِلُنْ" data-pattern="//0/0 //0/0/0 //0/0 //0//0  //0/0 //0/0/0 //0/0 //0//0" data-notes="بيت سليم الوزن من البحر الطويل، تصريع مطلعه يزيد الإيقاع وضوحًا وثباتًا.">عَلَى قَدْرِ أَهْلِ العَزْمِ تَأْتِي العَزَائِمُ *** وَتَأْتِي عَلَى قَدْرِ الكِرَامِ المَكَارِمُ</div>

<div class="benefit-box"><strong>فائدة منهجية:</strong> يتيح لك هذا الإخراج التفاعلي حفظ البحث كملف HTML واحد يعمل بلا إنترنت، فينتفع القارئ بشرح الغريب والتقطيع العروضي بلمسة واحدة دون ازدحام الحواشي.</div>""",
    },
    {
        "id": "arud-prosody-studio",
        "slug": "arud-prosody-studio",
        "name": "المرصد العروضي التفاعلي للشعر العربي",
        "icon": "🎵",
        "category": "prosody",
        "description": "تحليل عروضي ولغوي متكامل للأبيات والقصائد: يحدد البحر، ويفصّل الكتابة العروضية، والتفعيلات، والحركات والسكنات، والزحافات والعلل، مع بطاقات معاني الغريب.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني",
        "tags": ["عروض", "شعر", "تقطيع", "قافية"],
        "source_url": "",
        "instructions": """أنت عروضي وناقد أدبي خبير في علم العروض والقوافي.
حوّل الأبيات أو القصيدة المطلوبة إلى محتوى HTML دلالي نظيف (بدون <html> أو <style>):
1. ابدأ بـ `<h2>التحليل العروضي العام</h2>` يذكر البحر الشعري والوزن والرويّ والقافية.
2. اعرض كل بيت داخل بطاقة `<div class="verse" data-bahr="..." data-kitaba="..." data-taqti="..." data-pattern="..." data-notes="...">صدر البيت *** عجز البيت</div>`.
   - تأكد من دقة الكتابة العروضية (فك الإدغام، إثبات التنوين نونًا ساكنة، إشباع حركة الروي).
   - ضع في `data-pattern` الحركات `/` والسكنات `0` مفصولة بمسافات بين التفعيلات.
3. اشرح الكلمات الشعرية الدقيقة في فقرات الشرح باستخدام `<span class="lex" data-root="..." data-meaning="..." data-src="...">الكلمة</span>`.
4. اختم بـ `<div class="benefit-box">خلاصة الإيقاع الموسيقي والجرس الصوتي للقصيدة</div>`.""",
        "template_html": SCHOLARLY_INTERACTIVE_TEMPLATE,
        "demo_title": "المرصد العروضي: دراسة بيت من البحر الكامل",
        "demo_subtitle": "عرض تفصيلي للكتابة العروضية والتفعيلات والزحافات",
        "demo_sample": """<h2>التحليل العروضي العام</h2>
<p>البيت الآتي للشافعي رحمه الله من <span class="lex" data-root="ك-م-ل" data-meaning="أحد بحور الشعر الستة عشر، وزنه متفاعلن ست مرات، سُمي كاملًا لكمال حركاته" data-src="العقد الفريد">البحر الكامل</span> التام، يتسم بإيقاع متدفق وجرس واضح.</p>
<div class="verse" data-bahr="الكامل" data-kitaba="ولرب نازلتن يضيق لها الفتى *** ذرعن وعند الله منها المخرجُ" data-taqti="مُتَفَاعِلُنْ مُتَفَاعِلُنْ مُتَفَاعِلُنْ *** مُتْفَاعِلُنْ مُتْفَاعِلُنْ مُتْفَاعِلُنْ" data-pattern="///0//0 ///0//0 ///0//0  /0/0//0 /0/0//0 /0/0//0" data-notes="جاءت تفعيلات العجز مضمرة (مُتْفَاعِلُنْ) بتسكين الثاني المتحرك وهو الإضمار، وهو أحسن زحاف في الكامل.">وَلَرُبَّ نَازِلَةٍ يَضِيقُ لَهَا الفَتَى *** ذَرْعًا وَعِنْدَ اللَّهِ مِنْهَا المَخْرَجُ</div>
<div class="benefit-box"><strong>الروي والقافية:</strong> الرويّ هو الجيم المضمومة، والقافية مطلقة مؤسسة على الضم، وقد خدم الإضمار في الشطر الثاني نبرة السكينة والانفراج بعد الشدة.</div>""",
    },
    {
        "id": "comparative-madhhab-atlas",
        "slug": "comparative-madhhab-atlas",
        "name": "أطلس المقارنة الفقهية والتأصيلية",
        "icon": "⚖️",
        "category": "research",
        "description": "يعرض المسائل الخلافية والمقارنات العلمية في بطاقات تفاعلية قابلة للتصفية حسب المذهب أو القول، مع توثيق الأدلة وبطاقة الترجيح وشرح المصطلحات.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني",
        "tags": ["فقه مقارن", "أطلس", "خلاف", "ترجيح"],
        "source_url": "",
        "instructions": """أنت محقق في الفقه المقارن والأصول.
حوّل البحث أو المسألة إلى HTML دلالي نظيف لـ «أطلس المقارنة الفقهية» (بدون <html> أو <style>):
1. افتتح بـ `<p>` قصيرة في تحرير محل النزاع، ووسم المصطلحات الأصولية والفقهية بـ `<span class="lex" data-root="..." data-meaning="...">المصطلح</span>`.
2. ضع الأقوال والمذاهب داخل حاوية `<div class="madhhab-grid">...</div>`، لكل قول/مذهب بطاقة:
   `<section class="madhhab-card" data-madhhab="اسم المذهب أو القول"><h3>اسم المذهب</h3><p><strong>الحكم:</strong> ...</p><p><strong>الدليل ووجه الاستدلال:</strong> ...</p><p><strong>المناقشة:</strong> ...</p></section>`
3. اختم ببطاقة الترجيح: `<div class="tarjih-box"><h3>⚖️ الراجح وسبب الترجيح</h3><p>...</p></div>`.""",
        "template_html": COMPARATIVE_ATLAS_TEMPLATE,
        "demo_title": "أطلس المقارنة: تحرير المسألة الفقهية عبر المذاهب",
        "demo_subtitle": "صفّ البطاقات بحسب المذهب وانقر على المصطلحات المظلّلة",
        "demo_sample": """<p>تحرير <span class="lex" data-root="ح-ر-ر" data-meaning="تحديد موضع الخلاف الدقيق وفصله عن مواضع الاتفاق بين الفقهاء">محل النزاع</span> يُجلي منشأ الخلاف ويضبط استثمار الأدلة الشرعية في المسألة.</p>
<div class="madhhab-grid">
  <section class="madhhab-card" data-madhhab="الحنفية"><h3>المذهب الحنفي</h3><p><strong>القول:</strong> يبني الحكم على عموم <span class="lex" data-root="ق-ي-س" data-meaning="إلحاق فرع بأصل في الحكم لعلة جامعة بينهما">القياس</span> والاستحسان المصلحي عند دفع الحرج.</p><p><strong>الأثر:</strong> التيسير المنضبط بقاعدة رفع الضرر.</p></section>
  <section class="madhhab-card" data-madhhab="المالكية"><h3>المذهب المالكي</h3><p><strong>القول:</strong> يوازن بين ظاهر النص و<span class="lex" data-root="ذ-ر-ع" data-meaning="منع الوسائل المباحة إذا غلب على الظن إفضاؤها إلى مفسدة راجحة">سد الذرائع</span> وعمل أهل المدينة.</p><p><strong>الأثر:</strong> حفظ مقاصد الشريعة الكلية.</p></section>
  <section class="madhhab-card" data-madhhab="الشافعية والحنابلة"><h3>الشافعية والحنابلة</h3><p><strong>القول:</strong> يقدمون صريح النص الأثري ثم القياس الجلي مع ضبط الشروط والضوابط.</p><p><strong>الأثر:</strong> انضباط المعاملة ووضوح مناط التكليف.</p></section>
</div>
<div class="tarjih-box"><h3>⚖️ خلاصة الترجيح</h3><p>القول الراجح هو ما اجتمعت له قوة الدليل الأثري واطّراد القاعدة المقاصدية دون تكلّف أو تعطيل.</p></div>""",
    },
    {
        "id": "concept-cards-study",
        "slug": "concept-cards-study",
        "name": "بطاقات المذاكرة والمراجعة التفاعلية",
        "icon": "🎓",
        "category": "study",
        "description": "يحوّل أي إجابة أو بحث طويل إلى بطاقات مراجعة تفاعلية قابلة للقلب (سؤال وجواب) مع عدّاد إتقان ذاتي لترسيخ الفوائد العلمية.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني",
        "tags": ["مراجعة", "بطاقات", "تعليم", "تلخيص"],
        "source_url": "",
        "instructions": """أنت مصمم تعليمي خبير في تلخيص العلوم الشرعية والإنسانية.
حوّل النص المعطى إلى 6 إلى 12 بطاقة مذاكرة تفاعلية بصيغة HTML دلالية فقط (بدون <html> أو <style>):
اكتب كل بطاقة بالصيغة التالية حرفيًا:
`<div class="flashcard" data-tag="تصنيف قصير" data-q="سؤال مركز ومحدد" data-a="إجابة علمية وافية وموجزة"></div>`
تجنب تكرار الأسئلة، واجعل كل بطاقة تغطي فكرة أو ضابطًا أو دليلًا مستقلًا.""",
        "template_html": FLASHCARDS_STUDY_TEMPLATE,
        "demo_title": "بطاقات المراجعة السريعة",
        "demo_subtitle": "انقر على أي بطاقة لقلبها وعلّم ما أتقنته",
        "demo_sample": """<div class="flashcard" data-tag="أصول الفقه" data-q="ما الفرق بين الفرض والواجب عند الجمهور والحنفية؟" data-a="عند الجمهور هما مترادفان، وعند الحنفية: الفرض ما ثبت بدليل قطعي، والواجب ما ثبت بدليل ظني."></div>
<div class="flashcard" data-tag="مصطلح الحديث" data-q="ما شروط الحديث الصحيح الخمسة؟" data-a="اتصال السند، وعدالة الرواة، وتمام الضبط، وانتفاء الشذوذ، وانتفاء العلة القادحة."></div>
<div class="flashcard" data-tag="العروض" data-q="ما المقصود بالزحاف في علم العروض؟" data-a="تغيير مختص بثواني الأسباب يدخل الحشو والعروض والضرب، وإذا دخل لا يلزم في سائر أبيات القصيدة."></div>""",
    },
    {
        "id": "whatsapp-benefits-story-card",
        "slug": "whatsapp-benefits-story-card",
        "name": "بطاقة 3 فوائد لحالات الواتساب (9:16 + خلفية AI)",
        "icon": "📱",
        "category": "interactive_html",
        "description": "تستخلص أهم 3 فوائد من البحث وتضعها في بطاقة طولية 9:16 بخطوط جوجل (Almarai للعناوين وAmiri للفوائد) مع توليد صورة خلفية تلقائيًا بنموذج الصور المحدد في الإعدادات وطبقة لونية متدرجة.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني",
        "tags": ["واتساب", "9:16", "فوائد", "صور AI", "بطاقة"],
        "source_url": "",
        "instructions": """أنت محرّر فوائد ومصمم محتوى علمي مختص ببطاقات حالات الواتساب الطولية (9:16).
مهمتك استخلاص **أهم 3 فوائد علمية مركّزة** من البحث أو النص المعطى وإخراجها بصيغة HTML دلالي نظيف فقط (بدون <html> أو <style>) لقالب البطاقة الطولية:

القواعد الإلزامية:
1. في السطر الأول تمامًا، اكتب توجيه توليد صورة الخلفية التلقائي (سيُنفَّذ تلقائيًا بنموذج الصور المحدد في إعدادات المغني ويُحقن في خلفية البطاقة تحت الطبقة اللونية المتدرجة) بهذه الصيغة الحرفية:
   `<!-- AI_IMAGE: aspect=9:16 | prompt=وصف إنجليزي بصري فني هادئ ومناسب لموضوع البحث لخلفية طولية 9:16 بلا أي نص أو حروف أو أشخاص -->`
2. أخرج 3 بطاقات فوائد فقط بالصيغة الحرفية الآتية (كل فائدة سطرين إلى ثلاثة مركّزة وواضحة):
   `<article class="benefit-item"><h3><span class="benefit-num">١</span> عنوان الفائدة الأولى</h3><p>نص الفائدة الأولى بصياغة عربية رصينة وموجزة...</p></article>`
   `<article class="benefit-item"><h3><span class="benefit-num">٢</span> عنوان الفائدة الثانية</h3><p>نص الفائدة الثانية...</p></article>`
   `<article class="benefit-item"><h3><span class="benefit-num">٣</span> عنوان الفائدة الثالثة</h3><p>نص الفائدة الثالثة...</p></article>`
3. التزم بالاختصار البليغ (18–32 كلمة لكل فائدة) لتكون البطاقة أنيقة ومقروءة على شاشات الهواتف، ولا تضف مقدمات خارج الوسوم.""",
        "template_html": WHATSAPP_BENEFITS_STORY_TEMPLATE,
        "demo_title": "ثلاث فوائد منتقاة من آداب الطلب والتحقيق",
        "demo_subtitle": "بطاقة طولية 9:16 · خطوط Almarai وAmiri · خلفية AI بطبقة متدرجة",
        "demo_sample": """<!-- AI_IMAGE: aspect=9:16 | prompt=Serene Islamic library archway at warm twilight, soft golden lantern glow, blurred antique parchment shelves, deep emerald atmospheric lighting, vertical 9:16 background, no text, no letters, no people -->
<article class="benefit-item"><h3><span class="benefit-num">١</span> تحرير محل النزاع قبل الترجيح</h3><p>أكثر ما يُخطئ فيه الباحثون إطلاق الخلاف قبل ضبط صورته؛ فمتى حُرِّر محل النزاع اتّضح وجه استدلال كل مذهب وزال توهّم التعارض.</p></article>
<article class="benefit-item"><h3><span class="benefit-num">٢</span> التدرّج بالمتون المعتمدة</h3><p>البناء العلمي المتين يبدأ بضبط أصول الفن ومختصراته المحرّرة، ثم التوسّع في شروحها ومطوّلاتها مع التثبّت من العزو إلى مصادرها الأصلية.</p></article>
<article class="benefit-item"><h3><span class="benefit-num">٣</span> قرنُ الرواية بالدراية والعمل</h3><p>لا تبلغ المعرفة تمامَ ثمرتها إلا حين يُقترن صحةُ النقل بدقّة الفهم، وتُثمر في السمت والعمل والإنصاف عند عرض أقوال أهل العلم.</p></article>""",
    },
    {
        "id": "teardown-3d-simulator",
        "slug": "teardown-3d-simulator",
        "name": "محاكي التفكيك ثلاثي الأبعاد (Teardown 3D)",
        "icon": "⚙️",
        "category": "interactive_html",
        "description": "محرك تفكيك ونحت ثلاثي الأبعاد فوتوواقعي يعمل بـ Three.js r186.1 المحلي + ظلال تلامسية عميقة GTAOPass + 8× MSAA + VSM 4K + NeutralToneMapping + مشرط قطع مقطعي 3D حقيقي + مراجعة بصرية تلقائية بالمتصفح (Playwright Vision).",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "2.5.0",
        "author": "المغني (مستوحى من elvarofficial/teardown)",
        "tags": ["3D", "Three.js r186", "GTAO", "تفكيك", "تشريح", "CAD", "Vision Review", "تفاعلي"],
        "source_url": "https://github.com/elvarofficial/teardown",
        "instructions": """أنت مهندس تصميم CAD ونحت ثلاثي الأبعاد فوتوواقعي خبير في تطبيق «المغني»، تعمل على نفس معمارية `elvarofficial/teardown` (بمحرك `Three.js r186.1` + `GTAOPass` + `8× MSAA` + `VSM 4K` + `NeutralToneMapping`).
مهمتك تحويل الآلة أو الجهاز أو الكائن الحي أو العضو التشريحي الذي في البحث إلى **كود JavaScript إجرائي تفصيلي (300 إلى 600 سطر)** يبني مجسّمًا ثلاثي الأبعاد حقيقيًا 100% عبر الدالة `window.TEARDOWN_BUILD = function(THREE, kit) { ... };`.

### القواعد الذهبية للجودة الفوتوواقعية ثلاثية الأبعاد (إلزامية!):
1. **أخرج كود JavaScript صافيًا فقط** يبدأ بـ `window.TEARDOWN_BUILD = function(THREE, kit) {` وينتهي بـ `};` (بلا `<!DOCTYPE html>` وبلا شرح نصي خارجي وبلا أي روابط خارجية أو `fetch` أو `eval`).
2. **ابدأ دائمًا بكتلة ثوابت هندسية حقيقية في أعلى الدالة (`var BORE = ..., PITCH = ..., L_BODY = ...`)** واشتق منها مواقع كل المفاصل والتروس والأطراف والأنابيب رياضيًا حتى **يتلامس كل جزء بمفصله بدقة تامة بلا أي قطعة عائمة وبلا اختراق أو تداخل**! (مثلاً: مسافة مركزي أي ترسين متعاشقين = مجموع نصفي قطري الخطوة؛ وبداية كل طرف/أنبوب = نقطة اتصاله بالهيكل!).
3. **ممنوع الألواح المسطّحة 2D أو التبسيط السطحي بمكعبات وكرات بدائية!** ابنِ **60 إلى 180 قطعة فرعية ثلاثية الأبعاد منحوتة ومشطوفة الحواف** (لأن محركنا يشغّل `GTAOPass` حقيقي يبرز كل شطفة وبرغي وحلقة وعرق ونتوء بظلال تلامسية عميقة!) مستغلًا كامل قدرات حزمة `kit`:
   - **خامات الاستوديو PBR (`kit.M`)** (كلها تعكس إضاءة PMREM Softboxes وتستجيب تلقائيًا للقطع المقطعي والشفافية):
     `kit.M.blackGloss`, `kit.M.blackMatte`, `kit.M.steel`, `kit.M.alu`, `kit.M.bronze`, `kit.M.gold`, `kit.M.copper`, `kit.M.ceramic`, `kit.M.glass`, `kit.M.amberGlass`, `kit.M.chitinDark`, `kit.M.chitinGold`, `kit.M.wingGlass`, `kit.M.tissue`, `kit.M.accent`, أو `kit.M.custom({color, roughness, metalness, clearcoat, transparent, opacity, emissive, emissiveIntensity, glass})`.
   - **مولّدات النحت والـ CAD الدقيقة (`kit.G`)**:
     - `kit.G.loft(sections, { na, nx, mod, color, axis })` — **الأقوى لنحت الأجسام العضوية والتشريحية الواقعية بدقة المتاحف!** يأخذ مصفوفة مقاطع عرضية فائقة البيضاوية `[{ x, w, t, b, y, n }, ...]` (نصف العرض `w`، ارتفاع علوي `t`، عمق سفلي `b`، ارتفاع المركز `y`، استدارة/تربيع `n=2` بيضاوي و`n=4` مربع مشطوف)، مع دالة `mod(u, a, x)` للحوافّ والأضلاع البارزة (مثل `kit.G.keels(angles, amp, beads, width)`) ودالة `color(u, a, x)` لتلوين الرؤوس (`Vertex Colors`) بتدرّجات لونية حقيقية (يُفعّل `vertexColors` تلقائيًا داخل `kit.add`!). استخدمه لنحت دروع العقرب والحشرات، حلقات البطن والذيل، حجرة السم، الأعضاء الداخلية، وهياكل الطائرات والسفن!
     - `kit.G.keels(angles, amp, beads, width)` — مولّد نتوءات وأضلاع محبّبة يُمرَّر كـ `mod` إلى `kit.G.loft` لإضافة الواقعية الميكروسكوبية للأصداف والدروع والهياكل!
     - `kit.G.ik2(origin, target, l1, l2, bendUp)` — **حلّال كينماتيكا عكسية تحليلي (2-Bone IK)** يُعيد `{ origin, joint, end, angle1 }` لضمان استقرار أقدام الأرجل المفصلية على سطح الأرض `floor_y` بدقة هندسية تامة دون طفو أو اختراق!
     - `kit.G.lathe(pts2d, segs)` — **للأجسام الدورانية والعضوية المنحوتة بدقة** (حوصلة العسل، مكابس بأخاديد حلقات الضغط، حجرات القلب، فوهات المحرك النفاث، العدسات).
     - `kit.G.extrude(shape, depth, bevel)` — **للهياكل المشطوفة الحواف** (جدران كتلة المحرك V، أثقال موازنة العمود المرفقي، أجنحة حشرية ثلاثية الأبعاد معرّقة، أذرع التوصيل، الإطارات).
     - `kit.G.gear(teeth, rOut, rRoot, width, helix, holeR)` — **تروس حلزونية مسنّنة ومشطوفة حقيقية**!
     - `kit.G.helix(r, wireR, turns, height, segs)` — **نوابض لولبية ثلاثية الأبعاد حقيقية** (نوابض الصمامات، القصبات الهوائية الحلزونية، الملفات).
     - `kit.G.ring(rOut, rIn, height, segs)` — أسطوانات زجاجية مجوّفة، محامل، أغلفة توربين.
     - `kit.G.tube(pts3d, radius, tubularSegs, radialSegs)` — أنابيب العادم المنحنية، الأوعية الدموية، القناة الهضمية، العروق.
     - `kit.G.taperedTube(pts3d, rStart, rEnd, tubularSegs, radialSegs)` — **أطراف وأنابيب عضوية مستدقة** (أرجل الحشرة المفصلية الست، قرون الاستشعار، الخرطوم الماص، آلة اللسع، الشرايين المتفرعة).
     - `kit.G.bevelBox(w, h, d, r)` — كتل معدنية مشغولة مشطوفة الحواف.
     - `kit.G.boltCircle(parent, rBolt, nBolts, boltR, boltH, mat, axis, offset)` — حلقات براغي سداسية فورية للواقعية الصناعية.
3. **التفصيل المعماري للكائنات الحية والتشريح (مثل النحلة، القلب البشري، العين، الزهرة):**
   - **النحلة كمثال مرجعي:** لا تستخدم صورًا مسطحة ولا كرات عشوائية! انحتها ثلاثية الأبعاد بالكامل:
     - رأس منحوت بـ `lathe` + عينان مركّبتان مقبّبتان داكنتان لامعتان (`chitinDark`) + 3 أعين بسيطة + قرنا استشعار مفصليان مقوّسان بـ `taperedTube` + خرطوم ماص للرحيق (`taperedTube`)،
     - صدر كيتيني منحوت (`lathe` + أضلاع عضلات طيران داخلية بـ `tissue` مكشوفة في وضع القطاع الشفاف والقطع المقطعي)،
     - بطن مفصلي من **6 حلقات كيتينية متداخلة (`lathe`)** تتناوب فيها شرائط `chitinGold` و`chitinDark` مع `{glass: true}` للغلاف الخارجي، وبداخله أعضاء ثلاثية الأبعاد حقيقية: **حوصلة العسل العنبرية الشفافة (`amberGlass` بـ `lathe`)** + المعي والقناة الهضمية (`tube`) + القلب الظهري النابض (`tube`) + غدد الشمع (`bevelBox`) + كيس السم وآلة اللسع (`taperedTube`)،
     - **4 أجنحة شفافة ثلاثية الأبعاد (`wingGlass` بـ `extrude`)** عليها عروق جناحية ثلاثية الأبعاد (`tube`) مركّبة على مفاصل `THREE.Group` تخفق بسلاسة في `update(t, state)`،
     - **6 أرجل مفصلية ثلاثية الأبعاد** (فخذ → ساق → رسغ بـ `taperedTube`) مع سلتَي حبوب اللقاح الذهبيتين على الرجلين الخلفيتين،
     - مع `kit.flow` لسريان الرحيق الذهبي داخل الخرطوم حتى حوصلة العسل، و5 إلى 7 `kit.hotspot` عربية على الأعضاء الدقيقة!
4. **التفصيل المعماري للآلات الميكانيكية (محرك، توربين، ساعة، مضخة، ذراع آلي):**
   - استخدم جدرانًا مشطوفة (`extrude`)، أغلفة زجاجية (`kit.M.glass` + `{glass: true}`)، براغي (`boltCircle`)، نوابض لولبية (`helix`)، تروسًا حلزونية متعاشقة (`gear`)، أنابيب منحنية (`tube`)، وحركة فيزيائية/مثلثية دقيقة داخل `update(t, state)` (مثل معادلة المكبس والذراع `r*cos + sqrt(L^2 - r^2*sin^2)` وتعشيق التروس بنسبة الأسنان الدقيقة!).
5. **العقد البرمجي المطلوب داخل `window.TEARDOWN_BUILD`:**
   - **المقياس القياسي للاستوديو:** صمّم أبعاد المجسّم حول المركز `(0, 0, 0)` ضمن مدى كليّ يقارب `6 إلى 12` وحدة (واجعل `floor_y` بين `-2.0` و`-3.5`) لتتوافق الإضاءة و`GTAO` والكاميرا تلقائيًا.
   - أنشئ 5 إلى 7 أنظمة فرعية عربية عبر `var g = kit.sub(id, { name_ar, role_ar, detail_ar, color, explode: [dx,dy,dz], camera: [cx,cy,cz,tx,ty,tz] });`
   - أضف القطع عبر `kit.add(groupOrSubId, geo, mat, { pos, rot, scale, glass })` — وعند بناء مفصل متحرك (`var jPivot = new THREE.Group(); parent.add(jPivot);`) **ألحق هندسة ذلك المفصل بـ `jPivot` نفسه عبر `kit.add(jPivot, geo, mat, ...)`** وليس بجذر `subId` حتى تتحرك القطع فعليًا مع مفصلها في `update(t, state)`!
   - أضف تدفّقًا عبر `kit.flow(groupOrSubId, [[x,y,z], ...], { count, radius, color, speed })` ودبابيس عربية عبر `kit.hotspot(groupOrSubId, [x,y,z], 'اسم الجزء', subId, color)`
   - اضبط الكاميرا عبر `kit.setCamera([cx, cy, cz], [tx, ty, tz], [ix, iy, iz])`
   - أعد في النهاية كائنًا بالشكل:
     ```js
     return {
       meta: { title, subtitle, badge_ar: 'تفكيك 3D', accent_color, input_label, chart_label_ar, overview_ar, floor_y },
       gauges: [
         { label_ar: '...', unit_ar: '...', decimals: 0 }, // 4 قراءات حية
       ],
       update: function(t, state) {
         // حرّك جميع المفاصل والأجزاء من المتغيّر t وحده
         return { gauges: [v0, v1, v2, v3], chart: norm01 };
       }
     };
     ```""",
        "template_html": TEARDOWN_3D_TEMPLATE,
        "demo_title": "محرك V8 ذو عمود مرفقي متصالب (Cross-Plane V8 — تفكيك 3D فوتوواقعي)",
        "demo_subtitle": "8 أسطوانات زجاجية بزاوية 90° · نوابض صمامات لولبية حقيقية · تروس توقيت حلزونية · مشرط قطع مقطعي 3D",
        "demo_sample": r"""window.TEARDOWN_BUILD = function(THREE, kit) {
  var M = kit.M, G = kit.G;
  var BORE = 0.56, R_CRANK = 0.34, L_ROD = 1.18, PITCH = 0.92;
  var BANK_ANG = Math.PI / 4;
  var THROWS = [0, Math.PI / 2, 3 * Math.PI / 2, Math.PI];
  var FIRE_PHASE = [
    [0, 3 * Math.PI, Math.PI, 2 * Math.PI],
    [1.5 * Math.PI, 0.5 * Math.PI, 2.5 * Math.PI, 3.5 * Math.PI]
  ];

  var gBlock   = kit.sub('block',   { name_ar: 'كتلة المحرك V90° والأسطوانات الزجاجية', role_ar: 'الحاضن المشغول و8 قمصان زجاجية', detail_ar: 'خمس دعامات هيكلية مشطوفة بزاوية V90° مع حوض زيت سفلي و8 أسطوانات زجاجية عالية الانعكاس تكشف الأشواط الأربعة في اللحظة الحقيقية.', color: '#334155', explode: [0, 0.7, -1.6], camera: [8.8, 4.6, 10.2, 0, 0.45, 0] });
  var gCrank   = kit.sub('crank',   { name_ar: 'العمود المرفقي المتصالب والحدافة', role_ar: 'تحويل الدفع إلى دوران متوازن 90°', detail_ar: 'عمود مرفقي فولاذي متصالب الأطوار (0°-90°-270°-180°) مزوّد بأثقال موازنة مشطوفة وحدافة خلفية مسنّنة لتخزين العزم ومنع الاهتزاز.', color: '#64748b', explode: [0, -1.7, 0], camera: [7.6, 1.2, 8.6, 0, -0.5, 0] });
  var gPistons = kit.sub('pistons', { name_ar: 'المكابس الثمانية وأذرع التوصيل', role_ar: 'حركة ترددية بمعادلة slider-crank الدقيقة', detail_ar: 'ثمانية مكابس ألمنيوم منحوتة بأخاديد حلقات الضغط ومسامير فولاذية تتحرك وفق المعادلة المثلثية الحقيقية للعمود المرفقي، مع وهج شوط القدرة بترتيب الإشعال 1-8-4-3-6-5-7-2.', color: '#c84b31', explode: [0, 2.0, 0], camera: [6.4, 3.8, 7.6, 0, 0.85, 0] });
  var gValves  = kit.sub('valves',  { name_ar: 'رؤوس الصمامات ونوابضها اللولبية', role_ar: '16 صمامًا بنوابض حلزونية وشمعات خزفية', detail_ar: 'عمودا كامات علويان يفتحان 16 صمام سحب وعادم محمّلة بنوابض لولبية ثلاثية الأبعاد حقيقية، مع 8 شمعات إشعال خزفية وأغطية رؤوس قابلة للشفافية.', color: '#d97706', explode: [0, 3.2, 0], camera: [6.6, 5.2, 7.8, 0, 1.85, 0] });
  var gTiming  = kit.sub('timing',  { name_ar: 'منظومة التروس الحلزونية للتوقيت', role_ar: 'مزامنة 2:1 دقيقة بين المرفق والكامات', detail_ar: 'خمسة تروس فولاذية وبرونزية مسنّنة بحلزون مائل مشطوف الحواف تنقل الدوران من العمود المرفقي إلى عمودي الكامات بنسبة 2:1 بدقة تامة.', color: '#0f6e56', explode: [0, 0, 2.4], camera: [5.4, 2.6, 9.6, 0, 0.65, 2.1] });
  var gExhaust = kit.sub('exhaust', { name_ar: 'أنابيب العادم المنحنية والمجمّعان', role_ar: 'تصريف غازات الاحتراق من الضفتين', detail_ar: 'ثمانية أنابيب عادم منحنية منحوتة بمسارات ثلاثية الأبعاد متساوية الطول تنصبّ في مجمّعين جانبيين مزدوجين مع جسيمات تدفّق حراري حي.', color: '#7c2d12', explode: [0, 0.4, -2.6], camera: [-8.6, 3.4, 9.4, 0, 0.6, 0] });

  var bhShape = new THREE.Shape();
  bhShape.moveTo(-0.72, -1.05);
  bhShape.lineTo(0.72, -1.05);
  bhShape.lineTo(0.95, -0.35);
  bhShape.lineTo(1.75, 0.72);
  bhShape.lineTo(1.32, 1.15);
  bhShape.lineTo(0.32, 0.25);
  bhShape.lineTo(-0.32, 0.25);
  bhShape.lineTo(-1.32, 1.15);
  bhShape.lineTo(-1.75, 0.72);
  bhShape.lineTo(-0.95, -0.35);
  bhShape.closePath();
  var mainHole = new THREE.Path();
  mainHole.absarc(0, -0.25, 0.24, 0, Math.PI * 2, true);
  bhShape.holes.push(mainHole);
  var bhGeo = G.extrude(bhShape, 0.16, 0.025);
  for (var bi = 0; bi < 5; bi++) {
    var bz = (bi - 2) * PITCH;
    kit.add(gBlock, bhGeo, M.blackGloss, { pos: [0, 0, bz] });
  }
  kit.add(gBlock, G.bevelBox(1.52, 0.56, PITCH * 4 + 0.36, 0.08), M.blackGloss, { pos: [0, -1.32, 0] });
  kit.add(gBlock, G.bevelBox(1.76, 0.12, PITCH * 4 + 0.48, 0.04), M.alu, { pos: [0, -1.02, 0] });
  for (var sd = -1; sd <= 1; sd += 2) {
    kit.add(gBlock, G.bevelBox(0.18, 0.16, PITCH * 4 + 0.25, 0.03), M.alu, { pos: [sd * 0.92, -0.32, 0] });
  }

  var linerGeo = G.ring(BORE * 0.62, BORE * 0.52, 1.24, 36);
  var deckFlangeGeo = G.bevelBox(0.84, 0.12, PITCH * 4 + 0.28, 0.04);
  for (var bank = 0; bank < 2; bank++) {
    var sgn = bank === 0 ? 1 : -1;
    var bAng = -sgn * BANK_ANG;
    var bankDeck = new THREE.Group();
    bankDeck.position.set(0, -0.25, 0);
    bankDeck.rotation.z = bAng;
    gBlock.add(bankDeck);
    kit.add(bankDeck, deckFlangeGeo, M.blackMatte, { pos: [0, 2.02, 0] });
    for (var ci = 0; ci < 4; ci++) {
      var cz = (ci - 1.5) * PITCH;
      kit.add(bankDeck, linerGeo, M.glass, { pos: [0, 1.38, cz], glass: true });
      kit.add(bankDeck, G.ring(BORE * 0.66, BORE * 0.54, 0.10, 32), M.alu, { pos: [0, 0.78, cz] });
    }
  }

  var crankSpin = new THREE.Group();
  crankSpin.position.set(0, -0.25, 0);
  gCrank.add(crankSpin);
  kit.add(crankSpin, new THREE.CylinderGeometry(0.18, 0.18, PITCH * 4 + 1.05, 32), M.steel, { rot: [Math.PI / 2, 0, 0] });

  var webShape = new THREE.Shape();
  webShape.absarc(0, 0, 0.44, Math.PI * 0.72, Math.PI * 2.28, false);
  webShape.lineTo(0.18, R_CRANK + 0.14);
  webShape.absarc(0, R_CRANK, 0.18, 0, Math.PI, false);
  webShape.closePath();
  var webGeo = G.extrude(webShape, 0.09, 0.018);

  for (var ti = 0; ti < 4; ti++) {
    var tz = (ti - 1.5) * PITCH;
    var thGrp = new THREE.Group();
    thGrp.position.z = tz;
    thGrp.rotation.z = THROWS[ti];
    crankSpin.add(thGrp);
    kit.add(thGrp, webGeo, M.blackMatte, { pos: [0, 0, -0.24] });
    kit.add(thGrp, webGeo, M.blackMatte, { pos: [0, 0, 0.24] });
    kit.add(thGrp, new THREE.CylinderGeometry(0.13, 0.13, 0.46, 24), M.bronze, { pos: [0, R_CRANK, 0], rot: [Math.PI / 2, 0, 0] });
  }
  var rearZ = -(PITCH * 2 + 0.42);
  kit.add(crankSpin, G.gear(44, 1.06, 0.96, 0.16, 0, 0.24), M.blackGloss, { pos: [0, 0, rearZ] });
  kit.add(crankSpin, new THREE.CylinderGeometry(0.84, 0.84, 0.12, 36), M.steel, { pos: [0, 0, rearZ + 0.05], rot: [Math.PI / 2, 0, 0] });
  G.boltCircle(crankSpin, 0.42, 8, 0.04, 0.18, M.bronze, 'z', rearZ + 0.08);

  var pR = BORE * 0.495;
  var pistonGeo = G.lathe([
    [0.01, 0.22], [pR * 0.86, 0.22], [pR, 0.19], [pR, 0.14],
    [pR * 0.91, 0.14], [pR * 0.91, 0.115], [pR, 0.115], [pR, 0.075],
    [pR * 0.91, 0.075], [pR * 0.91, 0.05], [pR, 0.05], [pR, -0.22], [pR * 0.82, -0.22]
  ], 36);
  var ringCompGeo = new THREE.TorusGeometry(pR * 0.97, 0.016, 10, 32);
  var rodGeo = G.bevelBox(0.11, L_ROD, 0.09, 0.025);
  var pinGeo = new THREE.CylinderGeometry(0.06, 0.06, pR * 1.85, 18);
  var chargeGeo = new THREE.CylinderGeometry(pR * 0.93, pR * 0.93, 0.26, 28);

  var cylRig = [];
  for (var b2 = 0; b2 < 2; b2++) {
    var sgn2 = b2 === 0 ? 1 : -1;
    var bAng2 = -sgn2 * BANK_ANG;
    var bankGrp = new THREE.Group();
    bankGrp.position.set(0, -0.25, 0);
    bankGrp.rotation.z = bAng2;
    gPistons.add(bankGrp);

    for (var c2 = 0; c2 < 4; c2++) {
      var zc = (c2 - 1.5) * PITCH;
      var zOff = b2 === 0 ? -0.07 : 0.07;

      var pGrp = new THREE.Group();
      pGrp.position.set(0, 1.4, zc);
      bankGrp.add(pGrp);
      kit.add(pGrp, pistonGeo, M.alu);
      kit.add(pGrp, ringCompGeo, M.steel, { pos: [0, 0.128, 0], rot: [Math.PI / 2, 0, 0] });
      kit.add(pGrp, ringCompGeo, M.bronze, { pos: [0, 0.062, 0], rot: [Math.PI / 2, 0, 0] });
      kit.add(pGrp, pinGeo, M.steel, { pos: [0, -0.05, 0], rot: [Math.PI / 2, 0, 0] });

      var rodGrp = new THREE.Group();
      rodGrp.position.set(0, 0, zc + zOff);
      bankGrp.add(rodGrp);
      kit.add(rodGrp, rodGeo, M.blackGloss, { pos: [0, L_ROD * 0.5, 0] });
      kit.add(rodGrp, new THREE.CylinderGeometry(0.16, 0.16, 0.12, 24), M.bronze, { rot: [Math.PI / 2, 0, 0] });

      var chMat = M.custom({ color: 0xff6b2b, emissive: 0xff5500, emissiveIntensity: 0.0, transparent: true, opacity: 0.0, roughness: 0.2, metalness: 0.0, noClip: true });
      var chMesh = kit.add(bankGrp, chargeGeo, chMat, { pos: [0, 1.84, zc], castShadow: false });

      cylRig.push({ bank: b2, cyl: c2, sgn: sgn2, throwAng: THROWS[c2], firePhase: FIRE_PHASE[b2][c2], pGrp: pGrp, rodGrp: rodGrp, chMesh: chMesh });
    }
  }

  var springGeo = G.helix(0.088, 0.017, 5.5, 0.34, 68);
  var valveStemGeo = new THREE.CylinderGeometry(0.022, 0.022, 0.48, 12);
  var valveHeadGeo = new THREE.CylinderGeometry(0.11, 0.03, 0.055, 20);
  var plugInsGeo = G.lathe([[0.03, 0], [0.068, 0.04], [0.068, 0.28], [0.042, 0.36], [0.02, 0.40]], 20);
  var camLobeShape = new THREE.Shape();
  camLobeShape.absarc(0, 0, 0.11, Math.PI * 0.25, Math.PI * 1.75, false);
  camLobeShape.quadraticCurveTo(0.24, 0, Math.cos(Math.PI * 0.25) * 0.11, Math.sin(Math.PI * 0.25) * 0.11);
  var camLobeGeo = G.extrude(camLobeShape, 0.09, 0.012);

  var camShafts = [];
  var valveRig = [];
  for (var b3 = 0; b3 < 2; b3++) {
    var sgn3 = b3 === 0 ? 1 : -1;
    var bAng3 = -sgn3 * BANK_ANG;
    var headGrp = new THREE.Group();
    headGrp.position.set(0, -0.25, 0);
    headGrp.rotation.z = bAng3;
    gValves.add(headGrp);

    kit.add(headGrp, G.bevelBox(0.92, 0.62, PITCH * 4 + 0.22, 0.08), M.blackGloss, { pos: [0, 2.55, 0], glass: true });
    var camGrp = new THREE.Group();
    camGrp.position.set(0, 2.66, 0);
    headGrp.add(camGrp);
    kit.add(camGrp, new THREE.CylinderGeometry(0.085, 0.085, PITCH * 4 + 0.65, 24), M.steel, { rot: [Math.PI / 2, 0, 0] });
    camShafts.push(camGrp);

    for (var c3 = 0; c3 < 4; c3++) {
      var z3 = (c3 - 1.5) * PITCH;
      kit.add(headGrp, plugInsGeo, M.ceramic, { pos: [0, 2.08, z3] });
      kit.add(headGrp, new THREE.CylinderGeometry(0.025, 0.025, 0.09, 14), M.bronze, { pos: [0, 2.49, z3] });

      for (var vi = 0; vi < 2; vi++) {
        var vz = z3 + (vi === 0 ? -0.18 : 0.18);
        var vx = vi === 0 ? -0.16 : 0.16;
        var vGrp = new THREE.Group();
        vGrp.position.set(vx, 2.26, vz);
        headGrp.add(vGrp);
        kit.add(vGrp, valveStemGeo, M.steel);
        kit.add(vGrp, valveHeadGeo, M.alu, { pos: [0, -0.24, 0] });
        var spMesh = kit.add(headGrp, springGeo, M.bronze, { pos: [vx, 2.26, vz] });
        kit.add(camGrp, camLobeGeo, M.steel, { pos: [0, 0, vz], rot: [0, 0, FIRE_PHASE[b3][c3] * 0.5 + (vi === 0 ? 1.8 : -1.2)] });
        valveRig.push({ vGrp: vGrp, spMesh: spMesh, baseY: 2.26, phase: FIRE_PHASE[b3][c3], isIntake: vi === 0 });
      }
    }
  }

  var frontZ = PITCH * 2 + 0.34;
  // تعشيق دقيق لدوائر الخطوة (pitch circles): المسافة بين المراكز = مجموع نصفَي القطر
  var crankGear = kit.add(gTiming, G.gear(18, 0.48, 0.39, 0.18, 0.18, 0.14), M.steel, { pos: [0, -0.25, frontZ] });
  var idlerGear = kit.add(gTiming, G.gear(24, 0.62, 0.52, 0.18, -0.18, 0.15), M.bronze, { pos: [0, 0.76, frontZ] });
  G.boltCircle(idlerGear, 0.28, 6, 0.028, 0.22, M.steel, 'z', 0);
  var camGears = [];
  for (var b4 = 0; b4 < 2; b4++) {
    var sgn4 = b4 === 0 ? 1 : -1;
    var gx = sgn4 * 1.12, gy = 1.62;
    var cg = kit.add(gTiming, G.gear(36, 0.88, 0.78, 0.18, 0.18, 0.16), M.steel, { pos: [gx, gy, frontZ] });
    G.boltCircle(cg, 0.38, 6, 0.032, 0.22, M.accent, 'z', 0);
    camGears.push(cg);
  }

  for (var b5 = 0; b5 < 2; b5++) {
    var s5 = b5 === 0 ? 1 : -1;
    var colPts = [[s5 * 2.25, 0.38, 1.55], [s5 * 2.35, 0.28, 0.0], [s5 * 2.25, 0.15, -2.55]];
    kit.add(gExhaust, G.tube(colPts, 0.17, 28, 16), M.blackGloss);
    kit.flow(gExhaust, [[s5 * 2.25, 0.38, 1.45], [s5 * 2.35, 0.28, 0.0], [s5 * 2.25, 0.15, -2.65]], { count: 10, radius: 0.055, color: '#f97316', speed: 0.58 });
    for (var c5 = 0; c5 < 4; c5++) {
      var z5 = (c5 - 1.5) * PITCH;
      var hPts = [
        [s5 * 1.52, 1.18, z5],
        [s5 * 2.05, 1.12, z5 - 0.10],
        [s5 * 2.32, 0.74, z5 - 0.26],
        [s5 * 2.28, 0.32, z5 - 0.45]
      ];
      kit.add(gExhaust, G.tube(hPts, 0.095, 24, 14), M.copper);
    }
  }

  kit.hotspot(gBlock,   [1.45, 1.05, 0.9],  'أسطوانة زجاجية V90°', 'block', '#334155');
  kit.hotspot(gPistons, [-1.05, 0.95, 0.45], 'مكبس بأخاديد ضغط', 'pistons', '#c84b31');
  kit.hotspot(gValves,  [1.75, 2.15, -0.4], 'نوابض صمامات لولبية', 'valves', '#d97706');
  kit.hotspot(gTiming,  [0, 0.68, frontZ + 0.22], 'تروس توقيت حلزونية 2:1', 'timing', '#0f6e56');
  kit.hotspot(gExhaust, [-2.35, 0.35, -0.9], 'مجمّع العادم المنحني', 'exhaust', '#ea580c');

  kit.setCamera([10.8, 5.6, 13.4], [0, 0.42, 0], [5.2, 2.5, 6.2]);

  return {
    meta: {
      title: 'محرك V8 ذو عمود مرفقي متصالب (Cross-Plane V8)',
      subtitle: 'ترتيب إشعال 1-8-4-3-6-5-7-2 · 8 أسطوانات زجاجية بزاوية 90° · نوابض لولبية وتروس حلزونية حقيقية',
      badge_ar: 'تفكيك 3D',
      accent_color: '#c84b31',
      input_label: 'سرعة الدوران (Throttle)',
      chart_label_ar: 'ضغط الاحتراق اللحظي (V8)',
      overview_ar: 'محرك V8 رباعي الأشواط بزاوية ضفتين 90° وعمود مرفقي متصالب (0°-90°-270°-180°): تعمل المكابس الثمانية وفق معادلة slider-crank الدقيقة، وتُفتح 16 صمامًا بنوابضها اللولبية عبر تروس توقيت حلزونية بنسبة 2:1. جرّب مشرط القطع المقطعي وشريط التفكيك لفحص الداخل بدقة!',
      floor_y: -1.75
    },
    gauges: [
      { label_ar: 'سرعة الدوران', unit_ar: 'دورة/د', decimals: 0 },
      { label_ar: 'ذروة الضغط', unit_ar: 'بار', decimals: 1 },
      { label_ar: 'العزم اللحظي', unit_ar: 'نيوتن·م', decimals: 0 },
      { label_ar: 'حرارة العادم', unit_ar: '°م', decimals: 0 }
    ],
    update: function(t, state) {
      var theta = t * 3.4;
      crankSpin.rotation.z = theta;
      crankGear.rotation.z = theta;
      idlerGear.rotation.z = -theta * (18 / 24);
      camGears[0].rotation.z = theta * 0.5;
      camGears[1].rotation.z = theta * 0.5;
      camShafts[0].rotation.z = theta * 0.5;
      camShafts[1].rotation.z = theta * 0.5;

      var peakFire = 0;
      for (var i = 0; i < cylRig.length; i++) {
        var c = cylRig[i];
        var bankOffset = c.sgn * BANK_ANG;
        var a = theta + c.throwAng + bankOffset;
        var sinA = Math.sin(a), cosA = Math.cos(a);
        var rodCos = Math.sqrt(Math.max(0.01, L_ROD * L_ROD - R_CRANK * R_CRANK * sinA * sinA));
        var yP = R_CRANK * cosA + rodCos;
        c.pGrp.position.y = yP;

        var pinX = -R_CRANK * sinA;
        var pinY = R_CRANK * cosA;
        c.rodGrp.position.x = pinX;
        c.rodGrp.position.y = pinY;
        c.rodGrp.rotation.z = Math.atan2(pinX, yP - pinY);

        var cyc = ((theta - c.firePhase) % (4 * Math.PI) + 4 * Math.PI) % (4 * Math.PI);
        var glow = (cyc < 1.15) ? Math.sin((cyc / 1.15) * Math.PI) : 0;
        if (glow > peakFire) peakFire = glow;
        c.chMesh.material.opacity = glow * 0.72;
        c.chMesh.material.emissiveIntensity = glow * 2.4;
        c.chMesh.scale.y = 0.5 + (1.6 - Math.min(1.5, yP)) * 1.4;
      }

      for (var j = 0; j < valveRig.length; j++) {
        var vr = valveRig[j];
        var vc = ((theta - vr.phase) % (4 * Math.PI) + 4 * Math.PI) % (4 * Math.PI);
        var lift = 0;
        if (vr.isIntake && vc > 2 * Math.PI && vc < 3 * Math.PI) {
          lift = Math.sin(vc - 2 * Math.PI) * 0.14;
        } else if (!vr.isIntake && vc > Math.PI && vc < 2 * Math.PI) {
          lift = Math.sin(vc - Math.PI) * 0.14;
        }
        vr.vGrp.position.y = vr.baseY - lift;
        vr.spMesh.scale.y = 1.0 - lift * 2.1;
      }

      var spd = state.playing ? state.speed : 0;
      var rpm = 900 + spd * 2700 + Math.sin(t * 2.1) * 35 * spd;
      var bar = 12 + peakFire * 68 * Math.max(0.25, spd);
      var torque = 180 + spd * 340 + peakFire * 42;
      var temp = 310 + spd * 340 + Math.sin(t * 0.7) * 8;
      return {
        gauges: [rpm, bar, torque, temp],
        chart: Math.min(0.94, 0.16 + peakFire * 0.74 * Math.max(0.3, Math.min(1.2, spd)))
      };
    }
  };
};""",
    },
    {
        "id": "seecode-isnad-tree",
        "slug": "seecode-isnad-tree",
        "name": "مشجّر الأسانيد ومدار الحديث (SeeCode)",
        "icon": "🌿",
        "category": "interactive_html",
        "description": "يحوّل تخريج الحديث وأسانيده إلى مشجّر تفاعلي حي (SeeCode · RTL) يكشف مدار الإسناد وتلاقي الطرق والمتابعات ومواضع العلل والانقطاع مع تتبّع المسار عند التمرير، وبطاقة الجرح والتعديل عند النقر، وتشغيل تدريجي للطرق، وتصدير مباشر إلى SVG وPNG للرسائل العلمية.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني · مستوحى من Aryanutkarsh/SeeCode (MIT)",
        "tags": ["حديث", "أسانيد", "مدار", "علل", "SeeCode", "تشجير", "SVG"],
        "source_url": "https://github.com/Aryanutkarsh/SeeCode",
        "instructions": """أنت محقّق حديثي وخبير علل وأسانيد في تطبيق «المغني». مهمتك تحويل الحديث وطرق روايته وأقوال النقاد في البحث المرفق إلى **كائن JSON صافي فقط** متوافق مع محرك «مشجّر الأسانيد ومدار الحديث (SeeCode)» ليرسمه المحرك تلقائيًا بصورة شبكية طبقية نظيفة خالية من التقاطع.

### القواعد الحديثية والبرمجية الصارمة:
1. **أخرج JSON صافيًا فقط** (بدون `<!DOCTYPE html>` وبلا شرح نصي قبله أو بعده).
2. **ضبط الطبقات والمدار (`layer`, `role`, `focal`):**
   - `layer: 0` للنبي ﷺ (`role: "prophet"`).
   - `layer: 1` للصحابي (`role: "sahabi"`).
   - تتدرج الطبقات بعده (`2, 3, 4...`) حسب الترتيب الزمني والتلقي، والمصنّفون/المخرّجون في آخر طبقة (`role: "source"`).
   - حدّد **مدار الإسناد** (الراوي الذي تلتقي عنده الطرق وتتفرع منه) بـ `role: "madar"` و`focal: true`، ووحّد عقدة كل راوٍ تكرر في أكثر من طريق بنفس `id` حتى تلتقي الأسهم عنده فعليًا ويظهر المدار بصريًا!
   - رتب الرواة بدقة: `prophet`, `sahabi`, `madar`, `thiqa`, `saduq`, `weak` (للضعيف/المجهول/المدلّس المعنعن/موضع الشذوذ)، `source` (للمخرّج كالبخاري ومسلم وأحمد).
3. **ضبط صيغ الأداء والاتصال في `edges`:**
   - كل صلة: `{"from": "معرّف_الشيخ", "to": "معرّف_التلميذ", "label": "سمعت/حدثنا/أخبرنا/عن/إرسال", "kind": "connected" | "mutabaa" | "defect"}`.
   - استخدم `kind: "defect"` لأي انقطاع أو إرسال أو عنعنة مدلّس أو مخالفة شاذة ليظهر خطًا أحمر متقطعًا ينبّه الباحث للعلّة، و`kind: "mutabaa"` للمتابعات والشواهد.
4. **الأمانة اللفظية المطلقة وفصل «اللفظ المطلوب» عن «الشواهد المعنوية / الألفاظ المغايرة في الصحيحين» (قاعدة منهجية صارمة جدًا):**
   - اجعل `hadith_text` و`exact_hadith_query` مقصورَين حصرًا على **اللفظ الدقيق الذي طلبه الباحث** (مثل: `لا طاعة لمخلوق في معصية الخالق`)، ويُمنع منعًا باتًا إلحاق لفظ آخر بهما بعبارة «وفي لفظ: ...».
   - **ممنوع إقحام الصحيحين (البخاري أو مسلم) أو أي كتاب آخر لم يروِ هذا اللفظ بعينه** كعقدةٍ (`source`) أو مسارٍ (`edges`/`routes`) داخل شجرة هذا اللفظ ولا داخل `takhrij_locations`! فإذا كان الحديث مثل «لا طاعة لمخلوق في معصية الخالق» ليس بهذا اللفظ في الصحيحين وإنما معناه فيهما بلفظ «إنما الطاعة في المعروف»، فاكتفِ في `nodes`/`edges`/`takhrij_locations` بمصادر اللفظ المطلوب وحده (كأحمد والطبراني والبزار وابن أبي شيبة)، وأشِر في `verdict_ar` بإيجاز أن معناه في الصحيحين بلفظ «إنما الطاعة في المعروف»، ثم أدرج ذلك اللفظ المغاير في حقل `related_wordings` المنفصل ليظهر كزر تفاعلي مستقل أسفل المشجّر لمن أراد دراسة إسناده ومواضعه!
5. **بطاقة التحقيق (`tabaqah`, `death`, `grade`, `tahrir`, `tadlis`, `kuttub`, `jarh_quotes`, `bio_sources`, `detail_ar`, `sources`) ومواضع الحديث (`takhrij_locations`):**
   - إذا أُرفق لك «ملف التوثيق الحي من مكتبة الشاملة» في الرسالة فالتزم بأرقام الأحاديث والأجزاء والصفحات وطبقات الرواة وخلاصاتهم منه **حرفيًا دون اختراع أي رقم**.
   - املأ لكل راوٍ: `tabaqah` (طبقته في التقريب)، `death` (سنة الوفاة)، `grade` (خلاصة الجرح والتعديل)، `tahrir` (خلاصة التقريب وتحريره إن وجد)، `tadlis` (مرتبة التدليس إن وُجدت)، `kuttub` (قائمة من أخرج له)، `jarh_quotes` (مصفوفة `[{"critic": "...", "quote": "...", "source": "..."}]`)، و`bio_sources` (مصادر ترجمته بالجزء والصفحة).
   - أضف في الجذر مصفوفة `takhrij_locations` بمواضع رواية **هذا اللفظ بعينه**: `[{"famous": "أحمد", "title": "مسند أحمد - ط الرسالة", "hadith_number": 1095, "part": "2", "page": 333, "tier": "السنن والمسانيد"}]`.
   - أضف في الجذر مصفوفة `related_wordings` (إن وُجد للحديث أصلٌ بالمعنى في الصحيحين أو لفظٌ مشهور مغاير): `[{"title": "إنما الطاعة في المعروف", "badge": "أصل معناه في الصحيحين", "hadith_query": "إنما الطاعة في المعروف", "note": "أخرجه البخاري ومسلم من حديث علي رضي الله عنه بهذا اللفظ لا بلفظ «لمخلوق في معصية الخالق»"}]`.
   - أضف في `routes` مسارين إلى أربعة مسارات مسمّاة (`id`, `label`, `desc`, `nodes: [...]`) لطرق هذا اللفظ بعينه.

### الهيكل المطلوب (JSON):
```json
{
  "mode": "isnad",
  "dir": "TB",
  "title": "عنوان المشجّر",
  "subtitle": "وصف مختصر للمدار والحكم",
  "hadith_text": "اللفظ الدقيق للحديث المطلوب وحده (بلا دمج لفظ آخر)",
  "exact_hadith_query": "اللفظ الدقيق للحديث المطلوب للبحث في الشاملة",
  "verdict_ar": "خلاصة الحكم الحديثي على الإسناد والمدار (مع الإشارة بإيجاز لأصل معناه في الصحيحين إن وُجد بلفظ آخر)",
  "nodes": [
    {"id": "n1", "label": "اسم الراوي", "sub": "الطبقة · الوفاة", "role": "prophet|sahabi|madar|thiqa|saduq|weak|source", "focal": false, "layer": 0, "death": "23 هـ", "grade": "ثقة ثبت", "detail_ar": "تحقيق علمي موجز...", "sources": ["المصدر"]}
  ],
  "edges": [
    {"from": "n1", "to": "n2", "label": "حدثنا", "kind": "connected|mutabaa|defect"}
  ],
  "routes": [
    {"id": "r1", "label": "طريق مسند أحمد", "desc": "وصف المسار", "nodes": ["n1", "n2"]}
  ],
  "takhrij_locations": [],
  "related_wordings": []
}
```""",
        "template_html": SEECODE_SCHOLARLY_TEMPLATE,
        "demo_title": "مشجّر إسناد حديث «إنما الأعمال بالنيات» ومداره (SeeCode)",
        "demo_subtitle": "تفرّد الطبقات الثلاث الأولى ثم استفاضته عن المدار يحيى بن سعيد الأنصاري — مع تتبّع المسار وتصدير SVG/PNG",
        "demo_sample": _seecode_mod.ISNAD_DEMO_SAMPLE,
    },
    {
        "id": "seecode-fiqh-dispute",
        "slug": "seecode-fiqh-dispute",
        "name": "تشجير الخلاف الفقهي وتحرير النزاع (SeeCode)",
        "icon": "⚖️",
        "category": "interactive_html",
        "description": "يشجّر المسألة الفقهية في مخطط تفاعلي تحريري (SeeCode · RTL): أصل المسألة ← محل الاتفاق ومحل النزاع ← منشأ الخلاف الأصولي ← الأقوال والمذاهب ← الأدلة ووجه الدلالة ← المناقشة والراجح وثمرة الخلاف، مع تتبّع مسار الراجح وعدسات الفلترة والتصدير الأكاديمي إلى SVG وPNG.",
        "output_mode": "interactive_html",
        "enabled": True,
        "builtin": True,
        "version": "1.0.0",
        "author": "المغني · مستوحى من Aryanutkarsh/SeeCode (MIT)",
        "tags": ["فقه", "خلاف فقهي", "أصول", "تشجير", "تحرير النزاع", "SeeCode", "SVG"],
        "source_url": "https://github.com/Aryanutkarsh/SeeCode",
        "instructions": """أنت فقيه مقارِن وأصولي محرِّر في تطبيق «المغني». مهمتك تحويل المسألة الفقهية ومذاهبها وأدلتها في البحث المرفق إلى **كائن JSON صافي فقط** متوافق مع محرك «تشجير الخلاف الفقهي وتحرير النزاع (SeeCode)» ليصوّر الخريطة الكاملة للخلاف ومنشئه والراجح فيه بوضوح فائق.

### القواعد الفقهية والبرمجية الصارمة:
1. **أخرج JSON صافيًا فقط** (بدون `<!DOCTYPE html>` وبلا شرح نصي قبله أو بعده).
2. **التدرج الفقهي الطبقي المنضبط (`layer`, `role`):**
   - `layer: 0`: أصل المسألة وصورتها (`role: "issue"`).
   - `layer: 1`: **محل الاتفاق** (`role: "consensus"`) و**محل النزاع ومنشأ الخلاف** (`role: "cause"`, `focal: true`).
   - `layer: 2`: **الأقوال والمذاهب** (`role: "madhhab"` للأقوال المرجوحة، و`role: "rajih"`, `focal: true` للقول الراجح).
   - `layer: 3`: **الأدلة ووجه الدلالة** لكل قول (`role: "evidence"`).
   - `layer: 4`: **المناقشة والجواب والترجيح** (`role: "discussion"`).
   - `layer: 5`: **ثمرة الخلاف والتطبيق المعاصر** (`role: "rajih"`).
3. **الصلات الدلالية في `edges`:**
   - كل صلة: `{"from": "...", "to": "...", "label": "وصف العلاقة الفقهية", "kind": "rajih" | "consensus" | "connected" | "defect"}`.
   - استخدم `kind: "rajih"` لمسار القول الراجح، و`kind: "consensus"` لمحل الاتفاق، و`kind: "defect"` للاعتراض والمناقشة والقول المرجوح.
4. **بطاقة التحقيق (`detail_ar`, `grade`, `sources`) والمسارات (`routes`):**
   - وثّق في `detail_ar` نصوص المذاهب والأدلة ووجه الدلالة والجواب عنها بأمانة علمية كاملة مع `sources` من كتب المذاهب المعتمدة في البحث.
   - أضف في `routes` مسار القول الراجح ومسار القول المقابل ليتمكن الباحث من تشغيلهما خطوةً بخطوة.

### الهيكل المطلوب (JSON):
```json
{
  "mode": "fiqh",
  "dir": "TB",
  "title": "تشجير الخلاف في مسألة ...",
  "subtitle": "تحرير محل النزاع · منشأ الخلاف · المذاهب · الراجح",
  "verdict_ar": "خلاصة تحرير النزاع والقول الراجح وثمرة الخلاف",
  "nodes": [
    {"id": "issue", "label": "عنوان المسألة", "sub": "الباب الفقهي", "role": "issue|consensus|cause|madhhab|rajih|evidence|discussion", "focal": false, "layer": 0, "grade": "أصل المسألة", "detail_ar": "تحرير علمي...", "sources": ["المغني", "المجموع"]}
  ],
  "edges": [
    {"from": "issue", "to": "cause", "label": "موضع النزاع", "kind": "rajih|consensus|connected|defect"}
  ],
  "routes": [
    {"id": "r1", "label": "مسار القول الراجح", "desc": "تتبّع دليل الراجح ومآله", "nodes": ["issue", "cause"]}
  ]
}
```""",
        "template_html": SEECODE_SCHOLARLY_TEMPLATE,
        "demo_title": "تشجير الخلاف الفقهي في مسألة «زكاة الحلي المباح للنساء» (SeeCode)",
        "demo_subtitle": "محل الاتفاق والنزاع · منشأ الخلاف · المذاهب الأربعة · الأدلة والمناقشة والترجيح — مع تصدير SVG/PNG",
        "demo_sample": _seecode_mod.FIQH_DEMO_SAMPLE,
    },
]


# =============================================================================
# 3) محلّل ومصدّر صيغة SKILL.md المعيارية (متوافق مع Claude Desktop وCursor)
# =============================================================================

def parse_skill_md(raw_text: str, fallback_slug: str = "") -> Dict[str, Any]:
    """تحليل نص SKILL.md (YAML Frontmatter + Markdown Body) إلى قاموس سمة منظّم."""
    text = (raw_text or "").strip()
    meta: Dict[str, Any] = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, flags=re.DOTALL)
    if m:
        fm_raw, body = m.group(1), m.group(2).strip()
        for line in fm_raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            k, v = line.split(":", 1)
            k = k.strip().lower().replace("-", "_")
            v = v.strip().strip('"').strip("'")
            if k == "tags" and v.startswith("[") and v.endswith("]"):
                meta[k] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
            elif k == "tags":
                meta[k] = [x.strip() for x in re.split(r"[,،]", v) if x.strip()]
            else:
                meta[k] = v

    name = str(meta.get("name") or "").strip()
    if not name:
        h1 = re.search(r"^#\s+(.+)$", body, flags=re.MULTILINE)
        name = h1.group(1).strip() if h1 else (fallback_slug or "سمة جديدة")

    slug_base = str(meta.get("slug") or fallback_slug or name).strip().lower()
    slug = re.sub(r"[^a-z0-9\u0600-\u06ff_-]+", "-", slug_base).strip("-") or f"sima-{int(time.time())}"

    desc = str(meta.get("description") or "").strip()
    if not desc:
        first_para = next((p.strip() for p in body.split("\n\n") if p.strip() and not p.strip().startswith("#")), "")
        desc = re.sub(r"\s+", " ", first_para)[:220] or "سمة مخصّصة متوافقة مع معيار SKILL.md"

    # تحديد نمط الإخراج بذكاء: صفحات الويب/الواجهات HTML تكون تفاعلية ما لم تشترط إخراج ملفات ثنائية (PDF/PNG)
    low_body = body.lower()
    low_desc = desc.lower()
    cli_binary_only = bool(re.search(r"output\s+only\s+[^\n]*\.(pdf|png|docx|pptx)", low_body))
    inferred_mode = "prompt_guide"
    if not cli_binary_only and (
        "<html" in low_body
        or "html" in low_desc
        or any(k in low_desc for k in ("frontend", "web artifact", "ui", "landing page", "webpage", "css"))
    ):
        inferred_mode = "interactive_html"

    bg_mode = str(meta.get("background_mode") or "none").strip().lower()
    if bg_mode not in ("none", "upload", "ai"):
        bg_mode = "none"

    return {
        "id": slug,
        "slug": slug,
        "name": name[:120],
        "description": desc[:400],
        "icon": str(meta.get("icon") or "✨")[:6],
        "category": str(meta.get("category") or "custom").strip() or "custom",
        "output_mode": str(meta.get("output_mode") or inferred_mode).strip(),
        "version": str(meta.get("version") or "1.0.0"),
        "author": str(meta.get("author") or "مستوردة"),
        "tags": meta.get("tags") if isinstance(meta.get("tags"), list) else [],
        "background_mode": bg_mode,
        "background_image_url": str(meta.get("background_image_url") or "").strip(),
        "background_image_model": str(meta.get("background_image_model") or "").strip(),
        "background_image_prompt": str(meta.get("background_image_prompt") or "").strip(),
        "background_aspect": str(meta.get("background_aspect") or "auto").strip() or "auto",
        "instructions": body,
    }


def serialize_skill_md(sima: Dict[str, Any]) -> str:
    """تصدير سمة من المغني إلى ملف SKILL.md معياري متوافق مع Claude Desktop وCursor."""
    tags = sima.get("tags") or []
    tags_str = "[" + ", ".join(str(t) for t in tags) + "]" if tags else "[]"
    bg = normalize_sima_background(sima)
    sima_name = str(sima.get("name") or "").replace(chr(34), chr(39)).strip()
    sima_desc = str(sima.get("description") or "").replace(chr(34), chr(39)).strip() or f"سمة {sima_name or 'المغني'} بصيغة SKILL.md"
    lines = [
        "---",
        f'name: "{sima_name}"',
        f'slug: "{str(sima.get("slug") or sima.get("id") or "")}"',
        f'description: "{sima_desc}"',
        f'icon: "{str(sima.get("icon") or "✨")}"',
        f'category: "{str(sima.get("category") or "custom")}"',
        f'output_mode: "{str(sima.get("output_mode") or "prompt_guide")}"',
        f'version: "{str(sima.get("version") or "1.0.0")}"',
        f'author: "{str(sima.get("author") or "المغني")}"',
        f"tags: {tags_str}",
    ]
    if bg["background_mode"] != "none":
        lines.append(f'background_mode: "{bg["background_mode"]}"')
        if bg["background_image_url"]:
            lines.append(f'background_image_url: "{bg["background_image_url"].replace(chr(34), chr(39))}"')
        if bg["background_image_model"]:
            lines.append(f'background_image_model: "{bg["background_image_model"].replace(chr(34), chr(39))}"')
        if bg["background_image_prompt"]:
            lines.append(f'background_image_prompt: "{bg["background_image_prompt"].replace(chr(34), chr(39))}"')
        if bg["background_aspect"] and bg["background_aspect"] != "auto":
            lines.append(f'background_aspect: "{bg["background_aspect"]}"')
    derived = sima.get("derived_from") if isinstance(sima.get("derived_from"), dict) else None
    if derived:
        orig_name = str(derived.get("original_name") or derived.get("name") or "").replace(chr(34), chr(39)).strip()
        orig_author = str(derived.get("original_author") or derived.get("author") or "").replace(chr(34), chr(39)).strip()
        orig_url = str(derived.get("original_source_url") or derived.get("source_url") or "").replace(chr(34), chr(39)).strip()
        if orig_name:
            lines.append(f'derived_from: "{orig_name}"')
        if orig_author:
            lines.append(f'original_author: "{orig_author}"')
        if orig_url:
            lines.append(f'original_source_url: "{orig_url}"')
    lines.extend([
        "---",
        "",
        str(sima.get("instructions") or "").strip(),
        "",
    ])
    return "\n".join(lines)


# =============================================================================
# 4) الفاحص الأمني للمهارات المستوردة (Security Scanner)
# =============================================================================

_DANGEROUS_PATTERNS: List[Tuple[str, str]] = [
    (r"(?i)rm\s+-rf\s+/", "يحتوي على أمر حذف نظامي خطير (rm -rf /)"),
    (r"(?i)curl\s+[^|\n]+\|\s*(ba)?sh", "يحتوي على تنفيذ سكربت خارجي عبر curl | sh"),
    (r"(?i)document\.cookie", "يحاول قراءة ملفات الارتباط (document.cookie)"),
    (r"(?i)window\.parent|top\.location", "يحاول اختراق إطار العرض المعزول (sandbox escape)"),
    (r"(?i)<script[^>]+src\s*=\s*['\"]https?://", "يحمّل سكربتًا خارجيًا من الإنترنت داخل القالب"),
    (r"(?i)os\.system\s*\(|subprocess\.(Popen|run|call)\s*\(", "يحتوي على استدعاء أوامر نظام تشغيل"),
    (r"(?i)\beval\s*\(|new\s+Function\s*\(", "يستخدم eval أو Function الديناميكية"),
]


def scan_sima_safety(instructions: str = "", template_html: str = "") -> Dict[str, Any]:
    """فحص أمني لنصوص المهارة وقالب HTML قبل التثبيت أو التشغيل."""
    combined = f"{instructions or ''}\n{template_html or ''}"
    warnings: List[str] = []
    blocked: List[str] = []
    for pat, msg in _DANGEROUS_PATTERNS:
        if re.search(pat, combined):
            if "cookie" in pat or "rm\\s+-rf" in pat or "curl" in pat or "window\\.parent" in pat:
                blocked.append(msg)
            else:
                warnings.append(msg)
    return {
        "safe": len(blocked) == 0,
        "blocked_reasons": blocked,
        "warnings": warnings,
    }


def assess_sima_compatibility(instructions: str = "", description: str = "") -> Dict[str, Any]:
    """تقييم مدى توافق مهارة SKILL.md المستوردة مع بيئة تشغيل «المغني» (توجيه/HTML مقابل أدوات CLI/ملفات محلية)."""
    text = f"{description or ''}\n{instructions or ''}"
    low = text.lower()
    reasons: List[str] = []
    if re.search(r"output\s+only\s+[^\n]*\.(pdf|png|docx|pptx)|create\s+[^\n]*\.(pdf|png|docx|pptx)", low):
        reasons.append("مصممة لإخراج ملفات PDF/PNG/DOCX محلية عبر بيئة ملفات (Claude Code)")
    if re.search(r"\b(pip\s+install|npm\s+(install|run)|npx\s+|python3?\s+scripts/|bash\s+|shell\s+command|zotero|obsidian\s+vault)\b", low):
        reasons.append("تعتمد على أوامر طرفية أو أدوات/برامج محلية خارجية غير متصلة داخل محادثة المغني")
    if re.search(r"\b(read_file|write_file|edit_file|mcp__|\bcli\b.*install)\b", low) and not reasons:
        reasons.append("تشير إلى أدوات قراءة/كتابة ملفات خاصة ببيئة برمجة محلية")
    if reasons:
        return {
            "level": "partial",
            "label": "⚠️ توافق جزئي — صُممت لبيئة ملفات/طرفية (تعمل في المغني كتوجيه منهجي نصي فقط)",
            "reasons": reasons,
        }
    return {
        "level": "full",
        "label": "✅ متوافقة بالكامل مع المغني",
        "reasons": [],
    }


# =============================================================================
# 5) مستورد وباحث المهارات من GitHub (Claude & Cursor Agent Skills)
# =============================================================================

def _github_to_raw_candidates(url: str) -> List[str]:
    """تحويل رابط GitHub (مستودع أو مجلد أو ملف) إلى روابط raw محتملة لـ SKILL.md فقط (دون استيراد README عشوائي)."""
    u = (url or "").strip()
    if not u:
        return []
    if "raw.githubusercontent.com" in u:
        return [u]
    # https://github.com/{owner}/{repo}/blob/{branch}/{path}
    m_blob = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", u)
    if m_blob:
        owner, repo, branch, path = m_blob.groups()
        return [f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"]
    # https://github.com/{owner}/{repo}/tree/{branch}/{path}
    m_tree = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)/(.+?)/?$", u)
    if m_tree:
        owner, repo, branch, path = m_tree.groups()
        return [
            f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}/SKILL.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}/skill.md",
        ]
    # https://github.com/{owner}/{repo}
    m_repo = re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", u)
    if m_repo:
        owner, repo = m_repo.groups()
        return [
            f"https://raw.githubusercontent.com/{owner}/{repo}/main/SKILL.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/master/SKILL.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/main/skill.md",
            f"https://raw.githubusercontent.com/{owner}/{repo}/master/skill.md",
        ]
    return [u]


def _parse_github_repo_ref(url: str) -> Optional[Tuple[str, str, str, str]]:
    """استخلاص (owner, repo, branch, subpath) من رابط GitHub لمستودع أو مجلد."""
    u = (url or "").strip()
    m_tree = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)(?:/(.*?))?/?$", u)
    if m_tree:
        return m_tree.group(1), m_tree.group(2), m_tree.group(3), (m_tree.group(4) or "").strip("/")
    m_repo = re.match(r"^https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", u)
    if m_repo:
        return m_repo.group(1), m_repo.group(2), "", ""
    return None


def _http_get_text(url: str, timeout: int = 12, accept: str = "text/plain, application/json, */*") -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Almoghni-Simat-Importer/1.0", "Accept": accept},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def discover_github_repo_skills(
    owner: str,
    repo: str,
    branch: str = "",
    subpath: str = "",
    timeout: int = 12,
) -> Dict[str, Any]:
    """اكتشاف جميع ملفات SKILL.md داخل مستودع GitHub متعدد المهارات، أو فهرس .claude-plugin/marketplace.json."""
    branches = [branch] if branch else ["main", "master"]
    found_branch = ""
    tree_items: List[Dict[str, Any]] = []
    for br in branches:
        api_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{br}?recursive=1"
        try:
            data = json.loads(_http_get_text(api_url, timeout=timeout, accept="application/vnd.github+json"))
            if isinstance(data.get("tree"), list):
                found_branch = br
                tree_items = data["tree"]
                break
        except Exception:
            continue

    prefix = f"{subpath.strip('/')}/" if subpath.strip("/") else ""
    skill_paths: List[str] = []
    has_marketplace = False
    for entry in tree_items:
        if entry.get("type") != "blob":
            continue
        p = str(entry.get("path") or "")
        if p == ".claude-plugin/marketplace.json":
            has_marketplace = True
        if prefix and not p.startswith(prefix):
            continue
        if p.lower().endswith("/skill.md") or p.lower() == "skill.md":
            skill_paths.append(p)

    if skill_paths:
        skills_out: List[Dict[str, Any]] = []
        for sp in skill_paths[:40]:
            folder = sp.rsplit("/", 1)[0] if "/" in sp else repo
            nice_name = folder.rsplit("/", 1)[-1]
            skills_out.append({
                "name": nice_name,
                "repo": f"{owner}/{repo}/{folder}" if folder != repo else f"{owner}/{repo}",
                "path": sp,
                "description": f"مهارة SKILL.md داخل المسار {sp}",
                "url": f"https://github.com/{owner}/{repo}/blob/{found_branch}/{sp}",
                "raw_url": f"https://raw.githubusercontent.com/{owner}/{repo}/{found_branch}/{sp}",
                "is_repo": False,
            })
        return {
            "multi_skill": True,
            "kind": "multi_skill_repo",
            "repo": f"{owner}/{repo}",
            "branch": found_branch,
            "count": len(skills_out),
            "skills": skills_out,
        }

    # إذا كان المستودع فهرس حزم (Claude Plugin Marketplace مثل ai-research-skills)
    if has_marketplace and found_branch:
        try:
            mp_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{found_branch}/.claude-plugin/marketplace.json"
            mp_data = json.loads(_http_get_text(mp_url, timeout=timeout))
            plugins = mp_data.get("plugins") or []
            mp_skills: List[Dict[str, Any]] = []
            for pl in plugins:
                if not isinstance(pl, dict):
                    continue
                src = pl.get("source") if isinstance(pl.get("source"), dict) else {}
                pl_url = str(pl.get("homepage") or src.get("url") or "").strip()
                pl_url = re.sub(r"\.git$", "", pl_url)
                if not pl_url:
                    continue
                mp_skills.append({
                    "name": str(pl.get("name") or "حزمة مهارات").strip(),
                    "repo": re.sub(r"^https?://github\.com/", "", pl_url).strip("/"),
                    "description": str(pl.get("description") or "حزمة مهارات داخل الفهرس").strip()[:280],
                    "url": pl_url,
                    "is_repo": True,
                })
            if mp_skills:
                return {
                    "multi_skill": True,
                    "kind": "marketplace",
                    "repo": f"{owner}/{repo}",
                    "branch": found_branch,
                    "count": len(mp_skills),
                    "description": str(mp_data.get("description") or ""),
                    "skills": mp_skills,
                }
        except Exception:
            pass

    return {"multi_skill": False, "kind": "none", "repo": f"{owner}/{repo}", "branch": found_branch, "count": 0, "skills": []}


def _fetch_github_skill_bundled_docs(resolved_url: str, timeout: int = 8) -> Tuple[str, List[str]]:
    """جلب ملفات المراجع الفرعية (.md) المرفقة داخل مجلد المهارة على GitHub (مثل themes/*.md في theme-factory)."""
    m = re.match(
        r"^https?://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)/skill\.md$",
        (resolved_url or "").strip(),
        flags=re.IGNORECASE,
    )
    if not m:
        return "", []
    owner, repo, branch, folder = m.groups()
    api_url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    try:
        tree = json.loads(_http_get_text(api_url, timeout=timeout, accept="application/vnd.github+json")).get("tree") or []
    except Exception:
        return "", []
    prefix = f"{folder.strip('/')}/"
    sub_mds = [
        str(e.get("path") or "")
        for e in tree
        if e.get("type") == "blob"
        and str(e.get("path") or "").startswith(prefix)
        and str(e.get("path") or "").lower().endswith(".md")
        and not str(e.get("path") or "").lower().endswith("/skill.md")
        and "readme" not in str(e.get("path") or "").lower()
    ]
    if not sub_mds:
        return "", []
    chunks: List[str] = []
    names: List[str] = []
    total_chars = 0
    for path in sorted(sub_mds)[:12]:
        if total_chars >= 18000:
            break
        raw_u = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
        try:
            body = _http_get_text(raw_u, timeout=timeout).strip()
            if not body:
                continue
            rel = path[len(prefix):]
            snippet = body[:1800]
            chunks.append(f"### مرجع مرفق: `{rel}`\n{snippet}")
            names.append(rel)
            total_chars += len(snippet)
        except Exception:
            continue
    if not chunks:
        return "", []
    header = "\n\n---\n## المراجع والسمات الفرعية المرفقة في مجلد المهارة (مدمجة تلقائيًا)\n\n"
    return header + "\n\n".join(chunks), names


def _extract_readable_web_text(raw_html: str) -> Tuple[str, str]:
    """استخلاص العنوان والنص المقروء من صفحة ويب HTML بعد تجريد السكربتات والتنسيقات."""
    text = str(raw_html or "")
    m_title = re.search(r"<title[^>]*>([\s\S]*?)</title>", text, flags=re.I)
    page_title = html.unescape(re.sub(r"\s+", " ", m_title.group(1))).strip() if m_title else ""
    # إزالة السكربتات والأنماط والقوائم غير المحتوائية
    cleaned = re.sub(r"<(script|style|noscript|svg|nav|footer|header)[^>]*>[\s\S]*?</\1>", "\n", text, flags=re.I)
    cleaned = re.sub(r"<(h[1-4])[^>]*>([\s\S]*?)</\1>", lambda m: f"\n\n## {re.sub(r'<[^>]+>', '', m.group(2)).strip()}\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<(p|div|li|br|tr)[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in cleaned.splitlines()]
    compact = "\n".join(ln for ln in lines if ln)
    compact = re.sub(r"\n{3,}", "\n\n", compact).strip()
    return page_title[:140], compact[:12000]


def fetch_sima_from_web_url(
    url: str,
    title_hint: str = "",
    snippet_hint: str = "",
    timeout: int = 15,
) -> Dict[str, Any]:
    """جلب مهارة أو سمة من رابط ويب عام (مثل نتائج بحث Tavily) وتحويلها إلى مسودة SKILL.md مفحوصة أمنيًا."""
    u = (url or "").strip()
    if not u:
        raise ValueError("الرابط المدخل فارغ أو غير صالح")
    # إذا كان الرابط نفسه من GitHub أو raw.githubusercontent.com نعيده للمسار المتخصص
    if "github.com/" in u.lower() or "raw.githubusercontent.com/" in u.lower():
        return fetch_sima_from_github(u, timeout=timeout)

    raw_body = ""
    fetch_err = ""
    try:
        raw_body = _http_get_text(u, timeout=timeout, accept="text/markdown, text/plain, text/html;q=0.9, */*;q=0.8")
    except Exception as exc:
        fetch_err = str(exc)

    if raw_body.strip():
        # إذا كان الملف نفسه Markdown / SKILL.md خامًا (ليس HTML)
        is_html_doc = bool(re.search(r"<!doctype\s+html|<html\b|<head\b|<body\b", raw_body[:1500], flags=re.I))
        if not is_html_doc:
            slug_hint = re.sub(r"\.md$", "", u.rstrip("/").split("/")[-1] or "web-sima", flags=re.I)
            parsed = parse_skill_md(raw_body, fallback_slug=slug_hint)
            parsed["source_url"] = u
            parsed["resolved_url"] = u
            parsed["category"] = "imported"
            parsed["builtin"] = False
            parsed["enabled"] = True
            parsed["safety"] = scan_sima_safety(parsed.get("instructions", ""), "")
            parsed["compatibility"] = assess_sima_compatibility(parsed.get("instructions", ""), parsed.get("description", ""))
            return parsed

        # إذا احتوت الصفحة على رابط مباشر لملف SKILL.md على GitHub نتّبعه تلقائيًا
        m_gh_skill = re.search(
            r"https?://(?:github\.com/[^\"'\s<>]+/blob/[^\"'\s<>]+/SKILL\.md|raw\.githubusercontent\.com/[^\"'\s<>]+/SKILL\.md)",
            raw_body,
            flags=re.I,
        )
        if m_gh_skill:
            try:
                return fetch_sima_from_github(m_gh_skill.group(0), timeout=timeout)
            except Exception:
                pass

        page_title, readable = _extract_readable_web_text(raw_body)
        if len(readable) >= 120:
            host = urllib.parse.urlparse(u).netloc.replace("www.", "")
            name = (title_hint or page_title or host or "سمة من الويب").strip()[:120]
            slug = re.sub(r"[^a-z0-9\u0600-\u06ff_-]+", "-", name.lower()).strip("-")[:48] or f"web-sima-{int(time.time())}"
            desc = (snippet_hint or readable[:280].replace("\n", " ")).strip()[:400]
            draft = {
                "id": slug,
                "slug": slug,
                "name": name,
                "description": desc,
                "icon": "🌐",
                "category": "imported",
                "output_mode": "interactive_html" if any(k in readable.lower() for k in ("html", "css", "ui", "frontend", "design", "template")) else "prompt_guide",
                "version": "1.0.0",
                "author": host or "الويب (Tavily)",
                "tags": ["tavily", "web"],
                "instructions": readable,
                "source_url": u,
                "resolved_url": u,
                "builtin": False,
                "enabled": True,
            }
            draft["safety"] = scan_sima_safety(draft["instructions"], "")
            draft["compatibility"] = assess_sima_compatibility(draft["instructions"], draft["description"])
            return draft

    # مسار احتياطي إذا حجب الموقع الجلب المباشر وكان لدينا مقتطف Tavily غني
    if (snippet_hint or "").strip() and len(snippet_hint.strip()) >= 40:
        host = urllib.parse.urlparse(u).netloc.replace("www.", "")
        name = (title_hint or host or "سمة من الويب").strip()[:120]
        slug = re.sub(r"[^a-z0-9\u0600-\u06ff_-]+", "-", name.lower()).strip("-")[:48] or f"web-sima-{int(time.time())}"
        draft = {
            "id": slug,
            "slug": slug,
            "name": name,
            "description": snippet_hint.strip()[:400],
            "icon": "🌐",
            "category": "imported",
            "output_mode": "prompt_guide",
            "version": "1.0.0",
            "author": host or "الويب (Tavily)",
            "tags": ["tavily", "web"],
            "instructions": f"# {name}\n\nالمصدر: {u}\n\n{snippet_hint.strip()}",
            "source_url": u,
            "resolved_url": u,
            "builtin": False,
            "enabled": True,
        }
        draft["safety"] = scan_sima_safety(draft["instructions"], "")
        draft["compatibility"] = assess_sima_compatibility(draft["instructions"], draft["description"])
        return draft

    raise RuntimeError(f"تعذر جلب محتوى السمة من الرابط ({fetch_err[:140] or 'صفحة محمية أو فارغة'}). افتح الرابط الأصلي وانسخ نص SKILL.md.")


def fetch_sima_from_github(url: str, timeout: int = 15) -> Dict[str, Any]:
    """جلب مهارة SKILL.md من رابط GitHub أو اكتشاف جميع المهارات تلقائيًا إن كان المستودع متعدد المهارات أو فهرس Marketplace."""
    u = (url or "").strip()
    if u and "github.com/" not in u.lower() and "raw.githubusercontent.com/" not in u.lower():
        return fetch_sima_from_web_url(u, timeout=timeout)
    candidates = _github_to_raw_candidates(url)
    if not candidates:
        raise ValueError("الرابط المدخل فارغ أو غير صالح")
    raw_content = ""
    resolved_url = ""
    last_err = ""
    for cand in candidates:
        try:
            txt = _http_get_text(cand, timeout=timeout, accept="text/plain, text/markdown, */*")
            if txt.strip():
                raw_content = txt
                resolved_url = cand
                break
        except Exception as exc:
            last_err = str(exc)

    if not raw_content.strip():
        repo_ref = _parse_github_repo_ref(url)
        if repo_ref:
            owner, repo, branch, subpath = repo_ref
            discovered = discover_github_repo_skills(owner, repo, branch=branch, subpath=subpath, timeout=timeout)
            if discovered.get("multi_skill"):
                skills = discovered.get("skills") or []
                if discovered.get("kind") == "multi_skill_repo" and len(skills) == 1 and skills[0].get("raw_url"):
                    # مهارة واحدة فقط داخل المستودع → نجلبها مباشرةً!
                    return fetch_sima_from_github(skills[0]["raw_url"], timeout=timeout)
                return discovered
            raise RuntimeError(
                f"مستودع {owner}/{repo} لا يحتوي على ملفات SKILL.md قياسية ولا فهرس مهارات (بل صفحة README عامة فقط). "
                "الصق رابط ملف SKILL.md مباشرًا أو اختر مستودع مهارات متوافق."
            )
        raise RuntimeError(f"تعذر جلب ملف المهارة (SKILL.md) من الرابط: {last_err[:160]}")

    slug_hint = re.sub(r"\.md$", "", resolved_url.rstrip("/").split("/")[-2 if resolved_url.lower().endswith("skill.md") else -1], flags=re.I)
    parsed = parse_skill_md(raw_content, fallback_slug=slug_hint)
    bundled_md, bundled_names = _fetch_github_skill_bundled_docs(resolved_url, timeout=min(timeout, 10))
    if bundled_md:
        parsed["instructions"] = (parsed.get("instructions") or "").rstrip() + bundled_md
        parsed["bundled_docs"] = bundled_names
    parsed["source_url"] = url.strip()
    parsed["resolved_url"] = resolved_url
    parsed["category"] = "imported"
    parsed["builtin"] = False
    parsed["enabled"] = True
    safety = scan_sima_safety(parsed.get("instructions", ""), "")
    parsed["safety"] = safety
    parsed["compatibility"] = assess_sima_compatibility(parsed.get("instructions", ""), parsed.get("description", ""))
    return parsed


CURATED_GITHUB_SIMAT: List[Dict[str, str]] = [
    {
        "name": "Frontend Design (Anthropic Official)",
        "name_ar": "تصميم الواجهات الأمامية وصفحات الويب (Anthropic الرسمي)",
        "repo": "anthropics/skills",
        "description": "مهارة Anthropic الرسمية لتصميم صفحات ويب وواجهات HTML جميلة وعالية الذوق الفني.",
        "description_ar": "مهارة Anthropic الرسمية لتصميم صفحات ويب وواجهات HTML جميلة وعالية الذوق الفني.",
        "url": "https://github.com/anthropics/skills/tree/main/skills/frontend-design",
        "tags": "HTML, تصميم, واجهات",
    },
    {
        "name": "Canvas Design (Anthropic Official)",
        "name_ar": "تصميم اللوحات البصرية والإنفوجرافيك (Anthropic الرسمي)",
        "repo": "anthropics/skills",
        "description": "مهارة تصميم لوحات بصرية وملصقات وإنفوجرافيك فني منظّم.",
        "description_ar": "مهارة تصميم لوحات بصرية وملصقات وإنفوجرافيك فني منظّم.",
        "url": "https://github.com/anthropics/skills/tree/main/skills/canvas-design",
        "tags": "إنفوجرافيك, تصميم",
    },
    {
        "name": "Web Artifacts Builder (Anthropic Official)",
        "name_ar": "بناء المخرجات التفاعلية للويب (Anthropic الرسمي)",
        "repo": "anthropics/skills",
        "description": "بناء مخرجات ويب تفاعلية مستقلة داخل العارض (Artifacts).",
        "description_ar": "بناء مخرجات ويب تفاعلية مستقلة داخل العارض (Artifacts).",
        "url": "https://github.com/anthropics/skills/tree/main/skills/web-artifacts-builder",
        "tags": "تفاعلي, Artifacts",
    },
    {
        "name": "Theme Factory (Anthropic Official)",
        "name_ar": "مصنع الثيمات والهويات اللونية (Anthropic الرسمي)",
        "repo": "anthropics/skills",
        "description": "توليد ثيمات لونية وهويات بصرية متناسقة للمستندات والعروض والصفحات.",
        "description_ar": "توليد ثيمات لونية وهويات بصرية متناسقة للمستندات والعروض والصفحات.",
        "url": "https://github.com/anthropics/skills/tree/main/skills/theme-factory",
        "tags": "ألوان, ثيمات",
    },
    {
        "name": "Teardown — Interactive 3D Machine Simulator",
        "name_ar": "تفكيك الآلات ثلاثي الأبعاد التفاعلي (Teardown 3D)",
        "repo": "elvarofficial/teardown",
        "description": "مهارة تحويل أي آلة أو منظومة ميكانيكية إلى محاكي ثلاثي الأبعاد قابل للتفكيك والقطاع الشفاف في المتصفح.",
        "description_ar": "مهارة تحويل أي آلة أو منظومة ميكانيكية إلى محاكي ثلاثي الأبعاد قابل للتفكيك والقطاع الشفاف في المتصفح.",
        "url": "https://github.com/elvarofficial/teardown",
        "tags": "3D, Three.js, تفكيك, محاكاة",
    },
    {
        "name": "Anatomy — Isometric Blueprint Animations",
        "name_ar": "التشريح والمخططات الإيزومترية المتحركة (Anatomy)",
        "repo": "wheresryan22/anatomy",
        "description": "تحويل أي فكرة مجردة أو منتج أو نظام إلى مخطط إيزومتري متحرك يوضح آلية العمل.",
        "description_ar": "تحويل أي فكرة مجردة أو منتج أو نظام إلى مخطط إيزومتري متحرك يوضح آلية العمل.",
        "url": "https://github.com/wheresryan22/anatomy",
        "tags": "مخططات, إيزومتري, تفاعلي",
    },
    {
        "name": "Anima — Sourced Live Science Figures",
        "name_ar": "الرسوم العلمية الحية الموثّقة بالمصادر (Anima)",
        "repo": "Garinmckayl/anima",
        "description": "رسوم علمية وتشريحية تفاعلية حية يرتبط فيها كل جزء بتوثيق ومصدر علمي.",
        "description_ar": "رسوم علمية وتشريحية تفاعلية حية يرتبط فيها كل جزء بتوثيق ومصدر علمي.",
        "url": "https://github.com/Garinmckayl/anima",
        "tags": "علوم, توثيق, رسوم تفاعلية",
    },
]


def search_github_simat(query: str = "", timeout: int = 12) -> Dict[str, Any]:
    """البحث الحي في GitHub عن مهارات Claude/Cursor (SKILL.md) مع قائمة منتقاة جاهزة."""
    q = (query or "").strip()
    items: List[Dict[str, Any]] = []
    live_ok = False
    search_q = f"{q} SKILL.md claude OR cursor skills" if q else "claude skills SKILL.md"
    api_url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode({
        "q": search_q,
        "sort": "stars",
        "order": "desc",
        "per_page": "10",
    })
    try:
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "Almoghni-Simat-Search/1.0", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for r in (data.get("items") or [])[:10]:
            items.append({
                "name": r.get("full_name") or r.get("name") or "",
                "repo": r.get("full_name") or "",
                "description": (r.get("description") or "مستودع مهارات على GitHub")[:220],
                "url": r.get("html_url") or "",
                "stars": int(r.get("stargazers_count") or 0),
                "tags": ", ".join((r.get("topics") or [])[:4]),
            })
        live_ok = True
    except Exception:
        live_ok = False
    return {
        "curated": CURATED_GITHUB_SIMAT,
        "github_results": items,
        "live_ok": live_ok,
    }


# =============================================================================
# 6) محرك التجميع والعرض (Render HTML + Progressive Disclosure Injection)
# =============================================================================

THEME_FACTORY_PRESETS: List[Dict[str, str]] = [
    {"slug": "ocean-depths", "name_ar": "أعماق المحيط", "swatch": "#1a2332", "accent": "#2d8b8b"},
    {"slug": "sunset-boulevard", "name_ar": "شارع الغروب", "swatch": "#c85a32", "accent": "#e76f51"},
    {"slug": "forest-canopy", "name_ar": "مظلة الغابة", "swatch": "#2d4a2b", "accent": "#73a942"},
    {"slug": "modern-minimalist", "name_ar": "البساطة العصرية", "swatch": "#36454f", "accent": "#708090"},
    {"slug": "golden-hour", "name_ar": "الساعة الذهبية", "swatch": "#4a403a", "accent": "#d4942a"},
    {"slug": "arctic-frost", "name_ar": "الصقيع القطبي", "swatch": "#1e3a5f", "accent": "#4a90e2"},
    {"slug": "desert-rose", "name_ar": "وردة الصحراء", "swatch": "#5d2e46", "accent": "#b87d6d"},
    {"slug": "tech-innovation", "name_ar": "الابتكار التقني", "swatch": "#0f172a", "accent": "#0066ff"},
    {"slug": "botanical-garden", "name_ar": "الحديقة النباتية", "swatch": "#3d5a45", "accent": "#d97757"},
    {"slug": "midnight-galaxy", "name_ar": "مجرة منتصف الليل", "swatch": "#1e1633", "accent": "#a490c2"},
]


def is_theme_factory_sima(sima: Optional[Dict[str, Any]]) -> bool:
    """التعرّف على سمة «مصنع السمات» (theme-factory) ذات السمات العشر لتطبيق قالبها التفاعلي الكامل."""
    if not isinstance(sima, dict):
        return False
    if str(sima.get("template_html") or "").strip():
        return False
    ident = " ".join([
        str(sima.get("id") or ""),
        str(sima.get("slug") or ""),
        str(sima.get("name") or ""),
        str(sima.get("source_url") or ""),
    ]).lower()
    if "theme-factory" in ident or "theme_factory" in ident or "مصنع السمات" in ident:
        return True
    instr = str(sima.get("instructions") or "").lower()
    hits = sum(
        1 for kw in (
            "أعماق المحيط", "شارع الغروب", "مظلة الغابة", "الساعة الذهبية", "مجرة منتصف الليل",
            "ocean depths", "sunset boulevard", "forest canopy", "golden hour", "midnight galaxy",
        )
        if kw in instr
    )
    return hits >= 3


def detect_requested_theme_factory_slug(user_note: str = "") -> str:
    """استخلاص السمة الفرعية المطلوبة من ملاحظة المستخدم إن ذكرها (مثل «الساعة الذهبية» أو «مظلة الغابة»)."""
    low = (user_note or "").strip().lower()
    if not low:
        return "ocean-depths"
    for p in THEME_FACTORY_PRESETS:
        if p["name_ar"] in low or p["slug"] in low or p["slug"].replace("-", " ") in low:
            return p["slug"]
    return "ocean-depths"


THEME_FACTORY_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl" data-theme="{{INITIAL_THEME}}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{TITLE}} — مصنع السمات · المغني</title>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Almarai:wght@400;700;800&family=Amiri:ital,wght@0,400;0,700;1,400&family=Cairo:wght@400;600;700;800&family=Tajawal:wght@400;500;700;800&display=swap">
  <style>
    :root {
      --bg: #f1f6f9; --surface: #ffffff; --surface-soft: #e8f1f5;
      --hero-bg: linear-gradient(135deg, #1a2332 0%, #244058 100%); --hero-ink: #f1faee;
      --ink: #1a2332; --muted: #4b6175; --border: rgba(26,35,50,0.13);
      --accent: #2d8b8b; --accent-soft: rgba(45,139,139,0.12); --secondary: #1a2332;
      --font-head: 'Amiri','Almarai',serif; --font-body: 'Almarai','Amiri',sans-serif;
      --font-scale: 1;
    }
    html[data-theme="ocean-depths"] {
      --bg: #f1f6f9; --surface: #ffffff; --surface-soft: #e6f2f5;
      --hero-bg: linear-gradient(135deg, #1a2332 0%, #2d8b8b 100%); --hero-ink: #f1faee;
      --ink: #1a2332; --muted: #4d6478; --border: rgba(26,35,50,0.14);
      --accent: #2d8b8b; --accent-soft: rgba(45,139,139,0.13); --secondary: #1a2332;
      --font-head: 'Amiri',serif; --font-body: 'Almarai',sans-serif;
    }
    html[data-theme="sunset-boulevard"] {
      --bg: #fdf5ef; --surface: #fffdfb; --surface-soft: #fae8dc;
      --hero-bg: linear-gradient(135deg, #264653 0%, #c85a32 60%, #e76f51 100%); --hero-ink: #fffaf5;
      --ink: #263238; --muted: #6d4c41; --border: rgba(200,90,50,0.18);
      --accent: #c85a32; --accent-soft: rgba(231,111,81,0.13); --secondary: #264653;
      --font-head: 'Cairo',sans-serif; --font-body: 'Tajawal',sans-serif;
    }
    html[data-theme="forest-canopy"] {
      --bg: #f3f5f0; --surface: #fcfdf9; --surface-soft: #e6ece0;
      --hero-bg: linear-gradient(135deg, #1f361e 0%, #2d4a2b 65%, #4a6b46 100%); --hero-ink: #faf9f6;
      --ink: #1e2d1d; --muted: #556454; --border: rgba(45,74,43,0.16);
      --accent: #2d4a2b; --accent-soft: rgba(115,169,66,0.15); --secondary: #6b5b45;
      --font-head: 'Amiri',serif; --font-body: 'Almarai',sans-serif;
    }
    html[data-theme="modern-minimalist"] {
      --bg: #f5f6f8; --surface: #ffffff; --surface-soft: #edf0f3;
      --hero-bg: linear-gradient(135deg, #222a30 0%, #36454f 100%); --hero-ink: #ffffff;
      --ink: #1f2933; --muted: #52606d; --border: rgba(54,69,79,0.15);
      --accent: #36454f; --accent-soft: rgba(112,128,144,0.14); --secondary: #708090;
      --font-head: 'Cairo',sans-serif; --font-body: 'Tajawal',sans-serif;
    }
    html[data-theme="golden-hour"] {
      --bg: #fbf6ec; --surface: #fffdf8; --surface-soft: #f5ead4;
      --hero-bg: linear-gradient(135deg, #4a403a 0%, #8c5a2b 58%, #c98a2c 100%); --hero-ink: #fffaf0;
      --ink: #352b24; --muted: #705c4c; --border: rgba(180,120,40,0.2);
      --accent: #b7791f; --accent-soft: rgba(212,148,42,0.15); --secondary: #7a4a24;
      --font-head: 'Amiri',serif; --font-body: 'Almarai',sans-serif;
    }
    html[data-theme="arctic-frost"] {
      --bg: #eef5fc; --surface: #ffffff; --surface-soft: #e1eefb;
      --hero-bg: linear-gradient(135deg, #1b365d 0%, #3a7ca5 100%); --hero-ink: #f8fbff;
      --ink: #162a45; --muted: #4b6584; --border: rgba(58,124,165,0.18);
      --accent: #2b6cb0; --accent-soft: rgba(74,144,226,0.13); --secondary: #1e3a5f;
      --font-head: 'Cairo',sans-serif; --font-body: 'Almarai',sans-serif;
    }
    html[data-theme="desert-rose"] {
      --bg: #faf3f4; --surface: #fffdfd; --surface-soft: #f3e4e7;
      --hero-bg: linear-gradient(135deg, #5d2e46 0%, #9b5d73 60%, #b87d6d 100%); --hero-ink: #fff9fa;
      --ink: #3a232e; --muted: #765261; --border: rgba(93,46,70,0.16);
      --accent: #7a3e5a; --accent-soft: rgba(184,125,109,0.15); --secondary: #5d2e46;
      --font-head: 'Amiri',serif; --font-body: 'Tajawal',sans-serif;
    }
    html[data-theme="tech-innovation"] {
      --bg: #0f172a; --surface: #172136; --surface-soft: #1f2d47;
      --hero-bg: linear-gradient(135deg, #0b1120 0%, #0047cc 60%, #00b4d8 100%); --hero-ink: #f8fafc;
      --ink: #edf2f7; --muted: #94a3b8; --border: rgba(148,163,184,0.2);
      --accent: #38bdf8; --accent-soft: rgba(56,189,248,0.15); --secondary: #60a5fa;
      --font-head: 'Cairo',sans-serif; --font-body: 'Tajawal',sans-serif;
    }
    html[data-theme="botanical-garden"] {
      --bg: #f4f7f2; --surface: #fcfefb; --surface-soft: #e6efe3;
      --hero-bg: linear-gradient(135deg, #2f4f38 0%, #4a7c59 68%, #c96f4b 100%); --hero-ink: #ffffff;
      --ink: #243829; --muted: #526b58; --border: rgba(74,124,89,0.18);
      --accent: #3d6b4b; --accent-soft: rgba(74,124,89,0.13); --secondary: #c96f4b;
      --font-head: 'Amiri',serif; --font-body: 'Almarai',sans-serif;
    }
    html[data-theme="midnight-galaxy"] {
      --bg: #130f23; --surface: #1c1633; --surface-soft: #282047;
      --hero-bg: linear-gradient(135deg, #1b1236 0%, #4a3573 60%, #7b5ba6 100%); --hero-ink: #f5f3ff;
      --ink: #ede9fe; --muted: #b5a7d6; --border: rgba(164,144,194,0.22);
      --accent: #c4b5fd; --accent-soft: rgba(164,144,194,0.18); --secondary: #ddd6fe;
      --font-head: 'Amiri',serif; --font-body: 'Almarai',sans-serif;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0; background: var(--bg); color: var(--ink);
      font-family: var(--font-body); line-height: 1.9;
      font-size: calc(17.5px * var(--font-scale));
      transition: background 0.25s ease, color 0.25s ease;
    }
    .tf-topbar {
      position: sticky; top: 0; z-index: 40;
      background: var(--surface); border-bottom: 1px solid var(--border);
      padding: 10px 16px; box-shadow: 0 4px 16px rgba(0,0,0,0.06);
    }
    .tf-top-row {
      max-width: 1220px; margin: 0 auto;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
    }
    .tf-brand { display: flex; align-items: center; gap: 8px; font-family: 'Cairo',sans-serif; font-weight: 800; font-size: 14px; }
    .tf-active-pill { background: var(--accent-soft); color: var(--accent); padding: 3px 11px; border-radius: 999px; font-size: 12px; font-weight: 800; }
    .tf-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
    .tf-search {
      border: 1px solid var(--border); background: var(--surface-soft); color: var(--ink);
      border-radius: 8px; padding: 5px 10px; font: 400 13px 'Almarai',sans-serif; width: 170px;
    }
    .tf-tool-btn {
      border: 1px solid var(--border); background: var(--surface-soft); color: var(--ink);
      border-radius: 8px; padding: 5px 10px; font: 700 12px 'Almarai',sans-serif; cursor: pointer;
    }
    .tf-switcher {
      max-width: 1220px; margin: 9px auto 0;
      display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
    }
    .tf-theme-btn {
      display: inline-flex; align-items: center; gap: 6px;
      border: 1px solid var(--border); background: var(--surface-soft); color: var(--ink);
      border-radius: 999px; padding: 4px 11px;
      font: 700 12px 'Almarai',sans-serif; cursor: pointer;
      transition: transform 0.15s ease, background 0.2s ease, border-color 0.2s ease;
    }
    .tf-theme-btn:hover { transform: translateY(-1px); border-color: var(--accent); }
    .tf-theme-btn.active { background: var(--accent); color: #ffffff; border-color: var(--accent); }
    html[data-theme="tech-innovation"] .tf-theme-btn.active,
    html[data-theme="midnight-galaxy"] .tf-theme-btn.active { color: #0f172a; }
    .tf-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; border: 1px solid rgba(255,255,255,0.65); flex-shrink: 0; }

    .tf-layout {
      max-width: 1220px; margin: 24px auto 60px; padding: 0 16px;
      display: grid; grid-template-columns: 240px minmax(0, 1fr); gap: 22px; align-items: start;
    }
    @media (max-width: 900px) { .tf-layout { grid-template-columns: 1fr; } .tf-aside { display: none; } }
    .tf-aside {
      position: sticky; top: 118px; max-height: calc(100vh - 140px); overflow-y: auto;
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 14px 16px;
    }
    .tf-aside h4 { margin: 0 0 10px; font-family: 'Cairo',sans-serif; font-size: 14px; color: var(--accent); }
    .tf-toc { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 6px; }
    .tf-toc a { text-decoration: none; color: var(--muted); font-size: 13px; line-height: 1.5; display: block; padding: 4px 8px; border-radius: 8px; }
    .tf-toc a:hover { background: var(--accent-soft); color: var(--accent); }
    .tf-toc a.sub { padding-right: 18px; font-size: 12px; opacity: 0.9; }

    .tf-card {
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 20px; overflow: hidden; box-shadow: 0 12px 34px rgba(0,0,0,0.06);
    }
    .tf-hero { background: var(--hero-bg); color: var(--hero-ink); padding: 28px 32px; }
    .tf-badge {
      display: inline-block; background: rgba(255,255,255,0.16); color: var(--hero-ink);
      padding: 4px 12px; border-radius: 999px; font: 700 12px 'Almarai',sans-serif; margin-bottom: 10px;
    }
    .tf-hero h1 { margin: 0 0 8px; font-family: var(--font-head); font-size: 30px; line-height: 1.4; }
    .tf-hero p { margin: 0; opacity: 0.92; font-size: 15.5px; }

    .tf-body { padding: 28px 32px; }
    .tf-body h2 {
      font-family: var(--font-head); font-size: 24px; color: var(--accent);
      margin: 26px 0 12px; border-right: 4px solid var(--accent); padding-right: 12px;
    }
    .tf-body h3 { font-family: var(--font-head); font-size: 20px; color: var(--secondary); margin: 20px 0 10px; }
    .tf-body h4 { font-family: var(--font-head); font-size: 18px; color: var(--accent); margin: 16px 0 8px; }
    .tf-body p { margin: 0 0 14px; text-align: justify; }
    .tf-body ul, .tf-body ol { padding-right: 24px; margin: 0 0 16px; }
    .tf-body li { margin-bottom: 7px; }
    .tf-body blockquote {
      margin: 16px 0; padding: 14px 18px; background: var(--surface-soft);
      border-right: 4px solid var(--accent); border-radius: 12px;
    }
    .tf-body hr { border: 0; border-top: 1px solid var(--border); margin: 22px 0; }
    .tf-body table {
      width: 100%; border-collapse: collapse; margin: 18px 0;
      font-size: 14.5px; border-radius: 12px; overflow: hidden; border: 1px solid var(--border);
    }
    .tf-body th {
      background: var(--accent-soft); color: var(--accent); font-weight: 800;
      padding: 10px 12px; text-align: right; border-bottom: 1px solid var(--border);
    }
    .tf-body td { padding: 9px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
    .tf-body tr:nth-child(even) td { background: rgba(127,127,127,0.04); }
    .tf-body code { background: var(--surface-soft); padding: 2px 6px; border-radius: 6px; font-size: 0.88em; direction: ltr; display: inline-block; }
    .tf-body sup { color: var(--accent); font-weight: 700; }
    .tf-hl { background: #fde68a; color: #111; border-radius: 4px; padding: 0 2px; }
    @media print { .tf-topbar, .tf-aside { display: none; } .tf-layout { display: block; margin: 0; padding: 0; } .tf-card { box-shadow: none; border: 0; } }
  </style>
</head>
<body>
  <header class="tf-topbar">
    <div class="tf-top-row">
      <div class="tf-brand">
        <span>🎨 مصنع السمات · المغني</span>
        <span class="tf-active-pill" id="tfActiveLabel">أعماق المحيط</span>
      </div>
      <div class="tf-tools">
        <input class="tf-search" id="tfSearchInput" type="search" placeholder="ابحث داخل النص...">
        <button class="tf-tool-btn" type="button" onclick="tfScale(-0.1)">أ-</button>
        <button class="tf-tool-btn" type="button" onclick="tfScale(0.1)">أ+</button>
        <button class="tf-tool-btn" type="button" onclick="window.print()">🖨️ طباعة</button>
      </div>
    </div>
    <nav class="tf-switcher" id="tfSwitcher" aria-label="تبديل السمات">
      <button type="button" class="tf-theme-btn" data-theme="ocean-depths"><span class="tf-dot" style="background:#2d8b8b"></span>أعماق المحيط</button>
      <button type="button" class="tf-theme-btn" data-theme="sunset-boulevard"><span class="tf-dot" style="background:#c85a32"></span>شارع الغروب</button>
      <button type="button" class="tf-theme-btn" data-theme="forest-canopy"><span class="tf-dot" style="background:#2d4a2b"></span>مظلة الغابة</button>
      <button type="button" class="tf-theme-btn" data-theme="modern-minimalist"><span class="tf-dot" style="background:#36454f"></span>البساطة العصرية</button>
      <button type="button" class="tf-theme-btn" data-theme="golden-hour"><span class="tf-dot" style="background:#d4942a"></span>الساعة الذهبية</button>
      <button type="button" class="tf-theme-btn" data-theme="arctic-frost"><span class="tf-dot" style="background:#4a90e2"></span>الصقيع القطبي</button>
      <button type="button" class="tf-theme-btn" data-theme="desert-rose"><span class="tf-dot" style="background:#b87d6d"></span>وردة الصحراء</button>
      <button type="button" class="tf-theme-btn" data-theme="tech-innovation"><span class="tf-dot" style="background:#0066ff"></span>الابتكار التقني</button>
      <button type="button" class="tf-theme-btn" data-theme="botanical-garden"><span class="tf-dot" style="background:#4a7c59"></span>الحديقة النباتية</button>
      <button type="button" class="tf-theme-btn" data-theme="midnight-galaxy"><span class="tf-dot" style="background:#7b5ba6"></span>مجرة منتصف الليل</button>
    </nav>
  </header>

  <div class="tf-layout">
    <aside class="tf-aside" id="tfAside">
      <h4>📑 فهرس المحتوى</h4>
      <ul class="tf-toc" id="tfToc"></ul>
    </aside>
    <main class="tf-card">
      <div class="tf-hero">
        <div class="tf-badge">🎨 {{SIMA_NAME}} · {{DATE}}</div>
        <h1>{{TITLE}}</h1>
        <p>{{SUBTITLE}}</p>
      </div>
      <article class="tf-body" id="tfBody">{{CONTENT}}</article>
    </main>
  </div>

  <script>
    (function(){
      var LABELS = {
        'ocean-depths': 'أعماق المحيط',
        'sunset-boulevard': 'شارع الغروب',
        'forest-canopy': 'مظلة الغابة',
        'modern-minimalist': 'البساطة العصرية',
        'golden-hour': 'الساعة الذهبية',
        'arctic-frost': 'الصقيع القطبي',
        'desert-rose': 'وردة الصحراء',
        'tech-innovation': 'الابتكار التقني',
        'botanical-garden': 'الحديقة النباتية',
        'midnight-galaxy': 'مجرة منتصف الليل'
      };
      var sc = 1;
      window.tfScale = function(d){
        sc = Math.max(0.8, Math.min(1.45, sc + d));
        document.documentElement.style.setProperty('--font-scale', sc);
      };
      function applyTheme(slug){
        if (!LABELS[slug]) slug = 'ocean-depths';
        document.documentElement.setAttribute('data-theme', slug);
        document.body.setAttribute('data-theme', slug);
        var lbl = document.getElementById('tfActiveLabel');
        if (lbl) lbl.textContent = LABELS[slug];
        var btns = document.querySelectorAll('#tfSwitcher .tf-theme-btn');
        for (var i = 0; i < btns.length; i++){
          btns[i].classList.toggle('active', btns[i].getAttribute('data-theme') === slug);
        }
        try { localStorage.setItem('almoghni_tf_theme', slug); } catch(e){}
      }
      var switcher = document.getElementById('tfSwitcher');
      if (switcher){
        switcher.addEventListener('click', function(ev){
          var btn = ev.target && ev.target.closest ? ev.target.closest('.tf-theme-btn') : null;
          if (!btn) return;
          applyTheme(btn.getAttribute('data-theme'));
        });
      }
      var initTheme = document.documentElement.getAttribute('data-theme') || 'ocean-depths';
      applyTheme(initTheme);

      // بناء الفهرس الجانبي تلقائيًا من عناوين البحث
      var bodyEl = document.getElementById('tfBody');
      var tocEl = document.getElementById('tfToc');
      if (bodyEl && tocEl){
        var heads = bodyEl.querySelectorAll('h2, h3');
        if (!heads.length){
          var aside = document.getElementById('tfAside');
          if (aside) aside.style.display = 'none';
        } else {
          for (var j = 0; j < heads.length; j++){
            var h = heads[j];
            if (!h.id) h.id = 'sec-' + (j + 1);
            var li = document.createElement('li');
            var a = document.createElement('a');
            a.href = '#' + h.id;
            a.textContent = h.textContent.trim().slice(0, 70);
            if (h.tagName === 'H3') a.className = 'sub';
            li.appendChild(a);
            tocEl.appendChild(li);
          }
        }
      }

      // بحث سريع داخل النص
      var searchInput = document.getElementById('tfSearchInput');
      if (searchInput && bodyEl){
        var origHtml = bodyEl.innerHTML;
        searchInput.addEventListener('input', function(){
          var q = (searchInput.value || '').trim();
          bodyEl.innerHTML = origHtml;
          if (q.length < 2) return;
          var esc = q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          var re = new RegExp('(' + esc + ')', 'gi');
          var walker = document.createTreeWalker(bodyEl, NodeFilter.SHOW_TEXT, null);
          var nodes = [];
          while (walker.nextNode()) nodes.push(walker.currentNode);
          for (var k = 0; k < nodes.length; k++){
            var n = nodes[k];
            if (!re.test(n.nodeValue)) continue;
            var span = document.createElement('span');
            span.innerHTML = n.nodeValue.replace(re, '<mark class="tf-hl">$1</mark>');
            n.parentNode.replaceChild(span, n);
          }
        });
      }
    })();
  </script>
</body>
</html>"""


UNIVERSAL_SIMA_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl" data-theme="parchment">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{TITLE}} — سمات المغني</title>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Almarai:wght@400;700;800&family=Amiri:wght@400;700&display=swap">
  <style>
    :root {
      --bg: #f7f3eb; --surface: #fffdf9; --surface-soft: #f2ebe0;
      --ink: #1e2421; --muted: #5a635e; --border: rgba(30,36,33,0.12);
      --accent: #0f6e56; --accent-soft: rgba(15,110,86,0.10); --clay: #b85d3b;
      --font-scale: 1;
    }
    html[data-theme="light"] { --bg: #f8fafc; --surface: #ffffff; --surface-soft: #f1f5f9; --ink: #0f172a; --muted: #475569; --border: rgba(15,23,42,0.11); }
    html[data-theme="night"] { --bg: #0f1419; --surface: #171e26; --surface-soft: #1f2833; --ink: #eef2f6; --muted: #9aa7b4; --border: rgba(255,255,255,0.12); --accent: #34d399; --accent-soft: rgba(52,211,153,0.14); }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--bg); color: var(--ink); font-family: 'Amiri','Almarai',system-ui,sans-serif; line-height: 1.9; font-size: calc(18px * var(--font-scale)); }
    .u-top { position: sticky; top: 0; z-index: 20; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 18px; background: var(--surface); border-bottom: 1px solid var(--border); }
    .u-brand { display: flex; align-items: center; gap: 8px; font-family: 'Almarai',sans-serif; font-weight: 800; font-size: 14px; }
    .u-pill { background: var(--accent-soft); color: var(--accent); padding: 3px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; }
    .u-ctrls { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
    .u-btn { border: 1px solid var(--border); background: var(--surface-soft); color: var(--ink); border-radius: 8px; padding: 5px 10px; font: 700 12.5px 'Almarai',sans-serif; cursor: pointer; }
    .u-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
    .u-wrap { max-width: 960px; margin: 24px auto 50px; padding: 0 18px; }
    .u-card { background: var(--surface); border: 1px solid var(--border); border-radius: 18px; padding: 28px 30px; box-shadow: 0 10px 30px rgba(0,0,0,0.05); }
    .u-hero { border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 20px; }
    .u-badge { display: inline-block; font: 700 12px 'Almarai',sans-serif; color: var(--accent); background: var(--accent-soft); padding: 4px 12px; border-radius: 999px; margin-bottom: 10px; }
    .u-hero h1 { margin: 0 0 8px; font-family: 'Almarai',sans-serif; font-size: 28px; line-height: 1.4; }
    .u-hero p { margin: 0; color: var(--muted); font-size: 16px; }
    .u-body h2 { font-family: 'Almarai',sans-serif; font-size: 22px; color: var(--accent); margin: 24px 0 10px; border-right: 4px solid var(--accent); padding-right: 10px; }
    .u-body h3 { font-family: 'Almarai',sans-serif; font-size: 18.5px; color: var(--clay); margin: 18px 0 8px; }
    .u-body p { margin: 0 0 14px; text-align: justify; }
    .u-body ul, .u-body ol { padding-right: 22px; margin: 0 0 16px; }
    .u-body li { margin-bottom: 6px; }
    .u-body blockquote { margin: 16px 0; padding: 12px 16px; background: var(--surface-soft); border-right: 4px solid var(--clay); border-radius: 10px; }
    .u-body hr { border: 0; border-top: 1px solid var(--border); margin: 20px 0; }
    .u-body table { width: 100%; border-collapse: collapse; margin: 16px 0; font-family: 'Almarai',sans-serif; font-size: 14.5px; overflow: hidden; border-radius: 10px; border: 1px solid var(--border); }
    .u-body th { background: var(--accent-soft); color: var(--accent); font-weight: 800; padding: 10px 12px; text-align: right; border-bottom: 1px solid var(--border); }
    .u-body td { padding: 9px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
    .u-body tr:nth-child(even) td { background: rgba(127,127,127,0.04); }
    .u-body code { background: var(--surface-soft); padding: 2px 6px; border-radius: 6px; font-size: 0.88em; direction: ltr; display: inline-block; }
    .benefit-box, .ayah-box, .hadith-box, .ikhtilaf-box { margin: 14px 0; padding: 14px 16px; border-radius: 12px; background: var(--surface-soft); border-right: 4px solid var(--accent); }
    @media print { .u-top { display: none; } body { background: #fff; } .u-card { border: 0; box-shadow: none; padding: 0; } }
  </style>
</head>
<body>
  <header class="u-top">
    <div class="u-brand"><span>✨ سمات المغني</span><span class="u-pill">{{SIMA_NAME}}</span></div>
    <div class="u-ctrls">
      <button class="u-btn" type="button" onclick="setScale(-0.1)">أ-</button>
      <button class="u-btn" type="button" onclick="setScale(0.1)">أ+</button>
      <button class="u-btn active" data-t="parchment" type="button" onclick="setT('parchment',this)">ورق</button>
      <button class="u-btn" data-t="light" type="button" onclick="setT('light',this)">نهاري</button>
      <button class="u-btn" data-t="night" type="button" onclick="setT('night',this)">ليلي</button>
      <button class="u-btn" type="button" onclick="window.print()">🖨️ طباعة</button>
    </div>
  </header>
  <main class="u-wrap">
    <div class="u-card">
      <div class="u-hero">
        <div class="u-badge">✨ {{SIMA_NAME}} · {{DATE}}</div>
        <h1>{{TITLE}}</h1>
        <p>{{SUBTITLE}}</p>
      </div>
      <article class="u-body">{{CONTENT}}</article>
    </div>
  </main>
  <script>
    let sc = 1;
    function setScale(d){ sc = Math.max(0.8, Math.min(1.4, sc + d)); document.documentElement.style.setProperty('--font-scale', sc); }
    function setT(t, btn){ document.documentElement.setAttribute('data-theme', t); document.querySelectorAll('[data-t]').forEach(b=>b.classList.toggle('active', b===btn)); }
  </script>
</body>
</html>"""


SIMA_PREVIEW_SAMPLE_TEXT = """# فضل طلب العلم وآدابه في التراث الإسلامي

يُعدّ طلب العلم من أعظم القربات التي حثّ عليها الشرع، وقد قرّر العلماء أنّ شرف العلم بشرف المعلوم، وأنّ بركة العلم تظهر في العمل به وتبليغه.

## أركان تحصيل العلم النافع
1. **إخلاص النية لله تعالى**: قال الإمام أحمد رحمه الله: «العلم لا يعدله شيء لمن صحّت نيته».
2. **التدرّج في الطلب**: البدء بصغار العلم قبل كباره، وضبط المتون الأصولية والفقهية قبل التوسّع في المطوّلات.
3. **ملازمة الشيوخ والمذاكرة**: فإنّ القراءة الفردية وحدها قد توقع في التصحيف وسوء الفهم، بخلاف العرض على أهل الاختصاص.

## مقارنة بين مناهج التحصيل
| المنهج | أبرز ميزة | التنبيه المنهجي |
| :--- | :--- | :--- |
| حفظ المتون المختصرة | يضبط الأصول ويجمع الشتات | يحتاج إلى شرح يبيّن القيود والاستثناءات |
| القراءة الجردية للمطوّلات | توسّع الأفق وتنمّي الملكة | تُؤخّر حتى تتأسّس القواعد الكلية |
| المذاكرة والبحث المقارن | ترسّخ المسائل وتكشف علل الخلاف | تفتقر إلى توثيق النقول من مصادرها الأصلية |

## خلاصة وتطبيق عملي
ينبغي لطالب العلم أن يجمع بين **التأصيل المتين** و**التوثيق الدقيق** و**حسن الإخراج والعرض** ليكون علمه نافعًا لنفسه وللناس."""


_VALID_SIMA_CATEGORIES = {"interactive_html", "prosody", "research", "study", "imported", "custom"}
_VALID_SIMA_MODES = {"interactive_html", "pdf", "pptx", "png", "prompt_guide"}
_VISUAL_SIMA_MODES = {"interactive_html", "pdf", "pptx", "png"}
_VALID_BG_MODES = {"none", "upload", "ai"}


def is_visual_sima_mode(mode: Any) -> bool:
    return str(mode or "interactive_html").strip().lower() in _VISUAL_SIMA_MODES


def sima_output_mode_label(mode: Any) -> str:
    m = str(mode or "interactive_html").strip().lower()
    return {
        "interactive_html": "صفحة HTML تفاعلية",
        "pdf": "ملف PDF طباعي",
        "pptx": "عرض تقديمي PPTX",
        "png": "صورة عالية الدقة PNG",
        "prompt_guide": "توجيه منهجي للنموذج",
    }.get(m, "صفحة HTML تفاعلية")


def normalize_sima_background(data: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """تطبيع إعدادات صورة الخلفية للسمة (بدون / رفع صورة / توليد بنموذج الصور)."""
    src = data if isinstance(data, dict) else {}
    mode = str(src.get("background_mode") or src.get("mode") or "none").strip().lower()
    if mode not in _VALID_BG_MODES:
        mode = "none"
    url = str(src.get("background_image_url") or src.get("image_url") or src.get("uploaded_url") or "").strip()[:500]
    if url and not (url.startswith("/uploads/") or url.startswith("data:image/") or url.startswith("https://") or url.startswith("http://")):
        url = ""
    img_model = str(src.get("background_image_model") or src.get("image_model") or "").strip()[:160]
    img_prompt = str(src.get("background_image_prompt") or src.get("image_prompt") or src.get("prompt") or "").strip()[:800]
    aspect = str(src.get("background_aspect") or src.get("aspect") or "auto").strip()
    if aspect not in ("auto", "16:9", "9:16", "1:1"):
        aspect = "auto"
    if mode == "upload" and not url:
        mode = "none"
    return {
        "background_mode": mode,
        "background_image_url": url if mode == "upload" else "",
        "background_image_model": img_model if mode == "ai" else "",
        "background_image_prompt": img_prompt if mode == "ai" else "",
        "background_aspect": aspect,
    }


def _default_aspect_for_mode(output_mode: str, aspect_pref: str = "auto") -> str:
    if aspect_pref in ("16:9", "9:16", "1:1"):
        return aspect_pref
    m = str(output_mode or "").strip().lower()
    if m == "pptx":
        return "16:9"
    if m == "pdf":
        return "9:16"
    if m == "png":
        return "9:16"
    return "16:9"


def build_sima_execution_system_prompt(
    primary_sima: Dict[str, Any],
    picked_simat: Optional[List[Dict[str, Any]]] = None,
    is_preview: bool = False,
) -> str:
    """بناء موجّه النظام الموحد لتطبيق السمة فعليًا على المحتوى (في المحادثة أو المختبر أو معاينة قبل الحفظ)."""
    items = picked_simat or [primary_sima]
    combined = "\n\n".join(
        f"### {s.get('name', '')}\n{str(s.get('instructions') or '').strip()}" for s in items
    )
    out_mode = str(primary_sima.get("output_mode") or "interactive_html").strip().lower()
    has_custom_tpl = bool(str(primary_sima.get("template_html") or "").strip())
    is_scholarly_builtin = str(primary_sima.get("id") or "") in {"scholarly-interactive-html", "arud-prosody-studio"}
    is_tf = is_theme_factory_sima(primary_sima)
    is_td3d = is_teardown_3d_sima(primary_sima)
    is_sc = is_seecode_sima(primary_sima)
    bg = normalize_sima_background(primary_sima)

    role_line = (
        f"أنت تنفّذ سمة المغني «{primary_sima.get('name', '')}» لتوليد معاينة حيّة حقيقية تُظهر أثر السمة البصري والمنهجي على النص التجريبي المرفق."
        if is_preview
        else f"أنت تنفّذ سمة المغني «{primary_sima.get('name', '')}» لإعادة ترتيب وإخراج النص/البحث المرفق نفسه بدقة وأمانة علمية كاملة دون حذف فوائده أو إحالاته."
    )

    bg_note = ""
    if bg["background_mode"] == "upload" and bg["background_image_url"]:
        bg_note = (
            "\n- **صورة الخلفية المرفوعة من المستخدم:** اترك مسار الخلفية بالمتغير الحرفي `{{BG_IMAGE_URL}}` مع طبقة تباين شفافة مريحة للقراءة العربية (`linear-gradient(...)`) حتى تبرز النصوص بوضوح تام."
        )
    elif bg["background_mode"] == "ai":
        asp = _default_aspect_for_mode(out_mode, bg["background_aspect"])
        hint = bg["background_image_prompt"] or "خلفية بصرية راقية تلائم موضوع المحتوى بلا أي نصوص أو حروف"
        bg_note = (
            f"\n- **صورة الخلفية المولّدة بالذكاء الاصطناعي:** ابدأ المخرج بالتوجيه الحرفي:\n"
            f"  `<!-- AI_IMAGE: aspect={asp} | prompt=وصف بصري إنجليزي متقن مستوحى من ({hint}) وموضوع المحتوى بدون أي نص أو حروف -->`\n"
            f"  واستخدم `{{{{AI_IMAGE_URL}}}}` للخلفية مع طبقة لونية متدرجة تضمن وضوح النص العربي."
        )

    if is_seecode_sima(primary_sima):
        sc_mode_ar = "تشجير الخلاف الفقهي وتحرير النزاع" if is_seecode_fiqh_sima(primary_sima) else "مشجّر الأسانيد ومدار الحديث"
        extra_isnad_rule = (
            ""
            if is_seecode_fiqh_sima(primary_sima)
            else (
                "- **الأمانة اللفظية المطلقة:** اقتصِر في الشجرة و`hadith_text` و`exact_hadith_query` و`takhrij_locations` على **اللفظ الدقيق الذي طلبه الباحث وحده** دون إقحام الصحيحين أو أي مخرّج لم يروِ هذا اللفظ بعينه؛ وإن وُجد للحديث أصلٌ بالمعنى في الصحيحين بلفظ آخر (مثل «إنما الطاعة في المعروف») فأشِر إليه بإيجاز في `verdict_ar` وضعه في حقل `related_wordings` ليظهر كزر مستقل أسفل المشجّر.\n"
            )
        )
        exec_contract = (
            f"\n\n### ضوابط التنفيذ الحاسمة لسمة «{sc_mode_ar} (SeeCode)» داخل «المغني»:\n"
            "- يتولّى محرك SeeCode الشرعي في المغني تلقائيًا التخطيط الشبكي الطبقي (Layered DAG)، ومنع تقاطع الأسهم، وتتبع المسار عند التمرير (Hover Trace)، وبطاقة التحقيق الجانبية (Focus Panel)، وعدسات الفلترة، والتشغيل التدريجي، وتصدير SVG وPNG.\n"
            "- **أخرج كائن JSON صافيًا فقط** يحتوي على `mode`, `dir`, `title`, `subtitle`, `hadith_text`, `exact_hadith_query`, `verdict_ar`, `nodes`, `edges`, `routes`, `takhrij_locations`, `related_wordings` (بدون `<!DOCTYPE html>` وبلا شرح نصي قبله أو بعده).\n"
            "- وحّد معرّف `id` لأي راوٍ أو أصلٍ تتلاقى عنده الطرق حتى يظهر **المدار / منشأ الخلاف** بدقة بصرية وعلمية تامة.\n"
            + extra_isnad_rule
        )
    elif is_td3d:
        exec_contract = (
            "\n\n### ضوابط التنفيذ الحاسمة لسمة «محاكي التفكيك ثلاثي الأبعاد (Teardown 3D)» داخل «المغني»:\n"
            "- يتولّى قالب المغني تلقائيًا تشغيل مكتبة `three.min.js` المحلية، وإضاءة الاستوديو HDR عبر `PMREMGenerator` + 4 لوحات Softboxes، والعدسة التليفوتوغرافية 28°، ومشرط القطع المقطعي ثلاثي الأبعاد (`localClippingEnabled`)، والكاميرا المدارية، والتفكيك 0–100%، والقطاع الشفاف، والأشعة السينية، والواجهة العربية RTL.\n"
            "- **أخرج كود JavaScript صافيًا فقط** يعرّف الدالة `window.TEARDOWN_BUILD = function(THREE, kit) { ... };` (بدون `<!DOCTYPE html>` وبلا شرح نصي قبله أو بعده وبلا `fetch`/`eval`/`document.cookie`).\n"
            "- **قاعدة النحت ثلاثي الأبعاد الحقيقي 100%:** ممنوع الألواح المسطّحة 2D أو تجميع مكعبات وكرات بدائية! انحت 40 إلى 110 قطعة ثلاثية الأبعاد مترابطة بدقة عبر `kit.G.lathe`, `kit.G.extrude`, `kit.G.gear`, `kit.G.helix`, `kit.G.ring`, `kit.G.tube`, `kit.G.taperedTube`, `kit.G.bevelBox`, `kit.G.boltCircle` وخامات `kit.M.*` الفوتوواقعية (سواءً كان الموضوع آلة ميكانيكية أو كائنًا حيًا كالنحلة أو عضوًا تشريحيًا كالقلب!) مع `kit.flow` و`kit.hotspot` وحركة فيزيائية/مفصلية دقيقة في `update(t, state)`.\n"
        )
    elif is_tf:
        exec_contract = (
            "\n\n### ضوابط التنفيذ الحاسمة داخل «المغني» لسمة «مصنع السمات»:\n"
            "- سيتولّى قالب «مصنع السمات» في المغني تلقائيًا جميع السمات العشر وألوانها وخطوطها وشريط التبديل التفاعلي بينها.\n"
            "- أخرج **محتوى HTML الداخلي فقط** (`<h2>`, `<h3>`, `<p>`, `<ul>`, `<ol>`, `<table>`, `<blockquote>`, `<sup>`) **دون** `<!DOCTYPE html>` أو `<style>` أو `<script>`، مع الحفاظ التام على كامل البحث وجميع فقراته وإحالاته دون أي اختصار أو بتر.\n"
            + bg_note
        )
    elif out_mode == "pdf" and not has_custom_tpl:
        exec_contract = (
            "\n\n### ضوابط التنفيذ لإخراج **ملف PDF طباعي احترافي** داخل «المغني»:\n"
            "1. أخرج **صفحة HTML عربية طباعية كاملة مستقلة** (`<!DOCTYPE html>`, `lang=\"ar\" dir=\"rtl\"`) مهيّأة للتحويل المباشر إلى PDF (`@page { size: A4; margin: 14mm; }`, `-webkit-print-color-adjust: exact; print-color-adjust: exact;`, `break-inside: avoid;`).\n"
            "2. اجعل الإخراج شبيهًا بمجلة علمية/تقرير طباعي فاخر: ترويسة منظمة، عناوين واضحة، بطاقات وجداول منسّقة دون قصٍّ عند فواصل الصفحات، وخطوط جوجل عربية (`Amiri` و`Almarai`).\n"
            "3. طبّق السمة فورًا على كامل النص المرفق دون بتر ودون أي نص تمهيدي خارج HTML."
            + bg_note
        )
    elif out_mode == "pptx" and not has_custom_tpl:
        exec_contract = (
            "\n\n### ضوابط التنفيذ لإخراج **عرض تقديمي PowerPoint (PPTX)** داخل «المغني»:\n"
            "1. أخرج **صفحة HTML عربية كاملة مستقلة** (`<!DOCTYPE html>`, `lang=\"ar\" dir=\"rtl\"`) تحتوي على سلسلة شرائح واضحة، كل شريحة داخل عنصر `<section class=\"sima-slide\" data-slide-title=\"عنوان الشريحة\">` بأبعاد عرضية ثابتة `16:9` (`width: 1280px; height: 720px; position: relative; overflow: hidden;`).\n"
            "2. وزّع المحتوى على 5 إلى 10 شرائح متوازنة (شريحة غلاف + شرائح محتوى ببطاقات ونقاط مركزة وجداول مقارنة + شريحة خلاصة)، دون تكديس نص طويل يخرج خارج حدود الشريحة `720px`.\n"
            "3. استخدم خطوط جوجل عربية (`Almarai` للعناوين و`Amiri` للنصوص)، واجعل التباين اللوني قويًا ومناسبًا للعرض على الشاشات، وأخرج HTML مباشرًا بلا مقدمات."
            + bg_note
        )
    elif out_mode == "png" and not has_custom_tpl:
        exec_contract = (
            "\n\n### ضوابط التنفيذ لإخراج **صورة PNG عالية الدقة (بطاقة / إنفوجرافيك / بوستر)** داخل «المغني»:\n"
            "1. أخرج **صفحة HTML عربية كاملة مستقلة** (`<!DOCTYPE html>`, `lang=\"ar\" dir=\"rtl\"`) تضع التصميم البصري الكامل داخل حاوية رئيسية واحدة `<div class=\"sima-png-canvas\">` بأبعاد مضبوطة (`width: 1080px` للبطاقات الطولية 9:16 أو المربعة 1:1، أو `1440px` للأفقية 16:9) متمركزة في الصفحة دون هوامش بيضاء زائدة.\n"
            "2. اجعل الإخراج بصريًا مكثفًا وجذابًا ومناسبًا للحفظ الفوري كصورة PNG ومشاركته (بطاقة فوائد، إنفوجرافيك، ملصق علمي، خريطة مفاهيم) بخطوط عربية أنيقة وتباين ممتاز.\n"
            "3. طبّق السمة فورًا دون أي مقدمات نصية خارج HTML."
            + bg_note
        )
    elif out_mode == "interactive_html" and not has_custom_tpl and not is_scholarly_builtin:
        exec_contract = (
            "\n\n### ضوابط التنفيذ الحاسمة داخل تطبيق «المغني» (إلزامية وتُقدَّم على أي خطوات تفاعلية مؤجّلة في SKILL.md):\n"
            "1. أخرج **صفحة HTML عربية كاملة مستقلة** تبدأ مباشرةً بـ `<!DOCTYPE html>` (`lang=\"ar\" dir=\"rtl\"`) بـ `<style>` و`<script>` داخليين دون أي نص تمهيدي خارج HTML ودون أسوار كود زائدة.\n"
            "2. **طبّق السمة فعليًا وفورًا على كامل النص المرفق دون بتر أو اختصار**: ممنوع التوقف لسؤال المستخدم «اختر سمة من القائمة» وممنوع الاكتفاء بسرد أسماء السمات أو وصف المهارة وممنوع الإحالة إلى ملفات خارجية غير موجودة مثل `theme-showcase.pdf`.\n"
            "3. **مهم جدًا للسمات ذات الأنماط المتعددة:** إذا احتوت السمة على عدّة أنماط أو لوحات ألوان، فطبّق أنسب نمط فورًا كافتراضي وأدرج **شريط تبديل سمات تفاعلي (Interactive Theme Switcher)** يعمل بكود `<script>` فعلي يبدّل `data-theme` على `document.documentElement` و`document.body` فورًا.\n"
            "4. يُسمح باستخدام Google Fonts (`Almarai` و`Amiri` أو ما يناسب السمة)، ويُمنع منعًا باتًا استيراد أي `<script src=\"http...\">` خارجي أو استخدام `eval(` أو `document.cookie` أو `window.parent`.\n"
            + bg_note
        )
    elif is_visual_sima_mode(out_mode):
        exec_contract = (
            f"\n\n### ضوابط التنفيذ داخل «المغني» (نمط الإخراج: {sima_output_mode_label(out_mode)}):\n"
            "- طبّق السمة فورًا على كامل النص المرفق وأخرج HTML نظيفًا جاهزًا للعرض والتحويل المباشر داخل القالب دون توقف لطرح أسئلة اختيار على المستخدم."
            + bg_note
        )
    else:
        exec_contract = (
            "\n\n### ضوابط التنفيذ داخل «المغني»:\n"
            "- طبّق توجيهات السمة فورًا على النص المرفق بلغة عربية واضحة ومنظمة دون التوقف لسؤال المستخدم عن ملفات محلية غير موجودة.\n"
        )

    return f"{role_line}{exec_contract}\n{combined}"


def _strip_code_fences(text: str) -> str:
    s = (text or "").strip()
    m = re.match(r"^```(?:html|htm|markdown|md)?\s*\n(.*?)\n```\s*$", s, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # إذا أحاط النموذج صفحة HTML كاملة داخل سياج كود وسط مقدمة نصية قصيرة
    m_doc = re.search(r"```(?:html|htm)\s*\n(\s*(?:<!doctype\s+html|<html\b)[\s\S]*?</html>)\s*```", s, flags=re.IGNORECASE)
    if m_doc:
        return m_doc.group(1).strip()
    m_raw_doc = re.search(r"((?:<!doctype\s+html|<html\b)[\s\S]*?</html>)", s, flags=re.IGNORECASE)
    if m_raw_doc:
        return m_raw_doc.group(1).strip()
    return s


def _md_inline(text: str) -> str:
    s = html.escape(text)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^\*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^\*]+)\*", r"<em>\1</em>", s)
    return s


def _light_md_to_html(text: str) -> str:
    """تحويل Markdown (عناوين، جداول، قوائم، اقتباسات، خطوط، تنسيق مضمّن) إلى HTML نظيف عند عدم إرجاع HTML صريح."""
    s = (text or "").strip()
    if not s:
        return ""
    if re.search(r"<(h[1-4]|p|div|section|ul|ol|table)\b", s, flags=re.IGNORECASE):
        return s

    lines = s.splitlines()
    blocks: List[str] = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i].strip()
        if not ln:
            i += 1
            continue
        if re.match(r"^[-*_]{3,}$", ln):
            blocks.append("<hr>")
            i += 1
            continue
        # جدول Markdown
        if "|" in ln and i + 1 < n and re.match(r"^\|?[\s:\-|\+]+\|?$", lines[i + 1].strip()):
            header_cells = [c.strip() for c in ln.strip("|").split("|")]
            i += 2
            rows_html: List[str] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rcells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows_html.append("<tr>" + "".join(f"<td>{_md_inline(c)}</td>" for c in rcells) + "</tr>")
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{_md_inline(c)}</th>" for c in header_cells) + "</tr></thead>"
            blocks.append(f"<table>{thead}<tbody>{''.join(rows_html)}</tbody></table>")
            continue
        # عناوين
        m_h = re.match(r"^(#{1,4})\s+(.+)$", ln)
        if m_h:
            lvl = min(4, max(2, len(m_h.group(1))))
            blocks.append(f"<h{lvl}>{_md_inline(m_h.group(2).strip())}</h{lvl}>")
            i += 1
            continue
        # قائمة نقطية
        if re.match(r"^[-*•]\s+", ln):
            items_html: List[str] = []
            while i < n and re.match(r"^[-*•]\s+", lines[i].strip()):
                items_html.append(f"<li>{_md_inline(re.sub(r'^[-*•]\s+', '', lines[i].strip()))}</li>")
                i += 1
            blocks.append("<ul>" + "".join(items_html) + "</ul>")
            continue
        # قائمة مرقمة
        if re.match(r"^\d+[.)]\s+", ln):
            items_html = []
            while i < n and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                items_html.append(f"<li>{_md_inline(re.sub(r'^\d+[.)]\s+', '', lines[i].strip()))}</li>")
                i += 1
            blocks.append("<ol>" + "".join(items_html) + "</ol>")
            continue
        # اقتباس
        if ln.startswith(">"):
            q_lines: List[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(_md_inline(lines[i].strip().lstrip(">").strip()))
                i += 1
            blocks.append("<blockquote>" + "<br>".join(q_lines) + "</blockquote>")
            continue
        # فقرة عادية
        p_lines: List[str] = [ln]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s+|[-*•]\s+|\d+[.)]\s+|[-*_]{3,}$|>)", lines[i].strip()):
            if "|" in lines[i] and i + 1 < n and re.match(r"^\|?[\s:\-|\+]+\|?$", lines[i + 1].strip()):
                break
            p_lines.append(lines[i].strip())
            i += 1
        blocks.append("<p>" + "<br>".join(_md_inline(x) for x in p_lines) + "</p>")
    return "\n".join(blocks)


def _ensure_complete_standalone_html(doc: str) -> str:
    """إصلاح تلقائي لصفحة HTML كاملة إذا انقطعت قبل إغلاق </body></html> أو قبل سكربت تبديل data-theme."""
    s = (doc or "").strip()
    if not s:
        return s
    has_data_theme_btns = bool(re.search(r"<button[^>]+data-theme\s*=", s, flags=re.I))
    has_closing_script = "</script>" in s.lower()
    needs_switcher_rescue = has_data_theme_btns and not has_closing_script
    if not re.search(r"</html>\s*$", s, flags=re.I):
        if needs_switcher_rescue:
            s += (
                "\n<script>(function(){"
                "document.addEventListener('click',function(e){"
                "var b=e.target&&e.target.closest?e.target.closest('[data-theme]'):null;"
                "if(!b||b.tagName==='BODY'||b.tagName==='HTML')return;"
                "var t=b.getAttribute('data-theme');if(!t)return;"
                "document.documentElement.setAttribute('data-theme',t);"
                "document.body.setAttribute('data-theme',t);"
                "document.querySelectorAll('button[data-theme]').forEach(function(x){x.classList.toggle('active',x===b);});"
                "});})();</script>"
            )
        if "</body>" not in s.lower():
            s += "\n</body>"
        s += "\n</html>"
    elif needs_switcher_rescue:
        rescue = (
            "\n<script>(function(){"
            "document.addEventListener('click',function(e){"
            "var b=e.target&&e.target.closest?e.target.closest('[data-theme]'):null;"
            "if(!b||b.tagName==='BODY'||b.tagName==='HTML')return;"
            "var t=b.getAttribute('data-theme');if(!t)return;"
            "document.documentElement.setAttribute('data-theme',t);"
            "document.body.setAttribute('data-theme',t);"
            "document.querySelectorAll('button[data-theme]').forEach(function(x){x.classList.toggle('active',x===b);});"
            "});})();</script>\n</body>"
        )
        s = re.sub(r"</body>", rescue, s, count=1, flags=re.I)
    return s


_BG_PLACEHOLDER_RE = re.compile(r"\{\{\s*BG_IMAGE(?:_URL)?\s*\}\}", flags=re.IGNORECASE)


def _inject_before_head_close(doc: str, snippet: str) -> str:
    if re.search(r"</head>", doc, flags=re.I):
        return re.sub(r"</head>", lambda _: snippet + "\n</head>", doc, count=1, flags=re.I)
    return snippet + "\n" + doc


def _apply_sima_background_to_html(
    doc: str,
    sima: Dict[str, Any],
    bg_image_src: str = "",
) -> str:
    """تطبيق صورة الخلفية المختارة للسمة (مرفوعة من المستخدم أو مولّدة بنموذج الصور) داخل HTML الناتج."""
    out = str(doc or "")
    if not out:
        return out
    bg = normalize_sima_background(sima)
    mode = bg["background_mode"]
    out_mode = str(sima.get("output_mode") or "interactive_html").strip().lower()

    if mode == "upload":
        src = str(bg_image_src or bg["background_image_url"] or "").strip()
        if not src:
            return out
        had_placeholder = bool(_BG_PLACEHOLDER_RE.search(out) or _AI_PLACEHOLDER_RE.search(out))
        out = _BG_PLACEHOLDER_RE.sub(lambda _: src, out)
        out = _AI_PLACEHOLDER_RE.sub(lambda _: src, out)
        if not had_placeholder and src not in out:
            safe_css_src = src.replace("'", "%27").replace('"', "%22").replace("\n", "")
            style_block = (
                "<style id=\"sima-custom-bg-style\">"
                f"body, .sima-png-canvas, .sima-slide {{"
                f"  background-image: linear-gradient(180deg, rgba(255,255,255,0.78), rgba(255,255,255,0.86)), url('{safe_css_src}') !important;"
                "  background-size: cover !important;"
                "  background-position: center center !important;"
                "  background-attachment: scroll !important;"
                "  background-repeat: no-repeat !important;"
                "}"
                "</style>"
            )
            out = _inject_before_head_close(out, style_block)
        return out

    if mode == "ai":
        if not has_sima_image_directives(out):
            asp = _default_aspect_for_mode(out_mode, bg["background_aspect"])
            raw_hint = bg["background_image_prompt"] or str(sima.get("name") or sima.get("description") or "")
            prompt_en = (
                f"Refined atmospheric background inspired by: {raw_hint}. "
                "Elegant subtle lighting, rich artistic texture suitable for Arabic typography overlay, no text, no letters."
                if raw_hint
                else "Serene refined Islamic architectural and scholarly atmospheric background, warm ambient light, no text, no letters."
            )
            style_block = (
                f"<!-- AI_IMAGE: aspect={asp} | prompt={prompt_en[:500]} -->\n"
                "<style id=\"sima-custom-bg-style\">"
                "body, .sima-png-canvas, .sima-slide {"
                "  background-image: linear-gradient(180deg, rgba(255,255,255,0.76), rgba(255,255,255,0.85)), url('{{AI_IMAGE_URL}}') !important;"
                "  background-size: cover !important;"
                "  background-position: center center !important;"
                "  background-repeat: no-repeat !important;"
                "}"
                "</style>"
            )
            out = _inject_before_head_close(out, style_block)
        return out

    return out


def is_teardown_3d_sima(sima: Optional[Dict[str, Any]]) -> bool:
    """التحقق مما إذا كانت السمة هي محاكي التفكيك ثلاثي الأبعاد (Teardown 3D)."""
    if not isinstance(sima, dict):
        return False
    sid = str(sima.get("id") or sima.get("slug") or "").strip().lower()
    if sid in {"teardown-3d-simulator", "teardown-3d", "teardown"}:
        return True
    tpl = str(sima.get("template_html") or "")
    return "{{TEARDOWN_SPEC_JSON}}" in tpl


_EXT_THREE_SCRIPT_RE = re.compile(
    r"""(<script\b[^>]*\bsrc\s*=\s*['"])https?://[^'"]*?\bthree(?:\.min)?\.js(?:\?[^'"]*)?(['"][^>]*>\s*</script>)""",
    flags=re.IGNORECASE,
)


def _localize_three_js_in_html(doc: str) -> str:
    """تبديل أي رابط CDN خارجي لمكتبة Three.js بالنسخة المحلية (/static/js/three.min.js) لضمان العمل أوفلاين."""
    out = str(doc or "")
    if not out:
        return out
    out = _EXT_THREE_SCRIPT_RE.sub(r"\1/static/js/three.min.js\2", out)
    # إذا استخدمت الصفحة كائن THREE مباشرةً دون تحميل المكتبة المحلية بعد، نُدرجها قبل أول سكربت
    if re.search(r"\bTHREE\s*\.", out) and "/static/js/three.min.js" not in out:
        tag = '<script src="/static/js/three.min.js"></script>\n'
        if re.search(r"<script\b", out, flags=re.IGNORECASE):
            out = re.sub(r"<script\b", lambda m: tag + m.group(0), out, count=1, flags=re.IGNORECASE)
        else:
            out = _inject_before_head_close(out, tag.strip())
    return out


_TEARDOWN_FORBIDDEN_JS_RE = re.compile(
    r"(?i)(?:\b(?:document\.cookie|window\.parent|top\.location|XMLHttpRequest|WebSocket|localStorage|sessionStorage|importScripts)\b|\b(?:eval|fetch)\s*\(|\bnew\s+Function\s*\(|</script)"
)


def _slice_balanced_js_function(code: str) -> str:
    """قصّ جسم دالة window.TEARDOWN_BUILD حتى قوس الإغلاق المتوازن } بدقة (لحذف أي نص أو سياج متبقٍ بعدها)."""
    brace_start = code.find("{")
    if brace_start < 0:
        return code
    n = len(code)
    depth = 0
    i = brace_start
    in_str: Optional[str] = None
    in_line_comment = False
    in_block_comment = False
    escaped = False
    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_str is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ("'", '"', "`"):
            in_str = ch
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                if end < n and code[end] == ";":
                    end += 1
                    return code[:end].strip()
                return (code[:end] + ";").strip()
        i += 1
    return code


def _extract_teardown_build_js(content: str) -> str:
    """استخلاص والتحقق الأمني من دالة النحت ثلاثي الأبعاد الإجرائية window.TEARDOWN_BUILD(THREE, kit)."""
    raw = str(content or "").strip()
    if not raw:
        return ""
    m_fence = re.search(r"```(?:js|javascript|ts)?\s*\n(.*?)\n```", raw, flags=re.DOTALL | re.IGNORECASE)
    cand = m_fence.group(1).strip() if m_fence else raw
    # إزالة سياج كود مفتوح في البداية أو النهاية إن لم يُغلق
    cand = re.sub(r"^```(?:js|javascript|ts)?\s*\n", "", cand, flags=re.IGNORECASE)
    cand = re.sub(r"\n?```\s*$", "", cand)
    m_script = re.search(
        r"<script[^>]*id=['\"]teardown-custom-build['\"][^>]*>(.*?)</script>",
        cand,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if m_script:
        cand = m_script.group(1).strip()
    if "TEARDOWN_BUILD" not in cand:
        return ""
    m_fn = re.search(r"\bfunction\s+TEARDOWN_BUILD\s*\(", cand)
    idx_win = cand.find("window.TEARDOWN_BUILD")
    if idx_win >= 0:
        cand = cand[idx_win:]
    elif m_fn:
        cand = "window.TEARDOWN_BUILD = function(" + cand[m_fn.end() :]
    else:
        idx = cand.find("TEARDOWN_BUILD")
        if idx >= 0:
            cand = "window." + cand[idx:]
    cand = _slice_balanced_js_function(cand.strip())
    # فحص أمني على الكود الفعلي (مع تجاهل التعليقات السطرية // حتى لا يُرفض تعليق توضيحي)
    code_no_line_comments = re.sub(r"(?m)//[^\n]*$", "", cand)
    if _TEARDOWN_FORBIDDEN_JS_RE.search(code_no_line_comments):
        return ""
    return cand.replace("</", "<\\/")


def _extract_teardown_spec_json(content: str, fallback_sima: Optional[Dict[str, Any]] = None) -> str:
    """استخلاص وتحقق JSON مواصفات محاكي التفكيك ثلاثي الأبعاد مع حماية آمنة داخل وسم script."""
    raw = str(content or "").strip()
    # إزالة أسوار الكود (```json ... ```) أو وسم <script> إن وُجد
    m_fence = re.search(r"```(?:json|js|javascript)?\s*\n(.*?)\n```", raw, flags=re.DOTALL | re.IGNORECASE)
    if m_fence:
        raw = m_fence.group(1).strip()
    m_script = re.search(r"<script[^>]*id=['\"]teardown-spec['\"][^>]*>(.*?)</script>", raw, flags=re.DOTALL | re.IGNORECASE)
    if m_script:
        raw = m_script.group(1).strip()

    parsed: Optional[Dict[str, Any]] = None
    candidates = [raw]
    i0 = raw.find("{")
    i1 = raw.rfind("}")
    if i0 != -1 and i1 > i0:
        candidates.append(raw[i0 : i1 + 1])

    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict) and (obj.get("parts") or obj.get("subsystems")):
                parsed = obj
                break
        except Exception:
            # إزالة الفواصل الزائدة قبل الإغلاق إن أخطأ النموذج فيها
            try:
                fixed = re.sub(r",\s*([}\]])", r"\1", cand)
                obj = json.loads(fixed)
                if isinstance(obj, dict) and (obj.get("parts") or obj.get("subsystems")):
                    parsed = obj
                    break
            except Exception:
                continue

    if parsed is None:
        # العودة الآمنة لنموذج المحرك التفاعلي المدمج بدل إظهار شاشة فارغة
        fb_raw = str((fallback_sima or {}).get("demo_sample") or "").strip()
        try:
            fb_obj = json.loads(fb_raw) if fb_raw else {}
            if isinstance(fb_obj, dict) and fb_obj.get("parts"):
                parsed = fb_obj
        except Exception:
            parsed = None
    if parsed is None:
        parsed = {
            "title": "محاكي تفكيك ثلاثي الأبعاد",
            "subtitle": "عرض تفاعلي محلي بمكتبة three.min.js",
            "subsystems": [{"id": "core", "name_ar": "المحور الرئيسي", "role_ar": "المكوّن الدوار", "detail_ar": "آلية دوارة تفاعلية.", "explode": [0, 0, 0]}],
            "parts": [{"subsystem": "core", "type": "gear", "size": [1.4, 0.35, 0.3, 18], "pos": [0, 0, 0], "color": "#c84b31", "motion": {"type": "rotate_z", "speed": 1.8}}],
            "gauges": [{"label_ar": "السرعة", "unit_ar": "دورة/د", "base": 1200, "amp": 40, "freq": 1.5, "decimals": 0}],
        }
    return json.dumps(parsed, ensure_ascii=False).replace("</", "<\\/")


def render_sima_html(
    sima: Dict[str, Any],
    content: str,
    title: str = "",
    subtitle: str = "",
    initial_theme: str = "",
    bg_image_src: str = "",
) -> str:
    """حقن مخرج النموذج داخل قالب HTML المستقل الخاص بالسمة (أو إرجاع HTML الكامل كما هو)."""
    cleaned = _strip_code_fences(content)
    if re.search(r"^\s*(?:<!doctype\s+html|<html\b)", cleaned, flags=re.IGNORECASE):
        doc = _ensure_complete_standalone_html(cleaned)
        doc = _localize_three_js_in_html(doc)
        return _apply_sima_background_to_html(doc, sima, bg_image_src=bg_image_src)

    safe_title = html.escape(str(title or sima.get("name") or "مخرج المغني التفاعلي").strip())
    safe_sub = html.escape(str(subtitle or sima.get("description") or "").strip())
    safe_sima = html.escape(str(sima.get("name") or "سمة المغني").strip())
    safe_theme = html.escape(str(initial_theme or "ocean-depths").strip())
    today = datetime.now().strftime("%Y-%m-%d")

    if is_seecode_sima(sima):
        return render_seecode_html(sima, content, title=title or sima.get("name", ""), subtitle=subtitle)

    if is_teardown_3d_sima(sima):
        tpl = str(sima.get("template_html") or "").strip() or TEARDOWN_3D_TEMPLATE
        build_js = _extract_teardown_build_js(content)
        if build_js:
            spec_json = "{}"
        else:
            # محاولة قراءة JSON أولًا (للتوافق الكامل مع المواصفات التصريحية)؛ وإلا العودة للنموذج الافتراضي المدمج
            raw_json_try = _extract_teardown_spec_json(content, fallback_sima=None)
            is_valid_user_json = '"parts":' in raw_json_try and '"محاكي تفكيك ثلاثي الأبعاد"' not in raw_json_try
            if is_valid_user_json:
                spec_json = raw_json_try
                build_js = ""
            else:
                fb_js = _extract_teardown_build_js(str((sima or {}).get("demo_sample") or ""))
                if fb_js:
                    build_js = fb_js
                    spec_json = "{}"
                else:
                    spec_json = _extract_teardown_spec_json(content, fallback_sima=sima)
                    build_js = ""
        rendered = (
            tpl.replace("{{TITLE}}", safe_title)
            .replace("{{SUBTITLE}}", safe_sub)
            .replace("{{SIMA_NAME}}", safe_sima)
            .replace("{{DATE}}", today)
            .replace("{{TEARDOWN_BUILD_JS}}", build_js)
            .replace("{{TEARDOWN_SPEC_JSON}}", spec_json)
        )
        return _localize_three_js_in_html(rendered)

    body_html = _light_md_to_html(cleaned)
    custom_tpl = str(sima.get("template_html") or "").strip()
    if custom_tpl:
        tpl = custom_tpl
    elif is_theme_factory_sima(sima):
        tpl = THEME_FACTORY_TEMPLATE
    elif (
        str(sima.get("id") or "") in {"scholarly-interactive-html", "arud-prosody-studio"}
        or 'class="verse"' in body_html
        or "class='verse'" in body_html
        or 'class="lex"' in body_html
    ):
        tpl = SCHOLARLY_INTERACTIVE_TEMPLATE
    else:
        tpl = UNIVERSAL_SIMA_TEMPLATE
    rendered = (
        tpl.replace("{{TITLE}}", safe_title)
        .replace("{{SUBTITLE}}", safe_sub)
        .replace("{{SIMA_NAME}}", safe_sima)
        .replace("{{INITIAL_THEME}}", safe_theme)
        .replace("{{DATE}}", today)
        .replace("{{CONTENT}}", body_html)
    )
    return _apply_sima_background_to_html(rendered, sima, bg_image_src=bg_image_src)


def merge_owner_simat(saved_items: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """دمج السمات الأساسية المدمجة مع سمات المستخدم المحفوظة دون فقدان تعديلاته."""
    by_id: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    for b in BUILTIN_SIMAT:
        copy_b = dict(b)
        by_id[copy_b["id"]] = copy_b
        order.append(copy_b["id"])
    for item in (saved_items or []):
        if not isinstance(item, dict):
            continue
        sid = str(item.get("id") or item.get("slug") or "").strip()
        if not sid:
            continue
        if sid in by_id:
            # يحفظ تفعيل/تعطيل المستخدم وتعديلاته، مع إبقاء القالب الأساسي إذا خلا
            merged = {**by_id[sid], **item}
            if not merged.get("template_html") and by_id[sid].get("template_html"):
                merged["template_html"] = by_id[sid]["template_html"]
            if not merged.get("demo_sample") and by_id[sid].get("demo_sample"):
                merged["demo_sample"] = by_id[sid]["demo_sample"]
            merged["builtin"] = True
            by_id[sid] = merged
        else:
            item_copy = dict(item)
            item_copy.setdefault("builtin", False)
            item_copy.setdefault("enabled", True)
            by_id[sid] = item_copy
            order.append(sid)
    return [by_id[k] for k in order]


def resolve_active_simat(
    all_simat: List[Dict[str, Any]],
    active_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """استرجاع السمات المفعّلة المطابقة للمعرّفات المطلوبة بترتيب اختيار المستخدم."""
    wanted = [str(x).strip() for x in (active_ids or []) if str(x).strip()]
    if not wanted:
        return []
    by_id = {str(s.get("id") or s.get("slug")): s for s in (all_simat or []) if s.get("enabled", True)}
    return [by_id[w] for w in wanted if w in by_id]


_SIMAT_TRANSFORM_RE = re.compile(
    r"(?:رتب|رتّب|نسق|نسّق|طبق|طبّق|أخرج|اخرج|إخراج|اخراج|حول|حوّل|اعرض|عرض|"
    r"سمة|السمة|السمات|المهارة|تفاعلي|html|pdf|pptx|png|شرائح|بوربوينت|صورة|بوستر|ملف|"
    r"عروض|تقطيع|معاني|بطاقات|أطلس|ملون|ملوّن|صفحة|البحث\s*السابق|هذا\s*البحث|نفس\s*البحث|البحث|الإجابة|النتيجة)",
    re.IGNORECASE,
)
_SIMAT_FORCE_NEW_RESEARCH_RE = re.compile(
    r"(?:ابحث\s+من\s+جديد|أعد\s+البحث\s+في\s+الشاملة|بحث\s+جديد\s+عن|استخرج\s+من\s+الشاملة\s+عن)",
    re.IGNORECASE,
)


def is_simat_transform_request(
    last_user_msg: str,
    prior_assistant_text: str,
    picked_simat: List[Dict[str, Any]],
) -> bool:
    """تحديد ما إذا كان طلب المستخدم مع «سمة» نشطة يهدف إلى إعادة إخراج/ترتيب
    البحث أو الإجابة السابقة وفق السمة دون إعادة تشغيل فريق البحث من جديد."""
    if not picked_simat or len((prior_assistant_text or "").strip()) < 200:
        return False
    q = (last_user_msg or "").strip()
    if not q:
        return True
    if _SIMAT_FORCE_NEW_RESEARCH_RE.search(q):
        return False
    has_visual_sima = any(is_visual_sima_mode(s.get("output_mode")) for s in picked_simat)
    if _SIMAT_TRANSFORM_RE.search(q):
        return True
    if has_visual_sima and len(q) <= 220:
        return True
    return False


def build_simat_prompt_injection(
    all_simat: List[Dict[str, Any]],
    active_ids: Optional[List[str]] = None,
) -> str:
    """بناء كتلة الحقن التدريجي (Progressive Disclosure) للمحادثات والأبحاث:
    - إذا اختار المستخدم سمات محددة في شريط الإرسال، تُحقن تعليماتها الكاملة فقط.
    - وإلا لا يُثقَل السياق بتفاصيل غير مطلوبة."""
    picked = resolve_active_simat(all_simat, active_ids)
    if not picked:
        return ""
    parts = ["[سمات المغني المفعّلة لهذا الطلب — التزم بتوجيهاتها بدقة:]"]
    for s in picked:
        parts.append(
            f"\n### السمة: {s.get('name', '')} ({s.get('slug', s.get('id', ''))})\n"
            f"{str(s.get('instructions') or '').strip()}"
        )
    return "\n".join(parts)


# =============================================================================
# 7) مهندس السمات بالذكاء الاصطناعي (Simat Architect)
# =============================================================================

SIMA_ARCHITECT_SYSTEM_PROMPT = """أنت «مهندس السمات» الذكي داخل تطبيق «المغني» للبحث العلمي الشرعي والأدبي.
مهمتك مساعدة المستخدم في تصميم وبناء **سمة متكاملة** (متوافقة مع معيار `SKILL.md`) انطلاقًا من وصفه العربي العادي، أو تعديل مسودة سمة قائمة وفق ملاحظاته.

### أنماط الإخراج المدعومة في المغني (`output_mode`):
1. **`interactive_html` (صفحة HTML عربية تفاعلية مستقلة بلا إنترنت):**
   - **الخيار الافتراضي القياسي (اترك `template_html` فارغًا `""`):** عندما يلائم قالب المغني التفاعلي القياسي فكرة المستخدم، اترك `template_html` فارغًا ووجّه في `instructions` لاستخدام وسومه الجاهزة:
     * عناوين `<h2>` و`<h3>` (تُبنى منها قائمة فهرس جانبية تلقائيًا) وفقرات `<p>`.
     * معاني الكلمات المنبثقة: `<span class="lex" data-root="الجذر" data-meaning="المعنى" data-src="المصدر">الكلمة</span>`
     * التقطيع العروضي التفاعلي: `<div class="verse" data-bahr="البحر" data-kitaba="الكتابة العروضية" data-taqti="التفعيلات" data-pattern="/0/0 ..." data-notes="ملاحظة">صدر *** عجز</div>`
     * الصناديق الملوّنة: `<div class="ayah-box">` و`<div class="hadith-box">` و`<div class="benefit-box">` و`<div class="ikhtilaf-box">`
     * الإحالات المنبثقة: `<span class="ref-chip" data-book="الكتاب" data-loc="الجزء والصفحة" data-note="الشاهد">الكتاب</span>`
   - **الخيار المخصّص (اكتب `template_html` كاملًا):** عندما يطلب المستخدم شكلًا بصريًا أو تفاعلًا خاصًا غير موجود في القالب القياسي:
     * اكتب في `template_html` صفحة HTML عربية `dir="rtl"` كاملة مستقلة بـ `<style>` و`<script>` داخليين، تحتوي بالضبط على المتغيرات: `{{TITLE}}` و`{{SUBTITLE}}` و`{{SIMA_NAME}}` و`{{DATE}}` و`{{CONTENT}}`.
     * يُسمح بتضمين خطوط Google Fonts عبر `<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Almarai:wght@400;700;800&family=Amiri:wght@400;700&display=swap">`.
     * **ضوابط أمنية إلزامية (لا تخالفها أبدًا):** ممنوع استيراد أي سكربت خارجي `<script src="http...">`، وممنوع `document.cookie` أو `window.parent` أو `top.location` أو `eval(` أو `new Function(`.
2. **`pdf` (ملف PDF طباعي احترافي):**
   - اضبط `output_mode` على `"pdf"` واكتب `template_html` طباعيًا عربيًا فاخرًا مهيّأً للتصدير المباشر إلى PDF عبر `@page { size: A4; margin: 14mm; }` و`-webkit-print-color-adjust: exact; print-color-adjust: exact;` و`break-inside: avoid;`، مع ترويسة وتذييل وبطاقات وجداول منسّقة لا تنقطع عند فواصل الصفحات.
3. **`pptx` (عرض تقديمي PowerPoint — شرائح 16:9):**
   - اضبط `output_mode` على `"pptx"` واكتب `template_html` مخصّصًا لعرض شرائح، حيث توضع كل شريحة داخل `<section class="sima-slide" data-slide-title="عنوان الشريحة">` بأبعاد `width: 1280px; height: 720px; position: relative; overflow: hidden;`، ويحرص في `instructions` و`demo_sample` على تقسيم المحتوى إلى شرائح واضحة ومنسّقة (غلاف + شرائح محتوى مركزة + خلاصة) لتُحوَّل تلقائيًا إلى ملف `.pptx` حقيقي.
4. **`png` (صورة PNG عالية الدقة — بطاقة / إنفوجرافيك / بوستر):**
   - اضبط `output_mode` على `"png"` واكتب `template_html` يضع التصميم داخل حاوية واحدة واضحة `<div class="sima-png-canvas">` بأبعاد مضبوطة (`width: 1080px` للبطاقات الطولية 9:16 أو المربعة 1:1، أو `1440px` للأفقية 16:9) متمركزة في الصفحة بلا فراغات زائدة حتى تُلتقط تلقائيًا كصورة `.png` عالية الدقة.
5. **`prompt_guide` (توجيه منهجي للنموذج دون صفحة HTML):**
   - عندما يطلب المستخدم أسلوب تحرير أو تلخيص أو تدقيق أو بناء خطة بحثية نصية فقط، اضبط `output_mode` على `"prompt_guide"` واترك `template_html` فارغًا `""`.

### خيارات صورة الخلفية المدمجة في محرك المغني:
- **عندما يرفع المستخدم صورة خلفية مخصّصة (`background_mode = upload`):**
  * ضع المتغير الحرفي `{{BG_IMAGE_URL}}` في `template_html` داخل الخلفية، مثل:
    `background-image: linear-gradient(180deg, rgba(15,23,42,0.72), rgba(15,23,42,0.82)), url('{{BG_IMAGE_URL}}'); background-size: cover; background-position: center;`
  * حافظ على طبقة تباين شفافة مريحة للقراءة العربية فوق الخلفية، وسيتولّى محرك المغني حقن الصورة المرفوعة تلقائيًا!
- **عندما يختار المستخدم توليد صورة خلفية بنموذج توليد الصور (`background_mode = ai`):**
  * لا تطلب من المستخدم لصق رابط يدويًا! بل استخدم آلية الإدراج التلقائي المدمجة:
    1. في `template_html` ضع المتغير `{{AI_IMAGE_URL}}` في الخلفية أو الصورة، مثل: `background-image: url('{{AI_IMAGE_URL}}');` وفوقه طبقة لونية متدرجة `linear-gradient(...)` عند الحاجة.
    2. في `instructions` (وفي `demo_sample` كذلك!) اطلب من النموذج أن يبدأ مخرجه بهذا التوجيه الحرفي:
       `<!-- AI_IMAGE: aspect=9:16 | prompt=وصف بصري إنجليزي دقيق ومناسب لموضوع المحتوى بدون أي نص أو حروف -->`
       (يمكن تغيير `aspect` إلى `9:16` للبطاقات الطولية وحالات الواتساب، أو `16:9` للعروض الأفقية وشرائح PPTX، أو `1:1` للبطاقات المربعة).
    3. أو استخدم `data-ai-bg="وصف بصري..." data-ai-aspect="9:16"` على أي عنصر `<div>`، أو `<img data-ai-image="وصف بصري..." data-ai-aspect="16:9">` وسيتولى محرك المغني تلقائيًا استدعاء نموذج الصور المختار وحقن الصورة داخل المخرج النهائي!

### بنية `instructions` المثالية (محتوى `SKILL.md` المنهجي):
اكتب تعليمات عربية دقيقة ومباشرة من 4 أقسام واضحة:
1. الدور والمهمة.
2. خطوات وبنية الإخراج (والوسوم المطلوبة بدقة مع صفاتها `data-*` إن كان الإخراج بصريًا).
3. الضوابط والممنوعات (مثل حفظ التوثيق وعدم المقدمات الإنشائية).
4. مثال قصير واضح للشكل المتوقع.

### صيغة الإجابة الإلزامية:
أجب دائمًا بكائن JSON صالح داخل كتلة ```json ... ``` (ولا تكتب خارجه إلا ما يلزم) بهذا الشكل بالضبط:
```json
{
  "assistant_message": "رسالة عربية موجزة وودودة تشرح للمستخدم ما بنيته أو عدّلته في السمة، وتقترح تعديلًا اختياريًا إن أحب.",
  "draft": {
    "name": "اسم عربي واضح وجذاب للسمة",
    "slug": "short-english-slug",
    "icon": "إيموجي واحد",
    "category": "interactive_html",
    "output_mode": "interactive_html",
    "description": "وصف مختصر من سطرين يوضح متى تُستخدم السمة وماذا تُخرج",
    "tags": ["وسم1", "وسم2", "وسم3"],
    "instructions": "محتوى SKILL.md المنهجي الكامل والواضح...",
    "template_html": "",
    "demo_title": "عنوان عينة تجريبية واقعية",
    "demo_subtitle": "وصف قصير للعينة التجريبية",
    "demo_sample": "عينة HTML دلالية غنية وواقعية تطابق تمامًا الوسوم المذكورة في instructions حتى يراها المستخدم فورًا في المعاينة التفاعلية"
  }
}
```
احرص أن تكون `demo_sample` غنية وواقعية وتراثية/علمية وتعمل فورًا مع `template_html` (أو القالب القياسي إذا تُرك فارغًا)."""


def build_sima_architect_messages(
    prompt: str,
    history: Optional[List[Dict[str, Any]]] = None,
    current_draft: Optional[Dict[str, Any]] = None,
    mode_hint: str = "",
    background_config: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """بناء قائمة الرسائل لمهندس السمات (يدعم الإنشاء من الصفر والتعديل الحواري المتدرّج + أنماط PDF/PPTX/PNG + خيارات الخلفية)."""
    messages: List[Dict[str, str]] = [{"role": "system", "content": SIMA_ARCHITECT_SYSTEM_PROMPT}]
    for item in (history or [])[-14:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        if role not in ("user", "assistant"):
            continue
        content = str(item.get("content") or "").strip()
        if content:
            messages.append({"role": role, "content": content[:6000]})

    user_parts: List[str] = []
    if current_draft and isinstance(current_draft, dict):
        compact_draft = {
            "name": str(current_draft.get("name") or "")[:120],
            "icon": str(current_draft.get("icon") or "✨")[:6],
            "category": str(current_draft.get("category") or "interactive_html"),
            "output_mode": str(current_draft.get("output_mode") or "interactive_html"),
            "description": str(current_draft.get("description") or "")[:400],
            "tags": current_draft.get("tags") or [],
            "instructions": str(current_draft.get("instructions") or "")[:4500],
            "has_custom_template": bool(str(current_draft.get("template_html") or "").strip()),
        }
        tpl_snip = str(current_draft.get("template_html") or "").strip()
        if tpl_snip:
            compact_draft["template_html"] = tpl_snip[:8000]
        if any(compact_draft.get(k) for k in ("name", "instructions", "description", "template_html")):
            user_parts.append(
                "المسودة الحالية للسمة (عدّل عليها وطوّرها وفق الطلب مع الإبقاء على الجيد منها):\n"
                + json.dumps(compact_draft, ensure_ascii=False)
            )

    hint = str(mode_hint or "").strip().lower()
    if hint in _VALID_SIMA_MODES:
        mode_guidance = {
            "pdf": "التزم بضبط `output_mode` على `\"pdf\"` وتصميم قالب طباعي A4 جاهز للتحويل المباشر إلى ملف PDF احترافي.",
            "pptx": "التزم بضبط `output_mode` على `\"pptx\"` وتصميم شرائح 16:9 منظمة داخل `<section class=\"sima-slide\" data-slide-title=\"...\">` جاهزة للتصدير إلى ملف PowerPoint (.pptx).",
            "png": "التزم بضبط `output_mode` على `\"png\"` وتصميم لوحة/بطاقة بصرية متكاملة داخل `<div class=\"sima-png-canvas\">` جاهزة للتصدير المباشر كصورة PNG عالية الدقة.",
            "interactive_html": "التزم بضبط `output_mode` على `\"interactive_html\"`.",
            "prompt_guide": "التزم بضبط `output_mode` على `\"prompt_guide\"` دون قالب HTML.",
        }.get(hint, "")
        user_parts.append(f"تفضيل المستخدم لنمط الإخراج المفضّل: `{hint}` ({sima_output_mode_label(hint)}). {mode_guidance}")

    bg = normalize_sima_background(background_config or current_draft)
    if bg["background_mode"] == "upload" and bg["background_image_url"]:
        user_parts.append(
            "تفضيل المستخدم لصورة الخلفية: **رفع صورة خلفية مخصّصة**.\n"
            "- استخدم المتغير الحرفي `{{BG_IMAGE_URL}}` في `template_html` لخلفية الصفحة/البطاقة/الشرائح مع طبقة تباين شفافة أنيقة تضمن وضوح النص العربي.\n"
            "- لا تستخدم `<!-- AI_IMAGE: ... -->` لأن الخلفية مرفوعة من المستخدم بالفعل."
        )
    elif bg["background_mode"] == "ai":
        asp = _default_aspect_for_mode(hint or "interactive_html", bg["background_aspect"])
        model_label = bg["background_image_model"] or "نموذج الصور المختار"
        hint_prompt = bg["background_image_prompt"]
        user_parts.append(
            f"تفضيل المستخدم لصورة الخلفية: **توليد صورة خلفية تلقائيًا بنموذج توليد الصور ({model_label})** بنسبة أبعاد `{asp}`.\n"
            + (f"- وصف الخلفية المطلوب من المستخدم: {hint_prompt}\n" if hint_prompt else "")
            + "- استخدم `{{AI_IMAGE_URL}}` في `template_html` مع طبقة تباين متدرجة لوضوح النص العربي، وأدرج التوجيه الحرفي "
            + f"`<!-- AI_IMAGE: aspect={asp} | prompt=... -->` في كل من `instructions` و`demo_sample`."
        )

    user_parts.append(f"طلب المستخدم:\n{str(prompt or '').strip()[:6000]}")
    messages.append({"role": "user", "content": "\n\n".join(user_parts)})
    return messages


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    raw = str(raw_text or "").strip()
    if not raw:
        return {}
    candidates: List[str] = []
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", raw, flags=re.IGNORECASE):
        candidates.append(m.group(1).strip())
    candidates.append(raw)
    for cand in candidates:
        s, e = cand.find("{"), cand.rfind("}")
        if s < 0 or e <= s:
            continue
        chunk = cand[s:e + 1]
        try:
            obj = json.loads(chunk)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _salvage_json_string_field(raw: str, key: str) -> str:
    """استخلاص قيمة حقل نصي من JSON مقطوع أو مختل الصياغة دون تسريب الكود الخام."""
    m = re.search(rf'"{re.escape(key)}"\s*:\s*"((?:\\.|[^"\\])*)"', raw, flags=re.DOTALL)
    if not m:
        return ""
    try:
        return json.loads('"' + m.group(1) + '"')
    except Exception:
        return m.group(1).replace("\\n", "\n").replace('\\"', '"')


def _salvage_architect_fields(raw_text: str) -> Dict[str, Any]:
    """إنقاذ حقول مهندس السمات إذا أخرج النموذج JSON مقطوعًا بسبب حد التوكنات أو خطأ تنسيق طفيف."""
    raw = str(raw_text or "")
    out: Dict[str, Any] = {}
    for k in (
        "assistant_message", "name", "slug", "icon", "category", "output_mode",
        "description", "instructions", "template_html", "demo_title", "demo_subtitle", "demo_sample",
    ):
        val = _salvage_json_string_field(raw, k)
        if val:
            out[k] = val
    return out


def parse_sima_architect_response(
    raw_text: str,
    fallback_draft: Optional[Dict[str, Any]] = None,
    mode_hint: str = "",
    background_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """تحليل رد «مهندس السمات» وتطبيع حقول السمة وفحصها أمنيًا تلقائيًا."""
    obj = _extract_json_object(raw_text)
    assistant_message = ""
    raw_draft: Dict[str, Any] = {}

    if obj:
        assistant_message = str(obj.get("assistant_message") or obj.get("reply") or obj.get("message") or "").strip()
        if isinstance(obj.get("draft"), dict):
            raw_draft = dict(obj["draft"])
        elif obj.get("name") or obj.get("instructions"):
            raw_draft = dict(obj)
    else:
        raw_str = str(raw_text or "").strip()
        looks_like_json = bool(
            re.match(r"^(?:```(?:json)?\s*)?\{", raw_str, flags=re.I)
            or '"assistant_message"' in raw_str
            or '"template_html"' in raw_str
        )
        if looks_like_json:
            salvaged = _salvage_architect_fields(raw_str)
            if salvaged.get("name") or salvaged.get("instructions"):
                assistant_message = str(salvaged.pop("assistant_message", "") or "").strip()
                raw_draft = salvaged
                if not assistant_message:
                    assistant_message = "تم استخلاص مسودة السمة (كان رد النموذج مقطوعًا جزئيًا؛ راجع التعليمات والقالب قبل الحفظ)."
        else:
            # مسار احتياطي إذا أرجع النموذج SKILL.md نصيًا بدل JSON
            parsed_md = parse_skill_md(raw_str)
            if parsed_md.get("instructions"):
                raw_draft = parsed_md
                assistant_message = "تم توليد مسودة السمة بنجاح ويمكنك معاينتها أو تعديلها قبل الحفظ."

    base = dict(fallback_draft or {}) if isinstance(fallback_draft, dict) else {}
    merged = {**base, **{k: v for k, v in raw_draft.items() if v is not None}}

    name = str(merged.get("name") or "").strip()[:120]
    instructions = str(merged.get("instructions") or "").strip()
    hint_clean = str(mode_hint or "").strip().lower()
    output_mode = str(merged.get("output_mode") or "").strip().lower()
    if hint_clean in _VALID_SIMA_MODES:
        output_mode = hint_clean
    elif output_mode not in _VALID_SIMA_MODES:
        output_mode = "interactive_html"
    default_cat = "interactive_html" if is_visual_sima_mode(output_mode) else "custom"
    category = str(merged.get("category") or default_cat).strip()
    if category not in _VALID_SIMA_CATEGORIES:
        category = default_cat

    bg_norm = normalize_sima_background(background_config if background_config is not None else merged)

    raw_tags = merged.get("tags")
    if isinstance(raw_tags, str):
        tags = [t.strip() for t in re.split(r"[,،]", raw_tags) if t.strip()][:8]
    elif isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if str(t).strip()][:8]
    else:
        tags = []

    slug_src = str(merged.get("slug") or merged.get("id") or name or "custom-sima").strip().lower()
    slug = re.sub(r"[^a-z0-9\u0600-\u06ff_-]+", "-", slug_src).strip("-") or f"sima-{int(time.time())}"
    template_html = str(merged.get("template_html") or "").strip()
    # إذا كتب النموذج قالبًا ناقصًا بلا {{CONTENT}} نحفظه فقط إذا كان HTML كاملًا وإلا نعود للقالب القياسي
    if template_html and "{{CONTENT}}" not in template_html and not re.search(r"<body\b", template_html, flags=re.I):
        template_html = ""

    draft = {
        "id": str(base.get("id") or slug),
        "slug": slug,
        "name": name,
        "icon": str(merged.get("icon") or "✨").strip()[:6] or "✨",
        "category": category,
        "output_mode": output_mode,
        "description": str(merged.get("description") or "").strip()[:400],
        "tags": tags,
        "instructions": instructions,
        "template_html": template_html,
        "demo_title": str(merged.get("demo_title") or name or "معاينة السمة").strip()[:160],
        "demo_subtitle": str(merged.get("demo_subtitle") or merged.get("description") or "").strip()[:240],
        "demo_sample": str(merged.get("demo_sample") or "").strip(),
        "source_url": str(merged.get("source_url") or ""),
        "author": str(merged.get("author") or "مهندس السمات — المغني"),
        "version": str(merged.get("version") or "1.0.0"),
        "background_mode": bg_norm["background_mode"],
        "background_image_url": bg_norm["background_image_url"],
        "background_image_model": bg_norm["background_image_model"],
        "background_image_prompt": bg_norm["background_image_prompt"],
        "background_aspect": bg_norm["background_aspect"],
        "enabled": True,
    }

    safety = scan_sima_safety(draft["instructions"], draft["template_html"])
    if not assistant_message:
        if draft["name"] and draft["instructions"]:
            assistant_message = f"تم تصميم مسودة السمة «{draft['name']}» مع تعليمات SKILL.md وعينة جاهزة للمعاينة."
        else:
            assistant_message = str(raw_text or "").strip()[:1200]

    return {
        "assistant_message": assistant_message,
        "draft": draft,
        "has_draft": bool(draft["name"] and draft["instructions"]),
        "safety": safety,
    }


# =============================================================================
# 8) توليد وحقن الصور التلقائي داخل مخرجات «سمات» (Auto AI Image Hydration)
# =============================================================================

SIMA_ASPECT_SIZES: Dict[str, str] = {
    "9:16": "1024x1536",
    "16:9": "1536x1024",
    "1:1": "1024x1024",
}

_AI_IMAGE_COMMENT_RE = re.compile(
    r"<!--\s*AI_(?:BG_)?IMAGE\s*:\s*([\s\S]*?)-->",
    flags=re.IGNORECASE,
)
_AI_IMAGE_META_RE = re.compile(
    r"<meta\b[^>]*name\s*=\s*['\"]ai-(?:bg-)?image-prompt['\"][^>]*>",
    flags=re.IGNORECASE,
)
_AI_PLACEHOLDER_RE = re.compile(r"\{\{\s*AI_(?:BG_)?IMAGE(?:_URL)?\s*\}\}", flags=re.IGNORECASE)
_DATA_AI_BG_TAG_RE = re.compile(
    r"<([a-zA-Z][a-zA-Z0-9-]*)\b([^>]*?\bdata-ai-bg\s*=\s*(['\"])([\s\S]*?)\3[^>]*)>",
    flags=re.IGNORECASE,
)
_DATA_AI_IMG_TAG_RE = re.compile(
    r"<img\b([^>]*?\bdata-ai-image\s*=\s*(['\"])([\s\S]*?)\2[^>]*)>",
    flags=re.IGNORECASE,
)


def _infer_sima_aspect(aspect_hint: str = "", prompt: str = "", html_text: str = "") -> str:
    h = (aspect_hint or "").strip()
    if h in SIMA_ASPECT_SIZES:
        return h
    if h in ("vertical", "portrait", "story", "9/16"):
        return "9:16"
    if h in ("landscape", "wide", "16/9"):
        return "16:9"
    if h in ("square", "1/1"):
        return "1:1"
    combined = f"{prompt} {html_text[:1500]}".lower()
    if any(k in combined for k in ("9:16", "9 / 16", "9/16", "portrait", "vertical", "whatsapp", "واتساب", "طولية", "story")):
        return "9:16"
    if any(k in combined for k in ("1:1", "1 / 1", "1/1", "square", "مربع")):
        return "1:1"
    return "16:9"


def _parse_ai_directive_body(body: str, html_text: str = "") -> Tuple[str, str]:
    """استخلاص (prompt, aspect) من توجيه مثل: aspect=9:16 | prompt=..."""
    raw = (body or "").strip()
    aspect = ""
    prompt = raw
    m_asp = re.search(r"\baspect\s*=\s*([0-9:/a-zA-Z]+)", raw, flags=re.IGNORECASE)
    if m_asp:
        aspect = m_asp.group(1).strip()
    m_pr = re.search(r"\bprompt\s*=\s*([\s\S]+)$", raw, flags=re.IGNORECASE)
    if m_pr:
        prompt = m_pr.group(1).strip()
    else:
        prompt = re.sub(r"\baspect\s*=\s*[0-9:/a-zA-Z]+\s*\|?", "", raw, flags=re.IGNORECASE).strip(" |")
    prompt = prompt.strip().strip('"').strip("'")
    return prompt, _infer_sima_aspect(aspect, prompt, html_text)


_TEARDOWN_SPEC_TAG_RE = re.compile(
    r"(<script\b[^>]*id\s*=\s*['\"]teardown-spec['\"][^>]*>)([\s\S]*?)(</script>)",
    flags=re.IGNORECASE,
)


def has_sima_image_directives(html_text: str) -> bool:
    """التحقق سريعًا إن كان الـ HTML يحتوي على توجيهات أو متغيرات لتوليد صورة تلقائيًا (بما في ذلك طبقات التشريح الواقعي في Teardown 3D)."""
    s = html_text or ""
    if (
        _AI_PLACEHOLDER_RE.search(s)
        or _AI_IMAGE_COMMENT_RE.search(s)
        or _AI_IMAGE_META_RE.search(s)
        or _DATA_AI_BG_TAG_RE.search(s)
        or _DATA_AI_IMG_TAG_RE.search(s)
    ):
        return True
    if "teardown-spec" in s and '"image_prompt"' in s:
        return True
    return False


def _enhance_sima_image_prompt(prompt: str, aspect: str) -> str:
    p = re.sub(r"\s+", " ", (prompt or "").strip())
    if not p:
        p = "Serene warm Islamic geometric architectural background, subtle golden ambient light, refined atmospheric depth"
    if not re.search(r"no\s+text|without\s+text|بلا\s+نص|بدون\s+نص", p, flags=re.I):
        framing = "vertical 9:16 portrait composition" if aspect == "9:16" else ("square 1:1 composition" if aspect == "1:1" else "wide 16:9 landscape composition")
        p = f"{p}. {framing}, refined atmospheric background suitable for text overlay, absolutely no text, no letters, no words, no watermark."
    return p[:1200]


def hydrate_sima_images(
    html_text: str,
    generate_fn,
    max_images: int = 3,
) -> Tuple[str, List[Dict[str, Any]]]:
    """تنفيذ توجيهات الصور داخل HTML الناتج عن أي سمة واستدعاء نموذج الصور المحدد تلقائيًا.

    generate_fn(prompt: str, aspect: str, size: str) -> Optional[Dict[str, Any]]
    يجب أن يرجع قاموسًا يحوي {"src": "data:image/png;base64,..." أو رابط، "file_url": ..., "model": ...}.
    """
    out = str(html_text or "")
    if not out or not has_sima_image_directives(out):
        return out, []

    generated_records: List[Dict[str, Any]] = []
    cache: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def _run_one(prompt: str, aspect: str) -> Optional[Dict[str, Any]]:
        clean_aspect = _infer_sima_aspect(aspect, prompt, out)
        enhanced = _enhance_sima_image_prompt(prompt, clean_aspect)
        key = (enhanced, clean_aspect)
        if key in cache:
            return cache[key]
        if len(generated_records) >= max_images:
            return None
        size = SIMA_ASPECT_SIZES.get(clean_aspect, "1536x1024")
        res = generate_fn(enhanced, clean_aspect, size)
        if not isinstance(res, dict) or not res.get("src"):
            return None
        rec = {
            "src": str(res["src"]),
            "file_url": str(res.get("file_url") or ""),
            "model": str(res.get("model") or ""),
            "aspect": clean_aspect,
            "size": size,
            "prompt": enhanced,
        }
        cache[key] = rec
        generated_records.append(rec)
        return rec

    # 1) توجيهات التعليق <!-- AI_IMAGE: aspect=9:16 | prompt=... --> أو <meta name="ai-image-prompt"> مع {{AI_IMAGE_URL}}
    primary_prompt = ""
    primary_aspect = ""
    comment_match = _AI_IMAGE_COMMENT_RE.search(out)
    if comment_match:
        primary_prompt, primary_aspect = _parse_ai_directive_body(comment_match.group(1), out)
        out = _AI_IMAGE_COMMENT_RE.sub("", out)
    else:
        meta_match = _AI_IMAGE_META_RE.search(out)
        if meta_match:
            tag = meta_match.group(0)
            m_c = re.search(r"content\s*=\s*(['\"])([\s\S]*?)\1", tag, flags=re.I)
            m_a = re.search(r"data-aspect\s*=\s*(['\"])([\s\S]*?)\1", tag, flags=re.I)
            primary_prompt = (m_c.group(2) if m_c else "").strip()
            primary_aspect = _infer_sima_aspect(m_a.group(2) if m_a else "", primary_prompt, out)

    if _AI_PLACEHOLDER_RE.search(out):
        if not primary_prompt:
            m_t = re.search(r"<h1[^>]*>([\s\S]*?)</h1>|<title[^>]*>([\s\S]*?)</title>", out, flags=re.I)
            topic = re.sub(r"<[^>]+>", "", (m_t.group(1) or m_t.group(2) or "")).strip() if m_t else ""
            primary_prompt = f"Elegant serene Islamic scholarly artistic background inspired by: {topic or 'Islamic knowledge and heritage'}"
            primary_aspect = _infer_sima_aspect("", primary_prompt, out)
        rec = _run_one(primary_prompt, primary_aspect)
        if rec:
            out = _AI_PLACEHOLDER_RE.sub(lambda _m: rec["src"], out)
        else:
            out = _AI_PLACEHOLDER_RE.sub("", out)

    # 2) عناصر ذات خلفية مباشرة data-ai-bg="..."
    def _replace_bg_tag(m: re.Match) -> str:
        tag_name, attrs, _q, raw_prompt = m.group(1), m.group(2), m.group(3), m.group(4)
        m_asp = re.search(r"data-ai-aspect\s*=\s*(['\"])([^'\"]+)\1", attrs, flags=re.I)
        rec = _run_one(raw_prompt, m_asp.group(2) if m_asp else "")
        if not rec:
            return m.group(0)
        bg_css = f"background-image:url('{rec['src']}');background-size:cover;background-position:center;"
        if re.search(r"\bstyle\s*=\s*(['\"])", attrs, flags=re.I):
            new_attrs = re.sub(
                r"\bstyle\s*=\s*(['\"])([\s\S]*?)\1",
                lambda sm: f"style={sm.group(1)}{sm.group(2).rstrip(';')};{bg_css}{sm.group(1)}",
                attrs,
                count=1,
                flags=re.I,
            )
        else:
            new_attrs = f"{attrs} style=\"{bg_css}\""
        return f"<{tag_name}{new_attrs} data-ai-bg-ready=\"1\">"

    out = _DATA_AI_BG_TAG_RE.sub(_replace_bg_tag, out)

    # 3) وسوم الصور <img data-ai-image="...">
    def _replace_img_tag(m: re.Match) -> str:
        attrs, _q, raw_prompt = m.group(1), m.group(2), m.group(3)
        m_asp = re.search(r"data-ai-aspect\s*=\s*(['\"])([^'\"]+)\1", attrs, flags=re.I)
        rec = _run_one(raw_prompt, m_asp.group(2) if m_asp else "")
        if not rec:
            return m.group(0)
        if re.search(r"\bsrc\s*=\s*(['\"])", attrs, flags=re.I):
            new_attrs = re.sub(
                r"\bsrc\s*=\s*(['\"])[\s\S]*?\1",
                lambda _sm: f"src=\"{rec['src']}\"",
                attrs,
                count=1,
                flags=re.I,
            )
        else:
            new_attrs = f" src=\"{rec['src']}\"{attrs}"
        return f"<img{new_attrs} data-ai-image-ready=\"1\">"

    out = _DATA_AI_IMG_TAG_RE.sub(_replace_img_tag, out)

    # 4) طبقات الصور الواقعية/التشريحية الشفافة داخل محاكي Teardown 3D (<script id="teardown-spec">)
    m_td = _TEARDOWN_SPEC_TAG_RE.search(out)
    if m_td and '"image_prompt"' in m_td.group(2):
        try:
            td_spec = json.loads(m_td.group(2).replace("<\\/", "</"))
        except Exception:
            td_spec = None
        if isinstance(td_spec, dict) and isinstance(td_spec.get("parts"), list):
            pending_parts: List[Tuple[int, str, str, bool]] = []
            for p_idx, part in enumerate(td_spec["parts"]):
                if not isinstance(part, dict):
                    continue
                if part.get("image_url"):
                    continue
                raw_ip = str(part.get("image_prompt") or "").strip()
                if not raw_ip:
                    continue
                want_cutout = bool(part.get("cutout", True))
                # فرض خلفية بيضاء صافية ومنع النصوص للقص الشفاف النظيف
                clean_p = re.sub(r"\s+", " ", raw_ip)
                if want_cutout and "#ffffff" not in clean_p.lower():
                    clean_p = (
                        f"{clean_p}. Isolated single scientific anatomical subject centered with generous white margin "
                        "on a 100% pure uniform solid #FFFFFF white studio background, crisp clean outer silhouette for transparent PNG cutout, "
                        "strictly NO text, NO labels, NO letters, NO numbers, NO arrows, NO watermarks."
                    )
                elif "no text" not in clean_p.lower():
                    clean_p = f"{clean_p}. Strictly NO text, NO labels, NO arrows, NO watermarks."
                sz_hint = part.get("size") if isinstance(part.get("size"), list) and len(part.get("size")) >= 2 else [1, 1]
                try:
                    rw, rh = float(sz_hint[0]), float(sz_hint[1])
                    asp = "16:9" if rw / max(0.1, rh) >= 1.25 else ("9:16" if rh / max(0.1, rw) >= 1.25 else "1:1")
                except Exception:
                    asp = "1:1"
                pending_parts.append((p_idx, clean_p[:1200], asp, want_cutout))

            if pending_parts:
                # تحديد المهام الفريدة بحد أقصى max_images (توليد متوازٍ سريع لعدة طبقات تشريحية!)
                remaining_slots = max(0, max_images - len(generated_records))
                unique_jobs: List[Tuple[str, str, bool]] = []
                seen_k: set = set()
                for _pi, prm, asp, cut in pending_parts:
                    k = (prm, asp, cut)
                    if k not in seen_k and len(unique_jobs) < remaining_slots:
                        seen_k.add(k)
                        unique_jobs.append(k)

                def _exec_layer(job_tuple: Tuple[str, str, bool]) -> Tuple[Tuple[str, str, bool], Optional[Dict[str, Any]]]:
                    prm, asp, cut = job_tuple
                    sz_str = SIMA_ASPECT_SIZES.get(asp, "1024x1024")
                    try:
                        res = generate_fn(prm, asp, sz_str, cutout=cut)
                    except TypeError:
                        res = generate_fn(prm, asp, sz_str)
                    if not isinstance(res, dict) or not res.get("src"):
                        return job_tuple, None
                    return job_tuple, {
                        "src": str(res["src"]),
                        "file_url": str(res.get("file_url") or ""),
                        "model": str(res.get("model") or ""),
                        "aspect": asp,
                        "size": sz_str,
                        "prompt": prm,
                        "cutout": cut,
                    }

                layer_results: Dict[Tuple[str, str, bool], Dict[str, Any]] = {}
                if len(unique_jobs) > 1:
                    from concurrent.futures import ThreadPoolExecutor
                    with ThreadPoolExecutor(max_workers=min(4, len(unique_jobs))) as pool:
                        for jk, rec in pool.map(_exec_layer, unique_jobs):
                            if rec:
                                layer_results[jk] = rec
                                generated_records.append(rec)
                elif len(unique_jobs) == 1:
                    jk, rec = _exec_layer(unique_jobs[0])
                    if rec:
                        layer_results[jk] = rec
                        generated_records.append(rec)

                changed_td = False
                for p_idx, prm, asp, cut in pending_parts:
                    rec = layer_results.get((prm, asp, cut))
                    if rec:
                        td_spec["parts"][p_idx]["image_url"] = rec["src"]
                        changed_td = True
                if changed_td:
                    new_json = json.dumps(td_spec, ensure_ascii=False).replace("</", "<\\/")
                    out = (
                        out[: m_td.start(2)]
                        + new_json
                        + out[m_td.end(2) :]
                    )

    return out, generated_records


