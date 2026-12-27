---
name: course-01-collect
description: Kumpulkan & kurasi sumber lokal/web ke folder course (Langkah 0 default + kurasi user) sebelum menyusun outline.
---

# Course 01: Collect & Curate Sources

Menjalankan **Tahap 1**: menginisialisasi parameter default course, mengumpulkan bahan lokal/web ke `<course_dir>`, dan menghentikan alur untuk kurasi user sebelum outline disusun.

## Input & Kebijakan Sumber
- **Base Direktori Data Default:** `/media/toto/backup/Build/ai-result`
  - **Input Lokal Default:** `/media/toto/backup/Build/ai-result/input/` *(sumber mentah PDF/DOCX/MD bila user tidak menunjuk path lain)*.
  - **Output Course (`<course_dir>`) Default:** `/media/toto/backup/Build/ai-result/courses/<slug_course>/`.
  - **Asset Bank Global Default:** `/media/toto/backup/Build/ai-result/asset-bank/`.
- **Input:** topik course, lokasi `<course_dir>` *(default di bawah `/media/toto/backup/Build/ai-result/courses/<slug_course>/`)*, dan *(opsional)* file/folder sumber lokal *(default dicek dari `/media/toto/backup/Build/ai-result/input/` bila ada)*.
- **Text-Only & Full URL:** untuk sumber web, **hanya ekstrak artikel `text/html` → Markdown** (jangan unduh PDF/PPT/DOCX/video/audio atau platform slide/video). Setiap URL sumber & atribusi gambar **wajib full URL halaman spesifik** (bukan domain utama saja).

## Struktur Output `<course_dir>`
`sources/local/`, `sources/web/{search_results.json, articles/, articles/images/}`, `sources_manifest.json`, dan `sources_review.md`.

---

## Alur Kerja

### Langkah 0: Konfirmasi Parameter Default Course (Wajib di Awal)
Baik ada bahan lokal maupun tidak, **tampilkan ringkasan default aktif** terlebih dahulu agar user cukup menyetujui atau mengubah bagian tertentu saja:

| Parameter | Nilai Default Aktif | Dapat Diubah? |
| :--- | :--- | :--- |
| **Folder Input Lokal** | `/media/toto/backup/Build/ai-result/input/` *(bila ada bahan lokal)* | Ya |
| **Folder Output (`<course_dir>`)** | `/media/toto/backup/Build/ai-result/courses/<slug_course>/` | Ya |
| **Asset Bank Global** | `/media/toto/backup/Build/ai-result/asset-bank/` | Ya |
| **Jenjang & Cakupan** | Sesuai `target_level` (`SD`/`SMP`/`SMA`/`UMUM`) & `scope` bahan lokal/survei | Ya |
| **Porsi Ilustrasi (`illustration_pct`)** | **`SD: 75%`**, **`SMP: 50%`**, **`SMA: 35%`**, **`UMUM: 25%`** | Ya (`0–100%`) |
| **Tema & Backend Ilustrasi (`theme.json`)** | Disimpan 1 kali di `<course_dir>/content/charts/theme.json`: format **`webp` (Smart WebP: cover lossy q82, diagram `pngquant 128 + lossless`)**, `sprite_backend`: **`auto`** (`comfyui-qwen` lokal jika tersedia, atau `external` / `none`) | Ya (`comfyui-qwen` / `external` / `none`) |
| **Granularitas & Ukuran Visual** | Otomatis (`full` / `per_item_icon` inline tabel / `per_item_spot`), **4 tier** dari `theme.json` (`<=48px`–`1120px`) | Ya |
| **Komposisi Unit & Format Soal** | `TIPE_TEXT` + `TIPE_SOAL` per sub-bab *(video opsional)*; bank soal auto-grading (`5` tampil, pool `5–10+`) | Ya |

Tanyakan singkat konfirmasi user, lalu inisialisasi manifest (dan kontrak visual `theme.json` bila `illustration_pct > 0`) secara deterministik:
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py init \
  --course-dir "<course_dir>" --topic "<topik>" --target-level "<jenjang>" [--illustration-pct <0..100>]

