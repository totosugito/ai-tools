---
name: course-04-text
description: Mengisi unit bertipe TIPE_TEXT dari course_plan.json menjadi modul materi/rangkuman pelajaran Markdown terstruktur lengkap dengan tabel, ringkasan, dan daftar referensi. Gunakan setelah course_plan.json disetujui untuk mengerjakan satu unit atau satu bab TIPE_TEXT.
---

# Course 04 Text: Generate Lesson Text Module (`TIPE_TEXT`)

Skill ini mengerjakan unit bertipe **`TIPE_TEXT`** dari `<course_dir>/course_plan.json` secara terisolasi (per unit atau per bab) agar hemat token dan mudah direvisi per bagian.

## Prasyarat Input
- `<course_dir>/course_plan.json` (hasil dari `course-03-split`).
- Target `unit_id` (atau bab tertentu / semua unit `TIPE_TEXT` berstatus `"planned"`).
- **Standar Penulisan Global:** Baca [writing_standards.md](references/writing_standards.md) sebelum menulis agar patuh aturan EYD, anti-slang mekanis, callout BlockNote, LaTeX vertikal, larangan HTML, dan routing grafik/ilustrasi.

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
3. **Pembahasan Materi & Blok Callout Ramah View**
   - Gunakan sub-judul (`##`, `###`), poin-poin rapi, dan penekanan istilah penting (`**istilah**`).
   - Jika `params.include_table == true`, sertakan **tabel perbandingan GFM Markdown** yang jelas dan ringkas (**dilarang** tag `<table>` HTML).
   - **Callout Ramah View (Kompatibel BlockNote):** sisipkan blok `> **Tip:** ...`, `> **Info:** ...`, `> **Peringatan:** ...` (peringatan miskonsepsi umum), atau `> **Sukses:** ...` bila relevan agar tampilan nyaman dipindai dan tidak berupa dinding teks.
   - **Dukungan Multi-Visual & Grafik (`content/images/`) — Anti-Monoton:**
     - Satu modul **tidak harus hanya 1 gambar**; sisipkan **1–3 visual bermakna** tepat di bagian penjelasan yang memang terbantu oleh visualisasi (jangan menumpuk gambar di akhir tanpa penjelasan).
     - **Grafik fungsi, diagram Kartesius, geometri, vektor, & grafik data:** **wajib** buat memakai ECharts JSON + `render_echarts.cjs` (alur `exam-auto-illustrator` / `exam-chart-spec-processor`), **bukan** prompt gambar AI biasa dan **bukan** `<svg>` manual. Sinkronkan label notasi (`g1`, `g2`) & warna garis dengan teks narasi.
     - **Diagram bagian/anatomi, siklus, kronik, & perbandingan konsep:** **wajib** gunakan skill **`school-illustration-2d`** (`annotated-callout`, `versus-split`, `cycle`, `timeline` `"snake"`/`"vertical"`, atau `custom-scene` bila topik butuh metafora visual khusus) dengan menyimpan asset bank di `<course_dir>/asset-bank/` serta menjaga **1 tema course yang sama** di `<course_dir>/content/charts/theme.json` (`"theme_file": "theme.json"`) agar seluruh unit seragam — **jangan** menyuruh `image-generator` menggambar ilustrasi berlabel teks secara langsung agar bebas typo dan rapi. Untuk foto nyata/suasana umum atau sumber eksternal, periksa `sources/web/articles/images/` (tolak buram/watermark/label asing) atau cari gambar berlisensi bebas.
     - Simpan semua gambar ke `<course_dir>/content/images/<nama_jelas>.png` dan tautkan sebagai `![Deskripsi ringkas dan jelas tentang isi gambar](images/<nama_jelas>.png)`.
     - **Wajib Caption Informatif & Transparansi Asal Gambar:** tepat di bawah gambar, tuliskan deskripsi apa yang digambarkan **beserta asal pembuatannya** (dilarang hanya menulis `*Ilustrasi internal*` saja):
       - Dari `school-illustration-2d`: `*Gambar: <Deskripsi isi/bagian pada gambar>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
       - Langsung dari AI (`image-generator`): `*Gambar: <Deskripsi isi gambar>. (Ilustrasi dibuat dengan AI)*`
       - Dari ECharts: `*Gambar: <Deskripsi grafik/sumbu/data>.*` (tanpa perlu label teknis `(Grafik ECharts internal)`)
       - Dari sumber luar: `*Gambar: <Deskripsi isi gambar>. (Sumber: [Nama/Sumber](URL))*` (plus cantumkan URL di `## Referensi`).
4. **Standar Bahasa & Format Penulisan**
   - Ikuti penuh [writing_standards.md](references/writing_standards.md): Bahasa Indonesia baku sesuai EYD, nada guru ramah tanpa basa-basi pembuka klise (*"Halo adik-adik!"*), serta **dilarang slang mekanis** (*"dicoret"*, *"masuk ke perut fungsi"*, *"kurva tabrakan"*).
   - Rumus kimia sederhana dalam narasi gunakan subscript Unicode (`CO₂`, `H₂O`, `O₂`); persamaan matematika/reaksi kompleks gunakan `$...$` atau `$$\begin{aligned} ... \end{aligned}$$` vertikal (maksimal 1 `=` per baris, tanpa `\quad \text{...}`, tanpa elipsis malas `...`). Cetak miring `*Nama ilmiah*`.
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
