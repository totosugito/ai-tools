# Standar Global Bahasa, Pedagogi, Visual & Format (`course-04-*`)

Aturan di dokumen ini berlaku global untuk seluruh modul konten (**`TIPE_TEXT`**, **`TIPE_SOAL`**, dan **`TIPE_VIDEO`**) agar narasi enak dibaca siswa, akurat secara ilmiah, visual tidak monoton, serta kompatibel dengan penyimpanan database dan renderer BlockNote.

---

## 1. Standar Bahasa & Gaya Mengajar (*Student-First Pedagogy*)

1. **Bahasa Indonesia Baku & Mengalir (EYD):**
   - Gunakan bahasa Indonesia yang jelas, santai-edukatif, dan sesuai kaidah **EYD** (ejaan, tanda baca, kata baku).
   - Jelaskan seolah-olah guru sedang menerangkan langsung kepada siswa di kelas—hangat dan mudah diikuti, namun **hindari basa-basi pembuka** seperti *"Halo adik-adik!"*, *"Apa kabar teman-teman?"*, atau kalimat klise sejenis. Langsung masuk ke konteks atau pertanyaan pemantik yang relevan.
   - Hindari jargon akademik berlebihan yang melampaui `target_level`.
2. **Ketepatan Ilmiah & Matematis (Anti-Slang Mekanis):**
   - Penjelasan boleh sederhana, **tetapi dilarang mengorbankan ketepatan konsep**.
   - **DILARANG KERAS** menggunakan ungkapan mekanis/non-ilmiah berikut (baik di teks, pembahasan soal, maupun narasi voiceover video):
     - ❌ *"angka 3 dicoret"* / *"habis dicoret"* → ✅ *"faktor 3 pada pembilang dan penyebut saling membagi habis ($\frac{3}{3} = 1$)"* atau *"disederhanakan dengan membagi pembilang dan penyebut dengan 3"*.
     - ❌ *"basis dan pangkat saling menghilangkan"* → ✅ *"berdasarkan sifat logaritma $\log_{a}(a^{p}) = p$, nilainya sama dengan pangkatnya"*.
     - ❌ *"masuk ke perut fungsi"* → ✅ *"disubstitusikan ke dalam fungsi $f$"*.
     - ❌ *"kurva tabrakan"*, *"menembus dinding parabola"*, *"garis meleset"* → ✅ *"kedua kurva berpotongan"*, *"titik berada di daerah dalam parabola"*, *"garis tidak memotong kurva"*.
3. **Konsistensi Istilah & Notasi:**
   - Cetak tebal **`**istilah kunci**`** saat pertama kali diperkenalkan.
   - Cetak miring **`*Nama ilmiah*`** (binomial maupun nama takson Latin sesuai kaidah biologi).
   - Rumus kimia sederhana dalam teks naratif gunakan **Unicode subscript** (`CO₂`, `H₂O`, `O₂`, `N₂`, `NH₃`) agar tampil rapi di Markdown viewer biasa maupun blok teks BlockNote.

---

## 2. Blok Callout Ramah View (Kompatibel BlockNote `alert`)

Untuk membuat materi dan pembahasan tidak monoton dan nyaman dipindai siswa, gunakan blok kutipan dengan **4 prefix baku** berikut (dipetakan langsung menjadi blok `alert` pada BlockNote):

| Prefix Markdown | Fungsi Pedagogis | Mapping BlockNote |
| :--- | :--- | :--- |
| `> **Tip:** ...` | Cara praktis, jembatan ingatan, atau trik cepat | `"tip"` |
| `> **Info:** ...` | Fakta menarik, contoh nyata sehari-hari, atau konteks tambahan | `"info"` |
| `> **Peringatan:** ...` | Peringatan miskonsepsi atau kesalahan umum siswa | `"warning"` |
| `> **Sukses:** ...` | Ringkasan pencapaian konsep atau verifikasi hasil akhir | `"success"` |

**Aturan callout:**
- Isi teks callout ditulis langsung setelah prefix pada baris yang sama (jangan membiarkan isi callout kosong).
- Untuk `> **Tip:**` di dalam pembahasan soal berparameter, gunakan aturan/rumus umum yang ringkas **tanpa** placeholder `{{...}}` atau angka spesifik satu soal.

