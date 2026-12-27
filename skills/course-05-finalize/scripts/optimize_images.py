#!/usr/bin/env python3
"""Optimize course images with content-aware 4-tier sizing + PNG/JPEG compression.

Supports Pillow as well as CLI fallbacks (pngquant, ImageMagick magick/convert, ffmpeg)
so simple diagrams and table icons are not kept at unnecessarily large dimensions or file sizes.
"""

import argparse
import glob
import json
import os
import shutil
import struct
import subprocess


DEFAULT_TIER_WIDTHS = {
    "icon": 48,
    "compact": 640,
    "medium": 840,
    "wide": 1120,
}

WIDE_PREFIXES = ("cover", "peta_materi", "roadmap")
ICON_PREFIXES = ("icon_", "ikon_")
ICON_MARKERS = ("_icon_", "_ikon_")
COMPACT_PREFIXES = ("soal_", "mini_", "simple_")
COMPACT_MARKERS = ("_simple_", "_mini_", "_soal_", "_compact_")


def load_theme_tier_widths(course_dir: str | None = None, theme_file: str | None = None) -> dict[str, int]:
    """Read dynamic tier widths from <course_dir>/content/charts/theme.json (visual_standard.tiers)."""
    widths = dict(DEFAULT_TIER_WIDTHS)
    path = theme_file or (os.path.join(course_dir, "content", "charts", "theme.json") if course_dir else None)
    if not path or not os.path.exists(path):
        return widths
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        tiers = data.get("visual_standard", {}).get("tiers", {}) if isinstance(data, dict) else {}
        if isinstance(tiers, dict):
            for k in ("icon", "compact", "medium", "wide"):
                cfg = tiers.get(k)
                if isinstance(cfg, dict) and isinstance(cfg.get("width"), int) and cfg["width"] > 0:
                    widths[k] = cfg["width"]
                elif isinstance(cfg, int) and cfg > 0:
                    widths[k] = cfg
    except Exception:
        pass
    return widths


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


def load_size_overrides(course_dir: str, sizes_file: str | None = None) -> dict:
    """Load optional <course_dir>/content/charts/image_sizes.json overrides."""
    path = sizes_file or os.path.join(course_dir, "content", "charts", "image_sizes.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def resolve_image_tier(
    filename: str,
    overrides: dict | None = None,
    icon_w: int = DEFAULT_TIER_WIDTHS["icon"],
    compact_w: int = DEFAULT_TIER_WIDTHS["compact"],
    medium_w: int = DEFAULT_TIER_WIDTHS["medium"],
    wide_w: int = DEFAULT_TIER_WIDTHS["wide"],
    global_max_width: int | None = None,
) -> tuple[str, int]:
    """Determine (tier_label, max_width_px) based on overrides and filename complexity."""
    if global_max_width is not None:
        return "custom", global_max_width

    tier_map = {"icon": icon_w, "compact": compact_w, "medium": medium_w, "wide": wide_w}
    if overrides:
        ov_key = filename if filename in overrides else None
        if ov_key is None:
            stem = os.path.splitext(filename)[0]
            for k in overrides:
                if os.path.splitext(k)[0] == stem:
                    ov_key = k
                    break
        if ov_key is not None:
            val = overrides[ov_key]
            if isinstance(val, int) and val > 0:
                return "override", val
            if isinstance(val, str) and val.lower() in tier_map:
                t = val.lower()
                return t, tier_map[t]

    lower = filename.lower()
    if lower.startswith(ICON_PREFIXES) or any(m in lower for m in ICON_MARKERS):
        return "icon", icon_w
    if lower.startswith(WIDE_PREFIXES) or "_wide_" in lower:
        return "wide", wide_w
    if lower.startswith(COMPACT_PREFIXES) or any(m in lower for m in COMPACT_MARKERS):
        return "compact", compact_w
    return "medium", medium_w


def _find_imagemagick() -> str | None:
    return shutil.which("magick") or shutil.which("convert")


def _resize_image_cli(
    src_path: str,
    dst_path: str,
    max_width: int,
    is_jpeg: bool = False,
    quality: int = 82,
) -> str | None:
    """Resize/re-encode via ImageMagick or ffmpeg when Pillow is unavailable."""
    im_bin = _find_imagemagick()
    if im_bin:
        cmd = [im_bin, src_path, "-strip", "-resize", f"{max_width}x>"]
        if is_jpeg:
            cmd = [im_bin, src_path, "-auto-orient", "-strip", "-resize", f"{max_width}x>", "-interlace", "Plane", "-quality", str(quality), dst_path]
        else:
            cmd.append(dst_path)
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
            return os.path.basename(im_bin)

    ff_bin = shutil.which("ffmpeg")
    if ff_bin:
        cmd = [ff_bin, "-y", "-loglevel", "error", "-i", src_path, "-vf", f"scale='min({max_width},iw)':-2"]
        if is_jpeg:
            cmd.extend(["-q:v", "4"])
        cmd.append(dst_path)
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
            return "ffmpeg"
    return None


