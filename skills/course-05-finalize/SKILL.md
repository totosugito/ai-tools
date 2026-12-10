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
- Kepatuhan **standar global penulisan**: bebas tag HTML mentah (`<table>`/`<div>`), bebas slang mekanis (*"dicoret"*, *"masuk ke perut"*), dan tidak ada rantai persamaan `=` horizontal di dalam `$$...$$`.
- Untuk `TIPE_SOAL` siap-DB (`questions_dir/pool/q*.md`): jumlah pool `>= 5` dan cocok dengan `params.exercise_count`, tipe auto-grading valid (`multiple_choice`, `multiple_select`, `statement_reasoning`, tanpa `essay`), anti-duplikat stem soal, kelengkapan `variableFormulas`, tidak bocor huruf opsi di pembahasan, serta sinkron dengan file Markdown terkompilasi.
- Keberadaan tabel GFM/rangkuman di `TIPE_TEXT` sesuai `params`, storyboard di `TIPE_VIDEO`, serta `## Referensi` beserta URL dari `source_citations`.
- Keberadaan file gambar lokal yang ditautkan (`![alt deskriptif](images/...)` maupun `../../../images/...`), lebar minimal `>= 400 px`, **baris kosong pemisah** sebelum caption (agar teks tidak muncul di kanan gambar), serta caption informatif yang menjelaskan isi gambar + asal pembuatannya (AI, ECharts, atau `[Sumber](URL)`).

Jika masih ada error atau unit `"planned"`, perbaiki unit bersangkutan menggunakan `course-04-*` terlebih dahulu.

### Langkah 2: Siapkan Gambar Cover & Ringkasan Course
1. Periksa apakah sudah ada gambar cover di `<course_dir>/content/images/` (mis. `cover_<slug>.png`).
   - Jika belum ada, buat gambar cover edukatif bebas watermark (mis. via subagent `image-generator` atau skill `school-illustration-2d`, atau gunakan gambar berlisensi bebas) dan simpan ke `<course_dir>/content/images/cover_<slug>.png`.
   - **Jika cover atau gambar di modul diambil dari sumber luar**, wajib sertakan link referensinya (`--cover-source "<URL>"` atau `cover_source_url` di `course_plan.json`, serta `*Sumber gambar: ...*` + entri di `## Referensi`).
2. Siapkan ringkasan eksekutif course (`--summary-file` atau parameter ringkasan di `outline.json`) yang menjelaskan gambaran besar isi course dalam 1–2 paragraf ramah pembaca.
3. **Kompresi & Optimasi Gambar untuk Web/Desktop (0 token LLM):**
   Jalankan script optimasi untuk mengompres PNG ke palette 8-bit (`pngquant`) dan mengecilkan JPEG (`<= 1280 px`, `quality=82` progressive) di `<course_dir>/content/images/`:
   ```bash
   python3 <SKILL_DIR>/scripts/optimize_images.py --course-dir "<course_dir>"
   ```

### Langkah 3: Bangun Daftar Isi Utama (`<course_dir>/README.md`)
Jalankan script pembuat indeks (0 token LLM):
```bash
python3 <SKILL_DIR>/scripts/build_index.py --course-dir "<course_dir>"
```
Script ini akan menghasilkan `<course_dir>/README.md` yang memuat:
1. **Judul Course & Jenjang Target**
2. **Gambar Cover Course** (bila tersedia di `content/images/cover_*`)
3. **Ringkasan Course & Tujuan Pembelajaran**
4. **Batas Cakupan (`scope_boundaries`)**
5. **Daftar Isi Lengkap Berurutan** per Bab → Sub-Bab → link ke setiap file (`TEXT`, `VIDEO`, `SOAL`, serta Evaluasi Bab / Evaluasi Akhir Course).
