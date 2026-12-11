---
name: course-03-split
description: Memecah struktur course yang sudah disetujui (outline.json dari course-02-outline) menjadi daftar unit bertipe seperti TIPE_TEXT, TIPE_VIDEO, dan TIPE_SOAL dalam course_plan.json. Gunakan setelah outline.json disetujui atau saat ingin mengubah komposisi tipe konten course.
---

# Course 03: Split Course into Typed Units

Skill ini menjalankan **Tahap 3** dari pipeline pembuatan course: mengubah `<course_dir>/outline.json` menjadi rencana kerja terperinci per unit konten (`course_plan.json` dan `course_plan.md`) agar tiap unit dapat dikerjakan secara terpisah dan hemat token oleh skill spesialis pada tahap selanjutnya.

## Prasyarat Input
- `<course_dir>/outline.json` yang sudah disetujui dari `course-02-outline`.

## Tipe Unit Standar
- `TIPE_TEXT`: Materi bacaan, penjelasan konsep, ringkasan, tabel perbandingan, atau catatan penting.
- `TIPE_VIDEO`: Konsep/skrip/aset video pembelajaran (dipakai bila sub-bab memang cocok dijelaskan secara visual atau diminta user).
- `TIPE_SOAL`: Contoh soal beserta pembahasan dan/atau latihan soal beserta kunci jawaban.
- Tipe tambahan lain (mis. `TIPE_ILUSTRASI`, `TIPE_KUIS`) boleh ditambahkan jika diminta user selama tetap konsisten di `course_plan.json`.

---

## Alur Kerja

### Langkah 1: Baca `outline.json`, Cek Kelengkapan Bahan, & Tentukan Strategi Pemecahan
1. Baca `<course_dir>/outline.json` (perhatikan `target_level`, `scope_boundaries`, `chapters`, `sub_chapters`, `source_refs`, dan `coverage_status` / `coverage_note`).
2. **Aturan Kelengkapan Bahan (Loop Balik ke `course-01-collect`)**:
   - Periksa apakah ada sub-bab dengan `coverage_status == "needs_more_sources"`, `source_refs` kosong, atau bahan sumbernya belum cukup untuk membuat unit yang direncanakan (mis. belum ada bahan untuk contoh/ciri detail).
   - Jika ada kekurangan bahan, **beri tahu user dengan daftar sub-bab & `missing_topics`-nya**, lalu tawarkan untuk menjalankan ulang **Step 1 (`course-01-collect`)** dan memperbarui `outline.json` terlebih dahulu sebelum unit tersebut diproduksi di tahap berikutnya.
3. Jika user memiliki preferensi komposisi (mis. *"setiap sub-bab harus punya teks dan latihan soal, tapi video cukup di bab ringkasan saja"* atau *"belum usah pakai video"*), ikuti preferensi tersebut.
4. Jika tidak ada preferensi khusus, terapkan heuristik pedagogis yang masuk akal:
   - Setiap sub-bab umumnya memiliki minimal 1 `TIPE_TEXT`.
   - Tambahkan `TIPE_SOAL` per sub-bab (untuk contoh + latihan pendek).
   - Tambahkan **Evaluasi Bab (`scope_level: "chapter"`)** bila satu bab memiliki beberapa sub-bab yang saling berkaitan, dan/atau **Evaluasi Akhir Course (`scope_level: "course"`)** untuk menguji pemahaman lintas bab/topik sekaligus.
   - Tambahkan `TIPE_VIDEO` hanya pada sub-bab yang benar-benar diuntungkan oleh visualisasi/animasi/alur proses, bukan memaksakan video di semua sub-bab jika tidak relevan.

