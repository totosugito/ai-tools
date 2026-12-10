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
python3 <SKILL_DIR>/scripts/validate_content.py --course-dir "<course_dir>"
```
Validator akan memeriksa:
- Semua unit berstatus `"done"` memiliki file output yang valid di disk.
- Kecocokan jumlah contoh soal, latihan soal, dan kunci jawaban di `TIPE_SOAL` terhadap `params`.
- Keberadaan tabel/rangkuman di `TIPE_TEXT` sesuai `params`.
- Keberadaan storyboard di `TIPE_VIDEO` dan `## Referensi` beserta URL dari `source_citations` di seluruh unit.
- Keberadaan file gambar lokal yang ditautkan (`![alt](images/...)`) agar tidak ada link rusak.

Jika masih ada error atau unit `"planned"`, perbaiki unit bersangkutan menggunakan `course-04-*` terlebih dahulu.

### Langkah 2: Siapkan Gambar Cover & Ringkasan Course
1. Periksa apakah sudah ada gambar cover di `<course_dir>/content/images/` (mis. `cover_<slug>.png`).
   - Jika belum ada, buat gambar cover edukatif bebas watermark (mis. via subagent `image-generator` atau skill `school-illustration-2d`, atau gunakan gambar berlisensi bebas) dan simpan ke `<course_dir>/content/images/cover_<slug>.png`.
   - **Jika cover atau gambar di modul diambil dari sumber luar**, wajib sertakan link referensinya (`--cover-source "<URL>"` atau `cover_source_url` di `course_plan.json`, serta `*Sumber gambar: ...*` + entri di `## Referensi`).
2. Siapkan ringkasan eksekutif course (`--summary-file` atau parameter ringkasan di `outline.json`) yang menjelaskan gambaran besar isi course dalam 1–2 paragraf ramah pembaca.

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
