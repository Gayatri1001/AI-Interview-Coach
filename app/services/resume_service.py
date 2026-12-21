
from app.services.text_chunking import split_text
from app.services.embedding_service import generate_embeddings
from app.services.vector_store import store_resume_chunks
import logging

logger = logging.getLogger(__name__)
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from docx import Document
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.repositories.resume_repository import create_resume


MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB

UPLOAD_DIR = (
    Path(__file__).resolve().parents[2]
    / "uploads"
    / "resumes"
)


def extract_resume_text(
    file_bytes: bytes,
    extension: str,
) -> str:
    """Extract text from a PDF or DOCX resume."""

    if extension == ".pdf":
        if not file_bytes.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file content.")

        reader = PdfReader(BytesIO(file_bytes))
        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif extension == ".docx":
        if not file_bytes.startswith(b"PK"):
            raise ValueError("Invalid DOCX file content.")

        document = Document(BytesIO(file_bytes))
        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    else:
        raise ValueError("Only PDF and DOCX files are supported.")

    if not text.strip():
        raise ValueError("No readable text found in the resume.")

    return text.strip()


def process_resume_upload(
    db: Session,
    candidate_id: int,
    file_name: str,
    content_type: str,
    file_bytes: bytes,
):
    """Validate, save and register an uploaded resume."""

    extension = Path(file_name).suffix.lower()

    if extension not in {".pdf", ".docx"}:
        raise ValueError("Only PDF and DOCX files are supported.")

    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    if len(file_bytes) > MAX_RESUME_SIZE:
        raise ValueError("Resume file size must not exceed 5 MB.")

    extracted_text = extract_resume_text(
        file_bytes,
        extension,
    )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    stored_file_name = f"{uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / stored_file_name

    file_path.write_bytes(file_bytes)

    try:
        resume = create_resume(
            db=db,
            candidate_id=candidate_id,
            file_name=file_name,
            file_path=str(file_path),
            content_type=content_type,
            file_size=len(file_bytes),
            extracted_text=extracted_text,
        )
    except Exception:
        file_path.unlink(missing_ok=True)
        raise

        # Generate and store resume embeddings for RAG
    try:
        chunks = split_text(extracted_text)

        embeddings = generate_embeddings(chunks)

        store_resume_chunks(
            resume_id=resume.id,
            candidate_id=candidate_id,
            chunks=chunks,
            embeddings=embeddings,
        )

    except Exception:
        logger.exception(
            "Failed to create resume embeddings for resume_id=%s",
            resume.id,
        )

    return resume

    return resume
