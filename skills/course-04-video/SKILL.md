---
name: course-04-video
description: Mengisi unit bertipe TIPE_VIDEO dari course_plan.json menjadi naskah & storyboard video pembelajaran terstruktur lengkap dengan narasi, visual cue, dan daftar referensi. Dapat dilanjutkan ke school-video-illustrator jika ingin dirender menjadi MP4.
---

# Course 04 Video: Generate Video Script & Storyboard (`TIPE_VIDEO`)

Skill ini mengerjakan unit bertipe **`TIPE_VIDEO`** dari `<course_dir>/course_plan.json` secara terisolasi per unit. Secara default, output berupa **naskah dan storyboard Markdown** yang siap dipakai atau dirender, tanpa mengunduh video eksternal yang boros token.

## Prasyarat Input
- `<course_dir>/course_plan.json` (hasil dari `course-03-split`).
- Target `unit_id` bertipe `TIPE_VIDEO`.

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
   - Gunakan format penulisan standar (nama ilmiah bercetak miring, rumus kimia sederhana dengan Unicode atau `$...$` bila memang rumus matematika/persamaan).
3. **Daftar Kebutuhan Aset Visual**
   - Daftar singkat ikon/diagram/ilustrasi yang diperlukan untuk tiap beat.
4. **Referensi**
   - Cantumkan daftar sumber `[Judul Sumber](URL)` dari `unit.source_citations`.

### Langkah 4: Tandai Status Selesai (atau Lanjut Render MP4 Jika Diminta)
1. Perbarui status di `course_plan.json` & `course_plan.md`:
   ```bash
   python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
   ```
2. **Opsional Render MP4:** Jika user secara eksplisit meminta video ini langsung dirender menjadi file `.mp4`, gunakan hasil storyboard Markdown ini sebagai input ke skill `school-video-illustrator`.
