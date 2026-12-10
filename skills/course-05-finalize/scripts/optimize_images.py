#!/usr/bin/env python3
"""Optimize course images (PNG bit/palette reduction via pngquant + JPEG web/desktop resize/compression).

Designed for course-05-finalize so final images stay crisp on Web & Desktop
while keeping repository and LMS payload sizes compact.
"""

import argparse
import glob
import os
import shutil
import subprocess


def optimize_png(path: str, colors: int = 256, dry_run: bool = False) -> tuple[int, int, str]:
    before = os.path.getsize(path)
    if dry_run:
        return before, before, "dry-run"

    pq = shutil.which("pngquant")
    if pq:
        res = subprocess.run(
            [pq, str(colors), "--speed", "1", "--skip-if-larger", "--ext", ".png", "--force", path],
            capture_output=True,
            text=True,
        )
        after = os.path.getsize(path)
        if res.returncode == 0:
            return before, after, f"pngquant({colors})"
        if res.returncode == 98:
            return before, after, "skipped(already_smaller)"

    try:
        from PIL import Image

        tmp = path + ".tmp.png"
        with Image.open(path) as im:
            q = im.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
            q.save(tmp, optimize=True)
        if os.path.getsize(tmp) < before:
            os.replace(tmp, path)
            return before, os.path.getsize(path), f"pillow-quantize({colors})"
        os.remove(tmp)
        return before, before, "skipped(already_smaller)"
    except Exception as e:
        return before, before, f"error({e})"


def optimize_jpg(path: str, max_width: int = 1280, quality: int = 82, dry_run: bool = False) -> tuple[int, int, str]:
    before = os.path.getsize(path)
    if dry_run:
        return before, before, "dry-run"

    try:
        from PIL import Image, ImageOps

        tmp = path + ".tmp.jpg"
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            w, h = im.size
            if w > max_width:
                new_h = max(1, int(h * (max_width / w)))
                im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
            im.save(tmp, format="JPEG", quality=quality, optimize=True, progressive=True)
        after_tmp = os.path.getsize(tmp)
        if after_tmp < before:
            os.replace(tmp, path)
            return before, after_tmp, f"jpeg(q={quality},w<={max_width})"
        os.remove(tmp)
        return before, before, "skipped(already_optimal)"
    except Exception as e:
        return before, before, f"error({e})"


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize course content/images PNG & JPG assets for Web/Desktop.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing content/images/")
    parser.add_argument("--png-colors", type=int, default=256, help="Max palette colors for PNG (default 256)")
    parser.add_argument("--chart-colors", type=int, default=32, help="Max palette colors for *_chart_*.png (default 32)")
    parser.add_argument("--max-width", type=int, default=1280, help="Max JPEG width in px (default 1280)")
    parser.add_argument("--jpg-quality", type=int, default=82, help="JPEG quality 1-95 (default 82)")
    parser.add_argument("--dry-run", action="store_true", help="Report file sizes without modifying files")
    args = parser.parse_args()

    img_dir = os.path.join(args.course_dir, "content", "images")
    if not os.path.isdir(img_dir):
        print(f"No images directory at {img_dir}")
        return 0

    files = sorted(glob.glob(os.path.join(img_dir, "*")))
    tot_before = 0
    tot_after = 0
    for fpath in files:
        if not os.path.isfile(fpath):
            continue
        ext = os.path.splitext(fpath)[1].lower()
        name = os.path.basename(fpath)
        if ext == ".png":
            cols = args.chart_colors if "chart" in name.lower() else args.png_colors
            b, a, mode = optimize_png(fpath, colors=cols, dry_run=args.dry_run)
        elif ext in (".jpg", ".jpeg"):
            b, a, mode = optimize_jpg(fpath, max_width=args.max_width, quality=args.jpg_quality, dry_run=args.dry_run)
        else:
            continue
        tot_before += b
        tot_after += a
        saved_pct = ((b - a) / b * 100.0) if b else 0.0
        print(f"{name:40s} {b/1024:7.1f} KB -> {a/1024:7.1f} KB ({saved_pct:4.1f}% saved) [{mode}]")

    tot_pct = ((tot_before - tot_after) / tot_before * 100.0) if tot_before else 0.0
    print(f"Total: {tot_before/1024:.1f} KB -> {tot_after/1024:.1f} KB ({tot_pct:.1f}% saved)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
