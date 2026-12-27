#!/usr/bin/env python3
"""HTML/CSS/JS templates for Coursera-style static HTML course export."""

from __future__ import annotations

import html
import json


_SVG_PATHS: dict[str, str] = {
    "target": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="5" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="1.8" fill="currentColor"/>',
    "info": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2"/><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M12 11v5m0-8h.01"/>',
    "warning": '<path stroke="currentColor" stroke-width="2" stroke-linejoin="round" d="M12 3L2.5 19.5h19L12 3z"/><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M12 10v4m0 3h.01"/>',
    "tip": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 18h6m-5 3h4m-2-18a6 6 0 00-3.5 10.9c.7.5 1 1.3 1 2.1h5c0-.8.3-1.6 1-2.1A6 6 0 0012 3z"/>',
    "formula": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M18 4H8l5 8-5 8h10"/>',
    "note": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M7 3h10a2 2 0 012 2v14l-5-3-5 3-2-1V5a2 2 0 012-2z"/>',
    "example": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 20h9M16.5 3.5a2.121 2.121 0 113 3L7 19l-4 1 1-4L16.5 3.5z"/>',
    "summary": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 012-2h2a2 2 0 012 2M9 14l2 2 4-4"/>',
    "reference": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M4 19.5A2.5 2.5 0 016.5 17H20M4 4.5A2.5 2.5 0 016.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15z"/>',
    "book": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M2 6.5A2.5 2.5 0 014.5 4H12v16H4.5A2.5 2.5 0 012 17.5v-11zM22 6.5A2.5 2.5 0 0019.5 4H12v16h7.5a2.5 2.5 0 002.5-2.5v-11z"/>',
    "bolt": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>',
    "trophy": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M8 21h8m-4-4v4m-5-9a5 5 0 0010 0V4H7v8zm-3-6h3m10 0h3"/>',
    "sparkles": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6L12 3zM5 16l.8 2.2L8 19l-2.2.8L5 22l-.8-2.2L2 19l2.2-.8L5 16z"/>',
}


def get_icon_svg(name: str, cls: str = "w-5 h-5") -> str:
    """Return crisp inline SVG icon usable both online and offline."""
    inner = _SVG_PATHS.get(name, _SVG_PATHS["sparkles"])
    return f'<svg class="{cls}" fill="none" viewBox="0 0 24 24" aria-hidden="true">{inner}</svg>'


