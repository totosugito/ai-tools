# AI Lecture Generator - Architecture Specs

## Overview
An AI-powered automated research and course generation tool. The system searches for a specific topic, extracts content from the top search results, and uses a Large Language Model (LLM) to synthesize the information into a structured lecture or study guide.

## Value Proposition
- **Saves Time:** Automates the process of finding, reading, and synthesizing multiple sources.
- **Comprehensive Coverage:** Aggregates top information from multiple sources to provide a well-rounded and objective overview.
- **Custom Formats:** Outputs content in flexible formats (e.g., Markdown study guide, slide deck script, Q&A, or structured lecture series).

## Core Architecture

### 1. Input Processing
- **Action:** User provides a topic or query (e.g., "The history of quantum computing").
- **Component:** A simple CLI or Web UI for input.

### 2. Search Step
- **Action:** Retrieve the top `n` (e.g., 10) URLs for the user's query.
- **Tooling/Services:**
  - **CloakBrowser**: A stealthy headless browser to navigate directly to Google, search the topic, and extract the top organic result URLs, bypassing anti-bot protections.

### 3. Scraping & Extraction Step
- **Action:** Iterate through the retrieved URLs and extract the main article content, ignoring noise like navigation menus, ads, and cookie banners.
- **Tooling/Services:**
  - **CloakBrowser & Readability.js**: Use the same CloakBrowser instance to visit each extracted URL. Load `Readability.js` from a local file (automatically fetched at runtime if missing) and inject it into the page context to extract clean text while bypassing Content Security Policy (CSP) blocks.
- **Data Filtering:** Automatically skip non-HTML content (e.g., `.pdf`, `.jpg`) to ensure fast and reliable text extraction.
- **Output:** Clean text converted to formatted Markdown (using `markdownify`) and saved to individual `.md` files in a `data/articles/` directory. The **Source URL** and Title are prepended to the top of each file for proper AI citations later.
- **Image Handling:** By default, all images from the source articles are downloaded locally to `data/<sanitized_query>/articles/images/` and HTML image sources are rewritten to refer to the local paths before converting to Markdown. Offline mode can be disabled using the `--no-images` flag.
- **Error Handling:** Gracefully skip pages behind paywalls, broken links, or aggressive bot blockers.

### 4. AI Generation Step
- **Action:** Bundle the extracted text documents and send them to a Large Language Model (LLM) to synthesize the data into a final lecture script.
- **Tooling/Services:**
  - **9router API** (or any OpenAI-compatible endpoint) using the official `openai` Python SDK for robust JSON parsing and error handling.
  - **Model:** `thinking` (or equivalent large-context reasoning model).
- **Prompt Design (Indonesian):** 
  > "Anda adalah seorang profesor ahli. Saya memberikan Anda beberapa artikel sumber. Sintesis informasi tersebut dan buatlah naskah kuliah komprehensif berdurasi 45 menit, yang dibagi menjadi Pendahuluan, 3 Konsep Utama, dan Kesimpulan. Gunakan bahasa Indonesia yang baik dan benar. Jika ada gambar (format Markdown `![alt](url)`) yang relevan dari sumber, pastikan untuk menyertakannya di naskah kuliah. Harap kutip sumber Anda menggunakan URL yang disediakan di bagian atas artikel. Format hasil akhir dengan rapi menggunakan Markdown."
- **Alternative Approach (Map-Reduce):** If context limits are an issue, summarize each article individually first, then combine the summaries into the final lecture.

### 5. Output Generation
- **Action:** Return the formatted output to the user.
- **Formats:** Markdown, HTML, PDF, or interactive slides.

## Key Technical Challenges to Address
1. **Scraping Protections:** Overcoming CAPTCHAs and Cloudflare blocks (solved via CloakBrowser's stealth capabilities).
2. **Content Cleaning:** Extracting clean text from diverse HTML structures (solved by injecting Readability.js).
3. **Context Limits:** Handling massive text inputs without "forgetting" details (solved via large-context models or Map-Reduce).
4. **Paywalls:** Implementing timeout and fallback mechanisms for inaccessible URLs.

## How to Run the Proof of Concept (PoC)
The system is modularized into three Python scripts. We use `uv` to automatically handle dependencies at runtime:

1. **Step 1 (Search):** 
   Finds the top URLs and saves them to a query-specific folder `data/<sanitized_query>/search_results.json`.
   ```bash
   # Run interactively (will prompt for query and results limit):
   uv run src/lecture/step_1_search.py
   
   # Or run with CLI parameters (runs headless/without UI by default):
   uv run src/lecture/step_1_search.py --query "Sejarah Pramuka" --num-results 5
   
   # Run with browser UI visible:
   uv run src/lecture/step_1_search.py --query "Sejarah Pramuka" --headful
   ```

2. **Step 2 (Extraction):** 
   Visits URLs, extracts clean Markdown, and saves to `data/<sanitized_query>/articles/article_X.md`.
   ```bash
   # Run interactively (will prompt for query directory name):
   uv run --with markdownify src/lecture/step_2_extract.py
   
   # Or run with CLI parameters (downloads images by default):
   uv run --with markdownify src/lecture/step_2_extract.py --dir sejarah_pramuka
   
   # Run without downloading images offline:
   uv run --with markdownify src/lecture/step_2_extract.py --dir sejarah_pramuka --no-images
   
   # Run with browser UI visible:
   uv run --with markdownify src/lecture/step_2_extract.py --dir sejarah_pramuka --headful
   ```

3. **Step 2b (AI Prompt Customization - Optional):** 
   Generates a highly optimized, custom Markdown system prompt using AI and saves it to `data/<sanitized_query>/prompt.md`.
   ```bash
   # Run interactively (will prompt for directory and custom instructions):
   uv run --with openai --with python-dotenv src/lecture/generate_prompt.py
   
   # Or run with CLI parameters (defaults to English 'en'):
   uv run --with openai --with python-dotenv src/lecture/generate_prompt.py --dir sejarah_pramuka --instruction "pembahasan mengenai Sejarah Pramuka untuk anak SD kelas 6"
   
   # Or specify the target output language ('en' or 'id'):
   uv run --with openai --with python-dotenv src/lecture/generate_prompt.py --dir sejarah_pramuka --instruction "pembahasan mengenai Sejarah Pramuka untuk anak SD kelas 6" --language id
   ```

4. **Step 3 (AI Generation):** 
   Reads all extracted Markdown files in `data/<sanitized_query>/articles/` and uses the 9router API to write the final lecture to `data/<sanitized_query>/final_lecture.md`.
   ```bash
   # Run interactively (will prompt for query directory name):
   uv run --with openai --with python-dotenv src/lecture/step_3_generate.py
   
   # Or run with CLI parameters (defaults to English 'en'):
   uv run --with openai --with python-dotenv src/lecture/step_3_generate.py --dir sejarah_pramuka
   
   # Or specify the target output language ('en' or 'id') to force the output language:
   uv run --with openai --with python-dotenv src/lecture/step_3_generate.py --dir sejarah_pramuka --language id
   ```
