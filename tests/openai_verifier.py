from openai_api_key_verifier import list_models, check_model_access, verify_api_key
import os
from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL")

if verify_api_key(OPENAI_API_KEY):
    print("Key is valid!")
    print("Available models:", list_models(OPENAI_API_KEY))
    print("Has GPT-3.5 access:", check_model_access(OPENAI_API_KEY, OPENAI_MODEL))
else:
    print("Invalid API key.")