def build_fallback_css(primary: str, secondary: str, accent: str) -> str:
    """Return compact production stylesheet covering Coursera layout & offline fallback."""
    return f"""/* Standalone Coursera-style fallback + KaTeX & prose refinements */
:root {{
  --brand: {primary};
  --brand-soft: color-mix(in srgb, {primary} 10%, #ffffff);
  --secondary: {secondary};
  --accent: {accent};
}}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{
  margin: 0;
  font-family: 'Inter', 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  color: #0f172a;
  background-color: #f8fafc;
  line-height: 1.65;
  overflow-x: hidden;
}}
.bg-brand {{ background-color: var(--brand) !important; }}
.text-brand {{ color: var(--brand) !important; }}
.border-brand {{ border-color: var(--brand) !important; }}
.bg-brand-soft {{ background-color: #eff6ff !important; }}

/* Minimal layout safety if Tailwind CDN is offline */
.sr-container {{ max-width: 1200px; margin: 0 auto; padding: 0 1.25rem; }}
.course-shell {{ display: flex; min-height: calc(100vh - 64px); }}
.course-sidebar {{
  width: 300px; flex-shrink: 0; background: #ffffff;
  border-right: 1px solid #e2e8f0; padding: 1.25rem 1rem;
  position: sticky; top: 64px; height: calc(100vh - 64px); overflow-y: auto;
}}
.course-main {{ flex: 1; min-width: 0; padding: 2rem 1.5rem 4rem; }}
@media (max-width: 1023px) {{
  .course-sidebar {{
    position: fixed; left: 0; top: 64px; bottom: 0; z-index: 40;
    transform: translateX(-100%); transition: transform .22s ease; box-shadow: 0 20px 45px rgba(15,23,42,.18);
  }}
  .course-sidebar.open {{ transform: translateX(0); }}
}}

/* Prose typography & academic formatting */
.lesson-prose h1 {{ font-size: 1.875rem; font-weight: 800; color: #0f172a; margin: 0 0 1rem; line-height: 1.25; }}
.lesson-prose h2 {{
  font-size: 1.375rem; font-weight: 700; color: #0f172a;
  margin: 2rem 0 0.85rem; padding-bottom: 0.45rem; border-bottom: 1px solid #e2e8f0;
}}
.lesson-prose h3 {{ font-size: 1.125rem; font-weight: 700; color: #1e293b; margin: 1.45rem 0 0.65rem; }}
.lesson-prose h4 {{ font-size: 1rem; font-weight: 700; color: #334155; margin: 1.15rem 0 0.5rem; }}
.lesson-prose p {{ margin: 0.8rem 0; color: #334155; }}
.lesson-prose ul, .lesson-prose ol {{ margin: 0.75rem 0 0.9rem 1.35rem; color: #334155; }}
.lesson-prose ul {{ list-style-type: disc; }}
.lesson-prose ol {{ list-style-type: decimal; }}
.lesson-prose li {{ margin: 0.35rem 0; }}
.lesson-prose li > ul, .lesson-prose li > ol {{ margin: 0.3rem 0 0.3rem 1.25rem; }}
.lesson-prose hr {{ border: 0; border-top: 1px solid #e2e8f0; margin: 1.75rem 0; }}
.lesson-prose a {{ color: var(--brand); text-decoration: underline; text-underline-offset: 2px; }}
.lesson-prose code {{
  background: #f1f5f9; color: #0f172a; padding: 0.15rem 0.4rem;
  border-radius: 0.35rem; font-size: 0.88em; border: 1px solid #e2e8f0;
}}
.lesson-prose table {{ width: 100%; border-collapse: collapse; font-size: 0.94rem; }}
.lesson-prose th {{
  background: #f1f5f9; color: #0f172a; font-weight: 700;
  padding: 0.7rem 0.9rem; border-bottom: 2px solid #cbd5e1;
  vertical-align: top; word-break: normal; overflow-wrap: normal;
}}
.lesson-prose td {{ padding: 0.65rem 0.9rem; border-top: 1px solid #e2e8f0; color: #334155; vertical-align: top; word-break: normal; overflow-wrap: break-word; }}
.lesson-prose table code {{ overflow-wrap: normal; word-break: normal; white-space: normal; }}
.lesson-prose tbody tr:hover {{ background: #f8fafc; }}
.lesson-prose figure {{ max-width: 100%; }}
.lesson-prose figure img {{ max-width: 100%; max-height: 540px; width: auto; object-fit: contain; }}
details summary svg.chev {{ transition: transform 0.2s ease; }}
details[open] summary svg.chev {{ transform: rotate(180deg); }}

/* Offline / CDN-blocked layout & utility fallbacks */
img {{ max-width: 100%; height: auto; }}
.hidden {{ display: none; }}
.block {{ display: block; }}
.inline-block {{ display: inline-block; }}
.inline-flex {{ display: inline-flex; }}
.flex {{ display: flex; }}
.flex-wrap {{ flex-wrap: wrap; }}
.flex-col {{ flex-direction: column; }}
.flex-1 {{ flex: 1 1 0%; }}
.min-w-0 {{ min-width: 0; }}
.shrink-0 {{ flex-shrink: 0; }}
.items-center {{ align-items: center; }}
.items-start {{ align-items: flex-start; }}
.items-end {{ align-items: flex-end; }}
.justify-between {{ justify-content: space-between; }}
.justify-center {{ justify-content: center; }}
.gap-2 {{ gap: 0.5rem; }}
.gap-3 {{ gap: 0.75rem; }}
.gap-4 {{ gap: 1rem; }}
.gap-6 {{ gap: 1.5rem; }}
.gap-8 {{ gap: 2rem; }}
.grid {{ display: grid; gap: 1.5rem; }}
@media (min-width: 640px) {{
  .sm\\:flex {{ display: flex; }}
  .sm\\:p-8 {{ padding: 2rem; }}
  .sm\\:p-10 {{ padding: 2.5rem; }}
  .sm\\:px-6 {{ padding-left: 1.5rem; padding-right: 1.5rem; }}
}}
@media (min-width: 768px) {{
  .md\\:inline {{ display: inline; }}
  .md\\:grid-cols-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
@media (min-width: 1024px) {{
  .lg\\:grid-cols-12 {{ grid-template-columns: repeat(12, minmax(0, 1fr)); }}
  .lg\\:col-span-7 {{ grid-column: span 7 / span 7; }}
  .lg\\:col-span-5 {{ grid-column: span 5 / span 5; }}
  .lg\\:hidden {{ display: none; }}
}}
.w-5 {{ width: 1.25rem; }}
.h-5 {{ height: 1.25rem; }}
.w-9 {{ width: 2.25rem; }}
.h-9 {{ height: 2.25rem; }}
.h-2 {{ height: 0.5rem; }}
.h-2\\.5 {{ height: 0.625rem; }}
.w-44 {{ width: 11rem; }}
.w-full {{ width: 100%; }}
.max-w-md {{ max-width: 28rem; }}
.max-w-2xl {{ max-width: 42rem; }}
.max-w-4xl {{ max-width: 56rem; }}
.max-w-6xl {{ max-width: 72rem; }}
.max-w-7xl {{ max-width: 80rem; }}
.mx-auto {{ margin-left: auto; margin-right: auto; }}
.overflow-hidden {{ overflow: hidden; }}
.overflow-x-auto {{ overflow-x: auto; }}
.sticky {{ position: sticky; top: 0; z-index: 30; }}
.bg-white {{ background-color: #ffffff; }}
.bg-slate-50 {{ background-color: #f8fafc; }}
.bg-slate-100 {{ background-color: #f1f5f9; }}
.bg-slate-200 {{ background-color: #e2e8f0; }}
.bg-blue-50 {{ background-color: #eff6ff; }}
.bg-emerald-50 {{ background-color: #ecfdf5; }}
.bg-emerald-100 {{ background-color: #d1fae5; }}
.bg-amber-50 {{ background-color: #fffbeb; }}
.bg-rose-50 {{ background-color: #fff1f2; }}
.bg-violet-50 {{ background-color: #f5f3ff; }}
.bg-slate-900 {{ background-color: #0f172a; }}
.text-white {{ color: #ffffff; }}
.text-slate-500 {{ color: #64748b; }}
.text-slate-600 {{ color: #475569; }}
.text-slate-700 {{ color: #334155; }}
.text-slate-800 {{ color: #1e293b; }}
.text-slate-900 {{ color: #0f172a; }}
.text-emerald-700 {{ color: #047857; }}
.text-amber-800 {{ color: #92400e; }}
.text-blue-700 {{ color: #1d4ed8; }}
.text-violet-700 {{ color: #6d28d9; }}
.text-xs {{ font-size: 0.75rem; line-height: 1rem; }}
.text-sm {{ font-size: 0.875rem; line-height: 1.25rem; }}
.font-semibold {{ font-weight: 600; }}
.font-bold {{ font-weight: 700; }}
.font-extrabold {{ font-weight: 800; }}
.rounded-md {{ border-radius: 0.375rem; }}
.rounded-lg {{ border-radius: 0.5rem; }}
.rounded-xl {{ border-radius: 0.75rem; }}
.rounded-2xl {{ border-radius: 1rem; }}
.rounded-3xl {{ border-radius: 1.5rem; }}
.rounded-full {{ border-radius: 9999px; }}
.border {{ border: 1px solid #e2e8f0; }}
.border-b {{ border-bottom: 1px solid #e2e8f0; }}
.border-t {{ border-top: 1px solid #e2e8f0; }}
.border-b-2 {{ border-bottom-width: 2px; border-bottom-style: solid; }}
.p-4 {{ padding: 1rem; }}
.p-5 {{ padding: 1.25rem; }}
.p-6 {{ padding: 1.5rem; }}
.px-2\\.5 {{ padding-left: 0.625rem; padding-right: 0.625rem; }}
.px-3 {{ padding-left: 0.75rem; padding-right: 0.75rem; }}
.px-4 {{ padding-left: 1rem; padding-right: 1rem; }}
.px-5 {{ padding-left: 1.25rem; padding-right: 1.25rem; }}
.px-6 {{ padding-left: 1.5rem; padding-right: 1.5rem; }}
.py-0\\.5 {{ padding-top: 0.125rem; padding-bottom: 0.125rem; }}
.py-1 {{ padding-top: 0.25rem; padding-bottom: 0.25rem; }}
.py-1\\.5 {{ padding-top: 0.375rem; padding-bottom: 0.375rem; }}
.py-2 {{ padding-top: 0.5rem; padding-bottom: 0.5rem; }}
.py-2\\.5 {{ padding-top: 0.625rem; padding-bottom: 0.625rem; }}
.py-3 {{ padding-top: 0.75rem; padding-bottom: 0.75rem; }}
.py-4 {{ padding-top: 1rem; padding-bottom: 1rem; }}
.py-8 {{ padding-top: 2rem; padding-bottom: 2rem; }}
.mt-1 {{ margin-top: 0.25rem; }}
.mt-4 {{ margin-top: 1rem; }}
.mt-6 {{ margin-top: 1.5rem; }}
.mt-7 {{ margin-top: 1.75rem; }}
.mt-8 {{ margin-top: 2rem; }}
.mb-1 {{ margin-bottom: 0.25rem; }}
.mb-2 {{ margin-bottom: 0.5rem; }}
.mb-3 {{ margin-bottom: 0.75rem; }}
.mb-4 {{ margin-bottom: 1rem; }}
.mb-5 {{ margin-bottom: 1.25rem; }}
.mb-6 {{ margin-bottom: 1.5rem; }}
.space-y-2 > * + * {{ margin-top: 0.5rem; }}
.space-y-4 > * + * {{ margin-top: 1rem; }}
.space-y-8 > * + * {{ margin-top: 2rem; }}
header.sticky {{ height: 64px; background: rgba(255,255,255,0.96); border-bottom: 1px solid #e2e8f0; }}
header.sticky > div {{ height: 100%; }}
a {{ color: inherit; text-decoration: none; }}
button {{ font-family: inherit; cursor: pointer; }}

/* Vibrant Student-Friendly EdTech Surfaces & Pedagogical Illustrations */
.hero-gradient {{
  background: linear-gradient(135deg, var(--brand) 0%, color-mix(in srgb, var(--brand) 55%, #4338ca) 55%, var(--secondary) 100%);
  position: relative;
  overflow: hidden;
}}
.hero-gradient::after {{
  content: "";
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255,255,255,0.16) 1.5px, transparent 1.5px);
  background-size: 22px 22px;
  pointer-events: none;
}}
.course-catalog-card {{
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
}}
.course-catalog-card:hover {{
  transform: translateY(-4px);
  box-shadow: 0 18px 40px rgba(29, 78, 216, 0.14);
  border-color: var(--brand);
}}
.course-catalog-card img.cover-zoom {{
  transition: transform 0.35s ease;
}}
.course-catalog-card:hover img.cover-zoom {{
  transform: scale(1.03);
}}
.unit-hero-banner {{
  background: linear-gradient(120deg, #eff6ff 0%, #f0fdfa 55%, #fffbeb 100%);
  border: 1px solid #dbeafe;
  border-radius: 1.25rem;
  padding: 1.35rem 1.5rem;
  margin-bottom: 1.75rem;
}}
.tujuan-card {{
  background: linear-gradient(135deg, #eff6ff 0%, #f5f3ff 100%);
  border: 1.5px solid #bfdbfe;
  border-left: 6px solid var(--brand);
  border-radius: 1.1rem;
  padding: 1.25rem 1.4rem;
  margin: 1.4rem 0 1.8rem;
  box-shadow: 0 6px 20px rgba(29, 78, 216, 0.06);
}}
.tujuan-card ol {{
  list-style: none;
  margin: 0.75rem 0 0 0;
  padding: 0;
  counter-reset: tujuan-step;
}}
.tujuan-card ol > li {{
  counter-increment: tujuan-step;
  position: relative;
  padding-left: 2.35rem;
  margin: 0.65rem 0;
  color: #1e293b;
  font-weight: 500;
}}
.tujuan-card ol > li::before {{
  content: counter(tujuan-step);
  position: absolute;
  left: 0;
  top: 0.1rem;
  width: 1.65rem;
  height: 1.65rem;
  border-radius: 9999px;
  background: var(--brand);
  color: #ffffff;
  font-size: 0.78rem;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 6px rgba(29, 78, 216, 0.25);
}}
.contoh-card {{
  background: linear-gradient(180deg, #faf5ff 0%, #ffffff 32%);
  border: 1.5px solid #ddd6fe;
  border-top: 5px solid #7c3aed;
  border-radius: 1.1rem;
  padding: 1.35rem 1.45rem;
  margin: 1.8rem 0;
  box-shadow: 0 6px 18px rgba(124, 58, 237, 0.06);
}}
.contoh-card > .sec-header h2 {{
  border-bottom: 0;
  margin: 0;
  padding: 0;
  color: #4c1d95;
}}
.rangkuman-card {{
  background: linear-gradient(135deg, #ecfdf5 0%, #f0fdfa 100%);
  border: 1.5px solid #a7f3d0;
  border-left: 6px solid #059669;
  border-radius: 1.1rem;
  padding: 1.35rem 1.45rem;
  margin: 1.8rem 0;
  box-shadow: 0 6px 18px rgba(5, 150, 105, 0.07);
}}
.rangkuman-card > .sec-header h2 {{
  border-bottom: 0;
  margin: 0;
  padding: 0;
  color: #065f46;
}}
.rangkuman-card ul {{
  list-style: none;
  margin: 0.75rem 0 0 0;
  padding: 0;
}}
.rangkuman-card ul > li {{
  position: relative;
  padding-left: 1.85rem;
  margin: 0.55rem 0;
  color: #0f172a;
}}
.rangkuman-card ul > li::before {{
  content: "✓";
  position: absolute;
  left: 0;
  top: 0.1rem;
  width: 1.25rem;
  height: 1.25rem;
  border-radius: 9999px;
  background: #10b981;
  color: #ffffff;
  font-size: 0.72rem;
  font-weight: 800;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}}
.referensi-card {{
  background: #f8fafc;
  border: 1px solid #cbd5e1;
  border-radius: 1rem;
  padding: 0.9rem 1.2rem;
  margin: 1.75rem 0 0.5rem;
}}
.referensi-card summary {{
  cursor: pointer;
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 700;
  color: #334155;
}}
.callout-card {{
  display: flex;
  gap: 0.95rem;
  align-items: flex-start;
  border-radius: 1rem;
  padding: 1rem 1.15rem;
  margin: 1.35rem 0;
  box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
}}
.callout-icon-badge {{
  width: 2.35rem;
  height: 2.35rem;
  border-radius: 0.75rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}}
.aspect-video {{ aspect-ratio: 16 / 9; }}
.object-cover {{ object-fit: cover; }}
.shadow-lg {{ box-shadow: 0 14px 32px rgba(15, 23, 42, 0.1); }}

/* Interactive Quiz Cards */
.quiz-opt {{
  display: flex; align-items: flex-start; gap: 0.75rem; width: 100%; text-align: left;
  padding: 0.85rem 1rem; border-radius: 0.75rem; border: 1.5px solid #cbd5e1;
  background: #ffffff; cursor: pointer; transition: all .15s ease; margin-bottom: 0.6rem;
}}
.quiz-opt:hover {{ border-color: var(--brand); background: #f8fafc; }}
.quiz-opt.selected {{ border-color: var(--brand); background: #eff6ff; box-shadow: 0 0 0 2px rgba(0,86,210,.12); }}
.quiz-opt.correct {{ border-color: #16a34a !important; background: #f0fdf4 !important; }}
.quiz-opt.wrong {{ border-color: #dc2626 !important; background: #fef2f2 !important; }}
.katex-display {{ overflow-x: auto; overflow-y: hidden; padding: 0.35rem 0; }}
"""


