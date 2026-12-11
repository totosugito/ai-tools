# Standar Visual, Tema Course & Ukuran 4 Tier (`course-04-*`)

Baca panduan ini saat `illustration_pct > 0` atau unit membutuhkan visual (`TIPE_TEXT`, `TIPE_SOAL`, maupun daftar aset `TIPE_VIDEO`).

---

## 1. Kuota & Pemicu Visual Otomatis
- Modul `TIPE_TEXT` menyisipkan visual bermakna tepat di bagian yang dijelaskan (jangan menumpuk di akhir) sesuai `params.min_visuals` dan [grade_profiles.md](grade_profiles.md).
- Bank soal & `examples.md` (`TIPE_SOAL`) menyisipkan visual sesuai `visual_question_min` serta **otomatis memicu ilustrasi saat soal mendeskripsikan situasi spasial/pengukuran nyata** (mis. denah/taman berpagar dengan celah pintu, lapangan, kolam renang, panjang kendaraan, tangga bersandar, atau bayangan bangunan sebangun).
- **Khusus `TIPE_SOAL`:** gambar stimulus hanya diletakkan di `## Soal` (tidak diulang di `## Pembahasan`).

---

## 2. Routing Alat Visual, Tema & Hemat Token
1. **Grafik Fungsi, Kartesius, Geometri 2D/3D Presisi, Vektor & Grafik Data → ECharts (`render_echarts.cjs`):**
   - Ikuti skill `exam-auto-illustrator` / `exam-chart-spec-processor` (**dilarang** `<svg>` manual atau raster AI). Gunakan juga untuk bangun ruang 3D/sudut presisi yang berisiko melenceng bila digambar raster miring.
   - Sinkronkan nama notasi (`g1`, `g2`) dan warna kurva/batang dengan teks narasi; skala `1:1` wajib untuk sudut/lingkaran/refleksi.
2. **Diagram Bagian, Siklus, Hierarki, Perbandingan & Soal Cerita Berdimensi → `school-illustration-2d`:**
   - **1 Course = 1 Tema (`<course_dir>/content/charts/theme.json`):** buat 1 `theme.json` saat visual pertama dibuat, lalu pakai ulang di seluruh unit (`TIPE_TEXT`, `TIPE_SOAL`, ECharts, dan referensi gaya `TIPE_VIDEO`).
   - **Hemat Token Visual (WAJIB):** prioritaskan ECharts untuk geometri/grafik murni (tanpa `image-generator`), gunakan ulang sprite lintas course/soal, dan pakai **1 gambar berlabel simbolik (`p`, `l`, `t`)** untuk soal `variableFormulas` (angka spesifik cukup di `examples.md` atau soal statis).
   - **Pembagian Penyimpanan Aset (3 Lapis):**
     - `<course_dir>/content/images/`: gambar final siap tampil (termasuk chart, diagram final, cover, foto). **Gambar final ber-angka tidak pernah masuk `asset-bank/`.**
     - `<workspace>/asset-bank/<mapel>/<kategori>/` & `asset-bank/umum/<kategori>/`: sprite mentah polos bebas-teks *reusable* (katalog `index.json` per folder).
     - `<course_dir>/asset-bank/`: bahan mentah khusus 1 course saja.
   - **Framing Ketat:** kosongkan `title`, `subtitle`, dan `footer_note` pada diagram modul/soal; jaga padding ketat `~3–5%` pada keempat sisi agar objek utama tetap besar di layar HP hingga desktop.
   - *Untuk `TIPE_SOAL`:* pakai `"quiz_mode": true` (atau `"print_mode": true` bila versi cetak hitam-putih).
3. **Cover, Foto Nyata & Suasana Umum:** gunakan `image-generator` atau sumber berlisensi bebas (tolak buram/watermark/label asing membingungkan).

---

