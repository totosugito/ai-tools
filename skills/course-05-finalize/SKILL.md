---
name: course-05-finalize
description: Validasi akhir seluruh unit course-04-*, optimasi gambar 4 tier, dan bangun README.md pelajar + COURSE_REPORT.md.
---

# Course 05 Finalize: Validate Content, Add Cover/Summary & Build Course Index

Skill ini menjalankan **Tahap 5 (Penutup)** setelah unit-unit di `course_plan.json` selesai dibuat oleh `course-04-*`.

## Prasyarat Input
- `<course_dir>/course_plan.json` (dan `<course_dir>/outline.json`).
- File konten di `<course_dir>/content/`.

---

## Alur Kerja

### Langkah 1: Validasi Kualitas & Kelengkapan Seluruh Unit
Jalankan script validator konten (ganti `<SKILL_DIR>` dengan path absolut folder skill ini):
```bash
python3 <SKILL_DIR>/scripts/validate_content.py --course-dir "<course_dir>" --strict-db
```
*(Gunakan tanpa `--strict-db` bila memvalidasi arsip kursus format lama sebelum migrasi bank soal DB.)*

Validator (`validate_content.py --strict-db`) memeriksa secara otomatis: kelengkapan unit `"done"`, kepatuhan `writing_standards.md`, `visual_standards.md` (gambar lokal/ikon tabel, full URL, tier ukuran), `grade_profiles.md`, kontrak bank soal DB & evaluasi aritmetika `variableFormulas` ([db_question_spec.md](../course-04-soal/references/db_question_spec.md)), serta tabel/rangkuman/storyboard/`## Referensi`.

Jika masih ada error atau unit `"planned"`, perbaiki unit bersangkutan menggunakan `course-04-*` terlebih dahulu.

### Langkah 2: Siapkan Gambar Cover & Ringkasan Course
1. Periksa `illustration_pct` di `course_plan.json` (jika `0`, lewati pembuatan cover/banner gambar) dan cek apakah sudah ada gambar cover di `<course_dir>/content/images/` (mis. `cover_<slug>.webp`).
   - Jika belum ada (dan `illustration_pct > 0`), buat gambar cover edukatif bebas watermark (mis. via skill `school-illustrator` / subagent `image-generator`, atau gunakan gambar berlisensi bebas) dan simpan ke `<course_dir>/content/images/cover_<slug>.webp`.
   - **Jika cover atau gambar di modul diambil dari sumber luar**, wajib sertakan link referensinya (`--cover-source "<URL>"` atau `cover_source_url` di `course_plan.json`, serta `*Sumber gambar: ...*` + entri di `## Referensi`).
2. Siapkan ringkasan eksekutif course (`--summary`, `--summary-file`, atau `course_summary` di `course_plan.json`/`outline.json`) yang menjelaskan gambaran besar isi course dalam 1–2 paragraf ramah pembaca.
3. **Kompresi & Optimasi Gambar Berbasis Tier untuk Web/HP (`Smart WebP` default, 0 token LLM):**
   Jalankan script optimasi untuk mengecilkan dan mengonversi aset ke **Smart WebP** default (sesuai `theme.json` `format: "webp"`: cover/foto memakai `WebP Lossy q=82`, sementara diagram/grafik/ikon memakai `pngquant 128 + WebP Lossless` agar teks tipis tetap setajam PNG) sesuai **4 tier** kepadatan konten (`icon <= 48 px` default / maks `128 px` untuk `icon_*`/`ikon_*`, `compact <= 640 px` untuk `*_simple_*`/`*_mini_*`/`*_soal_*`, `medium <= 840 px` default, `wide <= 1120 px` untuk `cover_*`/`peta_materi*` — atau override di `content/charts/image_sizes.json`; gunakan `--format png` jika butuh output PNG):
   ```bash
   python3 <SKILL_DIR>/scripts/optimize_images.py --course-dir "<course_dir>"
   ```

### Langkah 3: Bangun Halaman Pelajar (`README.md`) & Laporan Course (`COURSE_REPORT.md`)
Jalankan script pembuat indeks (0 token LLM):
```bash
python3 <SKILL_DIR>/scripts/build_index.py --course-dir "<course_dir>" \
  [--cover "<path_cover>"] [--cover-source "<URL_atau_kredit>"] \
  [--summary-file "<path_ringkasan.md>"]
```
Script ini akan menghasilkan dua berkas terpisah agar tampilan pelajar tetap bersih:
1. **`<course_dir>/README.md` (Halaman Pelajar):**
   - Judul Course & Jenjang
   - Gambar Cover Course (bila tersedia di `content/images/cover_*`)
   - Pengantar & **Peta Materi** (otomatis menyertakan `content/images/peta_materi*` bila tersedia)
   - Tujuan Belajar (*Yang Akan Kamu Pelajari*)
   - Daftar Isi lengkap per Bab → Sub-Bab
   - **Cara Belajar** (otomatis untuk profil `SD`/`SMP`) + tautan ke `COURSE_REPORT.md`
