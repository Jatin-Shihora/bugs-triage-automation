# Severity Node (severity.py)

# Input: Bug report text

# Output: Classification label (e.g., Critical, High, Medium, Low)

# Logic: A small LLM call or rules-based classifier.
# langgraph_pipeline/severity.py
import json
import os
from typing import Dict, Any
import logging
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)

logging.info("OpenAI key loaded: %s", bool(os.getenv("OPENAI_API_KEY")))

# OpenAI (LangChain wrapper)
try:
    from langchain_openai import ChatOpenAI
except Exception:
    ChatOpenAI = None

# Anthropic (LangChain wrapper)
try:
    from langchain_anthropic import ChatAnthropic  # pip install langchain-anthropic (optional)
except Exception:
    ChatAnthropic = None

# Local LLM (Mixtral/LLaMA) via llama-cpp-python
try:
    from llama_cpp import Llama  # optional
except Exception:
    Llama = None


class SeverityOutput(BaseModel):
    severity: str = Field(description="One of: Critical, High, Medium, Low")
    rationale: str


SEVERITY_SYSTEM_MSG = (
    "You are a senior triage engineer. Classify the severity of the bug based on user impact, "
    "data loss risk, security implications, crash frequency, and reproducibility. "
    "Return STRICT JSON with keys: severity, rationale. Allowed severities: Critical, High, Medium, Low."
)

# Update the user template for better clarity
SEVERITY_USER_TMPL = """Analyze the following bug report to classify its severity.

Bug report:
---
{bug_report}
---

Provide a JSON object with two keys: "severity" (one of: Critical, High, Medium, Low) and "rationale".

Example JSON response:
```json
{{
    "severity": "High",
    "rationale": "The bug causes a complete application crash, severely impacting user functionality."
}}
"""

def _openai_llm():
    if ChatOpenAI and os.getenv("OPENAI_API_KEY"):
        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.2)
    return None


def _anthropic_llm():
    if ChatAnthropic and os.getenv("ANTHROPIC_API_KEY"):
        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"), temperature=0.2)
    return None


def _local_llm():
    model_path = os.getenv("LLAMA_CPP_MODEL_PATH")
    if Llama and model_path and os.path.exists(model_path):
        # Reasonable defaults for a 7B–8x7B gguf; tune as needed
        return Llama(model_path=model_path, n_ctx=int(os.getenv("LLAMA_CTX", "4096")), n_threads=int(os.getenv("LLAMA_THREADS", "4")))
    return None


def _llm_inference_openai(prompt: str) -> str:
    llm = _openai_llm()
    if not llm:
        raise RuntimeError("OpenAI LLM not available")
    msg = [
        {"role": "system", "content": SEVERITY_SYSTEM_MSG},
        {"role": "user", "content": prompt},
    ]
    result = llm.invoke(msg)
    print("DEBUG OpenAI result:", result)  # 👈 see what comes back
    return getattr(result, "content", str(result))


def _llm_inference_anthropic(prompt: str) -> str:
    llm = _anthropic_llm()
    if not llm:
        raise RuntimeError("Anthropic LLM not available")
    msg = [
        {"role": "system", "content": SEVERITY_SYSTEM_MSG},
        {"role": "user", "content": prompt},
    ]
    return llm.invoke(msg).content


# Modified _llm_inference_local function
def _llm_inference_local(prompt: str) -> str:
    llm = _local_llm()
    if not llm:
        raise RuntimeError("Local LLM not available")

    # Use the correct chat template for Qwen3
    messages = [
        {"role": "system", "content": SEVERITY_SYSTEM_MSG},
        {"role": "user", "content": prompt},
    ]

    # The `llama_cpp.Llama` class has a `create_chat_completion` method that handles
    # the correct chat template automatically. It's the best way to interact
    # with chat-tuned models.
    out = llm.create_chat_completion(
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.2, # Matching with other providers
    )

    # Extract the content from the response
    return out["choices"][0]["message"]["content"]


# Modified _parse_json function
def _parse_json(s: str) -> SeverityOutput:
    if not s:
        raise ValueError("LLM returned an empty response.")

    # The response should now be clean JSON, so we can try to load it directly.
    try:
        data = json.loads(s)
        return SeverityOutput(**data)
    except json.JSONDecodeError as e:
        # If it still fails, it's a more serious issue with the model's output
        # Log the raw output for debugging
        logging.error(f"Failed to decode JSON from LLM response. Raw output: {s}")
        raise ValueError(f"Invalid JSON from LLM: {e}")


# Updated classify_severity function
def classify_severity(state: Dict[str, Any]) -> Dict[str, Any]:
    bug_report = state.get("bug_report", "").strip()
    if not bug_report:
        raise ValueError("classify_severity: 'bug_report' missing in state")

    prompt = SEVERITY_USER_TMPL.format(bug_report=bug_report)

    providers = []
    # Priority: OpenAI -> Anthropic -> Local
    if os.getenv("OPENAI_API_KEY"):
        providers.append(_llm_inference_openai)
    if os.getenv("ANTHROPIC_API_KEY"):
        providers.append(_llm_inference_anthropic)
    providers.append(_llm_inference_local)

    last_err = None
    for provider in providers:
        try:
            raw = provider(prompt)

            print(f"\n--- RAW LLM OUTPUT for Severity ---\n{raw}\n-----------------------------------\n")

            out = _parse_json(raw)
            # normalize label
            sev = out.severity.strip().capitalize()
            if sev not in {"Critical", "High", "Medium", "Low"}:
                # Soft-correct common variants
                mapping = {"blocker": "Critical", "major": "High", "minor": "Low", "medium": "Medium"}
                sev = mapping.get(sev.lower(), "Medium")

            # This is the crucial fix: return the result immediately
            return {**state, "severity": sev, "severity_rationale": out.rationale}

        except Exception as e:
            last_err = e
            # It's good practice to log which provider failed and why
            logging.warning(f"Provider {provider.__name__} failed: {e}")
            continue

    # This line is only reached if all providers fail
    raise RuntimeError(f"All severity providers failed. Last error: {last_err}")
