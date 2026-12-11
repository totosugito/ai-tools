# Standar Global Bahasa, Pedagogi, Visual & Format (`course-04-*`)

Berlaku global untuk **`TIPE_TEXT`**, **`TIPE_SOAL`**, dan **`TIPE_VIDEO`** sebagai sumber aturan tunggal (jangan duplikasi di `SKILL.md`).

---

## 1. Bahasa, Pedagogi & Notasi Ilmiah
1. **Bahasa Indonesia Baku & Mengalir (EYD):** Jelas, ramah-edukatif layaknya guru di kelas, langsung masuk konteks tanpa basa-basi klise (*"Halo adik-adik!"*, *"Apa kabar teman-teman?"*), dan jauhi jargon di luar `target_level`.
2. **Ketepatan Ilmiah (Anti-Slang Mekanis):** Dilarang ungkapan mekanis di teks, pembahasan, maupun voiceover:
   - ❌ *"angka 3 dicoret"* → ✅ *"faktor 3 pada pembilang dan penyebut saling membagi habis ($\frac{3}{3} = 1$)"*
   - ❌ *"basis dan pangkat saling menghilangkan"* → ✅ *"berdasarkan sifat logaritma $\log_{a}(a^{p}) = p$, nilainya sama dengan $p$"*
   - ❌ *"masuk ke perut fungsi"* → ✅ *"disubstitusikan ke dalam fungsi $f$"*
   - ❌ *"kurva tabrakan"*, *"menembus dinding parabola"*, *"garis meleset"* → ✅ *"berpotongan"*, *"di daerah dalam parabola"*, *"tidak memotong kurva"*
3. **Notasi:** Cetak tebal **`**istilah kunci**`** saat pertama muncul; cetak miring `*Nama ilmiah*`; gunakan subscript Unicode (`CO₂`, `H₂O`) dalam teks naratif.

---

## 2. Callout Ramah View (BlockNote `alert`)
Gunakan **4 prefix baku** (isi callout langsung pada baris yang sama; untuk `> **Tip:**` soal berparameter pakai rumus umum tanpa `{{...}}` atau angka satu soal):
- `> **Tip:** ...` (`"tip"`) — trik cepat / jembatan ingatan
- `> **Info:** ...` (`"info"`) — fakta nyata / konteks tambahan
- `> **Peringatan:** ...` (`"warning"`) — miskonsepsi umum
- `> **Sukses:** ...` (`"success"`) — ringkasan verifikasi akhir

---

## 3. Persamaan Matematika & Larangan HTML
1. **Dilarang HTML Mentah** (`<table>`, `<tr>`, `<td>`, `<th>`, `<div>`, `<br>`); pakai tabel GFM Markdown atau bullet list.
2. **Persamaan Vertikal (`$$\begin{aligned} ... \end{aligned}$$`):** Pecah persamaan berantai memakai `&=`, maksimal 1 `=` per baris, variabel ruas kiri cukup di baris pertama (kecuali penyederhanaan dua sisi / pembalikan `\implies`), tulis rumus umum sebelum substitusi angka.
3. Jangan taruh `\quad \text{(...)}` di dalam `$$...$$`, jangan pakai elipsis malas (`x^2... = 0`), jangan bersarang `\begin{aligned}`, dan bungkus placeholder dalam sub/superscript dengan kurung kurawal ganda (`_{{{var}}}` / `^{{{var}}}`).

---

## 4. Standar Visual, Tema Course & Anti-Monoton

Modul teks dapat memuat **1–3 visual bermakna** tepat di bagian yang dijelaskan (jangan menumpuk di akhir); bank soal dan `examples.md` (`TIPE_SOAL`) menyisipkan visual sesuai `visual_question_min` serta **otomatis memicu ilustrasi saat soal mendeskripsikan situasi spasial/pengukuran nyata** (mis. denah/taman berpagar dengan celah pintu, lapangan, kolam renang tampak atas/samping, panjang kendaraan, tangga bersandar, atau bayangan pohon/bangunan sebangun).

### Routing Alat Visual
1. **Grafik Fungsi, Kartesius, Geometri 2D/3D Presisi, Vektor & Grafik Data → ECharts (`render_echarts.cjs`):**
   - Ikuti skill `exam-auto-illustrator` / `exam-chart-spec-processor` (**dilarang** `<svg>` manual atau raster AI). Gunakan juga jalur ini untuk bangun ruang 3D/sudut presisi yang tidak aman jika memakai sprite AI miring.
   - Sinkronkan nama notasi (`g1`, `g2`) & warna garis dengan teks narasi; skala 1:1 isometrik wajib untuk sudut/lingkaran/refleksi.
   - Grafik ber-judul: `title.top: 6`, `grid.top >= 58`, sumbu-Y vertikal (`nameLocation: "middle"`, `nameRotate: 90`, `nameGap: 56–66`), `barMaxWidth: 56–64`. Diagram batang kategori tunggal (`2–8` batang) otomatis multi-warna (`colorBy: "data"` memakai `theme.chart_accents` atau palet data-viz cerah default; pertahankan `itemStyle.color` semantik bila makna kontras seperti biaya vs laba).
