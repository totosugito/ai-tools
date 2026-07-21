import os
import glob
from openai import OpenAI

ARTICLES_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "articles")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "final_lecture.md")

# 9router API configuration
API_URL = "http://localhost:20128/v1"
API_KEY = "sk-9f16b388e5934aec-tpyz9p-4fc223bf"
MODEL = "thinking"

def generate_lecture():
    print("Membaca artikel yang telah diekstrak...")
    articles_content = ""
    
    file_paths = glob.glob(os.path.join(ARTICLES_DIR, "*.md"))
    if not file_paths:
        print("Tidak ada artikel yang ditemukan. Silakan jalankan poc_extract.py terlebih dahulu.")
        return
        
    for path in file_paths:
        with open(path, "r", encoding="utf-8") as f:
            articles_content += f.read() + "\n\n" + ("="*80) + "\n\n"
            
    print(f"Berhasil memuat {len(file_paths)} artikel. Total panjang: {len(articles_content)} karakter.")
    
    # 2. Siapkan prompt
    system_prompt = (
        "Anda adalah seorang profesor ahli. Saya memberikan Anda beberapa artikel sumber. "
        "Sintesis informasi tersebut dan buatlah naskah kuliah komprehensif berdurasi 45 menit, "
        "yang dibagi menjadi Pendahuluan, 3 Konsep Utama, dan Kesimpulan. "
        "Gunakan bahasa Indonesia yang baik dan benar. "
        "Jika ada gambar (format Markdown `![alt](url)`) yang relevan dari sumber, pastikan untuk menyertakannya di naskah kuliah. "
        "Harap kutip sumber Anda menggunakan URL yang disediakan di bagian atas artikel. "
        "Format hasil akhir dengan rapi menggunakan Markdown."
    )
    
    # 3. Panggil API menggunakan library OpenAI resmi
    print(f"Mengirim permintaan ke 9router API ({API_URL}) menggunakan model '{MODEL}'...")
    print("Proses ini mungkin memakan waktu beberapa menit tergantung kecepatan model...")
    
    client = OpenAI(
        base_url=API_URL,
        api_key=API_KEY
    )
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Berikut adalah artikel sumbernya:\n\n{articles_content}"}
            ]
        )
            
        lecture_text = response.choices[0].message.content
        
        # 4. Simpan output
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            f.write(lecture_text)
            
        print(f"\nSukses! Naskah kuliah berhasil dibuat dan disimpan di {OUTPUT_FILE}")
        
    except Exception as e:
        print(f"Terjadi kesalahan saat memanggil API: {e}")

if __name__ == "__main__":
    generate_lecture()
