from app.services.ai_service import client


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    embeddings = []

    for text in texts:
        response = client.models.embed_content(
            model="gemini-embedding-001",
            contents=text
        )

        embedding = response.embeddings[0].values
        embeddings.append(embedding)

    return embeddings