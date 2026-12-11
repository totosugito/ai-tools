#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
from urllib.parse import urlparse

ALLOWED_GRADE_PROFILES = {"SD", "SMP", "SMA", "UMUM"}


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


def validate_outline(course_dir: str, schema_path: str | None = None, warn_kb: int = 50) -> list[str]:
    outline_path = os.path.join(course_dir, "outline.json")
    manifest_path = os.path.join(course_dir, "sources_manifest.json")

    if not os.path.exists(outline_path):
        raise FileNotFoundError(f"outline.json not found in {course_dir}")

    outline = load_json(outline_path)

    if schema_path is None:
        schema_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "references", "outline_schema.json")
        )
    if os.path.exists(schema_path):
        schema = load_json(schema_path)
        try:
            import jsonschema

            jsonschema.validate(instance=outline, schema=schema)
        except ImportError:
            pass

    approved_paths: set[str] | None = None
    rejected_paths: set[str] = set()
    manifest_ill: int | None = None
    if os.path.exists(manifest_path):
        manifest = load_json(manifest_path)
        raw_m_ill = manifest.get("illustration_pct")
        if isinstance(raw_m_ill, int) and not isinstance(raw_m_ill, bool):
            manifest_ill = raw_m_ill
        approved_paths = set()
        for src in manifest.get("sources", []):
            fp = src.get("file_path")
            if not fp:
                continue
            if src.get("status") == "approved":
                approved_paths.add(fp)
            elif src.get("status") == "rejected":
                rejected_paths.add(fp)

    for key in ("course_title", "topic", "target_level", "scope_boundaries", "learning_objectives", "chapters"):
        if not outline.get(key):
            raise ValueError(f"Missing or empty required field: {key}")

    raw_profile = outline.get("grade_profile")
    if raw_profile is not None and raw_profile not in ALLOWED_GRADE_PROFILES:
        raise ValueError(f"Invalid grade_profile '{raw_profile}' (expected {sorted(ALLOWED_GRADE_PROFILES)})")
    raw_ill = outline.get("illustration_pct")
    if raw_ill is not None and (isinstance(raw_ill, bool) or not isinstance(raw_ill, int) or not (0 <= raw_ill <= 100)):
        raise ValueError(f"Invalid illustration_pct '{raw_ill}' (expected integer 0..100)")

    warnings: list[str] = []
    if manifest_ill is not None:
        if raw_ill is None:
            warnings.append(
                f"outline.json omits 'illustration_pct' (sources_manifest.json sets {manifest_ill}%); carry it over to outline.json so course-03-split inherits it"
            )
        elif raw_ill != manifest_ill:
            warnings.append(
                f"outline.json illustration_pct={raw_ill}% differs from sources_manifest.json ({manifest_ill}%)"
            )

    chapters = outline["chapters"]
    seen_ch: set[str] = set()
    seen_sub: set[str] = set()
    sub_count = 0

    for ch_idx, ch in enumerate(chapters, 1):
        cid = ch.get("chapter_id", "")
        if not re.match(r"^ch_[0-9]{2,}$", cid):
            raise ValueError(f"Invalid chapter_id '{cid}' (expected ch_01, ch_02, ...)")
        if cid in seen_ch:
            raise ValueError(f"Duplicate chapter_id: {cid}")
        seen_ch.add(cid)
        if ch.get("order") != ch_idx:
            raise ValueError(f"Chapter {cid} order={ch.get('order')} expected {ch_idx}")

        subs = ch.get("sub_chapters", [])
        if not subs:
            raise ValueError(f"Chapter {cid} has no sub_chapters")

        for sub_idx, sub in enumerate(subs, 1):
            sid = sub.get("sub_chapter_id", "")
            if not re.match(r"^ch_[0-9]{2,}_sub_[0-9]{2,}$", sid):
                raise ValueError(f"Invalid sub_chapter_id '{sid}'")
            if sid in seen_sub:
                raise ValueError(f"Duplicate sub_chapter_id: {sid}")
            seen_sub.add(sid)
            if sub.get("order") != sub_idx:
                raise ValueError(f"Sub-chapter {sid} order={sub.get('order')} expected {sub_idx}")
            if not sub.get("key_points"):
                raise ValueError(f"Sub-chapter {sid} has empty key_points")

            status = sub.get("coverage_status", "sufficient")
            if status not in ("sufficient", "needs_more_sources"):
                raise ValueError(f"Invalid coverage_status '{status}' in {sid}")
            if status == "needs_more_sources" and not sub.get("missing_topics"):
                warnings.append(f"{sid}: marked needs_more_sources without missing_topics")

            refs = sub.get("source_refs", [])
            if not refs and status == "sufficient":
                raise ValueError(f"Sub-chapter {sid} has no source_refs while marked sufficient")

            for ref in refs:
                full = os.path.join(course_dir, ref)
                if not os.path.exists(full):
                    raise FileNotFoundError(f"Missing source_ref in {sid}: {full}")
                if ref in rejected_paths:
                    raise ValueError(f"Rejected source used in {sid}: {ref}")
                if approved_paths is not None and ref not in approved_paths:
                    raise ValueError(f"Unapproved source used in {sid}: {ref}")

            citations = sub.get("source_citations", [])
            for cit in citations:
                curl = cit.get("url", "")
                if curl and not is_full_page_url(curl):
                    raise ValueError(
                        f"{sid}: source_citation url must be a full page URL (not domain-only): '{curl}'"
                    )
            cit_by_path = {c.get("file_path"): c for c in citations}
            for ref in refs:
                cit = cit_by_path.get(ref)
                if not cit:
                    warnings.append(f"{sid}: source_ref '{ref}' missing from source_citations")
                    continue
                lr = cit.get("line_range", "")
                if lr and not re.match(r"^\d+-\d+$", lr):
                    raise ValueError(f"{sid}: invalid line_range '{lr}' for {ref} (expected start-end)")
                size_kb = os.path.getsize(os.path.join(course_dir, ref)) / 1024
                if size_kb > warn_kb and not lr:
                    warnings.append(
                        f"{sid}: '{ref}' is {size_kb:.0f} KB without line_range (add line_range to save tokens in step 4)"
                    )

            sub_count += 1

    print(f"Outline OK: {len(chapters)} chapters, {sub_count} sub-chapters validated.")
    for w in warnings:
        print(f"WARNING: {w}")
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate <course_dir>/outline.json against schema and manifest.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing outline.json")
    parser.add_argument("--schema", default=None, help="Optional custom path to outline_schema.json")
    parser.add_argument("--warn-kb", type=int, default=50, help="Warn if cited file exceeds N KB without line_range")
    args = parser.parse_args()

    try:
        validate_outline(args.course_dir, schema_path=args.schema, warn_kb=args.warn_kb)
        return 0
    except Exception as e:
        print(f"Validation FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
