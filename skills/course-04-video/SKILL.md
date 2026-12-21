---
name: course-04-video
description: Susun blueprint & storyboard video pembelajaran TIPE_VIDEO (spesifikasi produksi, tabel beat, narasi, daftar aset) dari course_plan.json.
---

# Course 04 Video: Generate Video Blueprint & Storyboard (`TIPE_VIDEO`)

Mengerjakan unit **`TIPE_VIDEO`** dari `<course_dir>/course_plan.json` menjadi **blueprint produksi, naskah, dan storyboard Markdown** yang jelas dan informatif *(tahap ini fokus pada perencanaan & naskah video — belum merender MP4 dan tidak mengunduh video eksternal)*.

## Prasyarat & Referensi Wajib
- `<course_dir>/course_plan.json` dan target `unit_id` bertipe `TIPE_VIDEO`.
- Baca [writing_standards.md](references/writing_standards.md) sebelum menulis (bahasa/EYD, anti-slang voiceover, notasi ilmiah, LaTeX, larangan HTML, full URL).
- Baca [visual_standards.md](references/visual_standards.md) saat `illustration_pct > 0` untuk merencanakan daftar aset visual & `theme.json`.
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

### Langkah 2: Baca Sumber & Cek Aset `TIPE_TEXT`
1. Baca referensi di `unit.source_citations` sesuai `line_range` dan `focus_sections`.
2. Bila unit `TIPE_TEXT` sub-bab yang sama sudah `"done"`, baca singkat agar istilah, alur cerita, dan aset gambarnya bisa dipakai ulang (*reuse*) secara konsisten. Perkaya hook, analogi, dan visualisasi sambil mematuhi `scope_boundaries` dan `fact_corrections`.

### Langkah 3: Tulis Blueprint & Storyboard ke `<course_dir>/<unit.output_path>`
Susun naskah visual yang nyaman didengar sesuai [writing_standards.md](references/writing_standards.md) dengan struktur lengkap:
1. **Informasi Produksi & Konsep Video:**
   - Judul, `target_level`, `Status: Naskah & Storyboard (belum dirender ke MP4)`.
   - **Tujuan & Nilai Tambah Visual:** alasan singkat mengapa sub-bab ini efektif dijelaskan dengan video (bukan cukup teks).
   - **Spesifikasi Produksi:** estimasi durasi, rasio layar (`16:9` horizontal atau `9:16` vertikal), gaya visual & referensi `theme.json`, rekomendasi pendekatan animasi (mis. *diagram 2D bergerak*, *papan tulis langkah-demi-langkah*, *visualisasi pecahan*, *perbandingan sisi-ke-sisi*, *callout anatomi*, atau *simulasi 3D*), arah suara narator (tempo `~2–2,5 kata/detik`, nada ramah sesuai jenjang), serta nuansa musik latar/SFX.
   - **Ringkasan Alur Gagasan:** 2–4 kalimat gambaran alur dari *hook* pembuka hingga kesimpulan.
2. **Tabel Storyboard per Beat** (`~2–2,5 kata/detik` untuk voiceover):
   `| Beat | Waktu | Visual & Animasi di Layar | Narasi (Voiceover) | Teks Layar / Subtitle |`
3. **Daftar Kebutuhan Aset Visual:**
   - Petakan aset per beat (ikon, sprite, diagram, grafik) dengan menandai mana yang **pakai ulang (*reuse*)** dari `TIPE_TEXT` dan mana yang **aset baru** (rencanakan pembuatan aset 2D/grafik via `school-illustrator`).
4. **Referensi:** Daftar `[Judul Sumber](URL)` dari `unit.source_citations` (wajib full URL halaman, bukan domain saja).

### Langkah 4: Tandai Selesai & Catat Provenance
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done --local-pct 50 --web-pct 30 --ai-pct 20
```
