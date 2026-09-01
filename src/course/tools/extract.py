import argparse
import json
import os
import time
from cloakbrowser import launch

def load_readability():
    """Loads Mozilla's Readability.js from local disk. Downloads it if not found."""
    # Try to find Readability.js in the parent lecture directory or current directory
    readability_path = os.path.join(os.path.dirname(__file__), "..", "lecture", "Readability.js")
    if not os.path.exists(readability_path):
        readability_path = os.path.join(os.path.dirname(__file__), "Readability.js")
        
    if not os.path.exists(readability_path):
        print("Readability.js not found locally. Downloading...")
        url = "https://unpkg.com/@mozilla/readability/Readability.js"
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as resp, open(readability_path, 'wb') as f_out:
                f_out.write(resp.read())
            print("Successfully downloaded Readability.js!")
        except Exception as e:
            raise RuntimeError(f"Failed to download Readability.js: {e}")

    with open(readability_path, "r", encoding="utf-8") as f:
        return f.read()

def extract_articles(input_json_path: str, download_images: bool = True) -> list[str]:
    """
    Scrapes and extracts clean Markdown content from a list of URLs defined in the input json.
    Saves the resulting markdown files in the articles/ directory next to the json file.
    Returns a list of saved markdown file paths.
    """
    if not os.path.exists(input_json_path):
        raise FileNotFoundError(f"Input JSON not found: {input_json_path}")

    with open(input_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    urls = data.get("urls", [])
    if not urls:
        print("No URLs found to extract in the JSON.")
        return []

    output_dir = os.path.join(os.path.dirname(input_json_path), "articles")
    os.makedirs(output_dir, exist_ok=True)
    
    readability_src = load_readability()
    
    print("Starting CloakBrowser for extraction (headless=True)...")
    browser = launch(headless=True, humanize=True)
    page = browser.new_page()
    
    saved_files = []
    
    for idx, url in enumerate(urls, 1):
        print(f"\n[{idx}/{len(urls)}] Processing: {url}")
        
        if url.lower().endswith((".pdf", ".jpg", ".png", ".jpeg")):
            print(f"Skipping file (PDF/Image): {url}")
            continue
            
        try:
            page.goto(url, timeout=30000, wait_until="domcontentloaded")
            time.sleep(2) 
            
            page.add_script_tag(content=readability_src)
            
            article = page.evaluate("""() => {
                try {
                    var documentClone = document.cloneNode(true); 
                    var reader = new Readability(documentClone);
                    return reader.parse();
                } catch(e) {
                    return null;
                }
            }""")
            
            if article and article.get("content"):
                title = article.get("title", f"Article {idx}")
                html_content = article["content"]
                
                if download_images:
                    import re
                    import urllib.request
                    from urllib.parse import urlparse
                    
                    images_dir = os.path.join(output_dir, "images")
                    os.makedirs(images_dir, exist_ok=True)
                    
                    def download_and_replace_image(match):
                        img_url = match.group(1)
                        try:
                            parsed = urlparse(img_url)
                            ext = os.path.splitext(parsed.path)[1]
                            if not ext or len(ext) > 5: ext = ".jpg"
                            img_filename = f"img_{idx}_{abs(hash(img_url)) % (10**8)}{ext}"
                            img_filepath = os.path.join(images_dir, img_filename)
                            
                            req = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
                            with urllib.request.urlopen(req, timeout=5) as resp, open(img_filepath, 'wb') as f_out:
                                f_out.write(resp.read())
                                
                            return match.group(0).replace(img_url, f"images/{img_filename}")
                        except Exception as e:
                            print(f"  [!] Failed to download image {img_url}: {e}")
                            return match.group(0)
                            
                    html_content = re.sub(r'src=["\'](http[^"\']+)["\']', download_and_replace_image, html_content)
                
                try:
                    import markdownify
                    md_text = markdownify.markdownify(html_content, heading_style="ATX")
                except ImportError:
                    print("Warning: 'markdownify' not installed. Falling back to plain text.")
                    md_text = " ".join(article["textContent"].split())
                
                filename = f"article_{idx}.md"
                filepath = os.path.join(output_dir, filename)
                
                with open(filepath, "w", encoding="utf-8") as out_f:
                    out_f.write(f"# {title}\n\n")
                    out_f.write(f"**Source URL:** {url}\n\n")
                    out_f.write("---\n\n")
                    out_f.write(md_text)
                    
                print(f"Success! Saved to {filepath}")
                saved_files.append(filepath)
            else:
                print("Failed to extract readable content.")
                
        except Exception as e:
            print(f"Error extracting {url}: {str(e)}")
            
    browser.close()
    print(f"\nSuccessfully extracted {len(saved_files)} articles.")
    return saved_files

def main():
    parser = argparse.ArgumentParser(description="Extract clean articles using Readability.js from a search_results.json file.")
    parser.add_argument("--input", type=str, required=True, help="Path to search_results.json")
    parser.add_argument("--no_images", action="store_false", dest="download_images", default=True, help="Disable downloading images offline")
    args = parser.parse_args()

    extract_articles(args.input, download_images=args.download_images)

if __name__ == "__main__":
    main()
