# Similarity Node (similarity.py)

# Input: Bug report text

# Output: List of similar past bug reports (fetched from ChromaDB embeddings)

# Logic: Embedding search in ChromaDB → return top N results.
# langgraph_pipeline/similarity.py
import os
from typing import Dict, Any, List

import chromadb
from sentence_transformers import SentenceTransformer


def _get_chroma_collection():
    db_path = os.getenv("CHROMA_DB_PATH", "data/vector_db")
    collection_name = os.getenv("CHROMA_COLLECTION", "bug_reports")
    client = chromadb.PersistentClient(path=db_path)
    return client.get_or_create_collection(collection_name)


def _embed_model():
    model_name = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")
    return SentenceTransformer(model_name)


def retrieve_similar(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph node: query ChromaDB for semantically similar issues.
    Input:  state["bug_report"] : str
    Output: state["similar_issues"] : List[dict] with id, repo, score, preview
    """
    bug_report = state.get("bug_report", "").strip()
    if not bug_report:
        raise ValueError("retrieve_similar: 'bug_report' missing in state")

    top_k = int(os.getenv("SIMILAR_TOP_K", "5"))

    collection = _get_chroma_collection()
    model = _embed_model()

    q_emb = model.encode(bug_report).tolist()
    results = collection.query(query_embeddings=[q_emb], n_results=top_k, include=["documents", "metadatas", "distances"])

    similar: List[dict] = []
    ids = results.get("ids", [[]])[0]
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    for i in range(len(ids)):
        doc = docs[i] if i < len(docs) else ""
        preview = (doc[:280] + "…") if len(doc) > 280 else doc
        meta = metas[i] if i < len(metas) else {}
        dist = dists[i] if i < len(dists) else None
        score = 1.0 / (1.0 + (dist if dist is not None else 0.0))  # simple invert distance → higher is better

        similar.append(
            {
                "issue_id": ids[i],
                "repo": meta.get("repo"),
                "created_at": meta.get("created_at"),
                "state": meta.get("state"),
                "score": round(float(score), 6),
                "preview": preview,
            }
        )

    return {**state, "similar_issues": similar}
