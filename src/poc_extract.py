import json
import os
import time
import httpx
from cloakbrowser import launch

DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "search_results.json")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "articles")

def load_readability():
    """Loads Mozilla's Readability.js from local disk. Downloads it if not found."""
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

    print("Loading Readability.js from disk...")
    with open(readability_path, "r", encoding="utf-8") as f:
        return f.read()

def extract_content():
    if not os.path.exists(DATA_FILE):
        print(f"Error: {DATA_FILE} not found. Run poc_search.py first.")
        return

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    urls = data.get("urls", [])
    query = data.get("query", "unknown_query")
    
    if not urls:
        print("No URLs found to extract.")
        return

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Get Readability source code
    readability_src = load_readability()
    
    print("Starting CloakBrowser for extraction...")
    browser = launch(
        # proxy=os.environ.get("PROXY_URL", "http://user:pass@residential-proxy:port"), 
        headless=False,
        humanize=True
    )
    page = browser.new_page()
    
    results = []
    
    for idx, url in enumerate(urls, 1):
        print(f"\n[{idx}/{len(urls)}] Processing: {url}")
        
        # 1. Skip PDFs and images as requested
        if url.lower().endswith((".pdf", ".jpg", ".png", ".jpeg")):
            print(f"Skipping file (PDF/Image): {url}")
            continue
            
        try:
            # Navigate and wait for the page to mostly load
            page.goto(url, timeout=30000, wait_until="domcontentloaded")
            time.sleep(2) # Brief human-like pause
            
            # Inject Readability.js source code directly into the page (bypasses CSP)
            page.add_script_tag(content=readability_src)
            
            # Run Readability
            article = page.evaluate("""() => {
                try {
                    // Clone document so we don't destroy the actual page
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
                
                # OPTIONAL FEATURE: Download images offline if flag is set
                if os.environ.get("DOWNLOAD_IMAGES") == "1":
                    import re
                    import urllib.request
                    from urllib.parse import urlparse
                    
                    images_dir = os.path.join(OUTPUT_DIR, "images")
                    os.makedirs(images_dir, exist_ok=True)
                    
                    def download_and_replace_image(match):
                        img_url = match.group(1)
                        try:
                            # Generate safe filename
                            parsed = urlparse(img_url)
                            ext = os.path.splitext(parsed.path)[1]
                            if not ext or len(ext) > 5: ext = ".jpg"
                            # unique name using hash
                            img_filename = f"img_{idx}_{abs(hash(img_url)) % (10**8)}{ext}"
                            img_filepath = os.path.join(images_dir, img_filename)
                            
                            # Download image
                            req = urllib.request.Request(img_url, headers={'User-Agent': 'Mozilla/5.0'})
                            with urllib.request.urlopen(req, timeout=5) as resp, open(img_filepath, 'wb') as f_out:
                                f_out.write(resp.read())
                                
                            # Replace src with local path
                            return match.group(0).replace(img_url, f"images/{img_filename}")
                        except Exception as e:
                            print(f"  [!] Failed to download image {img_url}: {e}")
                            return match.group(0)
                            
                    print("  Checking and downloading images (Offline mode enabled)...")
                    html_content = re.sub(r'src=["\'](http[^"\']+)["\']', download_and_replace_image, html_content)
                
                # Import markdownify locally if they don't have it globally
                try:
                    import markdownify
                    # Convert HTML content from Readability to formatted Markdown
                    md_text = markdownify.markdownify(html_content, heading_style="ATX")
                except ImportError:
                    print("Warning: 'markdownify' not installed. Falling back to plain text. (Run: uv pip install markdownify)")
                    # Clean up whitespace fallback
                    md_text = " ".join(article["textContent"].split())
                
                # Save to file as Markdown
                filename = f"article_{idx}.md"
                filepath = os.path.join(OUTPUT_DIR, filename)
                
                with open(filepath, "w", encoding="utf-8") as out_f:
                    # Include the reference link and format as markdown
                    out_f.write(f"# {title}\n\n")
                    out_f.write(f"**Source URL:** {url}\n\n")
                    out_f.write("---\n\n")
                    out_f.write(md_text)
                    
                print(f"Success! Saved to {filepath}")
                results.append({"url": url, "file": filename, "title": title})
            else:
                print("Failed to extract readable content (might be a dynamic web app).")
                
        except Exception as e:
            print(f"Error extracting {url}: {str(e)}")
            
    browser.close()
    
    print("\n--- Extraction Complete ---")
    print(f"Successfully extracted {len(results)} articles.")

if __name__ == "__main__":
    extract_content()
