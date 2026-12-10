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
   - Bila merujuk gambar lokal dari `sources/web/articles/images/`, pastikan file gambarnya ada dan salin/tautkan hanya gambar yang relevan (jangan menyertakan gambar iklan/ikon kecil).
4. **Rangkuman** *(wajib bila `params.include_summary == true`)*
   - 3–5 poin inti yang mudah dihafalkan siswa.
5. **Referensi** *(wajib bila `params.include_references != false`)*
   - Cantumkan daftar sumber rujukan dalam format `[Judul Sumber](URL)` menggunakan data asli dari `unit.source_citations`. **Dilarang mengarang atau mengubah URL.**

### Langkah 4: Tandai Status Selesai
Setelah file berhasil ditulis dan diperiksa kesesuaiannya terhadap `brief` & `scope_boundaries`, perbarui status unit:
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
```
Jika mengerjakan beberapa unit sekaligus, tampilkan daftar file output yang sudah dibuat beserta catatan bila ada unit yang perlu dicek ulang.
