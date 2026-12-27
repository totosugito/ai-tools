# Course Generation Skills Pipeline (`skills/`)

Kumpulan skill modular 5 tahap untuk menyusun materi kursus terstruktur (materi bacaan, bank soal siap-DB, storyboard video, aset visual, dan halaman indeks) dari bahan lokal dan artikel web terkurasi.

---

## 1. Alur Pipeline End-to-End

| Tahap | Skill | Output Utama | Gate / Validator |
| :--- | :--- | :--- | :--- |
| **1. Collect** | [course-01-collect](course-01-collect/SKILL.md) | `sources/local/`, `sources/web/articles/`, `sources_manifest.json`, `sources_review.md` | **Langkah 0 konfirmasi default** (`init --illustration-pct`), lalu **WAJIB berhenti** untuk kurasi user (`manage_manifest.py check-grade` & `validate` — wajib full URL) |
| **2. Outline** | [course-02-outline](course-02-outline/SKILL.md) | `outline.json`, `outline.md` | `validate_outline.py` + review struktur & jangkar kurikulum lokal *(loop balik ke Tahap 1 jika `needs_more_sources`)* |
| **3. Split** | [course-03-split](course-03-split/SKILL.md) | `course_plan.json`, `course_plan.md` | `validate_plan.py --strict-db` + penetapan `grade_profile` (`SD`/`SMP`/`SMA`/`UMUM`) |
| **4a. Text** | [course-04-text](course-04-text/SKILL.md) | `content/<bab>_<subbab>_TEXT_<slug>.md` | `unit_helper.py get/mark` (`--local-pct/--web-pct/--ai-pct`) + [writing_standards.md](_shared/writing_standards.md), [visual_standards.md](_shared/visual_standards.md) & [grade_profiles.md](_shared/grade_profiles.md) |
| **4b. Soal** | [course-04-soal](course-04-soal/SKILL.md) | `content/soal/<bab>_<subbab>/pool/q*.md`, `examples.md`, `content/<bab>_<subbab>_SOAL_<slug>.md` | `compile_soal_md.py` (soal + pembahasan berurutan) + [db_question_spec.md](course-04-soal/references/db_question_spec.md) |
| **4c. Video** | [course-04-video](course-04-video/SKILL.md) | `content/<bab>_<subbab>_VIDEO_<slug>.md` | Blueprint & storyboard video Markdown (`~2–2,5 kata/detik`, belum dirender ke MP4) |
| **5. Finalize** | [course-05-finalize](course-05-finalize/SKILL.md) | `README.md` (pelajar + Peta Materi) & `COURSE_REPORT.md` (tabel Lokal/Ref/AI), gambar teroptimasi | `validate_content.py --strict --strict-db`, `optimize_images.py`, `build_index.py` |

### Incremental Re-Collect Loop
Jika pada tahap `course-02-outline` atau `course-03-split` ditemukan sub-bab dengan `coverage_status == "needs_more_sources"`, panggil kembali `course-01-collect` hanya untuk topik di `missing_topics` dengan `--append` dan `--manifest` (URL yang sudah diekstrak atau ditolak otomatis dilewati), kurasi sumber baru, lalu perbarui `outline.json`.

---

## 2. Aturan Bersama & Sinkronisasi (`_shared/`)

- Sumber aturan tunggal ada di [_shared/writing_standards.md](_shared/writing_standards.md), standar visual di [_shared/visual_standards.md](_shared/visual_standards.md), profil jenjang di [_shared/grade_profiles.md](_shared/grade_profiles.md), dan helper unit di [_shared/unit_helper.py](_shared/unit_helper.py).
- Setiap skill `course-04-*` menyimpan salinan lokal di `references/` dan `scripts/` agar tetap mandiri (*self-contained*) saat dipasang via Skillshare.
- **Catatan loader skill:** Folder `_shared/` bukan skill mandiri (tidak berisi `SKILL.md`); pastikan loader/scanner skill mengabaikan direktori berawalan `_`.
- Setelah mengubah file di `_shared/`, sinkronkan dan verifikasi drift dengan:
  ```bash
  python3 skills/sync_shared_refs.py
  python3 skills/sync_shared_refs.py --check
  ```

---

