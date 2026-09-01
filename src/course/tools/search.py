import argparse
import json
import os
import re
import time
from cloakbrowser import launch

def sanitize_dirname(name):
    # Lowercase, replace non-alphanumeric characters with underscores, collapse multiple underscores, strip
    s = re.sub(r'[^a-zA-Z0-9]+', '_', name.lower()).strip('_')
    return s or 'query'

def search_google(query: str, num_results: int = 10, headless: bool = True) -> list[str]:
    print(f"Starting browser to search for: '{query}' (headless={headless})")
    
    # Use CloakBrowser's native launch with advanced anti-bot protections
    browser = launch(
        # proxy=os.environ.get("PROXY_URL", "http://user:pass@residential-proxy:port"),
        headless=headless,
        humanize=True,
    )
    page = browser.new_page()

    print("Navigating to Google...")
    page.goto("https://www.google.com/")
    
    try:
        accept_button = page.locator("button:has-text('Accept all')")
        if accept_button.is_visible(timeout=2000):
            accept_button.click()
    except Exception:
        pass
        
    print("Typing search query...")
    page.fill("textarea[name='q'], input[name='q']", query)
    page.press("textarea[name='q'], input[name='q']", "Enter")
    
    print("Waiting for results to load...")
    page.wait_for_selector("div#search")
    time.sleep(2) 
    
    print(f"Extracting top {num_results} URLs...")
    urls = []
    
    links = page.locator("div#search a:has(h3)").element_handles()
    
    for link in links:
        href = link.get_attribute("href")
        if href and href.startswith("http") and not "google.com/search" in href:
            if href not in urls: 
                urls.append(href)
            if len(urls) >= num_results:
                break
    
    browser.close()
    return urls

def search_topic_urls(course_name: str, chapter: str, sub_chapter: str, query: str, num_results: int = 5) -> str:
    """
    Executes a Google search for a highly specific sub-chapter topic and returns the top relevant URLs.
    Saves the URLs to search_results.json in the specific sub-chapter folder.
    Returns the path to the saved JSON file.
    """
    from course.constants.paths import DATA_DIR
    chapter_dir = sanitize_dirname(chapter)
    sub_chapter_dir = sanitize_dirname(sub_chapter)
    output_dir = os.path.join(DATA_DIR, course_name, chapter_dir, sub_chapter_dir)
    os.makedirs(output_dir, exist_ok=True)
    
    data_file = os.path.join(output_dir, "search_results.json")
    
    urls = search_google(query, num_results=num_results, headless=True)
    
    print(f"\n--- Found {len(urls)} URLs for '{query}' ---")
    for idx, url in enumerate(urls, 1):
        print(f"{idx}. {url}")
        
    with open(data_file, "w", encoding="utf-8") as f:
        json.dump({
            "query": query,
            "course_name": course_name,
            "chapter": chapter,
            "sub_chapter": sub_chapter,
            "urls": urls
        }, f, indent=4)
        
    print(f"\nSaved results to {data_file}")
    return data_file

def main():
    parser = argparse.ArgumentParser(description="Search Google and save URLs to a specific course sub-chapter folder.")
    parser.add_argument("--course_name", type=str, required=True, help="Course name (e.g. 'trigonometri')")
    parser.add_argument("--chapter", type=str, required=True, help="Chapter name")
    parser.add_argument("--sub_chapter", type=str, required=True, help="Sub-chapter name")
    parser.add_argument("--query", type=str, required=True, help="Search query (e.g. 'Aturan Sinus Trigonometri')")
    parser.add_argument("--num_results", type=int, default=5, help="Number of URLs to retrieve")
    args = parser.parse_args()

    search_topic_urls(args.course_name, args.chapter, args.sub_chapter, args.query, args.num_results)

if __name__ == "__main__":
    main()
