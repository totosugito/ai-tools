# paddle_pdf_parse.py Specification

## Overview
`paddle_pdf_parse.py` is a command-line script designed to process PDF documents and images using the official `PaddleOCRVL` pipeline. It queries a local vLLM PaddleOCR-VL server to perform Optical Character Recognition (OCR) and layout analysis, generating output in various formats such as Text, Markdown, HTML, or JSON.

## Dependencies
- Standard Library: `argparse`, `base64`, `io`, `os`, `re`, `shutil`, `sys`
- Third-Party: `pypdfium2` (for PDF rendering), `paddleocr` (`PaddleOCRVL` class), `PIL` (Image processing)

## Command-Line Arguments
The script uses `argparse` and accepts the following arguments:

- `--pdf` (str): Path to the input PDF file (or image). Default: `../data/bert.pdf`.
- `--pages` (str): Page indices to process. Supports specific indices (e.g., `'0'`), comma-separated lists (`'0,1'`), ranges (`'0-2'`), or `'all'`. Default: `"0"`.
- `--host` (str): vLLM server API base URL. Default: `http://0.0.0.0:8000/v1`.
- `--model` (str): Model name served by vLLM. Default: `PaddlePaddle/PaddleOCR-VL-1.8`.
- `--pipeline-version` (str): Optional `PaddleOCRVL` pipeline version (e.g., `'v1.6'`, `'v1.8'`). Requires `paddleocr >= 3.8.0` for `'v1.8'`. Default: `None`.
- `--restructure-pages` (bool/str): Enable cross-page restructuring (merge tables, relevel titles, reconnect paragraphs) via `pipeline.restructure_pages()` in PaddleOCR-VL-1.8. Default: `False`.
- `--scale` (float): Render resolution scale for the PDF to image conversion. Higher means better quality but larger image size. Default: `2.0`.
- `--output-dir` (str): Directory to save output files. Default: `../data`.
- `--format` (str): Output file format. Choices: `text`, `markdown`, `md`, `html`, `json`. Default: `markdown`.
- `--css` (bool/str): Enable/disable inline CSS styles in generated HTML tables. Uses `str2bool` helper. Default: `False`.
- `--margin-filter` (float): Fraction of top/bottom page height to filter out (e.g. `0.05` for 5%). Default: `0.0`.
- `--remove-watermark` (bool): Flag to attempt PDF-level background watermark removal. Default: `True`.
- `--watermark-min-width` (float): Minimum width in PDF points for an image to be recognized as a watermark and removed. Default: `300.0`.
- `--save-page-image` (bool/str): Save rendered page PNG images in the output directory. Default: `False`. Set to `false` to automatically clean them up after processing.
- `--generate-toc` (bool/str): Generate `<basename>-toc.json` in `--output-dir` mapping chapters/sections from `Daftar Isi` (or markdown headings) to actual `page_*.md` files. Default: `False`.
- `--toc-only` (bool/str): Skip OCR/vLLM and only generate `<basename>-toc.json` from existing `page_*.md` files. Default: `False`.

## Core Logic & Workflow
1. **Argument Parsing & Directory Setup**: Reads the provided command-line arguments and creates the output directory if it doesn't exist.
2. **Input Handling**: 
   - **PDFs**: Uses `pypdfium2` to open the PDF and count the total pages.
   - **Images**: Treats an input image as a single-page document.
3. **Page Selection**: Parses the `--pages` argument into a list of valid, 0-based page indices to process using the `parse_pages` helper function.
4. **Environment Setup**: Sets `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK` to `"True"` to bypass PaddleX online source checks.
5. **Pipeline Initialization**: Initializes the `PaddleOCRVL` pipeline client, configuring it to use the `vllm-server` backend with the provided `--host`, `--model`, and optional `--pipeline-version`.
6. **Processing Loop**: Iterates over each selected page:
   - **Watermark Removal**: If `--remove-watermark` is active (default), it scans the page objects. Any image object wider than `--watermark-min-width` (default `300.0` points) is stripped using `page.remove_obj()` prior to rendering.
   - **Rendering**: Renders the cleaned PDF page to a PIL Image and saves it as a PNG (or copies the input image for non-PDFs).
   - **Pipeline Inference**: Runs the official `PaddleOCRVL` pipeline (`pipeline.predict(img_path)`) on the PNG.
   - **Heuristic Margin Filtering**: If `--margin-filter` is greater than `0.0`, it calculates top and bottom boundary coordinates based on page height. Any text or layout block falling entirely in the top/bottom margins is discarded from `res['parsing_res_list']` before caching results.
7. **Cross-Page Restructuring (Optional)**: If `--restructure-pages` is `True`, runs `pipeline.restructure_pages()` across the collected page results (requires `paddleocr >= 3.8.0`).
8. **Output Generation**:
   - Iterates through the processed page results and saves them in the requested `--format` via pipeline save methods.
   - Optionally strips CSS from HTML tables if `--css` is `False`.
   - Copies helper assets (like extracted sub-images) to the final output destination.
   - Cleanups the pipeline's temporary processing folders.
   - **Page Image Cleanup**: If `--save-page-image` is `False` (default), all intermediate page PNG images rendered/copied during step 6 are deleted from disk at the end of the script execution.

## Helper Functions
- `parse_pages(pages_str, num_pages)`: Parses string representations of page numbers/ranges into a sorted list of unique 0-based page indices, ignoring out-of-bounds indices.
- `strip_css_styles(text)`: Uses regular expressions to strip inline `style="..."` or `style='...'` attributes from HTML content.
- `str2bool(v)`: Robustly converts standard string true/false representations (e.g., 'yes', 'true', '1') into boolean values for `argparse`.
