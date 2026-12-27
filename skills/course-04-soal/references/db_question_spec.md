# Spesifikasi Soal DB-Ready (`TIPE_SOAL` / `solution-format-spec`)

Spesifikasi ini menstandarkan format penyimpanan bank soal `TIPE_SOAL` di `<course_dir>/<questions_dir>/pool/qNN.md` dalam format Markdown terstruktur agar konsisten, mudah dikompilasi ke modul siswa, dan siap diolah lebih lanjut ke database di tahap berikutnya.

---

## 1. Tipe Soal yang Diizinkan (Auto-Grading Only)

**Hanya gunakan 3 tipe yang mendukung penilaian otomatis (abaikan `essay` & isian bebas):**

| `type` | Aturan Opsi & Penilaian | `maxScore` | `scoringStrategy` |
| :--- | :--- | :--- | :--- |
| `multiple_choice` | SD/SMP: 4 opsi, SMA: 5 opsi. Tepat 1 `- [x]`. | `1` | `"all_or_nothing"` |
| `multiple_select` | 4–5 opsi, minimal 2 `- [x]` yang benar. | Jumlah opsi benar (atau sesuai bobot) | `"partial"` atau `"all_or_nothing"` |
| `statement_reasoning` | Pernyataan pada `## Soal`, alasan (`SEBAB`) pada `## Alasan`, tepat 2 opsi: `- [x] Benar` / `- [ ] Salah` (atau sebaliknya). | `1` | `"all_or_nothing"` |

---

## 2. Format YAML Frontmatter per File (`q01.md`, `q02.md`, ...)

```yaml
---
type: multiple_choice          # multiple_choice | multiple_select | statement_reasoning
difficulty: medium             # easy | medium | hard
tags:                          # 1-3 tag Bahasa Indonesia; tag ke-1 WAJIB nama Bab utama
  - Klasifikasi Makhluk Hidup
  - Kingdom Fungi
maxScore: 1
scoringStrategy: all_or_nothing
requiredTier: free             # free | pro | enterprise
isActive: true
variableFormulas: null         # null untuk soal konseptual; objek {variables, solutions} untuk soal hitungan
---
```

### Aturan `variableFormulas` (Wajib untuk Soal Hitungan/Matematika/Fisika/Kimia)
- Jika soal murni konseptual/teori tanpa perhitungan angka acak, isi `variableFormulas: null`.
- Jika soal melibatkan perhitungan angka:
  - `variables`: daftar **minimal 5 set variasi angka** yang valid secara matematis (hindari pembagian nol/domain negatif), sertakan variabel pengecoh (`opt1`, `opt2`, ...). Lakukan pengecekan substitusi balik untuk menjamin akurasi tiap set.
  - `solutions`: ekspresi MathJS murni dengan nama variabel telanjang (tanpa `{{}}`, tanpa awalan `Math.`, **dilarang keras** ternary `? :`, perbandingan `===`, penggabungan string `+ '' +`, atau string jawaban teks di `solutions`).
  - Bila persamaan bervariasi tanda (+/- atau koefisien 1), simpan string persamaan final utuh langsung di dalam masing-masing objek `variables` (mis. `eq_str: "x^2 - 3x"`), lalu panggil `{{eq_str}}` di Markdown.
  - **Format Pemisah Ribuan Nominal Uang (`Rp`):** Setiap nominal uang $\ge 1.000$ **wajib** memakai awalan `Rp` / `\text{Rp}` (mis. `$\text{Rp}{{awal}}$`, `$\text{Rp}{{sisa}}$`) agar `compile_soal_md.py` otomatis menyisipkan pemisah titik ribuan (`\text{Rp}1.000.000`, `-\text{Rp}250.000`), atau sediakan variabel tampilan berpemisah titik (mis. `pinjam_rp: "1.000.000"`) / satuan `ribu rupiah` agar tidak muncul angka rapat tanpa titik (`Rp1000000`).
  - Jika `{{var}}` masuk subscript/superscript LaTeX, wajib `_{{{var}}}` / `^{{{var}}}`.

---

## 3. Struktur Markdown Body per File Soal

1. **`## Soal`**
   - Teks soal (dengan placeholder `{{...}}` jika berparameter).
   - **Gambar stimulus** (grafik ECharts, diagram `school-illustrator`, ilustrasi, foto ber-atribusi) diletakkan **di dalam `## Soal`** sesuai posisi relatif terhadap pertanyaan. Tautkan relatif terhadap file `pool/qNN.md` (mis. `![Deskripsi grafik gerak lurus](../../../images/grafik_glbb.png)` dari `content/soal/<bab>_<subbab>/pool/`), sertai caption informatif (`*Gambar: <deskripsi isi>.*` untuk grafik ECharts, atau tambah `(Diagram 2D internal; ilustrasi dasar dibuat dengan AI)` / `(Ilustrasi dibuat dengan AI)` / `(Sumber: [Nama](URL))` bila relevan), dan untuk soal identifikasi bagian gunakan `school-illustrator` mode `annotated-callout` (`quiz_mode: true`) dengan titik + garis 2 segmen + nomor warna `1, 2, 3...`. **Jangan mengulang gambar stimulus soal di `## Pembahasan`.**
