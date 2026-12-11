#!/usr/bin/env python3
"""Deterministic helper to manage <course_dir>/sources_manifest.json and sources_review.md.

Supports registering local sources, generating human-readable curation tables,
approving/rejecting source IDs, and validating manifest structure without LLM tokens.
"""

import argparse
import json
import os
import re
import shutil
import sys

VALID_TYPES = {"local", "web"}
VALID_STATUSES = {"pending_review", "approved", "rejected"}
VALID_SCOPE_CHECKS = {"pending", "in_scope", "partial", "out_of_scope_suspect"}


def _manifest_path(course_dir: str) -> str:
    return os.path.join(course_dir, "sources_manifest.json")


def load_manifest(course_dir: str) -> dict:
    path = _manifest_path(course_dir)
    if not os.path.exists(path):
        return {"sources": [], "rejected_urls": []}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("sources", [])
    data.setdefault("rejected_urls", [])
    return data


def save_manifest(course_dir: str, data: dict) -> str:
    os.makedirs(course_dir, exist_ok=True)
    path = _manifest_path(course_dir)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path


def _next_local_index(sources: list[dict]) -> int:
    max_idx = 0
    for s in sources:
        m = re.match(r"^local_(\d+)$", s.get("id", ""))
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def _infer_title(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s.startswith("# "):
                    return s[2:].strip()
                if s:
                    break
    except OSError:
        pass
    stem = os.path.splitext(os.path.basename(file_path))[0]
    return stem.replace("_", " ").replace("-", " ").strip() or os.path.basename(file_path)


def cmd_add_local(
    course_dir: str,
    files: list[str],
    tag: str = "",
    summary: str = "",
    status: str = "approved",
) -> int:
    course_abs = os.path.abspath(course_dir)
    local_dir = os.path.join(course_abs, "sources", "local")
    os.makedirs(local_dir, exist_ok=True)

    manifest = load_manifest(course_abs)
    sources = manifest["sources"]
    existing_paths = {s.get("file_path") for s in sources if s.get("file_path")}
    next_idx = _next_local_index(sources)
    added = 0

    for raw_f in files:
        src_abs = os.path.abspath(raw_f)
        if not os.path.isfile(src_abs):
            raise FileNotFoundError(f"Local source file not found: {raw_f}")

        try:
            is_inside = os.path.commonpath([course_abs, src_abs]) == course_abs
        except ValueError:
            is_inside = False

        if is_inside:
            target_abs = src_abs
        else:
            dest_name = os.path.basename(src_abs)
            target_abs = os.path.join(local_dir, dest_name)
            if os.path.abspath(target_abs) != src_abs:
                shutil.copy2(src_abs, target_abs)

        rel_path = os.path.relpath(target_abs, course_abs).replace(os.sep, "/")
        if rel_path in existing_paths:
            print(f"Skipping duplicate local file: {rel_path}")
            continue

        entry = {
            "id": f"local_{next_idx:02d}",
            "type": "local",
            "title": _infer_title(target_abs),
            "file_path": rel_path,
            "tag": tag,
            "summary": summary,
            "scope_check": "in_scope" if status == "approved" else "pending",
            "status": status,
        }
        sources.append(entry)
        existing_paths.add(rel_path)
        next_idx += 1
        added += 1
        print(f"Added {entry['id']} -> {rel_path}")

    save_manifest(course_abs, manifest)
    print(f"Done. Added {added} local source(s) to {_manifest_path(course_abs)}")
    return 0


def cmd_review(course_dir: str) -> int:
    course_abs = os.path.abspath(course_dir)
    manifest = load_manifest(course_abs)
    sources = manifest.get("sources", [])
    rejected_urls = manifest.get("rejected_urls", [])

    status_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    for s in sources:
        st = s.get("status", "unknown")
        tp = s.get("type", "unknown")
        status_counts[st] = status_counts.get(st, 0) + 1
        type_counts[tp] = type_counts.get(tp, 0) + 1

    lines: list[str] = [
        "# Review & Kurasi Sumber Course",
        "",
    ]
    if manifest.get("topic"):
        lines.append(f"- **Topik:** {manifest['topic']}")
    if manifest.get("normalized_topic"):
        lines.append(f"- **Topik Kurikulum:** {manifest['normalized_topic']}")
    if manifest.get("target_level"):
        lines.append(f"- **Jenjang Target:** {manifest['target_level']}")
    lines.append(
        "- **Ringkasan Sumber:** "
        + f"total={len(sources)} "
        + "("
        + ", ".join(f"{k}={v}" for k, v in sorted(type_counts.items()))
        + ")"
    )
    if status_counts:
        lines.append(
            "- **Status Kurasi:** "
            + ", ".join(f"{k}={v}" for k, v in sorted(status_counts.items()))
        )
    lines.append(f"- **URL Ditolak (`rejected_urls`):** {len(rejected_urls)}")
    lines.extend(["", "## Daftar Sumber", ""])

    if sources:
        lines.extend([
            "| ID | Tipe | Judul | Tag | Scope Check | Status | File / URL |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ])
        for s in sources:
            sid = s.get("id", "-")
            stype = s.get("type", "-")
            title = (s.get("title") or "-").replace("|", "\\|")
            tag = (s.get("tag") or "-").replace("|", "\\|")
            sc = s.get("scope_check") or "pending"
            if s.get("scope_note"):
                sc = f"{sc} ({s['scope_note'].replace('|', '\\|')})"
            st = s.get("status", "-")
            fpath = s.get("file_path", "-")
            url = s.get("url", "")
            loc = f"`{fpath}`" + (f" ([link]({url}))" if url else "")
            lines.append(f"| `{sid}` | `{stype}` | {title} | {tag} | {sc} | `{st}` | {loc} |")
    else:
        lines.append("*Belum ada sumber terdaftar di `sources_manifest.json`.*")

    lines.extend([
        "",
        "## Checklist Keputusan Kurasi",
        "",
        "1. Sumber `approved`: siap dipakai pada tahap `course-02-outline`.",
        "2. Sumber `pending_review`: tunggu konfirmasi user sebelum lanjut ke outline.",
        "3. Sumber `rejected`: URL tercatat di `rejected_urls` agar tidak terunduh ulang.",
    ])

    out_path = os.path.join(course_abs, "sources_review.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"Generated {out_path}")
    return 0


def cmd_curate(
    course_dir: str,
    approve_ids: list[str],
    reject_ids: list[str],
) -> int:
    course_abs = os.path.abspath(course_dir)
    if not os.path.exists(_manifest_path(course_abs)):
        raise FileNotFoundError(f"sources_manifest.json not found in {course_abs}")

    manifest = load_manifest(course_abs)
    by_id = {s.get("id"): s for s in manifest.get("sources", []) if s.get("id")}
    rejected_urls = list(manifest.get("rejected_urls", []))
    seen_rej = set(rejected_urls)

    for sid in approve_ids:
        if sid not in by_id:
            raise ValueError(f"Unknown source id in --approve: {sid}")
        by_id[sid]["status"] = "approved"
        if by_id[sid].get("scope_check") == "pending":
            by_id[sid]["scope_check"] = "in_scope"

    for sid in reject_ids:
        if sid not in by_id:
            raise ValueError(f"Unknown source id in --reject: {sid}")
        by_id[sid]["status"] = "rejected"
        url = by_id[sid].get("url")
        if url and url not in seen_rej:
            rejected_urls.append(url)
            seen_rej.add(url)

    manifest["rejected_urls"] = rejected_urls
    save_manifest(course_abs, manifest)
    print(f"Curated: approved={len(approve_ids)}, rejected={len(reject_ids)}")
    return cmd_review(course_abs)


def validate_manifest(course_dir: str, schema_path: str | None = None) -> list[str]:
    course_abs = os.path.abspath(course_dir)
    mpath = _manifest_path(course_abs)
    if not os.path.exists(mpath):
        raise FileNotFoundError(f"sources_manifest.json not found in {course_abs}")

    with open(mpath, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if schema_path is None:
        schema_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "references", "manifest_schema.json")
        )
    if os.path.exists(schema_path):
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
        try:
            import jsonschema  # type: ignore

            jsonschema.validate(instance=manifest, schema=schema)
        except ImportError:
            pass

    if not isinstance(manifest.get("sources"), list):
        raise ValueError("Missing or invalid 'sources' list")
    if not isinstance(manifest.get("rejected_urls"), list):
        raise ValueError("Missing or invalid 'rejected_urls' list")

    rejected_url_set = set(manifest["rejected_urls"])
    seen_ids: set[str] = set()
    warnings: list[str] = []

    for idx, src in enumerate(manifest["sources"]):
        sid = src.get("id", "")
        if not sid:
            raise ValueError(f"sources[{idx}] missing 'id'")
        if sid in seen_ids:
            raise ValueError(f"Duplicate source id: {sid}")
        seen_ids.add(sid)

        stype = src.get("type")
        if stype not in VALID_TYPES:
            raise ValueError(f"{sid}: invalid type '{stype}' (expected {sorted(VALID_TYPES)})")

        status = src.get("status")
        if status not in VALID_STATUSES:
            raise ValueError(f"{sid}: invalid status '{status}' (expected {sorted(VALID_STATUSES)})")

        sc = src.get("scope_check")
        if sc is not None and sc not in VALID_SCOPE_CHECKS:
            raise ValueError(f"{sid}: invalid scope_check '{sc}' (expected {sorted(VALID_SCOPE_CHECKS)})")

        if not src.get("title"):
            raise ValueError(f"{sid}: missing 'title'")
        fpath = src.get("file_path", "")
        if not fpath:
            raise ValueError(f"{sid}: missing 'file_path'")

        if status != "rejected":
            full_path = os.path.join(course_abs, fpath)
            if not os.path.exists(full_path):
                raise FileNotFoundError(f"{sid}: file_path not found on disk -> {full_path}")
        else:
            url = src.get("url")
            if stype == "web" and url and url not in rejected_url_set:
                warnings.append(f"{sid}: rejected web source URL missing from rejected_urls ({url})")

    print(f"Manifest OK: {len(manifest['sources'])} source(s), {len(rejected_url_set)} rejected URL(s).")
    for w in warnings:
        print(f"WARNING: {w}")
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage <course_dir>/sources_manifest.json and sources_review.md.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add-local", help="Register local files into sources_manifest.json")
    p_add.add_argument("--course-dir", required=True)
    p_add.add_argument("--files", nargs="+", required=True)
    p_add.add_argument("--tag", default="")
    p_add.add_argument("--summary", default="")
    p_add.add_argument("--status", choices=["approved", "pending_review"], default="approved")

    p_rev = sub.add_parser("review", help="Generate <course_dir>/sources_review.md from manifest")
    p_rev.add_argument("--course-dir", required=True)

    p_cur = sub.add_parser("curate", help="Approve/reject source IDs and regenerate sources_review.md")
    p_cur.add_argument("--course-dir", required=True)
    p_cur.add_argument("--approve", nargs="*", default=[])
    p_cur.add_argument("--reject", nargs="*", default=[])

    p_val = sub.add_parser("validate", help="Validate sources_manifest.json against schema and disk files")
    p_val.add_argument("--course-dir", required=True)
    p_val.add_argument("--schema", default=None)

    args = parser.parse_args()
    try:
        if args.cmd == "add-local":
            return cmd_add_local(args.course_dir, args.files, tag=args.tag, summary=args.summary, status=args.status)
        if args.cmd == "review":
            return cmd_review(args.course_dir)
        if args.cmd == "curate":
            return cmd_curate(args.course_dir, approve_ids=args.approve, reject_ids=args.reject)
        if args.cmd == "validate":
            validate_manifest(args.course_dir, schema_path=args.schema)
            return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
