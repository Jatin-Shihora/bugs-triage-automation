# tests/test_pipeline.py
import sys
import os
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Ensure root project dir is in sys.path for imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from langgraph_pipeline.pipeline import run_pipeline

def test_pipeline_local_model():
    """
    Tests the full pipeline using the local LLM fallback.
    """
    bug_report = (
        "Title: Server crashes with 'AttributeError: module 'asyncio' has no attribute 'run''\n"
        "Body: When I run the server with Python 3.10, the application fails to start. "
        "The console shows an AttributeError. This was not happening with Python 3.9. "
        "It seems related to a recent library upgrade that might be using a deprecated asyncio feature."
    )

    print("🚀 Starting pipeline test with local model...")
    result = run_pipeline(bug_report)

    # --- Assertions ---
    # Check that all expected keys from the pipeline state are present
    assert "bug_report" in result
    assert "severity" in result
    assert "severity_rationale" in result
    assert "similar_issues" in result
    assert "likely_cause" in result
    assert "cause_reasoning" in result
    assert "cause_confidence" in result
    assert "patch_summary" in result
    assert "patch_code" in result
    assert "patch_steps" in result

    # --- Pretty Print Output ---
    print("\n\n✅ Pipeline test completed successfully!")
    print("===== FINAL STATE =====")
    # Use a custom encoder to handle any non-serializable types if they pop up
    print(json.dumps(result, indent=2, default=str))
    print("=======================\n")

    # Optional sanity checks on content
    assert isinstance(result["severity"], str) and len(result["severity"]) > 0
    assert isinstance(result["likely_cause"], str) and len(result["likely_cause"]) > 0
    assert isinstance(result["patch_summary"], str) and len(result["patch_summary"]) > 0
    assert isinstance(result["similar_issues"], list)

if __name__ == "__main__":
    test_pipeline_local_model()