### Langkah 2: Susun `course_plan.json`
Buat daftar unit sesuai skema [plan_schema.json](references/plan_schema.json) dan profil desain [grade_profiles.md](references/grade_profiles.md):
1. Di level root `course_plan.json`, salin `course_title`, `topic`, `target_level`, dan **`scope_boundaries`** (`included` dan `excluded`) dari `outline.json` (serta `fact_corrections` jika ada koreksi fakta antar-sumber), lalu tetapkan **`grade_profile`** (`"SD"` | `"SMP"` | `"SMA"` | `"UMUM"`) sesuai `target_level` dan **`illustration_pct`** (`0–100`, ambil dari `sources_manifest.json` jika ada atau pakai default `grade_profile`: `SD=75`, `SMP=50`, `SMA=35`, `UMUM=25`; tetap bisa diubah user kapan saja). Ini membuat `course_plan.json` bersifat *self-contained* sehingga tahap `course-04-*` tidak perlu membaca ulang `outline.json`.
2. Untuk setiap unit, tentukan:
   - `unit_id`: ID unik berurutan (mis. `u_01_01_01` untuk Bab 1, Sub-bab 1, Unit 1; `u_05_99_01` untuk Evaluasi Bab 5; `u_99_00_01` untuk Evaluasi Akhir Course).
   - `scope_level`: `"sub_chapter"` (default) | `"chapter"` | `"course"`.
   - `chapter_id`, `sub_chapter_id`, `order` (urutan unit dalam sub-bab; untuk evaluasi bab gunakan `sub_chapter_id: "<chapter_id>_eval"`, untuk evaluasi course gunakan `chapter_id: "ch_00"`, `sub_chapter_id: "course_eval"`).
   - `type`: `TIPE_TEXT` | `TIPE_VIDEO` | `TIPE_SOAL` (atau tipe kustom yang disepakati).
   - `title`: judul jelas untuk unit tersebut.
   - `brief`: instruksi spesifik tentang apa yang harus dibuat **dan batasan jenjang agar tetap di dalam `scope_boundaries.included` serta menjauhi `scope_boundaries.excluded`**.
   - `params`: parameter terstruktur sesuai tipe, misalnya:
     - `TIPE_TEXT`: `{"include_table": true, "include_summary": true, "tone": "edukatif", "min_visuals": 1, "include_callouts": true}` *(sesuaikan `min_visuals` dengan `illustration_pct` di `grade_profiles.md`; untuk default `grade_profile: "SD"` `75%`, set `min_visuals: 2` dan rencanakan 1 banner `peta_materi*` di `content/images/`)*
     - `TIPE_VIDEO`: `{"target_duration_sec": 90, "visual_style": "..."}`
     - `TIPE_SOAL`: `{"display_count": 5, "exercise_count": 8, "example_count": 2, "question_types": ["multiple_choice", "multiple_select", "statement_reasoning"], "difficulty_mix": {"easy": 3, "medium": 3, "hard": 2}, "visual_question_min": 1, "include_solutions": true}` *(sesuaikan `visual_question_min` dengan `illustration_pct` di `grade_profiles.md`; untuk default `grade_profile: "SD"` `75%`, set `visual_question_min: 2`)*
       - **Aturan Auto-Grading DB:** Gunakan **hanya** tipe soal yang dapat dinilai otomatis (`multiple_choice`, `multiple_select`, `statement_reasoning`). **Abaikan `essay` dan `isian` bebas** karena menyulitkan penghitungan skor otomatis.
       - **Aturan Kuota & Rotasi Soal:** Aplikasi menampilkan `display_count: 5` soal per sesi. Tetapkan `exercise_count` (ukuran pool bank soal) **minimal `5`**; targetkan **`8–10+`** pada sub-bab yang materinya kaya serta pada **Evaluasi Bab** / **Evaluasi Akhir Course** untuk rotasi soal. Untuk sub-bab yang sangat sempit dan berisiko duplikat bila dipaksakan 10, cukup gunakan `5–7` soal unik berkualitas tinggi.
   - `questions_dir` *(direkomendasikan untuk `TIPE_SOAL`)*: direktori penyimpanan file per-soal berformat DB (`db_question_spec.md`, kompatibel dengan `solution-format-spec`), misalnya `content/soal/<bab:02d>_<subbab:02d>` (berisi `pool/q01.md` ... `qNN.md` + opsional `examples.md`). Untuk Evaluasi Bab pakai `content/soal/<bab:02d>_99` dan Evaluasi Akhir Course pakai `content/soal/99_00`.
   - `source_files`: salinan `source_refs` dari sub-bab terkait (relatif terhadap `<course_dir>`).
   - `source_citations`: salinan metadata sitasi (`id`, `title`, `url`, `file_path`, termasuk `line_range` dan `focus_sections` bila ada) dari `outline.json` / `sources_manifest.json` agar setiap modul konten yang dihasilkan nanti mencantumkan daftar referensi sumber aslinya sekaligus hemat token saat membaca file besar.
   - `suggested_skill`: nama skill target yang nanti mengeksekusi (mis. `course-04-text`, `course-04-video`, `course-04-soal`).
   - `output_path`: path relatif deterministik di bawah `content/` dengan format **`content/<bab:02d>_<subbab:02d>_<TIPE>_<slug>.md`** (di mana `<TIPE>` adalah akhiran tipe seperti `TEXT`, `SOAL`, `VIDEO`; jika dalam 1 sub-bab ada lebih dari 1 unit bertipe sama, tambahkan nomor urut mis. `..._SOAL_02_<slug>.md`), contoh:
     - `content/01_01_TEXT_konsep_dan_sistem_5_kingdom.md`
     - `content/01_01_SOAL_konsep_dan_sistem_5_kingdom.md`
     - `content/01_01_VIDEO_konsep_dan_sistem_5_kingdom.md`
     - Evaluasi bab: `content/<bab:02d>_99_SOAL_evaluasi_bab_<bab>.md` (tersortir di akhir bab)
     - Evaluasi akhir course: `content/99_00_SOAL_evaluasi_akhir_course.md` (tersortir paling akhir)
   - `status`: `"planned"` (atau `"skipped"` bila user meminta menunda/mengabaikan tipe tertentu seperti video untuk sementara).
3. Validasi `course_plan.json` dengan menjalankan script validator (ganti `<SKILL_DIR>` dengan path absolut skill ini):
   ```bash
   python3 <SKILL_DIR>/scripts/validate_plan.py --course-dir "<course_dir>" --strict-db
   ```

### Langkah 3: Simpan Output & Review Komposisi
1. Simpan `<course_dir>/course_plan.json`.
2. Simpan `<course_dir>/course_plan.md` dalam bentuk tabel per bab (`Unit ID | Sub-Bab | Tipe | Judul | Output Path | Status`) beserta ringkasan jumlah unit per tipe (`TIPE_TEXT`, `TIPE_VIDEO`, `TIPE_SOAL`).
3. Tampilkan ringkasan `course_plan.md` ke user untuk dikonfirmasi atau disesuaikan sebelum lanjut ke skill pengisian konten (`course-04-*` / skill spesialis lainnya).
