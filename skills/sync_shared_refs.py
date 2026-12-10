#!/usr/bin/env python3
"""Sync shared writing standards from skills/_shared/ into content skills.

Keeping a copy in each skill's references/ folder keeps every skill directory
self-contained when installed or synced individually via Skillshare.
"""

import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "_shared", "writing_standards.md")
TARGETS = [
    os.path.join(ROOT, "course-04-text", "references", "writing_standards.md"),
    os.path.join(ROOT, "course-04-soal", "references", "writing_standards.md"),
    os.path.join(ROOT, "course-04-video", "references", "writing_standards.md"),
]


def main() -> int:
    if not os.path.exists(SRC):
        raise FileNotFoundError(f"Missing shared source: {SRC}")
    for dst in TARGETS:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(SRC, dst)
        print(f"Synced -> {os.path.relpath(dst, ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