2. **Diagram Bagian, Struktur, Siklus, Kronik, Perbandingan & Soal Cerita Berdimensi → `school-illustration-2d`:**
   - **1 Course = 1 Tema (`<course_dir>/content/charts/theme.json`):** saat membuat visual pertama, racik 1 objek `theme` khusus topik & jenjang course tersebut dan pakai ulang via `"theme_file": "theme.json"` di seluruh unit (`TIPE_TEXT`, `TIPE_SOAL`, ECharts, dan referensi gaya `TIPE_VIDEO`). Ganti tema hanya saat berpindah topik/course baru.
   - **Hemat Token Visual (WAJIB):** prioritaskan ECharts untuk geometri/grafik murni (tanpa `image-generator`), gunakan ulang sprite lintas course/soal tanpa generate ulang objek serupa, dan pakai **1 gambar berlabel simbolik (`p`, `l`, `t`)** untuk soal berparameter `variableFormulas` (angka spesifik cukup untuk `examples.md` atau soal statis).
   - **Pembagian Penyimpanan Aset (3 Lapis — Anti-Menumpuk):**
     - `<course_dir>/content/images/`: seluruh **gambar final siap tampil** (grafik/geometri ECharts seperti kubus sisi 3 cm, hasil render `school-illustration-2d` / `custom-scene`, cover, foto berlisensi). **Gambar final ber-angka tidak pernah masuk `asset-bank/`.**
     - `<workspace>/asset-bank/<mapel>/<kategori>/` (dan `asset-bank/umum/<kategori>/`): **hanya sprite mentah polos bebas-teks yang reusable** lintas course (*siswa, pohon, bus, kolam, timbangan, dadu, bunga, mikroskop*), masing-masing mapel memiliki `index.json` sendiri (`asset-bank/<mapel>/index.json` + `asset-bank/umum/index.json`).
     - `<course_dir>/asset-bank/` *(lokal course)*: hanya bahan mentah yang spesifik untuk 1 topik/course saja (mis. arsip tokoh/peta sejarah tertentu).
   - **Kosongkan `title`, `subtitle`, dan `footer_note`** saat menyisipkan diagram ke modul/soal dan jaga **padding ketat ~3–5% pada keempat sisi** (kiri, kanan, atas, bawah) agar gambar utama besar di layar HP hingga desktop (`custom-scene` otomatis memotong margin kosong 4 sisi lewat Playwright `tight_fit`).
   - Pilih mode terstruktur (`annotated-callout`, `versus-split`, `cycle`/`floating-cycle`, `hierarchy-pyramid`, `timeline`/`sequence`/`winding-path` orientasi `"snake"` atau `"vertical"`) **atau** `custom-scene` bila topik butuh metafora visual khusus maupun **soal cerita berdimensi** (sprite ortografis datar bebas-teks dari AI + overlay garis panah ukur/sinar SVG presisi; pada soal berparameter `variableFormulas`, gunakan label simbolik seperti `p`, `l`, `h` atau render per variasi `{{img_path}}`).
   - *Untuk `TIPE_SOAL`:* pakai aset yang sama dengan `"quiz_mode": true` (mewarisi `theme.json`, atau `"print_mode": true` khusus versi cetak hitam-putih).