def build_head_html(
    page_title: str,
    rel_root: str,
    katex_local: bool,
    primary: str,
    secondary: str,
    accent: str,
) -> str:
    katex_css = (
        f"{rel_root}assets/katex/katex.min.css"
        if katex_local
        else "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"
    )
    katex_js = (
        f"{rel_root}assets/katex/katex.min.js"
        if katex_local
        else "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"
    )
    auto_render_js = (
        f"{rel_root}assets/katex/auto-render.min.js"
        if katex_local
        else "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
    )
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(page_title)}</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    if (window.tailwind) {{
      tailwind.config = {{
        theme: {{
          extend: {{
            colors: {{
              brand: "{primary}",
              secondary: "{secondary}",
              accent: "{accent}"
            }}
          }}
        }}
      }};
    }}
  </script>
  <link rel="stylesheet" href="{katex_css}" />
  <link rel="stylesheet" href="{rel_root}assets/styles.css" />
  <script defer src="{katex_js}"></script>
  <script defer src="{auto_render_js}" onload="if(window.renderCourseMath)window.renderCourseMath();"></script>
</head>"""


def build_common_footer_js(course_slug: str, unit_ids: list[str], rel_root: str) -> str:
    payload = json.dumps({"slug": course_slug, "units": unit_ids, "root": rel_root}, ensure_ascii=False)
    return f"""<script>
