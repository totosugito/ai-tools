# Contoh & Benchmark Hasil Test: Klasifikasi Makhluk Hidup (IPA SMP)

Folder ini menyimpan hasil lengkap uji end-to-end pipeline skill **`course-01-collect` → `course-02-outline` → `course-03-split` → `course-04-*` → `course-05-finalize`** untuk topik awal *"Jenis makhluk hidup"* (dinormalisasi menjadi **Klasifikasi Makhluk Hidup: Sistem 5 Kingdom** tingkat **IPA SMP Kelas 7**).

> **Catatan:** Folder mentah `sources/` (artikel web & 93 gambar hasil scraping awal, ~15 MB) sengaja tidak ikut disimpan di repo git karena `data/` masuk `.gitignore`. Seluruh hasil kurasi (`sources_review.md`, `sources_manifest.json`), struktur (`outline.*`, `course_plan.*`), dan 21 file konten final + 8 gambar (`content/`) tersimpan utuh di sini sebagai referensi.

---

## Ringkasan Artefak
- [README.md](README.md) — Halaman utama course (cover, ringkasan, tujuan pembelajaran, batas cakupan, dan daftar isi berurutan).
- [sources_review.md](sources_review.md) & [sources_manifest.json](sources_manifest.json) — Hasil kurasi sumber (11 `approved`, 3 `rejected` + URL pre-scrape).
- [outline.md](outline.md) & [outline.json](outline.json) — Struktur silabus (5 Bab, 8 Sub-Bab, dengan `line_range` dan `source_citations`).
- [course_plan.md](course_plan.md) & [course_plan.json](course_plan.json) — Rencana unit bertipe (`8 TIPE_TEXT`, `9 TIPE_SOAL` termasuk Evaluasi Akhir, `4 TIPE_VIDEO` storyboard).
- `content/` — 21 file Markdown final (`<bab>_<subbab>_<TIPE>_<slug>.md` + `99_00_SOAL_evaluasi_akhir_course.md`) dan `content/images/` (8 gambar: 7 ilustrasi internal bebas watermark + 1 gambar referensi Wikimedia dengan atribusi URL).

---

## Hasil Pengukuran & Estimasi Token (~4 karakter/token)

| Tahap | Sumber / Output Terukur | Estimasi Token |
| :--- | :--- | :--- |
| **Step 1 (`course-01-collect`)** | `search.py` + `extract.py` (CloakBrowser `0.8.0`, 0 token LLM); total corpus 11 sumber `approved`: **853.515 karakter**. | ~5.000–15.000 tok *(kurasi ringkas)* |
| **Step 2 (`course-02-outline`)** | Output `outline.json` + `outline.md` (**29.679 karakter**). | Output ~**7.420 tok** |
| **Step 3 (`course-03-split`)** | Output `course_plan.json` + `course_plan.md` (**48.588 karakter**). | Output ~**12.147 tok** |
| **Step 4 (`course-04-*`, 21 unit)** | Baca sumber **tanpa `line_range`**: 3.005.839 karakter.<br>Baca sumber **dengan `line_range` + `unit_helper.py get`**: **557.560 karakter**.<br>Output 21 file konten: **97.299 karakter**. | Input sumber ~**139.390 tok** *(hemat ~81% dari ~751.460 tok)*<br>Output 21 file ~**24.325 tok** (~1.158 tok/unit) |
| **Step 5 (`course-05-finalize`)** | `validate_content.py --strict` & `build_index.py` (0 token LLM). | **0 tok** *(+ 7 ilustrasi via `image-generator`)* |

*(Estimasi di atas berasal dari jumlah karakter file di disk dan tidak mencakup biaya terpisah pemanggilan model pembuat gambar serta overhead sistem percakapan.)*
