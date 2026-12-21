from app.services.embedding_service import generate_embeddings
from app.services.vector_store import search_resume_chunks
from app.services.ai_service import client


def generate_resume_based_questions(resume_id: int, topic: str):

    # 1. Generate query embedding
    query_embedding = generate_embeddings([topic])[0]

    # 2. Retrieve relevant resume sections
    relevant_chunks = search_resume_chunks(
        query_embedding=query_embedding,
        resume_id=resume_id,
        top_k=3
    )

    context = "\n".join(relevant_chunks)

    # 3. Ask Gemini to generate questions
    prompt = f"""
    You are a technical interviewer.

    Candidate resume information:
    {context}

    Interview topic: {topic}

    Generate 3 technical interview questions
    based on the candidate's actual resume experience.

    Return only the questions as a numbered list.
    """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text