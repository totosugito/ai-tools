# Standar Visual, Tema Course & Ukuran 4 Tier (`course-04-*`)

Baca panduan ini saat `illustration_pct > 0` atau unit membutuhkan visual (`TIPE_TEXT`, `TIPE_SOAL`, maupun daftar aset `TIPE_VIDEO`). Seluruh pembuatan & optimasi visual didelegasikan ke 1 skill global **`school-illustrator`**.

---

## 1. Kuota & Pemicu Visual Otomatis
- Modul `TIPE_TEXT` menyisipkan visual bermakna tepat di bagian yang dijelaskan (jangan menumpuk di akhir) sesuai `params.min_visuals` dan [grade_profiles.md](grade_profiles.md). *(Ikon kecil `icon_*` inline pada tabel tidak menggantikan kuota ilustrasi utama `min_visuals`.)*
- Bank soal & `examples.md` (`TIPE_SOAL`) menyisipkan visual sesuai `visual_question_min` serta **otomatis memicu ilustrasi saat soal mendeskripsikan situasi spasial/pengukuran nyata** (mis. denah/taman berpagar dengan celah pintu, lapangan, kolam renang, panjang kendaraan, tangga bersandar, atau bayangan bangunan sebangun).
- **Khusus `TIPE_SOAL`:** gambar stimulus hanya diletakkan di `## Soal` (tidak diulang di `## Pembahasan`).

---

## 2. Delegasi ke `school-illustrator`, Tema & Penyimpanan 3 Lapis
1. **Satu Pintu Pembuatan Visual → `school-illustrator`:**
   - Gunakan skill **`school-illustrator`** untuk seluruh kebutuhan visual (dilarang menulis `<svg>` manual):
     - **Grafik fungsi, Kartesius, geometri 2D/3D presisi, vektor, & chart data:** Engine ECharts (`render_echarts.cjs`), skala `1:1` wajib untuk sudut/lingkaran/refleksi, sinkronkan notasi (`g1`, `g2`) dan warna dengan teks narasi.
     - **Diagram bagian (`annotated-callout`), siklus, hierarki, perbandingan, & soal cerita spasial berdimensi (`custom-scene`):** Engine Diagram 2D (`render_diagram.py`), kirim `--theme-file <course_dir>/content/charts/theme.json`, kosongkan `title`/`subtitle`/`footer_note` (atau set `"tight_frame": true`) agar framing ketat `~3–4%`, dan pakai `"quiz_mode": true` untuk `TIPE_SOAL` (plus `"theme": "exam-print"` / `"print_mode": true` bila versi cetak).
     - **Tipografi Variabel Matematika pada Gambar:** Di dalam diagram/grafik, variabel huruf tunggal (`p`, `l`, `t`, `s`, `r`, `x`, `y`) **wajib memakai font *serif italic*** sementara satuan (`cm`, `m`) tetap tegak; khusus huruf `l` kecil **wajib ditampilkan sebagai `ℓ`** (`U+2113`) agar tidak tertukar dengan angka `1` atau `I` (di `custom-scene`, gunakan `"var": "l", "unit": "cm"` atau `$l$`).
     - **Cover, foto nyata & suasana umum:** Engine Raster AI (`image-generator` / Qwen-Image lokal) atau sumber berlisensi bebas (tolak buram/watermark/label asing membingungkan). **Dilarang** memakai model *text-to-image* untuk objek yang menuntut pembagian sudut/pecahan matematis sama besar (seperti piza/lingkaran pecahan $\frac{1}{4}, \frac{1}{3}, \frac{3}{8}$); render objek pecahan presisi memakai `custom-scene` (`sector`) atau ECharts (`pie`/`bar`).
2. **1 Course = 1 Kontrak Visual Dinamis (`<course_dir>/content/charts/theme.json`):**
   - Definisikan **sekali di awal course** (Langkah 0 lewat `school-illustrator/scripts/init_theme.py`, **tidak** perlu diduplikasi ke `sources_manifest.json`, `outline.json`, maupun `course_plan.json`).
   - Mencakup `base_theme`, `palette`, `chart_accents`, dan blok **`visual_standard`**: `format` (disarankan `"png"` + `optimizer: "pngquant"`), `render_scale` (`2.0`), `sprite_style`, **`sprite_backend`** (`"comfyui-qwen"` lokal 0 biaya API | `"external"` subagent `image-generator` | `"none"` tanpa raster AI), `card_wrapper` (`enabled_for: ["diagram", "echarts"]`, `disabled_for: ["icon", "cover"]`), `math_typography`, serta `tiers` (`icon`/`compact`/`medium`/`wide`).
   - **Jangan mengunci konstanta ukuran/format/backend terpisah di tiap skill:** seluruh skill (`course-04-*`, `course-05-finalize`, `school-illustrator` `render_diagram.py`, `render_echarts_themed.py`, `generate_qwen_image.py`, dan `optimize_images.py`) otomatis membaca `theme.json` course agar Diagram 2D, grafik ECharts, ikon transparan, dan cover seragam 100%.
