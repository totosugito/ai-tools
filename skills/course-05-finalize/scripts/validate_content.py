#!/usr/bin/env python3
import argparse
import glob
import json
import os
import re
import struct
import sys

ALLOWED_DB_TYPES = {"multiple_choice", "multiple_select", "statement_reasoning"}
ALLOWED_CALLOUT_PREFIXES = {"Tip", "Info", "Peringatan", "Sukses"}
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
            head = f.read(24)
            if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
                return struct.unpack(">I", head[16:20])[0]
            if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
                return struct.unpack("<H", head[6:8])[0]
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


def _check_images_and_captions(
    label: str,
    txt: str,
    base_dir: str,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    lines = txt.splitlines()
    for idx, line in enumerate(lines):
        for m in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", line):
            alt, img_ref = m.group(1).strip(), m.group(2).strip()
            if not img_ref.startswith(("http://", "https://", "data:")):
                img_abs = os.path.normpath(os.path.join(base_dir, img_ref))
                if not os.path.exists(img_abs):
                    errors.append(f"{label}: broken local image link '{img_ref}' -> expected at {img_abs}")
                else:
                    iw = _get_image_width(img_abs)
                    if iw is None:
                        warnings.append(f"{label}: could not determine pixel width for image '{img_ref}'")
                    elif iw < 400:
                        msg = f"{label}: image '{img_ref}' width={iw}px is below 400px minimum"
                        (errors if strict_db else warnings).append(msg)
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
    if isinstance(sols, dict):
        for sk, expr in sols.items():
            if not isinstance(expr, str):
                continue
            if re.search(r"\?[^:\n]+:", expr):
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden ternary '? :'")
            if "===" in expr or "!==" in expr:
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden comparison '==='/'!=='")
            if "Math." in expr:
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden 'Math.' prefix")
            if re.search(r"(?:\+\s*['\"]|['\"]\s*\+)", expr):
                _report(f"{qlabel}: variableFormulas.solutions.{sk} contains forbidden string concatenation")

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

        # Prevent repeating stimulus image from ## Soal inside ## Pembahasan
        soal_imgs = {os.path.basename(m.group(1).strip()) for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", soal)}
        if soal_imgs:
            pemb_imgs = {
                os.path.basename(m.group(1).strip())
                for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", pemb + "\n" + trik)
            }
            repeated = soal_imgs & pemb_imgs
            if repeated:
                _report(f"{qlabel}: stimulus image(s) {sorted(repeated)} repeated in Pembahasan (only allowed in ## Soal)")

        if re.search(r"!\[[^\]]*\]\([^)]+\)", soal) or GFM_TABLE_SEP_RE.search(soal):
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

    # Validate examples.md if present or required
    examples_path = os.path.join(qdir_abs, "examples.md")
    want_examples = params.get("example_count", 0) or 0
    if want_examples > 0 and not os.path.exists(examples_path):
        _report(f"{uid}: params.example_count={want_examples} but missing {qdir_rel}/examples.md")
    elif os.path.exists(examples_path):
        with open(examples_path, "r", encoding="utf-8") as f:
            ex_txt = f.read()
        _check_global_prose_rules(f"{uid}/examples.md", ex_txt, errors, warnings, strict_db)
        _check_images_and_captions(f"{uid}/examples.md", ex_txt, qdir_abs, errors, warnings, strict_db)

    # Soft quality checks: visual_question_min & difficulty_mix
    vis_min = params.get("visual_question_min")
    if isinstance(vis_min, int) and visual_q_count < vis_min:
        warnings.append(f"{uid}: pool has {visual_q_count} visual question(s), below params.visual_question_min={vis_min}")

    want_mix = params.get("difficulty_mix")
    if isinstance(want_mix, dict):
        for dk in ("easy", "medium", "hard"):
            if dk in want_mix and diff_counts[dk] != want_mix[dk]:
                warnings.append(
                    f"{uid}: difficulty '{dk}' count={diff_counts[dk]} differs from params.difficulty_mix={want_mix[dk]}"
                )

    # Verify compiled output Markdown matches pool size and has no leftover placeholders
    q_cnt = len(re.findall(r"^### \d+\.", compiled_txt, re.M))
    ans_cnt = len(re.findall(r"^### Pembahasan Soal \d+", compiled_txt, re.M))
    if q_cnt != len(q_files):
        errors.append(f"{uid}: compiled file has {q_cnt} exercise(s), pool has {len(q_files)} (re-run compile_soal_md.py)")
    if params.get("include_solutions", True) and ans_cnt != len(q_files):
        errors.append(f"{uid}: compiled file has {ans_cnt} solution block(s), expected {len(q_files)}")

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
        _check_images_and_captions(uid, txt, file_dir, errors, warnings, strict_db)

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
            if isinstance(min_vis, int):
                vis_cnt = len(re.findall(r"!\[[^\]]*\]\([^)]+\)", txt))
                if vis_cnt < min_vis:
                    warnings.append(f"{uid}: has {vis_cnt} visual(s), below params.min_visuals={min_vis}")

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
            if f.lower().endswith((".png", ".jpg", ".jpeg")) and not f.lower().startswith("cover")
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
        help="Enforce DB-ready pool/q*.md rules, anti-slang, anti-duplicate, and no option-letter leaks",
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
