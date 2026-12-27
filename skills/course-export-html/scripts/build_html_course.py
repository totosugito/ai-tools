#!/usr/bin/env python3
"""Build a standalone Coursera-style static HTML course folder from a Markdown course."""

from __future__ import annotations

import argparse
import glob
import html
import importlib.util
import json
import os
import re
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from course_template import (  # noqa: E402
    build_common_footer_js,
    build_fallback_css,
    build_head_html,
    build_quiz_engine_js,
    get_icon_svg,
)

DEFAULT_KATEX_DIST = Path(
    "/home/toto/.local/share/school-illustrator-runtime/js/node_modules/katex/dist"
)


def _load_compile_soal_module():
    candidate = SCRIPT_DIR.parents[1] / "course-04-soal" / "scripts" / "compile_soal_md.py"
    if candidate.exists():
        spec = importlib.util.spec_from_file_location("compile_soal_md", str(candidate))
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    return None


_SOAL_MOD = _load_compile_soal_module()


def format_currency_rp(text: str) -> str:
    """Apply Indonesian dot thousands separator to Rp amounts."""
    if _SOAL_MOD is not None and hasattr(_SOAL_MOD, "format_currency_rp"):
        return _SOAL_MOD.format_currency_rp(text)

    def _rep(m: re.Match) -> str:
        prefix, sign, digits = m.group(1), m.group(2), m.group(3)
        formatted = f"{int(digits):,}".replace(",", ".")
        return f"{sign}{prefix}{formatted}" if sign else f"{prefix}{formatted}"

    return re.sub(
        r"(\\text\{Rp\}|\bRp)\s*(-?)(?<!\.)(\d{4,})(?!\.\d)\b",
        _rep,
        text,
    )


def _load_json(path: Path, default=None):
    if not path.exists():
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_image_sizes(course_dir: Path, theme: dict) -> dict[str, int]:
    """Resolve explicit max-width pixels per image filename from image_sizes.json + theme tiers."""
    tiers_raw = ((theme or {}).get("visual_standard") or {}).get("tiers") or {}
    tier_widths: dict[str, int] = {
        "icon": 48,
        "compact": 640,
        "medium": 840,
        "wide": 1120,
    }
    for k, v in tiers_raw.items():
        if isinstance(v, dict) and isinstance(v.get("width"), (int, float)):
            tier_widths[k] = int(v["width"])

    sizes_cfg = _load_json(course_dir / "content" / "charts" / "image_sizes.json", {}) or {}
    resolved: dict[str, int] = {}
    for fname, val in sizes_cfg.items():
        if isinstance(val, (int, float)):
            resolved[fname] = int(val)
        elif isinstance(val, str) and val in tier_widths:
            resolved[fname] = tier_widths[val]
    return resolved


def normalize_image_src(ref: str, rel_root: str, img_base: str | None = None) -> str:
    """Rewrite local course image references to `img_base/<fname>` (default `<rel_root>assets/images`)."""
    cleaned = ref.strip()
    if cleaned.startswith(("http://", "https://", "data:")):
        return cleaned
    fname = os.path.basename(cleaned.split("?")[0].split("#")[0])
    if fname and any(
        cleaned.startswith(pref) or "/images/" in cleaned
        for pref in ("images/", "../images/", "../../images/", "content/images/", "assets/images/")
    ):
        prefix = img_base if img_base is not None else f"{rel_root}assets/images"
        return f"{prefix}/{html.escape(fname, quote=True)}"
    return html.escape(cleaned, quote=True)


def _figure_html(
    alt: str,
    src: str,
    rel_root: str,
    caption_html: str | None = None,
    image_sizes: dict[str, int] | None = None,
    img_base: str | None = None,
) -> str:
    fname = os.path.basename(src.strip().split("?")[0].split("#")[0])
    max_w = (image_sizes or {}).get(fname)
    norm_src = normalize_image_src(src, rel_root, img_base=img_base)
    alt_esc = html.escape(alt, quote=True)
    style_attr = f' style="max-width: min(100%, {max_w}px);"' if max_w else ""
    img_cls = (
        "rounded-xl border border-slate-200 bg-white shadow-xs mx-auto block"
        if not (max_w and max_w <= 128)
        else "inline-block align-middle"
    )
    cap_tag = (
        f'<figcaption class="mt-2.5 text-xs sm:text-sm text-slate-500 italic text-center max-w-2xl">{caption_html}</figcaption>'
        if caption_html
        else ""
    )
    return (
        f'<figure class="my-6 flex flex-col items-center">'
        f'<img src="{norm_src}" alt="{alt_esc}" loading="lazy" class="{img_cls}"{style_attr} />'
        f"{cap_tag}</figure>"
    )


class _TokenVault:
    """Protect math/code/HTML spans before Markdown inline transformations."""

    def __init__(self) -> None:
        self.tokens: list[str] = []

    def add(self, rendered_html: str) -> str:
        idx = len(self.tokens)
        self.tokens.append(rendered_html)
        return f"\x00TOK{idx}\x00"

    def restore(self, text: str) -> str:
        def _rep(m: re.Match) -> str:
            idx = int(m.group(1))
            return self.tokens[idx] if 0 <= idx < len(self.tokens) else m.group(0)

        # Two passes in case nested tokens exist (e.g. code inside link text)
        out = re.sub(r"\x00TOK(\d+)\x00", _rep, text)
        return re.sub(r"\x00TOK(\d+)\x00", _rep, out)


def _protect_math_and_code(text: str, vault: _TokenVault) -> str:
    # 1. Inline code spans
    text = re.sub(
        r"`([^`\n]+)`",
        lambda m: vault.add(f"<code>{html.escape(m.group(1))}</code>"),
        text,
    )
    # 2. Display math $$...$$ (HTML-escape <, >, & so DOM parser keeps raw TeX)
    text = re.sub(
        r"\$\$([\s\S]+?)\$\$",
        lambda m: vault.add("$$" + html.escape(m.group(1), quote=False) + "$$"),
        text,
    )
    # 3. Inline math $...$ (avoid false positives on lone currency if ever present)
    text = re.sub(
        r"(?<!\\)\$(?!\s)((?:[^$\n]|\\\$)+?)(?<!\s)\$",
        lambda m: vault.add("$" + html.escape(m.group(1), quote=False) + "$"),
        text,
    )
    return text


def _render_inline(
    text: str,
    rel_root: str = "",
    image_sizes: dict[str, int] | None = None,
    img_base: str | None = None,
) -> str:
    text = format_currency_rp(text)
    vault = _TokenVault()
    protected = _protect_math_and_code(text, vault)

    # Protect inline images inside prose/options
    def _img_rep(m: re.Match) -> str:
        alt, ref = m.group(1), m.group(2)
        norm = normalize_image_src(ref, rel_root, img_base=img_base)
        fname = os.path.basename(ref.strip().split("?")[0].split("#")[0])
        max_w = (image_sizes or {}).get(fname)
        style_attr = f' style="max-width: min(100%, {max_w}px);"' if max_w else ""
        return vault.add(
            f'<img src="{norm}" alt="{html.escape(alt, quote=True)}" '
            f'loading="lazy" class="inline-block max-w-full rounded-lg border border-slate-200 my-1"{style_attr} />'
        )

    protected = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _img_rep, protected)

    # Protect Markdown links [label](url)
    def _link_rep(m: re.Match) -> str:
        label_raw, url_raw = m.group(1), m.group(2).strip()
        label_html = _render_inline_text_only(vault.restore(label_raw))
        url_esc = html.escape(url_raw, quote=True)
        extra = ' target="_blank" rel="noopener noreferrer"' if url_raw.startswith(("http://", "https://")) else ""
        return vault.add(f'<a href="{url_esc}"{extra}>{label_html}</a>')

    protected = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link_rep, protected)
    # Normalize spaced ASCII arrows in prose without touching code/math tokens
    protected = re.sub(r"(?<=\s)<->(?=\s)", "↔", protected)
    protected = re.sub(r"(?<=\s)->(?=\s)", "→", protected)
    protected = re.sub(r"(?<=\s)<-(?=\s)", "←", protected)

    escaped = html.escape(protected, quote=False)
    # Restore backslash-escaped characters cleanly
    escaped = escaped.replace(r"\*", "*").replace(r"\$", "$")
    # Strong emphasis & italic
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^\*\n]+?)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<!\w)_([^_\n]+?)_(?!\w)", r"<em>\1</em>", escaped)
    return vault.restore(escaped)


def _render_inline_text_only(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^\*\n]+?)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped


def _parse_callout_prefix(bq_lines: list[str]) -> tuple[str | None, list[str]]:
    if not bq_lines:
        return None, bq_lines
    first = bq_lines[0].strip()
    m = re.match(r"^\*\*([A-Za-z]+):?\*\*:?\s*(.*)$", first)
    if not m:
        return None, bq_lines
    label = m.group(1).strip().lower()
    if label not in {"info", "peringatan", "tip", "rumus", "catatan"}:
        return None, bq_lines
    rest_first = m.group(2).strip()
    body = ([rest_first] if rest_first else []) + bq_lines[1:]
    return label, body


