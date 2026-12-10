---
name: course-04-text
description: Mengisi unit bertipe TIPE_TEXT dari course_plan.json menjadi modul materi/rangkuman pelajaran Markdown terstruktur lengkap dengan tabel, ringkasan, dan daftar referensi. Gunakan setelah course_plan.json disetujui untuk mengerjakan satu unit atau satu bab TIPE_TEXT.
---

# Course 04 Text: Generate Lesson Text Module (`TIPE_TEXT`)

Skill ini mengerjakan unit bertipe **`TIPE_TEXT`** dari `<course_dir>/course_plan.json` secara terisolasi (per unit atau per bab) agar hemat token dan mudah direvisi per bagian.

## Prasyarat Input
- `<course_dir>/course_plan.json` (hasil dari `course-03-split`).
- Target `unit_id` (atau bab tertentu / semua unit `TIPE_TEXT` berstatus `"planned"`).

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks 1 Unit Saja (Hemat Token)
Jangan membaca keseluruhan `course_plan.json` atau `outline.json` secara mentah bila tidak perlu. Jalankan helper berikut (ganti `<SKILL_DIR>` dengan path absolut folder skill ini):
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan:
- `target_level`, `scope_boundaries.included` vs `scope_boundaries.excluded`, dan `fact_corrections`.
- `unit.title`, `unit.brief`, `unit.params`, `unit.output_path`, dan `unit.source_citations`.

### Langkah 2: Baca Sumber Sesuai `line_range` & `focus_sections`
1. Untuk setiap entri di `unit.source_citations` (atau `unit.source_files`):
   - Jika tersedia `line_range` (mis. `"1-85"`), **baca hanya rentang baris tersebut** beserta `focus_sections`-nya agar tidak membuang token pada artikel panjang.
   - Gunakan bahan sumber sebagai **jangkar fakta utama**. Anda **boleh melengkapi rangkuman, contoh kehidupan sehari-hari, analogi pedagogis, atau penjelasan tambahan** yang relevan dan akurat secara ilmiah bila sumber terasa kurang lengkap—selama tetap sesuai `target_level` dan `scope_boundaries` (kecuali jika ada celah topik inti yang sangat besar, barulah sarankan loop balik ke `course-01-collect`).
2. Terapkan semua `fact_corrections` dan pastikan materi **tidak melanggar `scope_boundaries.excluded`**.

### Langkah 3: Tulis Modul Materi ke `<course_dir>/<unit.output_path>`
Susun materi dalam Bahasa Indonesia yang jelas, runtut, dan sesuai `target_level` dengan struktur standar berikut:

1. **Header & Tujuan Belajar**
   - Judul unit (`# ...`) + keterangan singkat jenjang (`target_level`).
   - **Tujuan Pembelajaran**: 2–3 poin singkat yang ingin dicapai siswa.
2. **Pengantar Singkat**
   - Contoh nyata atau pertanyaan pemantik yang dekat dengan keseharian siswa.
3. **Pembahasan Materi**
   - Gunakan sub-judul (`##`, `###`), poin-poin rapi, dan penekanan istilah penting (`**istilah**`).
   - Jika `params.include_table == true`, sertakan **tabel perbandingan** yang jelas dan ringkas.
   - **Dukungan Gambar (`content/images/`)**:
     - Periksa gambar yang ada di `sources/web/articles/images/` **hanya sebagai referensi** — **jangan** memakai gambar beresolusi rendah/buram, berbahasa asing yang membingungkan, atau mengandung watermark/logo (mis. logo situs komersial).
     - Jika sub-bab membutuhkan ilustrasi visual dan gambar referensi tidak layak, carilah gambar berlisensi bebas/gratis atau generate ilustrasi bersih (mis. via subagent `image-generator` atau skill `school-illustration-2d`).
     - Simpan gambar terpilih ke `<course_dir>/content/images/<nama_jelas>.png` dan tautkan di Markdown sebagai `![alt deskriptif](images/<nama_jelas>.png)`.
     - **Wajib Atribusi Gambar Eksternal:** Jika gambar berasal dari sumber luar (baik dari `sources/web/articles/images/` maupun pencarian gambar berlisensi bebas di internet), **wajib tuliskan link sumber aslinya** pada caption di bawah gambar (`*Sumber gambar: [Nama/Sumber](URL)*`) serta cantumkan di bagian **`## Referensi`**. Jika gambar dibuat sendiri secara internal (`image-generator` / `school-illustration-2d`), cantumkan keterangan `*Ilustrasi internal*`.
4. **Standar Format Penulisan**
   - Rumus kimia sederhana di dalam teks naratif (seperti `CO₂`, `H₂O`, `O₂`) gunakan subscript Unicode agar tampil bersih di semua Markdown viewer tanpa plugin KaTeX; gunakan LaTeX (`$...$` / `$$...$$`) hanya jika ada persamaan matematika, pecahan, atau reaksi kimia yang memang membutuhkannya, dan pastikan konsisten dalam satu dokumen.
   - Gunakan penekanan `**istilah**` untuk konsep kunci dan `*Nama ilmiah*` bercetak miring untuk takson/spesies binomial.
5. **Rangkuman** *(wajib bila `params.include_summary == true`)*
   - 3–5 poin inti yang mudah dihafalkan siswa.
6. **Referensi** *(wajib bila `params.include_references != false`)*
   - Cantumkan daftar sumber rujukan dalam format `[Judul Sumber](URL)` menggunakan data asli dari `unit.source_citations`. **Dilarang mengarang atau mengubah URL.**

### Langkah 4: Tandai Status Selesai
Setelah file berhasil ditulis dan diperiksa kesesuaiannya terhadap `brief` & `scope_boundaries`, perbarui status unit:
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
```
Jika mengerjakan beberapa unit sekaligus, tampilkan daftar file output yang sudah dibuat beserta catatan bila ada unit yang perlu dicek ulang.
