#!/usr/bin/env python3
import argparse
import base64
import json
import os
import re
import sys
import time
from typing import Any
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

CONSENT_SELECTORS = [
    "button:has-text('Accept all')",
    "button:has-text('Terima semua')",
    "button:has-text('I agree')",
    "button:has-text('Saya setuju')",
]


def load_manifest_exclusions(manifest_path: str | None) -> tuple[set[str], set[str]]:
    """Return (rejected_urls, existing_web_urls) from sources_manifest.json if present."""
    if not manifest_path or not os.path.exists(manifest_path):
        return set(), set()

    with open(manifest_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    rejected = set(data.get("rejected_urls", []))
    existing = set()
    for item in data.get("sources", []):
        url = item.get("url")
        if not url:
            continue
        if item.get("status") == "rejected":
            rejected.add(url)
        else:
            existing.add(url)
    return rejected, existing


def decode_bing_url(raw_url: str) -> str:
    """Decode Bing tracking redirect (/ck/a?...&u=a1<base64>) into the actual destination URL."""
    parsed = urlparse(raw_url)
    if "bing.com" not in parsed.netloc or not parsed.path.startswith("/ck/a"):
        return raw_url

    u_vals = parse_qs(parsed.query).get("u")
    if not u_vals:
        return raw_url

    encoded = u_vals[0]
    if encoded.startswith("a1"):
        b64 = encoded[2:]
        b64 += "=" * (-len(b64) % 4)
        try:
            decoded = base64.urlsafe_b64decode(b64).decode("utf-8")
            if decoded.startswith("http"):
                return decoded
        except Exception:
            pass
    return raw_url


NON_TEXT_EXTENSIONS = (
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".odt", ".odp", ".ods",
    ".rtf", ".epub", ".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac", ".mp4", ".mov",
    ".avi", ".mkv", ".webm", ".wmv", ".flv", ".zip", ".rar", ".7z", ".tar", ".gz",
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico",
)

NON_TEXT_HOSTS = (
    "youtube.com", "youtu.be", "tiktok.com", "spotify.com", "soundcloud.com",
    "vimeo.com", "dailymotion.com", "slideshare.net", "scribd.com",
)

NON_TEXT_TITLE_MARKERS = ("| pdf", "| pptx", "| ppt", "| doc", "| docx", "[pdf]", "[ppt]")


def is_non_text_url(url: str) -> bool:
    """Return True if URL points to a binary/media file or non-article media/slide host."""
    parsed = urlparse(url)
    path_lower = parsed.path.lower()
    host_lower = parsed.netloc.lower()
    if any(path_lower.endswith(ext) for ext in NON_TEXT_EXTENSIONS):
        return True
    if any(host_lower == h or host_lower.endswith("." + h) for h in NON_TEXT_HOSTS):
        return True
    return False


def should_skip_url(url: str, excluded_urls: set[str], seen_urls: set[str]) -> bool:
    """Common filter for non-text, unwanted, or duplicate URLs."""
    if not url or not url.startswith("http"):
        return True
    parsed = urlparse(url)
    if "google." in parsed.netloc and parsed.path.startswith("/search"):
        return True
    if "bing.com" in parsed.netloc and parsed.path.startswith("/ck/"):
        return True
    if is_non_text_url(url):
        return True
    if url in excluded_urls or url in seen_urls:
        return True
    return False


def search_wikipedia(
    query: str,
    num_results: int = 5,
    excluded_urls: set[str] | None = None,
    tag: str = "",
    lang: str = "id",
) -> list[dict[str, str]]:
    """Search Wikipedia via official MediaWiki API (fast, accurate, no anti-bot)."""
    excluded_urls = excluded_urls or set()
    print(f"Searching Wikipedia ({lang}) for: '{query}'")

    resp = requests.get(
        f"https://{lang}.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": max(num_results * 2, 10),
            "format": "json",
            "utf8": 1,
        },
        headers={"User-Agent": "CourseCollectorSkill/1.0"},
        timeout=20,
    )
    resp.raise_for_status()
    items = resp.json().get("query", {}).get("search", [])

    results: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for item in items:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        url = f"https://{lang}.wikipedia.org/wiki/{title.replace(' ', '_')}"
        if url in excluded_urls or url in seen_urls:
            continue
        raw_snippet = item.get("snippet") or ""
        snippet = re.sub(r"<[^>]+>", "", raw_snippet)
        snippet = re.sub(r"\s+", " ", snippet).strip()

        seen_urls.add(url)
        results.append(
            {
                "url": url,
                "title": f"{title} - Wikipedia ({lang})",
                "snippet": snippet,
                "query": query,
                "tag": tag,
            }
        )
        if len(results) >= num_results:
            break

    return results


