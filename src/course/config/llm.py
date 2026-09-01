import os
from openai import OpenAI
from dotenv import load_dotenv

def get_llm_client():
    """
    Initializes and returns the OpenAI client based on the environment variables.
    Also returns the configured model string.
    Returns: (client, model)
    """
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env"))

    API_URL = os.environ.get("NINEROUTER_API_URL", "http://localhost:20128/v1")
    API_KEY = os.environ.get("NINEROUTER_API_KEY", "sk-9f16b388e5934aec-tpyz9p-4fc223bf")
    MODEL = os.environ.get("NINEROUTER_MODEL", "thinking")

    client = OpenAI(
        base_url=API_URL,
        api_key=API_KEY
    )
    
    return client, MODEL
