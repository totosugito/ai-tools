---
name: course-05-finalize
description: Memvalidasi seluruh konten hasil course-04-* (teks, soal, video storyboard, gambar, referensi) dan menyusun halaman utama course (README.md) berisi gambar cover, ringkasan course, tujuan pembelajaran, serta daftar isi berurutan.
---

# Course 05 Finalize: Validate Content, Add Cover/Summary & Build Course Index

Skill ini menjalankan **Tahap 5 (Penutup)** setelah unit-unit di `course_plan.json` selesai dibuat oleh `course-04-*`.

## Prasyarat Input
- `<course_dir>/course_plan.json` (dan `<course_dir>/outline.json`).
- File konten di `<course_dir>/content/`.

---

## Alur Kerja

### Langkah 1: Validasi Kualitas & Kelengkapan Seluruh Unit
Jalankan script validator konten (ganti `<SKILL_DIR>` dengan path absolut folder skill ini):
```bash
python3 <SKILL_DIR>/scripts/validate_content.py --course-dir "<course_dir>" --strict-db
```
*(Gunakan tanpa `--strict-db` bila memvalidasi arsip kursus format lama sebelum migrasi bank soal DB.)*

Validator akan memeriksa:
- Semua unit berstatus `"done"` memiliki file output yang valid di disk.
- Kepatuhan **standar global penulisan** & **profil jenjang (`grade_profiles.md`)**: bebas tag HTML mentah (`<table>`/`<div>`), bebas slang mekanis (*"dicoret"*, *"masuk ke perut"*), bebas sapaan klise, **wajib full URL halaman** pada referensi/sumber gambar (bukan domain utama saja), cek kesesuaian jenjang (`target_level`, panjang kalimat, jumlah visual `SD`, & `scope_boundaries.excluded`), serta tidak ada rantai persamaan `=` horizontal, nested `\begin{aligned}`, atau `\quad \text{...}` di dalam `$$...$$`.
- Untuk `TIPE_SOAL` siap-DB (`questions_dir/pool/q*.md`): jumlah pool `>= 5` dan cocok dengan `params.exercise_count`, tipe auto-grading valid (`multiple_choice`, `multiple_select`, `statement_reasoning`, tanpa `essay`), jumlah opsi dan format `Benar`/`Salah` valid, anti-duplikat stem soal, validasi `variableFormulas` (tanpa ternary/`Math.`, tanpa placeholder tak terdefinisi, tanpa `_{{var}}`, tanpa `{{...}}` di `> **Tip:**`), tidak bocor huruf opsi di pembahasan, stimulus gambar tidak diulang di `## Pembahasan`, validasi `examples.md`, serta sinkron dengan file Markdown terkompilasi berformat berurutan (`### Soal N` → `#### Kunci Jawaban` → `#### Pembahasan: ...`).
- Keberadaan tabel GFM/rangkuman di `TIPE_TEXT` sesuai `params`, storyboard di `TIPE_VIDEO` (`>= 2` baris beat), serta `## Referensi` beserta URL dari `source_citations`.
- Keberadaan file gambar lokal yang ditautkan (`![alt deskriptif](images/...)` maupun `../../../images/...`), lebar minimal `>= 400 px` (dikecualikan untuk ikon tabel `icon_*`/`ikon_*` yang dibatasi `<= 128 px` / `<= 40 KB` dengan default `<= 48 px`), peringatan jika ukuran/dimensi melebihi batas proporsional tier, **baris kosong pemisah** sebelum caption (tidak wajib untuk ikon inline di sel tabel), serta caption informatif yang menjelaskan isi gambar + asal pembuatannya (AI, ECharts, atau `[Sumber](URL)`).

Jika masih ada error atau unit `"planned"`, perbaiki unit bersangkutan menggunakan `course-04-*` terlebih dahulu.

