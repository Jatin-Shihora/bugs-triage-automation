# Patch Suggestion Node (patch.py)

# Input: Bug report text (and cause, similar bugs)

# Output: Suggested fix (summary, code hint, or reference commit link)
# langgraph_pipeline/patch.py
import json
import os
from typing import Dict, Any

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


PATCH_SYSTEM = (
    "You are an expert software engineer. Based on the bug report and inferred cause, propose a SAFE and MINIMAL patch. "
    "Prefer small diffs over large rewrites. If you are unsure, propose diagnostic steps. "
    "Return STRICT JSON with keys: summary, patch (as a code block or unified diff), steps (array of bullet points)."
)

PATCH_USER_TMPL = """Bug report:
---
{bug}
---

Likely cause:
{cause}

Confidence: {confidence}

Similar issues context (truncated previews):
{similar_json}

Return ONLY JSON:
{{
  "summary": "...",
  "patch": "```<language or diff>\\n...\\n```",
  "steps": ["...", "..."]
}}"""
# pydantic could be used for stronger typing


def _openai():
    if ChatOpenAI and os.getenv("OPENAI_API_KEY"):
        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.2)
    return None


def _anthropic():
    if ChatAnthropic and os.getenv("ANTHROPIC_API_KEY"):
        return ChatAnthropic(model=os.getenv("ANTHROPIC_MODEL", "claude-3-sonnet-20240229"), temperature=0.2)
    return None


def _local():
    model_path = os.getenv("LLAMA_CPP_MODEL_PATH")
    if Llama and model_path and os.path.exists(model_path):
        return Llama(model_path=model_path, n_ctx=int(os.getenv("LLAMA_CTX", "4096")), n_threads=int(os.getenv("LLAMA_THREADS", "4")))
    return None


def _invoke_openai(prompt: str) -> str:
    llm = _openai()
    if not llm:
        raise RuntimeError("OpenAI not available")
    return llm.invoke([{"role": "system", "content": PATCH_SYSTEM}, {"role": "user", "content": prompt}]).content


def _invoke_anthropic(prompt: str) -> str:
    llm = _anthropic()
    if not llm:
        raise RuntimeError("Anthropic not available")
    return llm.invoke([{"role": "system", "content": PATCH_SYSTEM}, {"role": "user", "content": prompt}]).content


def _invoke_local(prompt: str) -> str:
    llm = _local()
    if not llm:
        raise RuntimeError("Local LLM not available")

    # Use a standard list of messages for the chat completion API
    messages = [
        {"role": "system", "content": PATCH_SYSTEM},
        {"role": "user", "content": prompt}
    ]

    # Use the correct method to invoke the LLM with JSON format enforcement
    out = llm.create_chat_completion(
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.2, # Matching with other providers
        max_tokens=int(os.getenv("LLAMA_MAX_TOKENS", "1024"))
    )
    return out["choices"][0]["message"]["content"]

def _parse_json(s: str) -> Dict[str, Any]:
    s = s.strip()
    if s.startswith("```"):
        s = s.split("```", 2)[1]
    start, end = s.find("{"), s.rfind("}")
    if start != -1 and end != -1:
        s = s[start : end + 1]
    data = json.loads(s)
    # Ensure steps is a list
    steps = data.get("steps", [])
    if isinstance(steps, str):
        steps = [steps]
    data["steps"] = steps
    return data


def suggest_patch(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Input:  state["bug_report"], state.get("likely_cause"), state.get("cause_confidence"), state.get("similar_issues")
    Output: state["patch_summary"], state["patch_code"], state["patch_steps"]
    """
    bug = state.get("bug_report", "")
    cause = state.get("likely_cause", "Unknown")
    confidence = state.get("cause_confidence", 0.5)
    similar = state.get("similar_issues", [])
    # Keep similar short in prompt
    trimmed = [
        {"issue_id": s.get("issue_id"), "repo": s.get("repo"), "score": s.get("score"), "preview": (s.get("preview") or "")[:240]}
        for s in similar
    ]

    prompt = PATCH_USER_TMPL.format(bug=bug, cause=cause, confidence=confidence, similar_json=json.dumps(trimmed, ensure_ascii=False, indent=2))

    providers = []
    if os.getenv("OPENAI_API_KEY"):
        providers.append(_invoke_openai)
    if os.getenv("ANTHROPIC_API_KEY"):
        providers.append(_invoke_anthropic)
    providers.append(_invoke_local)

    last_err = None
    for p in providers:
        try:
            raw = p(prompt)
            data = _parse_json(raw)
            return {
                **state,
                "patch_summary": data.get("summary", "").strip(),
                "patch_code": data.get("patch", "").strip(),
                "patch_steps": data.get("steps", []),
            }
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(f"suggest_patch failed for all providers. Last error: {last_err}")
