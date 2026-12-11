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
4. **Kompresi & Penempatan:**
   - Simpan gambar di `<course_dir>/content/images/<nama_jelas>.png` (min lebar `400 px`), tautkan relatif (mis. `images/<nama>.png` dari `content/` atau `../../../images/<nama>.png` dari `pool/`), dan jalankan `optimize_images.py` pada tahap `course-05-finalize`.
   - Letakkan `![Deskripsi ringkas 1 kalimat](...)` berdiri sendiri lalu **tepat 1 baris kosong (`\n\n`)** sebelum baris caption agar tidak terdorong ke kanan:
     - `school-illustration-2d`: `*Gambar: <Deskripsi isi/bagian utama>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
     - `image-generator`: `*Gambar: <Deskripsi isi gambar>. (Ilustrasi dibuat dengan AI)*`
     - ECharts: `*Gambar: <Deskripsi grafik/sumbu/seri>.*`
     - Sumber luar: `*Gambar: <Deskripsi isi>. (Sumber: [Nama](URL))*` *(+ cantumkan di `## Referensi`)*.
   - **Full URL Wajib:** Setiap URL referensi eksternal maupun atribusi sumber gambar `(Sumber: [Nama](URL))` **wajib berupa URL lengkap halaman/artikel/berkas spesifik** (memiliki path/slug, mis. `https://id.wikipedia.org/wiki/Klasifikasi_makhluk_hidup`), **dilarang** hanya menuliskan domain utama (`https://id.wikipedia.org/`).
   - **Khusus `TIPE_SOAL`:** gambar stimulus hanya diletakkan di `## Soal` (tidak diulang di `## Pembahasan`).
