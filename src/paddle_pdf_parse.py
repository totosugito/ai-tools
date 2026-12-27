import argparse
import base64
import io
import json
import os
import re
import shutil
import sys
import pypdfium2 as pdfium
from paddleocr import PaddleOCRVL

def parse_pages(pages_str, num_pages):
    """Parse pages argument into a list of 0-based page indices."""
    if pages_str.lower() == "all":
        return list(range(num_pages))
    
    indices = []
    for part in pages_str.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            try:
                start, end = map(int, part.split("-"))
                indices.extend(range(start, end + 1))
            except ValueError:
                print(f"Warning: Invalid range format '{part}', ignoring.")
        else:
            try:
                indices.append(int(part))
            except ValueError:
                print(f"Warning: Invalid page index '{part}', ignoring.")
                
    # Filter indices to fit the actual document page range
    valid_indices = [idx for idx in indices if 0 <= idx < num_pages]
    return sorted(list(set(valid_indices)))

def strip_css_styles(text):
    """Strips inline style="..." or style='...' attributes from HTML tags."""
    # Strip style attributes with single quotes
    cleaned = re.sub(r'\s*style=\'[^\']*\'', '', text)
    # Strip style attributes with double quotes
    cleaned = re.sub(r'\s*style="[^"]*"', '', cleaned)
    return cleaned

def str2bool(v):
    """Parses standard string inputs into boolean values."""
    if isinstance(v, bool):
        return v
    if v.lower() in ('yes', 'true', 't', 'y', '1'):
        return True
    elif v.lower() in ('no', 'false', 'f', 'n', '0'):
        return False
    else:
        raise argparse.ArgumentTypeError('Boolean value expected.')

def _roman_to_int(s):
    """Converts a Roman numeral string to an integer, or returns None."""
    roman_map = {'i': 1, 'v': 5, 'x': 10, 'l': 50, 'c': 100}
    s = s.lower().strip()
    if not s or any(ch not in roman_map for ch in s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        val = roman_map[ch]
        total = total - val if val < prev else total + val
        prev = val
    return total

def _normalize_heading(text):
    """Normalizes heading text for fuzzy matching."""
    return re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', ' ', text.lower())).strip()

def _parse_toc_entries(md_files):
    """Extracts TOC entries from 'Daftar Isi' / 'Table of Contents' pages."""
    entries = []
    in_toc = False
    stop_headings = ('daftar gambar', 'daftar tabel', 'petunjuk penggunaan', 'peta pemikiran', 'bab 1', 'chapter 1')
    for page_num, filepath in md_files:
        if page_num > 25:
            break
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            heading_match = re.match(r'^#+\s+(.+)$', stripped)
            if heading_match:
                h_text = heading_match.group(1).strip().lower()
                if 'daftar isi' in h_text or 'table of contents' in h_text:
                    in_toc = True
                    continue
                if in_toc and any(h_text.startswith(s) for s in stop_headings):
                    return entries
            if not in_toc:
                continue
            # Match lines like "Bab 1 Bilangan Bulat ..... 1" or "Kata Pengantar ..... iii"
            m = re.match(r'^(.+?)\s*(?:\.{2,}|\s{2,})\s*([0-9]+|[ivxlcIVXLC]+)\s*$', stripped)
            if m:
                title = m.group(1).strip().rstrip('.').strip()
                page_label = m.group(2).strip()
                if title:
                    entries.append({"title": title, "page_label": page_label})
    return entries

def _find_heading_page(md_files, title, max_page=None):
    """Finds the 1-based md file page number where a heading matching title appears."""
    norm_target = _normalize_heading(title)
    for page_num, filepath in md_files:
        if max_page is not None and page_num > max_page:
            break
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'^#+\s+(.+)$', line.strip())
                if m:
                    norm_h = _normalize_heading(m.group(1))
                    if norm_target == norm_h or norm_target in norm_h or (len(norm_h) > 4 and norm_h in norm_target):
                        return page_num
    return None

