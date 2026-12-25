# AI Bug Triage Bot

A GitHub bot that reads a newly opened issue and replies with a first-pass triage: a **severity rating**, the **likely root cause**, **similar past bugs**, and a **suggested fix** — so maintainers start from analysis instead of a blank page.

It is a [LangGraph](https://github.com/langchain-ai/langgraph) pipeline served by a FastAPI webhook, with retrieval over a ChromaDB index of real GitHub issues.

## How it works

```
GitHub issue opened
        │  (webhook, HMAC-verified)
        ▼
   FastAPI  /github/webhook ──► background task
                                      │
                                      ▼
   ┌──────────┐   ┌────────────┐   ┌───────┐   ┌───────┐
   │ severity │──►│ similarity │──►│ cause │──►│ patch │──► formatted comment
   └──────────┘   └────────────┘   └───────┘   └───────┘          │
                        │                                         ▼
                  ChromaDB (past issues)               posted as a GitHub App
```

| Node | File | What it does |
|------|------|--------------|
| severity | `langgraph_pipeline/severity.py` | Classifies severity and gives a rationale |
| similarity | `langgraph_pipeline/similarity.py` | Embeds the report (`all-MiniLM-L6-v2`) and retrieves nearest past issues from ChromaDB |
| cause | `langgraph_pipeline/cause.py` | Infers the likely cause, with reasoning and a confidence score, using the retrieved issues as context |
| patch | `langgraph_pipeline/patch.py` | Proposes a fix: summary, code and step-by-step instructions |

Each LLM step tries providers in order — **OpenAI → Anthropic → local llama.cpp model** — and falls back to the next one if a provider is unavailable, so the bot can run fully offline with a local GGUF model.

## What the bot posts

The reply is rendered by `format_issue_comment` in `app/github_integration.py`. Its structure:

> ### 🤖 AI Bug Triage & Suggested Fix
> #### 🚦 Severity
> **High**: *one-line rationale*
>
> #### 🕵️ Likely Cause
> **Cause**: *…* · **Confidence**: *NN%* · *Reasoning*: *…*
>
> #### 🛠️ Suggested Fix
> **Summary**: *…* — followed by a code block and **Steps to apply**
>
> *Disclaimer: This is an AI-generated suggestion. Please review it carefully before applying.*

## Project layout

```
app/                  FastAPI webhook + GitHub App integration
langgraph_pipeline/   The four triage nodes and the graph that wires them
data/                 scrape_github.py, clean_data.py (dataset building)
embeddings/           store_embeddings.py (builds the ChromaDB index)
tests/                pipeline test, embedding health check, API-key verifier
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` (never commit it):

```
GITHUB_APP_ID=...
GITHUB_INSTALLATION_ID=...
GITHUB_PRIVATE_KEY_PATH=path/to/private-key.pem
GITHUB_WEBHOOK_SECRET=...

# Any one of these LLM backends
OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...
LLAMA_CPP_MODEL_PATH=models/qwen3-4b-q4_k_m.gguf
```

### Build the knowledge base

```bash
python data/scrape_github.py        # scrape issues from open-source repos
python data/clean_data.py           # clean and format them
python embeddings/store_embeddings.py   # embed into ChromaDB (data/vector_db)
pytest tests/test_embedding_health.py   # sanity-check the index
```

### Run the bot

```bash
uvicorn app.main:app --reload
```

Point your GitHub App's webhook at `/github/webhook` (use a tunnel such as ngrok for local testing) and subscribe it to **Issues** events. Opening an issue on a repo where the app is installed triggers a triage comment.

To try the pipeline without GitHub:

```bash
python -m pytest tests/test_pipeline.py
```

## Design notes

- Webhook payloads are authenticated with `X-Hub-Signature-256` (HMAC-SHA256, constant-time compare).
- Triage runs in a background task so the webhook returns immediately.
- Pipeline failures are logged server-side; the issue only receives a generic message, never internal error text.
- Secrets, the vector DB and local models are git-ignored.

## Caveats

Suggestions are AI-generated and can be wrong — treat them as a starting point for a human maintainer, not a verdict.
