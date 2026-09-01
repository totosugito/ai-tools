import argparse
import json
import os
import re
import glob
from pydantic import BaseModel, ValidationError
from typing import List

class SubChapter(BaseModel):
    sub_chapter_title: str
    original_snippet: str

class Chapter(BaseModel):
    chapter_title: str
    sub_chapters: List[SubChapter]

class CourseStructure(BaseModel):
    course_title: str
    chapters: List[Chapter]

def get_page_number(filename: str) -> int:
    """Extracts the first number found in a filename, defaults to 0 if none found."""
    match = re.search(r'\d+', filename)
    return int(match.group()) if match else 0

def parse_course_structure(source_path: str, course_name: str, page_start: int = None, page_end: int = None) -> dict:
    """
    Parses a source book markdown file (or directory of files) into a structured JSON outline.
    Validates the structure using Pydantic.
    Returns a dictionary representing the course structure.
    """
    from course.config.llm import get_llm_client
    from course.constants.paths import DATA_DIR, PROMPTS_DIR
    client, MODEL = get_llm_client()

    if not os.path.exists(source_path):
        raise FileNotFoundError(f"Source path not found: {source_path}")

    source_content = ""
    if os.path.isdir(source_path):
        md_files = glob.glob(os.path.join(source_path, "*.md"))
        # Sort files based on the numbers in their names (e.g. page_2.md comes before page_10.md)
        md_files.sort(key=lambda f: get_page_number(os.path.basename(f)))
        
        for file in md_files:
            page_num = get_page_number(os.path.basename(file))
            if page_start is not None and page_num < page_start:
                continue
            if page_end is not None and page_num > page_end:
                continue
                
            with open(file, "r", encoding="utf-8") as f:
                source_content += f"\n\n--- Page {page_num} ---\n\n" + f.read()
                
        if not source_content.strip():
            raise ValueError(f"No markdown files found in {source_path} within the specified page range.")
    else:
        with open(source_path, "r", encoding="utf-8") as f:
            source_content = f.read()

    prompt_path = os.path.join(PROMPTS_DIR, "parser_prompt.md")
    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
        
    with open(prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read()

    print(f"Sending parsing request using model '{MODEL}'...")

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Here is the source markdown:\n\n{source_content}"}
        ],
        response_format={"type": "json_object"}
    )

    result_text = response.choices[0].message.content.strip()
    
    if result_text.startswith("```json"):
        result_text = result_text[7:-3].strip()
    elif result_text.startswith("```"):
        result_text = result_text[3:-3].strip()

    try:
        raw_json = json.loads(result_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse AI response as valid JSON: {e}\nResponse:\n{result_text}")

    # Validate against Pydantic model
    try:
        validated_course = CourseStructure(**raw_json)
        # Convert back to dict for saving, ensuring it perfectly matches schema
        course_structure = validated_course.model_dump()
    except ValidationError as e:
        raise ValueError(f"AI response did not match the expected schema: {e}\nResponse:\n{raw_json}")

    output_dir = os.path.join(DATA_DIR, course_name)
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, "course_structure.json")
    
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(course_structure, f, indent=4)

    print(f"Successfully saved course structure to {output_file}")
    return course_structure

def main():
    parser = argparse.ArgumentParser(description="Parse a source markdown book page (or directory) into a course structure JSON.")
    parser.add_argument("--source", type=str, required=True, help="Path to the source markdown file or directory (e.g. data/trigonometri/book_pages/)")
    parser.add_argument("--course_name", type=str, required=True, help="Name of the course/directory (e.g. trigonometri)")
    parser.add_argument("--page_start", type=int, default=None, help="Optional: Start page number if source is a directory")
    parser.add_argument("--page_end", type=int, default=None, help="Optional: End page number if source is a directory")
    args = parser.parse_args()

    parse_course_structure(args.source, args.course_name, args.page_start, args.page_end)

if __name__ == "__main__":
    main()