---

## 3. Standar Persamaan Matematika & Larangan HTML

1. **DILARANG HTML Mentah:**
   - Jangan pernah menuliskan tag HTML seperti `<table>`, `<tr>`, `<td>`, `<th>`, `<div>`, atau `<br>` di dalam modul teks, soal, maupun naskah video. Gunakan tabel GFM Markdown (`| ... |`) atau bullet list.
2. **Aturan Persamaan Vertikal (`$$\begin{aligned} ... \end{aligned}$$`):**
   - Persamaan berantai tidak boleh ditulis menyamping dalam satu baris (`Q = C_s \times V = ... = 360`). Pecah ke bawah menggunakan `$$\begin{aligned} ... \end{aligned}$$` dengan `&=`.
   - **Maksimal 1 tanda `=` per baris**, dan variabel ruas kiri (`LHS`) cukup ditulis pada baris pertama saja (kecuali saat menyederhanakan dua sisi atau saat pembalikan `\implies C_s &= ...`).
   - Tuliskan rumus dasar/umum terlebih dahulu sebelum baris substitusi angka.
   - **Jangan** menaruh catatan teks horizontal dengan `\quad \text{(...)}` di dalam `$$...$$` (merusak tampilan mobile); tulis penjelasan naratif di luar blok `$$`.
   - **Jangan** menyingkat suku aljabar dengan elipsis malas (`x^2... = 0`), dan **jangan** membuat `\begin{aligned}` bersarang.
   - Jika placeholder parameter `{{var}}` berada di subscript atau superscript LaTeX, wajib bungkus kurung kurawal ganda: `_{{{var}}}` atau `^{{{var}}}` (contoh: `\log_{{{a}}}`).

---

## 4. Visual, Grafik & Prinsip Anti-Monoton

Modul teks, soal, dan storyboard tidak harus terpaku pada 1 gambar saja—selama relevan membantu pemahaman siswa, **diperbolehkan dan dianjurkan menyisipkan lebih dari 1 visual** per modul (`TIPE_TEXT` umumnya 1–3 visual bermakna; `TIPE_SOAL` menyisipkan visual pada soal grafik/diagram/gambar agar latihan tidak melulu teks).

### Routing Jenis Visual (Pilih Alat yang Tepat)
1. **Grafik Fungsi, Diagram Kartesius, Geometri, Vektor, & Grafik Data:**
   - **Wajib** buat secara presisi menggunakan **ECharts JSON + `render_echarts.cjs`** (mengikuti standar skill `exam-auto-illustrator` / `exam-chart-spec-processor`), **bukan** prompt gambar AI biasa dan **bukan** menulis tag `<svg>` mentah secara manual.
   - Jika memakai garis uji bantu (`g1`, `g2`) atau seri berbeda, gunakan warna kontras berbeda di root series (`"color"`), `textBorderColor: "#ffffff"`, `textBorderWidth: 4`, skala 1:1 isometrik bila menyangkut sudut/lingkaran/refleksi, serta **sinkronkan nama notasi dan warna garis dengan teks narasi**.
   - Untuk grafik data ber-judul (`bar`/`line` chart), tempatkan `title.top: 6` dengan jarak `grid.top >= 58`, serta posisikan label sumbu-Y secara **vertikal** (`nameLocation: "middle"`, `nameRotate: 90`, `nameGap: 56–66`) agar tidak bertumpuk dengan judul utama, dan batasi lebar batang pada diagram batang (`barMaxWidth: 56–64`) agar kategori sedikit tidak melebar berlebihan; diagram batang kategori tunggal (`2–8` batang) otomatis memakai multi-warna kontras tinggi (`colorBy: "data"` memakai `theme.chart_accents` bila ada atau palet data-viz cerah default, dan tetap mempertahankan `itemStyle.color` semantik seperti merah = biaya/korban vs hijau = laba bila ditulis di spec).
