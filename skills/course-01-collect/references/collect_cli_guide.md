# Panduan CLI & Skema Kurasi (`course-01-collect`)

Baca panduan ini saat menjalankan script CLI pencarian/ekstraksi atau melengkapi entri `sources_manifest.json`.

---

## 1. Opsi Pencarian (`search.py`)
Gunakan bila agent tidak memakai tool pencarian web bawaan (`search_web`):
```bash
python3 <SKILL_DIR>/scripts/search.py \
  --output-dir "<course_dir>/sources/web" \
  --query "<query sub-topik>" \
  --tag "<label_sub_topik>" \
  --num-results 5 \
  --manifest "<course_dir>/sources_manifest.json" \
  --append
```
- **Engine tersedia:** `cloakbrowser` *(default; disarankan CloakBrowser 0.8.0+ yang sudah terdaftar via `python3 -m cloakbrowser login <key>`)*, `wikipedia` *(API resmi bebas anti-bot)*, `bing`, `playwright-chrome`, atau `playwright-chromium`.
- **`--append`:** wajib dipakai saat menjalankan beberapa query dalam satu course agar hasil ter-deduplikasi di `search_results.json`.
- **Konkurensi & Anti-Bot:** CloakBrowser free tier membatasi 1 sesi browser konkuren — jalankan `search.py` dan `extract.py` **berurutan** (jangan paralel). Bila muncul verifikasi/CAPTCHA, **berhenti segera** dan laporkan ke user (jangan coba bypass).

---

## 2. Opsi Ekstraksi (`extract.py`)
Saring `search_results.json` terlebih dahulu; catat URL di luar cakupan ke `rejected_urls` pada `sources_manifest.json` sebelum menjalankan ekstraksi:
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
- Default memakai `cloakbrowser` + `Readability.js`, dengan parser Markdown bawaan (termasuk tabel) sebagai fallback otomatis jika `markdownify` belum terpasang.
- Halaman dengan gerbang anti-bot/CAPTCHA/Cloudflare dilewati bersih tanpa bypass.

---

## 3. Pengisian Metadata `sources_manifest.json`
Lengkapi setiap entri di `sources_manifest.json` sesuai [manifest_schema.json](manifest_schema.json):
- `id`, `type` (`"local"` | `"web"`), `title`, `url` *(wajib full URL halaman, bukan domain saja)*, `file_path` *(relatif `<course_dir>`)*, `tag`, dan `summary` *(2–3 kalimat)*.
- `scope_check`: ubah dari `"pending"` menjadi `"in_scope"` | `"partial"` | `"out_of_scope_suspect"` + `scope_note` singkat.
- `grade_fit` & `allowed_depth`: diisi oleh `manage_manifest.py check-grade` (`"exact_match"` | `"too_basic"` | `"too_advanced"` | `"mixed_general"`). Untuk sumber umum (`mixed_general`/`too_advanced`) yang tetap akurat dan ingin dipakai, **wajib isi `allowed_depth`**.
- `topic_relevance_pct`, `value_add_pct`, `confidence_pct`, `recommendation`, & `curation_note`: otomatis dihitung oleh `check-grade` sebagai bantuan kurasi (`recommended` / `optional` / `skip`); `curation_note` boleh diperjelas oleh agent berdasarkan isi artikel.
- `status`: `"pending_review"` untuk sumber web baru; `"approved"` untuk bahan lokal yang dikonfirmasi.
