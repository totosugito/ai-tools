#!/usr/bin/env python3
import argparse
import glob
import json
import os
import re
from urllib.parse import urlparse


TYPE_LABELS = {
    "TIPE_TEXT": "Materi",
    "TIPE_VIDEO": "Video (Storyboard)",
    "TIPE_SOAL": "Latihan Soal",
}


def is_full_page_url(url: str) -> bool:
    """Return True iff url is an http(s) URL pointing to a specific page/resource (not domain-only)."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return bool(parsed.path.strip("/")) or bool(parsed.query.strip())


def _infer_grade_profile(target_level: str) -> str:
    tl = (target_level or "").upper()
    if re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT|KELAS\s+1[0-2])\b", tl):
        return "SMA"
    if re.search(r"\b(?:SMP|MTS|KELAS\s+[7-9])\b", tl):
        return "SMP"
    if re.search(r"\b(?:SD|MI|KELAS\s+[1-6])\b", tl):
        return "SD"
    return "UMUM"


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_cover_image(course_dir: str, explicit_cover: str | None) -> str | None:
    if explicit_cover:
        abs_p = explicit_cover if os.path.isabs(explicit_cover) else os.path.join(course_dir, explicit_cover)
        if os.path.exists(abs_p):
            return os.path.relpath(abs_p, course_dir).replace(os.sep, "/")

    patterns = [
        os.path.join(course_dir, "content", "images", "cover_*"),
        os.path.join(course_dir, "content", "images", "cover.*"),
        os.path.join(course_dir, "images", "cover_*"),
    ]
    for pat in patterns:
        matches = sorted(glob.glob(pat))
        if matches:
            return os.path.relpath(matches[0], course_dir).replace(os.sep, "/")
    return None


def find_roadmap_image(course_dir: str) -> str | None:
    """Locate optional Peta Materi / learning roadmap banner in content/images/."""
    patterns = [
        os.path.join(course_dir, "content", "images", "peta_materi*"),
        os.path.join(course_dir, "content", "images", "roadmap_*"),
    ]
    for pat in patterns:
        matches = sorted(glob.glob(pat))
        if matches:
            return os.path.relpath(matches[0], course_dir).replace(os.sep, "/")
    return None


def _unit_status_tag(unit: dict) -> str:
    status = unit.get("status")
    return "" if status == "done" else f" *(`{status}`)*"


def _round_pct_triplet(a: float, b: float, c: float) -> tuple[int, int, int]:
    """Round three non-negative numbers to integer percentages summing to 100."""
    total = a + b + c
    if total <= 0:
        return 0, 0, 0
    raw = [a * 100.0 / total, b * 100.0 / total, c * 100.0 / total]
    floors = [int(x) for x in raw]
    rem = 100 - sum(floors)
    order = sorted(range(3), key=lambda idx: raw[idx] - floors[idx], reverse=True)
    for idx in order[:rem]:
        floors[idx] += 1
    return floors[0], floors[1], floors[2]


def _is_icon_image(img_ref: str) -> bool:
    fname = os.path.basename(img_ref.split("?")[0]).lower()
    return fname.startswith(("icon_", "ikon_")) or "_icon_" in fname or "_ikon_" in fname


def _classify_image_origin(img_ref: str, caption: str) -> str:
    cap_l = (caption or "").lower()
    if "sumber:" in cap_l and ("http" in cap_l or "[" in caption):
        return "ref"
    if "sources/local/" in img_ref.replace("\\", "/") or "sumber lokal" in cap_l:
        return "local"
    return "ai"


def _extract_unit_images(course_dir: str, output_path: str) -> list[tuple[str, str]]:
    """Return deduplicated (normalized_image_path, origin) pairs from a unit Markdown file."""
    abs_md = os.path.join(course_dir, output_path)
    if not os.path.isfile(abs_md):
        return []
    with open(abs_md, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.read().splitlines()

    md_dir = os.path.dirname(abs_md)
    found: list[tuple[str, str]] = []
    seen: set[str] = set()

    for idx, line in enumerate(lines):
        for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", line):
            img_ref = m.group(1).strip()
            if _is_icon_image(img_ref):
                continue
            if img_ref.startswith(("http://", "https://")):
                norm_key = img_ref
            else:
                norm_key = os.path.normpath(os.path.join(md_dir, img_ref))

            caption = ""
            look = idx + 1
            seen_nonempty = 0
            while look < len(lines) and seen_nonempty < 2:
                s = lines[look].strip()
                if s:
                    seen_nonempty += 1
                    if s.startswith("*") and s.endswith("*"):
                        caption = s
                        break
                look += 1

            origin = _classify_image_origin(img_ref, caption)
            if norm_key not in seen:
                seen.add(norm_key)
                found.append((norm_key, origin))
    return found


def _resolve_unit_provenance(unit: dict) -> tuple[float, float, float, bool]:
    """Return (local_pct, web_ref_pct, ai_pct, is_estimated)."""
    prov = unit.get("provenance")
    if isinstance(prov, dict):
        l = prov.get("local_pct")
        w = prov.get("web_ref_pct")
        a = prov.get("ai_pct")
        if all(isinstance(v, (int, float)) for v in (l, w, a)) and abs(l + w + a - 100) <= 1e-6:
            return float(l), float(w), float(a), False

    sfiles = unit.get("source_files") or []
    local_cnt = sum(1 for s in sfiles if "sources/local/" in s.replace("\\", "/"))
    web_cnt = sum(1 for s in sfiles if "sources/web/" in s.replace("\\", "/"))
    tot = local_cnt + web_cnt
    if tot == 0:
        return 0.0, 0.0, 100.0, True
    return 80.0 * local_cnt / tot, 80.0 * web_cnt / tot, 20.0, True


def _summarize_bucket(
    bucket_units: list[dict],
    course_dir: str,
    extra_images: list[tuple[str, str]] | None = None,
) -> tuple[tuple[int, int, int], tuple[int, int, int], int, bool]:
    if not bucket_units:
        l_p, w_p, a_p = 0, 0, 0
        any_est = False
    else:
        sum_l = sum_w = sum_a = 0.0
        any_est = False
        for u in bucket_units:
            l, w, a, est = _resolve_unit_provenance(u)
            sum_l += l
            sum_w += w
            sum_a += a
            any_est = any_est or est
        l_p, w_p, a_p = _round_pct_triplet(sum_l, sum_w, sum_a)

    img_map: dict[str, str] = {}
    for u in bucket_units:
        for norm_key, origin in _extract_unit_images(course_dir, u.get("output_path", "")):
            img_map.setdefault(norm_key, origin)
    if extra_images:
        for norm_key, origin in extra_images:
            img_map.setdefault(norm_key, origin)

    img_total = len(img_map)
    if img_total == 0:
        img_pcts = (0, 0, 0)
    else:
        cnt_l = sum(1 for v in img_map.values() if v == "local")
        cnt_r = sum(1 for v in img_map.values() if v == "ref")
        cnt_a = sum(1 for v in img_map.values() if v == "ai")
        img_pcts = _round_pct_triplet(cnt_l, cnt_r, cnt_a)
    return (l_p, w_p, a_p), img_pcts, img_total, any_est


def _append_toc_sections(lines: list[str], outline: dict, units: list[dict]) -> None:
    for ch in outline.get("chapters", []):
        ch_id = ch["chapter_id"]
        lines.append(f"### Bab {ch['order']}: {ch['title']}")
        if ch.get("summary"):
            lines.append(f"*{ch['summary']}*")
        lines.append("")

        for sub in ch.get("sub_chapters", []):
            sub_id = sub["sub_chapter_id"]
            lines.append(f"#### {ch['order']}.{sub['order']} {sub['title']}")
            sub_units = [
                u for u in units
                if u.get("sub_chapter_id") == sub_id and u.get("status") != "skipped"
            ]
            sub_units.sort(key=lambda x: x.get("order", 0))
            for u in sub_units:
                label = TYPE_LABELS.get(u["type"], u["type"])
                lines.append(f"- **[{label}]** [{u['title']}]({u['output_path']}){_unit_status_tag(u)}")
            lines.append("")

        ch_units = [
            u for u in units
            if u.get("chapter_id") == ch_id
            and u.get("scope_level") == "chapter"
            and u.get("status") != "skipped"
        ]
        ch_units.sort(key=lambda x: x.get("order", 0))
        if ch_units:
            lines.append(f"#### Evaluasi Bab {ch['order']}")
            for u in ch_units:
                label = TYPE_LABELS.get(u["type"], u["type"])
                lines.append(f"- **[{label}]** [{u['title']}]({u['output_path']}){_unit_status_tag(u)}")
            lines.append("")

    course_units = [
        u for u in units
        if u.get("scope_level") == "course" and u.get("status") != "skipped"
    ]
    course_units.sort(key=lambda x: x.get("order", 0))
    if course_units:
        lines.append("### Evaluasi Akhir Course")
        lines.append("")
        for u in course_units:
            label = TYPE_LABELS.get(u["type"], u["type"])
            lines.append(f"- **[{label}]** [{u['title']}]({u['output_path']}){_unit_status_tag(u)}")
        lines.append("")


def build_index(
    course_dir: str,
    cover_path: str | None = None,
    cover_source: str | None = None,
    summary_text: str | None = None,
    summary_file: str | None = None,
) -> str:
    outline_path = os.path.join(course_dir, "outline.json")
    plan_path = os.path.join(course_dir, "course_plan.json")
    if not os.path.exists(outline_path) or not os.path.exists(plan_path):
        raise FileNotFoundError("Both outline.json and course_plan.json are required in course_dir")

    outline = load_json(outline_path)
    plan = load_json(plan_path)
    units = plan.get("units", [])
    grade_profile = plan.get("grade_profile") or _infer_grade_profile(plan.get("target_level", ""))

    file_summary = ""
    if summary_file:
        if not os.path.exists(summary_file):
            raise FileNotFoundError(f"Summary file not found: {summary_file}")
        with open(summary_file, "r", encoding="utf-8") as f:
            file_summary = f.read().strip()

    cov_src = cover_source or plan.get("cover_source_url")
    if cov_src:
        for m in re.finditer(r"https?://[^\s)>*`]+", cov_src):
            u = m.group(0).rstrip(".,;")
            if not is_full_page_url(u):
                raise ValueError(f"cover_source must contain a full page/file URL (not domain-only): '{u}'")

    resolved_cover = find_cover_image(course_dir, cover_path)
    resolved_roadmap = find_roadmap_image(course_dir)
    summary = summary_text or file_summary or plan.get("course_summary") or outline.get("course_summary") or ""
    if not summary:
        ch_titles = ", ".join(ch["title"] for ch in outline.get("chapters", []))
        summary = (
            f"Kursus **{plan['course_title']}** disusun khusus untuk tingkat **{plan['target_level']}**. "
            f"Pembahasan mencakup: {ch_titles}, dilengkapi materi terstruktur, ilustrasi visual, serta contoh dan latihan soal."
        )

    # 1. Build Student-Facing README.md
    student_lines: list[str] = [
        f"# {plan['course_title']}",
        "",
        f"- **Jenjang:** {plan['target_level']}",
        "",
    ]

    if resolved_cover:
        student_lines.extend([
            f"![Cover {plan['course_title']}]({resolved_cover})",
            "",
        ])
        if cov_src:
            student_lines.append(f"*Gambar: Ilustrasi cover kursus {plan['course_title']}. (Sumber: {cov_src})*")
        else:
            student_lines.append(f"*Gambar: Ilustrasi cover kursus {plan['course_title']}. (Ilustrasi dibuat dengan AI)*")
        student_lines.append("")

    student_lines.extend([
        "## Pengantar",
        "",
        summary,
        "",
    ])

    if resolved_roadmap:
        student_lines.extend([
            "## Peta Materi",
            "",
            f"![Peta Materi {plan['course_title']}]({resolved_roadmap})",
            "",
            f"*Gambar: Peta materi dan alur belajar {plan['course_title']}. (Ilustrasi dibuat dengan AI)*",
            "",
        ])

    student_lines.extend([
        "## Yang Akan Kamu Pelajari",
        "",
    ])
    for idx, obj in enumerate(outline.get("learning_objectives", []), 1):
        student_lines.append(f"{idx}. {obj}")
    student_lines.append("")

    student_lines.extend(["---", "", "## Daftar Isi", ""])
    _append_toc_sections(student_lines, outline, units)

    if grade_profile in ("SD", "SMP"):
        student_lines.extend([
            "---",
            "",
            "## Cara Belajar",
            "",
            "1. Baca materi dan perhatikan gambar serta tabel ringkasannya terlebih dahulu.",
            "2. Pelajari contoh soal dan ikuti setiap langkah penyelesaiannya dengan tenang.",
            "3. Ingat baik-baik catatan pada kotak **Tip** dan **Peringatan** agar terhindar dari kesalahan umum.",
            "4. Kerjakan latihan soal secara mandiri sebelum membuka kunci jawaban dan pembahasan.",
            "",
        ])

    student_lines.extend([
        "---",
        "",
        "*Untuk guru dan tim kurikulum: lihat batas cakupan, referensi sumber, dan komposisi materi/aset pada [COURSE_REPORT.md](COURSE_REPORT.md).*",
        "",
    ])

    readme_path = os.path.join(course_dir, "README.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(student_lines).rstrip() + "\n")

    raw_ill = plan.get("illustration_pct")
    eff_ill = (
        raw_ill
        if isinstance(raw_ill, int) and not isinstance(raw_ill, bool)
        else {"SD": 75, "SMP": 50, "SMA": 35, "UMUM": 25}.get(grade_profile, 50)
    )

    # 2. Build Admin/QA/Curriculum COURSE_REPORT.md
    report_lines: list[str] = [
        f"# Laporan Course: {plan['course_title']}",
        "",
        f"- **Topik:** {plan['topic']}",
        f"- **Jenjang Target:** {plan['target_level']}",
        f"- **Grade Profile:** `{grade_profile}`",
        f"- **Target Ilustrasi (`illustration_pct`):** {eff_ill}%",
    ]

    theme_path = os.path.join(course_dir, "content", "charts", "theme.json")
    if os.path.exists(theme_path):
        try:
            theme_cfg = load_json(theme_path)
            vs = theme_cfg.get("visual_standard", {}) if isinstance(theme_cfg, dict) else {}
            base_t = theme_cfg.get("base_theme") or theme_cfg.get("name") or "-"
            fmt = vs.get("format", "png")
            opt = vs.get("optimizer", "pngquant")
            backend = vs.get("sprite_backend", "-")
            report_lines.append(
                f"- **Standar Visual (`theme.json`):** tema `{base_t}`, format `{fmt}` (`{opt}`), backend ilustrasi AI `{backend}`"
            )
        except Exception:
            pass

    counts: dict[str, int] = {}
    for u in units:
        if u.get("status") != "skipped":
            counts[u["type"]] = counts.get(u["type"], 0) + 1
    if counts:
        report_lines.append("- **Komposisi Modul:** " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    report_lines.append("")

    sb = plan.get("scope_boundaries") or outline.get("scope_boundaries") or {}
    if sb:
        report_lines.extend(["## Batas Cakupan", ""])
        if sb.get("included"):
            report_lines.append("**Termasuk:**")
            for item in sb["included"]:
                report_lines.append(f"- {item}")
            report_lines.append("")
        if sb.get("excluded"):
            report_lines.append("**Di luar cakupan:**")
            for item in sb["excluded"]:
                report_lines.append(f"- {item}")
            report_lines.append("")

    active_units = [u for u in units if u.get("status") != "skipped"]
    if active_units:
        report_lines.extend([
            "## Ringkasan Sumber Materi & Aset Visual",
            "",
            "| Bab / Bagian | Materi Lokal | Materi Ref. Web | Pengayaan AI | Gambar Lokal | Gambar Ref. Luar | Gambar AI/Internal | Total Gambar |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        used_est = False
        for ch in outline.get("chapters", []):
            ch_id = ch["chapter_id"]
            ch_all_units = [u for u in active_units if u.get("chapter_id") == ch_id]
            if not ch_all_units:
                continue
            mat_p, img_p, img_tot, est = _summarize_bucket(ch_all_units, course_dir)
            used_est = used_est or est
            img_cells = (
                f"{img_p[0]}% | {img_p[1]}% | {img_p[2]}%"
                if img_tot > 0
                else "- | - | -"
            )
            report_lines.append(
                f"| Bab {ch['order']}: {ch['title']} | {mat_p[0]}% | {mat_p[1]}% | {mat_p[2]}% | {img_cells} | {img_tot} |"
            )

        course_eval_units = [u for u in active_units if u.get("scope_level") == "course"]
        if course_eval_units:
            mat_p, img_p, img_tot, est = _summarize_bucket(course_eval_units, course_dir)
            used_est = used_est or est
            img_cells = (
                f"{img_p[0]}% | {img_p[1]}% | {img_p[2]}%"
                if img_tot > 0
                else "- | - | -"
            )
            report_lines.append(
                f"| Evaluasi Akhir Course | {mat_p[0]}% | {mat_p[1]}% | {mat_p[2]}% | {img_cells} | {img_tot} |"
            )

        extra_global: list[tuple[str, str]] = []
        if resolved_cover:
            cover_abs = os.path.normpath(os.path.join(course_dir, resolved_cover))
            extra_global.append((cover_abs, "ref" if cov_src else "ai"))
        if resolved_roadmap:
            roadmap_abs = os.path.normpath(os.path.join(course_dir, resolved_roadmap))
            extra_global.append((roadmap_abs, "ai"))

        tot_mat, tot_img, tot_img_cnt, est = _summarize_bucket(active_units, course_dir, extra_images=extra_global)
        used_est = used_est or est
        tot_img_cells = (
            f"**{tot_img[0]}%** | **{tot_img[1]}%** | **{tot_img[2]}%**"
            if tot_img_cnt > 0
            else "**-** | **-** | **-**"
        )
        report_lines.append(
            f"| **Total Course** | **{tot_mat[0]}%** | **{tot_mat[1]}%** | **{tot_mat[2]}%** | {tot_img_cells} | **{tot_img_cnt}** |"
        )
        report_lines.append("")
        if used_est:
            report_lines.append(
                "*Catatan: Sebagian unit belum mencatat `provenance` eksplisit sehingga persentase materi diestimasi dari proporsi `source_files`; komposisi gambar dihitung otomatis dari ilustrasi utama (di luar ikon kecil 48px inline tabel, termasuk gambar cover dan peta materi pada Total Course).*"
            )
        else:
            report_lines.append(
                "*Catatan: Komposisi materi berasal dari metadata `provenance` tiap unit; komposisi gambar dihitung otomatis dari ilustrasi utama (di luar ikon kecil 48px inline tabel, termasuk gambar cover dan peta materi pada Total Course).*"
            )
        report_lines.append("")

    report_lines.extend([
        "## Status Unit",
        "",
        "| Unit ID | Tipe | Judul | Output | Status |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])
    for u in units:
        report_lines.append(
            f"| `{u['unit_id']}` | `{u['type']}` | {u['title']} | [{u['output_path']}]({u['output_path']}) | `{u.get('status')}` |"
        )
    report_lines.append("")

    manifest_path = os.path.join(course_dir, "sources_manifest.json")
    if os.path.exists(manifest_path):
        try:
            manifest = load_json(manifest_path)
            m_sources = manifest.get("sources", [])
            has_scores = any(
                isinstance(s.get("confidence_pct"), int) or isinstance(s.get("topic_relevance_pct"), int)
                for s in m_sources
            )
            if m_sources and has_scores:
                report_lines.extend([
                    "## Ringkasan Kurasi Sumber",
                    "",
                    "| ID | Tipe | Judul | Relevansi | Nilai Tambah | Keyakinan | Status |",
                    "| :--- | :--- | :--- | :---: | :---: | :---: | :--- |",
                ])
                for s in m_sources:
                    sid = s.get("id", "-")
                    stype = s.get("type", "-")
                    stitle = (s.get("title") or "-").replace("|", "\\|")
                    rel = f"{s['topic_relevance_pct']}%" if isinstance(s.get("topic_relevance_pct"), int) else "-"
                    val = f"{s['value_add_pct']}%" if isinstance(s.get("value_add_pct"), int) else "-"
                    cp = s.get("confidence_pct")
                    rec = s.get("recommendation")
                    conf = f"{rec} ({cp}%)" if isinstance(cp, int) and rec else (f"{cp}%" if isinstance(cp, int) else "-")
                    st = s.get("status", "-")
                    report_lines.append(f"| `{sid}` | `{stype}` | {stitle} | {rel} | {val} | {conf} | `{st}` |")
                report_lines.append("")
        except Exception:
            pass

    seen_refs: set[str] = set()
    ref_items: list[str] = []
    if cov_src:
        ref_items.append(f"- Sumber gambar cover: {cov_src}")
        seen_refs.add(cov_src)
    for u in active_units:
        for sc in u.get("source_citations", []):
            url = sc.get("url", "")
            title = sc.get("title", "Sumber")
            if url and url not in seen_refs:
                seen_refs.add(url)
                ref_items.append(f"- [{title}]({url})")
    if ref_items:
        report_lines.extend(["## Referensi", ""])
        report_lines.extend(ref_items)
        report_lines.append("")

    report_path = os.path.join(course_dir, "COURSE_REPORT.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines).rstrip() + "\n")

    print(f"Generated student index -> {readme_path}")
    print(f"Generated course report -> {report_path}")
    return readme_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build student-facing <course_dir>/README.md and admin/provenance <course_dir>/COURSE_REPORT.md."
    )
    parser.add_argument("--course-dir", required=True, help="Course directory containing outline.json and course_plan.json")
    parser.add_argument("--cover", default=None, help="Optional path to cover image")
    parser.add_argument("--cover-source", default=None, help="Optional source URL/credit if cover is from an external source")
    parser.add_argument("--summary", default=None, help="Optional executive summary text")
    parser.add_argument("--summary-file", default=None, help="Optional path to UTF-8 text/Markdown file with course summary")
    args = parser.parse_args()

    build_index(
        args.course_dir,
        cover_path=args.cover,
        cover_source=args.cover_source,
        summary_text=args.summary,
        summary_file=args.summary_file,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
