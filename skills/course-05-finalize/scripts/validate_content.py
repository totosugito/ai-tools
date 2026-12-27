#!/usr/bin/env python3
import argparse
import ast
import glob
import json
import math
import os
import re
import struct
import sys
from urllib.parse import urlparse

ALLOWED_DB_TYPES = {"multiple_choice", "multiple_select", "statement_reasoning"}
ALLOWED_GRADE_PROFILES = {"SD", "SMP", "SMA", "UMUM"}
DEFAULT_ILLUSTRATION_PCT = {"SD": 75, "SMP": 50, "SMA": 35, "UMUM": 25}


def _expected_visual_mins(pct: int) -> tuple[int, int]:
    """Return (min_visuals for TIPE_TEXT, visual_question_min for TIPE_SOAL)."""
    if pct <= 0:
        return (0, 0)
    if pct <= 30:
        return (0, 1)
    if pct <= 60:
        return (1, 1)
    if pct <= 85:
        return (2, 2)
    return (3, 3)
ALLOWED_CALLOUT_PREFIXES = {"Tip", "Info", "Peringatan", "Sukses"}


def _infer_grade_profile(target_level: str) -> str:
    tl = (target_level or "").upper()
    if re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT|KELAS\s+1[0-2])\b", tl):
        return "SMA"
    if re.search(r"\b(?:SMP|MTS|KELAS\s+[7-9])\b", tl):
        return "SMP"
    if re.search(r"\b(?:SD|MI|KELAS\s+[1-6])\b", tl):
        return "SD"
    return "UMUM"
FORBIDDEN_SLANG_RE = re.compile(
    r"\b(?:habis\s+dicoret|dicoret|saling\s+menghilangkan|masuk\s+ke\s+(?:dalam\s+)?perut|"
    r"kurva\s+tabrakan|menembus\s+dinding|garis\s+meleset)\b",
    re.IGNORECASE,
)
CLICHE_GREETING_RE = re.compile(
    r"\b(?:halo\s+adik-adik|apa\s+kabar\s+teman-teman|halo\s+sobat|hai\s+teman-teman)\b",
    re.IGNORECASE,
)
RAW_HTML_RE = re.compile(r"<(?:table|tr|td|th|div|span|br)\b[^>]*>", re.IGNORECASE)
OPTION_LEAK_RE = re.compile(r"\b(?:opsi|jawaban|pilihan)\s+[A-E]\b", re.IGNORECASE)
GFM_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*\|", re.M)
_EXCLUDED_NEGATION_RE = re.compile(
    r"\b(?:tidak\s+membahas|di\s+luar\s+cakupan|bukan\s+cakupan|tidak\s+termasuk|tidak\s+dipelajari)\b",
    re.IGNORECASE,
)