2. **`## Alasan`** *(khusus `type: statement_reasoning`)*
   - Berisi kalimat alasan (`SEBAB ...`) yang dinilai hubungannya dengan pernyataan pada `## Soal`.
3. **`## Opsi`**
   - Format checkbox standar tanpa label huruf `A./B./C.` (UI sistem mengacak urutan opsi):
     ```markdown
     ## Opsi

     - [ ] Opsi pengecoh 1
     - [x] Jawaban benar
     - [ ] Opsi pengecoh 3
     - [ ] Opsi pengecoh 4
     ```
   - Untuk `statement_reasoning`:
     ```markdown
     ## Opsi

     - [x] Benar
     - [ ] Salah
     ```
4. **`## Pembahasan: Cara Konseptual`** *(WAJIB)*
   - **Khusus soal hitungan / penalaran kuantitatif multi-langkah**, ikuti struktur *student-first*:
     - `**Diketahui:**` (bullet list persis seperti soal + ekstrak info implisit mis. *"dilepas" → v₀ = 0*; **tanpa konversi dini** di sini)
     - `**Ditanya:**`
     - `**Konsep dan Rumus Dasar:**` (daftar bernomor `1.`, `2.`, ... bila ≥2 konsep)
     - `**Langkah Penyelesaian:**` (callout `> **Tip:**` umum tanpa `{{...}}` bila membantu; pakai `### 🔹 Langkah 1: ...`, `### 🔹 Langkah 2: ...` bila ≥2 langkah; 1 langkah cukup paragraf)
   - **Khusus soal konseptual non-hitungan** (Biologi, konsep teori, klasifikasi), cukup uraikan penjelasan konsep inti, cara menganalisis pernyataan/pilihan, serta alasan mengapa pengecoh salah secara ramah dan runtut (tidak perlu memaksakan `**Diketahui:**`/`**Ditanya:**`).
   - **ATURAN KRITIS PENUTUP:** Dilarang menyebut huruf opsi (`"opsi A"`, `"jawaban C"`). Selalu tutup dengan kalimat kontekstual yang memuat pola `Jadi, ... adalah ...` agar lolos validator BlockNote/DB, misalnya:
     `Jadi, jawaban yang benar adalah **...**.`, `Jadi, hubungan pernyataan dan alasan tersebut adalah **Benar**.`, atau `Jadi, nilai dari ... adalah **${{answer}}$**.`.
5. **`## Pembahasan: Trik Cepat`** *(OPSIONAL)*
   - Sertakan **hanya** bila memang ada cara singkat yang sah secara ilmiah/matematis (bukan hafalan sembarang).
   - **Harus mandiri (*self-contained*):** tulis ulang fungsi/persamaan asli sebelum substitusi angka karena ditampilkan pada tab terpisah di UI.
   - Awali dengan `> **Tip:**` berisi rumus/aturan umum (tanpa `{{...}}`), lalu transisi per langkah yang tetap detail (tidak melompati langkah aljabar) dan akhiri `Jadi, ... adalah **...**.`.

---

## 4. Aturan Batch & Kualitas Bank Soal
- **Kuota & Rotasi:** UI menampilkan 5 soal per sesi (`display_count: 5`). Minimal **5 soal** unik dalam `pool/`; targetkan **8–10+ soal** bila cakupan materi memadai (dan untuk Evaluasi Bab/Akhir Course) agar rotasi efektif. Jika sub-bab sangat sempit, jangan memaksakan 10 soal dengan mengulang pola yang sama.
- **Anti-Duplikat Pola (*Batch Duplicate Check*):** Tidak boleh ada dua soal dalam satu unit yang memiliki pola aljabar/pertanyaan dan alur penyelesaian identik (hanya beda angka atau nama spesies).
- **Visual Soal Anti-Monoton & Hemat Token:** Diusahakan minimal 1–3 soal (sekitar 20%–30% pool) dan contoh relevan di `examples.md` memanfaatkan grafik ECharts, diagram, ilustrasi berdimensi (`custom-scene`), atau tabel GFM Markdown—terutama saat soal mendeskripsikan sketsa lapangan/denah/celah/bayangan/kesebangunan. Untuk efisiensi token: prioritaskan ECharts pada geometri polos, pakai ulang sprite di `asset-bank/`, dan gunakan **1 gambar berlabel simbolik (`p`, `l`, `t`)** sebagai default pada soal `variableFormulas` (atau `img_path` per variasi hanya bila angka di gambar mutlak wajib berubah).
- **Gambar Pembahasan:** Boleh menambahkan grafik bantu baru di dalam `## Pembahasan` (mis. garis uji `g1`, `g2`), asal narasi secara eksplisit menyebut label dan warnanya secara sinkron.