def search_bing(
    query: str,
    num_results: int = 5,
    excluded_urls: set[str] | None = None,
    tag: str = "",
    mkt: str = "id-ID",
    retries: int = 3,
) -> list[dict[str, str]]:
    """Search via Bing HTML (fast, no browser/license required) with transient retry."""
    excluded_urls = excluded_urls or set()
    print(f"Searching Bing ({mkt}) for: '{query}'")

    last_err: Exception | None = None
    resp = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(
                "https://www.bing.com/search",
                params={"q": query, "mkt": mkt, "count": max(num_results * 2, 10)},
                headers={"User-Agent": USER_AGENT, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"},
                timeout=20,
            )
            resp.raise_for_status()
            break
        except requests.RequestException as e:
            last_err = e
            if attempt < retries:
                wait_s = attempt * 1.5
                print(f"  [!] Transient search error ({e}); retrying in {wait_s:.1f}s...")
                time.sleep(wait_s)
            else:
                raise RuntimeError(f"Bing search failed after {retries} attempts: {last_err}") from last_err

    assert resp is not None

    soup = BeautifulSoup(resp.text, "html.parser")
    results: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for algo in soup.select("li.b_algo"):
        anchor = algo.select_one("h2 a")
        if not anchor:
            continue

        raw_href = anchor.get("href") or ""
        url = decode_bing_url(raw_href)
        if should_skip_url(url, excluded_urls, seen_urls):
            continue

        title = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip()
        snippet_el = algo.select_one("div.b_caption p") or algo.select_one("p")
        snippet = ""
        if snippet_el:
            snippet = re.sub(r"\s+", " ", snippet_el.get_text(" ", strip=True)).strip()

        seen_urls.add(url)
        results.append(
            {
                "url": url,
                "title": title,
                "snippet": snippet,
                "query": query,
                "tag": tag,
            }
        )
        if len(results) >= num_results:
            break

    return results


def is_blocked_google_page(page: Any) -> bool:
    """Detect Google anti-bot / sorry / CAPTCHA pages so we stop cleanly."""
    current_url = (page.url or "").lower()
    if "/sorry/" in current_url:
        return True
    try:
        body_text = (page.locator("body").inner_text(timeout=2000) or "").lower()
    except Exception:
        return False
    markers = (
        "unusual traffic from your computer network",
        "our systems have detected unusual traffic",
        "i'm not a robot",
        "verify you are human",
        "recaptcha",
    )
    return any(m in body_text for m in markers)


def has_cloakbrowser_license() -> bool:
    """Check whether CloakBrowser already has a saved or env license key without prompting."""
    if os.environ.get("CLOAKBROWSER_LICENSE_KEY"):
        return True
    try:
        from cloakbrowser.license import resolve_license_key

        return bool(resolve_license_key(None))
    except Exception:
        return False


def launch_browser(engine: str, headless: bool):
    """Launch CloakBrowser or Playwright Chrome/Chromium."""
    if engine == "cloakbrowser":
        if not has_cloakbrowser_license():
            raise RuntimeError(
                "CloakBrowser license key not configured. Run `python3 -m cloakbrowser login <key>` "
                "or set CLOAKBROWSER_LICENSE_KEY, or choose another --engine."
            )
        os.environ.setdefault("CLOAKBROWSER_SUPPRESS_FONT_WARNING", "1")
        from cloakbrowser import launch

        return None, launch(headless=headless, humanize=True)

    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        if engine == "playwright-chrome":
            browser = pw.chromium.launch(channel="chrome", headless=headless)
        else:
            browser = pw.chromium.launch(headless=headless)
        return pw, browser
    except Exception:
        pw.stop()
        raise


def resolve_google_href(raw_href: str, page: Any) -> str:
    """Resolve Google /url?q=... or /goto?url=... redirects into real destination URLs."""
    if not raw_href:
        return ""

    if raw_href.startswith("/url?"):
        qs = parse_qs(urlparse(raw_href).query)
        target = (qs.get("q") or qs.get("url") or [""])[0]
        if target.startswith("http"):
            return target

    if raw_href.startswith("/goto?") or raw_href.startswith("https://www.google.com/goto?"):
        full_goto = urljoin("https://www.google.com", raw_href)
        try:
            resp = page.context.request.get(
                full_goto,
                max_redirects=0,
                timeout=10000,
                headers={"Referer": page.url},
            )
            loc = resp.headers.get("location") or resp.headers.get("Location") or ""
            if loc.startswith("http"):
                return loc
            body = resp.text()
            meta_match = re.search(r'URL=([^"\'\s>]+)', body, re.IGNORECASE)
            if meta_match and meta_match.group(1).startswith("http"):
                return meta_match.group(1)
            js_match = re.search(r'location(?:\.href)?\s*=\s*["\'](https?://[^"\']+)["\']', body)
            if js_match:
                return js_match.group(1)
        except Exception:
            pass
        return full_goto

    return urljoin("https://www.google.com", raw_href) if raw_href.startswith("/") else raw_href


def search_google_browser(
    query: str,
    num_results: int = 5,
    headless: bool = True,
    excluded_urls: set[str] | None = None,
    tag: str = "",
    engine: str = "cloakbrowser",
) -> list[dict[str, str]]:
    """Search Google via Playwright Chrome/Chromium or CloakBrowser."""
    excluded_urls = excluded_urls or set()
    print(f"Searching Google via {engine} for: '{query}' (headless={headless})")

    pw, browser = launch_browser(engine, headless=headless)
    results: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    try:
        page = browser.new_page()
        page.goto("https://www.google.com/", timeout=30000, wait_until="domcontentloaded")

        if is_blocked_google_page(page):
            raise RuntimeError("Google displayed an anti-bot/CAPTCHA page on landing. Stopping.")

        for selector in CONSENT_SELECTORS:
            try:
                btn = page.locator(selector).first
                if btn.is_visible(timeout=1500):
                    btn.click()
                    break
            except Exception:
                continue

        try:
            search_box = page.locator("textarea[name='q'], input[name='q']").first
            search_box.fill(query, force=True, timeout=8000)
            search_box.press("Enter")
        except Exception:
            page.goto(f"https://www.google.com/search?q={quote_plus(query)}&hl=id", timeout=30000, wait_until="domcontentloaded")

        page.wait_for_selector("div#search", timeout=15000)
        time.sleep(1.5)

        if is_blocked_google_page(page):
            raise RuntimeError("Google displayed an anti-bot/CAPTCHA page after submitting query. Stopping.")

        h3_handles = page.locator("div#search h3").element_handles()
        for h3 in h3_handles:
            meta = h3.evaluate(
                """(el) => {
                    const a = el.closest('a');
                    if (a) {
                        a.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
                    }
                    const card = el.closest('div.MjjYud, div.g, div[data-hveid]') || a?.parentElement?.parentElement;
                    const cite = card ? card.querySelector('cite') : null;
                    const snip = card ? card.querySelector('div.VwiC3b, span.aCOpRe, div[data-sncf]') : null;
                    return {
                        title: (el.innerText || '').trim(),
                        href: a ? (a.getAttribute('href') || '') : '',
                        cite: cite ? (cite.innerText || '').trim() : '',
                        snippet: snip ? (snip.innerText || '').trim() : ''
                    };
                }"""
            )
            raw_href = meta.get("href", "")
            if not raw_href:
                continue
            title_lower = meta.get("title", "").lower()
            cite_lower = meta.get("cite", "").lower()
            if any(m in title_lower for m in NON_TEXT_TITLE_MARKERS):
                continue
            if any(h in cite_lower for h in NON_TEXT_HOSTS):
                continue

            href = resolve_google_href(raw_href, page)
            if "google.com/goto" in href:
                try:
                    resolved = h3.evaluate(
                        """(el) => {
                            const a = el.closest('a');
                            if (!a) return false;
                            a.setAttribute('target', '_blank');
                            return true;
                        }"""
                    )
                    if resolved:
                        anchor = h3.evaluate_handle("el => el.closest('a')")
                        with page.expect_popup(timeout=12000) as pop:
                            anchor.as_element().click()
                        p2 = pop.value
                        try:
                            p2.wait_for_load_state("domcontentloaded", timeout=12000)
                            if "google.com/goto" in (p2.url or ""):
                                time.sleep(1.0)
                            if p2.url and "google.com/goto" not in p2.url:
                                href = p2.url
                        finally:
                            p2.close()
                except Exception:
                    pass

            if "google.com/goto" in href:
                continue
            if should_skip_url(href, excluded_urls, seen_urls):
                continue

            seen_urls.add(href)
            item = {
                "url": href,
                "title": meta.get("title", ""),
                "snippet": meta.get("snippet", ""),
                "query": query,
                "tag": tag,
            }
            if meta.get("cite"):
                item["display_url"] = meta["cite"]
            results.append(item)
            if len(results) >= num_results:
                break
    finally:
        browser.close()
        if pw is not None:
            pw.stop()

    return results


def save_search_results(
    output_dir: str,
    query: str,
    new_results: list[dict[str, str]],
    append: bool = False,
) -> str:
    """Save search results to <output_dir>/search_results.json with URL deduplication."""
    os.makedirs(output_dir, exist_ok=True)
    out_file = os.path.join(output_dir, "search_results.json")

    merged_results: list[dict[str, str]] = []
    queries: list[str] = []

    if append and os.path.exists(out_file):
        with open(out_file, "r", encoding="utf-8") as f:
            existing = json.load(f)
        merged_results = existing.get("results", [])
        queries = existing.get("queries", [])

    if query not in queries:
        queries.append(query)

    existing_urls = {r.get("url") for r in merged_results if r.get("url")}
    added_count = 0
    for item in new_results:
        if item["url"] not in existing_urls:
            merged_results.append(item)
            existing_urls.add(item["url"])
            added_count += 1

    payload = {
        "queries": queries,
        "results": merged_results,
    }
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print(f"Added {added_count} new URLs (total {len(merged_results)}) -> {out_file}")
    return out_file


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Search the web and save structured results (url, title, snippet) to a target directory."
    )
    parser.add_argument("--output-dir", required=True, help="Target directory for search_results.json")
    parser.add_argument("--query", required=True, help="Search query string")
    parser.add_argument("--tag", default="", help="Optional sub-topic tag for grouping results")
    parser.add_argument("--num-results", type=int, default=5, help="Max new results to collect")
    parser.add_argument("--manifest", default=None, help="Optional path to sources_manifest.json to skip rejected/existing URLs")
    parser.add_argument("--append", action="store_true", help="Append and deduplicate into existing search_results.json")
    parser.add_argument(
        "--engine",
        choices=["cloakbrowser", "wikipedia", "bing", "playwright-chrome", "playwright-chromium"],
        default="cloakbrowser",
        help="Search engine/driver to use (default: cloakbrowser)",
    )
    parser.add_argument("--wiki-lang", default="id", help="Wikipedia language code (default: id)")
    parser.add_argument("--mkt", default="id-ID", help="Market/locale for Bing search (default: id-ID)")
    parser.add_argument("--headed", action="store_true", help="Run browser engines in headed mode")
    args = parser.parse_args()

    rejected, existing = load_manifest_exclusions(args.manifest)
    excluded = rejected | existing

    try:
        if args.engine == "wikipedia":
            results = search_wikipedia(
                query=args.query,
                num_results=args.num_results,
                excluded_urls=excluded,
                tag=args.tag,
                lang=args.wiki_lang,
            )
        elif args.engine == "bing":
            results = search_bing(
                query=args.query,
                num_results=args.num_results,
                excluded_urls=excluded,
                tag=args.tag,
                mkt=args.mkt,
            )
        else:
            results = search_google_browser(
                query=args.query,
                num_results=args.num_results,
                headless=not args.headed,
                excluded_urls=excluded,
                tag=args.tag,
                engine=args.engine,
            )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    for idx, item in enumerate(results, 1):
        print(f"{idx}. {item['title']} -> {item['url']}")

    save_search_results(args.output_dir, args.query, results, append=args.append)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
