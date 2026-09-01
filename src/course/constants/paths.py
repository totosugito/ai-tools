import os

# Base directory (workspace root)
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

# Data directory for outputs
DATA_DIR = os.path.join(BASE_DIR, "data")

# Prompts directory
PROMPTS_DIR = os.path.join(BASE_DIR, "src", "course", "prompts")
