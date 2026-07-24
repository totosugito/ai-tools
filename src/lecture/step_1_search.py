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

def search_google(query, num_results=10, headless=True):
    print(f"Starting browser to search for: '{query}' (headless={headless})")
    
    # Use CloakBrowser's native launch with advanced anti-bot protections
    # Note: Replace the proxy string with your actual residential proxy credentials
    browser = launch(
        # proxy=os.environ.get("PROXY_URL", "http://user:pass@residential-proxy:port"),  # uncomment when you have a real proxy
        # geoip=True,       # requires a proxy to be set
        headless=headless,
        humanize=True,    # human-like mouse, keyboard, scroll
    )
    page = browser.new_page()

    # Navigate to Google
    print("Navigating to Google...")
    page.goto("https://www.google.com/")
    
    # Accept cookies if the popup appears (common in some regions)
    try:
        accept_button = page.locator("button:has-text('Accept all')")
        if accept_button.is_visible(timeout=2000):
            accept_button.click()
    except Exception:
        pass
        
    # Perform the search
    print("Typing search query...")
    page.fill("textarea[name='q'], input[name='q']", query)
    page.press("textarea[name='q'], input[name='q']", "Enter")
    
    # Wait for results to load
    print("Waiting for results to load...")
    page.wait_for_selector("div#search")
    time.sleep(2) # brief pause to let DOM settle, as CloakBrowser docs recommend time.sleep()
    
    # Extract the URLs
    print(f"Extracting top {num_results} URLs...")
    urls = []
    
    # Find all <a> tags that have an <h3> tag inside them (standard Google organic result)
    links = page.locator("div#search a:has(h3)").element_handles()
    
    for link in links:
        href = link.get_attribute("href")
        # Filter out Google internal links and ensure it's a valid URL
        if href and href.startswith("http") and not "google.com/search" in href:
            if href not in urls: # Avoid duplicates
                urls.append(href)
            if len(urls) >= num_results:
                break
    
    browser.close()
    return urls

def main():
    parser = argparse.ArgumentParser(description="Search Google and save URLs to a query-specific folder.")
    parser.add_argument("--query", type=str, help="Search query (e.g. 'Sejarah Pramuka')")
    parser.add_argument("--num-results", type=int, help="Number of URLs to retrieve")
    parser.add_argument("--headful", action="store_true", help="Show browser UI during search (runs headful instead of headless)")
    args = parser.parse_args()

    query = args.query
    if not query:
        query = input("Enter search query (default: 'Sejarah Pramuka'): ").strip()
        if not query:
            query = "Sejarah Pramuka"

    num_results = args.num_results
    if not num_results:
        num_input = input("Enter number of results to fetch (default: 10): ").strip()
        if num_input.isdigit():
            num_results = int(num_input)
        else:
            num_results = 5

    # Sanitize the query to create a safe directory name
    dir_name = sanitize_dirname(query)
    output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", dir_name)
    data_file = os.path.join(output_dir, "search_results.json")

    # Run browser headless by default (headless=True), unless --headful is specified
    headless_mode = not args.headful
    urls = search_google(query, num_results=num_results, headless=headless_mode)
    
    print(f"\n--- Found {len(urls)} URLs for '{query}' ---")
    for idx, url in enumerate(urls, 1):
        print(f"{idx}. {url}")
        
    # Save to data directory for next steps
    os.makedirs(output_dir, exist_ok=True)
    with open(data_file, "w", encoding="utf-8") as f:
        json.dump({
            "query": query,
            "sanitized_query": dir_name,
            "urls": urls
        }, f, indent=4)
        
    print(f"\nSaved results to {data_file}")
    print(f"You can now run: uv run src/lecture/step_2_extract.py --dir {dir_name}")

if __name__ == "__main__":
    main()