## 3. Dependensi Skill Eksternal & Fallback

Pipeline ini fokus menghasilkan output **Markdown siap baca + storyboard video** (konversi BlockNote dan render MP4 dikerjakan pada fase terpisah) serta mendelegasikan pembuatan visual ke satu skill global di Skillshare:

| Skill Eksternal | Peran dalam Pipeline | Fallback Jika Tidak Terpasang |
| :--- | :--- | :--- |
| `school-illustrator` | Satu skill ilustrasi terpadu: grafik fungsi/Kartesius/geometri presisi & chart data via ECharts (`render_echarts.cjs`), diagram 2D terstruktur (`annotated-callout`, `versus-split`, `cycle`, `hierarchy-pyramid`, `winding-path`, `custom-scene`) dengan dukungan `theme.json`, serta sprite/cover & optimasi 4 tier | Gunakan ilustrasi raster via subagent `image-generator` atau tabel GFM Markdown sambil menjaga skala 1:1, caption deskriptif, dan tema di `content/charts/theme.json` |
| `exam-solution-generator` *(opsional)* | Penyelarasan gaya pembahasan *student-first* | Ikuti langsung kontrak di [db_question_spec.md](course-04-soal/references/db_question_spec.md) |

### Konvensi Direktori Data, `theme.json` & `asset-bank/` 3 Lapis
- **Base Direktori Data Default (`/media/toto/backup/Build/ai-result`):**
  - Input lokal default: `/media/toto/backup/Build/ai-result/input/`
  - Output course default (`<course_dir>`): `/media/toto/backup/Build/ai-result/courses/<slug_course>/`
  - Asset Bank global reusable: `/media/toto/backup/Build/ai-result/asset-bank/`
- **1 Course = 1 Tema:** Simpan konfigurasi palet/gaya visual course di `<course_dir>/content/charts/theme.json` dan pakai ulang di seluruh unit.
- **Penyimpanan 3 Lapis:**
  1. `<course_dir>/content/images/` — seluruh gambar final siap tampil (termasuk gambar soal berangka & chart).
  2. `/media/toto/backup/Build/ai-result/asset-bank/<mapel>/<kategori>/` & `/media/toto/backup/Build/ai-result/asset-bank/umum/<kategori>/` — sprite mentah polos bebas-teks yang *reusable* lintas course (disertai `index.json` per mapel/`umum`).
  3. `<course_dir>/asset-bank/` — bahan mentah khusus satu topik/course saja.

---

## 4. Dependensi Python, CLI, & Pengujian

- Daftar paket Python untuk script di `skills/` tersedia di [requirements-skills.txt](requirements-skills.txt):
  ```bash
  pip install -r skills/requirements-skills.txt
  ```
- **Fallback stdlib:** `manage_manifest.py`, `validate_outline.py`, `validate_plan.py`, `unit_helper.py`, `compile_soal_md.py`, `validate_content.py`, `build_index.py`, dan parser HTML/JPEG/PNG/YAML bawaannya tetap berjalan menggunakan Python 3.10+ stdlib saja.
- **CLI opsional untuk optimasi gambar:** `pngquant` (kompresi PNG 8-bit) serta ImageMagick (`magick`/`convert`) atau `ffmpeg` sebagai fallback resize PNG/JPEG di `optimize_images.py` saat `Pillow` belum terpasang.
- **Granularitas visual (`full` / `per_item_icon` / `per_item_spot`) & 4 tier ukuran gambar:** `icon` (`48 px` default, maks `128 px`), `compact` (`640 px`), `medium` (`840 px`), `wide` (`1120 px`) — dapat di-override per berkas lewat `<course_dir>/content/charts/image_sizes.json`.
- **Ekspor HTML Statis Opsional (`course-export-html` — manual, terpisah dari pipeline otomatis `01`–`05`):**
  Jalankan secara manual setelah course Markdown selesai untuk menghasilkan folder web statis bergaya Coursera (Tailwind CSS, KaTeX, pelacakan progres, dan kuis interaktif):
  ```bash
  python3 skills/course-export-html/scripts/build_html_course.py --course-dir "<course_dir>"
  ```
- **Menjalankan Automated Tests:**
  ```bash
  python3 -m unittest discover -s tests -v
  ```
