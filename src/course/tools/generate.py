import argparse
import os
import glob
import json

def generate_lecture_content(sub_chapter_dir: str, original_snippet: str = "") -> str:
    """
    Synthesizes the final lecture markdown for a specific sub-chapter based on scraped articles and the original book text.
    Returns the path to the generated lecture.md
    """
    from course.config.llm import get_llm_client
    from course.constants.paths import PROMPTS_DIR
    client, MODEL = get_llm_client()

    articles_dir = os.path.join(sub_chapter_dir, "articles")
    output_file = os.path.join(sub_chapter_dir, "lecture.md")

    articles_content = ""
    if os.path.exists(articles_dir):
        file_paths = glob.glob(os.path.join(articles_dir, "*.md"))
        for path in file_paths:
            with open(path, "r", encoding="utf-8") as f:
                articles_content += f.read() + "\n\n" + ("="*80) + "\n\n"
    else:
        print(f"Warning: No articles directory found at {articles_dir}. Generating solely from original snippet.")

    prompt_path = os.path.join(PROMPTS_DIR, "generator_prompt.md")
    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
        
    with open(prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read()

    user_prompt = "Here is the original book snippet to ground the lecture:\n"
    user_prompt += f"\"{original_snippet}\"\n\n"
    user_prompt += "Here are the web articles to pull detailed information from:\n\n"
    user_prompt += articles_content

    print(f"Sending generation request using model '{MODEL}'...")
    
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )
        
    lecture_text = response.choices[0].message.content.strip()
    
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(lecture_text)
        
    print(f"\nSuccessfully generated lecture and saved to {output_file}")
    return output_file

def main():
    parser = argparse.ArgumentParser(description="Generate synthesized lecture from articles in a sub-chapter directory.")
    parser.add_argument("--dir", type=str, required=True, help="The sub-chapter directory (e.g. data/trigonometri/chapter_1/sub_chapter_1)")
    parser.add_argument("--snippet", type=str, default="", help="The original text snippet from the book")
    args = parser.parse_args()

    generate_lecture_content(args.dir, original_snippet=args.snippet)

if __name__ == "__main__":
    main()
