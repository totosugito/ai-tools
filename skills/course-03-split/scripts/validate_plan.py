#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
from urllib.parse import urlparse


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


ALLOWED_DB_QUESTION_TYPES = {"multiple_choice", "multiple_select", "statement_reasoning"}
ALLOWED_GRADE_PROFILES = {"SD", "SMP", "SMA", "UMUM"}
LEGACY_ESSAY_TYPES = {"essay", "isian", "uraian", "uraian_singkat"}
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


def _infer_grade_profile(target_level: str) -> str:
    tl = (target_level or "").upper()
    if re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT|KELAS\s+1[0-2])\b", tl):
        return "SMA"
    if re.search(r"\b(?:SMP|MTS|KELAS\s+[7-9])\b", tl):
        return "SMP"
    if re.search(r"\b(?:SD|MI|KELAS\s+[1-6])\b", tl):
        return "SD"
    return "UMUM"


def validate_plan(
    course_dir: str,
    schema_path: str | None = None,
    warn_kb: int = 50,
    strict_db: bool = False,
) -> list[str]:
    plan_path = os.path.join(course_dir, "course_plan.json")
    manifest_path = os.path.join(course_dir, "sources_manifest.json")
    outline_path = os.path.join(course_dir, "outline.json")

    if not os.path.exists(plan_path):
        raise FileNotFoundError(f"course_plan.json not found in {course_dir}")

    plan = load_json(plan_path)

    if schema_path is None:
        schema_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "references", "plan_schema.json")
        )
    if os.path.exists(schema_path):
        schema = load_json(schema_path)
        try:
            import jsonschema

            jsonschema.validate(instance=plan, schema=schema)
        except ImportError:
            pass

    for key in ("course_title", "topic", "target_level", "scope_boundaries", "units"):
        if not plan.get(key):
            raise ValueError(f"Missing or empty required field: {key}")

    raw_profile = plan.get("grade_profile")
    if raw_profile is not None and raw_profile not in ALLOWED_GRADE_PROFILES:
        raise ValueError(f"Invalid grade_profile '{raw_profile}' (expected {sorted(ALLOWED_GRADE_PROFILES)})")
    grade_profile = raw_profile or _infer_grade_profile(plan.get("target_level", ""))

    raw_ill = plan.get("illustration_pct")
    if raw_ill is not None and (isinstance(raw_ill, bool) or not isinstance(raw_ill, int) or not (0 <= raw_ill <= 100)):
        raise ValueError(f"Invalid illustration_pct '{raw_ill}' (expected integer 0..100)")
    eff_ill = raw_ill if raw_ill is not None else DEFAULT_ILLUSTRATION_PCT.get(grade_profile, 50)
    exp_text_vis, exp_soal_vis = _expected_visual_mins(eff_ill)

    sb = plan["scope_boundaries"]
    if not isinstance(sb.get("included"), list) or not isinstance(sb.get("excluded"), list):
        raise ValueError("scope_boundaries must contain 'included' and 'excluded' lists")

    approved_paths: set[str] | None = None
    rejected_paths: set[str] = set()
    if os.path.exists(manifest_path):
        manifest = load_json(manifest_path)
        approved_paths = set()
        for src in manifest.get("sources", []):
            fp = src.get("file_path")
            if not fp:
                continue
            if src.get("status") == "approved":
                approved_paths.add(fp)
            elif src.get("status") == "rejected":
                rejected_paths.add(fp)

    valid_subs: set[tuple[str, str]] | None = None
    if os.path.exists(outline_path):
        outline = load_json(outline_path)
        valid_subs = set()
        for ch in outline.get("chapters", []):
            for sub in ch.get("sub_chapters", []):
                valid_subs.add((ch["chapter_id"], sub["sub_chapter_id"]))

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    seen_qdirs: set[str] = set()
    warnings: list[str] = []
    type_counts: dict[str, int] = {}

    for u in plan["units"]:
        uid = u.get("unit_id", "")
        if not uid:
            raise ValueError("Unit missing unit_id")
        if uid in seen_ids:
            raise ValueError(f"Duplicate unit_id: {uid}")
        seen_ids.add(uid)

        out_path = u.get("output_path", "")
        if not out_path:
            raise ValueError(f"Unit {uid} missing output_path")
        if out_path in seen_paths:
            raise ValueError(f"Duplicate output_path: {out_path}")
        seen_paths.add(out_path)

        utype = u.get("type", "")
        if not re.match(r"^TIPE_[A-Z0-9_]+$", utype):
            raise ValueError(f"Unit {uid} invalid type '{utype}' (expected TIPE_*)")
        type_counts[utype] = type_counts.get(utype, 0) + 1

        params = u.get("params", {})

        if utype == "TIPE_SOAL":
            qdir = u.get("questions_dir", "")
            if qdir:
                if qdir in seen_qdirs:
                    raise ValueError(f"Duplicate questions_dir: {qdir}")
                seen_qdirs.add(qdir)
            elif strict_db:
                raise ValueError(f"Unit {uid} missing 'questions_dir' under --strict-db")

            ex_cnt = params.get("exercise_count")
            if ex_cnt is not None and ex_cnt < 5:
                msg = f"{uid}: exercise_count={ex_cnt} < 5 (minimal 5 soal diperlukan agar 1 sesi tampil utuh)"
                if strict_db:
                    raise ValueError(msg)
                warnings.append(msg)

            qtypes = params.get("question_types", [])
            bad_types = [qt for qt in qtypes if qt not in ALLOWED_DB_QUESTION_TYPES]
            if bad_types:
                msg = (
                    f"{uid}: question_types {bad_types} tidak didukung auto-scoring DB; "
                    f"gunakan hanya tipe DB: {sorted(ALLOWED_DB_QUESTION_TYPES)}"
                )
                if strict_db:
                    raise ValueError(msg)
                warnings.append(msg)

            vis_q_min = params.get("visual_question_min")
            if exp_soal_vis > 0 and (ex_cnt is None or ex_cnt >= 5):
                if vis_q_min is None or vis_q_min < exp_soal_vis:
                    warnings.append(
                        f"{uid}: illustration_pct={eff_ill}% (grade_profile='{grade_profile}') recommends params.visual_question_min >= {exp_soal_vis} (got {vis_q_min})"
                    )

        elif utype == "TIPE_TEXT":
            min_vis = params.get("min_visuals")
            if exp_text_vis > 0 and (min_vis is None or min_vis < exp_text_vis):
                warnings.append(
                    f"{uid}: illustration_pct={eff_ill}% (grade_profile='{grade_profile}') recommends params.min_visuals >= {exp_text_vis} (got {min_vis})"
                )

        if u.get("status") not in ("planned", "in_progress", "done", "skipped"):
            raise ValueError(f"Unit {uid} invalid status '{u.get('status')}'")

        scope_level = u.get("scope_level", "sub_chapter")
        if scope_level not in ("sub_chapter", "chapter", "course"):
            raise ValueError(f"Unit {uid} invalid scope_level '{scope_level}'")

        if valid_subs is not None:
            ch_id = u.get("chapter_id", "")
            sub_id = u.get("sub_chapter_id", "")
            if scope_level == "sub_chapter":
                if (ch_id, sub_id) not in valid_subs:
                    raise ValueError(f"Unit {uid} references unknown (chapter_id, sub_chapter_id): {(ch_id, sub_id)}")
            elif scope_level == "chapter":
                valid_chapters = {c for c, _ in valid_subs}
                if ch_id not in valid_chapters:
                    raise ValueError(f"Unit {uid} references unknown chapter_id: {ch_id}")

        sfiles = u.get("source_files", [])
        if not sfiles:
            raise ValueError(f"Unit {uid} has empty source_files")
        for sf in sfiles:
            full = os.path.join(course_dir, sf)
            if not os.path.exists(full):
                raise FileNotFoundError(f"Missing source_file in {uid}: {full}")
            if sf in rejected_paths:
                raise ValueError(f"Rejected source used in {uid}: {sf}")
            if approved_paths is not None and sf not in approved_paths:
                raise ValueError(f"Unapproved source used in {uid}: {sf}")

        citations = u.get("source_citations", [])
        for cit in citations:
            curl = cit.get("url", "")
            if curl and not is_full_page_url(curl):
                raise ValueError(
                    f"{uid}: source_citation url must be a full page URL (not domain-only): '{curl}'"
                )
        cit_by_path = {c.get("file_path"): c for c in citations}

        prov = u.get("provenance")
        if prov is not None:
            if not isinstance(prov, dict):
                raise ValueError(f"{uid}: provenance must be an object")
            for pk in ("local_pct", "web_ref_pct", "ai_pct"):
                val = prov.get(pk)
                if not isinstance(val, (int, float)) or not (0 <= val <= 100):
                    raise ValueError(f"{uid}: provenance.{pk} must be a number in [0, 100]")
            total_pct = prov["local_pct"] + prov["web_ref_pct"] + prov["ai_pct"]
            if abs(total_pct - 100) > 1e-6:
                raise ValueError(f"{uid}: provenance percentages must sum to 100 (got {total_pct})")
        for sf in sfiles:
            cit = cit_by_path.get(sf)
            if not cit:
                warnings.append(f"{uid}: source_file '{sf}' missing from source_citations")
                continue
            lr = cit.get("line_range", "")
            if lr and not re.match(r"^\d+-\d+$", lr):
                raise ValueError(f"{uid}: invalid line_range '{lr}' for {sf}")
            size_kb = os.path.getsize(os.path.join(course_dir, sf)) / 1024
            if size_kb > warn_kb and not lr:
                warnings.append(
                    f"{uid}: '{sf}' is {size_kb:.0f} KB without line_range (add line_range to save tokens in step 4)"
                )

    summary = ", ".join(f"{k}={v}" for k, v in sorted(type_counts.items()))
    print(f"Plan OK: {len(plan['units'])} units validated ({summary}).")
    for w in warnings:
        print(f"WARNING: {w}")
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate <course_dir>/course_plan.json against schema and outline.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing course_plan.json")
    parser.add_argument("--schema", default=None, help="Optional custom path to plan_schema.json")
    parser.add_argument("--warn-kb", type=int, default=50, help="Warn if cited file exceeds N KB without line_range")
    parser.add_argument(
        "--strict-db",
        action="store_true",
        help="Enforce DB auto-grading soal rules (questions_dir, exercise_count >= 5, no essay/isian)",
    )
    args = parser.parse_args()

    try:
        validate_plan(args.course_dir, schema_path=args.schema, warn_kb=args.warn_kb, strict_db=args.strict_db)
        return 0
    except Exception as e:
        print(f"Validation FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
