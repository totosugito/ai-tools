---
name: course-04-soal
description: Buat bank soal TIPE_SOAL siap-DB (auto-grading, minimal 5 soal, pembahasan) dan kompilasi Markdown dari course_plan.json.
---

# Course 04 Soal: Generate DB-Ready Question Pool (`TIPE_SOAL`)

Mengerjakan unit **`TIPE_SOAL`** dari `<course_dir>/course_plan.json` ke format **siap-DB** lalu mengompilasinya menjadi modul Markdown siswa.

## Prasyarat & Referensi Wajib
1. [writing_standards.md](references/writing_standards.md) — Aturan bahasa/EYD, anti-slang, LaTeX vertikal, larangan HTML, callout BlockNote, dan full URL.
2. [visual_standards.md](references/visual_standards.md) — Pemicu visual soal, routing ECharts/diagram, `theme.json`, 4 tier ukuran, dan caption *(baca saat `illustration_pct > 0` atau soal bervisual)*.
3. [grade_profiles.md](references/grade_profiles.md) — Porsi visual soal (`visual_question_min`), jumlah opsi PG, dan keringkasan bahasa sesuai `grade_profile` (`SD`/`SMP`/`SMA`/`UMUM`).
4. [db_question_spec.md](references/db_question_spec.md) — Spesifikasi format DB-ready (`multiple_choice`, `multiple_select`, `statement_reasoning`, `variableFormulas`, struktur pembahasan tanpa huruf opsi).

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks Unit
```bash
# Opsional: lihat daftar antrean unit TIPE_SOAL yang masih planned
python3 <SKILL_DIR>/scripts/unit_helper.py list --course-dir "<course_dir>" --type TIPE_SOAL --status planned

# Ambil konteks 1 unit target
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `grade_profile`, `illustration_pct`, `scope_boundaries`, `fact_corrections`, `unit.questions_dir` (default `content/soal/<bab>_<subbab>`), `unit.output_path`, dan `unit.params` (`display_count`, `exercise_count`, `example_count`, `question_types`, `difficulty_mix`, `visual_question_min`). *(Jika `illustration_pct == 0`, tidak perlu membuat ilustrasi gambar; gunakan teks atau tabel Markdown bila relevan.)*

### Langkah 2: Baca Sumber & Sinkron Istilah
1. Baca referensi di `unit.source_citations` sesuai `line_range` dan `focus_sections`.
2. Bila unit `TIPE_TEXT` di sub-bab yang sama sudah `"done"`, baca singkat agar istilah selaras. Rancang studi kasus dan pengecoh baru (jangan menyalin contoh persis dari materi) sambil tetap mematuhi `scope_boundaries.excluded`.

### Langkah 3: Tulis Bank Soal (`<questions_dir>/pool/q01.md` ... `qNN.md`)
1. **Tipe Auto-Grading Saja:** Hanya `multiple_choice`, `multiple_select`, atau `statement_reasoning` (abaikan isian bebas/`essay`).
2. **Kuota & Anti-Duplikat:** Buat `exercise_count` minimal 5 soal (target **8–10+ soal** jika materi memadai untuk rotasi `display_count`; jangan memaksakan duplikat pada sub-bab sempit). Pastikan tidak ada dua soal berpola identik.
3. **Visual Soal (`params.visual_question_min`):** Sisipkan soal bergambar/grafik/tabel mengikuti [visual_standards.md](references/visual_standards.md) (penempatan di `## Soal`, tanpa diulang di `## Pembahasan`).
4. **Parameterisasi & Pembahasan:** Terapkan penuh [db_question_spec.md](references/db_question_spec.md) (minimal 5 set `variables` untuk hitungan, MathJS murni tanpa ternary/Math., `variableFormulas: null` untuk konseptual, serta larangan menyebut huruf opsi seperti `"opsi A"`).
5. *(Opsional)* Jika `params.example_count > 0`, tulis contoh pembuka di `<course_dir>/<questions_dir>/examples.md` terpisah dari `pool/`.

### Langkah 4: Kompilasi ke Modul Baca Siswa (`<unit.output_path>`)
Secara default menghasilkan format berurutan (`### Soal 1` → `#### Kunci Jawaban` → `#### Pembahasan: ...`) agar mudah di-parse (tambahkan `--split-solutions` hanya bila membutuhkan pemisahan Bagian B/C format lama):
```bash
python3 <SKILL_DIR>/scripts/compile_soal_md.py --course-dir "<course_dir>" --unit-id "<unit_id>"
```

### Langkah 5: Tandai Selesai & Catat Provenance
Sertakan komposisi sumber unit (`--local-pct`, `--web-pct`, `--ai-pct` dengan total `100`):
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done --local-pct 40 --web-pct 40 --ai-pct 20
```