def is_full_page_url(url: str) -> bool:
    """Return True iff url is an http(s) URL pointing to a specific page/resource (not domain-only)."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return bool(parsed.path.strip("/")) or bool(parsed.query.strip())


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _parse_scalar(raw: str):
    val = raw.strip()
    if not val or val in ("null", "~"):
        return None
    if val == "true":
        return True
    if val == "false":
        return False
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _parse_inline_obj(raw: str) -> dict:
    inner = raw.strip()[1:-1].strip()
    out: dict = {}
    if not inner:
        return out
    parts = re.findall(r'(?:[^,"]|"(?:\\.|[^"])*"|\'(?:\\.|[^\'])*\')+', inner)
    for part in parts:
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        out[k.strip().strip('"').strip("'")] = _parse_scalar(v)
    return out


def _parse_inline_list(raw: str) -> list:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    parts = re.findall(r'(?:[^,"]|"(?:\\.|[^"])*"|\'(?:\\.|[^\'])*\')+', inner)
    return [_parse_scalar(p) for p in parts if p.strip()]


def _parse_variable_formulas_block(block: list[str]) -> dict:
    """Parse variableFormulas YAML block supporting both inline and multi-line dicts."""
    vf: dict = {"variables": [], "solutions": {}}
    section = None
    current_var: dict | None = None

    for raw_line in block:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("variables:"):
            section = "variables"
            current_var = None
            continue
        if stripped.startswith("solutions:"):
            if current_var is not None:
                vf["variables"].append(current_var)
                current_var = None
            section = "solutions"
            continue

        if section == "variables":
            if stripped.startswith("- {") and stripped.endswith("}"):
                if current_var is not None:
                    vf["variables"].append(current_var)
                    current_var = None
                vf["variables"].append(_parse_inline_obj(stripped[2:]))
            elif stripped.startswith("- "):
                if current_var is not None:
                    vf["variables"].append(current_var)
                current_var = {}
                rest = stripped[2:].strip()
                if ":" in rest:
                    sk, sv = rest.split(":", 1)
                    current_var[sk.strip().strip('"').strip("'")] = _parse_scalar(sv)
            elif stripped == "-":
                if current_var is not None:
                    vf["variables"].append(current_var)
                current_var = {}
            elif ":" in stripped and current_var is not None:
                sk, sv = stripped.split(":", 1)
                current_var[sk.strip().strip('"').strip("'")] = _parse_scalar(sv)
        elif section == "solutions" and ":" in stripped:
            sk, sv = stripped.split(":", 1)
            vf["solutions"][sk.strip().strip('"').strip("'")] = _parse_scalar(sv)

    if current_var is not None:
        vf["variables"].append(current_var)
    return vf


def _parse_frontmatter(raw_md: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_md, re.S)
    if not m:
        return {}, raw_md
    yaml_text, body = m.group(1), m.group(2)
    try:
        import yaml  # type: ignore

        meta = yaml.safe_load(yaml_text) or {}
        if isinstance(meta, dict):
            return meta, body
    except Exception:
        pass

    meta: dict = {}
    lines = yaml_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" in line and not line.startswith(" "):
            k, rest = line.split(":", 1)
            key, val = k.strip(), rest.strip()
            if val:
                if val.startswith("[") and val.endswith("]"):
                    meta[key] = _parse_inline_list(val)
                else:
                    meta[key] = _parse_scalar(val)
                i += 1
            else:
                block: list[str] = []
                i += 1
                while i < len(lines) and (lines[i].startswith(" ") or not lines[i].strip()):
                    if lines[i].strip():
                        block.append(lines[i])
                    i += 1
                if key == "tags":
                    meta[key] = [_parse_scalar(b.strip()[2:]) for b in block if b.strip().startswith("- ")]
                elif key == "variableFormulas":
                    meta[key] = _parse_variable_formulas_block(block)
                else:
                    meta[key] = "\n".join(block)
        else:
            i += 1
    return meta, body


def _split_sections(body: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current = None
    buf: list[str] = []
    for line in body.splitlines():
        hm = re.match(r"^##\s+(.+?)\s*$", line)
        if hm:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current = hm.group(1).strip()
            buf = []
        elif current is not None:
            buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


def _get_image_width(path: str) -> int | None:
    """Return image width in pixels via Pillow or stdlib PNG/GIF/JPEG header parser."""
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as im:
            return im.size[0]
    except Exception:
        pass

    try:
        with open(path, "rb") as f:
            head = f.read(30)
            if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
                return struct.unpack(">I", head[16:20])[0]
            if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
                return struct.unpack("<H", head[6:8])[0]
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP" and len(head) >= 25:
                chunk = head[12:16]
                if chunk == b"VP8X" and len(head) >= 27:
                    return int.from_bytes(head[24:27], "little") + 1
                if chunk == b"VP8L" and head[20] == 0x2F:
                    b0 = struct.unpack("<I", head[21:25])[0]
                    return (b0 & 0x3FFF) + 1
                if chunk == b"VP8 " and len(head) >= 28 and head[23:26] == b"\x9d\x01\x2a":
                    return struct.unpack("<H", head[26:28])[0] & 0x3FFF
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(1)
                    while b == b"\xff":
                        b = f.read(1)
                    if not b:
                        break
                    marker = b[0]
                    if marker in (0xD9, 0xDA):
                        break
                    if marker == 0x01 or 0xD0 <= marker <= 0xD7:
                        continue
                    seg_len_raw = f.read(2)
                    if len(seg_len_raw) < 2:
                        break
                    seg_len = struct.unpack(">H", seg_len_raw)[0]
                    if seg_len < 2:
                        break
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                        sof = f.read(5)
                        if len(sof) >= 5:
                            return struct.unpack(">H", sof[3:5])[0]
                        break
                    f.seek(seg_len - 2, os.SEEK_CUR)
    except OSError:
        return None
    return None


def _check_full_urls(
    label: str,
    txt: str,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    def _report(msg: str) -> None:
        (errors if strict_db else warnings).append(msg)

    seen_bad: set[str] = set()
    for m in re.finditer(r"\[[^\]]*\]\((https?://[^)\s]+)\)", txt):
        u = m.group(1).strip()
        if not is_full_page_url(u) and u not in seen_bad:
            seen_bad.add(u)
            _report(f"{label}: URL '{u}' is domain-only; must be a full page/article URL")

    in_ref = False
    for line in txt.splitlines():
        if re.match(r"^##\s+Referensi\b", line.strip()):
            in_ref = True
            continue
        if in_ref and re.match(r"^##\s+", line.strip()):
            in_ref = False
        if in_ref or "Sumber:" in line or "Source URL:" in line:
            for m in re.finditer(r"https?://[^\s)>*`]+", line):
                u = m.group(0).rstrip(".,;")
                if not is_full_page_url(u) and u not in seen_bad:
                    seen_bad.add(u)
                    _report(f"{label}: reference URL '{u}' is domain-only; must be a full page/article URL")


def _check_grade_alignment(
    label: str,
    txt: str,
    target_level: str,
    excluded_terms: list[str],
    warnings: list[str],
    grade_profile: str = "",
) -> None:
    eff_profile = grade_profile or _infer_grade_profile(target_level)
    is_sma = eff_profile == "SMA"
    is_smp = eff_profile == "SMP"
    is_sd = eff_profile == "SD"

    body_no_ref = re.split(r"^##\s+Referensi\b", txt, maxsplit=1, flags=re.M)[0]

    if is_sd or is_smp:
        adv_hits = re.findall(
            r"(?:\\int\b|\\lim\b|\\frac\{d\}\{dx\}|\\partial\b|matriks\s+invers|filogenetik\s+molekuler|\bdiferensial\b)",
            body_no_ref,
            re.IGNORECASE,
        )
        if adv_hits:
            warnings.append(
                f"{label}: detected higher-grade marker(s) {sorted(set(adv_hits))} for target_level '{target_level}'"
            )

    for term in excluded_terms:
        clean = term.strip()
        if len(clean) < 6:
            continue
        pat = re.compile(r"\b" + re.escape(clean) + r"\b", re.IGNORECASE)
        for line in body_no_ref.splitlines():
            if _EXCLUDED_NEGATION_RE.search(line):
                continue
            if pat.search(line):
                warnings.append(
                    f"{label}: possible scope_boundaries.excluded term '{clean}' found for target_level '{target_level}'"
                )
                break

    if is_sd or is_smp or is_sma:
        prose_lines = [
            ln.strip()
            for ln in re.sub(r"\$\$.*?\$\$", " ", body_no_ref, flags=re.S).splitlines()
            if ln.strip()
            and not ln.lstrip().startswith(("#", "|", "![", ">", "---", "- ", "* "))
        ]
        prose_txt = " ".join(prose_lines)
        sents = [s.strip() for s in re.split(r"[.!?]+", prose_txt) if len(s.strip().split()) >= 4]
        if len(sents) >= 3:
            avg_w = sum(len(re.findall(r"\b\w+\b", s)) for s in sents) / len(sents)
            limit = 24 if is_sd else (28 if is_smp else 34)
            if avg_w > limit:
                warnings.append(
                    f"{label}: average sentence length {avg_w:.1f} words exceeds readability guideline ({limit}) for '{eff_profile}'"
                )


def _check_global_prose_rules(
    label: str,
    txt: str,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    def _report(msg: str) -> None:
        (errors if strict_db else warnings).append(msg)

    if RAW_HTML_RE.search(txt):
        errors.append(f"{label}: raw HTML tag (<table/tr/td/div/span/br>) is forbidden; use GFM Markdown")

    slang = FORBIDDEN_SLANG_RE.search(txt)
    if slang:
        _report(f"{label}: non-scientific/mechanical slang '{slang.group(0)}' violates writing_standards.md")

    greeting = CLICHE_GREETING_RE.search(txt)
    if greeting:
        _report(f"{label}: cliché greeting '{greeting.group(0)}' violates writing_standards.md")

    for block in re.findall(r"\$\$(.*?)\$\$", txt, re.S):
        if len(re.findall(r"\\begin\{aligned\}", block)) >= 2:
            _report(f"{label}: nested \\begin{{aligned}} detected inside $$...$$")
        if re.search(r"\\quad\s*\\text\{", block):
            _report(f"{label}: '\\quad \\text{{...}}' inside $$...$$ violates writing_standards.md")
        if re.search(r"\.\.\.\s*=", block):
            _report(f"{label}: lazy ellipsis '... =' detected inside $$...$$")
        for raw_line in block.split(r"\\"):
            clean_line = re.sub(r"\\text\{[^}]*\}", "", raw_line)
            if clean_line.count("=") >= 2:
                _report(f"{label}: horizontal '=' chain detected inside $$...$$ ('{raw_line.strip()[:60]}...')")
                break

    for m in re.finditer(r"^>\s*\*\*([^:*\n]+):\*\*(.*)$", txt, re.M):
        prefix = m.group(1).strip()
        rest = m.group(2).strip()
        if prefix not in ALLOWED_CALLOUT_PREFIXES:
            warnings.append(
                f"{label}: callout prefix '**{prefix}:**' is not in standard {sorted(ALLOWED_CALLOUT_PREFIXES)}"
            )
        elif not rest:
            warnings.append(f"{label}: BlockNote callout '**{prefix}:**' has empty content on the prefix line")

    txt_no_ph = re.sub(r"\{\{[^}]+\}\}", "", txt)
    bad_rp = re.findall(r"(?:\\text\{Rp\}|\bRp)\s*-?\d{4,}(?!\.\d)\b", txt_no_ph)
    if bad_rp:
        warnings.append(
            f"{label}: currency amount(s) {sorted(set(bad_rp))[:3]} lack dot thousands separator (e.g. Rp1.000.000)"
        )


def _is_icon_image(img_ref: str) -> bool:
    fname = os.path.basename(img_ref.split("?")[0]).lower()
    return fname.startswith(("icon_", "ikon_")) or "_icon_" in fname or "_ikon_" in fname


def _check_images_and_captions(
    label: str,
    txt: str,
    base_dir: str,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    lines = txt.splitlines()
    table_has_standalone_icon_col = False
    table_icon_col_warned = False
    for idx, line in enumerate(lines):
        in_table_row = line.lstrip().startswith("|")
        if not in_table_row:
            table_has_standalone_icon_col = False
            table_icon_col_warned = False
        elif idx + 1 < len(lines) and GFM_TABLE_SEP_RE.match(lines[idx + 1].strip()):
            headers = [c.strip().strip("*` ").lower() for c in line.strip().strip("|").split("|")]
            table_has_standalone_icon_col = any(h in {"ikon", "icon", "gambar", "simbol"} for h in headers)
            table_icon_col_warned = False
        for m in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", line):
            alt, img_ref = m.group(1).strip(), m.group(2).strip()
            is_icon = _is_icon_image(img_ref)
            is_svg = img_ref.split("?")[0].lower().endswith(".svg")
            if not img_ref.startswith(("http://", "https://", "data:")):
                img_abs = os.path.normpath(os.path.join(base_dir, img_ref))
                if not os.path.exists(img_abs):
                    errors.append(f"{label}: broken local image link '{img_ref}' -> expected at {img_abs}")
                elif is_icon:
                    if not is_svg:
                        iw = _get_image_width(img_abs)
                        if iw is None:
                            warnings.append(f"{label}: could not determine pixel width for icon '{img_ref}'")
                        elif iw > 128:
                            warnings.append(
                                f"{label}: icon image '{img_ref}' width={iw}px exceeds recommended 128px "
                                "(resize to <=48px or run optimize_images.py)"
                            )
                    size_kb = os.path.getsize(img_abs) / 1024.0
                    if size_kb > 40:
                        warnings.append(
                            f"{label}: icon image '{img_ref}' size={size_kb:.0f}KB exceeds recommended 40KB "
                            "(run optimize_images.py)"
                        )
                else:
                    iw = _get_image_width(img_abs)
                    if iw is None:
                        warnings.append(f"{label}: could not determine pixel width for image '{img_ref}'")
                    elif iw < 400:
                        msg = f"{label}: image '{img_ref}' width={iw}px is below 400px minimum"
                        (errors if strict_db else warnings).append(msg)
                    else:
                        fname_l = os.path.basename(img_abs).lower()
                        is_wide = fname_l.startswith(("cover", "peta_materi", "roadmap")) or "_wide_" in fname_l
                        max_w_warn = 1280 if is_wide else 1000
                        max_kb_warn = 350 if is_wide else 250
                        if iw > max_w_warn:
                            warnings.append(
                                f"{label}: image '{img_ref}' width={iw}px exceeds recommended {max_w_warn}px "
                                "(use proportional sizing or run optimize_images.py)"
                            )
                        size_kb = os.path.getsize(img_abs) / 1024.0
                        if size_kb > max_kb_warn:
                            warnings.append(
                                f"{label}: image '{img_ref}' size={size_kb:.0f}KB exceeds recommended {max_kb_warn}KB "
                                "(run optimize_images.py)"
                            )
            if is_icon and in_table_row:
                if table_has_standalone_icon_col and not table_icon_col_warned:
                    warnings.append(
                        f"{label}: table uses standalone 'Ikon/Icon/Gambar' column for '{img_ref}'; "
                        "attach per-item icons inline in the label/Subbab cell instead (e.g. '| ![...](...) **A** |')"
                    )
                    table_icon_col_warned = True
                if not alt:
                    warnings.append(f"{label}: icon image '{img_ref}' has empty alt text")
                continue

            if len(alt) < 10:
                warnings.append(f"{label}: image alt text '{alt}' is short (<10 chars); use descriptive alt text")

            trailing = line[m.end():].strip()
            if trailing:
                msg = f"{label}: text follows image '{img_ref}' on the same line (renders beside image)"
                (errors if strict_db else warnings).append(msg)
            elif idx + 1 < len(lines) and lines[idx + 1].strip() != "":
                msg = f"{label}: missing blank line after image '{img_ref}' before caption/text (renders beside image)"
                (errors if strict_db else warnings).append(msg)

            caption_line = ""
            look = idx + 1
            seen_nonempty = 0
            while look < len(lines) and seen_nonempty < 2:
                s = lines[look].strip()
                if s:
                    seen_nonempty += 1
                    if s.startswith("*") and s.endswith("*"):
                        caption_line = s
                        break
                look += 1

            if not caption_line:
                msg = f"{label}: image '{img_ref}' missing descriptive italic caption below it"
                (errors if strict_db else warnings).append(msg)
            elif re.fullmatch(
                r"\*(?:ilustrasi\s+internal|grafik\s+echarts\s+internal)\*", caption_line, re.IGNORECASE
            ):
                msg = (
                    f"{label}: bare caption {caption_line} has no description; "
                    "use '*Gambar: <deskripsi isi>.*'"
                )
                (errors if strict_db else warnings).append(msg)
            elif len(caption_line.strip("* ")) < 15:
                warnings.append(f"{label}: image caption '{caption_line}' is too short; write a descriptive caption")


def _stem_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text.lower())
    cleaned = re.sub(r"\{\{[^}]+\}\}", "VAR", cleaned)
    return {t for t in re.findall(r"[a-z0-9_]+", cleaned) if len(t) > 2}


def _count_storyboard_beats(txt: str) -> int:
    """Count Markdown table data rows in storyboard tables (bolded or unbolded)."""
    lines = txt.splitlines()
    max_rows = 0
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("|") and i + 1 < len(lines) and GFM_TABLE_SEP_RE.match(lines[i + 1].strip()):
            col_count = len([c for c in line.strip("|").split("|")])
            i += 2
            rows = 0
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows += 1
                i += 1
            if col_count >= 3:
                max_rows = max(max_rows, rows)
            continue
        i += 1
    return max_rows


_SAFE_MATH_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "min": min,
    "max": max,
    "pow": pow,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "gcd": math.gcd,
}

_SAFE_BIN_OPS = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod: lambda a, b: a % b,
    ast.Pow: lambda a, b: a**b,
}


def _eval_mathjs_expr(expr: str, env: dict[str, float]) -> float:
    """Safely evaluate a pure MathJS arithmetic expression against numeric variables."""
    py_expr = expr.strip().replace("^", "**")
    tree = ast.parse(py_expr, mode="eval")

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValueError(f"unsupported constant {node.value!r}")
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in env:
                return float(env[node.id])
            if node.id == "pi":
                return math.pi
            if node.id == "e":
                return math.e
            raise ValueError(f"undefined symbol '{node.id}'")
        if isinstance(node, ast.UnaryOp):
            operand = _eval(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise ValueError(f"unsupported unary operator {type(node.op).__name__}")
        if isinstance(node, ast.BinOp):
            fn = _SAFE_BIN_OPS.get(type(node.op))
            if fn is None:
                raise ValueError(f"unsupported binary operator {type(node.op).__name__}")
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("exponent too large")
            return float(fn(left, right))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.keywords:
                raise ValueError("unsupported function call")
            func = _SAFE_MATH_FUNCS.get(node.func.id)
            if func is None:
                raise ValueError(f"unsupported function '{node.func.id}'")
            args = [_eval(a) for a in node.args]
            if node.func.id == "gcd":
                int_args: list[int] = []
                for a in args:
                    if abs(a - round(a)) > 1e-9:
                        raise ValueError("gcd requires integer arguments")
                    int_args.append(int(round(a)))
                return float(func(*int_args))
            return float(func(*args))
        raise ValueError(f"unsupported expression syntax {type(node).__name__}")

    result = _eval(tree)
    if not math.isfinite(result):
        raise ValueError("non-finite result")
    return result


def _format_eval_num(val: float) -> str:
    """Format evaluated numeric solution cleanly for duplicate-option comparison."""
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.6g}"


def _validate_variable_formulas(
    qlabel: str,
    vf: dict,
    sections: dict[str, str],
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    def _report(msg: str) -> None:
        (errors if strict_db else warnings).append(msg)

    var_sets = vf.get("variables") or []
    if len(var_sets) < 5:
        errors.append(f"{qlabel}: variableFormulas.variables has {len(var_sets)} set(s), minimum is 5")

    sols = vf.get("solutions") or {}
    syntax_bad_keys: set[str] = set()
    if isinstance(sols, dict):
        for sk, expr in sols.items():
            if not isinstance(expr, str):
                continue
            bad_expr = False
            if re.search(r"\?[^:\n]+:", expr):
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden ternary '? :'")
                bad_expr = True
            if "===" in expr or "!==" in expr:
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden comparison '==='/'!=='")
                bad_expr = True
            if "Math." in expr:
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden 'Math.' prefix")
                bad_expr = True
            if re.search(r"(?:\+\s*['\"]|['\"]\s*\+)", expr):
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden string concatenation")
                bad_expr = True
            if bad_expr:
                syntax_bad_keys.add(sk)

    sol_keys = set(sols.keys()) if isinstance(sols, dict) else set()
    dict_sets = [vs for vs in var_sets if isinstance(vs, dict)]

    all_sec_text = "\n".join(
        sections.get(s, "")
        for s in ("Soal", "Alasan", "Opsi", "Pembahasan: Cara Konseptual", "Pembahasan: Trik Cepat")
    )
    used_vars = set(re.findall(r"\{\{\{?([a-zA-Z0-9_]+)\}?\}\}", all_sec_text))
    for vname in sorted(used_vars):
        if vname in sol_keys:
            continue
        if not dict_sets or not all(vname in vs for vs in dict_sets):
            errors.append(
                f"{qlabel}: placeholder '{{{{{vname}}}}}' is not defined in every variableFormulas.variables set or solutions"
            )

    unwrapped = re.findall(r"[_^]\{\{[a-zA-Z0-9_]+\}\}", all_sec_text)
    if unwrapped:
        _report(
            f"{qlabel}: unwrapped sub/superscript placeholder {unwrapped[0]} (must use triple braces _{{{{var}}}} / ^{{{{var}}}})"
        )

    for sec_name in ("Pembahasan: Cara Konseptual", "Pembahasan: Trik Cepat"):
        sec_txt = sections.get(sec_name, "")
        for tip_line in re.findall(r"^>\s*\*\*Tip:\*\*.*$", sec_txt, re.M):
            if "{{" in tip_line:
                _report(f"{qlabel}: '> **Tip:**' must use general formula without '{{{{...}}}}' placeholders")
                break

    raw_options = re.findall(r"^\s*-\s*\[[ xX]\]\s*(.+)$", sections.get("Opsi", ""), re.M)
    for set_idx, vs in enumerate(dict_sets, 1):
        env: dict[str, float] = {}
        val_map: dict[str, str] = {}
        for vk, vv in vs.items():
            val_map[str(vk)] = str(vv)
            if isinstance(vv, bool):
                continue
            if isinstance(vv, (int, float)):
                env[str(vk)] = float(vv)
            elif isinstance(vv, str):
                try:
                    env[str(vk)] = float(vv.strip())
                except ValueError:
                    pass

        set_failed = False
        if isinstance(sols, dict):
            for sk, expr in sols.items():
                if not isinstance(expr, str) or sk in syntax_bad_keys:
                    if sk in syntax_bad_keys:
                        set_failed = True
                    continue
                try:
                    val = _eval_mathjs_expr(expr, env)
                    env[str(sk)] = val
                    val_map[str(sk)] = _format_eval_num(val)
                except (SyntaxError, ValueError, ZeroDivisionError, KeyError, TypeError, OverflowError) as e:
                    _report(f"{qlabel}: variableFormulas.solutions.{sk} failed on variables[{set_idx}] ({e})")
                    set_failed = True

        if not set_failed and len(raw_options) >= 2:
            seen_opts: set[str] = set()
            for opt in raw_options:
                rendered = re.sub(
                    r"\{\{\{?([a-zA-Z0-9_]+)\}?\}\}",
                    lambda m: val_map.get(m.group(1), m.group(0)),
                    opt,
                )
                norm = " ".join(rendered.split()).lower()
                if norm in seen_opts:
                    _report(f"{qlabel}: duplicate rendered option '{rendered.strip()}' on variableFormulas.variables[{set_idx}]")
                    break
                seen_opts.add(norm)


def _validate_db_pool(
    uid: str,
    course_dir: str,
    qdir_rel: str,
    compiled_txt: str,
    params: dict,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
    target_level: str = "",
    grade_profile: str = "",
    illustration_pct: int | None = None,
) -> None:
    def _report(msg: str) -> None:
        (errors if strict_db else warnings).append(msg)

    qdir_abs = os.path.join(course_dir, qdir_rel)
    pool_dir = os.path.join(qdir_abs, "pool")
    q_files = sorted(glob.glob(os.path.join(pool_dir, "q*.md")))
    if not q_files:
        errors.append(f"{uid}: questions_dir '{qdir_rel}' has no pool/q*.md files")
        return

    if len(q_files) < 5:
        errors.append(f"{uid}: pool has {len(q_files)} question(s), minimum required is 5")

    want_q = params.get("exercise_count")
    if want_q is not None and len(q_files) != want_q:
        errors.append(f"{uid}: pool question count={len(q_files)}, expected {want_q}")

    tl_upper = (target_level or "").upper()
    expect_sma_5 = bool(re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT)\b", tl_upper))
    expect_sd_smp_4 = bool(re.search(r"\b(?:SD|SMP|MI|MTS)\b", tl_upper)) and not expect_sma_5

    seen_stems: list[tuple[str, set[str]]] = []
    visual_q_count = 0
    diff_counts = {"easy": 0, "medium": 0, "hard": 0}

    for qpath in q_files:
        qname = os.path.basename(qpath)
        qlabel = f"{uid}/{qname}"
        with open(qpath, "r", encoding="utf-8") as f:
            raw = f.read()

        _check_global_prose_rules(qlabel, raw, errors, warnings, strict_db)
        _check_full_urls(qlabel, raw, errors, warnings, strict_db)
        meta, body = _parse_frontmatter(raw)
        sections = _split_sections(body)

        qtype = meta.get("type")
        if qtype not in ALLOWED_DB_TYPES:
            errors.append(f"{qlabel}: invalid or disabled type '{qtype}' (allowed: {sorted(ALLOWED_DB_TYPES)})")
        diff = meta.get("difficulty")
        if diff not in ("easy", "medium", "hard"):
            errors.append(f"{qlabel}: invalid difficulty '{diff}'")
        else:
            diff_counts[diff] += 1

        tags = meta.get("tags")
        if not isinstance(tags, list) or not tags:
            errors.append(f"{qlabel}: missing non-empty YAML 'tags' list")
        elif len(tags) > 3:
            warnings.append(f"{qlabel}: YAML 'tags' has {len(tags)} items (spec recommends 1-3)")

        for req_key in ("maxScore", "scoringStrategy", "requiredTier", "isActive"):
            if req_key not in meta:
                _report(f"{qlabel}: missing required DB frontmatter key '{req_key}'")

        if "variableFormulas" not in meta:
            errors.append(f"{qlabel}: missing 'variableFormulas' key (use null for conceptual questions)")
        elif isinstance(meta["variableFormulas"], dict):
            _validate_variable_formulas(qlabel, meta["variableFormulas"], sections, errors, warnings, strict_db)

        soal = sections.get("Soal", "")
        opsi = sections.get("Opsi", "")
        pemb = sections.get("Pembahasan: Cara Konseptual", "")
        trik = sections.get("Pembahasan: Trik Cepat", "")

        if not soal:
            errors.append(f"{qlabel}: missing '## Soal' section")
        if qtype == "statement_reasoning" and not sections.get("Alasan", ""):
            errors.append(f"{qlabel}: statement_reasoning requires '## Alasan' section")

        if not opsi:
            errors.append(f"{qlabel}: missing '## Opsi' section")
        else:
            opt_matches = re.findall(r"^\s*-\s+\[([xX ])\]\s+(.+)$", opsi, re.M)
            correct_cnt = sum(1 for mark, _ in opt_matches if mark.lower() == "x")
            opt_texts = [txt_o.strip() for _, txt_o in opt_matches]
            if correct_cnt == 0:
                errors.append(f"{qlabel}: no correct option '- [x]' in '## Opsi'")
            elif qtype in ("multiple_choice", "statement_reasoning") and correct_cnt != 1:
                errors.append(f"{qlabel}: {qtype} must have exactly 1 '- [x]', found {correct_cnt}")
            elif qtype == "multiple_select" and correct_cnt < 2:
                warnings.append(f"{qlabel}: multiple_select typically has >= 2 '- [x]' options (found {correct_cnt})")

            if qtype == "statement_reasoning":
                if len(opt_texts) != 2 or {t.lower() for t in opt_texts} != {"benar", "salah"}:
                    _report(
                        f"{qlabel}: statement_reasoning must have exactly 2 options ('Benar' and 'Salah'), found {opt_texts}"
                    )
            elif qtype == "multiple_choice":
                if len(opt_texts) < 2:
                    errors.append(f"{qlabel}: multiple_choice has only {len(opt_texts)} option(s)")
                elif expect_sma_5 and len(opt_texts) != 5:
                    warnings.append(f"{qlabel}: target_level '{target_level}' expects 5 options for multiple_choice (found {len(opt_texts)})")
                elif expect_sd_smp_4 and len(opt_texts) != 4:
                    warnings.append(f"{qlabel}: target_level '{target_level}' expects 4 options for multiple_choice (found {len(opt_texts)})")

        if not pemb:
            errors.append(f"{qlabel}: missing '## Pembahasan: Cara Konseptual'")
        else:
            full_pemb = pemb + "\n" + trik
            leak = OPTION_LEAK_RE.search(full_pemb)
            if leak:
                errors.append(f"{qlabel}: solution leaks option letter ('{leak.group(0)}')")
            if not re.search(r"Jadi,[^\n]*\badalah\b", pemb, re.IGNORECASE):
                _report(f"{qlabel}: missing DB conclusion pattern ('Jadi, ... adalah ...') in Cara Konseptual")

        soal_imgs = {os.path.basename(m.group(1).strip()) for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", soal)}
        if soal_imgs:
            pemb_imgs = {
                os.path.basename(m.group(1).strip())
                for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", pemb + "\n" + trik)
            }
            repeated = soal_imgs & pemb_imgs
            if repeated:
                _report(f"{qlabel}: stimulus image(s) {sorted(repeated)} repeated in Pembahasan (only allowed in ## Soal)")

        non_icon_soal_imgs = [
            m.group(1).strip()
            for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", soal)
            if not _is_icon_image(m.group(1).strip())
        ]
        if non_icon_soal_imgs or GFM_TABLE_SEP_RE.search(soal):
            visual_q_count += 1

        _check_images_and_captions(qlabel, raw, pool_dir, errors, warnings, strict_db)

        toks = _stem_tokens(soal)
        if len(toks) >= 5:
            for prev_name, prev_toks in seen_stems:
                overlap = len(toks & prev_toks) / max(1, len(toks | prev_toks))
                if overlap >= 0.85:
                    errors.append(f"{qlabel}: stem too similar ({overlap:.0%}) to {prev_name}; violates anti-duplicate")
                    break
            seen_stems.append((qname, toks))

    examples_path = os.path.join(qdir_abs, "examples.md")
    want_examples = params.get("example_count", 0) or 0
    if want_examples > 0 and not os.path.exists(examples_path):
        _report(f"{uid}: params.example_count={want_examples} but missing {qdir_rel}/examples.md")
    elif os.path.exists(examples_path):
        with open(examples_path, "r", encoding="utf-8") as f:
            ex_txt = f.read()
        _check_global_prose_rules(f"{uid}/examples.md", ex_txt, errors, warnings, strict_db)
        _check_full_urls(f"{uid}/examples.md", ex_txt, errors, warnings, strict_db)
        _check_images_and_captions(f"{uid}/examples.md", ex_txt, qdir_abs, errors, warnings, strict_db)

    eff_ill = (
        illustration_pct
        if illustration_pct is not None
        else DEFAULT_ILLUSTRATION_PCT.get(grade_profile, 50)
    )
    _, exp_soal_vis = _expected_visual_mins(eff_ill)
    vis_min = params.get("visual_question_min")
    eff_vis_min = (
        vis_min
        if isinstance(vis_min, int)
        else (exp_soal_vis if exp_soal_vis > 0 and len(q_files) >= 5 else None)
    )
    if eff_vis_min is not None and eff_vis_min > 0 and visual_q_count < eff_vis_min:
        warnings.append(
            f"{uid}: pool has {visual_q_count} visual question(s), below expected minimum={eff_vis_min}"
            + (f" (grade_profile='{grade_profile}', illustration_pct={eff_ill}%)" if vis_min is None else "")
        )

    want_mix = params.get("difficulty_mix")
    if isinstance(want_mix, dict):
        for dk in ("easy", "medium", "hard"):
            if dk in want_mix and diff_counts[dk] != want_mix[dk]:
                warnings.append(
                    f"{uid}: difficulty '{dk}' count={diff_counts[dk]} differs from params.difficulty_mix={want_mix[dk]}"
                )

    # Verify compiled output Markdown matches pool size (sequential default or legacy split)
    include_sol = params.get("include_solutions", True)
    seq_matches = list(re.finditer(r"^### Soal (\d+)\b", compiled_txt, re.M))
    if seq_matches:
        nums = [int(m.group(1)) for m in seq_matches]
        expected_nums = list(range(1, len(q_files) + 1))
        if nums != expected_nums:
            errors.append(
                f"{uid}: compiled sequential questions numbered {nums}, expected {expected_nums} (re-run compile_soal_md.py)"
            )
        if include_sol:
            ref_match = re.search(r"^## Referensi\b", compiled_txt, re.M)
            tail_end = ref_match.start() if ref_match else len(compiled_txt)
            for idx, m in enumerate(seq_matches):
                block_end = seq_matches[idx + 1].start() if idx + 1 < len(seq_matches) else tail_end
                block = compiled_txt[m.start():block_end]
                q_num = m.group(1)
                if "#### Kunci Jawaban" not in block:
                    errors.append(f"{uid}: Soal {q_num} missing sequential '#### Kunci Jawaban'")
                if "#### Pembahasan: Cara Konseptual" not in block:
                    errors.append(f"{uid}: Soal {q_num} missing sequential '#### Pembahasan: Cara Konseptual'")
    else:
        q_cnt = len(re.findall(r"^### \d+\.", compiled_txt, re.M))
        ans_cnt = len(re.findall(r"^### Pembahasan Soal \d+", compiled_txt, re.M))
        if q_cnt != len(q_files):
            errors.append(f"{uid}: compiled file has {q_cnt} exercise(s), pool has {len(q_files)} (re-run compile_soal_md.py)")
        if include_sol and ans_cnt != len(q_files):
            errors.append(f"{uid}: compiled file has {ans_cnt} solution block(s), expected {len(q_files)}")
        if q_cnt == len(q_files):
            warnings.append(f"{uid}: compiled output uses legacy split layout; re-run compile_soal_md.py for sequential layout")

    leftover = re.findall(r"\{\{[a-zA-Z0-9_]+\}\}", compiled_txt)
    if leftover:
        _report(f"{uid}: compiled output has unresolved placeholder(s): {sorted(set(leftover))}")


def validate_content(
    course_dir: str,
    strict_planned: bool = False,
    strict_db: bool = False,
) -> tuple[list[str], list[str]]:
    plan_path = os.path.join(course_dir, "course_plan.json")
    if not os.path.exists(plan_path):
        raise FileNotFoundError(f"course_plan.json not found in {course_dir}")

    plan = load_json(plan_path)
    target_level = plan.get("target_level", "")
    raw_profile = plan.get("grade_profile")
    if raw_profile is not None and raw_profile not in ALLOWED_GRADE_PROFILES:
        raise ValueError(f"Invalid grade_profile '{raw_profile}' (expected {sorted(ALLOWED_GRADE_PROFILES)})")
    grade_profile = raw_profile or _infer_grade_profile(target_level)
    raw_ill = plan.get("illustration_pct")
    if raw_ill is not None and (isinstance(raw_ill, bool) or not isinstance(raw_ill, int) or not (0 <= raw_ill <= 100)):
        raise ValueError(f"Invalid illustration_pct '{raw_ill}' (expected integer 0..100)")
    eff_ill = raw_ill if raw_ill is not None else DEFAULT_ILLUSTRATION_PCT.get(grade_profile, 50)
    exp_text_vis, _ = _expected_visual_mins(eff_ill)
    excluded_terms = plan.get("scope_boundaries", {}).get("excluded", []) or []
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    for u in plan.get("units", []):
        uid = u["unit_id"]
        status = u.get("status")
        utype = u.get("type")
        params = u.get("params", {})

        if status in ("planned", "in_progress"):
            msg = f"{uid} ({utype}): still status='{status}'"
            if strict_planned:
                errors.append(msg)
            else:
                warnings.append(msg)
            continue
        if status == "skipped":
            continue

        prov = u.get("provenance")
        if prov is not None:
            if not isinstance(prov, dict):
                errors.append(f"{uid}: unit provenance must be an object")
            else:
                valid_p = True
                total_p = 0.0
                for pk in ("local_pct", "web_ref_pct", "ai_pct"):
                    pv = prov.get(pk)
                    if not isinstance(pv, (int, float)) or not (0 <= pv <= 100):
                        errors.append(f"{uid}: provenance.{pk} must be a number in [0, 100]")
                        valid_p = False
                    else:
                        total_p += pv
                if valid_p and abs(total_p - 100) > 1e-6:
                    errors.append(f"{uid}: provenance percentages must sum to 100 (got {total_p})")
        else:
            warnings.append(
                f"{uid}: missing 'provenance' breakdown (pass --local-pct/--web-pct/--ai-pct to unit_helper.py mark)"
            )

        fpath = os.path.join(course_dir, u["output_path"])
        if not os.path.exists(fpath):
            errors.append(f"{uid}: output file missing -> {fpath}")
            continue

        with open(fpath, "r", encoding="utf-8") as f:
            txt = f.read()

        if len(txt.strip()) < 100:
            errors.append(f"{uid}: output file unexpectedly short ({len(txt.strip())} chars)")
            continue

        checked += 1
        file_dir = os.path.dirname(fpath)
        _check_global_prose_rules(uid, txt, errors, warnings, strict_db)
        _check_full_urls(uid, txt, errors, warnings, strict_db)
        _check_images_and_captions(uid, txt, file_dir, errors, warnings, strict_db)
        _check_grade_alignment(uid, txt, target_level, excluded_terms, warnings, grade_profile=grade_profile)

        if params.get("include_references", True):
            if "## Referensi" not in txt:
                errors.append(f"{uid}: missing '## Referensi' section")
            else:
                for sc in u.get("source_citations", []):
                    url = sc.get("url", "")
                    if url and url not in txt:
                        errors.append(f"{uid}: missing citation URL '{url}' in Referensi")

        if re.search(r"\$(?:CO_2|H_2O|O_2|N_2)\$", txt):
            warnings.append(
                f"{uid}: found LaTeX chemical formula ($CO_2$/$H_2O$); consider standardizing to Unicode (CO₂/H₂O)"
            )

        if utype == "TIPE_TEXT":
            if params.get("include_table") and not GFM_TABLE_SEP_RE.search(txt):
                errors.append(f"{uid}: params.include_table=true but no Markdown table found")
            if params.get("include_summary") and "## Rangkuman" not in txt:
                errors.append(f"{uid}: params.include_summary=true but missing '## Rangkuman'")
            min_vis = params.get("min_visuals")
            eff_min_vis = min_vis if isinstance(min_vis, int) else (exp_text_vis if exp_text_vis > 0 else None)
            if eff_min_vis is not None and eff_min_vis > 0:
                vis_cnt = sum(
                    1
                    for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", txt)
                    if not _is_icon_image(m.group(1).strip())
                )
                if vis_cnt < eff_min_vis:
                    warnings.append(
                        f"{uid}: has {vis_cnt} visual(s), below expected minimum={eff_min_vis}"
                        + (f" (grade_profile='{grade_profile}', illustration_pct={eff_ill}%)" if min_vis is None else "")
                    )

        elif utype == "TIPE_SOAL":
            qdir = u.get("questions_dir")
            pool_exists = bool(qdir and glob.glob(os.path.join(course_dir, qdir, "pool", "q*.md")))
            if pool_exists or strict_db:
                if not qdir:
                    errors.append(f"{uid}: missing 'questions_dir' for DB-ready TIPE_SOAL validation")
                else:
                    _validate_db_pool(
                        uid,
                        course_dir,
                        qdir,
                        txt,
                        params,
                        errors,
                        warnings,
                        strict_db,
                        target_level=target_level,
                        grade_profile=grade_profile,
                        illustration_pct=eff_ill,
                    )
            else:
                ex_cnt = len(re.findall(r"^### Contoh Soal \d+", txt, re.M))
                q_cnt = len(re.findall(r"^### \d+\.", txt, re.M))
                ans_cnt = len(re.findall(r"^\d+\.\s+\*\*(?:Jawaban|Contoh Jawaban)", txt, re.M))

                want_ex = params.get("example_count")
                want_q = params.get("exercise_count")
                if want_ex is not None and ex_cnt != want_ex:
                    errors.append(f"{uid}: example_count={ex_cnt}, expected {want_ex}")
                if want_q is not None and q_cnt != want_q:
                    errors.append(f"{uid}: exercise_count={q_cnt}, expected {want_q}")
                if params.get("include_solutions", True):
                    if "## Bagian C:" not in txt:
                        errors.append(f"{uid}: missing '## Bagian C:' solutions section")
                    elif want_q is not None and ans_cnt != want_q:
                        errors.append(f"{uid}: solution items={ans_cnt}, expected {want_q}")

        elif utype == "TIPE_VIDEO":
            beats = _count_storyboard_beats(txt)
            if beats < 2:
                errors.append(f"{uid}: storyboard table has only {beats} beat(s)")

    img_dir = os.path.join(course_dir, "content", "images")
    theme_path = os.path.join(course_dir, "content", "charts", "theme.json")
    if os.path.isdir(img_dir) and not os.path.exists(theme_path):
        non_cover = [
            f for f in os.listdir(img_dir)
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and not f.lower().startswith("cover")
        ]
        if non_cover:
            warnings.append(
                "content/charts/theme.json not found while content/images/ has visual assets "
                "(recommended for '1 Course = 1 Tema' consistency)"
            )

    print(f"Checked {checked} done unit(s) in {course_dir}.")
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate generated course content against course_plan.json.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing course_plan.json")
    parser.add_argument("--strict", action="store_true", help="Fail if any unit is still planned/in_progress")
    parser.add_argument(
        "--strict-db",
        action="store_true",
        help="Enforce DB-ready pool/q*.md rules, anti-slang, anti-duplicate, full URLs, and sequential soal format",
    )
    args = parser.parse_args()

    try:
        errors, _ = validate_content(args.course_dir, strict_planned=args.strict, strict_db=args.strict_db)
        if errors:
            print(f"Content validation FAILED with {len(errors)} error(s).", file=sys.stderr)
            return 1
        print("Content validation OK.")
        return 0
    except Exception as e:
        print(f"Validation FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