2. **Diagram Bagian, Anatomi, Struktur, Siklus, & Perbandingan Konsep (`school-illustration-2d` — WAJIB untuk Penjelasan Bagian):**
   - **Aturan Tema Visual Course (WAJIB — 1 Course = 1 Tema yang Selalu Sama):** saat membuat visual pertama untuk sebuah course, racik **1 definisi `theme` khusus topik course** (`name`, `bg`, `surface`, `text`, `accent`/`accents`, `font_style`, `bg_motif`, serta bahasa bentuk seperti `card_variant`, `radius`, `badge_shape`, `arrow_style`, `arrow_head`, `callout_style`, `sprite_filter`) sesuai karakter topik & jenjang, simpan ke **`<course_dir>/content/charts/theme.json`**, dan **WAJIB pakai tema yang sama di seluruh unit dalam course tersebut** (`"theme_file": "theme.json"` di tiap `.spec.json` `school-illustration-2d` maupun ECharts `render_echarts.cjs`, termasuk `TIPE_TEXT`, `TIPE_SOAL`, serta keselarasan gaya ilustrasi dan storyboard `TIPE_VIDEO`). Jangan berganti-ganti palet/nuansa antar-unit dalam satu course, tetapi buat racikan tema baru ketika pindah ke course/topik lain.
   - Apabila narasi atau soal membahas **bagian-bagian struktur, organ, tahapan siklus, atau anatomi suatu objek** (contoh: bagian-bagian bunga, struktur sel, organ lumut, struktur tubuh jamur), **WAJIB** gunakan skill **`school-illustration-2d`**:
     - Mode terstruktur (**`annotated-callout`** untuk bagian/organ lengkap titik penanda + garis 2 segmen bersiku + container ber-`sublabel`, **`versus-split`**, **`cycle`/`floating-cycle`**, **`hierarchy-pyramid`**, **`timeline`**, **`paud-card`**, **`coloring-sheet`**) **atau** mode **`custom-scene`** bila topik membutuhkan metafora visual khusus (mis. kronik eskalasi sejarah, peta rute/pergerakan, skema penampang/rangkaian teknis) dengan Playwright layout/overflow/`auto_height` guard.
     - **Standar Ukuran Nyaman di Semua Layar (HP, Tablet, Web, Desktop) & Dominasi Gambar Utama:**
       - Untuk sisipan modul/soal, **kosongkan `title`, `subtitle` (jenjang kelas), dan `footer_note`** agar tidak memakan tinggi kanvas dan tidak mengulang judul Markdown.
       - Gunakan desain compact rasio **16:9 (`800 × 450 px`, `--scale 1.5` → `1200 × 675 px`)** dengan **padding 4 sisi ketat (~3%–4% atau ~12–16 px dari tepi kanvas)** serta auto-framing mengikuti batas piksel objek visible (`bbox` sumbu X **dan** Y, bukan margin transparan sprite) sehingga **objek inti selalu tampil besar (~88–94% tinggi kanvas)** dan kotak label tidak menenggelamkan gambar utama—tetap 1:1 di kolom desktop (`~760–820 px`) sekaligus cukup besar terbaca di layar HP (`~360 px`).
     - Mode **`versus-split`** / **`cycle`** / **`hierarchy-pyramid`** untuk perbandingan dua kelompok, siklus hidup, atau piramida tingkatan (kosongkan juga `subtitle`/kelas di dalam gambar bila sudah ada di teks modul, serta atur lebar desain sekitar `800–940 px` @ `--scale 1.5`).
     - Mode alur **`timeline`**, **`sequence`**, dan **`winding-path`** **wajib menghindari strip horizontal lebar** yang mengecil di layar HP; gunakan `"orientation": "snake"` (alur ular 2 kolom, default untuk ≥4 item) atau `"vertical"` (susun ke bawah, default untuk 2–3 item) dengan tinggi kanvas otomatis yang rapat tanpa ruang kosong di bagian bawah.
   - *Khusus soal identifikasi bagian (`TIPE_SOAL`):* gunakan **sprite aset yang sama** pada `school-illustration-2d` dengan **`quiz_mode: true`** (mewarisi `theme.json` course yang sama agar seragam dengan materi, atau tambahkan `"print_mode": true` khusus bila diminta versi cetak hitam-putih) sehingga menampilkan titik + garis 2-segmen + nomor warna `1, 2, 3...` tanpa membocorkan nama bagiannya.