3. **Cover, Foto Nyata & Suasana Umum:** Gunakan `image-generator` atau sumber berlisensi bebas (tolak buram/watermark/label asing membingungkan).
4. **Granularitas Visual (`full` vs `per_item_icon` vs `per_item_spot`) & Ukuran Proporsional (4 Tier):**
   - **Pilih granularitas visual sesuai struktur materi (jangan asal selalu 1 gambar full):**
     - **`full` (1 gambar komposit):** gunakan saat **relasi spasial / alur antar-bagian** menjadi inti konsep (peta alur/roadmap, siklus, tangga 3 level, perbandingan sisi-ke-sisi, grafik fungsi/ECharts).
     - **`per_item_icon` (ikon kecil menempel pada label baris/item):** gunakan untuk tabel katalog/daftar `>= 4` baris (mis. Peta Materi Subbab A–F, jenis gaya, daftar sifat) agar teks tabel tetap tajam di HP dan **tidak menduplikasi** isi tabel ke dalam banner teks besar. **Wajib tempelkan ikon secara *inline* di dalam sel label/subbab yang sama** (contoh: `| ![Ikon Subbab A](images/icon_a.png) **A** | Kompetensi | Keterampilan |`) dan **dilarang membuat kolom khusus berjudul `Ikon`, `Icon`, atau `Gambar`** karena ikon tidak berdiri sendiri. Namai berkas `icon_*` / `ikon_*` (atau `*_icon_*` / `*_ikon_*`), rasio `1:1`, ukuran default **`<= 48 px`** untuk label teks (batas peringatan `128 px`; prioritaskan SVG/PNG datar ringan atau pakai ulang katalog starter `asset-bank/umum/icons/index.json`). Ikon *inline* di dalam sel tabel Markdown tidak membutuhkan caption miring di bawah baris.
     - **`per_item_spot` (1 gambar mini per sub-bagian `###`):** gunakan untuk `2–5` contoh/langkah dengan objek konkret berbeda (mis. jenis sudut, perubahan wujud) agar gambar menempel langsung di sub-bagiannya (`compact 4:3`, `<= 640 px`, nama `*_simple_*` / `*_mini_*`).
     - **Aturan Anti-Duplikasi:** Jika suatu bagian sudah memakai tabel Markdown `>= 4` baris untuk menjabarkan daftar item, **jangan buat gambar `full` yang hanya mengulang teks tabel yang sama**. Gunakan `per_item_icon` per baris, atau buat `full` hanya bila menampilkan alur/struktur yang tidak dapat diwakili tabel.
   - **Sesuaikan ukuran gambar dengan tier kontennya** (jangan memukul rata gambar sederhana ke ukuran raksasa):
     - **Icon (`max_width = 48 px` default, maks `128 px`, target `<= 20 KB`):** `icon_*`, `ikon_*`, `*_icon_*`, `*_ikon_*` (`1:1`, SVG/PNG datar; dikecualikan dari batas minimal lebar `400 px` & wajib caption saat berada di dalam sel tabel).
     - **Compact / Simple (`max_width = 640 px`, target `<= 90 KB`):** untuk `1–3` objek sederhana (`*_simple_*`, `*_mini_*`, `*_soal_*`, `*_compact_*`), rasio aspek rapat `4:3` atau `1:1`.
     - **Medium / Konsep (`max_width = 840 px`, target `<= 180 KB`):** *(default gambar konten)* untuk diagram perbandingan 2–4 panel, tangga 3 level, siklus, `annotated-callout`, serta grafik ECharts standar.
     - **Wide / Padat (`max_width = 1120 px`, maks `1200 px`, target `<= 280 KB`):** khusus `cover_*`, `peta_materi*` / `roadmap_*`, `*_wide_*`, dan timeline/hierarki lebar.
   - Untuk diagram geometris/pecahan atau ikon yang sangat sederhana, prioritaskan vektor/SVG/ECharts/PNG datar (`pngquant` 32–64 warna) daripada raster `image-generator` agar ukuran file tetap kecil.
   - Simpan gambar di `<course_dir>/content/images/<nama_jelas>.png` (min lebar `400 px` untuk non-ikon), tautkan relatif (mis. `images/<nama>.png` dari `content/` atau `../../../images/<nama>.png` dari `pool/`), dan jalankan `optimize_images.py` pada tahap `course-05-finalize`.
   - Untuk gambar non-ikon (di luar sel tabel), letakkan `![Deskripsi ringkas 1 kalimat](...)` berdiri sendiri lalu **tepat 1 baris kosong (`\n\n`)** sebelum baris caption agar tidak terdorong ke kanan:
     - `school-illustration-2d`: `*Gambar: <Deskripsi isi/bagian utama>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
     - `image-generator`: `*Gambar: <Deskripsi isi gambar>. (Ilustrasi dibuat dengan AI)*`
     - ECharts: `*Gambar: <Deskripsi grafik/sumbu/seri>.*`
     - Sumber luar: `*Gambar: <Deskripsi isi>. (Sumber: [Nama](URL))*` *(+ cantumkan di `## Referensi`)*.
   - **Full URL Wajib:** Setiap URL referensi eksternal maupun atribusi sumber gambar `(Sumber: [Nama](URL))` **wajib berupa URL lengkap halaman/artikel/berkas spesifik** (memiliki path/slug, mis. `https://id.wikipedia.org/wiki/Klasifikasi_makhluk_hidup`), **dilarang** hanya menuliskan domain utama (`https://id.wikipedia.org/`).
   - **Khusus `TIPE_SOAL`:** gambar stimulus hanya diletakkan di `## Soal` (tidak diulang di `## Pembahasan`).
