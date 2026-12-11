---
name: course-04-video
description: Mengisi unit bertipe TIPE_VIDEO dari course_plan.json menjadi naskah & storyboard video pembelajaran terstruktur lengkap dengan narasi, visual cue, dan daftar referensi. Dapat dilanjutkan ke school-video-illustrator jika ingin dirender menjadi MP4.
---

# Course 04 Video: Generate Video Script & Storyboard (`TIPE_VIDEO`)

Mengerjakan unit **`TIPE_VIDEO`** dari `<course_dir>/course_plan.json` menjadi **naskah dan storyboard Markdown** siap produksi tanpa mengunduh video eksternal.

## Prasyarat & Referensi Wajib
- `<course_dir>/course_plan.json` dan target `unit_id` bertipe `TIPE_VIDEO`.
- Baca [writing_standards.md](references/writing_standards.md) sebelum menulis (aturan tunggal bahasa/EYD, anti-slang voiceover, notasi ilmiah, LaTeX, larangan HTML, dan routing aset visual).
- Baca [grade_profiles.md](references/grade_profiles.md) untuk menyesuaikan tempo narasi, ikon/metafora visual, dan gaya `theme.json` sesuai `grade_profile`.

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks Unit
```bash
# Opsional: lihat daftar antrean unit TIPE_VIDEO yang masih planned
python3 <SKILL_DIR>/scripts/unit_helper.py list --course-dir "<course_dir>" --type TIPE_VIDEO --status planned

# Ambil konteks 1 unit target
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `grade_profile`, `illustration_pct`, `scope_boundaries`, `fact_corrections`, dan `unit.params` (`target_duration_sec`, `visual_style`). *(Jika `illustration_pct == 0`, jaga daftar kebutuhan aset tetap minimal atau fokus pada teks layar dan narasi.)*

### Langkah 2: Baca Sumber Sesuai `line_range`
1. Baca referensi di `unit.source_citations` sesuai `line_range` dan `focus_sections`.
2. Bila unit `TIPE_TEXT` sub-bab yang sama sudah `"done"`, baca singkat agar alur cerita selaras. Perkaya hook, analogi, dan visual sambil mematuhi `scope_boundaries` dan `fact_corrections`.

### Langkah 3: Tulis Naskah & Storyboard ke `<course_dir>/<unit.output_path>`
Susun naskah visual yang nyaman didengar sesuai [writing_standards.md](references/writing_standards.md):
1. **Informasi Produksi & Ringkasan Desain:** Judul, `target_level`, `Status Produksi: Desain & Naskah (Text/Storyboard — belum dirender ke MP4)`, estimasi durasi, `visual_style`, ringkasan alur gagasan, dan rekomendasi engine opsional (`2d-hierarchy-build`, `2d-versus-split`, `2d-callout-tour`, atau `2d-whiteboard-teach`).
2. **Tabel Storyboard per Beat** (`~2–2,5 kata/detik` untuk voiceover):
   `| Beat | Waktu | Visual & Animasi di Layar | Narasi (Voiceover) | Teks Layar / Subtitle |`
3. **Daftar Kebutuhan Aset Visual:** Petakan ikon/grafik/ilustrasi per beat mengikuti routing aset (ECharts vs `school-illustration-2d` / `image-generator`) di [writing_standards.md](references/writing_standards.md).
4. **Referensi:** Daftar `[Judul Sumber](URL)` dari `unit.source_citations` (wajib full URL halaman, bukan domain saja).

### Langkah 4: Tandai Selesai & Catat Provenance (atau Render MP4 Jika Diminta)
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done --local-pct 50 --web-pct 30 --ai-pct 20
```
*(Jika user meminta render MP4 secara eksplisit, teruskan storyboard ini ke skill `school-video-illustrator`.)*
