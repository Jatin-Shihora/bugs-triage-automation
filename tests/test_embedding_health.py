import chromadb

def test_embedding_health():
    # Connect to existing ChromaDB
    client = chromadb.PersistentClient(path="data/vector_db")
    collection = client.get_or_create_collection("bug_embeddings")

    # Check collection is not empty
    count = collection.count()
    assert count > 0, "ChromaDB collection is empty. Did you run store_embeddings.py?"

    print(f"✅ Embeddings health check passed. Found {count} embeddings in ChromaDB.")

if __name__ == "__main__":
    test_embedding_health()
