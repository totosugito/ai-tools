# Profil Desain & Pedagogi per Jenjang (`grade_profiles`)

Satu pipeline skill melayani seluruh jenjang (`SD`, `SMP`, `SMA`, `UMUM`) melalui profil desain berikut agar porsi visual, gaya bahasa, dan kompleksitas soal otomatis menyesuaikan audiens.

---

## Matriks Profil Jenjang

| Aspek | `SD` (`SD/MI`, Kelas 1–6) | `SMP` (`SMP/MTs`, Kelas 7–9) | `SMA` (`SMA/SMK/MA/UTBK`) | `UMUM` (`Umum / Mahasiswa`) |
| :--- | :--- | :--- | :--- | :--- |
| **Default `illustration_pct`** | **`75%`** | **`50%`** | **`35%`** | **`25%`** |
| **Porsi Visual `TIPE_TEXT`** | **Tinggi (`min_visuals >= 2`)**, wajib visual benda konkret + disarankan 1 banner `peta_materi*` di awal course | **Sedang (`min_visuals >= 1`)**, diagram proses/perbandingan/grafik dasar | **Presisi (`min_visuals >= 1`)**, prioritaskan grafik ECharts & skema analitis | **Fleksibel (`min_visuals >= 1`)**, diagram ringkas sesuai topik |
| **Visual Soal `TIPE_SOAL`** | **`visual_question_min >= 2`** per 5+ soal (kue, batang pecahan, timbangan, denah) | **`visual_question_min >= 1`** (diagram, tabel, grafik sederhana) | **`visual_question_min >= 1`** (kurva fungsi, vektor, tabel data, geometri presisi) | **`visual_question_min >= 1`** |
| **Keringkasan & Bahasa** | Sangat ringkas (`<= 22–24` kata/kalimat rata-rata, maks 2–3 kalimat/paragraf), analogi sehari-hari | Semi-formal komunikatif (`<= 28` kata/kalimat rata-rata), kenalkan istilah ilmiah + definisi | Akademis-mengalir (`<= 34` kata/kalimat rata-rata), padat konsep & penalaran | Lugas-profesional, fokus inti konsep |
| **Gaya `theme.json`** | Cerah/pastel ramah anak, ikon konkret, minim teks di dalam gambar | Modern-edukatif, diagram terstruktur bersih | Clean-minimalis, kontras tinggi, bebas ornamen kekanak-kanakan | Bersih-netral, fokus keterbacaan |
| **Format Soal PG** | `4` opsi, konteks konkret keseharian | `4` opsi, seimbang konsep & aplikasi | `5` opsi, porsi HOTS & `variableFormulas` lebih tinggi + `Trik Cepat` bila sah | `4–5` opsi sesuai kebutuhan |
| **Halaman Utama (`README.md`)** | Ramah pelajar: Cover, Pengantar, Peta Materi, Tujuan, Daftar Isi, Cara Belajar *(laporan teknis di `COURSE_REPORT.md`)* | Ramah pelajar + Cara Belajar *(laporan teknis di `COURSE_REPORT.md`)* | Ringkas & fokus navigasi *(laporan teknis di `COURSE_REPORT.md`)* | Fokus navigasi *(laporan teknis di `COURSE_REPORT.md`)* |

---

## Pengaturan Fleksibel: `illustration_pct` (0–100%)

Field `illustration_pct` bersifat **opsional** dan menentukan porsi ilustrasi/gambar pada materi maupun soal. Jika tidak ditentukan user, nilainya otomatis mengikuti **Default `illustration_pct`** dari `grade_profile` (`SD: 75%`, `SMP: 50%`, `SMA: 35%`, `UMUM: 25%`), dan user tetap dapat mengubahnya kapan saja per course (`0–100%`).

| Rentang `illustration_pct` | `min_visuals` (`TIPE_TEXT`) | `visual_question_min` (`TIPE_SOAL`) | Gaya Visualisasi |
| :--- | :--- | :--- | :--- |
| **`0%`** | `0` | `0` | Teks murni & tabel Markdown GFM (tanpa gambar/diagram/cover) |
| **`1–30%`** | `0` | `1` | Visual minimal; utamakan teks/tabel ringkas, sisipkan visual hanya jika soal memerlukannya |
| **`31–60%`** | `1` | `1` | Porsi seimbang; 1 visual inti per sub-bab & minimal 1 soal bergambar |
| **`61–85%`** | `2` | `2` | Kaya visual (default `SD`); benda konkret, diagram, & minimal 2 soal bergambar |
| **`86–100%`** | `3` | `3` | Maksimal visual; hampir setiap konsep dan soal utama disertai ilustrasi/diagram |

---

## Cara Pakai di Pipeline

1. **`course-03-split`:** Tetapkan `"grade_profile"` (`"SD"` | `"SMP"` | `"SMA"` | `"UMUM"`) dan `"illustration_pct"` (`0–100`, default mengikuti tabel di atas jika tidak diubah user) pada root `course_plan.json` berdasarkan `target_level`, lalu terapkan default `min_visuals` dan `visual_question_min` sesuai tabel pemetaan `illustration_pct`.
2. **`course-04-text` / `soal` / `video`:** Baca kolom profil yang sesuai sebelum menulis naskah atau meracik gambar agar kepadatan visual, panjang kalimat, dan jumlah opsi konsisten.
3. **`course-05-finalize`:** `validate_content.py` memakai profil ini untuk ambang panjang kalimat, jumlah opsi PG, dan peringatan kepadatan visual (`SD`); `build_index.py` menghasilkan `README.md` ramah pelajar (plus `Peta Materi` & `Cara Belajar`) serta memisahkan metadata teknis & tabel provenance ke `COURSE_REPORT.md`.