(function() {{
  const CFG = {payload};
  const STORE_KEY = "sicerdas_course_progress_v1_" + CFG.slug;

  function loadProgress() {{
    try {{
      const raw = localStorage.getItem(STORE_KEY);
      return raw ? JSON.parse(raw) : {{ done: {{}}, scores: {{}} }};
    }} catch (e) {{
      return {{ done: {{}}, scores: {{}} }};
    }}
  }}

  function saveProgress(data) {{
    try {{
      localStorage.setItem(STORE_KEY, JSON.stringify(data));
    }} catch (e) {{}}
  }}

  window.CourseProgress = {{
    get: loadProgress,
    markDone: function(unitId, isDone, scoreObj) {{
      const st = loadProgress();
      if (isDone) st.done[unitId] = true;
      else delete st.done[unitId];
      if (scoreObj) st.scores[unitId] = scoreObj;
      saveProgress(st);
      window.CourseProgress.syncUI();
    }},
    syncUI: function() {{
      const st = loadProgress();
      const total = CFG.units.length || 1;
      const doneCnt = CFG.units.filter(id => !!st.done[id]).length;
      const pct = Math.round((doneCnt / total) * 100);
      document.querySelectorAll("[data-progress-text]").forEach(el => {{
        el.textContent = doneCnt + " / " + total + " Unit (" + pct + "%)";
      }});
      document.querySelectorAll("[data-progress-bar]").forEach(el => {{
        el.style.width = pct + "%";
      }});
      document.querySelectorAll("[data-unit-status]").forEach(el => {{
        const uid = el.getAttribute("data-unit-status");
        const isDone = !!st.done[uid];
        el.innerHTML = isDone
          ? '<span class="inline-flex items-center justify-center w-5 h-5 rounded-full bg-emerald-600 text-white text-xs font-bold" title="Selesai">&#10003;</span>'
          : '<span class="inline-block w-5 h-5 rounded-full border-2 border-slate-300"></span>';
      }});
      const toggleBtn = document.querySelector("[data-mark-unit]");
      if (toggleBtn) {{
        const uid = toggleBtn.getAttribute("data-mark-unit");
        const done = !!st.done[uid];
        toggleBtn.setAttribute("data-is-done", done ? "1" : "0");
        toggleBtn.innerHTML = done
          ? '<span>&#10003;</span> <span>Sudah Selesai (Klik untuk batal)</span>'
          : '<span>Tandai Unit Selesai</span>';
        toggleBtn.className = done
          ? "inline-flex items-center gap-2 px-5 py-2.5 rounded-lg font-semibold text-sm bg-emerald-600 text-white hover:bg-emerald-700 transition shadow-sm"
          : "inline-flex items-center gap-2 px-5 py-2.5 rounded-lg font-semibold text-sm bg-white border border-slate-300 text-slate-700 hover:bg-slate-50 transition shadow-xs";
      }}
      const ctaBtn = document.querySelector("[data-continue-cta]");
      if (ctaBtn) {{
        const nextId = CFG.units.find(id => !st.done[id]) || CFG.units[0];
        if (nextId) {{
          ctaBtn.setAttribute("href", CFG.root + "units/" + nextId + ".html");
          ctaBtn.textContent = doneCnt > 0 ? "Lanjutkan Belajar \u2192" : "Mulai Belajar \u2192";
        }}
      }}
    }}
  }};

  window.renderCourseMath = function(rootEl) {{
    if (typeof window.renderMathInElement !== "function") return;
    try {{
      window.renderMathInElement(rootEl || document.body, {{
        delimiters: [
          {{ left: "$$", right: "$$", display: true }},
          {{ left: "$", right: "$", display: false }},
          {{ left: "\\\\(", right: "\\\\)", display: false }},
          {{ left: "\\\\[", right: "\\\\]", display: true }}
        ],
        throwOnError: false,
        strict: false
      }});
    }} catch (e) {{}}
  }};

  document.addEventListener("DOMContentLoaded", function() {{
    window.CourseProgress.syncUI();
    window.renderCourseMath();
    const drawer = document.getElementById("mobile-syllabus-sidebar");
    const openBtn = document.getElementById("sidebar-toggle-btn");
    const backdrop = document.getElementById("sidebar-backdrop");
    function setDrawer(open) {{
      if (!drawer) return;
      drawer.classList.toggle("open", open);
      if (backdrop) backdrop.classList.toggle("hidden", !open);
    }}
    if (openBtn) openBtn.addEventListener("click", () => setDrawer(!drawer.classList.contains("open")));
    if (backdrop) backdrop.addEventListener("click", () => setDrawer(false));

    const markBtn = document.querySelector("[data-mark-unit]");
    if (markBtn) {{
      markBtn.addEventListener("click", function() {{
        const uid = markBtn.getAttribute("data-mark-unit");
        const cur = markBtn.getAttribute("data-is-done") === "1";
        window.CourseProgress.markDone(uid, !cur);
      }});
    }}
  }});
}})();
</script>"""


def build_quiz_engine_js(unit_id: str, questions_json: str, display_count: int) -> str:
    """Client-side interactive auto-grading engine supporting variableFormulas & all 3 DB question types."""
    return f"""<script>
