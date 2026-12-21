import chromadb
from pathlib import Path

# Store ChromaDB data inside the project
BASE_DIR = Path(__file__).resolve().parents[2]
CHROMA_PATH = BASE_DIR / "chroma_db"

# Create persistent ChromaDB client
chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_PATH)
)

# Create or access collection
resume_collection = chroma_client.get_or_create_collection(
    name="resume_embeddings",
    metadata={"hnsw:space": "cosine"}
)


def store_resume_chunks(resume_id, candidate_id, chunks, embeddings):
    ids = [
        f"resume_{resume_id}_chunk_{i}"
        for i in range(len(chunks))
    ]

    metadatas = [
        {
            "resume_id": resume_id,
            "candidate_id": candidate_id
        }
        for _ in chunks
    ]

    resume_collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)

def search_resume_chunks(query_embedding, resume_id, top_k=3):
    results = resume_collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"resume_id": resume_id}
    )

    return results["documents"][0]