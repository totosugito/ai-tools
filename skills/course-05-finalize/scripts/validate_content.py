import argparse
import glob
import json
import os
import re
import sys

ALLOWED_DB_TYPES = {"multiple_choice", "multiple_select", "statement_reasoning"}
FORBIDDEN_SLANG_RE = re.compile(
    r"\b(?:habis\s+dicoret|dicoret|saling\s+menghilangkan|masuk\s+ke\s+(?:dalam\s+)?perut|"
    r"kurva\s+tabrakan|menembus\s+dinding|garis\s+meleset)\b",
    re.IGNORECASE,
)
RAW_HTML_RE = re.compile(r"<(?:table|tr|td|th|div|span|br)\b[^>]*>", re.IGNORECASE)
OPTION_LEAK_RE = re.compile(r"\b(?:opsi|jawaban|pilihan)\s+[A-E]\b", re.IGNORECASE)


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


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
                if val in ("null", "~"):
                    meta[key] = None
                elif val == "true":
                    meta[key] = True
                elif val == "false":
                    meta[key] = False
                elif re.fullmatch(r"-?\d+", val):
                    meta[key] = int(val)
                else:
                    meta[key] = val.strip('"').strip("'")
                i += 1
            else:
                block: list[str] = []
                i += 1
                while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                    if lines[i].strip():
                        block.append(lines[i])
                    i += 1
                if key == "tags":
                    meta[key] = [b.strip()[2:].strip() for b in block if b.strip().startswith("- ")]
                elif key == "variableFormulas":
                    var_rows = [b for b in block if b.strip().startswith("- {")]
                    meta[key] = {"variables": var_rows, "solutions": {}}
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


def _check_global_prose_rules(
    label: str,
    txt: str,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    if RAW_HTML_RE.search(txt):
        errors.append(f"{label}: raw HTML tag (<table/tr/td/div/span/br>) is forbidden; use GFM Markdown")

    slang = FORBIDDEN_SLANG_RE.search(txt)
    if slang:
        msg = f"{label}: non-scientific/mechanical slang '{slang.group(0)}' violates writing_standards.md"
        if strict_db:
            errors.append(msg)
        else:
            warnings.append(msg)

    for block in re.findall(r"\$\$(.*?)\$\$", txt, re.S):
        for raw_line in block.split(r"\\"):
            clean_line = re.sub(r"\\text\{[^}]*\}", "", raw_line)
            if clean_line.count("=") >= 2:
                msg = f"{label}: horizontal '=' chain detected inside $$...$$ ('{raw_line.strip()[:60]}...')"
                if strict_db:
                    errors.append(msg)
                else:
                    warnings.append(msg)
                break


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
                    try:
                        from PIL import Image

                        with Image.open(img_abs) as im:
                            iw, _ = im.size
                        if iw < 400:
                            msg = f"{label}: image '{img_ref}' width={iw}px is below 400px minimum"
                            (errors if strict_db else warnings).append(msg)
                    except Exception:
                        pass
            if len(alt) < 10:
                warnings.append(f"{label}: image alt text '{alt}' is short (<10 chars); use descriptive alt text")

            # Prevent inline side-by-side layout: image must sit on its own line followed by a blank line
            trailing = line[m.end():].strip()
            if trailing:
                msg = f"{label}: text follows image '{img_ref}' on the same line (renders beside image)"
                (errors if strict_db else warnings).append(msg)
            elif idx + 1 < len(lines) and lines[idx + 1].strip() != "":
                msg = f"{label}: missing blank line after image '{img_ref}' before caption/text (renders beside image)"
                (errors if strict_db else warnings).append(msg)

            # Inspect next up to 2 non-empty lines for caption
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
                msg = f"{label}: image '{img_ref}' missing descriptive italic caption + origin below it"
                (errors if strict_db else warnings).append(msg)
            elif re.fullmatch(
                r"\*(?:ilustrasi\s+internal|grafik\s+echarts\s+internal)\*", caption_line, re.IGNORECASE
            ):
                msg = (
                    f"{label}: bare caption {caption_line} has no description; "
                    "use '*Gambar: <deskripsi isi>. (Ilustrasi dibuat dengan AI / Grafik ECharts internal)*'"
                )
                (errors if strict_db else warnings).append(msg)
            elif not re.search(
                r"(?:ilustrasi\s+dibuat\s+dengan\s+ai|echarts|diagram\s+2d\s+internal|ilustrasi\s+internal|sumber|https?://)",
                caption_line,
                re.IGNORECASE,
            ):
                warnings.append(f"{label}: image caption '{caption_line}' should state image origin (AI/ECharts/Sumber URL)")


def _stem_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text.lower())
    cleaned = re.sub(r"\{\{[^}]+\}\}", "VAR", cleaned)
    return {t for t in re.findall(r"[a-z0-9_]+", cleaned) if len(t) > 2}


