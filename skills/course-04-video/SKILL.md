---
name: course-04-video
description: Mengisi unit bertipe TIPE_VIDEO dari course_plan.json menjadi naskah & storyboard video pembelajaran terstruktur lengkap dengan narasi, visual cue, dan daftar referensi. Dapat dilanjutkan ke school-video-illustrator jika ingin dirender menjadi MP4.
---

# Course 04 Video: Generate Video Script & Storyboard (`TIPE_VIDEO`)

Skill ini mengerjakan unit bertipe **`TIPE_VIDEO`** dari `<course_dir>/course_plan.json` secara terisolasi per unit. Secara default, output berupa **naskah dan storyboard Markdown** yang siap dipakai atau dirender, tanpa mengunduh video eksternal yang boros token.

## Prasyarat Input
- `<course_dir>/course_plan.json` (hasil dari `course-03-split`).
- Target `unit_id` bertipe `TIPE_VIDEO`.
- **Standar Penulisan Global:** Baca [writing_standards.md](references/writing_standards.md) agar voiceover dan teks layar konsisten secara bahasa (EYD, ramah tanpa basa-basi pembuka klise, anti-slang mekanis), notasi ilmiah, dan visual.

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks Unit Target
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `scope_boundaries`, `fact_corrections`, serta `unit.params` (`target_duration_sec`, `visual_style`).

### Langkah 2: Baca Sumber Sesuai `line_range`
1. Baca referensi di `unit.source_citations` menggunakan `line_range` dan `focus_sections`.
2. Bila unit `TIPE_TEXT` pada sub-bab yang sama sudah berstatus `"done"`, boleh baca ringkasannya agar alur cerita video konsisten dengan materi teks.
3. Gunakan sumber sebagai jangkar fakta, sementara analogi pembuka (*hook*), contoh visual, dan rangkuman penutup dapat diperkaya oleh AI agar naskah lebih menarik—tetap patuhi `scope_boundaries` dan `fact_corrections`.

### Langkah 3: Tulis Naskah & Storyboard ke `<course_dir>/<unit.output_path>`
Susun naskah video yang ringkas, visual, dan nyaman didengar (bukan paragraf buku yang dibacakan mentah) dengan struktur berikut:

1. **Informasi Produksi & Ringkasan Desain**
   - Judul, jenjang target, `Status Produksi: Desain & Naskah (Text/Storyboard — belum dirender ke MP4)`, estimasi durasi (`params.target_duration_sec` detik), gaya visual (`params.visual_style`), dan **Ringkasan Desain & Konsep Isi** (alur gagasan utama video).
   - **Rekomendasi Engine Render (opsional untuk `school-video-illustrator`)**: mis. `2d-hierarchy-build` (pohon/tingkatan klasifikasi), `2d-versus-split` (perbandingan dua kelompok), `2d-callout-tour` (bagian-bagian struktur), atau `2d-whiteboard-teach`.
2. **Storyboard & Naskah per Segmen (Beat)**
   Sajikan dalam tabel atau blok berurutan dari pembuka (*hook*), inti konsep visual, contoh kontras/pengecoh, hingga ringkasan penutup:
   `| Beat | Waktu | Visual & Animasi di Layar | Narasi (Voiceover) | Teks Layar / Subtitle |`
   - Hitung estimasi waktu secara realistis (~2–2,5 kata Bahasa Indonesia per detik untuk voiceover yang nyaman).
   - **Standar Bahasa Global di Naskah & Teks Layar:** patuhi [writing_standards.md](references/writing_standards.md) — **dilarang** basa-basi klise (*"Halo adik-adik!"*) dan **dilarang** slang tidak ilmiah di voiceover (mis. jangan bilang *"angka 3 langsung dicoret"* atau *"masuk ke perut fungsi"*; pakai istilah matematis/ilmiah sederhana yang tetap tepat). Cetak miring nama ilmiah, gunakan Unicode `CO₂`/`H₂O` untuk rumus sederhana atau `$...$`/`$$...$$` untuk rumus matematika, dan dilarang HTML mentah.
3. **Daftar Kebutuhan Aset Visual**
   - Daftar singkat ikon/diagram/grafik/ilustrasi yang diperlukan untuk tiap beat.
   - Untuk beat yang memuat grafik fungsi, diagram Kartesius, geometri, atau data, rekomendasikan pembuatan aset berbasis **ECharts JSON (`render_echarts.cjs`)**; untuk ilustrasi proses/biologi/objek nyata gunakan `school-illustration-2d` / `image-generator`.
4. **Referensi**
   - Cantumkan daftar sumber `[Judul Sumber](URL)` dari `unit.source_citations`.

### Langkah 4: Tandai Status Selesai (atau Lanjut Render MP4 Jika Diminta)
1. Perbarui status di `course_plan.json` & `course_plan.md`:
   ```bash
   python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
   ```
2. **Opsional Render MP4:** Jika user secara eksplisit meminta video ini langsung dirender menjadi file `.mp4`, gunakan hasil storyboard Markdown ini sebagai input ke skill `school-video-illustrator`.
