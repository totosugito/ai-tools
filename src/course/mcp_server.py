import argparse
import sys
import os

from fastmcp import FastMCP
from course.tools.course_parser import parse_course_structure
from course.tools.search import search_topic_urls
from course.tools.extract import extract_articles
from course.tools.generate import generate_lecture_content

mcp = FastMCP("CourseGenerator")

@mcp.tool()
def parse_course(source_path: str, course_name: str, page_start: int = None, page_end: int = None) -> str:
    """
    Parses a source book markdown file (or directory of files) into a structured JSON outline of the course.
    Use page_start and page_end to restrict parsing to a specific page range if source_path is a directory.
    Returns a success message with the parsed course structure summary.
    """
    try:
        structure = parse_course_structure(source_path, course_name, page_start, page_end)
        return f"Success! Parsed course structure with {len(structure.get('chapters', []))} chapters."
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def search_topic(course_name: str, chapter: str, sub_chapter: str, query: str, num_results: int = 5) -> str:
    """
    Executes a Google search for a highly specific sub-chapter topic and returns the top relevant URLs.
    Saves the URLs to search_results.json in the specific sub-chapter folder.
    Returns a message containing the path to the saved JSON file.
    """
    try:
        path = search_topic_urls(course_name, chapter, sub_chapter, query, num_results)
        return f"Success! Saved URLs for '{query}' to {path}"
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def extract_topic_articles(input_json_path: str) -> str:
    """
    Scrapes and extracts clean Markdown content from a list of URLs defined in the input json.
    Saves the resulting markdown files in the articles/ directory next to the json file.
    Returns a success message with the number of extracted articles.
    """
    try:
        saved_files = extract_articles(input_json_path, download_images=True)
        return f"Success! Extracted {len(saved_files)} articles to {os.path.dirname(input_json_path)}/articles/"
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
def synthesize_lecture(sub_chapter_dir: str, original_snippet: str = "") -> str:
    """
    Synthesizes the final lecture markdown for a specific sub-chapter based on scraped articles and the original book text.
    Returns a success message with the path to the generated lecture.md.
    """
    try:
        path = generate_lecture_content(sub_chapter_dir, original_snippet)
        return f"Success! Generated lecture saved to {path}"
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    from dotenv import load_dotenv
    
    # Load .env file from workspace root
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
    
    transport = os.environ.get("MCP_TRANSPORT", "stdio").lower()
    port = int(os.environ.get("MCP_PORT", 8000))
    
    if transport == "sse":
        print(f"Starting CourseGenerator MCP Server (SSE mode on port {port}, endpoint: http://127.0.0.1:{port}/sse)...")
        mcp.run(transport="sse", port=port, host="127.0.0.1")
    elif transport in ("http", "streamable-http"):
        print(f"Starting CourseGenerator MCP Server (HTTP mode on port {port}, endpoint: http://127.0.0.1:{port}/mcp)...")
        mcp.run(
            transport="http",
            port=port,
            host="127.0.0.1",
            json_response=True,
            stateless_http=True,
        )
    else:
        mcp.run()



