# AI-TOOLS : Document Processing

This repository provides setup and execution instructions for running OCR and document layout parsing using the **PaddleOCR-VL** Vision-Language Model served via **vLLM**.

## Reference Documentation
- **Official Recipe**: [vLLM PaddleOCR-VL Recipes](https://docs.vllm.ai/projects/recipes/en/latest/PaddlePaddle/PaddleOCR-VL.html)
- **Model Card**: [PaddlePaddle/PaddleOCR-VL-1.6 on Hugging Face](https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.6)

## Setup Environment

First, initialize a virtual environment and install the required dependencies:

```bash
# Create and activate the virtual environment (Python 3.12.13 is used)
uv venv --python 3.12.13
source .venv/bin/activate

# Install vLLM from nightly build (until v0.11.1 release)
uv pip install -U vllm --pre --extra-index-url https://wheels.vllm.ai/nightly --extra-index-url https://download.pytorch.org/whl/cu130 --index-strategy unsafe-best-match

# Install PaddlePaddle and PaddleOCR
uv pip install paddlepaddle-gpu==3.2.1 --extra-index-url https://www.paddlepaddle.org.cn/packages/stable/cu130
uv pip install -U "paddleocr[doc-parser]"
uv pip install safetensors

# Install required project packages
uv pip install -r requirements.txt
```

## errors tokenizers
The latest transformers 5.14.1 is installed. If you get error related tokenizers:
```bash
uv pip install tokenizers==0.22.1
```

## Deploying the vLLM Server

Deploy the `PaddleOCR-VL-1.6` model using vLLM:

```bash
export CUDA_DEVICE_ORDER=PCI_BUS_ID
vllm serve PaddlePaddle/PaddleOCR-VL-1.6 --trust-remote-code --max-num-batched-tokens 16384 --no-enable-prefix-caching --mm-processor-cache-gb 0
# or
vllm serve PaddlePaddle/PaddleOCR-VL-1.6 --trust-remote-code --max-num-batched-tokens 8096 --no-enable-prefix-caching --mm-processor-cache-gb 0
```