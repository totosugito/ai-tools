# batch_paddle_pdf_parse.py Specification

## Overview
`batch_paddle_pdf_parse.py` is a batch execution utility script designed to scan an input directory for PDF or image files and process each file sequentially by executing `src/paddle_pdf_parse.py`. For each processed file, a dedicated output subdirectory named after the input file's basename is automatically created inside the target output directory.

## Dependencies
- Standard Library: `argparse`, `os`, `subprocess`, `sys`
- Internal Script: `src/paddle_pdf_parse.py`

## Command-Line Arguments
The script uses `argparse` and accepts the following arguments:

- `--input-dir` (str): Directory containing PDF or image files to process. Default: `../data`.
- `--output-dir` (str): Output directory where subdirectories for each document will be created. Default: `None` (defaults to `--input-dir` if not specified).
- `--pages` (str): Page indices to process for each document (e.g., `'all'`, `'0'`, `'0-2'`). Default: `"all"`.
- `--host` (str): vLLM server API base URL. Default: `http://0.0.0.0:8000/v1`.
- `--model` (str): Model name served by vLLM. Default: `PaddlePaddle/PaddleOCR-VL-1.8`.
- `--pipeline-version` (str): Optional `PaddleOCRVL` pipeline version (e.g., `'v1.6'`, `'v1.8'`). Default: `None`.
- `--restructure-pages` (flag): Enable cross-page restructuring (PaddleOCR-VL-1.8). Default: `False`.
- `--scale` (float): Render resolution scale for PDF rendering. Default: `2.0`.
- `--format` (str): Output file format (`text`, `markdown`, `md`, `html`, `json`). Default: `markdown`.
- `--css` (flag): Enable inline CSS styles in generated HTML tables. Default: `False`.
- `--margin-filter` (float): Fraction of page height to filter from top/bottom. Default: `0.0`.
- `--no-remove-watermark` (flag): Disable PDF-level background watermark removal (which is enabled by default). Default: `False`.
- `--watermark-min-width` (float): Minimum width threshold for watermark image object removal. Default: `300.0`.
- `--save-page-image` (flag): Retain rendered page PNG images in output subdirectories. Default: `False`.
- `--generate-toc` (flag): Generate `<basename>-toc.json` in `--output-dir` mapping chapters/sections to actual `page_*.md` files. Default: `False`.
- `--toc-only` (flag): Skip OCR/vLLM and only generate `<basename>-toc.json` from existing `page_*.md` files. Default: `False`.

## Core Logic & Workflow
1. **Argument Parsing & Validation**: Validates that `--input-dir` exists. If `--output-dir` is not explicitly specified, defaults the output directory path to `--input-dir`.
2. **File Discovery**: Lists and sorts all files in `--input-dir` with valid extensions (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.bmp`, `.webp`).
3. **Batch Execution Loop**:
   - For each discovered file, invokes `src/paddle_pdf_parse.py` via `subprocess.run()`.
   - Passes along all configured parameters (`--pages`, `--host`, `--model`, `--output-dir`, etc.).
   - `paddle_pdf_parse.py` automatically creates a subdirectory named after the document (e.g., `output-dir/doc_name/`) and stores the output inside it.
4. **Error Handling & Reporting**: Catches command errors for individual files without stopping the rest of the batch queue. Displays a summary count of succeeded and failed files upon completion.

## sample command
```bash
uv run src/batch_paddle_pdf_parse.py --input-dir DIR --no-remove-watermark
```