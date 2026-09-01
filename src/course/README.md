# Automated Course Generation MCP Server

Welcome to the Course Generation module! This system allows you to automatically generate a complete, structured educational course from a single markdown file using the power of AI (9router API) and web scraping (`CloakBrowser` + `Readability.js`).

## Architecture

This project is built using a **Modular & Dual-Purpose** architecture. Every step in the generation process is a standalone Python tool that can be executed independently via the Command Line, or orchestrated autonomously by an AI Agent via the `mcp_server.py`.

### Directory Structure
```text
src/course/
├── config/
│   └── llm.py              # Handles OpenAI configuration and .env loading
├── constants/
│   └── paths.py            # Centralizes directory paths (DATA_DIR, PROMPTS_DIR)
├── prompts/
│   ├── generator_prompt.md # Instructions for synthesizing the final lecture
│   └── parser_prompt.md    # Instructions for parsing the source book
├── tools/
│   ├── course_parser.py    # Analyzes source text and outputs a JSON outline
│   ├── search.py           # Runs a humanized Google search via CloakBrowser
│   ├── extract.py          # Scrapes and converts web pages to clean Markdown
│   └── generate.py         # Synthesizes scraped articles into a final lecture
└── mcp_server.py           # Exposes all tools above as an MCP server
```

## Prerequisites

To use this project seamlessly without needing messy environment variables like `PYTHONPATH`, it is configured as an installable Python package.

Ensure you have installed it (along with its dependencies) from the root workspace directory by running:
```bash
pip install -e .

# Note: If you are using `uv` to manage your virtual environment, run:
uv pip install -r requirements.txt && uv pip install -e .
```

You must also have a `.env` file in the workspace root with your 9router API credentials:
```env
NINEROUTER_API_URL=http://localhost:20128/v1
NINEROUTER_API_KEY=your_api_key
NINEROUTER_MODEL=thinking
```

## How To Run the MCP Server

To expose these tools to your AI agent (like Antigravity or Claude Desktop), you need to run the MCP Server. There are two ways to do this:

**Option 1: Using the FastMCP CLI (Recommended)**
```bash
fastmcp run src/course/mcp_server.py:mcp
```
This will start the server and print instructions on how to connect it to various clients.

**Option 2: Running directly with Python (Stdio mode)**
```bash
python src/course/mcp_server.py
```
This runs the server using standard input/output (stdio), which is exactly what AI desktop clients expect when using a `command` configuration.

**Option 3: Running over SSE (Network mode on 127.0.0.1)**
If you prefer not to configure absolute file paths in your AI Client, you can configure your `.env` file to use SSE mode:
```env
MCP_TRANSPORT=sse
MCP_PORT=8000
```
Then, you can start the server normally and it will use that port:
```bash
python src/course/mcp_server.py
```
*Note: You must keep this command running in your terminal for the AI to connect.*

### Connecting to an AI Client

Depending on how you ran the server above, here is how you configure your AI assistant (e.g. Claude Desktop or Cursor).

**If using Stdio (Option 2):**
```json
{
  "mcpServers": {
    "CourseGenerator": {
      "command": "python",
      "args": ["/absolute/path/to/ai-tools/src/course/mcp_server.py"]
    }
  }
}
```

**If using SSE / Port 8000 (Option 3):**
*(Note: Not all AI clients support SSE configurations yet, but for those that do, it looks like this)*
```json
{
  "mcpServers": {
    "CourseGenerator": {
      "type": "sse",
      "url": "http://127.0.0.1:8000/sse"
    }
  }
}
```

## How To Use (Agentic / MCP Workflow)

Once the server is running and connected to your AI assistant, you can simply ask your AI:
> *"I have a source book at `data/trigonometri/source.md`. Please generate the entire course."*

The Agent will intelligently loop through chapters, formulate search queries, extract articles, and synthesize the lectures, retrying any steps if the search results look poor.

## How To Use (Manual / CLI Workflow)

If you prefer to run steps manually, or want to test a specific module, you can run the tools directly from the CLI. 
*(Note: Run these from the root `ai-tools` workspace directory so Python can resolve the imports correctly)*

**1. Parse the Course Structure**
You can pass a single markdown file, OR a directory containing multiple markdown pages.
```bash
# Parsing a single file
python src/course/tools/course_parser.py --source data/trigonometri/source.md --course_name trigonometri

# Parsing a directory of pages (e.g. page_1.md, page_2.md) with a specific page range
python src/course/tools/course_parser.py --source data/trigonometri/book_pages/ --course_name trigonometri --page_start 15 --page_end 20
```

**2. Search for a Topic**
```bash
python src/course/tools/search.py --course_name trigonometri --chapter 1 --sub_chapter 1 --query "Aturan Sinus Trigonometri"
```

**3. Extract Articles**
```bash
python src/course/tools/extract.py --input data/trigonometri/chapter_1/sub_chapter_1/search_results.json
```

**4. Generate Lecture**
```bash
python src/course/tools/generate.py --dir data/trigonometri/chapter_1/sub_chapter_1/ --snippet "Original book snippet here"
```

## Customizing the AI

If you want to change the persona of the AI, the language of the output, or the structure of the JSON parsing, **you do not need to edit Python code.**

Simply open the `.md` files in the `src/course/prompts/` directory and edit the Markdown instructions directly. The Python tools will load these updated prompts on their next run.
