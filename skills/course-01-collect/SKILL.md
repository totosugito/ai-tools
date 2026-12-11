---
name: course-01-collect
description: Mengumpulkan dan mengkurasi bahan ajar (lokal + online) untuk topik course tertentu ke folder target pilihan user sebelum disusun menjadi outline. Gunakan saat memulai pembuatan course baru dari topik atau modul lokal, atau saat mengganti/menambah referensi yang di luar cakupan.
---

# Course 01: Collect & Curate Sources

Skill ini menjalankan **Tahap 1** dari pipeline pembuatan course: mengumpulkan bahan lokal dan referensi web ke direktori target pilihan user, lalu menyiapkan daftar kurasi agar materi yang *out-of-scope* dapat dihapus atau diganti sebelum dirangkum menjadi struktur course.

## Input yang Dibutuhkan
1. **Topik course** (mis. `"pembagian kelas hewan"`).
2. **Lokasi folder output** (`<course_dir>`), sesuai permintaan user (mis. `./courses/pembagian_kelas_hewan/`).
3. **Sumber lokal (opsional)**: path file atau folder modul/catatan yang sudah ada.

## Kebijakan Sumber Eksternal (Text-Only & Full URL)
- Untuk referensi dari luar (internet), **hanya ambil artikel web berbasis teks (`text/html` → Markdown)**.
- **Full URL Wajib:** Setiap URL sumber maupun URL atribusi gambar di `sources_manifest.json` **wajib berupa URL halaman/artikel spesifik** (memiliki path/slug, mis. `https://id.wikipedia.org/wiki/Klasifikasi_makhluk_hidup`), **bukan** domain utama saja (`https://id.wikipedia.org/`).
- **Jangan mendownload** file PDF, PPT/PPTX, DOC/DOCX, audio, video, atau arsip, serta lewati platform media/slide (`YouTube`, `TikTok`, `Spotify`, `SlideShare`, `Scribd`, dll.) agar tidak memicu file besar, timeout, atau kegagalan parsing.
- *(Catatan: tipe `TIPE_VIDEO` dan `TIPE_SOAL` pada course nantinya dibuat oleh skill internal dari bahan teks lokal yang sudah terkumpul, bukan dari mengunduh video/audio eksternal.)*

## Struktur Output di `<course_dir>`
```text
<course_dir>/
├── sources/
│   ├── local/                  # Salinan atau indeks bahan lokal (jika ada)
│   └── web/
│       ├── search_results.json
│       ├── articles/           # article_01.md, article_02.md, ...
│       └── articles/images/    # Gambar terunduh
├── sources_manifest.json       # Daftar seluruh sumber + status kurasi + rejected_urls
└── sources_review.md           # Ringkasan mudah-dibaca untuk kurasi user
```

---

## Alur Kerja

### Langkah 0: Konfirmasi Parameter Default Course (Wajib di Awal)
Baik user memberikan file sumber lokal maupun hanya menyebutkan topik/tujuan, **tampilkan ringkasan konfigurasi default aktif** terlebih dahulu sebelum memulai pengumpulan luas atau meminta user mengetik ulang semuanya:

| Parameter | Nilai Default Aktif (Otomatis dari Jenjang) | Dapat Diubah? |
| :--- | :--- | :--- |
| **Folder Output** | `<course_dir>` sesuai permintaan user | Ya |
| **Jenjang & Profil Bahasa** | Mengikuti `target_level` (`SD`/`SMP`/`SMA`/`UMUM`; bahasa disesuaikan profil) | Ya |
| **Batas Cakupan (`scope`)** | Diidentifikasi dari modul lokal atau 1 query survei awal | Ya |
| **Porsi Ilustrasi (`illustration_pct`)** | **`SD: 75%`**, **`SMP: 50%`**, **`SMA: 35%`**, **`UMUM: 25%`** | Ya (`0–100%`) |
| **Granularitas & Ukuran Visual** | Otomatis (`full` / `per_item_icon` tabel / `per_item_spot`), **4 tier** (`icon <=128px`, `compact <=640px`, `medium <=840px`, `wide <=1120px`) | Ya |
| **Komposisi Unit Default** | `TIPE_TEXT` + `TIPE_SOAL` per sub-bab *(video & evaluasi bab/course sesuai kebutuhan)* | Ya |
| **Format Bank Soal** | Auto-grading (`multiple_choice`, `multiple_select`, `statement_reasoning`), `display_count: 5`, pool `5–10+` | Ya |

Tanyakan singkat: *"Apakah mau lanjut dengan konfigurasi default di atas (termasuk porsi ilustrasi **XX%**), atau ada parameter yang ingin diubah?"* — lalu inisialisasi root `sources_manifest.json`:
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py init \
  --course-dir "<course_dir>" \
  --topic "<topik>" \
  --target-level "<jenjang>" \
  [--illustration-pct <0..100>]
