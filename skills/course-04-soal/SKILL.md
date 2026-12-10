---
name: course-04-soal
description: Mengisi unit bertipe TIPE_SOAL dari course_plan.json menjadi bank soal DB-ready (auto-grading only, minimal 5 soal untuk rotasi) beserta pembahasan pedagogis dan modul Markdown terkompilasi. Gunakan setelah course_plan.json siap.
---

# Course 04 Soal: Generate DB-Ready Question Pool (`TIPE_SOAL`)

Skill ini mengerjakan unit bertipe **`TIPE_SOAL`** dari `<course_dir>/course_plan.json` secara terisolasi per unit. Soal ditulis dalam format **siap-DB** (`solution-format-spec` yang kompatibel dengan `exam-solution-generator` → `exam-blocknote-converter`), lalu dikompilasi menjadi modul Markdown siswa yang rapi.

## Prasyarat & Referensi Wajib
Sebelum membuat soal, baca:
1. [writing_standards.md](references/writing_standards.md) — Standar global bahasa (EYD, guru ramah tanpa basa-basi klise, anti-slang mekanis, LaTeX vertikal, larangan HTML, callout BlockNote, dan routing grafik/ilustrasi).
2. [db_question_spec.md](references/db_question_spec.md) — Spesifikasi format DB-ready per soal (`multiple_choice`, `multiple_select`, `statement_reasoning`, `variableFormulas`, aturan pembahasan tanpa huruf opsi).

---

## Alur Kerja (Per Unit)

### Langkah 1: Ambil Konteks Unit Target
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py get --course-dir "<course_dir>" --unit-id "<unit_id>"
```
Perhatikan `target_level`, `scope_boundaries`, `fact_corrections`, `unit.questions_dir` (default `content/soal/<bab>_<subbab>`), `unit.output_path`, dan `unit.params` (`display_count`, `exercise_count`, `example_count`, `question_types`, `difficulty_mix`, `visual_question_min`).

### Langkah 2: Baca Sumber Sesuai `line_range`
1. Baca referensi pada `unit.source_citations` sesuai `line_range` dan `focus_sections`.
2. Bila unit `TIPE_TEXT` pada sub-bab yang sama sudah berstatus `"done"`, baca singkat agar istilah & penekanan selaras.
3. Soal tidak harus menyalin contoh yang ada di artikel sumber—rancang studi kasus baru, pengecoh berbasis miskonsepsi umum siswa, dan visual yang relevan sambil tetap mematuhi `scope_boundaries.excluded`.

### Langkah 3: Tulis Bank Soal DB-Ready (`<questions_dir>/pool/q01.md` ... `qNN.md`)
1. **Tipe Auto-Grading Saja:** Hanya buat soal bertipe `multiple_choice`, `multiple_select`, atau `statement_reasoning` (**abaikan `essay` / isian bebas**).
2. **Kuota & Anti-Duplikat (Rotasi 5 dari Pool):**
   - Sistem menampilkan `display_count` (umumnya **5 soal**) secara acak. Buat **`exercise_count` minimal 5 soal** (target **8–10+ soal** jika materi sub-bab memadai serta untuk Evaluasi Bab/Akhir Course; jangan memaksakan 10 pada sub-bab sangat sempit hingga timbul soal duplikat).
   - Lakukan **Batch Duplicate Check**: pastikan tidak ada 2 soal dengan pola aljabar/pertanyaan dan alur penyelesaian identik.
3. **Anti-Monoton Visual & Grafik:**
   - Sertakan soal berbasis gambar/grafik/diagram/tabel GFM Markdown (sesuai `params.visual_question_min`, umumnya 20%–30% pool) agar tidak melulu teks.
   - Grafik fungsi/Kartesius/geometri/vektor **wajib** memakai ECharts JSON + `render_echarts.cjs` (bukan `<svg>` manual atau raster AI); diagram anatomi/bagian/struktur gunakan **`school-illustration-2d`** (`annotated-callout` dengan `quiz_mode: true`, atau `versus-split`/`cycle`/`custom-scene`) dan **pakai ulang tema course yang sama** (`<course_dir>/content/charts/theme.json` via `"theme_file": "theme.json"`, atau `"print_mode": true` jika diminta versi cetak hitam-putih); ilustrasi umum/foto gunakan `image-generator` / sumber berlisensi bebas ber-atribusi.
   - Simpan gambar di `<course_dir>/content/images/` dan tautkan dari `pool/qNN.md` memakai path relatif (`../../../images/<file>.png` dari `content/soal/<bab>_<subbab>/pool/`) dengan `alt` deskriptif dan caption lengkap di bawahnya (`*Gambar: <deskripsi isi gambar>.*` untuk grafik ECharts internal, atau sertai `(Diagram 2D internal; ilustrasi dasar dibuat dengan AI)` / `(Ilustrasi dibuat dengan AI)` / `(Sumber: [Nama](URL))` bila relevan—**jangan** hanya `*Ilustrasi internal*`). Gambar stimulus hanya berada di `## Soal` (tidak diulang di `## Pembahasan`).
4. **Parameterisasi (`variableFormulas`) & Pembahasan Pedagogis:**
   - Untuk soal hitungan, isi `variableFormulas` dengan minimal 5 set `variables` yang terverifikasi matematis serta `solutions` MathJS murni (tanpa ternary `? :` atau `Math.`); untuk soal konseptual murni set `variableFormulas: null`.
   - Ikuti standar pembahasan di [db_question_spec.md](references/db_question_spec.md): soal hitungan wajib struktur `**Diketahui:**` → `**Ditanya:**` → `**Konsep dan Rumus Dasar:**` → `**Langkah Penyelesaian:**` (`### 🔹 Langkah 1: ...`) + `## Pembahasan: Trik Cepat` bila ada trik sah; soal konseptual cukup pembahasan konseptual yang jelas + analisis pengecoh.
   - **DILARANG** menyebut huruf opsi (`"opsi A"`, `"jawaban D"`) di `## Pembahasan` karena sistem mengacak opsi.
5. *(Opsional)* Jika `params.example_count > 0`, tulis contoh soal pembuka beserta pembahasan di `<course_dir>/<questions_dir>/examples.md` (terpisah dari `pool/` agar folder `pool/` tetap 100% berisi soal rotasi siap-DB).

### Langkah 4: Kompilasi ke Modul Baca Siswa (`<unit.output_path>`)
Jalankan script 0-token berikut untuk merender `pool/q*.md` (beserta `examples.md` bila ada) menjadi modul Markdown siswa di `<course_dir>/<unit.output_path>`:
```bash
python3 <SKILL_DIR>/scripts/compile_soal_md.py --course-dir "<course_dir>" --unit-id "<unit_id>"
```
*(Script ini mengisi placeholder `{{...}}` dengan set angka sampel pertama pada tampilan baca siswa, memisahkan soal dari kunci/pembahasan, serta menjaga `pool/q*.md` tetap utuh untuk `exam-solution-generator` / `exam-blocknote-converter`.)*

### Langkah 5: Validasi DB (Opsional jika `exam-solution-generator` terpasang) & Tandai Selesai
```bash
python3 <SKILL_DIR>/scripts/unit_helper.py mark --course-dir "<course_dir>" --unit-id "<unit_id>" --status done
```