def _render_callout(
    label: str,
    body_lines: list[str],
    rel_root: str,
    image_sizes: dict[str, int] | None,
    img_base: str | None = None,
) -> str:
    styles = {
        "info": ("bg-blue-50 border border-blue-200 border-l-4 border-l-blue-600", "bg-blue-600 text-white", "text-blue-800", "Info Penting", "info"),
        "peringatan": ("bg-amber-50 border border-amber-200 border-l-4 border-l-amber-500", "bg-amber-500 text-white", "text-amber-900", "Hati-hati! Peringatan", "warning"),
        "tip": ("bg-emerald-50 border border-emerald-200 border-l-4 border-l-emerald-600", "bg-emerald-600 text-white", "text-emerald-900", "Tip Cerdas", "tip"),
        "rumus": ("bg-indigo-50 border border-indigo-200 border-l-4 border-l-indigo-600", "bg-indigo-600 text-white", "text-indigo-900", "Rumus Kunci", "formula"),
        "catatan": ("bg-slate-100 border border-slate-300 border-l-4 border-l-slate-600", "bg-slate-600 text-white", "text-slate-800", "Catatan", "note"),
    }
    box_cls, icon_cls, title_cls, title_txt, icon_name = styles[label]
    inner_md = "\n".join(body_lines)
    inner_html = md_to_html(inner_md, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
    icon_svg = get_icon_svg(icon_name, "w-5 h-5")
    return (
        f'<div class="callout-card {box_cls}">'
        f'<span class="callout-icon-badge {icon_cls}">{icon_svg}</span>'
        f'<div class="min-w-0 flex-1">'
        f'<div class="text-xs font-extrabold uppercase tracking-wider mb-1 {title_cls}">{title_txt}</div>'
        f'<div class="text-sm sm:text-base text-slate-800 [&>p]:my-1.5">{inner_html}</div>'
        f"</div></div>"
    )


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def _is_table_delimiter(line: str) -> list[str] | None:
    cells = _split_table_row(line)
    if not cells:
        return None
    aligns: list[str] = []
    for c in cells:
        if not re.fullmatch(r":?-{3,}:?", c.strip()):
            return None
        c_s = c.strip()
        if c_s.startswith(":") and c_s.endswith(":"):
            aligns.append("center")
        elif c_s.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def _list_marker(line: str) -> tuple[int, str, str] | None:
    m = re.match(r"^( *)([-*]|\d+\.)\s+(.*)$", line)
    if not m:
        return None
    indent = len(m.group(1))
    kind = "ol" if m.group(2).endswith(".") else "ul"
    return indent, kind, m.group(3)


def _render_list_block(
    lines: list[str],
    start: int,
    rel_root: str,
    image_sizes: dict[str, int] | None,
    img_base: str | None = None,
) -> tuple[str, int]:
    """Parse nested unordered/ordered Markdown lists cleanly."""
    items: list[tuple[int, str, list[str]]] = []
    i = start
    n = len(lines)
    while i < n:
        line = lines[i]
        mk = _list_marker(line)
        if mk:
            indent, kind, content = mk
            items.append((indent, kind, [content]))
            i += 1
            continue
        if not line.strip():
            # Peek if list continues after blank line
            if i + 1 < n and _list_marker(lines[i + 1]):
                i += 1
                continue
            break
        if line.startswith("  ") and items:
            items[-1][2].append(line.strip())
            i += 1
            continue
        break

    def _build_tree(idx: int, base_indent: int, list_kind: str) -> tuple[str, int]:
        out = [f"<{list_kind}>"]
        cur = idx
        while cur < len(items):
            ind, knd, segs = items[cur]
            if ind < base_indent:
                break
            if ind > base_indent:
                sub_html, cur = _build_tree(cur, ind, knd)
                # Append nested list inside previous <li> if possible
                if out and out[-1].endswith("</li>"):
                    out[-1] = out[-1][:-5] + sub_html + "</li>"
                else:
                    out.append(sub_html)
                continue
            if knd != list_kind:
                break
            item_html = _render_inline(" ".join(segs), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
            cur += 1
            # Attach immediately deeper child items to this <li>
            if cur < len(items) and items[cur][0] > base_indent:
                sub_html, cur = _build_tree(cur, items[cur][0], items[cur][1])
                out.append(f"<li>{item_html}{sub_html}</li>")
            else:
                out.append(f"<li>{item_html}</li>")
        out.append(f"</{list_kind}>")
        return "\n".join(out), cur

    first_ind, first_kind, _ = items[0]
    html_out, consumed = _build_tree(0, first_ind, first_kind)
    # In case remaining top-level items switched ul<->ol inside the block
    while consumed < len(items):
        more_html, consumed = _build_tree(consumed, items[consumed][0], items[consumed][1])
        html_out += "\n" + more_html
    return html_out, i


def _wrap_pedagogical_sections(blocks: list[str]) -> list[str]:
    """Upgrade Tujuan Belajar, Contoh, Rangkuman, and Referensi blocks into visual illustrated cards."""
    # Step 1: Merge `**Tujuan Belajar:**` paragraph + immediately following <ol>/<ul>
    merged: list[str] = []
    i = 0
    while i < len(blocks):
        cur = blocks[i]
        plain = re.sub(r"<[^>]+>", "", cur).strip().lower()
        if (
            cur.startswith("<p>")
            and plain in ("tujuan belajar:", "tujuan belajar", "tujuan pembelajaran:", "tujuan pembelajaran")
            and i + 1 < len(blocks)
            and blocks[i + 1].lstrip().startswith(("<ol>", "<ul>"))
        ):
            icon = get_icon_svg("target", "w-5 h-5")
            merged.append(
                f'<section class="tujuan-card">'
                f'<div class="flex items-center gap-3 mb-2">'
                f'<span class="callout-icon-badge bg-brand text-white">{icon}</span>'
                f'<div><div class="text-xs font-extrabold uppercase tracking-wider text-brand">Misi Belajar</div>'
                f'<div class="text-base font-bold text-slate-900">Target yang Akan Kamu Kuasai</div></div>'
                f"</div>"
                f"{blocks[i + 1]}"
                f"</section>"
            )
            i += 2
            continue
        merged.append(cur)
        i += 1

    # Step 2: Wrap special H2 sections (Contoh..., Rangkuman, Referensi)
    out: list[str] = []
    idx = 0
    while idx < len(merged):
        blk = merged[idx]
        hm = re.match(r"^<h2>([\s\S]*?)</h2>$", blk)
        if not hm:
            out.append(blk)
            idx += 1
            continue

        title_plain = re.sub(r"<[^>]+>", "", hm.group(1)).strip().lower()
        sec_body: list[str] = []
        j = idx + 1
        while j < len(merged) and not re.match(r"^<h2>", merged[j]):
            if merged[j] == "<hr />" and j + 1 < len(merged) and re.match(r"^<h2>", merged[j + 1]):
                j += 1
                break
            sec_body.append(merged[j])
            j += 1

        # Drop trailing <hr /> cleanly when wrapping card sections
        while sec_body and sec_body[-1] == "<hr />":
            sec_body.pop()

        if title_plain.startswith(("contoh penerapan", "contoh soal", "contoh kasus", "studi kasus")):
            icon = get_icon_svg("example", "w-5 h-5")
            out.append(
                f'<section class="contoh-card">'
                f'<div class="sec-header flex items-center gap-3 mb-3">'
                f'<span class="callout-icon-badge bg-violet-600 text-white">{icon}</span>'
                f'<div><div class="text-xs font-extrabold uppercase tracking-wider text-violet-700">Mari Berlatih Contoh</div>'
                f"{blk}</div></div>"
                f'{"".join(sec_body)}'
                f"</section>"
            )
        elif title_plain in ("rangkuman", "ringkasan", "kesimpulan", "poin penting"):
            icon = get_icon_svg("summary", "w-5 h-5")
            out.append(
                f'<section class="rangkuman-card">'
                f'<div class="sec-header flex items-center gap-3 mb-2">'
                f'<span class="callout-icon-badge bg-emerald-600 text-white">{icon}</span>'
                f'<div><div class="text-xs font-extrabold uppercase tracking-wider text-emerald-700">Poin Kunci</div>'
                f"{blk}</div></div>"
                f'{"".join(sec_body)}'
                f"</section>"
            )
        elif title_plain.startswith(("referensi", "sumber", "daftar pustaka")):
            icon = get_icon_svg("reference", "w-4 h-4")
            chev = (
                '<svg class="chev w-4 h-4 text-slate-400 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">'
                '<path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>'
            )
            out.append(
                f'<details class="referensi-card">'
                f'<summary><span class="inline-flex items-center gap-2">{icon} <span>{hm.group(1)}</span></span>{chev}</summary>'
                f'<div class="mt-3 text-sm text-slate-600">{"".join(sec_body)}</div>'
                f"</details>"
            )
        else:
            # Strip top-level <hr /> between normal sections if heading already has bottom divider
            out.append(blk)
            out.extend(sec_body)
        idx = j

    return out


def md_to_html(
    md_text: str,
    rel_root: str = "",
    image_sizes: dict[str, int] | None = None,
    img_base: str | None = None,
    enhance_sections: bool = False,
) -> str:
    """Convert GFM Markdown + KaTeX math into Tailwind-ready HTML."""
    if not md_text or not md_text.strip():
        return ""

    # Protect fenced code blocks first so internal blank lines/symbols don't split blocks
    code_blocks: list[str] = []

    def _fence_rep(m: re.Match) -> str:
        lang = (m.group(1) or "").strip()
        body = m.group(2)
        idx = len(code_blocks)
        lang_cls = f' class="language-{html.escape(lang, quote=True)}"' if lang else ""
        code_blocks.append(
            f'<pre class="my-4 overflow-x-auto rounded-xl bg-slate-900 text-slate-100 p-4 text-xs sm:text-sm">'
            f"<code{lang_cls}>{html.escape(body)}</code></pre>"
        )
        return f"\n@@CODEBLOCK_{idx}@@\n"

    text = re.sub(r"```([a-zA-Z0-9_-]*)\n([\s\S]*?)```", _fence_rep, md_text.replace("\r\n", "\n"))
    lines = text.splitlines()
    n = len(lines)
    i = 0
    out_blocks: list[str] = []

    img_line_re = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$")
    cap_line_re = re.compile(r"^\*(Gambar:.*)\*\s*$|^\*([^*\n]+)\*\s*$")

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Codeblock placeholder
        cb_m = re.fullmatch(r"@@CODEBLOCK_(\d+)@@", stripped)
        if cb_m:
            out_blocks.append(code_blocks[int(cb_m.group(1))])
            i += 1
            continue

        # Standalone display math block $$ ... $$ spanning multiple lines
        if stripped == "$$" or (stripped.startswith("$$") and not stripped.endswith("$$")):
            math_lines = [line]
            i += 1
            while i < n:
                math_lines.append(lines[i])
                if lines[i].strip().endswith("$$"):
                    i += 1
                    break
                i += 1
            raw_math = "\n".join(math_lines)
            out_blocks.append(f'<div class="my-4 overflow-x-auto">{html.escape(raw_math, quote=False)}</div>')
            continue

        # Horizontal rule
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            out_blocks.append("<hr />")
            i += 1
            continue

        # Headings H1-H4
        hm = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
        if hm:
            lvl = len(hm.group(1))
            inner = _render_inline(hm.group(2), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
            out_blocks.append(f"<h{lvl}>{inner}</h{lvl}>")
            i += 1
            continue

        # Standalone image + optional *Gambar: ...* caption right underneath
        im = img_line_re.match(stripped)
        if im:
            alt, src = im.group(1), im.group(2)
            caption_html = None
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j < n:
                cm = cap_line_re.match(lines[j].strip())
                if cm:
                    cap_txt = cm.group(1) or cm.group(2) or ""
                    if cap_txt.lower().startswith("gambar:") or alt:
                        caption_html = _render_inline(cap_txt, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
                        i = j
            out_blocks.append(
                _figure_html(alt, src, rel_root=rel_root, caption_html=caption_html, image_sizes=image_sizes, img_base=img_base)
            )
            i += 1
            continue

        # Blockquote / Callout
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            callout_kind, body_lines = _parse_callout_prefix(bq_lines)
            if callout_kind:
                out_blocks.append(_render_callout(callout_kind, body_lines, rel_root, image_sizes, img_base=img_base))
            else:
                inner_html = md_to_html("\n".join(bq_lines), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
                out_blocks.append(
                    f'<blockquote class="my-4 border-l-4 border-slate-300 bg-slate-50 px-4 py-2.5 text-slate-700 rounded-r-lg">{inner_html}</blockquote>'
                )
            continue

        # GFM Table
        if "|" in stripped and i + 1 < n:
            aligns = _is_table_delimiter(lines[i + 1])
            if aligns is not None:
                headers = _split_table_row(lines[i])
                i += 2
                rows: list[list[str]] = []
                while i < n and lines[i].strip() and "|" in lines[i]:
                    rows.append(_split_table_row(lines[i]))
                    i += 1
                ths = "".join(
                    f'<th class="text-{aligns[idx] if idx < len(aligns) else "left"}">'
                    f'{_render_inline(h, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)}</th>'
                    for idx, h in enumerate(headers)
                )
                trs: list[str] = []
                for row in rows:
                    row_cells: list[str] = []
                    for idx, cell in enumerate(row):
                        cell_html = _render_inline(cell, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
                        cell_html = re.sub(
                            r"<code>([\s\S]*?)</code>",
                            lambda m: "<code>"
                            + (
                                m.group(1).replace("/", "/<wbr>").replace("_", "_<wbr>")
                                if len(m.group(1)) > 20
                                else m.group(1)
                            )
                            + "</code>",
                            cell_html,
                        )
                        row_cells.append(
                            f'<td class="text-{aligns[idx] if idx < len(aligns) else "left"}">{cell_html}</td>'
                        )
                    trs.append(f"<tr>{''.join(row_cells)}</tr>")
                out_blocks.append(
                    '<div class="overflow-x-auto my-5 rounded-xl border border-slate-200 bg-white shadow-2xs">'
                    f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table></div>"
                )
                continue

        # Lists
        if _list_marker(line):
            list_html, i = _render_list_block(lines, i, rel_root, image_sizes, img_base=img_base)
            out_blocks.append(list_html)
            continue

        # Paragraph
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            nxt_s = nxt.strip()
            if (
                not nxt_s
                or nxt_s.startswith(("#", ">", "```", "$$"))
                or re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", nxt_s)
                or re.fullmatch(r"@@CODEBLOCK_(\d+)@@", nxt_s)
                or img_line_re.match(nxt_s)
                or _list_marker(nxt)
                or ("|" in nxt_s and i + 1 < n and _is_table_delimiter(lines[i + 1]) is not None)
            ):
                break
            para_lines.append(nxt_s)
            i += 1
        out_blocks.append(f'<p>{_render_inline(" ".join(para_lines), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)}</p>')

    if enhance_sections:
        out_blocks = _wrap_pedagogical_sections(out_blocks)
    return "\n".join(out_blocks)


def find_local_katex_dist() -> Path | None:
    candidates = [
        DEFAULT_KATEX_DIST,
        Path.home() / ".local/share/school-illustrator-runtime/js/node_modules/katex/dist",
    ]
    for c in candidates:
        if (c / "katex.min.css").exists() and (c / "katex.min.js").exists():
            return c
    return None


def copy_course_assets(
    course_dir: Path,
    out_dir: Path,
    bundle_katex: bool,
    bundle_images: bool,
    primary: str,
    secondary: str,
    accent: str,
) -> bool:
    """Prepare `<out_dir>/assets/` (`styles.css`, optional KaTeX, optional copied images)."""
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    img_out = assets_dir / "images"

    if bundle_images:
        img_out.mkdir(parents=True, exist_ok=True)
        img_src = course_dir / "content" / "images"
        if img_src.exists():
            for entry in img_src.iterdir():
                if entry.is_file():
                    shutil.copy2(entry, img_out / entry.name)
    elif img_out.exists():
        # Remove stale duplicate images if previous export copied them
        shutil.rmtree(img_out)

    (assets_dir / "styles.css").write_text(
        build_fallback_css(primary, secondary, accent), encoding="utf-8"
    )

    katex_local = False
    if bundle_katex:
        katex_src = find_local_katex_dist()
        if katex_src is not None:
            katex_out = assets_dir / "katex"
            katex_out.mkdir(parents=True, exist_ok=True)
            for fname in ("katex.min.css", "katex.min.js"):
                if (katex_src / fname).exists():
                    shutil.copy2(katex_src / fname, katex_out / fname)
            auto_render = katex_src / "contrib" / "auto-render.min.js"
            if auto_render.exists():
                shutil.copy2(auto_render, katex_out / "auto-render.min.js")
            fonts_src = katex_src / "fonts"
            if fonts_src.exists():
                fonts_dst = katex_out / "fonts"
                if fonts_dst.exists():
                    shutil.rmtree(fonts_dst)
                shutil.copytree(fonts_src, fonts_dst)
            katex_local = (katex_out / "katex.min.css").exists() and (katex_out / "katex.min.js").exists()

    return katex_local


def find_cover_filename(course_dir: Path) -> str | None:
    img_dir = course_dir / "content" / "images"
    if not img_dir.exists():
        return None
    for ext in ("webp", "png", "jpg", "jpeg"):
        p = img_dir / f"cover.{ext}"
        if p.exists():
            return p.name
    for p in sorted(img_dir.iterdir()):
        if p.is_file() and p.name.startswith("cover"):
            return p.name
    return None


def _unit_badge_meta(unit_type: str) -> tuple[str, str]:
    mapping = {
        "TIPE_TEXT": ("Materi", "bg-blue-50 text-blue-700 border-blue-200"),
        "TIPE_SOAL": ("Latihan", "bg-amber-50 text-amber-800 border-amber-200"),
        "TIPE_VIDEO": ("Video", "bg-purple-50 text-purple-700 border-purple-200"),
    }
    return mapping.get(unit_type, (unit_type, "bg-slate-100 text-slate-700 border-slate-200"))


def build_syllabus_groups(outline: dict, units: list[dict]) -> list[dict]:
    """Group ordered units under Outline chapters + trailing course-level units."""
    by_sub: dict[str, list[dict]] = {}
    used_ids: set[str] = set()
    for u in units:
        sid = u.get("sub_chapter_id") or ""
        by_sub.setdefault(sid, []).append(u)

    groups: list[dict] = []
    for ch in sorted(outline.get("chapters", []), key=lambda x: x.get("order", 999)):
        sub_list = []
        for sub in sorted(ch.get("sub_chapters", []), key=lambda x: x.get("order", 999)):
            sid = sub["sub_chapter_id"]
            sub_units = sorted(by_sub.get(sid, []), key=lambda x: x.get("order", 999))
            for u in sub_units:
                used_ids.add(u["unit_id"])
            if sub_units:
                sub_list.append(
                    {
                        "sub_chapter_id": sid,
                        "title": sub.get("title", sid),
                        "units": sub_units,
                    }
                )
        if sub_list:
            groups.append(
                {
                    "chapter_id": ch["chapter_id"],
                    "order": ch.get("order", 0),
                    "title": ch.get("title", ch["chapter_id"]),
                    "summary": ch.get("summary", ""),
                    "sub_chapters": sub_list,
                }
            )

    leftover = [u for u in units if u["unit_id"] not in used_ids]
    if leftover:
        groups.append(
            {
                "chapter_id": "ch_eval",
                "order": len(groups) + 1,
                "title": "Evaluasi Akhir & Penilaian",
                "summary": "Uji pemahaman komprehensif lintas seluruh materi pada course ini.",
                "sub_chapters": [
                    {
                        "sub_chapter_id": "course_eval",
                        "title": "Evaluasi Akhir Course",
                        "units": leftover,
                    }
                ],
            }
        )
    return groups


def _strip_single_p(html_str: str) -> str:
    s = html_str.strip()
    m = re.fullmatch(r"<p>([\s\S]*)</p>", s)
    if m and "</p>" not in m.group(1):
        return m.group(1)
    return s


def load_soal_unit_data(
    course_dir: Path,
    unit: dict,
    rel_root: str,
    image_sizes: dict[str, int],
    img_base: str | None = None,
) -> tuple[str, list[dict]]:
    """Return `(examples_html, serialized_pool_questions)` for a TIPE_SOAL unit."""
    examples_html = ""
    q_dir_rel = unit.get("questions_dir", "")
    q_dir = (course_dir / q_dir_rel) if q_dir_rel else None

    if q_dir and (q_dir / "examples.md").exists():
        raw_ex = (q_dir / "examples.md").read_text(encoding="utf-8")
        examples_html = md_to_html(raw_ex, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
    else:
        out_path = unit.get("output_path", "")
        compiled_file = course_dir / out_path if out_path else None
        if compiled_file and compiled_file.exists():
            raw_compiled = compiled_file.read_text(encoding="utf-8")
            m = re.search(
                r"^##\s+Bagian A:[^\n]*\n([\s\S]*?)(?=^##\s+Bagian B:|\Z)",
                raw_compiled,
                flags=re.M,
            )
            if m and m.group(1).strip():
                examples_html = md_to_html(
                    m.group(1).strip(), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base
                )

    questions_payload: list[dict] = []
    pool_dir = (q_dir / "pool") if q_dir else None
    if pool_dir and pool_dir.exists() and _SOAL_MOD is not None:
        for q_path_str in sorted(glob.glob(str(pool_dir / "q*.md"))):
            raw_q = Path(q_path_str).read_text(encoding="utf-8")
            meta, body = _SOAL_MOD.parse_frontmatter(raw_q)
            sections = _SOAL_MOD.split_sections(body)
            qtype = str(meta.get("type") or "multiple_choice")
            soal_html = md_to_html(
                sections.get("Soal", ""), rel_root=rel_root, image_sizes=image_sizes, img_base=img_base
            )
            alasan_raw = sections.get("Alasan", "").strip()
            alasan_html = _strip_single_p(
                md_to_html(alasan_raw, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
            ) if alasan_raw else ""
            if qtype == "statement_reasoning":
                soal_html = (
                    '<div class="text-xs font-bold uppercase tracking-wide text-slate-500 mb-1">Pernyataan</div>'
                    + soal_html
                )

            pemb_raw = (
                sections.get("Pembahasan: Cara Konseptual")
                or sections.get("Pembahasan")
                or ""
            )
            pembahasan_html = md_to_html(
                pemb_raw, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base
            )
            trik_raw = (
                sections.get("Pembahasan: Trik Cepat")
                or sections.get("Trik Cepat")
                or ""
            ).strip()
            trik_html = (
                md_to_html(trik_raw, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
                if trik_raw
                else ""
            )

            opts_raw = sections.get("Opsi") or sections.get("Pilihan") or ""
            opts = _SOAL_MOD.parse_options(opts_raw)
            opts_json = [
                {
                    "correct": bool(is_corr),
                    "html": _strip_single_p(
                        md_to_html(opt_txt, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base)
                    ),
                }
                for is_corr, opt_txt in opts
            ]
            vf = meta.get("variableFormulas") if isinstance(meta.get("variableFormulas"), dict) else None
            questions_payload.append(
                {
                    "id": str(meta.get("id") or Path(q_path_str).stem),
                    "type": str(meta.get("type") or "multiple_choice"),
                    "difficulty": str(meta.get("difficulty") or "medium"),
                    "variableFormulas": vf,
                    "soalHtml": soal_html,
                    "alasanHtml": alasan_html,
                    "explanationHtml": pembahasan_html,
                    "fastHtml": trik_html,
                    "options": opts_json,
                }
            )

    return examples_html, questions_payload


def render_top_navbar(
    course_title: str,
    rel_root: str,
    show_sidebar_toggle: bool = False,
    subtitle: str | None = None,
) -> str:
    toggle_btn = (
        '<button type="button" id="sidebar-toggle-btn" '
        'class="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100" '
        'aria-label="Buka Silabus">'
        '<svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"/></svg></button>'
        if show_sidebar_toggle
        else ""
    )
    sub_html = (
        f'<span class="hidden md:inline text-slate-300">/</span>'
        f'<span class="hidden md:inline text-sm font-medium text-slate-600 truncate max-w-xs">{html.escape(subtitle)}</span>'
        if subtitle
        else ""
    )
    return f"""<header class="sticky top-0 z-30 h-16 bg-white/95 backdrop-blur border-b border-slate-200">
  <div class="max-w-7xl mx-auto h-full px-4 sm:px-6 flex items-center justify-between gap-4">
    <div class="flex items-center gap-3 min-w-0">
      {toggle_btn}
      <a href="{rel_root}index.html" class="flex items-center gap-2.5 min-w-0 group">
        <span class="inline-flex items-center justify-center w-9 h-9 rounded-xl bg-brand text-white font-extrabold text-sm shrink-0 shadow-xs">SC</span>
        <span class="font-bold text-slate-900 group-hover:text-brand transition truncate text-sm sm:text-base">{html.escape(course_title)}</span>
      </a>
      {sub_html}
    </div>
    <div class="flex items-center gap-3 shrink-0">
      <div class="hidden sm:flex flex-col items-end w-40 mr-1">
        <div class="text-xs font-semibold text-slate-600 mb-1" data-progress-text>0 / 0 Unit (0%)</div>
        <div class="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
          <div class="h-full bg-brand transition-all duration-300" style="width: 0%" data-progress-bar></div>
        </div>
      </div>
      <a href="{rel_root}course.html" class="hidden md:inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-slate-600 hover:text-brand px-3 py-1.5 rounded-lg border border-slate-200 hover:border-brand transition">Info Course</a>
      <a href="{rel_root}report.html" class="text-xs sm:text-sm font-semibold text-slate-600 hover:text-brand px-3 py-1.5 rounded-lg border border-slate-200 hover:border-brand transition">Laporan</a>
    </div>
  </div>
</header>"""


def render_sidebar(groups: list[dict], active_unit_id: str, rel_root: str) -> str:
    sections: list[str] = []
    for ch in groups:
        unit_links: list[str] = []
        for sub in ch["sub_chapters"]:
            for u in sub["units"]:
                uid = u["unit_id"]
                is_active = uid == active_unit_id
                badge_lbl, badge_cls = _unit_badge_meta(u.get("type", ""))
                row_cls = (
                    "bg-blue-50/90 border-brand text-brand font-semibold"
                    if is_active
                    else "border-transparent hover:bg-slate-50 text-slate-700"
                )
                unit_links.append(
                    f'<a href="{rel_root}units/{uid}.html" '
                    f'class="flex items-start gap-2.5 px-2.5 py-2 rounded-lg border-l-2 text-xs sm:text-sm transition {row_cls}">'
                    f'<span class="mt-0.5 shrink-0" data-unit-status="{uid}">'
                    f'<span class="inline-block w-5 h-5 rounded-full border-2 border-slate-300"></span></span>'
                    f'<span class="min-w-0 flex-1">'
                    f'<span class="block leading-snug">{html.escape(u.get("title", uid))}</span>'
                    f'<span class="inline-block mt-1 px-1.5 py-0.5 rounded text-[11px] font-semibold border {badge_cls}">{badge_lbl}</span>'
                    f"</span></a>"
                )
        sections.append(
            f'<div class="mb-4">'
            f'<div class="px-2 py-1 text-xs font-extrabold uppercase tracking-wider text-slate-400">'
            f'Modul {ch["order"]}: {html.escape(ch["title"])}</div>'
            f'<div class="mt-1 space-y-1">{"".join(unit_links)}</div>'
            f"</div>"
        )
    return (
        '<div id="sidebar-backdrop" class="hidden fixed inset-0 bg-slate-900/40 z-30 lg:hidden"></div>'
        '<aside id="mobile-syllabus-sidebar" class="course-sidebar">'
        '<div class="flex items-center justify-between mb-4 pb-3 border-b border-slate-200">'
        '<span class="text-sm font-extrabold text-slate-900">Silabus Course</span>'
        '<a href="../course.html" class="text-xs font-semibold text-brand hover:underline">Info Course</a>'
        "</div>"
        f'{"".join(sections)}'
        "</aside>"
    )


_MOD_PALETTE = [
    ("bg-blue-600", "bg-blue-50 text-blue-700 border-blue-200", "border-t-blue-600", "book"),
    ("bg-teal-600", "bg-teal-50 text-teal-700 border-teal-200", "border-t-teal-600", "bolt"),
    ("bg-violet-600", "bg-violet-50 text-violet-700 border-violet-200", "border-t-violet-600", "sparkles"),
    ("bg-amber-500", "bg-amber-50 text-amber-800 border-amber-200", "border-t-amber-500", "trophy"),
]


def render_catalog_index_page(
    plan: dict,
    groups: list[dict],
    units: list[dict],
    cover_fname: str | None,
    katex_local: bool,
    primary: str,
    secondary: str,
    accent: str,
    course_slug: str,
    img_base_root: str = "assets/images",
) -> str:
    """Render engaging landing catalog page with clickable course card linking to `course.html`."""
    title = plan.get("course_title", "Course")
    level = plan.get("target_level") or plan.get("grade_profile", "")
    summary = plan.get("course_summary", "")
    text_cnt = sum(1 for u in units if u.get("type") == "TIPE_TEXT")
    soal_cnt = sum(1 for u in units if u.get("type") == "TIPE_SOAL")

    head = build_head_html(f"Katalog Belajar — {title}", "", katex_local, primary, secondary, accent)
    nav = render_top_navbar(title, "", show_sidebar_toggle=False)
    footer_js = build_common_footer_js(course_slug, [u["unit_id"] for u in units], "")

    cover_block = (
        f'<img src="{img_base_root}/{html.escape(cover_fname, quote=True)}" '
        f'alt="Sampul {html.escape(title, quote=True)}" '
        f'class="cover-zoom w-full h-full object-cover" />'
        if cover_fname
        else f'<div class="w-full h-full hero-gradient flex items-center justify-center text-white">{get_icon_svg("sparkles", "w-14 h-14")}</div>'
    )

    mod_cards: list[str] = []
    for idx, ch in enumerate(groups):
        bg_cls, chip_cls, top_cls, ico = _MOD_PALETTE[idx % len(_MOD_PALETTE)]
        u_total = sum(len(s["units"]) for s in ch["sub_chapters"])
        mod_cards.append(
            f'<a href="course.html#mod-{ch["order"]}" '
            f'class="block bg-white rounded-2xl border border-slate-200 border-t-4 {top_cls} p-4 shadow-2xs hover:shadow-md transition">'
            f'<div class="flex items-center justify-between gap-2 mb-2.5">'
            f'<span class="inline-flex items-center justify-center w-8 h-8 rounded-xl {bg_cls} text-white">{get_icon_svg(ico, "w-4 h-4")}</span>'
            f'<span class="px-2 py-0.5 rounded-full text-[11px] font-bold border {chip_cls}">{u_total} Unit</span>'
            f"</div>"
            f'<div class="text-[11px] font-extrabold uppercase tracking-wider text-slate-400">Modul {ch["order"]}</div>'
            f'<div class="font-bold text-slate-900 text-sm mt-0.5 leading-snug">{html.escape(ch["title"])}</div>'
            f"</a>"
        )

    return f"""{head}
<body class="bg-slate-50 text-slate-900">
{nav}
<main class="max-w-6xl mx-auto px-4 sm:px-6 py-8 sm:py-10 space-y-10">
  <section class="hero-gradient rounded-3xl p-6 sm:p-10 text-white shadow-lg">
    <div class="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
      <div class="max-w-2xl">
        <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 border border-white/25 text-xs font-bold mb-3">
          {get_icon_svg("sparkles", "w-3.5 h-3.5")}
          <span>Ruang Belajar Interaktif &middot; {html.escape(str(level))}</span>
        </div>
        <h1 class="text-2xl sm:text-4xl font-extrabold tracking-tight leading-tight">Pilih Course &amp; Mulai Petualangan Belajarmu</h1>
        <p class="mt-3 text-blue-50 text-sm sm:text-base leading-relaxed">
          Pelajari konsep bertahap dengan ilustrasi visual, contoh kasus nyata, dan kuis interaktif dengan variasi soal otomatis.
        </p>
      </div>
      <div class="bg-white/15 backdrop-blur border border-white/25 rounded-2xl p-4 sm:p-5 min-w-[230px] shrink-0">
        <div class="text-xs font-bold uppercase tracking-wider text-blue-100">Progres Belajarmu</div>
        <div class="text-lg font-extrabold mt-1" data-progress-text>0 / {len(units)} Unit (0%)</div>
        <div class="mt-2.5 w-full h-2.5 rounded-full bg-white/25 overflow-hidden">
          <div class="h-full bg-amber-300 transition-all duration-300" style="width: 0%" data-progress-bar></div>
        </div>
        <a href="course.html" class="mt-4 inline-flex items-center justify-center w-full px-4 py-2 rounded-xl bg-white text-brand font-bold text-xs sm:text-sm hover:bg-blue-50 transition">
          Lihat Detail Course &rarr;
        </a>
      </div>
    </div>
  </section>

  <section>
    <div class="flex items-center justify-between mb-4">
      <h2 class="text-xl font-extrabold text-slate-900 flex items-center gap-2">
        <span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-blue-100 text-brand">{get_icon_svg("book", "w-4 h-4")}</span>
        <span>Daftar Course Tersedia</span>
      </h2>
      <span class="text-xs sm:text-sm text-slate-500 font-medium">Klik kartu untuk membuka info &amp; silabus course</span>
    </div>

    <div class="grid md:grid-cols-12 gap-6">
      <a href="course.html" class="course-catalog-card md:col-span-7 lg:col-span-6 bg-white rounded-3xl border border-slate-200 overflow-hidden flex flex-col group">
        <div class="relative aspect-video bg-slate-100 overflow-hidden">
          {cover_block}
          <div class="absolute top-3 left-3 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-900/80 backdrop-blur text-white text-xs font-bold">
            {html.escape(str(level))}
          </div>
          <div class="absolute top-3 right-3 px-3 py-1 rounded-full bg-white/95 text-slate-800 text-xs font-bold shadow-xs">
            {len(groups)} Modul &middot; {len(units)} Unit
          </div>
        </div>
        <div class="p-6 flex-1 flex flex-col justify-between">
          <div>
            <h3 class="text-xl sm:text-2xl font-extrabold text-slate-900 group-hover:text-brand transition leading-snug">{html.escape(title)}</h3>
            <p class="mt-2.5 text-slate-600 text-sm leading-relaxed">{_render_inline(summary)}</p>
          </div>
          <div class="mt-5 pt-4 border-t border-slate-100">
            <div class="flex flex-wrap items-center gap-2 mb-4 text-xs font-semibold">
              <span class="px-2.5 py-1 rounded-lg bg-blue-50 text-blue-700 border border-blue-200">{text_cnt} Unit Materi</span>
              <span class="px-2.5 py-1 rounded-lg bg-amber-50 text-amber-800 border border-amber-200">{soal_cnt} Latihan Interaktif</span>
              <span class="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200" data-progress-text>0 / {len(units)} Selesai</span>
            </div>
            <div class="flex items-center justify-between gap-3">
              <div class="flex-1 h-2 rounded-full bg-slate-200 overflow-hidden">
                <div class="h-full bg-brand transition-all duration-300" style="width: 0%" data-progress-bar></div>
              </div>
              <span class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-brand text-white text-xs sm:text-sm font-bold shadow-xs group-hover:opacity-95">
                Buka Course &rarr;
              </span>
            </div>
          </div>
        </div>
      </a>

      <div class="md:col-span-5 lg:col-span-6 flex flex-col justify-between bg-white rounded-3xl border border-slate-200 p-6 shadow-2xs">
        <div>
          <div class="text-xs font-extrabold uppercase tracking-wider text-brand mb-1">Peta Topik Bab Ini</div>
          <h3 class="text-lg font-extrabold text-slate-900 mb-4">Alur Modul Pembelajaran</h3>
          <div class="grid sm:grid-cols-2 gap-3.5">
            {"".join(mod_cards)}
          </div>
        </div>
        <div class="mt-5 pt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
          <span class="text-xs text-slate-500">Siap langsung latihan soal atau cek rapor kurikulum?</span>
          <div class="flex items-center gap-2">
            <a href="course.html" class="px-3.5 py-2 rounded-xl bg-blue-50 text-brand text-xs font-bold hover:bg-blue-100 transition">Info Lengkap</a>
            <a href="report.html" class="px-3.5 py-2 rounded-xl border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50 transition">Peta &amp; QA</a>
          </div>
        </div>
      </div>
    </div>
  </section>
</main>
<footer class="border-t border-slate-200 bg-white mt-12 py-6 text-center text-xs text-slate-500">
  Diekspor otomatis oleh skill <strong>course-export-html</strong> &middot; KaTeX &amp; Latihan Interaktif Offline
</footer>
{footer_js}
</body>
</html>"""


def render_course_info_page(
    plan: dict,
    outline: dict,
    groups: list[dict],
    units: list[dict],
    cover_fname: str | None,
    katex_local: bool,
    primary: str,
    secondary: str,
    accent: str,
    course_slug: str,
    img_base_root: str = "assets/images",
) -> str:
    """Render full Coursera-style Course Info & Syllabus detail page (`course.html`)."""
    title = plan.get("course_title", "Course")
    level = plan.get("target_level") or plan.get("grade_profile", "")
    summary = plan.get("course_summary", "")
    objectives = outline.get("learning_objectives", [])
    scope = plan.get("scope_boundaries") or {}
    text_cnt = sum(1 for u in units if u.get("type") == "TIPE_TEXT")
    soal_cnt = sum(1 for u in units if u.get("type") == "TIPE_SOAL")

    head = build_head_html(f"Info Course — {title}", "", katex_local, primary, secondary, accent)
    nav = render_top_navbar(title, "", show_sidebar_toggle=False, subtitle="Info Course")

    cover_html = ""
    if cover_fname:
        cover_html = (
            f'<div class="lg:col-span-5 flex items-center justify-center">'
            f'<img src="{img_base_root}/{html.escape(cover_fname, quote=True)}" '
            f'alt="Ilustrasi Sampul {html.escape(title, quote=True)}" '
            f'class="w-full max-w-md rounded-2xl border border-white/30 shadow-lg object-cover" />'
            f"</div>"
        )

    obj_items = "".join(
        f'<div class="flex items-start gap-3 p-3.5 rounded-xl bg-blue-50/60 border border-blue-100">'
        f'<span class="inline-flex items-center justify-center w-6 h-6 rounded-full bg-brand text-white text-xs font-extrabold shrink-0">{idx}</span>'
        f'<span class="text-sm text-slate-800 leading-snug">{_render_inline(obj)}</span></div>'
        for idx, obj in enumerate(objectives, 1)
    )

    chapter_cards: list[str] = []
    for ch_idx, ch in enumerate(groups):
        open_attr = " open" if ch_idx == 0 else ""
        bg_cls, chip_cls, top_cls, ico = _MOD_PALETTE[ch_idx % len(_MOD_PALETTE)]
        sub_blocks: list[str] = []
        for sub in ch["sub_chapters"]:
            u_rows: list[str] = []
            for u in sub["units"]:
                uid = u["unit_id"]
                badge_lbl, badge_cls = _unit_badge_meta(u.get("type", ""))
                u_ico = "bolt" if u.get("type") == "TIPE_SOAL" else "book"
                u_rows.append(
                    f'<a href="units/{uid}.html" '
                    f'class="flex items-center justify-between gap-3 px-4 py-3 rounded-xl border border-slate-200 bg-white hover:border-brand hover:bg-blue-50/40 transition group">'
                    f'<div class="flex items-center gap-3 min-w-0">'
                    f'<span class="shrink-0" data-unit-status="{uid}">'
                    f'<span class="inline-block w-5 h-5 rounded-full border-2 border-slate-300"></span></span>'
                    f'<span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-slate-100 text-slate-600 shrink-0">{get_icon_svg(u_ico, "w-4 h-4")}</span>'
                    f'<div class="min-w-0">'
                    f'<div class="font-semibold text-sm sm:text-base text-slate-800 group-hover:text-brand truncate">{html.escape(u.get("title", uid))}</div>'
                    f"</div></div>"
                    f'<div class="flex items-center gap-2 shrink-0">'
                    f'<span class="px-2.5 py-0.5 rounded-full text-xs font-semibold border {badge_cls}">{badge_lbl}</span>'
                    f'<span class="text-slate-400 group-hover:text-brand text-sm font-bold">&rarr;</span>'
                    f"</div></a>"
                )
            sub_blocks.append(
                f'<div class="mt-3">'
                f'<div class="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">{html.escape(sub["title"])}</div>'
                f'<div class="space-y-2">{"".join(u_rows)}</div>'
                f"</div>"
            )
        ch_sum = f'<p class="text-sm text-slate-600 mt-1">{_render_inline(ch["summary"])}</p>' if ch.get("summary") else ""
        chapter_cards.append(
            f'<details{open_attr} id="mod-{ch["order"]}" class="bg-white rounded-2xl border border-slate-200 border-t-4 {top_cls} shadow-2xs overflow-hidden group">'
            f'<summary class="cursor-pointer list-none px-5 py-4 flex items-center justify-between gap-4 hover:bg-slate-50 transition">'
            f'<div class="flex items-start gap-3.5">'
            f'<span class="mt-0.5 inline-flex items-center justify-center w-9 h-9 rounded-xl {bg_cls} text-white shrink-0">{get_icon_svg(ico, "w-5 h-5")}</span>'
            f'<div><div class="text-xs font-extrabold uppercase tracking-wider text-slate-500">Modul {ch["order"]}</div>'
            f'<h3 class="text-lg font-bold text-slate-900">{html.escape(ch["title"])}</h3>{ch_sum}</div></div>'
            f'<svg class="chev w-5 h-5 text-slate-400 shrink-0" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24" aria-hidden="true">'
            f'<path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>'
            f"</summary>"
            f'<div class="px-5 pb-5 pt-2 border-t border-slate-100 bg-slate-50/60">{"".join(sub_blocks)}</div>'
            f"</details>"
        )

    scope_html = ""
    if scope.get("included") or scope.get("excluded"):
        inc = "".join(f"<li>{_render_inline(x)}</li>" for x in scope.get("included", []))
        exc = "".join(f"<li>{_render_inline(x)}</li>" for x in scope.get("excluded", []))
        scope_html = f"""<section class="mt-8 bg-white rounded-2xl border border-slate-200 p-6 shadow-2xs">
  <h2 class="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
    <span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-teal-50 text-teal-700">{get_icon_svg("info", "w-4 h-4")}</span>
    <span>Cakupan Materi Course</span>
  </h2>
  <div class="grid md:grid-cols-2 gap-6 text-sm text-slate-700">
    <div class="rounded-xl bg-emerald-50/60 border border-emerald-200 p-4">
      <div class="font-bold text-emerald-800 mb-2">Materi yang Dipelajari</div>
      <ul class="list-disc pl-5 space-y-1.5">{inc}</ul>
    </div>
    <div class="rounded-xl bg-slate-50 border border-slate-200 p-4">
      <div class="font-bold text-slate-600 mb-2">Di Luar Cakupan Bab Ini</div>
      <ul class="list-disc pl-5 space-y-1.5 text-slate-600">{exc}</ul>
    </div>
  </div>
</section>"""

    first_uid = units[0]["unit_id"] if units else ""
    footer_js = build_common_footer_js(course_slug, [u["unit_id"] for u in units], "")

    return f"""{head}
<body class="bg-slate-50 text-slate-900">
{nav}
<main class="max-w-6xl mx-auto px-4 sm:px-6 py-8 sm:py-10">
  <div class="mb-4">
    <a href="index.html" class="inline-flex items-center gap-1.5 text-sm font-semibold text-brand hover:underline">&larr; Kembali ke Katalog Course</a>
  </div>
  <section class="hero-gradient rounded-3xl p-6 sm:p-10 text-white shadow-lg">
    <div class="relative z-10 grid lg:grid-cols-12 gap-8 items-center">
      <div class="{ 'lg:col-span-7' if cover_fname else 'lg:col-span-12' }">
        <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 border border-white/25 text-xs font-bold mb-4">
          {get_icon_svg("sparkles", "w-3.5 h-3.5")}
          <span>{html.escape(str(level))}</span> &middot; <span>{len(units)} Unit Pembelajaran</span>
        </div>
        <h1 class="text-2xl sm:text-4xl font-extrabold tracking-tight leading-tight">{html.escape(title)}</h1>
        <p class="mt-4 text-blue-50 text-sm sm:text-base leading-relaxed">{_render_inline(summary)}</p>

        <div class="mt-6 flex flex-wrap items-center gap-2.5 text-xs sm:text-sm">
          <span class="px-3 py-1.5 rounded-lg bg-white/15 border border-white/20 font-semibold">{text_cnt} Unit Materi</span>
          <span class="px-3 py-1.5 rounded-lg bg-white/15 border border-white/20 font-semibold">{soal_cnt} Latihan &amp; Evaluasi</span>
          <span class="px-3 py-1.5 rounded-lg bg-amber-400/25 border border-amber-300/40 font-bold" data-progress-text>0 / {len(units)} Unit (0%)</span>
        </div>

        <div class="mt-5 w-full h-2.5 rounded-full bg-white/25 overflow-hidden max-w-md">
          <div class="h-full bg-amber-300 transition-all duration-300" style="width: 0%" data-progress-bar></div>
        </div>

        <div class="mt-7 flex flex-wrap items-center gap-3">
          <a href="units/{first_uid}.html" data-continue-cta
             class="inline-flex items-center justify-center px-6 py-3 rounded-xl bg-white text-brand font-extrabold text-sm sm:text-base hover:bg-blue-50 transition shadow-sm">
            Mulai Belajar &rarr;
          </a>
          <a href="report.html"
             class="inline-flex items-center justify-center px-5 py-3 rounded-xl border border-white/35 bg-white/10 text-white font-semibold text-sm sm:text-base hover:bg-white/20 transition">
            Lihat Kurikulum &amp; Laporan
          </a>
        </div>
      </div>
      {cover_html}
    </div>
  </section>

  {f'<section class="mt-8 bg-white rounded-2xl border border-slate-200 p-6 shadow-2xs"><h2 class="text-lg font-extrabold text-slate-900 mb-4 flex items-center gap-2"><span class="inline-flex items-center justify-center w-7 h-7 rounded-lg bg-blue-50 text-brand">{get_icon_svg("target", "w-4 h-4")}</span><span>Tujuan Pembelajaran Course</span></h2><div class="grid md:grid-cols-2 gap-3">{obj_items}</div></section>' if obj_items else ''}

  <section class="mt-8">
    <div class="flex items-center justify-between mb-4">
      <h2 class="text-xl font-extrabold text-slate-900">Silabus Pembelajaran</h2>
      <span class="text-xs sm:text-sm text-slate-500 font-medium">{len(groups)} Modul &middot; {len(units)} Unit</span>
    </div>
    <div class="space-y-4">
      {"".join(chapter_cards)}
    </div>
  </section>

  {scope_html}
</main>
<footer class="border-t border-slate-200 bg-white mt-12 py-6 text-center text-xs text-slate-500">
  Diekspor otomatis oleh skill <strong>course-export-html</strong> &middot; KaTeX &amp; Latihan Interaktif Offline
</footer>
{footer_js}
</body>
</html>"""


def render_unit_page(
    course_dir: Path,
    plan: dict,
    groups: list[dict],
    units: list[dict],
    idx: int,
    image_sizes: dict[str, int],
    katex_local: bool,
    primary: str,
    secondary: str,
    accent: str,
    course_slug: str,
    img_base_unit: str = "../assets/images",
) -> str:
    unit = units[idx]
    uid = unit["unit_id"]
    utype = unit.get("type", "TIPE_TEXT")
    utitle = unit.get("title", uid)
    course_title = plan.get("course_title", "Course")
    rel_root = "../"

    head = build_head_html(f"{utitle} — {course_title}", rel_root, katex_local, primary, secondary, accent)
    nav = render_top_navbar(course_title, rel_root, show_sidebar_toggle=True, subtitle=utitle)
    sidebar = render_sidebar(groups, uid, rel_root)

    badge_lbl, badge_cls = _unit_badge_meta(utype)
    quiz_js = ""

    if utype == "TIPE_SOAL":
        examples_html, questions_payload = load_soal_unit_data(
            course_dir, unit, rel_root, image_sizes, img_base=img_base_unit
        )
        has_examples = bool(examples_html.strip())
        display_cnt = int((unit.get("params") or {}).get("display_count", 5))
        has_var = any(q.get("variableFormulas") for q in questions_payload)

        tab_buttons = ""
        if has_examples:
            tab_buttons = """<div class="flex border-b border-slate-200 mb-6 gap-2">
  <button type="button" data-soal-tab="examples" class="px-4 py-2.5 text-sm font-bold border-b-2 border-brand text-brand transition">Contoh Soal &amp; Pembahasan</button>
  <button type="button" data-soal-tab="quiz" class="px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-500 hover:text-slate-800 transition">Latihan Interaktif</button>
</div>"""
        else:
            tab_buttons = """<div class="flex border-b border-slate-200 mb-6 gap-2">
  <button type="button" data-soal-tab="quiz" class="px-4 py-2.5 text-sm font-bold border-b-2 border-brand text-brand transition">Evaluasi &amp; Latihan Interaktif</button>
</div>"""

        ex_panel = (
            f'<div data-soal-panel="examples" class="lesson-prose bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 shadow-2xs">'
            f'<div class="contoh-card !my-0">{examples_html}</div></div>'
            if has_examples
            else ""
        )
        quiz_hidden_cls = "hidden" if has_examples else ""
        shuffle_btn = (
            '<button type="button" id="quiz-shuffle-var" class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold border border-violet-300 bg-violet-50 text-violet-800 hover:bg-violet-100 transition">'
            "Acak Variasi Angka</button>"
            if has_var
            else ""
        )
        pool_toggle_btn = (
            f'<button type="button" id="quiz-toggle-pool" class="px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 transition">'
            f"Tampilkan Semua ({len(questions_payload)} Soal)</button>"
            if len(questions_payload) > display_cnt
            else ""
        )

        body_html = f"""{tab_buttons}
{ex_panel}
<div data-soal-panel="quiz" class="{quiz_hidden_cls}">
  <div class="flex flex-wrap items-center justify-between gap-3 bg-white rounded-2xl border border-slate-200 p-4 mb-5 shadow-2xs">
    <div class="text-sm text-slate-600">
      <span class="font-bold text-slate-900">Bank Soal:</span> {len(questions_payload)} soal tersedia
    </div>
    <div class="flex flex-wrap items-center gap-2">
      {shuffle_btn}
      {pool_toggle_btn}
      <button type="button" id="quiz-check-all" class="px-4 py-2 rounded-lg text-xs sm:text-sm font-bold bg-brand text-white hover:opacity-95 transition">Periksa Semua</button>
    </div>
  </div>
  <div id="quiz-score-banner" class="hidden mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900"></div>
  <div id="interactive-quiz-host"></div>
</div>"""
        q_json = json.dumps(questions_payload, ensure_ascii=False)
        quiz_js = build_quiz_engine_js(uid, q_json, display_cnt)
    else:
        md_file = course_dir / unit.get("output_path", "")
        raw_md = md_file.read_text(encoding="utf-8") if md_file.exists() else f"# {utitle}\n\nMateri belum tersedia."
        prose_html = md_to_html(
            raw_md, rel_root=rel_root, image_sizes=image_sizes, img_base=img_base_unit, enhance_sections=True
        )
        u_icon = get_icon_svg("book", "w-5 h-5")
        banner = (
            f'<div class="unit-hero-banner flex items-center gap-3.5">'
            f'<span class="callout-icon-badge bg-brand text-white">{u_icon}</span>'
            f'<div><div class="text-xs font-extrabold uppercase tracking-wider text-brand">Materi Pembelajaran Interaktif</div>'
            f'<div class="text-xs sm:text-sm text-slate-600">Baca langkah demi langkah, perhatikan kotak Info &amp; Peringatan, lalu tandai selesai.</div></div>'
            f"</div>"
        )
        body_html = f'<article class="lesson-prose bg-white rounded-2xl border border-slate-200 p-6 sm:p-10 shadow-2xs">{banner}{prose_html}</article>'

    mark_btn_html = (
        f'<button type="button" data-mark-unit="{uid}" data-is-done="0" '
        f'class="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg font-semibold text-sm bg-white border border-slate-300 text-slate-700 hover:bg-slate-50 transition">'
        f"Tandai Unit Selesai</button>"
    )

    prev_link = (
        f'<a href="{units[idx - 1]["unit_id"]}.html" class="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 bg-white text-slate-700 font-semibold text-sm hover:bg-slate-50 transition">'
        f"&larr; {html.escape(units[idx - 1]['title'])}</a>"
        if idx > 0
        else '<span></span>'
    )
    next_link = (
        f'<a href="{units[idx + 1]["unit_id"]}.html" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand text-white font-semibold text-sm hover:opacity-95 transition shadow-xs">'
        f"{html.escape(units[idx + 1]['title'])} &rarr;</a>"
        if idx + 1 < len(units)
        else f'<a href="../course.html" class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 text-white font-semibold text-sm hover:bg-emerald-700 transition">Selesai &amp; Kembali ke Info Course &rarr;</a>'
    )

    footer_js = build_common_footer_js(course_slug, [u["unit_id"] for u in units], rel_root)

    return f"""{head}
<body class="bg-slate-50 text-slate-900">
{nav}
<div class="course-shell">
  {sidebar}
  <main class="course-main">
    <div class="max-w-4xl mx-auto">
      <div class="mb-5 flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2 text-xs text-slate-500">
          <a href="../index.html" class="hover:text-brand font-medium">Katalog</a>
          <span>/</span>
          <a href="../course.html" class="hover:text-brand font-medium">Info Course</a>
          <span>/</span>
          <span class="px-2 py-0.5 rounded border font-semibold {badge_cls}">{badge_lbl}</span>
          <span>Unit {idx + 1} dari {len(units)}</span>
        </div>
      </div>

      {body_html}

      <div class="mt-8 bg-white rounded-2xl border border-slate-200 p-5 flex flex-wrap items-center justify-between gap-4 shadow-2xs">
        <div>{mark_btn_html}</div>
        <div class="flex flex-wrap items-center gap-3">
          {prev_link}
          {next_link}
        </div>
      </div>
    </div>
  </main>
</div>
{footer_js}
{quiz_js}
</body>
</html>"""


def render_report_page(
    course_dir: Path,
    plan: dict,
    units: list[dict],
    katex_local: bool,
    primary: str,
    secondary: str,
    accent: str,
    course_slug: str,
    image_sizes: dict[str, int],
    img_base_root: str = "assets/images",
) -> str:
    title = plan.get("course_title", "Course")
    head = build_head_html(f"Laporan Kurikulum — {title}", "", katex_local, primary, secondary, accent)
    nav = render_top_navbar(title, "", show_sidebar_toggle=False, subtitle="Laporan Kurikulum")

    qa_md_path = course_dir / "QA_REVIEW.md"
    readme_path = course_dir / "README.md"
    doc_html = ""
    if qa_md_path.exists():
        doc_html = md_to_html(
            qa_md_path.read_text(encoding="utf-8"),
            rel_root="",
            image_sizes=image_sizes,
            img_base=img_base_root,
        )
    elif readme_path.exists():
        doc_html = md_to_html(
            readme_path.read_text(encoding="utf-8"),
            rel_root="",
            image_sizes=image_sizes,
            img_base=img_base_root,
        )

    rows = []
    for i, u in enumerate(units, 1):
        lbl, cls = _unit_badge_meta(u.get("type", ""))
        rows.append(
            f'<tr><td class="font-mono text-xs">{i}</td>'
            f'<td><a href="units/{u["unit_id"]}.html" class="font-semibold text-brand hover:underline">{html.escape(u.get("title", ""))}</a></td>'
            f'<td><span class="px-2 py-0.5 rounded border text-xs font-semibold {cls}">{lbl}</span></td>'
            f'<td class="text-xs text-slate-600">{html.escape(u.get("output_path", ""))}</td></tr>'
        )

    footer_js = build_common_footer_js(course_slug, [u["unit_id"] for u in units], "")

    return f"""{head}
<body class="bg-slate-50 text-slate-900">
{nav}
<main class="max-w-6xl mx-auto px-4 sm:px-6 py-8 sm:py-10 space-y-8">
  <div class="flex items-center justify-between">
    <div>
      <a href="index.html" class="text-sm font-semibold text-brand hover:underline">&larr; Kembali ke Beranda Course</a>
      <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 mt-2">Peta Kurikulum &amp; Laporan Kualitas</h1>
    </div>
  </div>

  <section class="bg-white rounded-2xl border border-slate-200 p-6 shadow-2xs overflow-x-auto">
    <h2 class="text-lg font-bold text-slate-900 mb-4">Daftar Lengkap Unit ({len(units)})</h2>
    <table class="w-full text-sm text-left border-collapse">
      <thead>
        <tr class="border-b-2 border-slate-200 text-slate-700">
          <th class="py-2 pr-3">#</th>
          <th class="py-2 pr-4">Judul Unit</th>
          <th class="py-2 pr-4">Tipe</th>
          <th class="py-2">Berkas Sumber</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-slate-200">{"".join(rows)}</tbody>
    </table>
  </section>

  {f'<section class="lesson-prose bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 shadow-2xs">{doc_html}</section>' if doc_html else ''}
</main>
{footer_js}
</body>
</html>"""


def export_html_course(
    course_dir: str,
    out_dir: str | None = None,
    bundle_katex: bool = True,
    bundle_images: bool = False,
) -> Path:
    """Export an existing Markdown course directory into a Coursera-style static HTML view."""
    c_dir = Path(course_dir).resolve()
    plan = _load_json(c_dir / "course_plan.json")
    outline = _load_json(c_dir / "outline.json")
    if not plan or not outline:
        raise FileNotFoundError(f"course_plan.json or outline.json not found in {c_dir}")

    dest = Path(out_dir).resolve() if out_dir else (c_dir / "html")
    (dest / "units").mkdir(parents=True, exist_ok=True)

    theme = _load_json(c_dir / "content" / "charts" / "theme.json", {}) or {}
    palette = theme.get("palette") or {}
    primary = palette.get("primary", "#0056D2")
    secondary = palette.get("secondary", "#0D9488")
    accent = palette.get("accent", "#D97706")

    image_sizes = load_image_sizes(c_dir, theme)
    katex_local = copy_course_assets(
        c_dir, dest, bundle_katex, bundle_images, primary, secondary, accent
    )
    if bundle_images:
        img_base_root = "assets/images"
        img_base_unit = "../assets/images"
    else:
        src_images = c_dir / "content" / "images"
        img_base_root = os.path.relpath(src_images, dest).replace(os.sep, "/")
        img_base_unit = os.path.relpath(src_images, dest / "units").replace(os.sep, "/")

    cover_fname = find_cover_filename(c_dir)

    units = [u for u in plan.get("units", []) if u.get("output_path")]
    groups = build_syllabus_groups(outline, units)
    course_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", plan.get("course_id") or c_dir.name).strip("-")

    index_html = render_catalog_index_page(
        plan,
        groups,
        units,
        cover_fname,
        katex_local,
        primary,
        secondary,
        accent,
        course_slug,
        img_base_root=img_base_root,
    )
    (dest / "index.html").write_text(index_html, encoding="utf-8")

    course_html = render_course_info_page(
        plan,
        outline,
        groups,
        units,
        cover_fname,
        katex_local,
        primary,
        secondary,
        accent,
        course_slug,
        img_base_root=img_base_root,
    )
    (dest / "course.html").write_text(course_html, encoding="utf-8")

    for idx, u in enumerate(units):
        u_html = render_unit_page(
            c_dir,
            plan,
            groups,
            units,
            idx,
            image_sizes,
            katex_local,
            primary,
            secondary,
            accent,
            course_slug,
            img_base_unit=img_base_unit,
        )
        (dest / "units" / f"{u['unit_id']}.html").write_text(u_html, encoding="utf-8")

    report_html = render_report_page(
        c_dir,
        plan,
        units,
        katex_local,
        primary,
        secondary,
        accent,
        course_slug,
        image_sizes,
        img_base_root=img_base_root,
    )
    (dest / "report.html").write_text(report_html, encoding="utf-8")

    img_mode = "bundled copy" if bundle_images else "shared source path"
    print(
        f"Exported static HTML course ({len(units)} units, images={img_mode}, KaTeX {'local' if katex_local else 'CDN'}) -> {dest}"
    )
    return dest


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export a finished Markdown course directory to a Coursera-style HTML view."
    )
    parser.add_argument("--course-dir", required=True, help="Course directory containing course_plan.json")
    parser.add_argument("--out-dir", default=None, help="Output HTML directory (default: <course_dir>/html)")
    parser.add_argument(
        "--no-bundle-katex",
        action="store_true",
        help="Use CDN KaTeX links instead of bundling local KaTeX assets",
    )
    parser.add_argument(
        "--bundle-images",
        action="store_true",
        help="Copy content/images into <out_dir>/assets/images instead of linking directly to source images",
    )
    args = parser.parse_args()
    try:
        export_html_course(
            args.course_dir,
            out_dir=args.out_dir,
            bundle_katex=not args.no_bundle_katex,
            bundle_images=args.bundle_images,
        )
        return 0
    except Exception as exc:
        print(f"HTML Export FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
