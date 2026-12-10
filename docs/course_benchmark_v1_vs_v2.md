# Benchmark & Perbandingan Pipeline Course: Versi 1 vs Versi 2

Dokumen ini mencatat hasil uji end-to-end topik **`Klasifikasi Makhluk Hidup: Sistem 5 Kingdom (IPA SMP)`** menggunakan pipeline skill [skills/](../skills/) antara **Versi 1 (baseline awal)** dan **Versi 2 (sesudah upgrade standar global bahasa, callout BlockNote, grafik ECharts + multi-visual, serta bank soal siap-DB)** pada workspace lokal `data/klasifikasi_makhluk_hidup/`.

---

## 1. Perbandingan Spesifikasi & Kualitas

| Aspek | Versi 1 (Baseline) | Versi 2 (Sesudah Upgrade) | Catatan Perubahan |
| :--- | :--- | :--- | :--- |
| **Jumlah Unit Konten** | 21 (`8 TEXT`, `4 VIDEO`, `9 SOAL`) | 21 (`8 TEXT`, `4 VIDEO`, `9 SOAL`) | Struktur Bab 1–5 + Evaluasi Akhir tetap |
| **Total Soal Latihan / Pool** | 37 soal *(3–4/sub-bab, 6 eval akhir)* | **66 soal unik** *(6–8/sub-bab, 10 eval akhir)* | **+78%** soal untuk rotasi `5` soal tampil per sesi |
| **Tipe Soal** | PG (`27`), Isian (`3`), Menjodohkan (`3`), Uraian (`4`) | **Auto-grading DB-ready only:** `multiple_choice` (`34`), `multiple_select` (`17`), `statement_reasoning` (`15`) | `0` soal `essay`/isian bebas |
| **Sebaran Kesulitan Soal** | Tidak terstruktur | `easy`: **12**, `medium`: **37**, `hard`: **17** | Seimbang di tiap unit |
| **Soal Berparameter (`variableFormulas`)** | 0 | **3 soal** (`01_01/q04`, `02_01/q06`, `99_00/q03`) @ ≥5 set variabel | Soal konseptual bersih dengan `variableFormulas: null` |
| **Kompatibilitas DB / BlockNote** | Belum format DB | **66 / 66 PASS** `build_blocknote_json.py` & `validate_questions.py` | Siap impor langsung ke DB tanpa konversi manual |
| **Blok Callout Ramah View** | 0 callout | **44 callout** BlockNote (`> **Info:**`, `> **Tip:**`, `> **Peringatan:**`, `> **Sukses:**`) | Memecah dinding teks di `TIPE_TEXT` & pembahasan soal |
| **Visual, Grafik & Multi-Gambar** | **8** gambar (`0` ECharts, maks 1/modul, **0** soal bergambar) | **12** gambar (`2` ECharts PNG + `9` ilustrasi internal + `1` Wikimedia), **17 soal** berstimulus gambar/grafik/tabel | Grafik memakai ECharts (`render_echarts.cjs`); modul kunci punya 2 visual |
| **Standar Bahasa Global** | Konsisten per skill saja | Global di `TEXT`, `SOAL`, & `VIDEO` (`writing_standards.md`) | Tanpa sapaan klise, bebas slang mekanis, bebas HTML mentah |

---

## 2. Perbandingan Ukuran Output & Estimasi Token (~4 karakter/token)

| Metrik | Versi 1 | Versi 2 | Perubahan |
| :--- | :--- | :--- | :--- |
| **Input Sumber Step 4 (`line_range`)** | 557.560 karakter (~**139.390 tok**) | 557.560 karakter (~**139.390 tok**) | **Tetap sama** (hemat dari 3.005.839 karakter utuh) |
| **Output LLM `TIPE_TEXT` (8 unit)** | 41.746 bytes (~10.437 tok) | **71.711 bytes** (~17.928 tok) | **+71,8%** (tambahan callout, analisis multi-visual, tabel GFM) |
| **Output LLM `TIPE_VIDEO` (4 unit)** | 16.880 bytes (~4.220 tok) | **20.946 bytes** (~5.237 tok) | **+24,1%** |
| **Output LLM `TIPE_SOAL`** | 38.982 bytes *(37 soal)* (~9.746 tok) | **147.812 bytes** *(66 `pool/q*.md` + 9 `examples.md`)* (~36.953 tok) | **+279%** *(jumlah soal +78%, format DB YAML + `Cara Konseptual` + `Trik Cepat` opsional)* |
| **Total Output Diciptakan LLM (Step 4)** | ~97.608 bytes (~**24.402 tok**) | **240.469 bytes** (~**60.117 tok**) | **2,46×** *(~2.863 tok/unit rata-rata)* |
| **Total 21 File Baca `content/*.md`** | 97.608 bytes | **243.625 bytes** *(terkompilasi via `compile_soal_md.py` 0 tok)* | **2,50×** |

---

## 3. Hasil Validasi Versi 2

1. **`validate_plan.py --strict-db`:** `Plan OK: 21 units validated (TIPE_SOAL=9, TIPE_TEXT=8, TIPE_VIDEO=4).`
2. **`validate_content.py --strict --strict-db`:** `Checked 21 done unit(s) in data/klasifikasi_makhluk_hidup. Content validation OK.`
3. **`exam-blocknote-converter` (`build_blocknote_json.py` + `validate_questions.py`) pada seluruh `9` subfolder `pool/`:**
   - `ALL PASSED: 66 BlockNote JSONs across 9 TIPE_SOAL units.` (**0 failed**, **0 warnings**).
   - Catatan perbaikan yang sudah diintegrasikan ke `db_question_spec.md` & `validate_content.py`: penutup `## Pembahasan: Cara Konseptual` wajib memakai pola `Jadi, ... adalah ...` agar lolos validator BlockNote.