## 3. Granularitas Visual (`full` vs `per_item_icon` vs `per_item_spot`) & Ukuran 4 Tier
1. **Pilih granularitas sesuai struktur materi (jangan asal selalu 1 gambar `full`):**
   - **`full` (1 gambar komposit):** gunakan saat **relasi spasial / alur antar-bagian** menjadi inti konsep (peta alur/roadmap, siklus, tangga 3 level, perbandingan sisi-ke-sisi, grafik ECharts).
   - **`per_item_icon` (ikon kecil menempel pada label baris/item):** gunakan untuk tabel katalog/daftar `>= 4` baris (mis. Peta Materi Subbab A–F, jenis gaya, daftar sifat) agar teks tabel tetap tajam di HP dan **tidak menduplikasi** isi tabel ke dalam banner teks besar. **Wajib tempelkan ikon *inline* di sel label/subbab yang sama** (`| ![Ikon Subbab A](images/icon_a.png) **A** | Kompetensi | Keterampilan |`) dan **dilarang membuat kolom khusus berjudul `Ikon`, `Icon`, atau `Gambar`**. Namai `icon_*` / `ikon_*` (atau `*_icon_*` / `*_ikon_*`), rasio `1:1`, ukuran default **`<= 48 px`** (maks `128 px`, prioritaskan SVG/PNG datar ringan atau pakai ulang katalog starter `asset-bank/umum/icons/index.json`). Ikon *inline* di sel tabel tidak butuh caption miring.
   - **`per_item_spot` (1 gambar mini per sub-bagian `###`):** gunakan untuk `2–5` contoh/langkah dengan objek konkret berbeda agar gambar menempel di sub-bagiannya (`compact 4:3`, `<= 640 px`, `*_simple_*` / `*_mini_*`).
   - **Aturan Anti-Duplikasi:** jika suatu bagian sudah memakai tabel Markdown `>= 4` baris untuk daftar item, **jangan buat gambar `full` yang mengulang teks tabel yang sama**.
2. **4 Tier Ukuran Gambar Proporsional** *(optimasi otomatis lewat `optimize_images.py`)*:
   - **Icon (`max_width = 48 px` default, maks `128 px`, target `<= 20 KB`):** `icon_*`, `ikon_*`, `*_icon_*`, `*_ikon_*` (`1:1`, dikecualikan dari min `400 px` & caption bila inline di tabel).
   - **Compact / Simple (`max_width = 640 px`, target `<= 90 KB`):** `1–3` objek sederhana (`*_simple_*`, `*_mini_*`, `*_soal_*`, `*_compact_*`), rasio rapat `4:3` atau `1:1`.
   - **Medium / Konsep (`max_width = 840 px`, target `<= 180 KB`):** *(default gambar konten)* diagram perbandingan 2–4 panel, tangga 3 level, siklus, `annotated-callout`, grafik ECharts.
   - **Wide / Padat (`max_width = 1120 px`, maks `1200 px`, target `<= 280 KB`):** `cover_*`, `peta_materi*` / `roadmap_*`, `*_wide_*`, timeline/hierarki lebar.
3. **Penyimpanan, Tautan & Caption:**
   - Simpan di `<course_dir>/content/images/<nama_jelas>.png` (min `400 px` untuk non-ikon), tautkan relatif (`images/<nama>.png` atau `../../../images/<nama>.png`).
   - Untuk gambar non-ikon (di luar sel tabel), letakkan `![Alt deskriptif](...)` berdiri sendiri lalu **tepat 1 baris kosong (`\n\n`)** sebelum caption:
     - `school-illustration-2d`: `*Gambar: <Deskripsi isi>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
     - `image-generator`: `*Gambar: <Deskripsi isi>. (Ilustrasi dibuat dengan AI)*`
     - ECharts: `*Gambar: <Deskripsi grafik/sumbu/seri>.*`
     - Sumber luar: `*Gambar: <Deskripsi isi>. (Sumber: [Nama](URL lengkap))*` *(wajib full URL halaman + entri di `## Referensi`)*.
