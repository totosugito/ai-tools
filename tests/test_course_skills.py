import base64
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLS_ROOT = os.path.join(REPO_ROOT, "skills")


def load_module(name: str, rel_path: str):
    abs_path = os.path.join(SKILLS_ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(name, abs_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_png(width: int, height: int) -> bytes:
    """Create a minimal valid RGBA PNG with the specified dimensions using stdlib only."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    raw_row = b"\x00" + (b"\xff\x00\x00\xff" * width)
    idat = zlib.compress(raw_row * height, level=1)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", idat)
        + chunk(b"IEND", b"")
    )


def write_text(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def write_bytes(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def write_json(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class CourseSkillsTestSuite(unittest.TestCase):
    def test_01_sync_shared_refs_check(self) -> None:
        script = os.path.join(SKILLS_ROOT, "sync_shared_refs.py")
        res = subprocess.run([sys.executable, script, "--check"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
        self.assertIn("Sync check OK", res.stdout)

    def test_02_manage_manifest_lifecycle(self) -> None:
        mm = load_module("manage_manifest", "course-01-collect/scripts/manage_manifest.py")
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = os.path.join(tmp, "course_a")
            src_ext = os.path.join(tmp, "catatan_guru.md")
            write_text(src_ext, "# Catatan Guru IPA\n\nRingkasan materi lokal.")
            web_art = os.path.join(course_dir, "sources", "web", "articles", "article_01.md")
            write_text(web_art, "# Artikel Web\n\nKonten web.")

            rc = mm.cmd_add_local(course_dir, [src_ext], tag="dasar", summary="Catatan guru")
            self.assertEqual(rc, 0)

            manifest = mm.load_manifest(course_dir)
            manifest["sources"].append(
                {
                    "id": "web_01",
                    "type": "web",
                    "title": "Artikel Web",
                    "url": "https://example.com/ipa",
                    "file_path": "sources/web/articles/article_01.md",
                    "tag": "web",
                    "summary": "Ringkasan web.",
                    "scope_check": "pending",
                    "status": "pending_review",
                }
            )
            mm.save_manifest(course_dir, manifest)

            rc = mm.cmd_curate(course_dir, approve_ids=[], reject_ids=["web_01"])
            self.assertEqual(rc, 0)
            updated = mm.load_manifest(course_dir)
            self.assertIn("https://example.com/ipa", updated["rejected_urls"])
            self.assertTrue(os.path.exists(os.path.join(course_dir, "sources_review.md")))

            warnings = mm.validate_manifest(course_dir)
            self.assertEqual(warnings, [])

            # Missing local file for approved source should fail validate_manifest
            os.remove(os.path.join(course_dir, "sources", "local", "catatan_guru.md"))
            with self.assertRaises(FileNotFoundError):
                mm.validate_manifest(course_dir)

    def test_03_collect_helpers(self) -> None:
        injected = []
        for mod_name in ("requests", "bs4"):
            if mod_name not in sys.modules:
                stub = types.ModuleType(mod_name)
                if mod_name == "bs4":
                    stub.BeautifulSoup = object  # type: ignore[attr-defined]
                if mod_name == "requests":
                    stub.RequestException = Exception  # type: ignore[attr-defined]
                sys.modules[mod_name] = stub
                injected.append(mod_name)
        try:
            search_mod = load_module("search_mod", "course-01-collect/scripts/search.py")
            extract_mod = load_module("extract_mod", "course-01-collect/scripts/extract.py")
        finally:
            for mod_name in injected:
                sys.modules.pop(mod_name, None)

        dest = "https://id.wikipedia.org/wiki/Sel"
        b64 = base64.urlsafe_b64encode(dest.encode("utf-8")).decode("ascii").rstrip("=")
        bing_url = f"https://www.bing.com/ck/a?!&&p=123&u=a1{b64}&ntb=1"
        self.assertEqual(search_mod.decode_bing_url(bing_url), dest)

        self.assertTrue(search_mod.is_non_text_url("https://example.com/file.pdf"))
        self.assertTrue(search_mod.is_non_text_url("https://www.youtube.com/watch?v=123"))
        self.assertFalse(search_mod.is_non_text_url("https://example.com/artikel-biologi"))

        parser = extract_mod.SimpleHTMLToMarkdown()
        parser.feed(
            "<h1>Judul</h1><p>Isi <strong>penting</strong>.</p>"
            "<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>"
        )
        parser.close()
        md = parser.get_markdown()
        self.assertIn("# Judul", md)
        self.assertIn("**penting**", md)
        self.assertIn("| A | B |", md)

        long_article = "\n".join([f"Paragraf {i}" for i in range(15)]) + "\n\n## Referensi\n\n- Sumber 1\n"
        trimmed = extract_mod.trim_encyclopedia_footer(long_article)
        self.assertNotIn("## Referensi", trimmed)

        self.assertIsNotNone(
            extract_mod.is_antibot_or_gate_page(
                "https://example.com/", "Just a moment...", "Please verify you are human"
            )
        )
        self.assertIsNone(
            extract_mod.is_antibot_or_gate_page(
                "https://example.com/robotika", "Robotika SMP", "Materi robotika dasar."
            )
        )

    def test_04_validate_outline(self) -> None:
        vo = load_module("validate_outline", "course-02-outline/scripts/validate_outline.py")
        with tempfile.TemporaryDirectory() as tmp:
            write_text(os.path.join(tmp, "sources", "local", "s1.md"), "Sumber 1")
            write_text(os.path.join(tmp, "sources", "web", "articles", "a1.md"), "Artikel 1")
            write_json(
                os.path.join(tmp, "sources_manifest.json"),
                {
                    "sources": [
                        {
                            "id": "local_01",
                            "type": "local",
                            "title": "Sumber 1",
                            "file_path": "sources/local/s1.md",
                            "status": "approved",
                        },
                        {
                            "id": "web_01",
                            "type": "web",
                            "title": "Artikel 1",
                            "url": "https://example.com/bad",
                            "file_path": "sources/web/articles/a1.md",
                            "status": "rejected",
                        },
                    ],
                    "rejected_urls": ["https://example.com/bad"],
                },
            )
            outline = {
                "course_title": "Biologi Dasar",
                "topic": "Sel",
                "target_level": "SMP Kelas 7",
                "scope_boundaries": {"included": ["Sel"], "excluded": ["Biokimia lanjut"]},
                "learning_objectives": ["Memahami struktur sel"],
                "chapters": [
                    {
                        "chapter_id": "ch_01",
                        "order": 1,
                        "title": "Pengenalan Sel",
                        "slug": "01_pengenalan_sel",
                        "summary": "Dasar sel",
                        "sub_chapters": [
                            {
                                "sub_chapter_id": "ch_01_sub_01",
                                "order": 1,
                                "title": "Bagian Sel",
                                "slug": "01_bagian_sel",
                                "learning_objective": "Menjelaskan bagian sel",
                                "key_points": ["Membran sel", "Inti sel"],
                                "source_refs": ["sources/local/s1.md"],
                                "source_citations": [
                                    {
                                        "id": "local_01",
                                        "title": "Sumber 1",
                                        "file_path": "sources/local/s1.md",
                                    }
                                ],
                                "coverage_status": "sufficient",
                            }
                        ],
                    }
                ],
            }
            write_json(os.path.join(tmp, "outline.json"), outline)
            self.assertEqual(vo.validate_outline(tmp), [])

            # Rejected source should fail
            outline["chapters"][0]["sub_chapters"][0]["source_refs"] = ["sources/web/articles/a1.md"]
            write_json(os.path.join(tmp, "outline.json"), outline)
            with self.assertRaises(ValueError):
                vo.validate_outline(tmp)

            # Empty source_refs with sufficient status should fail
            outline["chapters"][0]["sub_chapters"][0]["source_refs"] = []
            write_json(os.path.join(tmp, "outline.json"), outline)
            with self.assertRaises(ValueError):
                vo.validate_outline(tmp)

    def test_05_validate_plan_strict_db(self) -> None:
        vp = load_module("validate_plan", "course-03-split/scripts/validate_plan.py")
        with tempfile.TemporaryDirectory() as tmp:
            write_text(os.path.join(tmp, "sources", "local", "s1.md"), "Sumber 1")
            plan = {
                "course_title": "Aljabar SMP",
                "topic": "Aljabar",
                "target_level": "SMP Kelas 7",
                "scope_boundaries": {"included": ["PLSV"], "excluded": ["Kalkulus"]},
                "units": [
                    {
                        "unit_id": "u_01_01_01",
                        "scope_level": "sub_chapter",
                        "chapter_id": "ch_01",
                        "sub_chapter_id": "ch_01_sub_01",
                        "order": 1,
                        "type": "TIPE_SOAL",
                        "title": "Latihan PLSV",
                        "brief": "Latihan soal",
                        "questions_dir": "content/soal/01_01",
                        "params": {
                            "display_count": 5,
                            "exercise_count": 5,
                            "question_types": ["multiple_choice", "multiple_select", "statement_reasoning"],
                            "visual_question_min": 1,
                        },
                        "source_files": ["sources/local/s1.md"],
                        "source_citations": [
                            {"id": "local_01", "title": "Sumber 1", "file_path": "sources/local/s1.md"}
                        ],
                        "output_path": "content/01_01_SOAL_plsv.md",
                        "status": "planned",
                    }
                ],
            }
            write_json(os.path.join(tmp, "course_plan.json"), plan)
            self.assertEqual(vp.validate_plan(tmp, strict_db=True), [])

            for bad_qt in ("menjodohkan", "essay"):
                plan["units"][0]["params"]["question_types"] = [bad_qt]
                write_json(os.path.join(tmp, "course_plan.json"), plan)
                with self.assertRaises(ValueError):
                    vp.validate_plan(tmp, strict_db=True)

            plan["units"][0]["params"]["question_types"] = ["multiple_choice"]
            plan["units"][0]["params"]["exercise_count"] = 3
            write_json(os.path.join(tmp, "course_plan.json"), plan)
            with self.assertRaises(ValueError):
                vp.validate_plan(tmp, strict_db=True)

    def test_06_unit_helper(self) -> None:
        uh = load_module("unit_helper", "_shared/unit_helper.py")
        with tempfile.TemporaryDirectory() as tmp:
            write_json(
                os.path.join(tmp, "course_plan.json"),
                {
                    "course_title": "Demo",
                    "topic": "Demo",
                    "target_level": "SMP",
                    "grade_profile": "SMP",
                    "illustration_pct": 50,
                    "scope_boundaries": {"included": ["A"], "excluded": ["B"]},
                    "units": [
                        {
                            "unit_id": "u_01_01_01",
                            "chapter_id": "ch_01",
                            "sub_chapter_id": "ch_01_sub_01",
                            "order": 1,
                            "type": "TIPE_TEXT",
                            "title": "Materi A",
                            "brief": "Ringkas",
                            "source_files": ["s1.md"],
                            "output_path": "content/01_01_TEXT_a.md",
                            "status": "planned",
                        }
                    ],
                },
            )
            write_text(
                os.path.join(tmp, "course_plan.md"),
                "| Unit ID | Sub-Bab | Tipe | Judul | Output Path | Status |\n"
                "| :--- | :--- | :--- | :--- | :--- | :--- |\n"
                "| `u_01_01_01` | 1.1 | `TIPE_TEXT` | Materi A | `content/01_01_TEXT_a.md` | `planned` |\n",
            )
            self.assertEqual(uh.cmd_list(tmp, "TIPE_TEXT", "planned"), 0)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(uh.cmd_get(tmp, "u_01_01_01"), 0)
            self.assertEqual(json.loads(buf.getvalue()).get("grade_profile"), "SMP")
            self.assertEqual(json.loads(buf.getvalue()).get("illustration_pct"), 50)
            # Invalid provenance sum should fail
            self.assertEqual(uh.cmd_mark(tmp, "u_01_01_01", "done", local_pct=50, web_pct=20, ai_pct=20), 1)
            self.assertEqual(uh.cmd_mark(tmp, "u_01_01_01", "done", local_pct=60, web_pct=20, ai_pct=20), 0)

            plan = uh.load_json(os.path.join(tmp, "course_plan.json"))
            self.assertEqual(plan["units"][0]["status"], "done")
            self.assertEqual(
                plan["units"][0]["provenance"],
                {"local_pct": 60, "web_ref_pct": 20, "ai_pct": 20},
            )
            with open(os.path.join(tmp, "course_plan.md"), encoding="utf-8") as f:
                md = f.read()
            self.assertIn("| `done` |", md)

    def _build_valid_mini_course(self, tmp: str) -> tuple[str, dict]:
        write_text(os.path.join(tmp, "sources", "local", "s1.md"), "Sumber 1 materi lengkap.")
        write_bytes(os.path.join(tmp, "content", "images", "diagram_sel.png"), make_png(480, 320))
        write_bytes(os.path.join(tmp, "content", "images", "opsi_a.png"), make_png(420, 200))
        write_bytes(os.path.join(tmp, "content", "images", "contoh_gb.png"), make_png(440, 240))
        write_bytes(os.path.join(tmp, "content", "images", "cover_mini.png"), make_png(640, 360))
        write_json(os.path.join(tmp, "content", "charts", "theme.json"), {"name": "biologi-smp"})

        outline = {
            "course_title": "Mini Course IPA",
            "topic": "Sel dan Gerak",
            "target_level": "SMP Kelas 7",
            "course_summary": "Ringkasan dari outline.",
            "scope_boundaries": {"included": ["Sel", "GLB"], "excluded": ["Biokimia"]},
            "learning_objectives": ["Memahami bagian sel", "Menghitung kecepatan rata-rata"],
            "chapters": [
                {
                    "chapter_id": "ch_01",
                    "order": 1,
                    "title": "Konsep Dasar",
                    "slug": "01_konsep",
                    "summary": "Pengantar bab 1",
                    "sub_chapters": [
                        {
                            "sub_chapter_id": "ch_01_sub_01",
                            "order": 1,
                            "title": "Struktur Sel & Gerak",
                            "slug": "01_sel_gerak",
                            "learning_objective": "Mengidentifikasi organel dan gerak lurus",
                            "key_points": ["Nukleus", "Kecepatan"],
                            "source_refs": ["sources/local/s1.md"],
                            "coverage_status": "sufficient",
                        }
                    ],
                }
            ],
        }
        write_json(os.path.join(tmp, "outline.json"), outline)

        plan = {
            "course_title": "Mini Course IPA",
            "topic": "Sel dan Gerak",
            "target_level": "SMP Kelas 7",
            "scope_boundaries": {"included": ["Sel", "GLB"], "excluded": ["Biokimia"]},
            "units": [
                {
                    "unit_id": "u_01_01_01",
                    "scope_level": "sub_chapter",
                    "chapter_id": "ch_01",
                    "sub_chapter_id": "ch_01_sub_01",
                    "order": 1,
                    "type": "TIPE_TEXT",
                    "title": "Materi Sel",
                    "brief": "Penjelasan sel",
                    "params": {"include_table": True, "include_summary": True, "min_visuals": 1},
                    "source_files": ["sources/local/s1.md"],
                    "source_citations": [
                        {
                            "id": "local_01",
                            "title": "Buku IPA",
                            "url": "https://example.org/buku-ipa",
                            "file_path": "sources/local/s1.md",
                        }
                    ],
                    "output_path": "content/01_01_TEXT_sel.md",
                    "provenance": {"local_pct": 60, "web_ref_pct": 20, "ai_pct": 20},
                    "status": "done",
                },
                {
                    "unit_id": "u_01_01_02",
                    "scope_level": "sub_chapter",
                    "chapter_id": "ch_01",
                    "sub_chapter_id": "ch_01_sub_01",
                    "order": 2,
                    "type": "TIPE_VIDEO",
                    "title": "Video Sel",
                    "brief": "Storyboard sel",
                    "params": {"target_duration_sec": 60, "visual_style": "2d-callout-tour"},
                    "source_files": ["sources/local/s1.md"],
                    "source_citations": [
                        {
                            "id": "local_01",
                            "title": "Buku IPA",
                            "url": "https://example.org/buku-ipa",
                            "file_path": "sources/local/s1.md",
                        }
                    ],
                    "output_path": "content/01_01_VIDEO_sel.md",
                    "provenance": {"local_pct": 40, "web_ref_pct": 40, "ai_pct": 20},
                    "status": "done",
                },
                {
                    "unit_id": "u_01_01_03",
                    "scope_level": "sub_chapter",
                    "chapter_id": "ch_01",
                    "sub_chapter_id": "ch_01_sub_01",
                    "order": 3,
                    "type": "TIPE_SOAL",
                    "title": "Latihan Sel & Gerak",
                    "brief": "Bank soal DB",
                    "questions_dir": "content/soal/01_01",
                    "params": {
                        "display_count": 5,
                        "exercise_count": 5,
                        "example_count": 1,
                        "question_types": ["multiple_choice", "multiple_select", "statement_reasoning"],
                        "visual_question_min": 1,
                    },
                    "source_files": ["sources/local/s1.md"],
                    "source_citations": [
                        {
                            "id": "local_01",
                            "title": "Buku IPA",
                            "url": "https://example.org/buku-ipa",
                            "file_path": "sources/local/s1.md",
                        }
                    ],
                    "output_path": "content/01_01_SOAL_sel.md",
                    "provenance": {"local_pct": 50, "web_ref_pct": 30, "ai_pct": 20},
                    "status": "done",
                },
                {
                    "unit_id": "u_99_00_01",
                    "scope_level": "course",
                    "chapter_id": "ch_00",
                    "sub_chapter_id": "course_eval",
                    "order": 1,
                    "type": "TIPE_TEXT",
                    "title": "Ringkasan Akhir",
                    "brief": "Penutup",
                    "params": {"include_table": False, "include_summary": False, "include_references": False},
                    "source_files": ["sources/local/s1.md"],
                    "source_citations": [],
                    "output_path": "content/99_00_TEXT_penutup.md",
                    "status": "planned",
                },
            ],
        }
        write_json(os.path.join(tmp, "course_plan.json"), plan)

        write_text(
            os.path.join(tmp, "content", "01_01_TEXT_sel.md"),
            "# Materi Sel\n\n"
            "> **Info:** Sel adalah unit struktural terkecil makhluk hidup.\n\n"
            "![Diagram struktur sel tumbuhan](images/diagram_sel.png)\n\n"
            "*Gambar: Bagian utama sel tumbuhan meliputi dinding sel dan nukleus. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*\n\n"
            "| Organel | Fungsi |\n"
            "|:---|---:|\n"
            "| Nukleus | Mengatur aktivitas sel |\n\n"
            "## Rangkuman\n\n"
            "- Nukleus mengatur aktivitas genetik sel.\n\n"
            "## Referensi\n\n"
            "- [Buku IPA](https://example.org/buku-ipa)\n",
        )

        write_text(
            os.path.join(tmp, "content", "01_01_VIDEO_sel.md"),
            "# Video Sel\n\n"
            "Status Produksi: Desain & Naskah.\n\n"
            "| Beat | Waktu | Visual & Animasi di Layar | Narasi (Voiceover) | Teks Layar / Subtitle |\n"
            "| :--- | :--- | :--- | :--- | :--- |\n"
            "| 1 | 00:00-00:15 | Zoom sel | Pernah melihat sel di mikroskop? | Pengantar Sel |\n"
            "| 2 | 00:15-00:45 | Sorot nukleus | Nukleus menjadi pusat kendali. | Inti Sel |\n\n"
            "## Referensi\n\n"
            "- [Buku IPA](https://example.org/buku-ipa)\n",
        )

        write_text(
            os.path.join(tmp, "content", "soal", "01_01", "examples.md"),
            "### Contoh Soal 1\n\n"
            "![Ilustrasi contoh gerak](../../images/contoh_gb.png)\n\n"
            "*Gambar: Ilustrasi lintasan gerak benda. (Sumber: [Wikimedia](https://commons.wikimedia.org/wiki/Example))*\n\n"
            "Sebuah benda menempuh $20\\text{ m}$ dalam $4\\text{ s}$.\n\n"
            "**Pembahasan:** Kecepatannya adalah $5\\text{ m/s}$.\n",
        )

        q1 = (
            "---\n"
            "type: multiple_choice\n"
            "difficulty: easy\n"
            "tags:\n"
            "  - Konsep Dasar\n"
            "  - Sel\n"
            "maxScore: 1\n"
            "scoringStrategy: all_or_nothing\n"
            "requiredTier: free\n"
            "isActive: true\n"
            "variableFormulas: null\n"
            "---\n\n"
            "## Soal\n\n"
            "![Diagram struktur sel tumbuhan](../../../images/diagram_sel.png)\n\n"
            "*Gambar: Bagian utama sel tumbuhan untuk identifikasi organel. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*\n\n"
            "Organel yang berfungsi sebagai pusat pengendali seluruh aktivitas sel adalah ....\n\n"
            "## Opsi\n\n"
            "- [x] Nukleus\n"
            "- [ ] Vakuola\n"
            "- [ ] Ribosom\n"
            "- [ ] Dinding sel\n\n"
            "## Pembahasan: Cara Konseptual\n\n"
            "Nukleus menyimpan materi genetik DNA sehingga menjadi pusat kendali sel.\n\n"
            "Jadi, organel pengendali sel tersebut adalah **Nukleus**.\n"
        )

        q2 = (
            "---\n"
            "type: multiple_select\n"
            "difficulty: medium\n"
            "tags: [Konsep Dasar, Organel]\n"
            "maxScore: 2\n"
            "scoringStrategy: partial\n"
            "requiredTier: free\n"
            "isActive: true\n"
            "variableFormulas: null\n"
            "---\n\n"
            "## Soal\n\n"
            "Manakah struktur berikut yang dimiliki oleh sel tumbuhan?\n\n"
            "## Opsi\n\n"
            "- [x] Dinding sel\n"
            "- [x] Kloroplas\n"
            "- [ ] Sentriol berpasangan\n"
            "- [ ] Flagela sperma hewan\n\n"
            "## Pembahasan: Cara Konseptual\n\n"
            "Sel tumbuhan memiliki dinding sel selulosa dan kloroplas untuk fotosintesis.\n\n"
            "Jadi, struktur yang dimiliki sel tumbuhan adalah **Dinding sel dan Kloroplas**.\n"
        )

        q3 = (
            "---\n"
            "type: statement_reasoning\n"
            "difficulty: medium\n"
            "tags:\n"
            "  - Konsep Dasar\n"
            "maxScore: 1\n"
            "scoringStrategy: all_or_nothing\n"
            "requiredTier: free\n"
            "isActive: true\n"
            "variableFormulas: null\n"
            "---\n\n"
            "## Soal\n\n"
            "Kloroplas berperan penting dalam proses pembuatan makanan pada tumbuhan hijau.\n\n"
            "## Alasan\n\n"
            "SEBAB kloroplas mengandung pigmen klorofil yang menyerap energi cahaya untuk fotosintesis.\n\n"
            "## Opsi\n\n"
            "- [x] Benar\n"
            "- [ ] Salah\n\n"
            "## Pembahasan: Cara Konseptual\n\n"
            "Pernyataan dan alasan sama-sama benar serta menunjukkan hubungan sebab akibat langsung.\n\n"
            "Jadi, hubungan pernyataan dan alasan tersebut adalah **Benar**.\n"
        )

        # Multi-line variableFormulas + triple-brace subscript + image inside option
        q4 = (
            "---\n"
            "type: multiple_choice\n"
            "difficulty: hard\n"
            "tags:\n"
            "  - Konsep Dasar\n"
            "  - Gerak Lurus\n"
            "maxScore: 1\n"
            "scoringStrategy: all_or_nothing\n"
            "requiredTier: free\n"
            "isActive: true\n"
            "variableFormulas:\n"
            "  variables:\n"
            "    - s: 20\n"
            "      t: 4\n"
            "      opt1: 4\n"
            "      opt2: 6\n"
            "      opt3: 8\n"
            "    - s: 30\n"
            "      t: 5\n"
            "      opt1: 5\n"
            "      opt2: 7\n"
            "      opt3: 9\n"
            "    - s: 40\n"
            "      t: 8\n"
            "      opt1: 4\n"
            "      opt2: 6\n"
            "      opt3: 7\n"
            "    - s: 50\n"
            "      t: 10\n"
            "      opt1: 4\n"
            "      opt2: 6\n"
            "      opt3: 8\n"
            "    - s: 60\n"
            "      t: 12\n"
            "      opt1: 4\n"
            "      opt2: 6\n"
            "      opt3: 7\n"
            "  solutions:\n"
            "    v: s / t\n"
            "---\n\n"
            "## Soal\n\n"
            "Benda menempuh jarak $s_{{{t}}} = {{s}}\\text{ m}$ dalam waktu ${{t}}\\text{ s}$. Berapakah kecepatannya?\n\n"
            "## Opsi\n\n"
            "- [x] ${{v}}\\text{ m/s}$\n"
            "- [ ] ${{opt1}}\\text{ m/s}$\n"
            "- [ ] ${{opt2}}\\text{ m/s}$\n"
            "- [ ] ${{opt3}}\\text{ m/s}$\n\n"
            "## Pembahasan: Cara Konseptual\n\n"
            "> **Tip:** Gunakan rumus dasar kecepatan rata-rata $v = \\frac{s}{t}$.\n\n"
            "**Diketahui:**\n"
            "- $s = {{s}}\\text{ m}$\n"
            "- $t = {{t}}\\text{ s}$\n\n"
            "**Ditanya:** $v$\n\n"
            "**Langkah Penyelesaian:**\n"
            "$$\n"
            "\\begin{aligned}\n"
            "v &= \\frac{s}{t} \\\\\n"
            "&= \\frac{{{s}}}{{{t}}} \\\\\n"
            "&= {{v}}\\text{ m/s}\n"
            "\\end{aligned}\n"
            "$$\n\n"
            "Jadi, kecepatan benda tersebut adalah **${{v}}\\text{ m/s}$**.\n"
        )

        # Inline variableFormulas
        q5 = (
            "---\n"
            "type: multiple_choice\n"
            "difficulty: medium\n"
            "tags:\n"
            "  - Konsep Dasar\n"
            "  - Energi\n"
            "maxScore: 1\n"
            "scoringStrategy: all_or_nothing\n"
            "requiredTier: free\n"
            "isActive: true\n"
            "variableFormulas:\n"
            "  variables:\n"
            "    - {m: 2, a: 3, opt1: 5, opt2: 7, opt3: 8}\n"
            "    - {m: 3, a: 4, opt1: 10, opt2: 14, opt3: 16}\n"
            "    - {m: 4, a: 5, opt1: 18, opt2: 22, opt3: 24}\n"
            "    - {m: 5, a: 2, opt1: 8, opt2: 12, opt3: 14}\n"
            "    - {m: 6, a: 3, opt1: 15, opt2: 20, opt3: 21}\n"
            "  solutions:\n"
            "    f: m * a\n"
            "---\n\n"
            "## Soal\n\n"
            "Sebuah benda bermassa ${{m}}\\text{ kg}$ mengalami percepatan ${{a}}\\text{ m/s}^2$. Tentukan besar gaya totalnya.\n\n"
            "## Opsi\n\n"
            "- [x] ${{f}}\\text{ N}$\n"
            "- [ ] ${{opt1}}\\text{ N}$\n"
            "- [ ] ${{opt2}}\\text{ N}$\n"
            "- [ ] ${{opt3}}\\text{ N}$\n\n"
            "## Pembahasan: Cara Konseptual\n\n"
            "Berdasarkan Hukum II Newton, $F = m \\times a = {{m}} \\times {{a}} = {{f}}\\text{ N}$.\n\n"
            "Jadi, besar gaya totalnya adalah **${{f}}\\text{ N}$**.\n"
        )

        pool_dir = os.path.join(tmp, "content", "soal", "01_01", "pool")
        for idx, qtxt in enumerate((q1, q2, q3, q4, q5), 1):
            write_text(os.path.join(pool_dir, f"q{idx:02d}.md"), qtxt)

        return tmp, plan

    def test_07_compile_soal_md(self) -> None:
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, _ = self._build_valid_mini_course(tmp)
            q4_path = os.path.join(course_dir, "content", "soal", "01_01", "pool", "q04.md")
            with open(q4_path, encoding="utf-8") as f:
                q4_txt = f.read()
            write_text(
                q4_path,
                q4_txt.replace(
                    "- [ ] ${{opt3}}\\text{ m/s}",
                    "- [ ] ${{opt3}}\\text{ m/s} ![Grafik opsi pilihan](../../../images/opsi_a.png)",
                ),
            )
            out_abs = cs.compile_unit(course_dir, "u_01_01_03")
            with open(out_abs, encoding="utf-8") as f:
                compiled = f.read()

            # Sequential layout check: Soal 1 -> Kunci Jawaban -> Cara Konseptual -> Soal 2
            pos_s1 = compiled.index("### Soal 1")
            pos_k1 = compiled.index("#### Kunci Jawaban")
            pos_p1 = compiled.index("#### Pembahasan: Cara Konseptual")
            pos_s2 = compiled.index("### Soal 2")
            self.assertTrue(pos_s1 < pos_k1 < pos_p1 < pos_s2)

            # Multi-line variableFormulas evaluated: s=20, t=4 -> v=5, s_{4}
            self.assertIn("$s_{4} = 20\\text{ m}$", compiled)
            self.assertIn("$5\\text{ m/s}$", compiled)
            # Inline variableFormulas evaluated: m=2, a=3 -> f=6
            self.assertIn("$6\\text{ N}$", compiled)
            # Image path in Opsi rewritten from ../../../images/opsi_a.png -> images/opsi_a.png
            self.assertIn("![Grafik opsi pilihan](images/opsi_a.png)", compiled)
            self.assertNotIn("../../../images/opsi_a.png", compiled)
            # External image attribution from examples.md included in ## Referensi
            self.assertIn("[Wikimedia](https://commons.wikimedia.org/wiki/Example)", compiled)

            # Legacy split_solutions=True mode still works when explicitly requested
            out_legacy = cs.compile_unit(course_dir, "u_01_01_03", split_solutions=True)
            with open(out_legacy, encoding="utf-8") as f:
                legacy_txt = f.read()
            self.assertIn("## Bagian C: Kunci Jawaban dan Pembahasan", legacy_txt)
            self.assertIn("### Pembahasan Soal 1", legacy_txt)

    def test_08_validate_content_positive_and_negative(self) -> None:
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")

        # 1. Positive full mini-course check (with unit 4 temporarily done or non-strict)
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")
            errors, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errors, [], msg=f"Unexpected errors: {errors}")

        # 2. Negative checks
        def run_with_mutation(mutator):
            with tempfile.TemporaryDirectory() as tmp:
                course_dir, plan = self._build_valid_mini_course(tmp)
                plan["units"][3]["status"] = "skipped"
                write_json(os.path.join(course_dir, "course_plan.json"), plan)
                mutator(course_dir)
                cs.compile_unit(course_dir, "u_01_01_03")
                errs, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
                return errs

        def read_txt(p: str) -> str:
            with open(p, encoding="utf-8") as f:
                return f.read()

        # Raw HTML
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "01_01_TEXT_sel.md"),
                read_txt(os.path.join(d, "content", "01_01_TEXT_sel.md")) + "\n<div>bad</div>\n",
            )
        )
        self.assertTrue(any("raw HTML" in e for e in errs), errs)

        # Mechanical slang
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "01_01_TEXT_sel.md"),
                read_txt(os.path.join(d, "content", "01_01_TEXT_sel.md"))
                + "\nAngka 3 dicoret langsung.\n",
            )
        )
        self.assertTrue(any("slang" in e for e in errs), errs)

        # Cliché greeting
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "01_01_TEXT_sel.md"),
                read_txt(os.path.join(d, "content", "01_01_TEXT_sel.md"))
                + "\nHalo adik-adik semua!\n",
            )
        )
        self.assertTrue(any("greeting" in e for e in errs), errs)

        # Horizontal '=' and \quad \text{...}
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "01_01_TEXT_sel.md"),
                read_txt(os.path.join(d, "content", "01_01_TEXT_sel.md"))
                + "\n$$\nx = 1 + 2 = 3 \\quad \\text{(hasil)}\n$$\n",
            )
        )
        self.assertTrue(any("horizontal '='" in e for e in errs), errs)
        self.assertTrue(any("\\quad \\text" in e for e in errs), errs)

        # Image width < 400px (verified via stdlib PNG reader)
        errs = run_with_mutation(
            lambda d: write_bytes(os.path.join(d, "content", "images", "diagram_sel.png"), make_png(250, 200))
        )
        self.assertTrue(any("below 400px" in e for e in errs), errs)

        # Missing blank line after image
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "01_01_TEXT_sel.md"),
                read_txt(os.path.join(d, "content", "01_01_TEXT_sel.md"))
                .replace("diagram_sel.png)\n\n*Gambar:", "diagram_sel.png)\n*Gambar:"),
            )
        )
        self.assertTrue(any("missing blank line" in e for e in errs), errs)

        # Stimulus image repeated in ## Pembahasan
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "soal", "01_01", "pool", "q01.md"),
                read_txt(os.path.join(d, "content", "soal", "01_01", "pool", "q01.md"))
                + "\n![Ulang](../../../images/diagram_sel.png)\n\n*Gambar: Ulang gambar stimulus di pembahasan.*\n",
            )
        )
        self.assertTrue(any("repeated in Pembahasan" in e for e in errs), errs)

        # variableFormulas ternary + undefined placeholder + unwrapped _{{t}} + {{s}} in > **Tip:**
        def mutate_vf(d: str) -> None:
            p = os.path.join(d, "content", "soal", "01_01", "pool", "q04.md")
            txt = read_txt(p)
            txt = txt.replace("v: s / t", "v: s > 0 ? s / t : 0")
            txt = txt.replace("$s_{{{t}}}", "$s_{{t}} + {{missing_var}}")
            txt = txt.replace("rumus dasar kecepatan rata-rata $v = \\frac{s}{t}$.", "rumus $v = {{s}} / {{t}}$.")
            write_text(p, txt)

        errs = run_with_mutation(mutate_vf)
        self.assertTrue(any("ternary" in e for e in errs), errs)
        self.assertTrue(any("missing_var" in e for e in errs), errs)
        self.assertTrue(any("unwrapped sub/superscript" in e for e in errs), errs)
        self.assertTrue(any("> **Tip:**" in e for e in errs), errs)

        # Invalid statement_reasoning options
        errs = run_with_mutation(
            lambda d: write_text(
                os.path.join(d, "content", "soal", "01_01", "pool", "q03.md"),
                read_txt(os.path.join(d, "content", "soal", "01_01", "pool", "q03.md"))
                .replace("- [ ] Salah", "- [ ] Keliru"),
            )
        )
        self.assertTrue(any("statement_reasoning must have exactly 2 options" in e for e in errs), errs)

        # Missing examples.md when example_count > 0
        errs = run_with_mutation(
            lambda d: os.remove(os.path.join(d, "content", "soal", "01_01", "examples.md"))
        )
        self.assertTrue(any("missing content/soal/01_01/examples.md" in e for e in errs), errs)

        # Sequential compiled soal missing Pembahasan inside Soal 1 block fails strict_db
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            out_abs = cs.compile_unit(course_dir, "u_01_01_03")
            broken_compiled = read_txt(out_abs).replace("#### Pembahasan: Cara Konseptual", "#### Catatan", 1)
            write_text(out_abs, broken_compiled)
            errs, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertTrue(any("Soal 1 missing sequential '#### Pembahasan: Cara Konseptual'" in e for e in errs), errs)

    def test_09_build_index(self) -> None:
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, _ = self._build_valid_mini_course(tmp)
            write_bytes(os.path.join(course_dir, "content", "images", "peta_materi_mini.png"), make_png(640, 360))
            sum_file = os.path.join(tmp, "exec_summary.md")
            write_text(sum_file, "Ringkasan eksekutif dari file eksternal.")
            out_readme = bi.build_index(
                course_dir,
                cover_path="content/images/cover_mini.png",
                cover_source="https://commons.wikimedia.org/wiki/CoverExample",
                summary_file=sum_file,
            )
            with open(out_readme, encoding="utf-8") as f:
                readme = f.read()
            self.assertIn("Ringkasan eksekutif dari file eksternal.", readme)
            self.assertIn("![Cover Mini Course IPA](content/images/cover_mini.png)", readme)
            self.assertIn("## Peta Materi", readme)
            self.assertIn("![Peta Materi Mini Course IPA](content/images/peta_materi_mini.png)", readme)
            self.assertIn("## Cara Belajar", readme)
            self.assertIn("[COURSE_REPORT.md](COURSE_REPORT.md)", readme)
            self.assertIn("*(`planned`)*", readme)
            # Technical metadata/provenance should live in COURSE_REPORT.md, not clutter student README.md
            self.assertNotIn("## Ringkasan Sumber Materi & Aset Visual", readme)
            self.assertNotIn("TIPE_TEXT", readme)

            report_path = os.path.join(course_dir, "COURSE_REPORT.md")
            self.assertTrue(os.path.exists(report_path))
            with open(report_path, encoding="utf-8") as f:
                report = f.read()
            self.assertIn("## Batas Cakupan", report)
            self.assertIn("## Ringkasan Sumber Materi & Aset Visual", report)
            self.assertIn("## Status Unit", report)
            self.assertIn("## Referensi", report)
            self.assertIn("https://commons.wikimedia.org/wiki/CoverExample", report)

    def test_10_optimize_images_dry_run(self) -> None:
        script = os.path.join(SKILLS_ROOT, "course-05-finalize", "scripts", "optimize_images.py")
        with tempfile.TemporaryDirectory() as tmp:
            write_bytes(os.path.join(tmp, "content", "images", "sample.png"), make_png(450, 300))
            res = subprocess.run(
                [sys.executable, script, "--course-dir", tmp, "--dry-run"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
            self.assertIn("sample.png", res.stdout)

    def test_11_full_url_enforcement(self) -> None:
        mm = load_module("manage_manifest", "course-01-collect/scripts/manage_manifest.py")
        vo = load_module("validate_outline", "course-02-outline/scripts/validate_outline.py")
        vp = load_module("validate_plan", "course-03-split/scripts/validate_plan.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        # 1. manage_manifest rejects domain-only web URL
        with tempfile.TemporaryDirectory() as tmp:
            write_text(os.path.join(tmp, "sources", "web", "articles", "a1.md"), "# Artikel\n\nIsi.")
            mm.save_manifest(
                tmp,
                {
                    "sources": [
                        {
                            "id": "web_01",
                            "type": "web",
                            "title": "Wiki",
                            "url": "https://id.wikipedia.org/",
                            "file_path": "sources/web/articles/a1.md",
                            "status": "approved",
                        }
                    ],
                    "rejected_urls": [],
                },
            )
            with self.assertRaises(ValueError):
                mm.validate_manifest(tmp)

        # 2. validate_outline, validate_plan, validate_content, build_index reject domain-only URLs
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            # build_index rejects domain-only cover_source
            with self.assertRaises(ValueError):
                bi.build_index(course_dir, cover_source="https://commons.wikimedia.org")

            # validate_content rejects domain-only link inside module
            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            write_text(t_path, t_txt + "\n- [Portal](https://example.org/)\n")
            errs, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertTrue(any("domain-only" in e for e in errs), errs)

            # validate_plan rejects domain-only source_citation URL
            plan["units"][0]["source_citations"][0]["url"] = "https://example.org"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            with self.assertRaises(ValueError):
                vp.validate_plan(course_dir, strict_db=True)

            # validate_outline rejects domain-only source_citation URL
            with open(os.path.join(course_dir, "outline.json"), encoding="utf-8") as f:
                outline = json.load(f)
            outline["chapters"][0]["sub_chapters"][0]["source_citations"] = [
                {
                    "id": "web_01",
                    "title": "Wiki",
                    "url": "https://id.wikipedia.org",
                    "file_path": "sources/local/s1.md",
                }
            ]
            write_json(os.path.join(course_dir, "outline.json"), outline)
            with self.assertRaises(ValueError):
                vo.validate_outline(course_dir)

    def test_12_grade_level_detection(self) -> None:
        mm = load_module("manage_manifest", "course-01-collect/scripts/manage_manifest.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        with tempfile.TemporaryDirectory() as tmp:
            write_text(
                os.path.join(tmp, "sources", "web", "articles", "smp.md"),
                "# Modul IPA SMP Kelas 7\n\nMateri sel untuk siswa SMP kelas 7 mudah dipahami.",
            )
            write_text(
                os.path.join(tmp, "sources", "web", "articles", "wiki.md"),
                "# Klasifikasi\n\nMenurut penelitian filogenetik molekuler dan kuliah mahasiswa S1 di universitas.",
            )
            write_text(
                os.path.join(tmp, "sources", "web", "articles", "adv.md"),
                "# Kalkulus\n\nPembahasan integral, turunan, diferensial, dan matriks invers untuk universitas.",
            )
            mm.save_manifest(
                tmp,
                {
                    "sources": [
                        {
                            "id": "web_01",
                            "type": "web",
                            "title": "Modul SMP",
                            "url": "https://example.org/ipa-smp-7",
                            "file_path": "sources/web/articles/smp.md",
                            "status": "approved",
                        },
                        {
                            "id": "web_02",
                            "type": "web",
                            "title": "Wikipedia Umum",
                            "url": "https://id.wikipedia.org/wiki/Klasifikasi",
                            "file_path": "sources/web/articles/wiki.md",
                            "status": "pending_review",
                        },
                        {
                            "id": "web_03",
                            "type": "web",
                            "title": "Kalkulus Univ",
                            "url": "https://example.org/kalkulus-univ",
                            "file_path": "sources/web/articles/adv.md",
                            "status": "pending_review",
                        },
                    ],
                    "rejected_urls": [],
                },
            )
            self.assertEqual(mm.cmd_check_grade(tmp, target_level="SMP Kelas 7"), 0)
            m = mm.load_manifest(tmp)
            fits = {s["id"]: s["grade_fit"] for s in m["sources"]}
            self.assertEqual(fits["web_01"], "exact_match")
            self.assertEqual(fits["web_02"], "mixed_general")
            self.assertEqual(fits["web_03"], "too_advanced")

            with open(os.path.join(tmp, "sources_review.md"), encoding="utf-8") as f:
                rev = f.read()
            self.assertIn("Grade Fit", rev)

        # validate_content warns on higher-grade marker & scope_boundaries.excluded term
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")
            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            write_text(
                t_path,
                t_txt.replace("## Rangkuman", "Dalam biokimia lanjut dipakai $\\int f(x)\\,dx$.\n\n## Rangkuman"),
            )
            errs, warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertTrue(any("higher-grade marker" in w for w in warns), warns)
            self.assertTrue(any("scope_boundaries.excluded" in w for w in warns), warns)

    def test_13_provenance_summary_and_validation(self) -> None:
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            out_readme = bi.build_index(course_dir, cover_path="content/images/cover_mini.png")
            report_path = os.path.join(course_dir, "COURSE_REPORT.md")
            self.assertTrue(os.path.exists(out_readme))
            with open(report_path, encoding="utf-8") as f:
                report = f.read()
            self.assertIn("## Ringkasan Sumber Materi & Aset Visual", report)
            # Bab 1 average provenance: (60+40+50)/3 = 50% local, (20+40+30)/3 = 30% web, (20+20+20)/3 = 20% ai
            # Images in Bab 1: diagram_sel.png (AI) + contoh_gb.png (Ref: Wikimedia) = 50% Ref, 50% AI, total 2
            self.assertIn("| Bab 1: Konsep Dasar | 50% | 30% | 20% | 0% | 50% | 50% | 2 |", report)
            # Total Course includes cover_mini.png (AI) -> 1 Ref / 3 total = 33% Ref, 67% AI, total 3
            self.assertIn("| **Total Course** | **50%** | **30%** | **20%** | **0%** | **33%** | **67%** | **3** |", report)

            # Invalid provenance sum fails validate_content
            plan["units"][0]["provenance"] = {"local_pct": 80, "web_ref_pct": 10, "ai_pct": 5}
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            errs, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertTrue(any("provenance percentages must sum to 100" in e for e in errs), errs)

    def test_14_grade_profile_sd_visual_warnings(self) -> None:
        vp = load_module("validate_plan", "course-03-split/scripts/validate_plan.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["target_level"] = "SD Kelas 6"
            plan["grade_profile"] = "SD"
            plan["units"][3]["status"] = "skipped"
            # Omit min_visuals / keep visual_question_min=1 to trigger SD profile defaults warnings
            plan["units"][0]["params"].pop("min_visuals", None)
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            plan_warns = vp.validate_plan(course_dir, strict_db=True)
            self.assertTrue(any("min_visuals >= 2" in w for w in plan_warns), plan_warns)
            self.assertTrue(any("visual_question_min >= 2" in w for w in plan_warns), plan_warns)

            plan["units"][2]["params"].pop("visual_question_min", None)
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            errs, content_warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertTrue(any("grade_profile='SD'" in w and "visual(s)" in w for w in content_warns), content_warns)
            self.assertTrue(any("grade_profile='SD'" in w and "visual question(s)" in w for w in content_warns), content_warns)

    def test_15_tiered_image_sizing_and_oversized_warnings(self) -> None:
        opt = load_module("optimize_images", "course-05-finalize/scripts/optimize_images.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        overrides = {"custom_tier.png": "compact", "custom_px.png": 520}
        self.assertEqual(opt.resolve_image_tier("cover_topik.jpg", overrides), ("wide", 1120))
        self.assertEqual(opt.resolve_image_tier("peta_materi_sd.jpg", overrides), ("wide", 1120))
        self.assertEqual(opt.resolve_image_tier("diagram_simple_pecahan.png", overrides), ("compact", 640))
        self.assertEqual(opt.resolve_image_tier("gambar_soal_01.png", overrides), ("compact", 640))
        self.assertEqual(opt.resolve_image_tier("diagram_konsep.png", overrides), ("medium", 840))
        self.assertEqual(opt.resolve_image_tier("custom_tier.png", overrides), ("compact", 640))
        self.assertEqual(opt.resolve_image_tier("custom_px.png", overrides), ("override", 520))

        # Verify actual resize of oversized compact PNG via optimize_images.py + validate_content warning
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            simple_png = os.path.join(course_dir, "content", "images", "diagram_simple_test.png")
            write_bytes(simple_png, make_png(1400, 700))
            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            write_text(
                t_path,
                t_txt.replace(
                    "## Rangkuman",
                    "![Diagram sederhana pecahan](images/diagram_simple_test.png)\n\n"
                    "*Gambar: Diagram sederhana untuk uji batas ukuran. (Ilustrasi dibuat dengan AI)*\n\n## Rangkuman",
                ),
            )

            errs, warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertTrue(any("exceeds recommended 1000px" in w for w in warns), warns)

            res = subprocess.run(
                [sys.executable, os.path.join(SKILLS_ROOT, "course-05-finalize", "scripts", "optimize_images.py"), "--course-dir", course_dir],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
            self.assertLessEqual(opt._get_image_width(simple_png), 640)

            errs2, warns2 = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs2, [])
            self.assertFalse(any("exceeds recommended 1000px" in w for w in warns2), warns2)

    def test_16_illustration_pct_defaults_and_overrides(self) -> None:
        vp = load_module("validate_plan", "course-03-split/scripts/validate_plan.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        expected_defaults = {"SD": 75, "SMP": 50, "SMA": 35, "UMUM": 25}
        self.assertEqual(vp.DEFAULT_ILLUSTRATION_PCT, expected_defaults)
        self.assertEqual(vc.DEFAULT_ILLUSTRATION_PCT, expected_defaults)

        boundary_cases = [
            (0, (0, 0)),
            (1, (0, 1)),
            (30, (0, 1)),
            (31, (1, 1)),
            (60, (1, 1)),
            (61, (2, 2)),
            (85, (2, 2)),
            (86, (3, 3)),
            (100, (3, 3)),
        ]
        for pct, mins in boundary_cases:
            self.assertEqual(vp._expected_visual_mins(pct), mins, msg=f"vp pct={pct}")
            self.assertEqual(vc._expected_visual_mins(pct), mins, msg=f"vc pct={pct}")

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["target_level"] = "SD Kelas 6"
            plan["grade_profile"] = "SD"
            plan["illustration_pct"] = 0
            plan["units"][3]["status"] = "skipped"
            plan["units"][0]["params"].pop("min_visuals", None)
            plan["units"][2]["params"].pop("visual_question_min", None)
            write_json(os.path.join(course_dir, "course_plan.json"), plan)

            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            write_text(t_path, re.sub(r"!\[[^\]]*\]\([^)]+\)\n+(?:\*Gambar:[^\n]*\n+)?", "", t_txt))

            q1_path = os.path.join(course_dir, "content", "soal", "01_01", "pool", "q01.md")
            with open(q1_path, encoding="utf-8") as f:
                q1_txt = f.read()
            write_text(q1_path, re.sub(r"!\[[^\]]*\]\([^)]+\)\n+(?:\*Gambar:[^\n]*\n+)?", "", q1_txt))
            cs.compile_unit(course_dir, "u_01_01_03")

            plan_warns = vp.validate_plan(course_dir, strict_db=True)
            self.assertFalse(
                any("min_visuals" in w or "visual_question_min" in w for w in plan_warns),
                plan_warns,
            )

            errs, content_warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertFalse(
                any("visual(s)" in w or "visual question(s)" in w for w in content_warns),
                content_warns,
            )

            bi.build_index(course_dir)
            with open(os.path.join(course_dir, "COURSE_REPORT.md"), encoding="utf-8") as f:
                report_zero = f.read()
            self.assertIn("- **Target Ilustrasi (`illustration_pct`):** 0%", report_zero)

            # High override on SMA -> expects >= 3 visuals
            plan["target_level"] = "SMA Kelas 11"
            plan["grade_profile"] = "SMA"
            plan["illustration_pct"] = 90
            plan["units"][0]["params"]["min_visuals"] = 1
            plan["units"][2]["params"]["visual_question_min"] = 1
            write_json(os.path.join(course_dir, "course_plan.json"), plan)

            high_warns = vp.validate_plan(course_dir, strict_db=True)
            self.assertTrue(any("min_visuals >= 3" in w for w in high_warns), high_warns)
            self.assertTrue(any("visual_question_min >= 3" in w for w in high_warns), high_warns)

            bi.build_index(course_dir)
            with open(os.path.join(course_dir, "COURSE_REPORT.md"), encoding="utf-8") as f:
                report_high = f.read()
            self.assertIn("- **Target Ilustrasi (`illustration_pct`):** 90%", report_high)

            for bad_pct in (120, -5, True):
                plan["illustration_pct"] = bad_pct
                write_json(os.path.join(course_dir, "course_plan.json"), plan)
                with self.assertRaises(ValueError, msg=f"validate_plan bad={bad_pct!r}"):
                    vp.validate_plan(course_dir, strict_db=True)
                with self.assertRaises(ValueError, msg=f"validate_content bad={bad_pct!r}"):
                    vc.validate_content(course_dir, strict_planned=True, strict_db=True)

    def test_17_per_item_icons_and_manifest_init(self) -> None:
        opt = load_module("optimize_images", "course-05-finalize/scripts/optimize_images.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
        mm = load_module("manage_manifest", "course-01-collect/scripts/manage_manifest.py")

        overrides = {"custom_icon.png": "icon"}
        for fname in ("icon_pecahan.png", "ikon_timbangan.png", "subbab_icon_a.png", "custom_icon.png"):
            self.assertEqual(opt.resolve_image_tier(fname, overrides), ("icon", 48), msg=fname)

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            icon_resize = os.path.join(course_dir, "content", "images", "icon_pecahan.png")
            write_bytes(icon_resize, make_png(400, 400))
            res = subprocess.run(
                [sys.executable, os.path.join(SKILLS_ROOT, "course-05-finalize", "scripts", "optimize_images.py"), "--course-dir", course_dir],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
            self.assertLessEqual(opt._get_image_width(icon_resize), 48)

            # Inline 96x96 icon attached to Subbab label inside Markdown table -> 0 errors, 0 warnings
            icon_small = os.path.join(course_dir, "content", "images", "icon_tabel.png")
            write_bytes(icon_small, make_png(96, 96))
            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            t_with_icon = t_txt.replace(
                "## Rangkuman",
                "| Subbab | Fokus |\n"
                "| :---: | :--- |\n"
                "| ![Ikon pecahan](images/icon_tabel.png) **A** | Pecahan senilai |\n\n## Rangkuman",
            )
            write_text(t_path, t_with_icon)

            errs, warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertEqual(warns, [], msg=warns)

            # Standalone Ikon column should emit a warning
            write_text(
                t_path,
                t_txt.replace(
                    "## Rangkuman",
                    "| Ikon | Subbab | Fokus |\n"
                    "| :---: | :---: | :--- |\n"
                    "| ![Ikon pecahan](images/icon_tabel.png) | **A** | Pecahan senilai |\n\n## Rangkuman",
                ),
            )
            errs_col, warns_col = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs_col, [])
            self.assertTrue(
                any("standalone 'Ikon/Icon/Gambar' column" in w for w in warns_col),
                warns_col,
            )

            # Oversized icon (>128px) should emit an icon width warning
            icon_big = os.path.join(course_dir, "content", "images", "icon_besar.png")
            write_bytes(icon_big, make_png(180, 180))
            write_text(
                t_path,
                t_txt.replace(
                    "## Rangkuman",
                    "| Subbab | Fokus |\n"
                    "| :---: | :--- |\n"
                    "| ![Ikon besar](images/icon_besar.png) **A** | Pecahan senilai |\n\n## Rangkuman",
                ),
            )
            errs_big, warns_big = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs_big, [])
            self.assertTrue(any("exceeds recommended 128px" in w for w in warns_big), warns_big)

            # manage_manifest.py init auto-default & explicit 0 override & invalid rejection
            m_dir = os.path.join(tmp, "manifest_init_test")
            self.assertEqual(mm.cmd_init(m_dir, topic="Pecahan", target_level="SD Kelas 6"), 0)
            m1 = mm.load_manifest(m_dir)
            self.assertEqual(m1.get("illustration_pct"), 75)
            mm.validate_manifest(m_dir)

            self.assertEqual(mm.cmd_init(m_dir, illustration_pct=0), 0)
            m2 = mm.load_manifest(m_dir)
            self.assertEqual(m2.get("illustration_pct"), 0)
            mm.validate_manifest(m_dir)

            for bad_val in (150, -1, True):
                m2["illustration_pct"] = bad_val
                mm.save_manifest(m_dir, m2)
                with self.assertRaises(ValueError, msg=f"bad_val={bad_val!r}"):
                    mm.validate_manifest(m_dir)

    def test_18_outline_relay_and_variable_formulas_eval(self) -> None:
        vo = load_module("validate_outline", "course-02-outline/scripts/validate_outline.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")

        # 1. validate_outline relay & validation of grade_profile + illustration_pct
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)

            outline_path = os.path.join(course_dir, "outline.json")
            with open(outline_path, encoding="utf-8") as f:
                outline = json.load(f)

            write_json(
                os.path.join(course_dir, "sources_manifest.json"),
                {
                    "topic": "Sel dan Gerak",
                    "target_level": "SMP Kelas 7",
                    "illustration_pct": 75,
                    "sources": [
                        {
                            "id": "local_01",
                            "type": "local",
                            "title": "Sumber 1",
                            "file_path": "sources/local/s1.md",
                            "status": "approved",
                        }
                    ],
                    "rejected_urls": [],
                },
            )
            # Omitting illustration_pct on outline warns to relay from manifest
            warns_omit = vo.validate_outline(course_dir)
            self.assertTrue(any("omits 'illustration_pct'" in w for w in warns_omit), warns_omit)

            # Matching grade_profile + illustration_pct produces 0 relay warnings
            outline["grade_profile"] = "SMP"
            outline["illustration_pct"] = 75
            write_json(outline_path, outline)
            warns_ok = vo.validate_outline(course_dir)
            self.assertFalse(any("illustration_pct" in w for w in warns_ok), warns_ok)

            # Mismatch warns
            outline["illustration_pct"] = 35
            write_json(outline_path, outline)
            warns_diff = vo.validate_outline(course_dir)
            self.assertTrue(any("differs from sources_manifest.json" in w for w in warns_diff), warns_diff)

            # Invalid illustration_pct or grade_profile raises ValueError
            for bad in (120, -1, True):
                outline["illustration_pct"] = bad
                write_json(outline_path, outline)
                with self.assertRaises(ValueError):
                    vo.validate_outline(course_dir)
            outline["illustration_pct"] = 75
            outline["grade_profile"] = "TK"
            write_json(outline_path, outline)
            with self.assertRaises(ValueError):
                vo.validate_outline(course_dir)

            # 3. Safe AST evaluator for variableFormulas
            self.assertEqual(vc._eval_mathjs_expr("sqrt(a^2 + b^2)", {"a": 3, "b": 4}), 5.0)
            q4_path = os.path.join(course_dir, "content", "soal", "01_01", "pool", "q04.md")
            with open(q4_path, encoding="utf-8") as f:
                q4_orig = f.read()

            # Division by zero in variables[2]
            write_text(q4_path, q4_orig.replace("      t: 5\n", "      t: 0\n", 1))
            cs.compile_unit(course_dir, "u_01_01_03")
            errs_div, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertTrue(any("failed on variables[2]" in e for e in errs_div), errs_div)

            # Duplicate rendered option (opt1 == v == 5 on variables[1])
            write_text(q4_path, q4_orig.replace("      opt1: 4\n", "      opt1: 5\n", 1))
            cs.compile_unit(course_dir, "u_01_01_03")
            errs_dup, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertTrue(any("duplicate rendered option" in e for e in errs_dup), errs_dup)

            # Valid math function sqrt(a^2 + b^2) passes cleanly
            q4_sqrt = (
                "---\n"
                "type: multiple_choice\n"
                "difficulty: medium\n"
                "tags:\n"
                "  - Konsep Dasar\n"
                "  - Vektor\n"
                "maxScore: 1\n"
                "scoringStrategy: all_or_nothing\n"
                "requiredTier: free\n"
                "isActive: true\n"
                "variableFormulas:\n"
                "  variables:\n"
                "    - { a: 3, b: 4, opt1: 6, opt2: 7, opt3: 8 }\n"
                "    - { a: 5, b: 12, opt1: 11, opt2: 14, opt3: 17 }\n"
                "    - { a: 6, b: 8, opt1: 9, opt2: 12, opt3: 14 }\n"
                "    - { a: 8, b: 15, opt1: 16, opt2: 19, opt3: 23 }\n"
                "    - { a: 9, b: 12, opt1: 13, opt2: 18, opt3: 21 }\n"
                "  solutions:\n"
                "    c: sqrt(a^2 + b^2)\n"
                "---\n\n"
                "## Soal\n\n"
                "Hitung panjang sisi miring segitiga siku-siku dengan alas ${{a}}\\text{ cm}$ dan tinggi ${{b}}\\text{ cm}$.\n\n"
                "## Opsi\n\n"
                "- [x] ${{c}}\\text{ cm}$\n"
                "- [ ] ${{opt1}}\\text{ cm}$\n"
                "- [ ] ${{opt2}}\\text{ cm}$\n"
                "- [ ] ${{opt3}}\\text{ cm}$\n\n"
                "## Pembahasan: Cara Konseptual\n\n"
                "Panjang sisi miring dihitung dengan teorema Pythagoras $c = \\sqrt{{{a}}^2 + {{b}}^2} = {{c}}\\text{ cm}$.\n\n"
                "Jadi, panjang sisi miringnya adalah **${{c}}\\text{ cm}$**.\n"
            )
            write_text(q4_path, q4_sqrt)
            cs.compile_unit(course_dir, "u_01_01_03")
            errs_sqrt, _ = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs_sqrt, [])

    def test_19_shared_refs_in_sync(self) -> None:
        sync_mod = load_module("sync_shared_refs", "sync_shared_refs.py")
        self.assertEqual(sync_mod.check_sync(), 0)

    def test_20_mathjs_sync_and_icon_exclusion(self) -> None:
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")

        # compile_soal_md must support gcd, min, max, exp matching validate_content
        env = {"a": 12, "b": 18}
        self.assertEqual(cs.safe_eval_math("gcd(a, b)", env), 6)
        self.assertEqual(cs.safe_eval_math("min(a, b)", env), 12)
        self.assertEqual(cs.safe_eval_math("max(a, b)", env), 18)
        self.assertEqual(cs.safe_eval_math("round(exp(0))", env), 1)

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            plan["units"][0]["params"]["min_visuals"] = 1
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs.compile_unit(course_dir, "u_01_01_03")

            # Replace main diagram in TIPE_TEXT with ONLY an inline 48px table icon
            icon_p = os.path.join(course_dir, "content", "images", "icon_a.png")
            write_bytes(icon_p, make_png(48, 48))
            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            t_only_icon = re.sub(r"!\[[^\]]*\]\([^)]+\)\n+(?:\*Gambar:[^\n]*\n+)?", "", t_txt)
            t_only_icon = t_only_icon.replace(
                "## Rangkuman",
                "| Subbab | Fokus |\n| :---: | :--- |\n| ![Ikon A](images/icon_a.png) **A** | Sel |\n\n## Rangkuman",
            )
            write_text(t_path, t_only_icon)

            # Inline 48px icon must NOT satisfy min_visuals=1
            errs, warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertTrue(any("has 0 visual(s), below expected minimum=1" in w for w in warns), warns)

            # build_index must NOT count 48px table icons as main illustrations in COURSE_REPORT.md
            bi.build_index(course_dir)
            with open(os.path.join(course_dir, "COURSE_REPORT.md"), encoding="utf-8") as f:
                report = f.read()
            # Bab 1 still has only 2 real illustrations (diagram_sel.png + contoh_gb.png in soal), NOT icon_a.png (which would make 3)
            self.assertIn("| Bab 1: Konsep Dasar | 50% | 30% | 20% | 0% | 50% | 50% | 2 |", report)

    def test_21_curation_scores_and_report(self) -> None:
        mm = load_module("manage_manifest", "course-01-collect/scripts/manage_manifest.py")
        bi = load_module("build_index", "course-05-finalize/scripts/build_index.py")
        with tempfile.TemporaryDirectory() as tmp:
            course_dir, _ = self._build_valid_mini_course(tmp)
            mm.cmd_init(course_dir, topic="Struktur Sel SMP Kelas 7", target_level="SMP")
            local_p = os.path.join(course_dir, "sources", "local", "s1.md")
            write_text(
                local_p,
                "# Struktur Sel SMP\n\nSel memiliki membran sel, inti sel, dan sitoplasma untuk kehidupan makhluk hidup.",
            )
            web_dup = os.path.join(course_dir, "sources", "web", "articles", "a_dup.md")
            write_text(
                web_dup,
                "# Mengingat Kembali Sel\n\nKurikulum 2013 SD/MI. Membran sel inti sel sitoplasma. Download aplikasinya di ruangbelajar.",
            )
            web_rich = os.path.join(course_dir, "sources", "web", "articles", "a_rich.md")
            write_text(
                web_rich,
                "# Organel Sel SMP Kelas 7\n\nMitokondria menghasilkan energi respirasi seluler, sedangkan kloroplas berperan dalam fotosintesis tumbuhan.",
            )
            mm.save_manifest(
                course_dir,
                {
                    "topic": "Struktur Sel SMP Kelas 7",
                    "target_level": "SMP",
                    "sources": [
                        {
                            "id": "local_01",
                            "type": "local",
                            "title": "Struktur Sel SMP",
                            "file_path": "sources/local/s1.md",
                            "status": "approved",
                        },
                        {
                            "id": "web_01",
                            "type": "web",
                            "title": "Mengingat Kembali Sel",
                            "url": "https://example.com/dup",
                            "file_path": "sources/web/articles/a_dup.md",
                            "status": "pending_review",
                        },
                        {
                            "id": "web_02",
                            "type": "web",
                            "title": "Organel Sel SMP Kelas 7",
                            "url": "https://example.com/rich",
                            "file_path": "sources/web/articles/a_rich.md",
                            "status": "pending_review",
                        },
                    ],
                    "rejected_urls": [],
                },
            )
            self.assertEqual(mm.cmd_check_grade(course_dir, target_level="SMP"), 0)
            self.assertEqual(mm.validate_manifest(course_dir), [])
            m = mm.load_manifest(course_dir)
            by_id = {s["id"]: s for s in m["sources"]}
            self.assertGreaterEqual(by_id["local_01"]["topic_relevance_pct"], 90)
            self.assertEqual(by_id["local_01"]["value_add_pct"], 100)
            self.assertEqual(by_id["local_01"]["recommendation"], "recommended")
            self.assertGreater(by_id["web_02"]["value_add_pct"], by_id["web_01"]["value_add_pct"])
            self.assertGreater(by_id["web_02"]["confidence_pct"], by_id["web_01"]["confidence_pct"])

            with open(os.path.join(course_dir, "sources_review.md"), encoding="utf-8") as f:
                rev = f.read()
            self.assertIn("| Relevansi | Nilai Tambah | Keyakinan |", rev)

            bi.build_index(course_dir)
            with open(os.path.join(course_dir, "COURSE_REPORT.md"), encoding="utf-8") as f:
                rep = f.read()
            self.assertIn("## Ringkasan Kurasi Sumber", rep)
            self.assertIn("recommended (", rep)

    def test_22_qa_diagram_visual_craft_gates(self) -> None:
        qa_path = os.path.expanduser("~/.claude/skills/school-illustrator/scripts/qa_diagram.py")
        if not os.path.exists(qa_path):
            self.skipTest("school-illustrator skill not installed")
        if importlib.util.find_spec("PIL") is None:
            self.skipTest("Pillow not installed in current interpreter")
        spec_mod = importlib.util.spec_from_file_location("qa_diagram", qa_path)
        assert spec_mod is not None and spec_mod.loader is not None
        qa = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(qa)

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Text-poster detection
            poster_spec = {
                "layout": "custom-scene",
                "shapes": [{"kind": "rect", "x": 5, "y": 5, "w": 40, "h": 40, "stroke": "#1d4ed8"}],
                "labels": [
                    {"x": 20, "y": 15, "text": "A"},
                    {"x": 20, "y": 25, "text": "B"},
                    {"x": 20, "y": 35, "text": "C"},
                    {"x": 20, "y": 45, "text": "D"},
                ],
            }
            issues_p = qa.check_visual_craft(None, poster_spec)
            self.assertTrue(any("Text-poster" in m for m in issues_p), issues_p)

            # 2. Long label & missing axis tick detection via lint_diagram_spec
            nl_spec = {
                "layout": "math-geometry",
                "numberline": {
                    "min": -10,
                    "max": 10,
                    "step": 2,
                    "markers": [{"x": -3}],
                    "jumps": [{"from": 0, "to": -4, "label": "Langkah 1 dari nol ke kiri empat satuan"}],
                },
            }
            issues_nl = qa.lint_diagram_spec(nl_spec, {}, 840, 280)
            self.assertTrue(any("not labeled on axis ticks" in m for m in issues_nl), issues_nl)
            self.assertTrue(any("Long jump label" in m for m in issues_nl), issues_nl)

            # 3. Excess whitespace detection (PIL)
            from PIL import Image, ImageDraw
            ws_img = os.path.join(tmp, "too_empty.png")
            im = Image.new("RGB", (400, 400), (255, 255, 255))
            draw = ImageDraw.Draw(im)
            draw.rectangle([50, 180, 350, 220], fill=(29, 78, 216))
            im.save(ws_img)
            issues_ws = qa.check_visual_craft(qa.Path(ws_img), None)
            self.assertTrue(any("Excess vertical whitespace" in m for m in issues_ws), issues_ws)

    def test_23_smart_webp_default_and_validation(self) -> None:
        opt = load_module("optimize_images", "course-05-finalize/scripts/optimize_images.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")

        # Pure-stdlib WebP VP8L header builder (19-byte VP8L payload for 640x360) -> works even without Pillow
        def make_vp8l_webp(w: int, h: int) -> bytes:
            packed = ((w - 1) & 0x3FFF) | (((h - 1) & 0x3FFF) << 14)
            vp8l_payload = b"\x2f" + struct.pack("<I", packed) + b"\x00\x00\x00\x00"
            riff_body = b"WEBP" + b"VP8L" + struct.pack("<I", len(vp8l_payload)) + vp8l_payload
            return b"RIFF" + struct.pack("<I", len(riff_body)) + riff_body

        with tempfile.TemporaryDirectory() as tmp:
            course_dir, plan = self._build_valid_mini_course(tmp)
            plan["units"][3]["status"] = "skipped"
            write_json(os.path.join(course_dir, "course_plan.json"), plan)
            cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
            cs.compile_unit(course_dir, "u_01_01_03")

            # Verify stdlib WebP parser in both opt & vc (no warnings on valid 640px WebP)
            webp_path = os.path.join(course_dir, "content", "images", "diagram_sample.webp")
            write_bytes(webp_path, make_vp8l_webp(640, 360))
            self.assertEqual(opt._get_image_width(webp_path), 640)
            self.assertEqual(vc._get_image_width(webp_path), 640)

            t_path = os.path.join(course_dir, "content", "01_01_TEXT_sel.md")
            with open(t_path, encoding="utf-8") as f:
                t_txt = f.read()
            write_text(
                t_path,
                t_txt.replace(
                    "## Rangkuman",
                    "![Diagram struktur sel contoh WebP](images/diagram_sample.webp)\n\n"
                    "*Gambar: Diagram struktur sel untuk uji WebP. (Diagram 2D internal)*\n\n## Rangkuman",
                ),
            )
            errs, warns = vc.validate_content(course_dir, strict_planned=True, strict_db=True)
            self.assertEqual(errs, [])
            self.assertFalse(any("could not determine pixel width" in w for w in warns), warns)

            # Test theme.json format='webp' triggers PNG -> WebP conversion when Pillow/magick is present
            if shutil.which("magick") or shutil.which("convert") or importlib.util.find_spec("PIL") is not None:
                theme_dir = os.path.join(course_dir, "content", "charts")
                write_json(os.path.join(theme_dir, "theme.json"), {"visual_standard": {"format": "webp"}})
                png_src = os.path.join(course_dir, "content", "images", "bagan_test.png")
                write_bytes(png_src, make_png(900, 400))
                res = subprocess.run(
                    [sys.executable, os.path.join(SKILLS_ROOT, "course-05-finalize", "scripts", "optimize_images.py"), "--course-dir", course_dir],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(res.returncode, 0, msg=res.stdout + res.stderr)
                webp_conv = os.path.join(course_dir, "content", "images", "bagan_test.webp")
                self.assertTrue(os.path.exists(webp_conv), res.stdout + res.stderr)
                self.assertFalse(os.path.exists(png_src))
                self.assertLessEqual(opt._get_image_width(webp_conv), 840)

    def test_24_currency_thousands_separator(self) -> None:
        cs = load_module("compile_soal_md", "course-04-soal/scripts/compile_soal_md.py")
        vc = load_module("validate_content", "course-05-finalize/scripts/validate_content.py")

        self.assertEqual(
            cs.format_currency_rp(r"Pinjaman $\text{Rp}1000000$, sisa $\text{Rp}-250000$, atau Rp50000"),
            r"Pinjaman $\text{Rp}1.000.000$, sisa $-\text{Rp}250.000$, atau Rp50.000",
        )
        # Do not double-format numbers already separated with dots
        self.assertEqual(cs.format_currency_rp(r"$\text{Rp}1.000.000$"), r"$\text{Rp}1.000.000$")

        errs: list[str] = []
        warns: list[str] = []
        vc._check_global_prose_rules("unit_test", r"Total biaya $\text{Rp}1000000$ dan Rp50.000.", errs, warns, strict_db=True)
        self.assertEqual(errs, [])
        self.assertTrue(any("lack dot thousands separator" in w for w in warns), warns)

    def test_25_export_html_course(self) -> None:
        bh = load_module("build_html_course", "course-export-html/scripts/build_html_course.py")
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = os.path.join(tmp, "sample-course")
            out_html = os.path.join(tmp, "exported-html")
            write_json(
                os.path.join(course_dir, "outline.json"),
                {
                    "learning_objectives": ["Memahami operasi $a + b$ dengan benar."],
                    "chapters": [
                        {
                            "chapter_id": "ch_01",
                            "order": 1,
                            "title": "Konsep Dasar",
                            "summary": "Ringkasan bab pertama.",
                            "sub_chapters": [
                                {"sub_chapter_id": "ch_01_sub_01", "order": 1, "title": "Bilangan Positif & Negatif"}
                            ],
                        }
                    ],
                },
            )
            write_json(
                os.path.join(course_dir, "course_plan.json"),
                {
                    "course_id": "test-export",
                    "course_title": "Matematika Uji Ekspor HTML",
                    "target_level": "SMP Kelas 7",
                    "course_summary": "Deskripsi singkat course.",
                    "scope_boundaries": {"included": ["Bilangan bulat"], "excluded": ["Matriks"]},
                    "units": [
                        {
                            "unit_id": "u_01_01_01",
                            "chapter_id": "ch_01",
                            "sub_chapter_id": "ch_01_sub_01",
                            "order": 1,
                            "type": "TIPE_TEXT",
                            "title": "Konsep Dasar Bilangan",
                            "output_path": "content/01_01_TEXT_konsep.md",
                            "status": "done",
                        },
                        {
                            "unit_id": "u_01_01_02",
                            "chapter_id": "ch_01",
                            "sub_chapter_id": "ch_01_sub_01",
                            "order": 2,
                            "type": "TIPE_SOAL",
                            "title": "Latihan Konsep Dasar",
                            "questions_dir": "content/soal/01_01",
                            "params": {"display_count": 2},
                            "output_path": "content/01_01_SOAL_konsep.md",
                            "status": "done",
                        },
                    ],
                },
            )
            write_bytes(os.path.join(course_dir, "content", "images", "cover.png"), make_png(400, 240))
            write_bytes(os.path.join(course_dir, "content", "images", "diagram.png"), make_png(320, 180))
            write_text(
                os.path.join(course_dir, "content", "01_01_TEXT_konsep.md"),
                "# Konsep Dasar\n\n**Tujuan Belajar:**\n1. Memahami angka.\n\n## Contoh Penerapan\n\nSuhu $0<x<5$ dan harga Rp50000.\n\n![Diagram](images/diagram.png)\n\n*Gambar: Diagram uji.*\n\n> **Info:** Catatan penting.\n\n## Rangkuman\n\n- Poin kunci.\n\n## Referensi\n\n- Sumber A\n",
            )
            write_text(
                os.path.join(course_dir, "content", "soal", "01_01", "examples.md"),
                "### Contoh 1: Uji\n\nHitung $2 + 3 = 5$.\n",
            )
            write_text(
                os.path.join(course_dir, "content", "soal", "01_01", "pool", "q01.md"),
                "---\nid: q01\ntype: multiple_choice\ndifficulty: easy\nvariableFormulas:\n  variables:\n    - {a: 2, b: 3}\n    - {a: 4, b: 5}\n  solutions:\n    c: \"a + b\"\n---\n\n## Soal\n\nHitung ${{a}} + {{b}}$ dan saldo Rp{{c}}000!\n\n## Opsi\n\n- [x] ${{c}}$\n- [ ] $99$\n\n## Pembahasan: Cara Konseptual\n\nHasilnya ${{c}}$.\n",
            )
            write_text(
                os.path.join(course_dir, "content", "01_01_SOAL_konsep.md"),
                "# Latihan Konsep Dasar\n",
            )

            dest = bh.export_html_course(course_dir, out_dir=out_html, bundle_katex=False)
            self.assertTrue((dest / "index.html").exists())
            self.assertTrue((dest / "course.html").exists())
            self.assertTrue((dest / "report.html").exists())
            self.assertTrue((dest / "assets" / "styles.css").exists())
            # Default mode links straight to source images without duplicating files
            self.assertFalse((dest / "assets" / "images").exists())

            index_html = (dest / "index.html").read_text(encoding="utf-8")
            self.assertIn("Matematika Uji Ekspor HTML", index_html)
            self.assertIn("course.html", index_html)
            self.assertIn("sample-course/content/images/cover.png", index_html)

            course_html = (dest / "course.html").read_text(encoding="utf-8")
            self.assertIn("units/u_01_01_01.html", course_html)

            text_html = (dest / "units" / "u_01_01_01.html").read_text(encoding="utf-8")
            self.assertIn("$0&lt;x&lt;5$", text_html)
            self.assertIn("Rp50.000", text_html)
            self.assertIn("sample-course/content/images/diagram.png", text_html)
            self.assertIn("<figcaption", text_html)
            self.assertIn("tujuan-card", text_html)
            self.assertIn("contoh-card", text_html)
            self.assertIn("rangkuman-card", text_html)
            self.assertIn("referensi-card", text_html)
            self.assertIn("callout-card", text_html)

            soal_html = (dest / "units" / "u_01_01_02.html").read_text(encoding="utf-8")
            self.assertIn('"id": "q01"', soal_html)
            self.assertIn("{{a}} + {{b}}", soal_html)
            self.assertIn("PLACEHOLDER_RE", soal_html)
            self.assertIn("Acak Variasi Angka", soal_html)

            # Optional bundle_images=True creates standalone image copies
            dest_bundle = bh.export_html_course(
                course_dir, out_dir=os.path.join(tmp, "exported-bundled"), bundle_katex=False, bundle_images=True
            )
            self.assertTrue((dest_bundle / "assets" / "images" / "cover.png").exists())
            self.assertIn("../assets/images/diagram.png", (dest_bundle / "units" / "u_01_01_01.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
