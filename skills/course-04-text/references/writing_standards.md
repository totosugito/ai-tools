# Standar Penulisan, Pedagogi & Notasi (`course-04-*`)

Berlaku global untuk **`TIPE_TEXT`**, **`TIPE_SOAL`**, dan **`TIPE_VIDEO`** sebagai sumber aturan tunggal (jangan duplikasi di `SKILL.md`).

> Untuk aturan visual, tema, granularitas (`full` / `per_item_icon` / `per_item_spot`), dan ukuran gambar 4 tier, baca **[visual_standards.md](visual_standards.md)** saat `illustration_pct > 0` atau unit memerlukan gambar.

---

## 1. Bahasa, Pedagogi & Notasi Ilmiah
1. **Bahasa Indonesia Baku & Mengalir (EYD):** Jelas, ramah-edukatif layaknya guru di kelas, langsung masuk konteks tanpa basa-basi klise (*"Halo adik-adik!"*, *"Apa kabar teman-teman?"*), dan jauhi jargon di luar `target_level`.
2. **Pedagogi Inklusif (Untuk Semua Tingkat Pemahaman):**
   - **Alur *Konkret → Visual → Abstrak* (CRA):** Mulai setiap konsep baru dari situasi nyata sehari-hari (suhu, ketinggian, untung-rugi, benda konkret) dan visualnya terlebih dahulu sebelum memperkenalkan simbol, notasi, atau rumus.
   - **Penjelasan Bertahap (*Micro-scaffolding*):** Sajikan satu ide per paragraf pendek (2–4 kalimat) tanpa loncatan logika. Pada contoh penyelesaian, jelaskan **alasan di balik tiap langkah** (*mengapa langkah ini dilakukan*), bukan sekadar baris hitungan.
   - **Antisipasi Titik Bingung:** Gunakan `> **Peringatan:**` secara proaktif pada miskonsepsi yang paling sering dialami siswa (misalnya perbandingan nilai negatif atau perbedaan tanda operasi).
3. **Ketepatan Ilmiah (Anti-Slang Mekanis):** Dilarang ungkapan mekanis di teks, pembahasan, maupun voiceover:
   - ❌ *"angka 3 dicoret"* → ✅ *"faktor 3 pada pembilang dan penyebut saling membagi habis ($\frac{3}{3} = 1$)"*
   - ❌ *"basis dan pangkat saling menghilangkan"* → ✅ *"berdasarkan sifat logaritma $\log_{a}(a^{p}) = p$, nilainya sama dengan $p$"*
   - ❌ *"masuk ke perut fungsi"* → ✅ *"disubstitusikan ke dalam fungsi $f$"*
   - ❌ *"kurva tabrakan"*, *"menembus dinding parabola"*, *"garis meleset"* → ✅ *"berpotongan"*, *"di daerah dalam parabola"*, *"tidak memotong kurva"*
3. **Notasi & Referensi:** Cetak tebal **`**istilah kunci**`** saat pertama muncul; cetak miring `*Nama ilmiah*`; gunakan subscript Unicode (`CO₂`, `H₂O`) dalam narasi. Setiap URL referensi eksternal **wajib berupa full URL halaman/artikel spesifik** (memiliki path/slug), **dilarang** hanya menuliskan domain utama.

---

## 2. Callout Ramah View (BlockNote `alert`)
Gunakan **4 prefix baku** (isi callout langsung pada baris yang sama; untuk `> **Tip:**` soal berparameter pakai rumus umum tanpa `{{...}}` atau angka satu soal):
- `> **Tip:** ...` (`"tip"`) — trik cepat / jembatan ingatan
- `> **Info:** ...` (`"info"`) — fakta nyata / konteks tambahan
- `> **Peringatan:** ...` (`"warning"`) — miskonsepsi umum
- `> **Sukses:** ...` (`"success"`) — ringkasan verifikasi akhir

---

## 3. Persamaan Matematika & Larangan HTML
1. **Dilarang HTML Mentah** (`<table>`, `<tr>`, `<td>`, `<th>`, `<div>`, `<br>`); pakai tabel GFM Markdown atau bullet list.
2. **Persamaan Vertikal (`$$\begin{aligned} ... \end{aligned}$$`):** Pecah persamaan berantai memakai `&=`, maksimal 1 `=` per baris, variabel ruas kiri cukup di baris pertama (kecuali penyederhanaan dua sisi / pembalikan `\implies`), tulis rumus umum sebelum substitusi angka.
3. Jangan taruh `\quad \text{(...)}` di dalam `$$...$$`, jangan pakai elipsis malas (`x^2... = 0`), jangan bersarang `\begin{aligned}`, dan bungkus placeholder dalam sub/superscript dengan kurung kurawal ganda (`_{{{var}}}` / `^{{{var}}}`).