def _validate_db_pool(
    uid: str,
    course_dir: str,
    qdir_rel: str,
    compiled_txt: str,
    params: dict,
    errors: list[str],
    warnings: list[str],
    strict_db: bool,
) -> None:
    pool_dir = os.path.join(course_dir, qdir_rel, "pool")
    q_files = sorted(glob.glob(os.path.join(pool_dir, "q*.md")))
    if not q_files:
        errors.append(f"{uid}: questions_dir '{qdir_rel}' has no pool/q*.md files")
        return

    if len(q_files) < 5:
        errors.append(f"{uid}: pool has {len(q_files)} question(s), minimum required is 5")

    want_q = params.get("exercise_count")
    if want_q is not None and len(q_files) != want_q:
        errors.append(f"{uid}: pool question count={len(q_files)}, expected {want_q}")

    seen_stems: list[tuple[str, set[str]]] = []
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
        if meta.get("difficulty") not in ("easy", "medium", "hard"):
            errors.append(f"{qlabel}: invalid difficulty '{meta.get('difficulty')}'")
        if not isinstance(meta.get("tags"), list) or not meta.get("tags"):
            errors.append(f"{qlabel}: missing non-empty YAML 'tags' list")
        if "variableFormulas" not in meta:
            errors.append(f"{qlabel}: missing 'variableFormulas' key (use null for conceptual questions)")
        elif isinstance(meta["variableFormulas"], dict):
            var_sets = meta["variableFormulas"].get("variables") or []
            if len(var_sets) < 5:
                errors.append(f"{qlabel}: variableFormulas.variables has {len(var_sets)} set(s), minimum is 5")

        soal = sections.get("Soal", "")
        opsi = sections.get("Opsi", "")
        pemb = sections.get("Pembahasan: Cara Konseptual", "")
        if not soal:
            errors.append(f"{qlabel}: missing '## Soal' section")
        if qtype == "statement_reasoning" and not sections.get("Alasan", ""):
            errors.append(f"{qlabel}: statement_reasoning requires '## Alasan' section")
        if not opsi:
            errors.append(f"{qlabel}: missing '## Opsi' section")
        else:
            correct_cnt = len(re.findall(r"^\s*-\s+\[[xX]\]", opsi, re.M))
            if correct_cnt == 0:
                errors.append(f"{qlabel}: no correct option '- [x]' in '## Opsi'")
            elif qtype in ("multiple_choice", "statement_reasoning") and correct_cnt != 1:
                errors.append(f"{qlabel}: {qtype} must have exactly 1 '- [x]', found {correct_cnt}")
            elif qtype == "multiple_select" and correct_cnt < 2:
                warnings.append(f"{qlabel}: multiple_select typically has >= 2 '- [x]' options (found {correct_cnt})")

        if not pemb:
            errors.append(f"{qlabel}: missing '## Pembahasan: Cara Konseptual'")
        else:
            full_pemb = pemb + "\n" + sections.get("Pembahasan: Trik Cepat", "")
            leak = OPTION_LEAK_RE.search(full_pemb)
            if leak:
                errors.append(f"{qlabel}: solution leaks option letter ('{leak.group(0)}')")
            if not re.search(r"Jadi,[^\n]*\badalah\b", pemb, re.IGNORECASE):
                msg = f"{qlabel}: missing DB conclusion pattern ('Jadi, ... adalah ...') in Cara Konseptual"
                if strict_db:
                    errors.append(msg)
                else:
                    warnings.append(msg)

        # Check relative image links and captions in pool/q*.md
        _check_images_and_captions(qlabel, raw, pool_dir, errors, warnings, strict_db)

        # Duplicate stem detection inside pool
        toks = _stem_tokens(soal)
        if len(toks) >= 5:
            for prev_name, prev_toks in seen_stems:
                overlap = len(toks & prev_toks) / max(1, len(toks | prev_toks))
                if overlap >= 0.85:
                    errors.append(f"{qlabel}: stem too similar ({overlap:.0%}) to {prev_name}; violates anti-duplicate")
                    break
            seen_stems.append((qname, toks))

    # Verify compiled output Markdown matches pool size
    q_cnt = len(re.findall(r"^### \d+\.", compiled_txt, re.M))
    ans_cnt = len(re.findall(r"^### Pembahasan Soal \d+", compiled_txt, re.M))
    if q_cnt != len(q_files):
        errors.append(f"{uid}: compiled file has {q_cnt} exercise(s), pool has {len(q_files)} (re-run compile_soal_md.py)")
    if params.get("include_solutions", True) and ans_cnt != len(q_files):
        errors.append(f"{uid}: compiled file has {ans_cnt} solution block(s), expected {len(q_files)}")


