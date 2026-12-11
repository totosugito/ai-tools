#!/usr/bin/env python3
"""Sync shared references and helper scripts from skills/_shared/ into content skills.

Keeping copies in each skill's references/ and scripts/ folders keeps every skill
directory self-contained when installed or synced individually via Skillshare.
"""

import argparse
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

SYNC_GROUPS = [
    (
        os.path.join(ROOT, "_shared", "writing_standards.md"),
        [
            os.path.join(ROOT, "course-04-text", "references", "writing_standards.md"),
            os.path.join(ROOT, "course-04-soal", "references", "writing_standards.md"),
            os.path.join(ROOT, "course-04-video", "references", "writing_standards.md"),
        ],
    ),
    (
        os.path.join(ROOT, "_shared", "visual_standards.md"),
        [
            os.path.join(ROOT, "course-04-text", "references", "visual_standards.md"),
            os.path.join(ROOT, "course-04-soal", "references", "visual_standards.md"),
            os.path.join(ROOT, "course-04-video", "references", "visual_standards.md"),
        ],
    ),
    (
        os.path.join(ROOT, "_shared", "unit_helper.py"),
        [
            os.path.join(ROOT, "course-04-text", "scripts", "unit_helper.py"),
            os.path.join(ROOT, "course-04-soal", "scripts", "unit_helper.py"),
            os.path.join(ROOT, "course-04-video", "scripts", "unit_helper.py"),
        ],
    ),
    (
        os.path.join(ROOT, "_shared", "grade_profiles.md"),
        [
            os.path.join(ROOT, "course-03-split", "references", "grade_profiles.md"),
            os.path.join(ROOT, "course-04-text", "references", "grade_profiles.md"),
            os.path.join(ROOT, "course-04-soal", "references", "grade_profiles.md"),
            os.path.join(ROOT, "course-04-video", "references", "grade_profiles.md"),
        ],
    ),
]


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def check_sync() -> int:
    drifted: list[str] = []
    for src, targets in SYNC_GROUPS:
        if not os.path.exists(src):
            raise FileNotFoundError(f"Missing shared source: {src}")
        src_bytes = _read_bytes(src)
        src_rel = os.path.relpath(src, ROOT)
        for dst in targets:
            dst_rel = os.path.relpath(dst, ROOT)
            if not os.path.exists(dst):
                drifted.append(f"MISSING: {dst_rel} (source: {src_rel})")
            elif _read_bytes(dst) != src_bytes:
                drifted.append(f"OUT_OF_SYNC: {dst_rel} != {src_rel}")

    if drifted:
        for msg in drifted:
            print(msg, file=sys.stderr)
        print(f"Sync check FAILED ({len(drifted)} issue(s)). Run `python3 skills/sync_shared_refs.py`.", file=sys.stderr)
        return 1

    total = sum(len(targets) for _, targets in SYNC_GROUPS)
    print(f"Sync check OK: all {total} target file(s) match skills/_shared/.")
    return 0


def apply_sync() -> int:
    for src, targets in SYNC_GROUPS:
        if not os.path.exists(src):
            raise FileNotFoundError(f"Missing shared source: {src}")
        for dst in targets:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            print(f"Synced -> {os.path.relpath(dst, ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync shared writing standards and scripts into course-04-* skills.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify targets match _shared/ without modifying files (exit 1 if out of sync)",
    )
    args = parser.parse_args()
    if args.check:
        return check_sync()
    return apply_sync()


if __name__ == "__main__":
    raise SystemExit(main())