def build_toc_from_markdown_dir(output_subdir, input_basename):
    """Builds a real page-mapped TOC structure from page_*.md files."""
    page_files = []
    for fname in sorted(os.listdir(output_subdir)):
        m = re.match(r'^page_(\d+)\.md$', fname)
        if m:
            page_files.append((int(m.group(1)), os.path.join(output_subdir, fname)))
    if not page_files:
        return None

    total_pages = page_files[-1][0]
    file_by_page = {p: os.path.basename(fp) for p, fp in page_files}
    toc_entries = _parse_toc_entries(page_files)

    # Compute Arabic page offset (file_page - book_page) using top-level Arabic entries
    offset = 0
    if toc_entries:
        offsets = []
        for ent in toc_entries:
            if ent["page_label"].isdigit() and not re.match(r'^[A-Z]\.\s', ent["title"]):
                book_p = int(ent["page_label"])
                found_p = _find_heading_page(page_files, ent["title"])
                if found_p is not None:
                    offsets.append(found_p - book_p)
        if offsets:
            offset = max(set(offsets), key=offsets.count)

    sections = []
    if toc_entries:
        # Separate top-level entries and subsections (e.g. "A. ...", "B. ...")
        flat_resolved = []
        first_arabic_file_page = None
        for ent in toc_entries:
            label = ent["page_label"]
            is_sub = bool(re.match(r'^[A-Z]\.\s', ent["title"]))
            if label.isdigit():
                book_p = int(label)
                start_p = book_p + offset
                if not is_sub and first_arabic_file_page is None:
                    first_arabic_file_page = start_p
            else:
                book_p = label
                start_p = _find_heading_page(page_files, ent["title"], max_page=first_arabic_file_page or 30)
            flat_resolved.append({
                "title": ent["title"],
                "book_page_start": book_p,
                "start_page": start_p,
                "is_sub": is_sub,
            })

        # Compute end_page for top-level and subsections
        top_indices = [i for i, x in enumerate(flat_resolved) if not x["is_sub"] and x["start_page"] is not None]
        for idx_pos, idx in enumerate(top_indices):
            cur = flat_resolved[idx]
            next_start = None
            for nxt_idx in top_indices[idx_pos + 1:]:
                if flat_resolved[nxt_idx]["start_page"] is not None:
                    next_start = flat_resolved[nxt_idx]["start_page"]
                    break
            end_p = (next_start - 1) if next_start is not None else total_pages
            end_p = max(cur["start_page"], min(end_p, total_pages))

            # Collect subsections belonging to this top-level section
            sub_end_idx = top_indices[idx_pos + 1] if idx_pos + 1 < len(top_indices) else len(flat_resolved)
            subs = []
            sub_items = [x for x in flat_resolved[idx + 1:sub_end_idx] if x["is_sub"] and x["start_page"] is not None]
            for s_i, sub in enumerate(sub_items):
                s_next = sub_items[s_i + 1]["start_page"] if s_i + 1 < len(sub_items) else (end_p + 1)
                s_end = max(sub["start_page"], min(s_next - 1, end_p))
                subs.append({
                    "title": sub["title"],
                    "book_page_start": sub["book_page_start"],
                    "book_page_end": (s_end - offset) if isinstance(sub["book_page_start"], int) else None,
                    "start_page": sub["start_page"],
                    "end_page": s_end,
                    "start_file": file_by_page.get(sub["start_page"]),
                    "end_file": file_by_page.get(s_end),
                })

            sec_obj = {
                "title": cur["title"],
                "book_page_start": cur["book_page_start"],
                "book_page_end": (end_p - offset) if isinstance(cur["book_page_start"], int) else None,
                "start_page": cur["start_page"],
                "end_page": end_p,
                "start_file": file_by_page.get(cur["start_page"]),
                "end_file": file_by_page.get(end_p),
            }
            if subs:
                sec_obj["subsections"] = subs
            sections.append(sec_obj)
    else:
        # Fallback: scan top-level headings (# or ##) across all page_*.md
        heading_items = []
        for page_num, filepath in page_files:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    m = re.match(r'^#{1,2}\s+(.+)$', line.strip())
                    if m:
                        heading_items.append((m.group(1).strip(), page_num))
                        break
        for i, (title, start_p) in enumerate(heading_items):
            end_p = (heading_items[i + 1][1] - 1) if i + 1 < len(heading_items) else total_pages
            end_p = max(start_p, end_p)
            sections.append({
                "title": title,
                "start_page": start_p,
                "end_page": end_p,
                "start_file": file_by_page.get(start_p),
                "end_file": file_by_page.get(end_p),
            })

    return {
        "document": input_basename,
        "output_dir": output_subdir,
        "total_pages": total_pages,
        "page_offset": offset,
        "sections": sections,
    }

