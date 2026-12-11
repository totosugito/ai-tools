---
name: course-02-outline
description: Merangkum bahan lokal dan referensi web yang sudah lolos kurasi (course-01-collect) menjadi struktur silabus course (outline.json dan outline.md) sebelum dipecah menjadi unit bertipe. Gunakan setelah sumber dikurasi atau saat merevisi susunan bab/sub-bab course.
---

# Course 02: Synthesize Course Outline

Skill ini menjalankan **Tahap 2** dari pipeline pembuatan course: menyusun bahan ajar yang **sudah lolos kurasi** menjadi struktur course (`outline.json` dan `outline.md`). Skill ini belum memecah konten menjadi `TIPE_TEXT` / `TIPE_VIDEO` / `TIPE_SOAL` agar cakupan dan susunan bab dapat direview terlebih dahulu.

## Prasyarat Input
- Folder course (`<course_dir>`) yang berisi `sources_manifest.json` (hasil dari `course-01-collect`) dan/atau bahan lokal di `sources/local/`.

## Aturan Kurasi Ketat
1. **Hanya baca sumber berstatus `"approved"`** di `sources_manifest.json` (serta file lokal di `sources/local/` jika tercatat disetujui).
2. **Dilarang keras** menggunakan sumber berstatus `"rejected"`.
3. Jika masih ada sumber berstatus `"pending_review"` dan belum ada keputusan kurasi dari user, **berhenti dan minta user mengkurasi `sources_review.md` terlebih dahulu** (kecuali user secara eksplisit menyatakan semua sumber yang ada sudah boleh dipakai).

---

## Alur Kerja

### Langkah 1: Baca & Petakan Bahan Terkurasi
1. Baca `<course_dir>/sources_manifest.json`.
2. Baca file-file sumber yang berstatus `"approved"` (mulai dari sumber lokal sebagai pegangan utama jika ada, lalu sumber web).
3. **Jangkar Kurikulum Lokal & Batas Kedalaman Sumber Luar:**
   - Jika terdapat bahan lokal sesuai kurikulum (buku ajar/modul sekolah), posisikan sebagai **jangkar cakupan utama**: referensi web hanya boleh melengkapi penjelasan di dalam `scope_boundaries.included` dan **tidak boleh** menambah bab/sub-bab di luar jenjang buku lokal.
   - Untuk sumber web berstatus `grade_fit: "mixed_general"` atau `"too_advanced"` (mis. artikel Wikipedia), patuhi `allowed_depth` dan pangkas bagian jenjang atas memakai `line_range` & `focus_sections`.
4. Catat:
   - **Jenjang / target audiens** yang paling konsisten dengan bahan.
   - **Batas cakupan (`scope_boundaries`)**: konsep apa yang wajib masuk (`included`) dan konsep/topik jenjang di atasnya yang sengaja tidak dibahas (`excluded`) agar tidak melebar.

### Langkah 2: Susun Struktur Course (`outline.json` & `outline.md`)
1. Rancang struktur course sesuai skema di [outline_schema.json](references/outline_schema.json):
   - Tentukan `course_title`, `topic`, `target_level`, **`grade_profile`** (`"SD"` | `"SMP"` | `"SMA"` | `"UMUM"`), **`illustration_pct`** (`0–100`, salin langsung dari `sources_manifest.json` jika sudah ditetapkan pada Langkah 0 `course-01-collect`), `scope_boundaries`, dan `learning_objectives`.
   - Bagi menjadi `chapters` berurutan (`ch_01`, `ch_02`, ...) dan `sub_chapters` (`ch_01_sub_01`, ...).
   - Untuk setiap sub-bab, cantumkan:
     - `title` dan `slug` (pakai prefix angka atau slug bersih untuk konsistensi folder nanti, mis. `01_pengenalan`).
     - `learning_objective`: kemampuan yang dicapai setelah mempelajari sub-bab ini.
     - `key_points`: poin konsep inti yang **tervalidasi oleh sumber** (bukan mengarang di luar cakupan).
     - `source_refs`: daftar `file_path` relatif terhadap `<course_dir>` yang benar-benar relevan untuk sub-bab ini.
     - `source_citations`: daftar metadata sitasi (`id`, `title`, `url`, `file_path`, plus opsional `line_range` dan `focus_sections` untuk file besar seperti Wikipedia agar tahap berikutnya cukup membaca bagian relevan tanpa boros token) yang disalin langsung dari `sources_manifest.json`.
     - `coverage_status`: `"sufficient"` jika bahan sumber sudah memadai untuk membuat konten sesuai jenjang target, atau `"needs_more_sources"` jika informasi penting masih kurang/terlalu dangkal.
     - `missing_topics` *(opsional, wajib diisi jika `coverage_status == "needs_more_sources"`)*: daftar poin/topik spesifik yang bahannya masih kurang agar mudah dicari ulang.
     - `coverage_note`: catatan kecukupan materi atau batasan kedalaman untuk tahap penulisan konten nanti.
2. **Aturan Kelengkapan Bahan (Loop Balik ke `course-01-collect`)**:
   - Jika ada bab atau sub-bab yang `coverage_status`-nya `"needs_more_sources"` (informasi kurang lengkap atau tidak ada `source_refs` yang memadai), **jangan memaksakan mengisi materi dari asumsi/ingatan semata**.
   - Catat secara eksplisit di `outline.md` pada bagian **Celah Sumber / Perlu Tambah Bahan**, lalu tawarkan atau jalankan ulang **Step 1 (`course-01-collect`)** khusus untuk sub-bab/topik di `missing_topics` tersebut. Setelah sumber baru dikurasi (`approved`), perbarui `outline.json` (`source_refs` & `coverage_status`).
3. Validasi struktur JSON dengan menjalankan script validator (ganti `<SKILL_DIR>` dengan path absolut skill ini):
   ```bash
   python3 <SKILL_DIR>/scripts/validate_outline.py --course-dir "<course_dir>"
   ```

### Langkah 3: Simpan Output & Review User
1. Simpan `<course_dir>/outline.json`.
2. Buat `<course_dir>/outline.md` berisi ringkasan yang mudah dibaca:
   - Judul, jenjang (`grade_profile` & target `illustration_pct`), batas cakupan (`Termasuk` vs `Tidak Termasuk`).
   - Daftar Bab → Sub-Bab → Poin Inti → Sumber yang dipakai.
3. **Berhenti dan tampilkan ringkasan `outline.md`** ke user. Tanyakan apakah struktur bab/sub-bab dan cakupannya sudah pas sebelum lanjut ke tahap pemecahan tipe konten (`course-03-split`).
