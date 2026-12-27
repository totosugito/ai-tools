---
name: course-04-text
description: Tulis modul materi TIPE_TEXT Markdown terstruktur (tabel, callout, visual proporsional, referensi) dari course_plan.json.
---

# Course 04 Text: Generate Lesson Text Module (`TIPE_TEXT`)

Mengerjakan unit **`TIPE_TEXT`** dari `<course_dir>/course_plan.json` secara terisolasi per unit agar hemat token.

## Prasyarat & Referensi Wajib
- `<course_dir>/course_plan.json` (hasil `course-03-split`) dan target `unit_id`.
- Baca [writing_standards.md](references/writing_standards.md) sebelum menulis (bahasa/EYD, anti-slang, callout BlockNote, LaTeX vertikal, larangan HTML, full URL).
- Baca [visual_standards.md](references/visual_standards.md) saat `illustration_pct > 0` atau unit butuh gambar (routing ECharts/diagram, `theme.json`, granularitas `full`/`per_item_icon`/`per_item_spot`, 4 tier ukuran, caption).
- Baca [grade_profiles.md](references/grade_profiles.md) untuk menyesuaikan porsi visual (`min_visuals`), panjang kalimat, dan gaya bahasa sesuai `grade_profile` (`SD`/`SMP`/`SMA`/`UMUM`).

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks 1 Unit
Jalankan helper berikut (ganti `<SKILL_DIR>` dengan path absolut folder skill ini):
```bash
# Opsional: lihat daftar antrean unit TIPE_TEXT yang masih planned
python3 <SKILL_DIR>/scripts/unit_helper.py list --course-dir "<course_dir>" --type TIPE_TEXT --status planned

# Ambil konteks 1 unit target
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `grade_profile`, `illustration_pct`, `scope_boundaries` (`included`/`excluded`), `fact_corrections`, `unit.params`, `unit.output_path`, dan `unit.source_citations`. *(Jika `illustration_pct == 0`, lewati pembuatan gambar dan fokuskan pada teks serta tabel Markdown GFM.)*

### Langkah 2: Baca Sumber Sesuai `line_range` & `focus_sections`
1. Baca hanya rentang `line_range` dan `focus_sections` pada tiap entri `unit.source_citations`.
2. Gunakan sumber sebagai jangkar fakta utama; perjelas dengan analogi dan contoh nyata yang sesuai `target_level` sambil mematuhi `fact_corrections` dan `scope_boundaries.excluded`. (Bila ada celah topik inti yang besar, sarankan loop balik ke `course-01-collect`.)

### Langkah 3: Tulis Modul Materi ke `<course_dir>/<unit.output_path>`
Susun modul sesuai [writing_standards.md](references/writing_standards.md) dengan struktur:
1. **Header & Tujuan Belajar:** Judul (`# ...`), keterangan singkat `target_level`, dan 2–3 poin tujuan belajar.
2. **Pengantar Singkat:** Pertanyaan pemantik atau contoh nyata dekat dengan siswa (sisipkan 1–2 foto nyata berlisensi bebas yang relevan di awal bab bila tersedia di `sources` / `visual_standards.md`, lengkap dengan caption `*Gambar: ... (Sumber: [Nama/Wikimedia Commons](<URL halaman penuh>))*` dan entri di `## Referensi`).
3. **Pembahasan Materi:** Sub-judul rapi (`##`, `###`), penekanan `**istilah**`, callout BlockNote bila relevan, tabel GFM Markdown bila `params.include_table == true`, dan visual bermakna sesuai [visual_standards.md](references/visual_standards.md) (bila `illustration_pct > 0`).
4. **Rangkuman** *(wajib bila `params.include_summary == true`)*: 3–5 poin inti ringkas.
5. **Referensi** *(wajib bila `params.include_references != false`)*: Daftar `[Judul Sumber](URL)` persis dari `unit.source_citations` (wajib full URL halaman, bukan hanya domain) tanpa mengarang atau mengubah URL.

### Langkah 4: Tandai Status Selesai & Catat Provenance
Sertakan estimasi komposisi sumber unit (`--local-pct`, `--web-pct`, `--ai-pct` dengan total `100`) agar ringkasan akhir course akurat:
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done --local-pct 60 --web-pct 20 --ai-pct 20
```
Tampilkan daftar file output yang sudah dibuat beserta catatan bila ada unit yang perlu dicek ulang.
