#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

READABILITY_URL = "https://unpkg.com/@mozilla/readability/Readability.js"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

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


def is_non_text_url(url: str) -> bool:
    """Return True if URL points to a binary/media file or non-article host."""
    parsed = urlparse(url)
    path_lower = parsed.path.lower()
    host_lower = parsed.netloc.lower()
    if any(path_lower.endswith(ext) for ext in NON_TEXT_EXTENSIONS):
        return True
    if any(host_lower == h or host_lower.endswith("." + h) for h in NON_TEXT_HOSTS):
        return True
    return False


class SimpleHTMLToMarkdown(HTMLParser):
    """Lightweight stdlib HTML-to-Markdown fallback when markdownify is unavailable."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.link_href: str | None = None
        self.in_pre = False
        self.in_table = False
        self.row_cells: list[str] = []
        self.current_cell: list[str] | None = None
        self.table_rows: list[list[str]] = []

    def _emit(self, text: str) -> None:
        if self.current_cell is not None:
            self.current_cell.append(text)
        else:
            self.parts.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag[1])
            self._emit(f"\n\n{'#' * level} ")
        elif tag == "p":
            self._emit("\n\n")
        elif tag == "br":
            self._emit("\n")
        elif tag == "li":
            self._emit("\n- ")
        elif tag == "pre":
            self.in_pre = True
            self._emit("\n\n```\n")
        elif tag == "code" and not self.in_pre:
            self._emit("`")
        elif tag in ("strong", "b"):
            self._emit("**")
        elif tag in ("em", "i"):
            self._emit("*")
        elif tag == "a":
            self.link_href = attr_map.get("href")
            if self.link_href:
                self._emit("[")
        elif tag == "img":
            src = attr_map.get("src") or ""
            alt = (attr_map.get("alt") or "image").replace("\n", " ").strip()
            if src:
                self._emit(f"\n\n![{alt}]({src})\n\n")
        elif tag == "table":
            self.in_table = True
            self.table_rows = []
        elif tag == "tr" and self.in_table:
            self.row_cells = []
        elif tag in ("td", "th") and self.in_table:
            self.current_cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._emit("\n")
        elif tag == "pre":
            self.in_pre = False
            self._emit("\n```\n\n")
        elif tag == "code" and not self.in_pre:
            self._emit("`")
        elif tag in ("strong", "b"):
            self._emit("**")
        elif tag in ("em", "i"):
            self._emit("*")
        elif tag == "a" and self.link_href:
            self._emit(f"]({self.link_href})")
            self.link_href = None
        elif tag in ("td", "th") and self.in_table and self.current_cell is not None:
            cell_text = re.sub(r"\s+", " ", "".join(self.current_cell)).strip()
            self.row_cells.append(cell_text.replace("|", "\\|"))
            self.current_cell = None
        elif tag == "tr" and self.in_table:
            if any(self.row_cells):
                self.table_rows.append(self.row_cells)
            self.row_cells = []
        elif tag == "table" and self.in_table:
            self.in_table = False
            if self.table_rows:
                col_count = max(len(r) for r in self.table_rows)
                lines = []
                for idx, r in enumerate(self.table_rows):
                    padded = r + [""] * (col_count - len(r))
                    lines.append("| " + " | ".join(padded) + " |")
                    if idx == 0:
                        lines.append("| " + " | ".join(["---"] * col_count) + " |")
                self.parts.append("\n\n" + "\n".join(lines) + "\n\n")
            self.table_rows = []

    def handle_data(self, data: str) -> None:
        text = data if self.in_pre else re.sub(r"\s+", " ", data)
        if text:
            self._emit(text)

    def get_markdown(self) -> str:
        raw = "".join(self.parts)
        return re.sub(r"\n{3,}", "\n\n", raw).strip()


FOOTER_SECTION_MARKERS = (
    "referensi",
    "pranala luar",
    "lihat pula",
    "catatan kaki",
    "catatan",
    "daftar pustaka",
    "bacaan lanjutan",
    "pustaka",
)


def trim_encyclopedia_footer(md_text: str) -> str:
    """Trim trailing Wikipedia-style Reference/External-Links sections to save tokens."""
    lines = md_text.splitlines()
    for idx, line in enumerate(lines):
        m = re.match(r"^#{1,3}\s+\*{0,2}(.+?)\*{0,2}\s*$", line.strip())
        if not m:
            continue
        heading = re.sub(r"\s+", " ", m.group(1)).strip().lower()
        if heading in FOOTER_SECTION_MARKERS and idx > 10:
            return "\n".join(lines[:idx]).strip()
    return md_text


def html_to_markdown(html_content: str, trim_footer: bool = True) -> str:
    """Convert extracted article HTML to Markdown using markdownify or stdlib fallback."""
    try:
        import markdownify

        md = markdownify.markdownify(html_content, heading_style="ATX").strip()
    except ImportError:
        parser = SimpleHTMLToMarkdown()
        parser.feed(html_content)
        parser.close()
        md = parser.get_markdown()
    return trim_encyclopedia_footer(md) if trim_footer else md


def is_antibot_or_gate_page(url: str, title: str, body_text: str) -> str | None:
    """Detect CAPTCHA, Cloudflare, or anti-bot gate pages so extraction stops cleanly."""
    url_l = (url or "").lower()
    if "/sorry/" in url_l or "challenges.cloudflare.com" in url_l:
        return f"gate URL ({url})"

    title_l = (title or "").lower()
    for marker in ("just a moment", "attention required", "verify you are human"):
        if marker in title_l:
            return f"gate title '{marker}'"

    body_l = (body_text or "").lower()
    for marker in (
        "verify you are human",
        "checking your browser",
        "cf-browser-verification",
        "enable javascript and cookies to continue",
        "unusual traffic from your computer network",
        "our systems have detected unusual traffic",
    ):
        if marker in body_l:
            return f"gate body '{marker}'"
    return None


def load_readability(cache_path: str | None = None) -> str:
    """Load Mozilla Readability.js from cache, downloading to user cache/tmp if missing."""
    candidates = []
    if cache_path:
        candidates.append(cache_path)
    candidates.append(os.path.expanduser("~/.cache/course-skills/Readability.js"))
    candidates.append(os.path.join(tempfile.gettempdir(), "course-skills-Readability.js"))

    for path in candidates:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()

    req = urllib.request.Request(READABILITY_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        content = resp.read()

    for path in candidates:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f_out:
                f_out.write(content)
            break
        except OSError:
            continue

    return content.decode("utf-8")


def download_and_rewrite_images(
    html_content: str,
    base_url: str,
    images_dir: str,
    article_idx: int,
    max_images: int = 8,
    max_image_bytes: int = 2 * 1024 * 1024,
    rate_limited_hosts: set[str] | None = None,
) -> tuple[str, list[dict[str, str]]]:
    """Download images via BeautifulSoup and return (rewritten_html, [{file, source_url}])."""
    os.makedirs(images_dir, exist_ok=True)
    soup = BeautifulSoup(html_content, "html.parser")
    rate_limited_hosts = rate_limited_hosts if rate_limited_hosts is not None else set()
    downloaded_count = 0
    image_refs: list[dict[str, str]] = []
    seen_files: set[str] = set()

    for img in soup.find_all("img"):
        if downloaded_count >= max_images:
            break

        raw_src = (img.get("data-src") or img.get("src") or "").strip()
        if not raw_src or raw_src.startswith("data:"):
            continue

        abs_url = urljoin(base_url, raw_src)
        parsed = urlparse(abs_url)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc in rate_limited_hosts:
            continue

        ext = os.path.splitext(parsed.path)[1].lower()
        if not ext or len(ext) > 5 or not re.match(r"^\.[a-z0-9]+$", ext):
            ext = ".jpg"

        digest = hashlib.sha1(abs_url.encode("utf-8")).hexdigest()[:12]
        img_filename = f"img_{article_idx:02d}_{digest}{ext}"
        img_filepath = os.path.join(images_dir, img_filename)

        if not os.path.exists(img_filepath):
            ua = "CourseCollectorSkill/1.0 (educational local archive)" if "wikimedia.org" in parsed.netloc else USER_AGENT
            try:
                req = urllib.request.Request(abs_url, headers={"User-Agent": ua})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    content_len = resp.headers.get("Content-Length")
                    if content_len and int(content_len) > max_image_bytes:
                        print(f"  [!] Skipping oversized image ({content_len} bytes): {abs_url}")
                        continue
                    data = resp.read(max_image_bytes + 1)
                    if len(data) > max_image_bytes:
                        print(f"  [!] Skipping oversized image (>{max_image_bytes} bytes): {abs_url}")
                        continue
                    with open(img_filepath, "wb") as f_out:
                        f_out.write(data)
                downloaded_count += 1
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    rate_limited_hosts.add(parsed.netloc)
                    print(f"  [!] Rate limited (429) by {parsed.netloc}; skipping remaining images from this host.")
                else:
                    print(f"  [!] Failed to download image {abs_url}: HTTP {e.code}")
                continue
            except Exception as e:
                print(f"  [!] Failed to download image {abs_url}: {e}")
                continue

        rel_img = f"images/{img_filename}"
        img["src"] = rel_img
        if "data-src" in img.attrs:
            del img["data-src"]
        if rel_img not in seen_files:
            seen_files.add(rel_img)
            image_refs.append({"file": rel_img, "source_url": abs_url})

    return str(soup), image_refs


def load_manifest(manifest_path: str | None) -> tuple[dict, set[str], set[str]]:
    """Load manifest dict, rejected URLs, and already-extracted URLs."""
    if not manifest_path or not os.path.exists(manifest_path):
        return {"sources": [], "rejected_urls": []}, set(), set()

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    rejected = set(manifest.get("rejected_urls", []))
    extracted = set()
    for item in manifest.get("sources", []):
        url = item.get("url")
        if not url:
            continue
        if item.get("status") == "rejected":
            rejected.add(url)
        else:
            extracted.add(url)
    return manifest, rejected, extracted


def next_article_index(articles_dir: str) -> int:
    """Find next available sequential index for article_XX.md."""
    if not os.path.exists(articles_dir):
        return 1
    indices = []
    for name in os.listdir(articles_dir):
        m = re.match(r"^article_(\d+)\.md$", name)
        if m:
            indices.append(int(m.group(1)))
    return max(indices, default=0) + 1


def load_input_items(
    input_json_path: str | None,
    direct_urls: list[str] | None,
    filter_urls: set[str] | None,
    default_query: str = "",
    default_tag: str = "",
) -> list[dict[str, str]]:
    """Load URL items from search_results.json and/or direct --urls list."""
    items: list[dict[str, str]] = []

    if input_json_path:
        if not os.path.exists(input_json_path):
            raise FileNotFoundError(f"Input JSON not found: {input_json_path}")
        with open(input_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "results" in data:
            items = data["results"]
        else:
            items = [
                {"url": u, "title": "", "snippet": "", "query": data.get("query", ""), "tag": ""}
                for u in data.get("urls", [])
            ]
        if filter_urls:
            items = [it for it in items if it.get("url") in filter_urls]

    if direct_urls and not input_json_path:
        items = [
            {"url": u, "title": "", "snippet": "", "query": default_query, "tag": default_tag}
            for u in direct_urls
        ]

    return items


def has_cloakbrowser_license() -> bool:
    """Check whether CloakBrowser already has a saved or env license key without prompting."""
    if os.environ.get("CLOAKBROWSER_LICENSE_KEY"):
        return True
    try:
        from cloakbrowser.license import resolve_license_key

        return bool(resolve_license_key(None))
    except Exception:
        return False


def launch_browser(engine: str):
    """Launch CloakBrowser or Playwright Chrome/Chromium."""
    if engine == "cloakbrowser":
        if not has_cloakbrowser_license():
            raise RuntimeError(
                "CloakBrowser license key not configured. Run `python3 -m cloakbrowser login <key>` "
                "or set CLOAKBROWSER_LICENSE_KEY, or choose --engine playwright-chrome."
            )
        os.environ.setdefault("CLOAKBROWSER_SUPPRESS_FONT_WARNING", "1")
        from cloakbrowser import launch

        return None, launch(headless=True, humanize=True)

    from playwright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        if engine == "playwright-chrome":
            browser = pw.chromium.launch(channel="chrome", headless=True)
        else:
            browser = pw.chromium.launch(headless=True)
        return pw, browser
    except Exception:
        pw.stop()
        raise


def extract_articles(
    output_dir: str,
    input_json_path: str | None = None,
    direct_urls: list[str] | None = None,
    manifest_path: str | None = None,
    filter_urls: set[str] | None = None,
    download_images: bool = True,
    max_images: int = 8,
    readability_cache: str | None = None,
    engine: str = "cloakbrowser",
    default_query: str = "",
    default_tag: str = "",
    min_chars: int = 200,
    trim_footer: bool = True,
) -> list[str]:
    """Extract clean Markdown articles into <output_dir>/articles/."""
    items = load_input_items(
        input_json_path=input_json_path,
        direct_urls=direct_urls,
        filter_urls=filter_urls,
        default_query=default_query,
        default_tag=default_tag,
    )
    if not items:
        print("No matching URLs to extract.")
        return []

    manifest, rejected_urls, already_extracted = load_manifest(manifest_path)

    articles_dir = os.path.join(output_dir, "articles")
    images_dir = os.path.join(articles_dir, "images")
    os.makedirs(articles_dir, exist_ok=True)

    readability_src = load_readability(readability_cache)
    saved_files: list[str] = []
    article_idx = next_article_index(articles_dir)
    rate_limited_hosts: set[str] = set()

    pw, browser = launch_browser(engine)
    try:
        page = browser.new_page(user_agent=USER_AGENT)

        for item in items:
            url = item.get("url", "")
            if not url:
                continue
            if url in rejected_urls:
                print(f"Skipping rejected URL: {url}")
                continue
            if url in already_extracted:
                print(f"Skipping already extracted URL: {url}")
                continue
            if is_non_text_url(url):
                print(f"Skipping non-text URL: {url}")
                continue

            print(f"Extracting [{article_idx:02d}]: {url}")
            try:
                resp = page.goto(url, timeout=30000, wait_until="domcontentloaded")
                if resp is not None:
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if ctype and not ("text/html" in ctype or "application/xhtml" in ctype or "text/plain" in ctype):
                        print(f"  [!] Skipping non-HTML content-type '{ctype}': {url}")
                        continue
                if "google.com/goto" in (page.url or ""):
                    try:
                        page.wait_for_url(lambda u: "google.com/goto" not in u, timeout=10000)
                    except Exception:
                        pass
                try:
                    page.wait_for_load_state("load", timeout=8000)
                except Exception:
                    pass
                time.sleep(1.0)
                resolved_url = page.url or url
                if is_non_text_url(resolved_url):
                    print(f"Skipping non-text resolved URL: {resolved_url}")
                    continue
                if resolved_url in rejected_urls:
                    print(f"Skipping rejected resolved URL: {resolved_url}")
                    continue
                if resolved_url in already_extracted:
                    print(f"Skipping already extracted resolved URL: {resolved_url}")
                    continue

                try:
                    page_title = page.title() or ""
                    body_preview = page.locator("body").inner_text(timeout=2000) or ""
                except Exception:
                    page_title, body_preview = "", ""
                gate_reason = is_antibot_or_gate_page(resolved_url, page_title, body_preview)
                if gate_reason:
                    print(f"  [!] Anti-bot/CAPTCHA gate detected on {resolved_url} ({gate_reason}); skipping.")
                    continue

                article = None
                for parse_attempt in range(2):
                    try:
                        page.add_script_tag(content=readability_src)
                        article = page.evaluate(
                            """() => {
                                try {
                                    const clone = document.cloneNode(true);
                                    const reader = new Readability(clone);
                                    return reader.parse();
                                } catch (e) {
                                    return null;
                                }
                            }"""
                        )
                        break
                    except Exception as eval_err:
                        if "Execution context was destroyed" in str(eval_err) and parse_attempt == 0:
                            time.sleep(1.5)
                            resolved_url = page.url or resolved_url
                            continue
                        raise

                if not article or not article.get("content"):
                    print(f"  [!] No readable content extracted from {resolved_url}")
                    continue

                title = (article.get("title") or item.get("title") or f"Article {article_idx}").strip()
                html_content = article["content"]

                image_refs: list[dict[str, str]] = []
                if download_images:
                    html_content, image_refs = download_and_rewrite_images(
                        html_content,
                        resolved_url,
                        images_dir,
                        article_idx,
                        max_images=max_images,
                        rate_limited_hosts=rate_limited_hosts,
                    )

                md_text = html_to_markdown(html_content, trim_footer=trim_footer)
                if len(md_text.strip()) < min_chars:
                    print(f"  [!] Extracted content too short ({len(md_text.strip())} chars) from {resolved_url}; skipping.")
                    continue

                filename = f"article_{article_idx:02d}.md"
                filepath = os.path.join(articles_dir, filename)

                with open(filepath, "w", encoding="utf-8") as out_f:
                    out_f.write(f"# {title}\n\n")
                    out_f.write(f"- **Source URL:** {resolved_url}\n")
                    if item.get("query"):
                        out_f.write(f"- **Query:** {item['query']}\n")
                    if item.get("tag"):
                        out_f.write(f"- **Tag:** {item['tag']}\n")
                    out_f.write("\n---\n\n")
                    out_f.write(md_text)
                    out_f.write("\n")
                    if image_refs:
                        out_f.write("\n## Sumber Gambar\n\n")
                        for iref in image_refs:
                            out_f.write(f"- `{iref['file']}` — {iref['source_url']}\n")

                saved_files.append(filepath)
                already_extracted.add(url)
                already_extracted.add(resolved_url)

                if manifest_path:
                    manifest_dir = os.path.dirname(os.path.abspath(manifest_path))
                    rel_path = os.path.relpath(os.path.abspath(filepath), manifest_dir)
                    entry = {
                        "id": f"web_{article_idx:02d}",
                        "type": "web",
                        "title": title,
                        "url": resolved_url,
                        "query": item.get("query", ""),
                        "tag": item.get("tag", ""),
                        "file_path": rel_path.replace(os.sep, "/"),
                        "summary": item.get("snippet", ""),
                        "scope_check": "pending",
                        "status": "pending_review",
                    }
                    if image_refs:
                        entry["images"] = image_refs
                    manifest.setdefault("sources", []).append(entry)

                print(f"  -> Saved {filepath} ({resolved_url})")
                article_idx += 1
            except Exception as e:
                print(f"  [!] Error extracting {url}: {e}")
    finally:
        browser.close()
        if pw is not None:
            pw.stop()

    if manifest_path and saved_files:
        os.makedirs(os.path.dirname(os.path.abspath(manifest_path)), exist_ok=True)
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        print(f"Updated manifest -> {manifest_path}")

    print(f"Done. Extracted {len(saved_files)} new article(s).")
    return saved_files


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract clean Markdown articles from search_results.json or direct URLs.")
    parser.add_argument("--input", default=None, help="Optional path to search_results.json")
    parser.add_argument("--output-dir", required=True, help="Directory where articles/ will be created")
    parser.add_argument("--manifest", default=None, help="Optional sources_manifest.json to update and deduplicate against")
    parser.add_argument("--urls", nargs="*", default=None, help="URLs to extract (directly if --input is omitted, or as filter if --input is set)")
    parser.add_argument("--query", default="", help="Query label when passing --urls directly without --input")
    parser.add_argument("--tag", default="", help="Tag label when passing --urls directly without --input")
    parser.add_argument("--min-chars", type=int, default=200, help="Skip articles shorter than N characters (default: 200)")
    parser.add_argument("--max-images", type=int, default=8, help="Max images to download per article (default: 8)")
    parser.add_argument("--no-images", action="store_false", dest="download_images", default=True, help="Skip downloading images")
    parser.add_argument("--keep-footer", action="store_false", dest="trim_footer", default=True, help="Keep trailing Referensi/Pranala luar sections")
    parser.add_argument("--readability-cache", default=None, help="Custom cache file path for Readability.js")
    parser.add_argument(
        "--engine",
        choices=["cloakbrowser", "playwright-chrome", "playwright-chromium"],
        default="cloakbrowser",
        help="Browser engine for rendering & Readability extraction (default: cloakbrowser)",
    )
    args = parser.parse_args()

    if not args.input and not args.urls:
        parser.error("Provide at least --input or --urls.")

    filter_urls = set(args.urls) if (args.input and args.urls) else None
    extract_articles(
        output_dir=args.output_dir,
        input_json_path=args.input,
        direct_urls=args.urls if not args.input else None,
        manifest_path=args.manifest,
        filter_urls=filter_urls,
        download_images=args.download_images,
        max_images=args.max_images,
        readability_cache=args.readability_cache,
        engine=args.engine,
        default_query=args.query,
        default_tag=args.tag,
        min_chars=args.min_chars,
        trim_footer=args.trim_footer,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