```

### Langkah 1: Cek & Baca Data Lokal Terlebih Dahulu
1. Pastikan `<course_dir>/sources/local` dan `<course_dir>/sources/web` tersedia.
2. Jika user memberikan sumber lokal (atau sudah ada file di `<course_dir>/sources/local/`):
   - Jika sumber lokal berupa dokumen non-Markdown (mis. PDF atau DOCX), ekstrak/konversi terlebih dahulu ke teks/Markdown di `<course_dir>/sources/local/` sebelum didaftarkan.
   - Daftarkan file lokal ke `sources_manifest.json` (status default `"approved"` kecuali user meminta lain) menggunakan helper deterministik:
     ```bash
     python3 <SKILL_DIR>/scripts/manage_manifest.py add-local \
       --course-dir "<course_dir>" \
       --files <daftar_file_lokal>
     ```
   - **Baca isi materi lokal** untuk mengidentifikasi **jenjang / target audiens**, **batas cakupan (`scope`)**, serta **sub-topik yang sudah tercakup** vs **celah (*gap*)** yang perlu dilengkapi dari internet.
3. Jika **tidak ada data lokal** dan jenjang/cakupan belum disebut saat Langkah 0, klarifikasi singkat terlebih dahulu sebelum melakukan pencarian luas.

### Langkah 2: Rumuskan Topik & Sub-Topik Pencarian Terbaik
1. Jika istilah topik user kurang presisi secara akademis/kurikulum (mis. *"Jenis makhluk hidup"*), klarifikasi atau normalisasikan ke istilah kurikulum yang tepat (mis. **Klasifikasi Makhluk Hidup — Sistem 5 Kingdom: Monera, Protista, Fungi, Plantae, Animalia**) dan catat penyesuaian ini di laporan kurasi.
2. Berdasarkan hasil Langkah 1, turunkan **3–6 query pencarian terarah** yang **eksplisit menyertakan jenjang & kurikulum** (mis. `"IPA SMP kelas 7 Kurikulum Merdeka ..."` daripada query terlalu umum) sesuai cakupan.
   - Jika tidak ada bahan lokal sama sekali dan sub-topik belum pasti, lakukan **1 query survei** terlebih dahulu untuk melihat pembagian sub-topik umum dari hasil pencarian (`title` + `snippet`), baru turunkan query terarah per sub-topik.
3. Tetapkan jumlah hasil yang wajar (`--num-results`, mis. `3`–`5` per query) agar tidak menumpuk duplikat.

### Langkah 3: Search & Download ke Lokal
Gunakan script standalone di folder `scripts/` milik skill ini (ganti `<SKILL_DIR>` dengan path absolut folder skill ini):

1. **Jalankan Search**:
   - **Opsi A (Disarankan bila agent punya tool web search bawaan seperti `search_web`)**: Gunakan tool pencarian bawaan agent untuk mencari referensi pendidikan yang bersih per sub-topik, lalu kumpulkan URL-nya untuk langsung diekstrak dengan `extract.py --urls ...`.
   - **Opsi B (Script CLI mandiri)**:
     ```bash
     python3 <SKILL_DIR>/scripts/search.py \
       --output-dir "<course_dir>/sources/web" \
       --query "<query sub-topik>" \
       --tag "<label_sub_topik>" \
       --num-results 5 \
       --manifest "<course_dir>/sources_manifest.json" \
       --append
     ```
     - Default engine memakai `cloakbrowser` (`--engine cloakbrowser`, disarankan dengan CloakBrowser 0.8.0+ yang sudah terdaftar via `python3 -m cloakbrowser login <key>`). Tersedia juga `--engine wikipedia` (API resmi bebas anti-bot), `--engine bing`, `playwright-chrome`, atau `playwright-chromium`.
     - Gunakan `--append` saat menjalankan beberapa query sub-topik untuk 1 course agar hasil terkumpul dan ter-deduplikasi dalam `search_results.json`.
     - Catatan: CloakBrowser free tier membatasi 1 sesi browser konkuren — jalankan `search.py` dan `extract.py` secara berurutan, jangan paralel.
     - Jika mesin pencari menampilkan halaman verifikasi/CAPTCHA, **berhenti segera** dan laporkan kepada user (jangan mencoba melewati verifikasi secara otomatis).

2. **Saring Hasil Search Sebelum Scrape**:
   - Baca `<course_dir>/sources/web/search_results.json` (atau daftar URL dari Opsi A).
   - Periksa `title`, `display_url`, dan `snippet` tiap URL. Jika ada URL yang jelas di luar cakupan atau salah jenjang, catat URL tersebut ke `rejected_urls` di `sources_manifest.json` dan **jangan di-extract**.

3. **Jalankan Extract**:
   ```bash
   # Dari search_results.json:
   python3 <SKILL_DIR>/scripts/extract.py \
     --input "<course_dir>/sources/web/search_results.json" \
     --output-dir "<course_dir>/sources/web" \
     --manifest "<course_dir>/sources_manifest.json" \
     --urls <daftar_url_terpilih>

   # Atau langsung dari URL hasil search_web:
   python3 <SKILL_DIR>/scripts/extract.py \
     --output-dir "<course_dir>/sources/web" \
     --manifest "<course_dir>/sources_manifest.json" \
     --query "<query>" --tag "<tag>" \
     --urls <url_1> <url_2>
   ```
   - Default engine extract memakai `cloakbrowser` dan `Readability.js`.
   - Jika `markdownify` belum terpasang di Python aktif, parser Markdown bawaan (termasuk tabel) di `extract.py` akan berjalan otomatis sebagai fallback.
   - Jika halaman web menampilkan gerbang anti-bot/CAPTCHA/Cloudflare, `extract.py` akan mendeteksi dan melewatinya secara bersih tanpa mencoba bypass.

### Langkah 4: Susun Daftar Kurasi (`sources_manifest.json` & `sources_review.md`)
1. Jalankan deteksi kesesuaian jenjang secara deterministik (0 token) pada seluruh sumber yang terkumpul:
   ```bash
   python3 <SKILL_DIR>/scripts/manage_manifest.py check-grade \
     --course-dir "<course_dir>" \
     --target-level "<jenjang_target>"
   ```
2. Baca secara ringkas setiap artikel hasil extract di `<course_dir>/sources/web/articles/`.
3. Lengkapi setiap entri di `sources_manifest.json` sesuai skema [manifest_schema.json](references/manifest_schema.json):
   - `id`, `type` (`"local"` | `"web"`), `title`, `url` (jika web — wajib full URL halaman), `file_path` (relatif terhadap `<course_dir>`), `tag`
   - `summary`: ringkasan 2–3 kalimat isi sumber
   - `scope_check`: `extract.py` mengisi `"pending"` secara default; perbarui setelah membaca ringkas menjadi `"in_scope"` | `"partial"` | `"out_of_scope_suspect"` beserta `scope_note` singkat (mis. *"terlalu mendalam / level universitas"*)
   - `grade_fit` & `allowed_depth`: hasil `check-grade` mengisi `"exact_match"` | `"too_basic"` | `"too_advanced"` | `"mixed_general"`. Untuk sumber umum seperti Wikipedia (`mixed_general`/`too_advanced`) yang faktanya akurat dan tetap ingin dipakai, **wajib isi `allowed_depth`** (mis. *"ambil definisi dan ciri umum SMP saja; potong bahasan molekuler SMA/Kuliah"*).
   - `status`: `"pending_review"` untuk sumber web baru (atau `"approved"` untuk sumber lokal yang dikonfirmasi).
4. Bangun/perbarui `<course_dir>/sources_review.md` dan validasi manifest secara deterministik:
   ```bash
   python3 <SKILL_DIR>/scripts/manage_manifest.py review --course-dir "<course_dir>"
   python3 <SKILL_DIR>/scripts/manage_manifest.py validate --course-dir "<course_dir>"
   ```

### Langkah 5: Berhenti untuk Kurasi User
**WAJIB berhenti di tahap ini sebelum masuk ke `course-02-outline`.**
Tampilkan ringkasan `sources_review.md` kepada user dan tanyakan:
1. Sumber web mana yang **disetujui** (`approved`)?
2. Sumber mana yang harus **dihapus/ditolak** (`rejected` — simpan URL-nya di `rejected_urls` pada `sources_manifest.json` agar tidak terunduh ulang)?
3. Apakah perlu **search ulang / tambah query** untuk sub-topik yang masih kosong?

Setelah user memutuskan, perbarui status secara deterministik:
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py curate \
  --course-dir "<course_dir>" \
  --approve <id_disetujui...> \
  --reject <id_ditolak...>
```
Jika user meminta mengganti atau menambah sumber, ulangi Langkah 2–4 hanya untuk bagian yang kurang tersebut.

---

## Mode Tambahan: Pengisian Celah dari Tahap Berikutnya (*Incremental Re-Collect*)
Skill ini dapat dipanggil ulang kapan saja ketika `course-02-outline` atau `course-03-split` mendeteksi bahwa informasi untuk bab/sub-bab tertentu masih kurang lengkap:
1. Terima daftar `missing_topics` / sub-bab yang bahannya kurang beserta `<course_dir>`.
2. Jalankan Langkah 2–4 **hanya untuk query spesifik sub-bab tersebut** dengan tetap memakai `--append` pada `search.py` dan `--manifest "<course_dir>/sources_manifest.json"` pada `search.py` & `extract.py` (URL yang sudah ada atau `rejected` otomatis dilewati, dan nomor file `article_XX.md` otomatis berlanjut).
3. Minta kurasi user hanya untuk sumber baru yang ditambahkan (`pending_review` → `approved` / `rejected`), lalu kembalikan ke `course-02-outline` untuk memperbarui `source_refs` dan `coverage_status`.