3. **Hemat Token Visual (WAJIB):**
   - Prioritaskan ECharts untuk geometri/grafik murni (tanpa `image-generator`), gunakan ulang sprite lintas course/soal, dan pakai **1 gambar berlabel simbolik (`p`, `l`, `t`)** untuk soal `variableFormulas` (angka spesifik cukup di `examples.md` atau soal statis).
4. **Penyimpanan Aset 3 Lapis:**
   - `<course_dir>/content/images/`: gambar final siap tampil (chart, diagram final, cover, foto, ikon tabel). **Gambar final ber-angka tidak pernah masuk `asset-bank/`.**
   - `/media/toto/backup/Build/ai-result/asset-bank/<mapel>/<kategori>/` & `/media/toto/backup/Build/ai-result/asset-bank/umum/<kategori>/`: sprite mentah polos bebas-teks *reusable* lintas course (katalog `index.json` per folder).
   - `<course_dir>/asset-bank/`: bahan mentah khusus 1 course saja.

---

## 3. Granularitas Visual (`full` vs `per_item_icon` vs `per_item_spot`) & Ukuran 4 Tier
1. **Pilih granularitas sesuai struktur materi (jangan asal selalu 1 gambar `full`):**
   - **`full` (1 gambar komposit):** gunakan saat **relasi spasial / alur antar-bagian** menjadi inti konsep (peta alur/roadmap, siklus, tangga 3 level, perbandingan sisi-ke-sisi, grafik ECharts).
   - **`per_item_icon` (ikon kecil menempel pada label baris/item):** gunakan untuk tabel katalog/daftar `>= 4` baris (mis. Peta Materi Subbab A–F, jenis gaya, daftar sifat) agar teks tabel tetap tajam di HP dan **tidak menduplikasi** isi tabel ke dalam banner teks besar. **Wajib tempelkan ikon *inline* di sel label/subbab yang sama** (`| ![Ikon Subbab A](images/icon_a.png) **A** | Kompetensi | Keterampilan |`) dan **dilarang membuat kolom khusus berjudul `Ikon`, `Icon`, atau `Gambar`**. Namai `icon_*` / `ikon_*` (atau `*_icon_*` / `*_ikon_*`), rasio `1:1`, ukuran default **`<= 48 px`** (maks `128 px`, prioritaskan PNG datar ringan atau pakai ulang ikon di `asset-bank/` bila tersedia). Ikon *inline* di sel tabel tidak butuh caption miring.
   - **`per_item_spot` (1 gambar mini per sub-bagian `###`):** gunakan untuk `2–5` contoh/langkah dengan objek konkret berbeda agar gambar menempel di sub-bagiannya (`compact 4:3`, `<= 640 px`, `*_simple_*` / `*_mini_*`).
   - **Aturan Anti-Duplikasi:** jika suatu bagian sudah memakai tabel Markdown `>= 4` baris untuk daftar item, **jangan buat gambar `full` yang mengulang teks tabel yang sama**.
2. **4 Tier Ukuran Gambar Proporsional** *(optimasi otomatis lewat `optimize_images.py`)*:
   - **Icon (`max_width = 48 px` default, maks `128 px`, target `<= 20 KB`):** `icon_*`, `ikon_*`, `*_icon_*`, `*_ikon_*` (`1:1`, dikecualikan dari min `400 px`, kuota `min_visuals`, & caption bila inline di tabel).
   - **Compact / Simple (`max_width = 640 px`, target `<= 90 KB`):** `1–3` objek sederhana (`*_simple_*`, `*_mini_*`, `*_soal_*`, `*_compact_*`), rasio rapat `4:3` atau `1:1`.
   - **Medium / Konsep (`max_width = 840 px`, target `<= 180 KB`):** *(default gambar konten)* diagram perbandingan 2–4 panel, tangga 3 level, siklus, `annotated-callout`, `custom-scene`, grafik ECharts.
   - **Wide / Padat (`max_width = 1120 px`, maks `1200 px`, target `<= 280 KB`):** `cover_*`, `peta_materi*` / `roadmap_*`, `*_wide_*`, timeline/hierarki lebar.
3. **Penyimpanan, Tautan & Caption:**
   - Simpan di `<course_dir>/content/images/<nama_jelas>.png` (min `400 px` untuk non-ikon), tautkan relatif (`images/<nama>.png` atau `../../../images/<nama>.png`).
   - Untuk gambar non-ikon (di luar sel tabel), letakkan `![Alt deskriptif](...)` berdiri sendiri lalu **tepat 1 baris kosong (`\n\n`)** sebelum caption:
     - Diagram 2D (`school-illustrator`): `*Gambar: <Deskripsi isi>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
     - Raster AI (`image-generator`): `*Gambar: <Deskripsi isi>. (Ilustrasi dibuat dengan AI)*`
     - ECharts (`school-illustrator`): `*Gambar: <Deskripsi grafik/sumbu/seri>.*`
     - Sumber luar: `*Gambar: <Deskripsi isi>. (Sumber: [Nama](URL lengkap))*` *(wajib full URL halaman + entri di `## Referensi`)*.