def optimize_png(
    path: str,
    colors: int = 256,
    max_width: int = DEFAULT_TIER_WIDTHS["medium"],
    dry_run: bool = False,
) -> tuple[int, int, str]:
    before = os.path.getsize(path)
    if dry_run:
        return before, before, f"dry-run(max_w={max_width})"

    w_before = _get_image_width(path)
    need_resize = bool(w_before and w_before > max_width)
    work_path = path + ".work.png"
    shutil.copy2(path, work_path)
    modes: list[str] = []
    resized = False

    try:
        if need_resize:
            try:
                from PIL import Image  # type: ignore

                with Image.open(work_path) as im:
                    w, h = im.size
                    if w > max_width:
                        new_h = max(1, int(h * (max_width / w)))
                        im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
                        im.save(work_path, format="PNG", optimize=True)
                        resized = True
                        modes.append(f"pillow-resize({max_width})")
            except Exception:
                cli_used = _resize_image_cli(path, work_path, max_width, is_jpeg=False)
                if cli_used:
                    resized = True
                    modes.append(f"{cli_used}-resize({max_width})")

        pq = shutil.which("pngquant")
        quant_done = False
        if pq:
            res = subprocess.run(
                [pq, str(colors), "--speed", "1", "--skip-if-larger", "--ext", ".png", "--force", work_path],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0:
                modes.append(f"pngquant({colors})")
                quant_done = True
            elif res.returncode == 98:
                modes.append("pngquant-skipped")
                quant_done = True

        if not quant_done:
            try:
                from PIL import Image  # type: ignore

                q_tmp = path + ".qtmp.png"
                with Image.open(work_path) as im:
                    q = im.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
                    q.save(q_tmp, optimize=True)
                if os.path.getsize(q_tmp) < os.path.getsize(work_path):
                    os.replace(q_tmp, work_path)
                    modes.append(f"pillow-quantize({colors})")
                else:
                    os.remove(q_tmp)
            except Exception as e:
                if not modes:
                    modes.append(f"error({e})")

        after_work = os.path.getsize(work_path)
        if resized or after_work < before:
            os.replace(work_path, path)
            return before, os.path.getsize(path), "+".join(modes) or "optimized"
        return before, before, "+".join(modes) or "skipped(already_smaller)"
    finally:
        if os.path.exists(work_path):
            os.remove(work_path)


def optimize_jpg(
    path: str,
    max_width: int = DEFAULT_TIER_WIDTHS["medium"],
    quality: int = 82,
    dry_run: bool = False,
) -> tuple[int, int, str]:
    before = os.path.getsize(path)
    if dry_run:
        return before, before, f"dry-run(max_w={max_width})"

    w_before = _get_image_width(path)
    need_resize = bool(w_before and w_before > max_width)
    tmp = path + ".tmp.jpg"
    used_mode = ""

    try:
        try:
            from PIL import Image, ImageOps  # type: ignore

            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                w, h = im.size
                if w > max_width:
                    new_h = max(1, int(h * (max_width / w)))
                    im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
                im.save(tmp, format="JPEG", quality=quality, optimize=True, progressive=True)
            used_mode = f"pillow-jpeg(q={quality},w<={max_width})"
        except Exception as pil_err:
            cli_used = _resize_image_cli(path, tmp, max_width, is_jpeg=True, quality=quality)
            if cli_used:
                used_mode = f"{cli_used}-jpeg(q={quality},w<={max_width})"
            else:
                return before, before, f"error({pil_err})"

        after_tmp = os.path.getsize(tmp)
        if need_resize or after_tmp < before:
            os.replace(tmp, path)
            return before, after_tmp, used_mode
        return before, before, "skipped(already_optimal)"
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def export_smart_webp(
    src_path: str,
    dst_path: str,
    max_width: int | None = None,
    quality: int = 82,
    diagram_colors: int = 128,
) -> tuple[int, str]:
    """Export Smart WebP: lossy q=82 for covers/JPEGs, pngquant(128)+lossless WebP for sharp diagrams."""
    src_l = os.path.basename(src_path).lower()
    ext_l = os.path.splitext(src_path)[1].lower()
    is_cover_or_photo = src_l.startswith(("cover", "foto_", "photo_")) or ext_l in (".jpg", ".jpeg")

    if not is_cover_or_photo:
        work_png = dst_path + ".smart_tmp.png"
        q_png = dst_path + ".smart_q.png"
        try:
            from PIL import Image  # type: ignore

            with Image.open(src_path) as im:
                if max_width and im.width > max_width:
                    new_h = max(1, int(im.height * (max_width / im.width)))
                    im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
                im.save(work_png, format="PNG")
            pq = shutil.which("pngquant")
            enc_src = work_png
            used_q = "pillow"
            if pq and diagram_colors > 0:
                res = subprocess.run(
                    [pq, str(diagram_colors), "--speed", "1", "--force", "--output", q_png, work_png],
                    capture_output=True,
                    text=True,
                )
                if res.returncode in (0, 99) and os.path.exists(q_png) and os.path.getsize(q_png) > 0:
                    enc_src = q_png
                    used_q = f"pngquant({diagram_colors})"
            with Image.open(enc_src) as qim:
                qim.save(dst_path, format="WEBP", lossless=True, quality=100, method=6)
            return os.path.getsize(dst_path), f"{used_q}+webp-lossless"
        except Exception:
            pass
        finally:
            for tp in (work_png, q_png):
                if os.path.exists(tp):
                    os.remove(tp)

    try:
        from PIL import Image  # type: ignore

        with Image.open(src_path) as im:
            if max_width and im.width > max_width:
                new_h = max(1, int(im.height * (max_width / im.width)))
                im = im.resize((max_width, new_h), Image.Resampling.LANCZOS)
            im.save(dst_path, format="WEBP", quality=quality, method=6)
        return os.path.getsize(dst_path), f"pillow-webp(q={quality})"
    except Exception:
        im_bin = _find_imagemagick()
        if im_bin:
            cmd = [im_bin, src_path, "-strip"]
            if max_width:
                cmd.extend(["-resize", f"{max_width}x>"])
            if not is_cover_or_photo:
                cmd.extend(["-define", "webp:lossless=true", "-define", "webp:method=6", dst_path])
            else:
                cmd.extend(["-quality", str(quality), dst_path])
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0 and os.path.exists(dst_path) and os.path.getsize(dst_path) > 0:
                return os.path.getsize(dst_path), f"{os.path.basename(im_bin)}-webp({'lossless' if not is_cover_or_photo else f'q={quality}'})"
    return 0, "webp-unavailable"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Optimize course content/images assets with content-aware 4-tier sizing (Smart WebP, PNG, JPG)."
    )
    parser.add_argument("--course-dir", required=True, help="Course directory containing content/images/")
    parser.add_argument("--png-colors", type=int, default=256, help="Max palette colors for PNG (default 256)")
    parser.add_argument("--chart-colors", type=int, default=32, help="Max palette colors for *_chart_*.png (default 32)")
    parser.add_argument("--diagram-colors", type=int, default=128, help="Palette colors before lossless WebP for sharp diagrams (default 128)")
    parser.add_argument("--icon-width", type=int, default=None, help="Max width for per-item table icons (default from theme.json or 48)")
    parser.add_argument("--compact-width", type=int, default=None, help="Max width for compact/simple visuals (default from theme.json or 640)")
    parser.add_argument("--medium-width", type=int, default=None, help="Max width for standard content diagrams (default from theme.json or 840)")
    parser.add_argument("--wide-width", type=int, default=None, help="Max width for cover/roadmap wide visuals (default from theme.json or 1120)")
    parser.add_argument("--max-width", type=int, default=None, help="Optional single max width overriding all tiers")
    parser.add_argument("--theme-file", default=None, help="Optional path to course theme.json (visual_standard.tiers & format)")
    parser.add_argument("--sizes-file", default=None, help="Optional path to image_sizes.json overrides")
    parser.add_argument("--jpg-quality", type=int, default=82, help="JPEG quality 1-95 (default 82)")
    parser.add_argument("--format", choices=["auto", "webp", "png", "both"], default="auto", help="Output format: auto (follows theme.json, webp default), webp, png, or both")
    parser.add_argument("--webp-quality", type=int, default=82, help="Lossy WebP quality for covers/photos 1-100 (default 82)")
    parser.add_argument("--keep-source", action="store_true", help="Keep original .png/.jpg when converting to .webp")
    parser.add_argument("--dry-run", action="store_true", help="Report file sizes without modifying files")
    args = parser.parse_args()

    img_dir = os.path.join(args.course_dir, "content", "images")
    if not os.path.isdir(img_dir):
        print(f"No images directory at {img_dir}")
        return 0

    theme_widths = load_theme_tier_widths(args.course_dir, theme_file=args.theme_file)
    icon_w = args.icon_width if args.icon_width is not None else theme_widths["icon"]
    compact_w = args.compact_width if args.compact_width is not None else theme_widths["compact"]
    medium_w = args.medium_width if args.medium_width is not None else theme_widths["medium"]
    wide_w = args.wide_width if args.wide_width is not None else theme_widths["wide"]

    overrides = load_size_overrides(args.course_dir, sizes_file=args.sizes_file)
    files = sorted(glob.glob(os.path.join(img_dir, "*")))
    has_webp = any(os.path.splitext(p)[1].lower() == ".webp" for p in files if os.path.isfile(p))

    tpath = args.theme_file or os.path.join(args.course_dir, "content", "charts", "theme.json")
    theme_fmt: str | None = None
    if tpath and os.path.exists(tpath):
        try:
            with open(tpath, "r", encoding="utf-8") as tf:
                tdata = json.load(tf)
            raw_fmt = tdata.get("visual_standard", {}).get("format") if isinstance(tdata, dict) else None
            if isinstance(raw_fmt, str) and raw_fmt.strip():
                theme_fmt = raw_fmt.strip().lower()
        except Exception:
            theme_fmt = None

    if args.format != "auto":
        out_fmt = args.format
    elif theme_fmt in ("webp", "png", "both"):
        out_fmt = theme_fmt
    elif has_webp:
        out_fmt = "webp"
    else:
        out_fmt = "png"

    tot_before = 0
    tot_after = 0
    for fpath in files:
        if not os.path.isfile(fpath):
            continue
        ext = os.path.splitext(fpath)[1].lower()
        name = os.path.basename(fpath)
        if ext not in (".png", ".jpg", ".jpeg", ".webp"):
            continue

        tier, max_w = resolve_image_tier(
            name,
            overrides=overrides,
            icon_w=icon_w,
            compact_w=compact_w,
            medium_w=medium_w,
            wide_w=wide_w,
            global_max_width=args.max_width,
        )
        w_before = _get_image_width(fpath)
        b = os.path.getsize(fpath)

        if out_fmt == "webp" and not args.dry_run:
            stem = os.path.splitext(fpath)[0]
            webp_path = stem + ".webp"
            a, mode = export_smart_webp(
                fpath,
                webp_path,
                max_width=max_w,
                quality=args.webp_quality,
                diagram_colors=args.diagram_colors,
            )
            if a <= 0:
                a, mode = b, "webp-failed"
            elif ext != ".webp" and not args.keep_source and os.path.exists(fpath):
                os.remove(fpath)
            w_after = _get_image_width(webp_path) or w_before
            out_name = os.path.basename(webp_path)
        else:
            if ext == ".png":
                cols = args.chart_colors if (tier == "icon" or "chart" in name.lower() or "simple" in name.lower()) else args.png_colors
                b, a, mode = optimize_png(fpath, colors=cols, max_width=max_w, dry_run=args.dry_run)
            elif ext == ".webp":
                a, mode = (
                    export_smart_webp(fpath, fpath, max_width=max_w, quality=args.webp_quality, diagram_colors=args.diagram_colors)
                    if not args.dry_run
                    else (b, f"dry-run(max_w={max_w})")
                )
            else:
                b, a, mode = optimize_jpg(fpath, max_width=max_w, quality=args.jpg_quality, dry_run=args.dry_run)
            w_after = _get_image_width(fpath)
            out_name = name
            if out_fmt == "both" and ext != ".webp" and not args.dry_run:
                stem = os.path.splitext(fpath)[0]
                export_smart_webp(
                    fpath,
                    stem + ".webp",
                    max_width=None,
                    quality=args.webp_quality,
                    diagram_colors=args.diagram_colors,
                )

        tot_before += b
        tot_after += a
        saved_pct = ((b - a) / b * 100.0) if b else 0.0
        w_str = f"{w_before or '?'}->{w_after or '?'}px"
        print(
            f"{out_name:40s} [{tier:8s}] {w_str:13s} "
            f"{b/1024:7.1f} KB -> {a/1024:7.1f} KB ({saved_pct:4.1f}% saved) [{mode}]"
        )

    tot_pct = ((tot_before - tot_after) / tot_before * 100.0) if tot_before else 0.0
    print(f"Total: {tot_before/1024:.1f} KB -> {tot_after/1024:.1f} KB ({tot_pct:.1f}% saved)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
