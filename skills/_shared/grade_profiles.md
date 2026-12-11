# Profil Desain & Pedagogi per Jenjang (`grade_profiles`)

Satu pipeline skill melayani seluruh jenjang (`SD`, `SMP`, `SMA`, `UMUM`) melalui profil desain berikut agar porsi visual, gaya bahasa, dan kompleksitas soal otomatis menyesuaikan audiens.

---

## Matriks Profil Jenjang

| Aspek | `SD` (`SD/MI`, Kelas 1–6) | `SMP` (`SMP/MTs`, Kelas 7–9) | `SMA` (`SMA/SMK/MA/UTBK`) | `UMUM` (`Umum / Mahasiswa`) |
| :--- | :--- | :--- | :--- | :--- |
| **Porsi Visual `TIPE_TEXT`** | **Tinggi (`min_visuals >= 2`)**, wajib visual benda konkret + disarankan 1 banner `peta_materi*` di awal course | **Sedang (`min_visuals >= 1`)**, diagram proses/perbandingan/grafik dasar | **Presisi (`min_visuals >= 1`)**, prioritaskan grafik ECharts & skema analitis | **Fleksibel (`min_visuals >= 1`)**, diagram ringkas sesuai topik |
| **Visual Soal `TIPE_SOAL`** | **`visual_question_min >= 2`** per 5+ soal (kue, batang pecahan, timbangan, denah) | **`visual_question_min >= 1`** (diagram, tabel, grafik sederhana) | **`visual_question_min >= 1`** (kurva fungsi, vektor, tabel data, geometri presisi) | **`visual_question_min >= 1`** |
| **Keringkasan & Bahasa** | Sangat ringkas (`<= 22–24` kata/kalimat rata-rata, maks 2–3 kalimat/paragraf), analogi sehari-hari | Semi-formal komunikatif (`<= 28` kata/kalimat rata-rata), kenalkan istilah ilmiah + definisi | Akademis-mengalir (`<= 34` kata/kalimat rata-rata), padat konsep & penalaran | Lugas-profesional, fokus inti konsep |
| **Gaya `theme.json`** | Cerah/pastel ramah anak, ikon konkret, minim teks di dalam gambar | Modern-edukatif, diagram terstruktur bersih | Clean-minimalis, kontras tinggi, bebas ornamen kekanak-kanakan | Bersih-netral, fokus keterbacaan |
| **Format Soal PG** | `4` opsi, konteks konkret keseharian | `4` opsi, seimbang konsep & aplikasi | `5` opsi, porsi HOTS & `variableFormulas` lebih tinggi + `Trik Cepat` bila sah | `4–5` opsi sesuai kebutuhan |
| **Halaman Utama (`README.md`)** | Ramah pelajar: Cover, Pengantar, Peta Materi, Tujuan, Daftar Isi, Cara Belajar *(laporan teknis di `COURSE_REPORT.md`)* | Ramah pelajar + Cara Belajar *(laporan teknis di `COURSE_REPORT.md`)* | Ringkas & fokus navigasi *(laporan teknis di `COURSE_REPORT.md`)* | Fokus navigasi *(laporan teknis di `COURSE_REPORT.md`)* |

---

## Cara Pakai di Pipeline

1. **`course-03-split`:** Tetapkan `"grade_profile"` (`"SD"` | `"SMP"` | `"SMA"` | `"UMUM"`) pada root `course_plan.json` berdasarkan `target_level`, lalu terapkan default `min_visuals` dan `visual_question_min` sesuai tabel di atas.
2. **`course-04-text` / `soal` / `video`:** Baca kolom profil yang sesuai sebelum menulis naskah atau meracik gambar agar kepadatan visual, panjang kalimat, dan jumlah opsi konsisten.
3. **`course-05-finalize`:** `validate_content.py` memakai profil ini untuk ambang panjang kalimat, jumlah opsi PG, dan peringatan kepadatan visual (`SD`); `build_index.py` menghasilkan `README.md` ramah pelajar (plus `Peta Materi` & `Cara Belajar`) serta memisahkan metadata teknis & tabel provenance ke `COURSE_REPORT.md`.