def generate_toc_json(output_subdir, toc_path, input_basename):
    """Generates and writes the real TOC JSON file from existing page_*.md files."""
    toc_data = build_toc_from_markdown_dir(output_subdir, input_basename)
    if not toc_data:
        print(f"Warning: No page_*.md files found in {output_subdir}; skipping TOC generation.")
        return False
    with open(toc_path, "w", encoding="utf-8") as wf:
        json.dump(toc_data, wf, indent=2, ensure_ascii=False)
    print(f"Successfully wrote TOC JSON ({len(toc_data['sections'])} sections) to: {toc_path}")
    return True

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    demo_dir = os.path.dirname(script_dir)
    workspace_dir = os.path.dirname(demo_dir) # demo01.py is inside paddleocr/demo/
    default_pdf = os.path.join(workspace_dir, "data", "bert.pdf")
    default_out_dir = os.path.join(workspace_dir, "data")

    parser = argparse.ArgumentParser(description="Query local vLLM PaddleOCR-VL server using official PaddleOCRVL pipeline.")
    parser.add_argument("--pdf", type=str, default=default_pdf, help="Path to the PDF file")
    parser.add_argument("--pages", type=str, default="0", help="Page indices to process (e.g. '0', '0,1', '0-2', or 'all')")
    parser.add_argument("--host", type=str, default="http://0.0.0.0:8000/v1", help="vLLM server API base URL")
    parser.add_argument("--model", type=str, default="PaddlePaddle/PaddleOCR-VL-1.8", help="Model name served by vLLM")
    parser.add_argument("--pipeline-version", type=str, default=None, help="Optional PaddleOCRVL pipeline version (e.g. 'v1.6', 'v1.8'). Requires PaddleOCR >= 3.8.0 for 'v1.8'.")
    parser.add_argument("--restructure-pages", type=str2bool, nargs='?', const=True, default=False, help="Enable cross-page restructuring (merge tables, relevel titles, reconnect paragraphs) via pipeline.restructure_pages() in PaddleOCR-VL-1.8 (default: false).")
    parser.add_argument("--scale", type=float, default=2.0, help="Render resolution scale (higher means better quality but larger image size)")
    parser.add_argument("--output-dir", type=str, default=default_out_dir, help="Directory to save output files")
    parser.add_argument("--format", type=str, default="markdown", choices=["text", "markdown", "md", "html", "json"], help="Output file format")
    parser.add_argument("--css", type=str2bool, nargs='?', const=True, default=False, help="Enable/disable inline CSS styles in the generated HTML tables (default: false)")
    parser.add_argument("--margin-filter", type=float, default=0.0, help="Fraction of the page height at the top and bottom to automatically filter out (e.g., 0.05 for 5%%). Helps remove headers and footers that aren't natively tagged by the AI.")
    parser.add_argument("--remove-watermark", type=str2bool, nargs='?', const=True, default=True, help="Attempt to remove background watermark images from the PDF before processing (default: true).")
    parser.add_argument("--watermark-min-width", type=float, default=300.0, help="Minimum width (in PDF points) for an image object to be considered a watermark and removed (default: 300). Use a smaller value to remove smaller watermarks.")
    parser.add_argument("--save-page-image", type=str2bool, nargs='?', const=True, default=False, help="Save rendered page PNG images in the output directory (default: false). Set to false to remove them after processing.")
    parser.add_argument("--generate-toc", type=str2bool, nargs='?', const=True, default=False, help="Generate <basename>-toc.json mapping chapters/sections to actual page_*.md files (default: false).")
    parser.add_argument("--toc-only", type=str2bool, nargs='?', const=True, default=False, help="Skip OCR/vLLM and only generate <basename>-toc.json from existing page_*.md files (default: false).")
    args = parser.parse_args()

    # Automatically create the output directory if it does not exist
    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)

    input_path = args.pdf
    input_basename = os.path.splitext(os.path.basename(input_path))[0]
    output_subdir = os.path.join(args.output_dir, input_basename)
    os.makedirs(output_subdir, exist_ok=True)

    if args.toc_only:
        toc_path = os.path.join(args.output_dir, f"{input_basename}-toc.json")
        generate_toc_json(output_subdir, toc_path, input_basename)
        return

    is_pdf = input_path.lower().endswith('.pdf')

    if is_pdf:
        print(f"Opening PDF document: {input_path}")
        try:
            doc = pdfium.PdfDocument(input_path)
        except Exception as e:
            print(f"Error: Failed to open PDF file: {e}")
            sys.exit(1)
        num_pages = len(doc)
        print(f"Total pages in document: {num_pages}")
        target_pages = parse_pages(args.pages, num_pages)
        if not target_pages:
            print("Error: No valid pages selected for processing.")
            sys.exit(1)
        print(f"Selected pages to process: {target_pages}")
        num_digits = max(2, len(str(num_pages)))
    else:
        print(f"Opening image file: {input_path}")
        if not os.path.exists(input_path):
            print(f"Error: Image file does not exist: {input_path}")
            sys.exit(1)
        # For single image input, we simulate a single page
        num_pages = 1
        target_pages = [0]
        num_digits = 2

    # Set environment variable to bypass PaddleX online source check
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"

    # Initialize the official PaddleOCRVL pipeline client pointing to the vLLM server
    print("Initializing official PaddleOCRVL pipeline client...")
    try:
        pipeline_kwargs = {
            "vl_rec_backend": "vllm-server",
            "vl_rec_server_url": args.host,
            "vl_rec_api_model_name": args.model,
        }
        if args.pipeline_version:
            pipeline_kwargs["pipeline_version"] = args.pipeline_version
        pipeline = PaddleOCRVL(**pipeline_kwargs)
    except Exception as e:
        print(f"Error initializing PaddleOCRVL pipeline: {e}")
        sys.exit(1)

    results = {}
    rendered_images = []

    for page_idx in target_pages:
        if is_pdf:
            print(f"\n--- Processing Page {page_idx} ---")
        else:
            print(f"\n--- Processing Image ---")
            
        try:
            if is_pdf:
                # 1. Render page to PIL image
                page = doc[page_idx]
                
                # Optionally remove large background watermarks
                if getattr(args, 'remove_watermark', False):
                    to_remove = []
                    for obj in page.get_objects():
                        if obj.type == 3: # Type 3 is Image
                            bounds = obj.get_bounds()
                            w = bounds[2] - bounds[0]
                            # If the image width is greater than the defined threshold
                            if w > args.watermark_min_width:
                                to_remove.append(obj)
                    for obj in to_remove:
                        try:
                            page.remove_obj(obj)
                            print("Successfully removed a large background watermark image from the PDF layer.")
                        except Exception as e:
                            print(f"Warning: Failed to remove watermark object: {e}")
                
                bitmap = page.render(scale=args.scale)
                pil_image = bitmap.to_pil()

                # 2. Save PIL image on disk as PNG
                img_filename = f"page_{page_idx + 1:0{num_digits}d}.png"
                img_path = os.path.join(output_subdir, img_filename)
                pil_image.save(img_path, format="PNG")
                rendered_images.append(img_path)
                print(f"Saved page image to: {img_path}")
            else:
                # For input image, copy/use it directly
                img_filename = f"page_01.png"
                img_path = os.path.join(output_subdir, img_filename)
                # Save input image directly to target layout folder
                from PIL import Image
                with Image.open(input_path) as img:
                    img.save(img_path, format="PNG")
                rendered_images.append(img_path)
                print(f"Prepared image at: {img_path}")

            # 3. Call official PaddleOCRVL pipeline on the image
            print("Running prediction through pipeline...")
            output = pipeline.predict(img_path)
            
            for res in output:
                # Apply heuristic margin filter if requested
                if args.margin_filter > 0.0:
                    margin_pct = args.margin_filter
                    height = res.get('height', 0) if hasattr(res, 'get') else getattr(res, 'height', 0)
                    if height > 0 and 'parsing_res_list' in res:
                        top_limit = height * margin_pct
                        bottom_limit = height * (1 - margin_pct)
                        new_parsing_res = []
                        for block in res['parsing_res_list']:
                            bbox = getattr(block, 'bbox', None)
                            if not bbox and hasattr(block, 'get'):
                                bbox = block.get('bbox')
                            
                            if bbox and len(bbox) == 4:
                                ymin, ymax = bbox[1], bbox[3]
                                # Filter out if block is entirely in the top or bottom margin
                                if ymax < top_limit or ymin > bottom_limit:
                                    print(f"Filtering block in margin: {getattr(block, 'label', 'unknown')} at ymin={ymin}, ymax={ymax}")
                                    continue
                            new_parsing_res.append(block)
                        res['parsing_res_list'] = new_parsing_res

                results[page_idx] = res

        except Exception as e:
            if is_pdf:
                print(f"Error processing page {page_idx}: {e}")
            else:
                print(f"Error processing image: {e}")

    # Optionally apply PaddleOCR-VL-1.8 cross-page restructuring
    if results and args.restructure_pages:
        if hasattr(pipeline, "restructure_pages"):
            print("\nRunning cross-page restructuring (pipeline.restructure_pages)...")
            ordered_keys = sorted(results.keys())
            ordered_res = [results[k] for k in ordered_keys]
            try:
                restructured = list(pipeline.restructure_pages(ordered_res))
                if len(restructured) == len(ordered_keys):
                    results = {k: res for k, res in zip(ordered_keys, restructured)}
                else:
                    results = {idx: res for idx, res in enumerate(restructured)}
            except Exception as e:
                print(f"Warning: restructure_pages failed, falling back to per-page results: {e}")
        else:
            print("Warning: --restructure-pages requires PaddleOCR >= 3.8.0 (pipeline.restructure_pages not found); saving per-page results.")

    # Save outputs to file based on chosen format
    if results:
        fmt = args.format.lower()
        if fmt == "md":
            fmt = "markdown"

        ext_map = {
            "text": "txt",
            "markdown": "md",
            "html": "html",
            "json": "json"
        }
        ext = ext_map[fmt]
        
        for page_idx, res in results.items():
            out_filename = f"page_{page_idx + 1:0{num_digits}d}.{ext}"
            out_path = os.path.join(output_subdir, out_filename)
            
            # Temporary directory to contain the pipeline's output
            temp_dir = out_path + "_temp_dir"
            os.makedirs(temp_dir, exist_ok=True)
            
            try:
                # 1. Save using the pipeline method to the temp directory
                if fmt == "json":
                    res.save_to_json(temp_dir)
                elif fmt == "html":
                    res.save_to_html(temp_dir)
                elif fmt == "markdown" or fmt == "text":
                    res.save_to_markdown(temp_dir)
                
                # 2. Locate the generated file inside the temp directory
                generated_file = None
                if os.path.exists(temp_dir):
                    temp_files = [f for f in os.listdir(temp_dir) if f.endswith(f".{ext}")]
                    if temp_files:
                        generated_file = os.path.join(temp_dir, temp_files[0])
                
                if generated_file and os.path.exists(generated_file):
                    with open(generated_file, "r", encoding="utf-8") as rf:
                        content = rf.read()
                    
                    # 3. Strip CSS if NOT requested (default is to strip CSS styles)
                    if not args.css:
                        content = strip_css_styles(content)
                    
                    # 4. Write to the final output file path
                    with open(out_path, "w", encoding="utf-8") as wf:
                        wf.write(content)
                    
                    # Copy extracted images folder (if it exists) to output_subdir
                    temp_imgs_dir = os.path.join(temp_dir, "imgs")
                    if os.path.isdir(temp_imgs_dir):
                        final_imgs_dir = os.path.join(output_subdir, "imgs")
                        os.makedirs(final_imgs_dir, exist_ok=True)
                        for item in os.listdir(temp_imgs_dir):
                            shutil.copy(os.path.join(temp_imgs_dir, item), os.path.join(final_imgs_dir, item))
                        print(f"Extracted document images saved to: {final_imgs_dir}")
                    
                    print(f"Successfully wrote {fmt} output to: {out_path}")
                else:
                    print(f"Error: Expected output file not found in temp directory: {temp_dir}")
                    
            except Exception as e:
                print(f"Error writing output file for page {page_idx}: {e}")
            finally:
                # 5. Clean up the temp directory
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)

    # Clean up page images if not requested to save them
    if not args.save_page_image:
        for img_path in rendered_images:
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                    print(f"Removed temporary page image: {img_path}")
                except Exception as e:
                    print(f"Warning: Failed to remove temporary image {img_path}: {e}")

    # Optionally generate <basename>-toc.json from the generated markdown files
    if args.generate_toc:
        toc_path = os.path.join(args.output_dir, f"{input_basename}-toc.json")
        generate_toc_json(output_subdir, toc_path, input_basename)

if __name__ == "__main__":
    main()
