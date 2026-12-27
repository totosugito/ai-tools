---
name: course-export-html
description: Ekspor manual folder course Markdown (hasil pipeline course-01..05) menjadi 1 folder course web HTML statis bergaya Coursera memakai Tailwind CSS, KaTeX, navigasi silabus, dan kuis interaktif. Hanya dijalankan saat diminta secara manual.
---

# Course Export HTML (Manual Static Web Course Builder)

Mengubah 1 folder course Markdown yang sudah selesai (`course_plan.json`, `outline.json`, `README.md`, `content/*.md`, `content/soal/*/pool/q*.md`, `content/images/*`, dan `content/charts/theme.json`) menjadi **1 folder course HTML statis produksi** bergaya Coursera dengan **Tailwind CSS**, **KaTeX**, pelacakan progres `localStorage`, dan **latihan soal interaktif** (`variableFormulas` auto-grading + variasi angka).

> **Catatan Pemakaian:** Skill ini berdiri sendiri (*standalone*) dan **tidak** dijalankan otomatis di dalam pipeline `course-01` s.d. `course-05`. Jalankan hanya secara manual ketika user meminta hasil Markdown diubah ke versi web HTML.

---

## Fitur Output (`<out_dir>/`)
1. **Tanpa Duplikasi Gambar (*Shared Source Assets*):** Secara default HTML merujuk langsung ke gambar sumber di `<course_dir>/content/images/` melalui path relatif (`../content/images/` dan `../../content/images/`), sehingga tidak menduplikasi file gambar. KaTeX CSS/JS/font (bila tersedia lokal) disalin ke `<out_dir>/assets/katex/` bersama fallback `<out_dir>/assets/styles.css` agar berjalan mulus lewat server lokal maupun `file://`. (Gunakan flag `--bundle-images` hanya bila ingin salinan mandiri untuk upload terpisah.)
2. **Halaman Katalog Awal (`index.html`) $\rightarrow$ Info Course (`course.html`):** Halaman depan menampilkan banner gradien, kartu course berilustrasi sampul, progres belajar (`localStorage`), dan peta modul yang bila diklik membuka `course.html` (tujuan belajar bernomor, akordeon silabus per Bab $\rightarrow$ Sub-Bab, cakupan materi, serta tautan `report.html`).
3. **Course Player Bernuansa Pelajar (`units/<unit_id>.html`):** Bagian *Tujuan Belajar*, *Contoh Penerapan/Soal*, *Info/Peringatan/Tip/Rumus*, *Rangkuman*, dan *Referensi* otomatis diperkaya dengan kartu visual & ikon SVG inline (bekerja penuh online maupun offline), ditambah mode `TIPE_SOAL` interaktif 2 tab.

---

## Cara Menjalankan (0 Token LLM)

```bash
python3 <SKILL_DIR>/scripts/build_html_course.py \
  --course-dir "<course_dir>" \
  [--out-dir "<course_dir>/html"]
```

### Parameter CLI
- `--course-dir`: *(Wajib)* Path folder course Markdown yang berisi `course_plan.json` & `content/`.
- `--out-dir`: *(Opsional)* Folder tujuan HTML course; default ke `<course_dir>/html/`.
- `--bundle-images`: *(Opsional)* Salin gambar ke `<out_dir>/assets/images/` jika folder HTML hendak di-upload terpisah tanpa `content/images/`.
- `--no-bundle-katex`: *(Opsional)* Gunakan link CDN KaTeX saja tanpa menyalin berkas KaTeX lokal ke `assets/katex/`.

### Uji Pratinjau Lokal
Buka `<out_dir>/index.html` langsung via browser (`file://`), atau jalankan server statis dari `<course_dir>` agar path relatif `../content/images/` terbaca:
```bash
python3 -m http.server 8080 --directory "<course_dir>"
# lalu buka http://localhost:8080/html/
```
