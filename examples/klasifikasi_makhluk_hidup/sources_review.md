# Review Bahan Ajar — Klasifikasi Makhluk Hidup (Target: IPA SMP Kelas 7)

- **Topik Awal User:** `"Jenis makhluk hidup"` (tumbuhan, hewan, jamur, dll.)
- **Normalisasi Topik Kurikulum:** **Klasifikasi Makhluk Hidup — Sistem 5 Kingdom** (*Monera, Protista, Fungi, Plantae, Animalia*)
- **Jenjang Target:** **IPA SMP Kelas 7**
- **Data Lokal (`sources/local/`):** Kosong (belum ada modul lokal)

---

## Sumber Diterima (`approved`) — 11 Sumber

| ID | Judul | Tag | Catatan Batasan Cakupan (SMP) |
| :--- | :--- | :--- | :--- |
| `web_01` | [Kerajaan (biologi) - Wikipedia](https://id.wikipedia.org/wiki/Kerajaan_(biologi)) | `overview_5_kingdom` | Dipakai untuk konsep taksonomi kingdom & sistem 5 kingdom Whittaker; sejarah 6 kingdom / 3 domain hanya pengayaan singkat. |
| `web_02` | [Monera - Wikipedia](https://id.wikipedia.org/wiki/Monera) | `overview_5_kingdom` | Dipakai untuk ciri prokariotik, uniseluler, reproduksi dasar, bakteri & *Cyanobacteria*. |
| `web_03` | [Protista - Wikipedia](https://id.wikipedia.org/wiki/Protista) | `monera_protista_fungi` | Dipakai untuk ciri eukariotik sederhana & pengelompokan mirip hewan (Protozoa), mirip tumbuhan (alga), mirip jamur; lewati kladistik supergrup (SAR, Excavata). |
| `web_04` | [Tumbuhan - Wikipedia](https://id.wikipedia.org/wiki/Tumbuhan) | `plantae` | Dipakai untuk ciri Plantae & pembagian lumut (tak berpembuluh), paku, serta tumbuhan berbiji (*Gymnospermae* & *Angiospermae*); lewati evolusi genomik. |
| `web_05` | [Hewan - Wikipedia](https://id.wikipedia.org/wiki/Hewan) | `animalia` | Dipakai untuk ciri Animalia & pengelompokan filum utama; lewati embriologi & kladistik molekuler lanjut. |
| `web_06` | [Fungi - Wikipedia](https://id.wikipedia.org/wiki/Fungi) | `fungi_jamur` | Dipakai untuk ciri Fungi (dinding sel kitin, heterotrof, tidak berklorofil), peran dekomposer/fermentasi, & contoh umum; lewati taksonomi subfilum mikologi lanjut. |
| `web_08` | [Klasifikasi 5 Kingdom - Biologi UMA](https://biologi.uma.ac.id/2024/02/05/klasifikasi-makhluk-hidup-dalam-sistem-5-kingdom/) | `ipa_smp_kurikulum` | Dipakai sebagai kerangka ringkas & akurat untuk ke-5 kingdom. |
| `web_10` | [Klasifikasi Hewan Vertebrata dan Invertebrata - Kompas Skola](https://www.kompas.com/skola/read/2020/01/01/150000769/klasifikasi-hewan-vertebrata-dan-invertebrata?page=all) | `animalia_smp_google` | Dipakai untuk 5 kelas Vertebrata & ciri perbandingan Invertebrata; catatan koreksi: *Protozoa* termasuk Protista (bukan Animalia) dan *Arachnida* adalah kelas di filum *Arthropoda*. |
| `web_12` | [Contoh dan Ciri-Ciri Hewan Vertebrata - Tirto.id](https://tirto.id/contoh-dan-ciri-ciri-hewan-vertebrata-dari-pisces-hingga-mamalia-gwbn) | `vertebrata_5_kelas` | *(Tambahan loop balik)* Dipakai untuk rincian penutup tubuh, alat napas, suhu tubuh, dan cara berkembang biak 5 kelas Vertebrata. |
| `web_13` | [Klasifikasi Hewan Vertebrata, Ciri-ciri, dan Habitatnya - Kompas Skola](https://www.kompas.com/skola/read/2022/10/17/093000569/klasifikasi-hewan-vertebrata-ciri-ciri-dan-habitatnya?page=all) | `vertebrata_5_kelas` | *(Tambahan loop balik)* Dipakai untuk memperjelas ciri khas & habitat 5 kelas Vertebrata tingkat SMP. |
| `web_14` | [Mengenal Perbedaan Tumbuhan Lumut, Paku, dan Tumbuhan Berbiji - Ma'soem University](https://masoemuniversity.ac.id/artikel/mengenal-perbedaan-tumbuhan-lumut-paku-dan-tumbuhan-berbiji/) | `plantae_smp` | *(Tambahan loop balik)* Baris 1–106 sangat pas untuk contoh & tabel perbandingan Lumut, Paku, dan Berbiji tingkat SMP; abaikan baris 107–112 (info pendaftaran kampus). |

---

## Sumber Ditolak (`rejected`) — 3 Sumber + Pre-Scrape

| ID / URL | Judul | Alasan Penolakan |
| :--- | :--- | :--- |
| `web_07` | Ruangguru — Sistem Klasifikasi 5 Kingdom Whittaker | Mengandung kesalahan fakta pada pembagian Plantae (menukar tumbuhan berpembuluh vs tidak berpembuluh). |
| `web_09` | Halodoc — Kingdom: Pengertian dan Klasifikasi | Fokus artikel ke sudut pandang medis dan mengandung tautan promosi layanan dokter/suplemen. |
| `web_11` | Ruangguru — Contoh Hewan Avertebrata (Kelas 10) | Materi ditujukan untuk Biologi SMA Kelas 10 (lapisan & rongga tubuh), melebihi cakupan IPA SMP. |
| *(pre-scrape)* | `https://id.wikipedia.org/wiki/Telinga` | Di luar cakupan topik (organ anatomi, bukan klasifikasi makhluk hidup). |
| *(pre-scrape)* | Brainly (`tugas/1470015`), Academia (`29031718`), Roboguru forum | Forum tanya-jawab / login wall; sudah cukup diwakili artikel edukasi terkurasi (`web_12`, `web_13`). |