def validate_content(
    course_dir: str,
    strict_planned: bool = False,
    strict_db: bool = False,
) -> tuple[list[str], list[str]]:
    plan_path = os.path.join(course_dir, "course_plan.json")
    if not os.path.exists(plan_path):
        raise FileNotFoundError(f"course_plan.json not found in {course_dir}")

    plan = load_json(plan_path)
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

        # 1. Check local image links resolve on disk + caption/attribution quality check
        _check_images_and_captions(uid, txt, file_dir, errors, warnings, strict_db)

        # 2. Check Referensi & citation URLs
        if params.get("include_references", True):
            if "## Referensi" not in txt:
                errors.append(f"{uid}: missing '## Referensi' section")
            else:
                for sc in u.get("source_citations", []):
                    url = sc.get("url", "")
                    if url and url not in txt:
                        errors.append(f"{uid}: missing citation URL '{url}' in Referensi")

        # 3. Check mixed simple inline LaTeX like $CO_2$ that breaks plain Markdown viewers
        if re.search(r"\$(?:CO_2|H_2O|O_2|N_2)\$", txt):
            warnings.append(
                f"{uid}: found LaTeX chemical formula ($CO_2$/$H_2O$); consider standardizing to Unicode (CO₂/H₂O)"
            )

        # 4. Type-specific checks
        if utype == "TIPE_TEXT":
            if params.get("include_table") and ("| :---" not in txt and "| ---" not in txt):
                errors.append(f"{uid}: params.include_table=true but no Markdown table found")
            if params.get("include_summary") and "## Rangkuman" not in txt:
                errors.append(f"{uid}: params.include_summary=true but missing '## Rangkuman'")

        elif utype == "TIPE_SOAL":
            qdir = u.get("questions_dir")
            pool_exists = bool(qdir and glob.glob(os.path.join(course_dir, qdir, "pool", "q*.md")))
            if pool_exists or strict_db:
                if not qdir:
                    errors.append(f"{uid}: missing 'questions_dir' for DB-ready TIPE_SOAL validation")
                else:
                    _validate_db_pool(uid, course_dir, qdir, txt, params, errors, warnings, strict_db)
            else:
                # Legacy standalone TIPE_SOAL validation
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
            beats = len(re.findall(r"^\|\s*\*\*\d+\.", txt, re.M))
            if beats < 2:
                errors.append(f"{uid}: storyboard table has only {beats} beat(s)")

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
