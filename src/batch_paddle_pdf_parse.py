import argparse
import os
import subprocess
import sys

def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    workspace_dir = os.path.dirname(script_dir)
    default_input_dir = os.path.join(workspace_dir, "data")
    default_output_dir = os.path.join(workspace_dir, "data")
    parse_script = os.path.join(script_dir, "paddle_pdf_parse.py")

    parser = argparse.ArgumentParser(description="Batch process PDF files in a directory using batch_paddle_pdf_parse.py")
    parser.add_argument("--input-dir", type=str, default=default_input_dir, help="Directory containing PDF/image files to process")
    parser.add_argument("--output-dir", type=str, default=None, help="Directory where subdirectories for each PDF will be created (defaults to input-dir)")
    parser.add_argument("--pages", type=str, default="all", help="Page indices to process for each document (default: 'all')")
    parser.add_argument("--host", type=str, default="http://0.0.0.0:8000/v1", help="vLLM server API base URL")
    parser.add_argument("--model", type=str, default="PaddlePaddle/PaddleOCR-VL-1.8", help="Model name served by vLLM")
    parser.add_argument("--pipeline-version", type=str, default=None, help="Optional PaddleOCRVL pipeline version (e.g. 'v1.6', 'v1.8')")
    parser.add_argument("--restructure-pages", action="store_true", help="Enable cross-page restructuring (PaddleOCR-VL-1.8)")
    parser.add_argument("--scale", type=float, default=2.0, help="Render resolution scale")
    parser.add_argument("--format", type=str, default="markdown", choices=["text", "markdown", "md", "html", "json"], help="Output file format")
    parser.add_argument("--css", action="store_true", help="Enable inline CSS styles in generated HTML tables")
    parser.add_argument("--margin-filter", type=float, default=0.0, help="Fraction of top/bottom page height to filter out")
    parser.add_argument("--no-remove-watermark", action="store_true", help="Disable watermark removal")
    parser.add_argument("--watermark-min-width", type=float, default=300.0, help="Minimum width for an image object to be treated as a watermark")
    parser.add_argument("--save-page-image", action="store_true", help="Keep intermediate page PNG images in the output directory")
    parser.add_argument("--generate-toc", action="store_true", help="Generate <basename>-toc.json mapping chapters/sections to actual page_*.md files")
    parser.add_argument("--toc-only", action="store_true", help="Skip OCR/vLLM and only generate <basename>-toc.json from existing page_*.md files")
    args = parser.parse_args()

    input_dir = os.path.abspath(args.input_dir)
    output_dir = os.path.abspath(args.output_dir) if args.output_dir else input_dir
    if not os.path.isdir(input_dir):
        print(f"Error: Input directory does not exist: {input_dir}")
        sys.exit(1)

    # Supported extensions
    valid_extensions = ('.pdf', '.png', '.jpg', '.jpeg', '.bmp', '.webp')
    files = [f for f in sorted(os.listdir(input_dir)) if f.lower().endswith(valid_extensions)]

    if not files:
        print(f"No valid PDF or image files found in: {input_dir}")
        return

    print(f"Found {len(files)} file(s) in '{input_dir}':")
    for f in files:
        print(f"  - {f}")
    print("=" * 50)

    success_count = 0
    fail_count = 0

    for idx, filename in enumerate(files, 1):
        file_path = os.path.join(input_dir, filename)
        print(f"\n[{idx}/{len(files)}] Batch processing file: {filename}")

        cmd = [
            sys.executable,
            parse_script,
            "--pdf", file_path,
            "--pages", args.pages,
            "--host", args.host,
            "--model", args.model,
            "--scale", str(args.scale),
            "--output-dir", output_dir,
            "--format", args.format,
            "--css", "true" if args.css else "false",
            "--margin-filter", str(args.margin_filter),
            "--remove-watermark", "false" if args.no_remove_watermark else "true",
            "--watermark-min-width", str(args.watermark_min_width),
            "--save-page-image", "true" if args.save_page_image else "false",
            "--generate-toc", "true" if args.generate_toc else "false",
            "--toc-only", "true" if args.toc_only else "false",
            "--restructure-pages", "true" if args.restructure_pages else "false",
        ]
        if args.pipeline_version:
            cmd.extend(["--pipeline-version", args.pipeline_version])

        try:
            result = subprocess.run(cmd, check=True)
            success_count += 1
        except subprocess.CalledProcessError as e:
            print(f"Error processing '{filename}': command returned exit code {e.returncode}")
            fail_count += 1
        except Exception as e:
            print(f"Unexpected error processing '{filename}': {e}")
            fail_count += 1

    print("\n" + "=" * 50)
    print(f"Batch processing finished! Success: {success_count}, Failed: {fail_count}")

if __name__ == "__main__":
    main()