# Inisialisasi 1 kontrak visual course (tidak diduplikasi ke manifest/outline/plan):
python3 ~/.claude/skills/school-illustrator/scripts/init_theme.py \
  --course-dir "<course_dir>" --grade-profile "<SD|SMP|SMA|UMUM>" --sprite-backend "<auto|comfyui-qwen|external|none>"
```

### Langkah 1: Cek & Baca Data Lokal Terlebih Dahulu
1. Jika ada sumber lokal (PDF/DOCX diekstrak ke teks/Markdown di `<course_dir>/sources/local/` lebih dulu), daftarkan:
   ```bash
   python3 <SKILL_DIR>/scripts/manage_manifest.py add-local --course-dir "<course_dir>" --files <daftar_file_lokal>
   ```
2. Baca materi lokal untuk memetakan **jenjang**, **batas cakupan (`scope`)**, dan **celah (*gap*)** yang perlu dilengkapi dari web.
3. Jika tidak ada data lokal dan jenjang/cakupan belum jelas, tanyakan singkat sebelum pencarian luas.

### Langkah 2: Rumuskan Topik & Query Terarah
1. Normalisasi istilah topik ke istilah kurikulum yang tepat bila perlu.
2. Turunkan **3–6 query pencarian** (`3–5` hasil/query) yang eksplisit menyertakan jenjang & kurikulum (jika belum ada bahan lokal, lakukan 1 query survei dulu).
3. **Jangkar Foto Nyata Berlisensi Bebas (`illustration_pct >= 50`, Opsional tapi Dianjurkan):** Jika topik punya objek dunia nyata kuat (gunung, termometer, jembatan, sel, dll.), cari **1–2 foto nyata berlisensi bebas** (`CC0` / `CC-BY` / `CC-BY-SA`, mis. di `commons.wikimedia.org`) dengan `search_web`, catat URL halaman berkas penuh (`https://commons.wikimedia.org/wiki/File:...`) + lisensi/atribusi agar bisa disisipkan di awal bab oleh `course-04-text`.

### Langkah 3: Search, Saring, & Extract
- **Opsi A (Disarankan):** pakai tool web search bawaan agent (`search_web`) untuk mengumpulkan URL bersih, saring URL di luar cakupan ke `rejected_urls`, lalu jalankan `extract.py --urls ...`.
- **Opsi B (CLI mandiri):** gunakan `search.py` dan `extract.py` sesuai opsi lengkap & aturan fallback di [collect_cli_guide.md](references/collect_cli_guide.md). *(Jangan paralel saat memakai CloakBrowser; berhenti bila muncul CAPTCHA.)*

### Langkah 4: Cek Jenjang, Skor Kesesuaian, Review & Validasi Manifest
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py check-grade --course-dir "<course_dir>" --target-level "<jenjang_target>"
```
Perintah di atas otomatis menghitung `grade_fit`, `topic_relevance_pct`, `value_add_pct`, `confidence_pct`, dan `recommendation` (`recommended` / `optional` / `skip`). Baca ringkas artikel web, lengkapi `scope_check` / `allowed_depth` / `summary` / `curation_note` sesuai [manifest_schema.json](references/manifest_schema.json) (detail di [collect_cli_guide.md](references/collect_cli_guide.md)), lalu bangun tabel review dan validasi:
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py review --course-dir "<course_dir>"
python3 <SKILL_DIR>/scripts/manage_manifest.py validate --course-dir "<course_dir>"
```

### Langkah 5: Berhenti untuk Kurasi User
**WAJIB berhenti sebelum masuk ke `course-02-outline`.** Tampilkan `sources_review.md` dan tanyakan sumber mana yang disetujui (`approved`), ditolak (`rejected`), atau perlu dicari ulang, lalu simpan keputusan:
```bash
python3 <SKILL_DIR>/scripts/manage_manifest.py curate --course-dir "<course_dir>" --approve <id...> --reject <id...>
```

---

## Mode Tambahan: Incremental Re-Collect
Jika `course-02-outline` atau `course-03-split` menemukan `missing_topics`, jalankan ulang Langkah 2–4 **hanya untuk sub-topik tersebut** memakai `--append` dan `--manifest` (URL lama/`rejected` otomatis dilewati), lalu minta kurasi user untuk sumber baru saja.
