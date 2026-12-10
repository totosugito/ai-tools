---
name: course-04-soal
description: Mengisi unit bertipe TIPE_SOAL dari course_plan.json menjadi modul contoh soal + pembahasan dan latihan soal + kunci jawaban sesuai jenjang target. Gunakan setelah course_plan.json siap untuk membuat soal per sub-bab secara terisolasi dan tergrounding sumber.
---

# Course 04 Soal: Generate Examples & Exercises (`TIPE_SOAL`)

Skill ini mengerjakan unit bertipe **`TIPE_SOAL`** dari `<course_dir>/course_plan.json` secara terisolasi per unit untuk menghasilkan contoh soal beserta pembahasan dan latihan soal beserta kunci jawabannya.

## Prasyarat Input
- `<course_dir>/course_plan.json` (hasil dari `course-03-split`).
- Target `unit_id` bertipe `TIPE_SOAL`.

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks Unit Target
Jalankan helper untuk membaca konteks kursus + 1 unit target:
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `scope_boundaries`, `fact_corrections`, serta `unit.params` (`example_count`, `exercise_count`, `question_types`, `difficulty`, `include_solutions`).

### Langkah 2: Baca Sumber Sesuai `line_range`
1. Baca referensi pada `unit.source_citations` dengan mematuhi `line_range` dan `focus_sections`.
2. Jika ada materi `TIPE_TEXT` pada sub-bab yang sama yang sudah berstatus `"done"` di `<course_dir>/content/...`, boleh dibaca singkat agar istilah & penekanan contoh soal selaras dengan materi ajar.
3. Gunakan sumber sebagai landasan fakta, namun **soal tidak harus persis/tertulis di file sumber**: Anda bebas dan didorong untuk merancang studi kasus baru, contoh sehari-hari yang relevan, serta pengecoh pilihan ganda secara kreatif dengan kemampuan AI—selama konsepnya akurat secara ilmiah, sesuai `target_level`, dan **tidak menanyakan materi di `scope_boundaries.excluded`**.

### Langkah 3: Tulis Modul Soal ke `<course_dir>/<unit.output_path>`
Susun dokumen dengan struktur jelas agar siswa dapat berlatih mandiri tanpa langsung melihat kunci jawaban:

1. **Header & Petunjuk Singkat**
   - Judul (`# ...`), jenjang, dan petunjuk pengerjaan singkat.
2. **Bagian A: Contoh Soal dan Pembahasan**
   - Buat tepat sejumlah `params.example_count` soal.
   - Setiap contoh soal disertai **Pembahasan Langkah demi Langkah** yang menjelaskan alasan jawaban benar dan mengapa pilihan lain salah (bila relevan).
3. **Bagian B: Latihan Soal Mandiri**
   - Buat tepat sejumlah `params.exercise_count` soal menggunakan variasi tipe di `params.question_types` (mis. `pilihan_ganda`, `isian`, `menjodohkan`, `uraian_singkat`).
   - Untuk soal `pilihan_ganda` tingkat SMP/SD gunakan opsi `A`, `B`, `C`, `D` yang sejajar (`- A. ...`), dan `A`–`E` untuk SMA, dengan pengecoh yang masuk akal (berangkat dari miskonsepsi umum siswa, bukan opsi asal-asalan).
   - **Standar Format & Gambar**: ikuti standar notasi yang sama dengan `course-04-text` (Unicode untuk rumus kimia sederhana `CO₂`/`H₂O`, atau `$...$` / `$$...$$` untuk matematika/persamaan; cetak miring untuk nama ilmiah). Bila soal membutuhkan stimulus gambar, simpan di `<course_dir>/content/images/` dan tautkan dengan `![alt](images/<file>)`; **jika gambar diambil dari luar, wajib cantumkan link sumber aslinya** di caption gambar dan di `## Referensi`.
   - **Jangan meletakkan kunci jawaban di sebelah soal latihan.**
4. **Bagian C: Kunci Jawaban dan Pembahasan** *(wajib bila `params.include_solutions != false`)*
   - Letakkan terpisah di bagian bawah dokumen dengan kunci jawaban jelas + penjelasan singkat 1–3 kalimat per nomor.
5. **Referensi**
   - Cantumkan daftar sumber `[Judul Sumber](URL)` dari `unit.source_citations`.

*(Catatan opsional: jika di kemudian hari soal perlu diekspor/diperluas ke format bank soal satu-file-per-soal `ori/new_qXX.md`, gunakan skill `exam-question-extender` terhadap soal yang sudah dibuat ini.)*

### Langkah 4: Tandai Status Selesai
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
```