3. **Cover Course, Foto Nyata, & Ilustrasi Suasana Umum:**
   - Gunakan `image-generator` (mis. untuk cover `16:9` atau ilustrasi suasana) atau sumber berlisensi bebas/gratis (tolak gambar buram, berwatermark/logo situs, atau berlabel bahasa asing membingungkan). Jangan memaksa foto eksternal polos dipakai untuk menjelaskan detail bagian anatomi—gunakan `school-illustration-2d` (`annotated-callout`).
4. **Kompresi Wajib (`pngquant` & Pillow) — Ringan untuk Web/Mobile:**
   - Seluruh gambar PNG diagram harus dikompresi ke palette 8-bit (`pngquant 256` pada `render_diagram.py`, atau `pngquant 16–32` untuk grafik datar ECharts).
   - Pada tahap `course-05-finalize`, jalankan `optimize_images.py` agar JPEG dibatasi `<= 1280 px` (`quality=82` progressive) dan semua PNG terkompresi optimal tanpa mengorbankan ketajaman.
5. **Penempatan, Caption Informatif, Transparansi Sumber, & Anti-Redundansi:**
   - Simpan semua gambar lokal unit di `<course_dir>/content/images/<nama_jelas>.png` (atau `.jpg`) dengan **lebar minimal `400 px`** (rekomendasi `640–720 px` untuk grafik ECharts, `1200×675 px` untuk `school-illustration-2d`, `1280×720 px` untuk cover), dan tautkan relatif dari lokasi file Markdown (mis. `images/<nama>.png` dari `content/`, atau `../../../images/<nama>.png` dari `content/soal/<bab>_<subbab>/pool/`). Simpankan `asset-bank/` `school-illustration-2d` di dalam `<course_dir>/asset-bank/` (di luar folder skill).
   - **WAJIB Baris Kosong Setelah Gambar (Anti-Teks di Sebelah Kanan):** letakkan `![...](...)` berdiri sendiri pada satu baris, diikuti **tepat 1 baris kosong (`\n\n`)** sebelum baris `*Gambar: ...*` atau paragraf berikutnya. Jangan menulis caption langsung di baris tepat di bawah gambar tanpa baris kosong, karena parser CommonMark/GFM menggabungkannya ke satu paragraf `<p>` sehingga caption terdorong ke sebelah kanan gambar.
   - **`alt` text wajib deskriptif:** tulis `![<deskripsi ringkas 1 kalimat tentang isi gambar>](...)` (minimal ~10 karakter) karena renderer seperti BlockNote memakai teks `alt` sebagai caption gambar.
   - **Caption wajib informatif & jelas (DILARANG menulis `*Ilustrasi internal*` atau `*Grafik ECharts internal*` saja tanpa deskripsi):**
     - **Dari `school-illustration-2d` (diagram 2D + komponen sprite AI):** `*Gambar: <Deskripsi singkat apa yang digambarkan dan bagian utamanya>. (Diagram 2D internal; ilustrasi dasar dibuat dengan AI)*`
     - **Langsung dari AI (`image-generator`):** `*Gambar: <Deskripsi singkat apa yang ditampilkan pada gambar dan bagian utamanya>. (Ilustrasi dibuat dengan AI)*`
     - **Dari grafik/diagram ECharts (`render_echarts.cjs`):** `*Gambar: <Deskripsi singkat grafik, sumbu, dan seri yang ditampilkan>.*` *(cukup deskripsi grafiknya secara jelas tanpa perlu label `(Grafik ECharts internal)`).*
     - **Dari sumber luar:** `*Gambar: <Deskripsi singkat isi gambar>. (Sumber: [Nama Situs / Sumber](URL))*` *(dan cantumkan URL sumber di `## Referensi`)*.
   - **Khusus `TIPE_SOAL`:** gambar stimulus soal hanya diletakkan di `## Soal` (jangan diulang mentah di `## Pembahasan`). Gambar di `## Pembahasan` hanya boleh berupa ilustrasi/grafik baru yang memang membantu menjelaskan langkah solusi.