(function() {{
  const UNIT_ID = {json.dumps(unit_id)};
  const ALL_QUESTIONS = {questions_json};
  const DEFAULT_SHOW = {int(display_count)};
  let showAll = ALL_QUESTIONS.length <= DEFAULT_SHOW;
  let activeVarIdx = 0;
  let activeSeeded = false;
  const userAnswers = {{}};
  const checkedMap = {{}};

  function safeEvalMathJS(expr, env) {{
    if (typeof expr !== "string") return expr;
    try {{
      const keys = [];
      const vals = [];
      Object.keys(env).forEach(k => {{
        if (typeof env[k] === "number" && Number.isFinite(env[k])) {{
          keys.push(k);
          vals.push(env[k]);
        }}
      }});
      const helpers = {{
        sqrt: Math.sqrt, abs: Math.abs, log: Math.log, log10: Math.log10,
        exp: Math.exp, pow: Math.pow, min: Math.min, max: Math.max,
        round: Math.round, floor: Math.floor, ceil: Math.ceil,
        pi: Math.PI, e: Math.E,
        gcd: function(a, b) {{
          a = Math.abs(Math.round(a)); b = Math.abs(Math.round(b));
          while (b) {{ const t = b; b = a % b; a = t; }}
          return a;
        }}
      }};
      Object.keys(helpers).forEach(hk => {{ keys.push(hk); vals.push(helpers[hk]); }});
      const jsExpr = expr.trim().replace(/\\^/g, "**");
      const fn = new Function(...keys, "return (" + jsExpr + ");");
      const res = fn(...vals);
      if (typeof res === "number" && Number.isFinite(res)) {{
        return Math.abs(res - Math.round(res)) < 1e-9 ? Math.round(res) : Number(res.toFixed(4));
      }}
      return res;
    }} catch (err) {{
      return expr;
    }}
  }}

  function formatCurrencyRp(str) {{
    return String(str).replace(/(\\\\text\\{{Rp\\}}|\\bRp)\\s*(-?)(?<!\\.)(\\d{{4,}})(?!\\.\\d)\\b/g, function(_, pref, sign, digits) {{
      const formatted = digits.replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, ".");
      return sign ? (sign + pref + formatted) : (pref + formatted);
    }});
  }}

  function buildEnv(vf, varIdx) {{
    if (!vf || !Array.isArray(vf.variables) || !vf.variables.length) return {{}};
    const row = vf.variables[varIdx % vf.variables.length];
    const env = Object.assign({{}}, row);
    if (vf.solutions) {{
      Object.keys(vf.solutions).forEach(k => {{
        env[k] = safeEvalMathJS(vf.solutions[k], env);
      }});
    }}
    return env;
  }}

""" + r"  const PLACEHOLDER_RE = /\{\{\{([a-zA-Z0-9_]+)\}\}\}|\{\{([a-zA-Z0-9_]+)\}\}/g;" + f"""
  function applyPlaceholders(htmlStr, env) {{
    if (!htmlStr) return "";
    let out = String(htmlStr).replace(PLACEHOLDER_RE, function(m, k1, k2) {{
      const k = k1 || k2;
      if (Object.prototype.hasOwnProperty.call(env, k)) {{
        return k1 ? ("{{" + String(env[k]) + "}}") : String(env[k]);
      }}
      return m;
    }});
    return formatCurrencyRp(out);
  }}

  function activeQuestions() {{
    return showAll ? ALL_QUESTIONS : ALL_QUESTIONS.slice(0, DEFAULT_SHOW);
  }}

  function renderQuiz() {{
    const host = document.getElementById("interactive-quiz-host");
    if (!host) return;
    const qs = activeQuestions();
    const diffLabels = {{ easy: ["Mudah", "bg-emerald-50 text-emerald-700 border-emerald-200"], medium: ["Sedang", "bg-amber-50 text-amber-700 border-amber-200"], hard: ["HOTS", "bg-rose-50 text-rose-700 border-rose-200"] }};
    const typeLabels = {{ multiple_choice: "Pilihan Ganda", multiple_select: "Pilihan Ganda Kompleks", statement_reasoning: "Benar / Salah" }};

    let htmlParts = [];
    qs.forEach((q, idx) => {{
      const env = buildEnv(q.variableFormulas, activeVarIdx);
      const qHtml = applyPlaceholders(q.soalHtml, env);
      const alHtml = q.alasanHtml ? applyPlaceholders(q.alasanHtml, env) : "";
      const expHtml = applyPlaceholders(q.explanationHtml, env);
      const fastHtml = q.fastHtml ? applyPlaceholders(q.fastHtml, env) : "";
      const diffBadge = diffLabels[q.difficulty] || [q.difficulty || "Latihan", "bg-slate-100 text-slate-700 border-slate-200"];
      const tBadge = typeLabels[q.type] || q.type;
      const sel = userAnswers[q.id] || [];
      const isChecked = !!checkedMap[q.id];
      const letters = "ABCDEFGH";

      let isQCorrect = false;
      if (isChecked) {{
        const corrIdx = q.options.map((o, i) => o.correct ? i : -1).filter(i => i >= 0);
        isQCorrect = sel.length === corrIdx.length && corrIdx.every(i => sel.includes(i));
      }}

      let optsHtml = q.options.map((opt, oi) => {{
        const optText = applyPlaceholders(opt.html, env);
        const picked = sel.includes(oi);
        let cls = "quiz-opt";
        if (picked && !isChecked) cls += " selected";
        if (isChecked) {{
          if (opt.correct) cls += " correct";
          else if (picked && !opt.correct) cls += " wrong";
        }}
        const marker = q.type === "multiple_select"
          ? '<span class="mt-0.5 inline-flex items-center justify-center w-5 h-5 rounded border text-xs font-bold shrink-0 ' + (picked ? 'bg-brand text-white border-brand' : 'border-slate-300 text-slate-500') + '">' + (picked ? '&#10003;' : '') + '</span>'
          : '<span class="mt-0.5 inline-flex items-center justify-center w-6 h-6 rounded-full border text-xs font-bold shrink-0 ' + (picked ? 'bg-brand text-white border-brand' : 'border-slate-300 text-slate-600') + '">' + letters[oi] + '</span>';
        return '<button type="button" class="' + cls + '" data-qpick="' + q.id + '" data-opt="' + oi + '" data-multi="' + (q.type === "multiple_select" ? "1" : "0") + '">' +
          marker + '<span class="text-slate-800 text-sm sm:text-base">' + optText + '</span></button>';
      }}).join("");

      let reasonBlock = "";
      if (alHtml) {{
        reasonBlock = '<div class="my-3 rounded-lg bg-slate-50 border border-slate-200 px-4 py-3 text-sm sm:text-base text-slate-800"><span class="font-bold text-slate-700 mr-1">SEBAB:</span> ' + alHtml + '</div>';
      }}

      let feedbackHtml = "";
      if (isChecked) {{
        const bannerCls = isQCorrect
          ? "bg-emerald-50 border-emerald-200 text-emerald-900"
          : "bg-rose-50 border-rose-200 text-rose-900";
        const bannerTitle = isQCorrect ? "&#10003; Tepat Sekali!" : "&#10007; Belum Tepat — Perhatikan Pembahasannya:";
        feedbackHtml = '<div class="mt-4 rounded-xl border p-4 ' + bannerCls + '">' +
          '<div class="font-bold text-sm mb-2">' + bannerTitle + '</div>' +
          '<div class="lesson-prose text-sm bg-white rounded-lg p-3.5 border border-slate-200/80">' +
            '<div class="text-xs font-bold uppercase tracking-wide text-brand mb-1">Pembahasan: Cara Konseptual</div>' +
            expHtml +
            (fastHtml ? '<div class="mt-3 pt-3 border-t border-slate-200"><div class="text-xs font-bold uppercase tracking-wide text-amber-700 mb-1">Trik Cepat</div>' + fastHtml + '</div>' : '') +
          '</div></div>';
      }}

      htmlParts.push(
        '<div class="bg-white rounded-2xl border border-slate-200 p-5 sm:p-6 shadow-xs mb-5" id="quiz-card-' + q.id + '">' +
          '<div class="flex flex-wrap items-center justify-between gap-2 mb-3">' +
            '<div class="flex items-center gap-2">' +
              '<span class="inline-flex items-center px-2.5 py-0.5 rounded-md bg-slate-900 text-white text-xs font-bold">Soal ' + (idx + 1) + '</span>' +
              '<span class="inline-flex items-center px-2.5 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">' + tBadge + '</span>' +
              '<span class="inline-flex items-center px-2.5 py-0.5 rounded-md border text-xs font-semibold ' + diffBadge[1] + '">' + diffBadge[0] + '</span>' +
              (q.variableFormulas ? '<span class="inline-flex items-center px-2 py-0.5 rounded-md bg-violet-50 text-violet-700 border border-violet-200 text-xs font-semibold">Variasi #' + ((activeVarIdx % q.variableFormulas.variables.length) + 1) + '</span>' : '') +
            '</div>' +
          '</div>' +
          '<div class="lesson-prose mb-4">' + qHtml + reasonBlock + '</div>' +
          '<div>' + optsHtml + '</div>' +
          '<div class="mt-3 flex items-center justify-between">' +
            '<button type="button" class="px-4 py-2 rounded-lg text-sm font-semibold bg-brand text-white hover:opacity-95 transition" data-qcheck="' + q.id + '">' + (isChecked ? 'Cek Ulang' : 'Periksa Jawaban') + '</button>' +
          '</div>' +
          feedbackHtml +
        '</div>'
      );
    }});

    host.innerHTML = htmlParts.join("");
    window.renderCourseMath(host);
    updateScoreBanner();

    host.querySelectorAll("[data-qpick]").forEach(btn => {{
      btn.addEventListener("click", function() {{
        const qid = btn.getAttribute("data-qpick");
        const oi = Number(btn.getAttribute("data-opt"));
        const multi = btn.getAttribute("data-multi") === "1";
        if (!userAnswers[qid]) userAnswers[qid] = [];
        if (multi) {{
          const pos = userAnswers[qid].indexOf(oi);
          if (pos >= 0) userAnswers[qid].splice(pos, 1);
          else userAnswers[qid].push(oi);
        }} else {{
          userAnswers[qid] = [oi];
        }}
        delete checkedMap[qid];
        renderQuiz();
      }});
    }});

    host.querySelectorAll("[data-qcheck]").forEach(btn => {{
      btn.addEventListener("click", function() {{
        const qid = btn.getAttribute("data-qcheck");
        checkedMap[qid] = true;
        renderQuiz();
      }});
    }});
  }}

  function updateScoreBanner() {{
    const banner = document.getElementById("quiz-score-banner");
    if (!banner) return;
    const qs = activeQuestions();
    const checkedCnt = qs.filter(q => !!checkedMap[q.id]).length;
    if (!checkedCnt) {{
      banner.classList.add("hidden");
      return;
    }}
    let correctCnt = 0;
    qs.forEach(q => {{
      if (!checkedMap[q.id]) return;
      const sel = userAnswers[q.id] || [];
      const corrIdx = q.options.map((o, i) => o.correct ? i : -1).filter(i => i >= 0);
      if (sel.length === corrIdx.length && corrIdx.every(i => sel.includes(i))) correctCnt++;
    }});
    const pct = Math.round((correctCnt / qs.length) * 100);
    banner.classList.remove("hidden");
    banner.innerHTML = '<span>Skor Latihan: <strong>' + correctCnt + ' / ' + qs.length + ' benar (' + pct + '%)</strong> &middot; Terjawab ' + checkedCnt + ' soal</span>';
    if (checkedCnt === qs.length) {{
      window.CourseProgress.markDone(UNIT_ID, true, {{ correct: correctCnt, total: qs.length, pct: pct }});
    }}
  }}

  document.addEventListener("DOMContentLoaded", function() {{
    renderQuiz();
    const checkAllBtn = document.getElementById("quiz-check-all");
    const shuffleVarBtn = document.getElementById("quiz-shuffle-var");
    const togglePoolBtn = document.getElementById("quiz-toggle-pool");
    if (checkAllBtn) {{
      checkAllBtn.addEventListener("click", function() {{
        activeQuestions().forEach(q => {{ checkedMap[q.id] = true; }});
        renderQuiz();
      }});
    }}
    if (shuffleVarBtn) {{
      shuffleVarBtn.addEventListener("click", function() {{
        activeVarIdx += 1;
        activeSeeded = true;
        Object.keys(userAnswers).forEach(k => delete userAnswers[k]);
        Object.keys(checkedMap).forEach(k => delete checkedMap[k]);
        renderQuiz();
      }});
    }}
    if (togglePoolBtn) {{
      togglePoolBtn.addEventListener("click", function() {{
        showAll = !showAll;
        togglePoolBtn.textContent = showAll
          ? "Tampilkan " + DEFAULT_SHOW + " Soal Sesi"
          : "Tampilkan Semua (" + ALL_QUESTIONS.length + " Soal)";
        renderQuiz();
      }});
    }}

    // Tab switcher between Contoh Soal and Latihan Interaktif
    function activateSoalTab(target) {{
      const btn = document.querySelector('[data-soal-tab="' + target + '"]');
      if (!btn) return;
      document.querySelectorAll("[data-soal-tab]").forEach(b => {{
        const active = b.getAttribute("data-soal-tab") === target;
        b.className = active
          ? "px-4 py-2.5 text-sm font-bold border-b-2 border-brand text-brand transition"
          : "px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-500 hover:text-slate-800 transition";
      }});
      document.querySelectorAll("[data-soal-panel]").forEach(p => {{
        p.classList.toggle("hidden", p.getAttribute("data-soal-panel") !== target);
      }});
    }}
    document.querySelectorAll("[data-soal-tab]").forEach(tabBtn => {{
      tabBtn.addEventListener("click", function() {{
        activateSoalTab(tabBtn.getAttribute("data-soal-tab"));
      }});
    }});
    if (window.location.hash === "#quiz" || new URLSearchParams(window.location.search).get("tab") === "quiz") {{
      activateSoalTab("quiz");
    }}
  }});
}})();
</script>"""
