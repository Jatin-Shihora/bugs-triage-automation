import json
import os
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
from tqdm import tqdm  # progress bar

# Paths
clean_file = "data/cleaned/clean_issues.jsonl"
db_dir = "data/vector_db"

# Ensure ChromaDB storage dir exists
os.makedirs(db_dir, exist_ok=True)

# Load the embedding model on GPU
print("📦 Loading embedding model (using GPU if available)...")
model = SentenceTransformer("all-MiniLM-L6-v2", device="cuda")

# Initialize ChromaDB client
client = chromadb.PersistentClient(path=db_dir)

# Delete old collection if it exists
try:
    client.delete_collection("bug_reports")
    print("🗑️ Old collection deleted.")
except Exception:
    print("ℹ️ No old collection found.")

# Create / get collection
collection = client.get_or_create_collection(name="bug_reports")

# Read cleaned issues
print("📂 Reading cleaned issues...")
with open(clean_file, "r", encoding="utf-8") as f:
    issues = [json.loads(line) for line in f]

# Prepare data
ids = [str(issue["id"]) for issue in issues]
docs = [f"{issue['title']} {issue['body']}" for issue in issues]
metas = [{
    "repo": issue["repo"],
    "state": issue["state"],
    "created_at": issue["created_at"]
} for issue in issues]

# Batch embeddings
print("⚡ Creating embeddings on GPU...")
embeddings = model.encode(docs, batch_size=32, show_progress_bar=True).tolist()

# Insert in chunks
print("💾 Storing embeddings in ChromaDB...")
batch_size = 5000
for i in tqdm(range(0, len(ids), batch_size)):
    collection.add(
        ids=ids[i:i+batch_size],
        embeddings=embeddings[i:i+batch_size],
        metadatas=metas[i:i+batch_size],
        documents=docs[i:i+batch_size]
    )

print(f"✅ Stored {len(issues)} issues in ChromaDB at {db_dir}")
