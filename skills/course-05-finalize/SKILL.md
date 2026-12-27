---
name: course-05-finalize
description: Validasi akhir seluruh unit course-04-*, optimasi gambar 4 tier, dan bangun README.md pelajar + COURSE_REPORT.md.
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

Validator (`validate_content.py --strict-db`) memeriksa secara otomatis: kelengkapan unit `"done"`, kepatuhan `writing_standards.md`, `visual_standards.md` (gambar lokal/ikon tabel, full URL, tier ukuran), `grade_profiles.md`, kontrak bank soal DB & evaluasi aritmetika `variableFormulas` ([db_question_spec.md](../course-04-soal/references/db_question_spec.md)), serta tabel/rangkuman/storyboard/`## Referensi`.

Jika masih ada error atau unit `"planned"`, perbaiki unit bersangkutan menggunakan `course-04-*` terlebih dahulu.

### Langkah 2: Siapkan Gambar Cover & Ringkasan Course
1. Periksa `illustration_pct` di `course_plan.json` (jika `0`, lewati pembuatan cover/banner gambar) dan cek apakah sudah ada gambar cover di `<course_dir>/content/images/` (mis. `cover_<slug>.png`).
   - Jika belum ada (dan `illustration_pct > 0`), buat gambar cover edukatif bebas watermark (mis. via skill `school-illustrator` / subagent `image-generator`, atau gunakan gambar berlisensi bebas) dan simpan ke `<course_dir>/content/images/cover_<slug>.png`.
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

---

### Langkah 4: Independent Subagent QA Review (2 Lapis)
Setelah validasi skrip dan `build_index.py` lulus, panggil **subagent dengan konteks segar** (`invoke_subagent` dengan `TypeName: "research"` atau `"self"`, `Model: "inherit"` atau `"pro"` untuk penalaran lebih ketat) untuk mengaudit kualitas konten dan visual dari sudut pandang siswa jenjang `grade_profile`:

1. **Lapis 1 — Pedagogical & Language Critic:**
   - Baca seluruh modul di `<course_dir>/content/*.md` dan bank soal di `<course_dir>/content/soal/*/pool/q*.md`.
   - Periksa kepatuhan terhadap [writing_standards.md](../_shared/writing_standards.md) & [grade_profiles.md](../_shared/grade_profiles.md): apakah alur *Konkret → Visual → Abstrak* terasa alami, tidak ada loncatan logika, bahasa seperti guru di kelas (tidak kaku/terjemahan), serta pembahasan soal mudah diikuti siswa dengan kecepatan belajar beragam.
2. **Lapis 2 — Multimodal Visual QA:**
   - Baca langsung setiap gambar di `<course_dir>/content/images/` menggunakan `read_file` dan bandingkan dengan paragraf/soal yang menautkannya.
   - Pastikan tidak ada teks terpotong, typo, label/angka keliru, kontras buruk, atau ilustrasi yang tidak sesuai konteks cerita.
3. **Laporan & Perbaikan (`QA_REVIEW.md`):**
   - Simpan hasil audit ke `<course_dir>/QA_REVIEW.md` dengan status **`PASS`** atau **`NEEDS_FIX`** per unit/gambar (beserta alasan spesifiknya).
   - Jika ada item berstatus `NEEDS_FIX`, perbaiki hanya unit/gambar terkait, lalu jalankan ulang `validate_content.py --strict-db`, `optimize_images.py` (jika ada gambar diubah), dan `build_index.py`.
