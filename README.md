# AI-TOOLS : Document Processing

This repository provides setup and execution instructions for running OCR and document layout parsing using the **PaddleOCR-VL** Vision-Language Model served via **vLLM**.

## Reference Documentation
- **Official Recipe**: [vLLM PaddleOCR-VL Recipes](https://docs.vllm.ai/projects/recipes/en/latest/PaddlePaddle/PaddleOCR-VL.html)
- **Model Card (v1.6)**: [PaddlePaddle/PaddleOCR-VL-1.6 on Hugging Face](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6)
- **Model Card (v1.8)**: [PaddlePaddle/PaddleOCR-VL-1.8 on Hugging Face](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.8)

## Global vLLM Server (`/opt/vllm`)

On this machine, **vLLM** is already pre-installed globally at `/opt/vllm/venv` (Python 3.12.14, `vllm 0.31.0`, `torch 2.13.0+cu132`) with wrapper scripts in `/opt/vllm/bin`:
- `/opt/vllm/bin/vllm`: Global vLLM launcher pinned to the RTX 3090 (`CUDA_VISIBLE_DEVICES` + `VLLM_USE_FLASHINFER_SAMPLER=0`).
- `/opt/vllm/bin/serve-ocr`: Preset OCR server launcher (`serve-ocr paddleocr` for `PaddleOCR-VL-1.6`, `serve-ocr teleocr` for `TeleOCR`).

> **Note:** `/opt/vllm/venv` only contains the **vLLM server** dependencies (no `paddleocr`, `paddlepaddle`, or `pypdfium2`). You still need a separate client environment (`.venv` in this repo) to run `src/paddle_pdf_parse.py` and `src/batch_paddle_pdf_parse.py`.

### Deploying the vLLM Server via `/opt/vllm`

```bash
# Preset for PaddleOCR-VL-1.6
/opt/vllm/bin/serve-ocr paddleocr

# Or launch PaddleOCR-VL-1.8 directly using the global vLLM wrapper
/opt/vllm/bin/vllm serve PaddlePaddle/PaddleOCR-VL-1.8 --trust-remote-code --trust-request-mm-kwargs \
  --max-num-batched-tokens 16384 --no-enable-prefix-caching --mm-processor-cache-gb 0
```

## Setup Client Environment

Initialize a local virtual environment for the Python client scripts (`paddle_pdf_parse.py` / `batch_paddle_pdf_parse.py`):

```bash
# Create and activate the virtual environment (Python 3.12.13 is used)
uv venv --python 3.12.13
source .venv/bin/activate

# (Optional) Only install vLLM locally if NOT using the global /opt/vllm server
# uv pip install -U vllm --pre --extra-index-url https://wheels.vllm.ai/nightly --extra-index-url https://download.pytorch.org/whl/cu130 --index-strategy unsafe-best-match

# Install PaddlePaddle and PaddleOCR (use >= 3.8.0 for PaddleOCR-VL-1.8 features)
uv pip install paddlepaddle-gpu==3.2.1 --extra-index-url https://www.paddlepaddle.org.cn/packages/stable/cu130
uv pip install -U "paddleocr[doc-parser]"
uv pip install safetensors

# Install required project packages
uv pip install -r requirements.txt
```

## Running with PaddleOCR-VL-1.8

When serving `PaddlePaddle/PaddleOCR-VL-1.8` (with `paddleocr >= 3.8.0` in your client `.venv`), pass `--model` and `--pipeline-version v1.8` (and optionally `--restructure-pages` for cross-page table/paragraph merging):

```bash
python src/paddle_pdf_parse.py \
  --pdf data/sample.pdf \
  --pages all \
  --model PaddlePaddle/PaddleOCR-VL-1.8 \
  --pipeline-version v1.8 \
  --restructure-pages true
```

## errors tokenizers
The latest transformers 5.14.1 is installed. If you get error related tokenizers:
```bash
uv pip install tokenizers==0.22.1
```

## Deploying the vLLM Server (Manual / Local venv)

If you are not using `/opt/vllm`, deploy the model using your local `vllm`:

```bash
export CUDA_DEVICE_ORDER=PCI_BUS_ID
vllm serve PaddlePaddle/PaddleOCR-VL-1.6 --trust-remote-code --max-num-batched-tokens 16384 --no-enable-prefix-caching --mm-processor-cache-gb 0
# or for v1.8
vllm serve PaddlePaddle/PaddleOCR-VL-1.8 --trust-remote-code --trust-request-mm-kwargs --max-num-batched-tokens 16384 --no-enable-prefix-caching --mm-processor-cache-gb 0
```