2. **`<course_dir>/COURSE_REPORT.md` (Laporan Kurikulum, Provenance & QA):**
   - `grade_profile`, komposisi modul (`TIPE_*`), dan **Batas Cakupan (`scope_boundaries`)**
   - **Ringkasan Sumber Materi & Aset Visual** (tabel persentase Lokal vs Ref. Web vs AI untuk materi & gambar per bab serta total course)
   - Status tiap unit & daftar lengkap `## Referensi`.

---

### Langkah 4: Independent Subagent QA Review (2 Lapis + Empati Persona Siswa)
Setelah validasi skrip dan `build_index.py` lulus, panggil **subagent dengan konteks segar** (`invoke_subagent` dengan `TypeName: "research"` atau `"self"`, `Model: "inherit"` atau `"pro"` untuk penalaran lebih ketat) untuk mengaudit kualitas konten dan visual dengan memposisikan diri sebagai **siswa usia target `grade_profile`** (mis. `SD`: 8–11 th, `SMP Kelas 7`: 12–13 th, `SMA`: 15–17 th):

1. **Lapis 1 — Pedagogical & Language Critic (Sudut Pandang Siswa):**
   - Baca seluruh modul di `<course_dir>/content/*.md` dan bank soal di `<course_dir>/content/soal/*/pool/q*.md`.
   - Periksa kepatuhan terhadap [writing_standards.md](../_shared/writing_standards.md) & [grade_profiles.md](../_shared/grade_profiles.md): apakah alur *Konkret → Visual → Abstrak* terasa alami, tidak ada loncatan logika, bahasa seperti guru di kelas (tidak kaku/terjemahan), pembahasan soal mudah diikuti, nominal uang memakai pemisah titik ribuan (`Rp1.000.000`), serta foto nyata berlisensi bebas memakai atribusi URL halaman berkas penuh.
2. **Lapis 2 — Multimodal Visual & Student-Persona QA (Wajib Inspeksi Semua Gambar + `qa_diagram.py`):**
   - Jalankan `qa_diagram.py --spec <spec> --output <img.webp> --theme-file <theme.json>` untuk mendeteksi ruang kosong berlebih (*whitespace* $> 22\%$), poster teks tanpa visual, tinggi berlebih (`> 460 px`), label kalimat panjang (`> 5` kata), dan kelengkapan tick sumbu.
   - Baca langsung **setiap gambar** di `<course_dir>/content/images/` menggunakan `read_file` dan posisikan diri sebagai **siswa usia target `grade_profile`** untuk menjawab **5 pertanyaan wajib** (`PASS` hanya jika semua `YA`):
     1. *Uji 5 Detik:* Apakah siswa langsung mengerti maksud gambar dalam 5 detik tanpa bingung oleh deretan simbol?
     2. *Daya Tarik & Ilustrasi Nyata:* Apakah gambar menarik (bukan titik polos/wireframe kotak saat soal bercerita tentang benda nyata seperti helikopter, kapal selam, bus)?
     3. *Kebenaran Alat Ukur & Kejelasan Matematis Diagram:* Jika menampilkan alat ukur (termometer, mistar, busur), apakah skalanya akurat seperti benda aslinya? Pada garis bilangan, apakah panah operasi mengikuti konvensi buku (panah lurus bertingkat untuk `+`/`-`/`×`), label panah hanya menyatakan **nilai panah itu sendiri** (`+3`, `-5`, bukan `+(-5)`), simbol tidak bertumpuk vertikal di atas satu sumbu, dan diagram FPB/KPK bebas duplikasi faktor?
     4. *Keseimbangan Gaya, Warna Serasi, & Panah/Tick Proporsional:* Apakah label menempel satu paket dengan ikonnya, warna ikon serasi dengan warna jalurnya (mis. Bus A biru–jalur biru), tick sumbu proporsional (~12 px, tidak kebesaran atau menembus titik), serta tanda minus/variabel (`−a`) terbaca jelas?
     5. *Badge Ringkas, Ukuran & Tinggi Proporsional, & Cover:* Apakah kalimat panjang sudah diganti badge angka (`1`, `2`) + nilai singkat, tinggi gambar konsep sederhana wajar (`<= 460 px`, pakai `compact` untuk Venn/pohon faktor agar tidak kebesaran di layar), bebas ruang kosong berlebih, dan cover *zero-text* mencerminkan topik bab?
3. **Laporan & Perbaikan (`QA_REVIEW.md`):**
   - Simpan hasil audit ke `<course_dir>/QA_REVIEW.md` dengan status **`PASS`** atau **`NEEDS_FIX`** per unit/gambar. **Wajib tulis 1 kalimat reaksi jujur persona siswa** untuk setiap gambar (mis. *"Sebagai siswa SMP kelas 7 (13 tahun), saya merasa..."*) sebelum menetapkan status agar audit tidak sekadar formalitas teknis.
   - Jika ada item berstatus `NEEDS_FIX`, perbaiki unit/gambar terkait, lalu jalankan ulang `validate_content.py --strict-db`, `optimize_images.py`, dan `build_index.py`.
