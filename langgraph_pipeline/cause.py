# langgraph_pipeline/cause.py
import json
import os
from typing import Dict, Any, List
import logging # You should add logging to track errors better

try:
    from langchain_openai import ChatOpenAI
except Exception:
    ChatOpenAI = None

try:
    from langchain_anthropic import ChatAnthropic
except Exception:
    ChatAnthropic = None

try:
    from llama_cpp import Llama
except Exception:
    Llama = None

# It's better to define a separate system message for the local LLM if needed
# But for now, let's stick to the main one and adjust the call.
CAUSE_SYSTEM = (
    "You are a seasoned backend lead diagnosing software defects. "
    "Given the bug report and context from similar historical issues, infer the MOST LIKELY root cause. "
    "Consider config issues, null references, race conditions, version mismatch, auth/session issues, schema drift, and I/O errors. "
    "Return STRICT JSON with fields: cause (one sentence), reasoning (2-4 sentences), confidence (0-1 float)."
)

# User template remains the same.
CAUSE_USER_TMPL = """Bug report:
---
{bug}
---

Top similar issues (may be empty):
{similar_json}

Return JSON only:
{{"cause": "...", "reasoning": "...", "confidence": 0.0}}"""


def _openai():
    # ... (same as your original)
    if ChatOpenAI and os.getenv("OPENAI_API_KEY"):
        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.1)
    return None

def _anthropic():
    # ... (same as your original)
    if ChatAnthropic and os.getenv("ANTHROPIC_API_KEY"):
        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307"), temperature=0.1)
    return None

def _local():
    model_path = os.getenv("LLAMA_CPP_MODEL_PATH")
    if Llama and model_path and os.path.exists(model_path):
        # Using a reasonable context window and thread count
        return Llama(
            model_path=model_path,
            n_ctx=int(os.getenv("LLAMA_CTX", "4096")),
            n_threads=int(os.getenv("LLAMA_THREADS", "4")),
        )
    return None

# The invocation functions remain similar, but the local one is changed.
def _invoke_openai(prompt: str) -> str:
    llm = _openai()
    if not llm:
        raise RuntimeError("OpenAI not available")
    messages = [
        {"role": "system", "content": CAUSE_SYSTEM},
        {"role": "user", "content": prompt}
    ]
    return llm.invoke(messages).content


def _invoke_anthropic(prompt: str) -> str:
    llm = _anthropic()
    if not llm:
        raise RuntimeError("Anthropic not available")
    messages = [
        {"role": "system", "content": CAUSE_SYSTEM},
        {"role": "user", "content": prompt}
    ]
    return llm.invoke(messages).content


# The fixed _invoke_local function
def _invoke_local(prompt: str) -> str:
    llm = _local()
    if not llm:
        raise RuntimeError("Local LLM not available")

    messages = [
        {"role": "system", "content": CAUSE_SYSTEM},
        {"role": "user", "content": prompt}
    ]

    # This is the key change: use create_chat_completion
    # It correctly formats the prompt for the model and can enforce JSON output
    out = llm.create_chat_completion(
        messages=messages,
        response_format={"type": "json_object"},  # This is the best way to get clean JSON
        temperature=0.1,
        # max_tokens=int(os.getenv("LLAMA_MAX_TOKENS", "768")), # This is optional
    )
    return out["choices"][0]["message"]["content"]


def _parse_json(s: str) -> Dict[str, Any]:
    # With the new approach, this function might not need to be as defensive
    # but it's good practice to keep the robust parsing.
    s = s.strip()
    if s.startswith("```"):
        s = s.split("```", 2)[1]
    start, end = s.find("{"), s.rfind("}")
    if start != -1 and end != -1:
        s = s[start : end + 1]

    # Try to load the JSON. If it fails, raise a clear error.
    try:
        data = json.loads(s)
        # normalize confidence
        data["confidence"] = float(data.get("confidence", 0.5))
        return data
    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON from LLM: {s}")
        raise e


def infer_cause(state: Dict[str, Any]) -> Dict[str, Any]:
    bug = state.get("bug_report", "").strip()
    similar = state.get("similar_issues", [])
    prompt = CAUSE_USER_TMPL.format(bug=bug, similar_json=json.dumps(similar, ensure_ascii=False, indent=2))

    providers = []
    if os.getenv("OPENAI_API_KEY"):
        providers.append(_invoke_openai)
    if os.getenv("ANTHROPIC_API_KEY"):
        providers.append(_invoke_anthropic)
    providers.append(_invoke_local)

    last_err = None
    for p in providers:
        try:
            resp = p(prompt)
            data = _parse_json(resp)

            # CRUCIAL FIX: Return immediately on success
            return {
                **state,
                "likely_cause": data.get("cause", "").strip(),
                "cause_reasoning": data.get("reasoning", "").strip(),
                "cause_confidence": float(data.get("confidence", 0.5)),
            }
        except Exception as e:
            last_err = e
            logging.warning(f"Provider {p.__name__} failed: {e}") # Log the specific failure
            continue

    raise RuntimeError(f"infer_cause failed for all providers. Last error: {last_err}")
