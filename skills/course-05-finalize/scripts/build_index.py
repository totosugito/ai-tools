#!/usr/bin/env python3
import argparse
import glob
import json
import os


TYPE_LABELS = {
    "TIPE_TEXT": "Materi",
    "TIPE_VIDEO": "Video (Storyboard)",
    "TIPE_SOAL": "Contoh & Latihan Soal",
}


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


def _unit_status_tag(unit: dict) -> str:
    status = unit.get("status")
    return "" if status == "done" else f" *(`{status}`)*"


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

    file_summary = ""
    if summary_file:
        if not os.path.exists(summary_file):
            raise FileNotFoundError(f"Summary file not found: {summary_file}")
        with open(summary_file, "r", encoding="utf-8") as f:
            file_summary = f.read().strip()

    resolved_cover = find_cover_image(course_dir, cover_path)
    summary = summary_text or file_summary or plan.get("course_summary") or outline.get("course_summary") or ""
    if not summary:
        ch_titles = ", ".join(ch["title"] for ch in outline.get("chapters", []))
        summary = (
            f"Kursus **{plan['course_title']}** disusun khusus untuk tingkat **{plan['target_level']}**. "
            f"Pembahasan mencakup: {ch_titles}, dilengkapi materi terstruktur, ilustrasi/storyboard visual, serta contoh dan latihan soal."
        )

    lines: list[str] = [
        f"# {plan['course_title']}",
        "",
        f"- **Topik:** {plan['topic']}",
        f"- **Jenjang Target:** {plan['target_level']}",
    ]

    counts: dict[str, int] = {}
    for u in units:
        if u.get("status") != "skipped":
            counts[u["type"]] = counts.get(u["type"], 0) + 1
    if counts:
        lines.append("- **Komposisi Modul:** " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    lines.append("")

    cov_src = cover_source or plan.get("cover_source_url")
    if resolved_cover:
        lines.extend([
            f"![Cover {plan['course_title']}]({resolved_cover})",
            "",
        ])
        if cov_src:
            lines.append(f"*Gambar: Ilustrasi cover kursus {plan['course_title']}. (Sumber: {cov_src})*")
        else:
            lines.append(f"*Gambar: Ilustrasi cover kursus {plan['course_title']}. (Ilustrasi dibuat dengan AI)*")
        lines.append("")

    lines.extend([
        "## Ringkasan Course",
        "",
        summary,
        "",
        "## Tujuan Pembelajaran",
        "",
    ])
    for idx, obj in enumerate(outline.get("learning_objectives", []), 1):
        lines.append(f"{idx}. {obj}")
    lines.append("")

    sb = plan.get("scope_boundaries") or outline.get("scope_boundaries") or {}
    if sb:
        lines.extend(["## Batas Cakupan", ""])
        if sb.get("included"):
            lines.append("**Termasuk:**")
            for item in sb["included"]:
                lines.append(f"- {item}")
            lines.append("")
        if sb.get("excluded"):
            lines.append("**Di luar cakupan:**")
            for item in sb["excluded"]:
                lines.append(f"- {item}")
            lines.append("")

    lines.extend(["---", "", "## Daftar Isi", ""])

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

    if cov_src:
        lines.extend([
            "---",
            "",
            "## Referensi",
            "",
            f"- Sumber gambar cover: {cov_src}",
            "",
        ])

    out_path = os.path.join(course_dir, "README.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")

    print(f"Generated course index -> {out_path}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build <course_dir>/README.md with cover, summary, and ordered TOC.")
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
