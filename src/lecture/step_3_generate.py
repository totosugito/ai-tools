import argparse
import os
import glob
from openai import OpenAI
from dotenv import load_dotenv

# Load .env file from the workspace root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

# 9router API configuration
API_URL = os.environ.get("NINEROUTER_API_URL", "http://localhost:20128/v1")
API_KEY = os.environ.get("NINEROUTER_API_KEY", "sk-9f16b388e5934aec-tpyz9p-4fc223bf")
MODEL = os.environ.get("NINEROUTER_MODEL", "thinking")

def generate_lecture(dir_name, language="en"):
    articles_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", dir_name, "articles")
    output_file = os.path.join(os.path.dirname(__file__), "..", "..", "data", dir_name, "final_lecture.md")
    local_prompt_path = os.path.join(os.path.dirname(__file__), "..", "..", "data", dir_name, "prompt.md")

    print(f"Membaca artikel yang telah diekstrak di {articles_dir}...")
    articles_content = ""
    
    file_paths = glob.glob(os.path.join(articles_dir, "*.md"))
    if not file_paths:
        print("Tidak ada artikel yang ditemukan. Silakan jalankan step_2_extract.py terlebih dahulu.")
        return
        
    for path in file_paths:
        with open(path, "r", encoding="utf-8") as f:
            articles_content += f.read() + "\n\n" + ("="*80) + "\n\n"
            
    print(f"Berhasil memuat {len(file_paths)} artikel. Total panjang: {len(articles_content)} karakter.")
    
    # 2. Siapkan prompt
    default_prompt_id = (
        "Anda adalah seorang profesor ahli. Saya memberikan Anda beberapa artikel sumber. "
        "Sintesis informasi tersebut dan buatlah naskah kuliah komprehensif berdurasi 45 menit, "
        "yang dibagi menjadi Pendahuluan, 3 Konsep Utama, dan Kesimpulan. "
        "Gunakan bahasa Indonesia yang baik dan benar. "
        "Jika ada gambar (format Markdown `![alt](url)`) yang relevan dari sumber, pastikan untuk menyertakannya di naskah kuliah. "
        "Harap kutip sumber Anda menggunakan URL yang disediakan di bagian atas artikel. "
        "Format hasil akhir dengan rapi menggunakan Markdown."
    )

    default_prompt_en = (
        "You are an expert professor. I am providing you with several source articles. "
        "Synthesize this information and create a comprehensive 45-minute lecture script, "
        "divided into an Introduction, 3 Key Concepts, and a Conclusion. "
        "Use proper English language. "
        "If there are relevant images (Markdown format `![alt](url)`) from the sources, make sure to include them in the lecture script. "
        "Please cite your sources using the URLs provided at the top of the articles. "
        "Format the final output neatly using Markdown."
    )

    lang_name = "English" if language == "en" else "Indonesian (Bahasa Indonesia)"
    default_prompt = default_prompt_en if language == "en" else default_prompt_id

    if os.path.exists(local_prompt_path):
        print(f"Membaca prompt kustom dari {local_prompt_path}...")
        with open(local_prompt_path, "r", encoding="utf-8") as f:
            system_prompt = f.read().strip()
        # Force the language specified in the CLI parameter
        system_prompt += f"\n\nCRITICAL: You must write the entire output, including the lecture content and all interactive components, in {lang_name}."
    else:
        print(f"Menggunakan prompt default ({lang_name})...")
        system_prompt = default_prompt
    
    # 3. Panggil API menggunakan library OpenAI resmi
    print(f"Mengirim permintaan ke 9router API ({API_URL}) menggunakan model '{MODEL}' (language={language.upper()})...")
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
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(lecture_text)
            
        print(f"\nSukses! Naskah kuliah berhasil dibuat dan disimpan di {output_file}")
        
    except Exception as e:
        print(f"Terjadi kesalahan saat memanggil API: {e}")

def main():
    parser = argparse.ArgumentParser(description="Generate synthesized lecture from articles in a query folder.")
    parser.add_argument("--dir", type=str, help="The query directory name (e.g. 'sejarah_pramuka')")
    parser.add_argument("--language", "-l", choices=["en", "id"], default="en", help="Language for the output lecture (default: en)")
    args = parser.parse_args()

    dir_name = args.dir
    if not dir_name:
        dir_name = input("Enter query directory name (e.g. 'sejarah_pramuka'): ").strip()
        if not dir_name:
            print("Error: Directory name is required.")
            return

    generate_lecture(dir_name, language=args.language)

if __name__ == "__main__":
    main()

