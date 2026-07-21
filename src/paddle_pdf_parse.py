import argparse
import base64
import io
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
    parser.add_argument("--model", type=str, default="PaddlePaddle/PaddleOCR-VL-1.6", help="Model name served by vLLM")
    parser.add_argument("--scale", type=float, default=2.0, help="Render resolution scale (higher means better quality but larger image size)")
    parser.add_argument("--output-dir", type=str, default=default_out_dir, help="Directory to save output files")
    parser.add_argument("--format", type=str, default="markdown", choices=["text", "markdown", "md", "html", "json"], help="Output file format")
    parser.add_argument("--css", type=str2bool, nargs='?', const=True, default=False, help="Enable/disable inline CSS styles in the generated HTML tables (default: false)")
    parser.add_argument("--margin-filter", type=float, default=0.0, help="Fraction of the page height at the top and bottom to automatically filter out (e.g., 0.05 for 5%%). Helps remove headers and footers that aren't natively tagged by the AI.")
    parser.add_argument("--remove-watermark", type=str2bool, nargs='?', const=True, default=True, help="Attempt to remove background watermark images from the PDF before processing (default: true).")
    parser.add_argument("--watermark-min-width", type=float, default=300.0, help="Minimum width (in PDF points) for an image object to be considered a watermark and removed (default: 300). Use a smaller value to remove smaller watermarks.")
    parser.add_argument("--save-page-image", type=str2bool, nargs='?', const=True, default=False, help="Save rendered page PNG images in the output directory (default: false). Set to false to remove them after processing.")
    args = parser.parse_args()

    # Automatically create the output directory if it does not exist
    if args.output_dir:
        os.makedirs(args.output_dir, exist_ok=True)

    input_path = args.pdf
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
        pipeline = PaddleOCRVL(
            vl_rec_backend="vllm-server",
            vl_rec_server_url=args.host,
            vl_rec_api_model_name=args.model
        )
    except Exception as e:
        print(f"Error initializing PaddleOCRVL pipeline: {e}")
        sys.exit(1)

    results = {}
    rendered_images = []

    # Define the output directory specifically for this input
    input_basename = os.path.splitext(os.path.basename(input_path))[0]
    output_subdir = os.path.join(args.output_dir, input_basename)
    os.makedirs(output_subdir, exist_ok=True)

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

if __name__ == "__main__":
    main()