### Langkah 2: Siapkan Gambar Cover & Ringkasan Course
1. Periksa `illustration_pct` di `course_plan.json` (jika `0`, lewati pembuatan cover/banner gambar) dan cek apakah sudah ada gambar cover di `<course_dir>/content/images/` (mis. `cover_<slug>.png`).
   - Jika belum ada (dan `illustration_pct > 0`), buat gambar cover edukatif bebas watermark (mis. via subagent `image-generator` atau skill `school-illustration-2d`, atau gunakan gambar berlisensi bebas) dan simpan ke `<course_dir>/content/images/cover_<slug>.png`.
   - **Jika cover atau gambar di modul diambil dari sumber luar**, wajib sertakan link referensinya (`--cover-source "<URL>"` atau `cover_source_url` di `course_plan.json`, serta `*Sumber gambar: ...*` + entri di `## Referensi`).
2. Siapkan ringkasan eksekutif course (`--summary`, `--summary-file`, atau `course_summary` di `course_plan.json`/`outline.json`) yang menjelaskan gambaran besar isi course dalam 1–2 paragraf ramah pembaca.
3. **Kompresi & Optimasi Gambar Berbasis Tier untuk Web/HP (0 token LLM):**
   Jalankan script optimasi untuk mengecilkan PNG & JPEG sesuai **4 tier** kepadatan konten (`icon <= 48 px` default / maks `128 px` untuk `icon_*`/`ikon_*`, `compact <= 640 px` untuk `*_simple_*`/`*_mini_*`/`*_soal_*`, `medium <= 840 px` default, `wide <= 1120 px` untuk `cover_*`/`peta_materi*` — atau override di `content/charts/image_sizes.json`) + kompresi PNG (`pngquant`) & JPEG progressive (`quality=82`, otomatis fallback ke ImageMagick/`ffmpeg` bila `Pillow` belum terpasang):
   ```bash
   python3 <SKILL_DIR>/scripts/optimize_images.py --course-dir "<course_dir>"
   ```

### Langkah 3: Bangun Halaman Pelajar (`README.md`) & Laporan Course (`COURSE_REPORT.md`)
Jalankan script pembuat indeks (0 token LLM):
```bash
python3 <SKILL_DIR>/scripts/build_index.py --course-dir "<course_dir>" \
  [--cover "<path_cover>"] [--cover-source "<URL_atau_kredit>"] \
  [--summary-file "<path_ringkasan.md>"]
```
Script ini akan menghasilkan dua berkas terpisah agar tampilan pelajar tetap bersih:
1. **`<course_dir>/README.md` (Halaman Pelajar):**
   - Judul Course & Jenjang
   - Gambar Cover Course (bila tersedia di `content/images/cover_*`)
   - Pengantar & **Peta Materi** (otomatis menyertakan `content/images/peta_materi*` bila tersedia)
   - Tujuan Belajar (*Yang Akan Kamu Pelajari*)
   - Daftar Isi lengkap per Bab → Sub-Bab
   - **Cara Belajar** (otomatis untuk profil `SD`/`SMP`) + tautan ke `COURSE_REPORT.md`
2. **`<course_dir>/COURSE_REPORT.md` (Laporan Kurikulum, Provenance & QA):**
   - `grade_profile`, komposisi modul (`TIPE_*`), dan **Batas Cakupan (`scope_boundaries`)**
   - **Ringkasan Sumber Materi & Aset Visual** (tabel persentase Lokal vs Ref. Web vs AI untuk materi & gambar per bab serta total course)
   - Status tiap unit & daftar lengkap `## Referensi`.

### Langkah 4 (Opsional): Export & Validasi BlockNote JSON untuk DB
Jika skill eksternal `exam-blocknote-converter` terpasang dan soal akan langsung diimpor ke database LMS, konversi dan validasi seluruh subfolder `pool/` pada `<course_dir>/content/soal/`:
```bash
python3 <EXAM_BLOCKNOTE_DIR>/scripts/build_blocknote_json.py --input "<course_dir>/content/soal"
python3 <EXAM_BLOCKNOTE_DIR>/scripts/validate_questions.py --input "<course_dir>/content/soal"
```
*(Jika `exam-blocknote-converter` tidak terpasang, cukup pastikan Langkah 1 `--strict-db` lolos 0 error sehingga seluruh `pool/q*.md` sudah siap dikonversi kapan saja.)*
