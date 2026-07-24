import argparse
import os
from openai import OpenAI
from dotenv import load_dotenv

# Load .env file from the workspace root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

# 9router API configuration
API_URL = os.environ.get("NINEROUTER_API_URL", "http://localhost:20128/v1")
API_KEY = os.environ.get("NINEROUTER_API_KEY", "sk-9f16b388e5934aec-tpyz9p-4fc223bf")
MODEL = os.environ.get("NINEROUTER_MODEL", "thinking")

def generate_prompt_file(dir_name, instruction, language="en"):
    output_file = os.path.join(os.path.dirname(__file__), "..", "..", "data", dir_name, "prompt.md")
    
    print(f"Mulai membuat prompt kustom untuk query/direktori: '{dir_name}'...")
    print(f"Instruksi pengguna: '{instruction}'")
    print(f"Bahasa naskah (Language): {language.upper()}")
    
    lang_name = "English" if language == "en" else "Indonesian (Bahasa Indonesia)"
    
    # Meta-prompt to instruct the model to generate a custom system prompt
    meta_system_prompt = (
        "You are an expert Prompt Engineer. "
        "Your task is to write a comprehensive and structured Markdown system prompt for an AI lecture/content generator.\n\n"
        "The system prompt you generate must specifically adhere to the following user instructions/requirements:\n"
        f"\"{instruction}\"\n\n"
        f"CRITICAL: The generated system prompt must explicitly force the content generation AI to write the entire output, lecture content, and interactive parts in {lang_name}.\n\n"
        "Ensure the generated system prompt covers these aspects dynamically based on the user's requirements:\n"
        "1. Role and Target Audience (Define the speaker's persona and target audience appropriately).\n"
        "2. Content Structure (Design the outline, sections/chapters, duration, introduction, key concept explanations, interactive exercises/questions, and conclusion).\n"
        "3. Language, Tone, and Style (Design the style of delivery—e.g., formal, conversational, technical—and specify the target language).\n"
        "4. Image Handling (Instruct the AI to locate local image references within the source articles—typically in the format `images/img_filename.ext`—and modify their paths to `articles/images/img_filename.ext` when embedding them into the output Markdown using the standard format `![alt](articles/images/img_filename.ext)` at relevant positions, so that they resolve correctly relative to the output file).\n"
        "5. Reference/Citation Handling (Instruct the AI to place source URLs as inline citations or links directly within the specific paragraphs or sections that discuss/relate to that information, rather than listing them at the top of the document).\n"
        "6. Factual Grounding (Instruct the AI that all generated content, historical/technical details, and factual claims must be strictly grounded in and derived from the provided source articles. It must avoid hallucinating, guessing, or introducing external facts not supported by the sources).\n"
        "7. Output Format (Clean Markdown formatting).\n\n"
        "Return ONLY the new prompt text ready to be used directly as a system prompt by the content generation AI. Do not include any introductory or concluding remarks of your own."
    )
    
    print(f"Mengirim permintaan ke 9router API ({API_URL}) menggunakan model '{MODEL}'...")
    
    client = OpenAI(
        base_url=API_URL,
        api_key=API_KEY
    )
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": meta_system_prompt},
                {"role": "user", "content": "Tolong buatkan system prompt terbaik berdasarkan kriteria di atas."}
            ]
        )
        
        prompt_text = response.choices[0].message.content.strip()
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(prompt_text)
            
        print(f"\nSukses! Prompt kustom berhasil dibuat dan disimpan di {output_file}")
        
    except Exception as e:
        print(f"Terjadi kesalahan saat memanggil API: {e}")

def main():
    parser = argparse.ArgumentParser(description="Generate a custom system prompt using AI based on user instructions.")
    parser.add_argument("--dir", type=str, help="The query directory name (e.g. 'pangeran_diponegoro')")
    parser.add_argument("--instruction", "-i", type=str, help="Instruction describing the lecture style, audience, or tone")
    parser.add_argument("--language", "-l", choices=["en", "id"], default="en", help="Language for the prompt and final lecture (default: en)")
    args = parser.parse_args()

    dir_name = args.dir
    if not dir_name:
        dir_name = input("Enter query directory name (e.g. 'pangeran_diponegoro'): ").strip()
        if not dir_name:
            print("Error: Directory name is required.")
            return

    instruction = args.instruction
    if not instruction:
        instruction = input("Enter instruction for the lecture (e.g. 'buat pembahasan untuk anak SD kelas 6'): ").strip()
        if not instruction:
            print("Error: Instruction is required.")
            return

    generate_prompt_file(dir_name, instruction, language=args.language)

if __name__ == "__main__":
    main()
