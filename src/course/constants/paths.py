import os

# Base directory (workspace root)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

# Data directory for inputs & outputs (override via COURSE_DATA_DIR env var)
DATA_DIR = os.environ.get("COURSE_DATA_DIR", "/media/toto/backup/Build/ai-result")

# Prompts directory
PROMPTS_DIR = os.path.join(BASE_DIR, "src", "course", "prompts")
