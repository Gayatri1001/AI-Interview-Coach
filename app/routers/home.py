import re
from app.repositories.resume_repository import (
    get_resume_by_id,
    get_resume_analysis,
)
from app.services.embedding_service import generate_embeddings
from app.services.vector_store import search_resume_chunks

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    UploadFile,
    File,
    status,
)

from app.models.resume import Resume

from app.schemas.resume import ResumeResponse
from app.services.resume_service import (
    process_resume_upload,
    MAX_RESUME_SIZE,
)

from google.genai.errors import APIError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth_dependencies import get_current_user, require_role
from app.database.dependencies import get_db
from app.models.interview_question import InterviewQuestion
from app.repositories.question_repository import save_question_answer
from app.schemas.interview import (
    AnswerEvaluationRequest,
    CandidateCreate,
    InterviewSessionCreate,
    SubmitAnswerRequest,
)
from app.services.ai_service import (
    evaluate_interview_answer,
    generate_interview_question,
    analyze_resume
)
from app.services.candidate_service import (
    create_candidate,
    delete_candidate as delete_candidate_service,
    filter_candidates as filter_candidates_service,
    find_candidate,
    find_candidate_by_user_id,
    link_candidate_account as link_candidate_account_service,
    list_candidates,
    paginate_candidates as paginate_candidates_service,
    search_candidates as search_candidates_service,
    sort_candidates as sort_candidates_service,
    update_candidate as update_candidate_service,
)
from app.services.interview_agent import evaluate_candidate_response
from app.services.question_service import (
    generate_interview_report,
    list_interview_questions,
    save_interview_question,
)
from app.services.session_service import (
    change_interview_session_status,
    get_interview_session,
    list_candidate_sessions,
    start_interview_session,
)

from app.schemas.invitation import CandidateInvitationAccept

from app.services.invitation_service import (
    create_candidate_invitation,
    accept_candidate_invitation,
    revoke_candidate_invitation,
)

from app.services.email_service import (
    send_candidate_invitation_email,
    EmailDeliveryError,
)


router = APIRouter(
    prefix="/api",
    tags=["Home"],
)

SCORE_PATTERN = re.compile(
    r"Score:\s*(\d{1,2})\s*/\s*10\b",
    re.IGNORECASE,
)


def serialize_candidate(candidate):
    return {
        "id": candidate.id,
        "name": candidate.name,
        "email": candidate.email,
        "experience": candidate.experience,
    }


def get_accessible_interview_session(
    db: Session,
    session_id: int,
    *,
    current_user,
):
    """Return a session only if the current user may access its candidate."""
    session = get_interview_session(db, session_id)

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found",
        )

    if current_user.role == "recruiter":
        candidate = find_candidate(
            db,
            session.candidate_id,
            owner_id=current_user.id,
        )
    elif current_user.role == "candidate":
        candidate = find_candidate_by_user_id(
            db,
            current_user.id,
        )
        if candidate is not None and candidate.id != session.candidate_id:
            candidate = None
    else:
        candidate = None

    if candidate is None:
        # Use the same response for missing and unauthorized sessions.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found",
        )

    return session


# ---------------------------------------------------------------------------
# RECRUITER: CANDIDATE MANAGEMENT
# Static routes are declared before /candidates/{candidate_id}.
# ---------------------------------------------------------------------------


@router.get("/candidates/search")
def search_candidates(
    min_experience: int = Query(default=0, ge=0, le=40),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidates = search_candidates_service(
        db,
        min_experience,
        owner_id=current_user.id,
    )
    return [serialize_candidate(candidate) for candidate in candidates]


@router.post(
    "/candidates",
    status_code=status.HTTP_201_CREATED,
)
def add_candidate(
    candidate_data: CandidateCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    try:
        candidate = create_candidate(
            db,
            candidate_data.name,
            candidate_data.email,
            candidate_data.experience,
            owner_id=current_user.id,
        )
        return serialize_candidate(candidate)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A candidate with this email already exists.",
        ) from exc


@router.get("/candidates")
def list_candidates_endpoint(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidates = list_candidates(
        db,
        owner_id=current_user.id,
    )
    return [serialize_candidate(candidate) for candidate in candidates]


@router.get("/candidates/filter")
def filter_candidates_endpoint(
    min_experience: int = Query(ge=0, le=40),
    max_experience: int = Query(ge=0, le=40),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    if min_experience > max_experience:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Minimum experience cannot exceed maximum experience.",
        )

    candidates = filter_candidates_service(
        db,
        min_experience,
        max_experience,
        owner_id=current_user.id,
    )
    return [serialize_candidate(candidate) for candidate in candidates]


@router.get("/candidates/paginated")
def list_candidates_paginated(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidates = paginate_candidates_service(
        db,
        skip,
        limit,
        owner_id=current_user.id,
    )
    return [serialize_candidate(candidate) for candidate in candidates]


@router.get("/candidates/sort")
def sort_candidates_endpoint(
    descending: bool = False,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidates = sort_candidates_service(
        db,
        descending,
        owner_id=current_user.id,
    )
    return [serialize_candidate(candidate) for candidate in candidates]


# CREATE AND EMAIL A CANDIDATE INVITATION
@router.post("/candidates/{candidate_id}/invitation")
def create_candidate_invitation_endpoint(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    invitation, error = create_candidate_invitation(
        db,
        candidate_id=candidate_id,
        recruiter_id=current_user.id,
    )

    if error == "candidate_not_found":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found.",
        )

    if error == "profile_already_linked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Candidate profile is already linked.",
        )

    try:
        send_candidate_invitation_email(
            recipient_email=invitation["candidate_email"],
            token=invitation["token"],
            expires_at=invitation["expires_at"],
        )
    except EmailDeliveryError as exc:
        revoke_candidate_invitation(
            db,
            invitation["invitation_id"],
            recruiter_id=current_user.id,
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invitation email could not be delivered.",
        ) from exc

    # Never return the raw invitation token.
    return {
        "message": "Candidate invitation email sent successfully.",
        "invitation_id": invitation["invitation_id"],
        "candidate_email": invitation["candidate_email"],
        "expires_at": invitation["expires_at"],
    }


# ACCEPT CANDIDATE INVITATION
@router.post("/candidates/me/accept-invitation")
def accept_candidate_invitation_endpoint(
    request: CandidateInvitationAccept,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    result, error = accept_candidate_invitation(
        db,
        raw_token=request.token,
        candidate_user_id=current_user.id,
    )

    if error is not None:
        error_responses = {
            "invalid_invitation": (
                status.HTTP_400_BAD_REQUEST,
                "Invalid invitation token.",
            ),
            "invitation_already_used": (
                status.HTTP_409_CONFLICT,
                "Invitation has already been used.",
            ),
            "invitation_expired": (
                status.HTTP_410_GONE,
                "Invitation has expired.",
            ),
            "invalid_user_role": (
                status.HTTP_403_FORBIDDEN,
                "Only candidate accounts can accept invitations.",
            ),
            "candidate_account_inactive": (
                status.HTTP_403_FORBIDDEN,
                "Candidate account is inactive.",
            ),
            "candidate_not_found": (
                status.HTTP_404_NOT_FOUND,
                "Candidate profile not found.",
            ),
            "invitation_no_longer_valid": (
                status.HTTP_409_CONFLICT,
                "Invitation is no longer valid.",
            ),
            "email_mismatch": (
                status.HTTP_403_FORBIDDEN,
                "Your registered email does not match the invitation.",
            ),
            "profile_already_linked": (
                status.HTTP_409_CONFLICT,
                "Candidate profile is already linked.",
            ),
            "account_already_linked": (
                status.HTTP_409_CONFLICT,
                "Your account is already linked to another profile.",
            ),
        }

        error_status, error_message = error_responses.get(
            error,
            (
                status.HTTP_400_BAD_REQUEST,
                "Unable to accept invitation.",
            ),
        )

        raise HTTPException(
            status_code=error_status,
            detail=error_message,
        )

    return result


@router.post("/candidates/{candidate_id}/link-account")
def link_candidate_account_endpoint(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidate, error = link_candidate_account_service(
        db,
        candidate_id,
        owner_id=current_user.id,
    )

    error_responses = {
        "candidate_not_found": (
            status.HTTP_404_NOT_FOUND,
            "Candidate not found.",
        ),
        "candidate_account_not_found": (
            status.HTTP_409_CONFLICT,
            "No registered candidate account found with this email.",
        ),
        "invalid_user_role": (
            status.HTTP_409_CONFLICT,
            "The matching account is not a candidate account.",
        ),
        "candidate_account_inactive": (
            status.HTTP_409_CONFLICT,
            "The candidate account is inactive.",
        ),
        "profile_already_linked": (
            status.HTTP_409_CONFLICT,
            "This candidate profile is already linked.",
        ),
        "account_already_linked": (
            status.HTTP_409_CONFLICT,
            "This candidate account is already linked to another profile.",
        ),
    }

    if error in error_responses:
        status_code, detail = error_responses[error]
        raise HTTPException(
            status_code=status_code,
            detail=detail,
        )

    message = (
        "Candidate account was already linked."
        if error == "already_linked"
        else "Candidate account linked successfully."
    )

    return {
        "message": message,
        "candidate_id": candidate.id,
        "user_id": candidate.user_id,
    }


# ---------------------------------------------------------------------------
# CANDIDATE: SELF-SERVICE PROFILE AND INTERVIEW HISTORY
# These routes must appear before /candidates/{candidate_id}.
# ---------------------------------------------------------------------------


@router.get("/candidates/me")
def get_my_candidate_profile(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    candidate = find_candidate_by_user_id(
        db,
        current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile is not linked to this account.",
        )

    return serialize_candidate(candidate)


@router.post(
    "/resumes/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    candidate = find_candidate_by_user_id(
        db,
        current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile is not linked to this account.",
        )

    try:

        if not file.filename or not file.filename.lower().endswith((".pdf", ".docx")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only PDF and DOCX files are supported.",
            )
        file_bytes = file.file.read(MAX_RESUME_SIZE + 1)

        resume = process_resume_upload(
            db=db,
            candidate_id=candidate.id,
            file_name=file.filename or "",
            content_type=file.content_type or "",
            file_bytes=file_bytes,
        )

        return resume

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    finally:
        file.file.close()


@router.get("/candidates/me/interview-sessions")
def get_my_interview_sessions(
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    candidate = find_candidate_by_user_id(
        db,
        current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile is not linked to this account.",
        )

    sessions = list_candidate_sessions(db, candidate.id)

    return {
        "candidate_id": candidate.id,
        "total_sessions": len(sessions),
        "sessions": [
            {
                "session_id": session.id,
                "skill": session.skill,
                "difficulty": session.difficulty,
                "status": session.status,
                "created_at": session.created_at,
            }
            for session in sessions
        ],
    }


# ---------------------------------------------------------------------------
# INTERVIEW SESSION CREATION
# Recruiters may create sessions for candidates they own.
# Candidates may create sessions only for their own linked profile.
# ---------------------------------------------------------------------------


@router.post(
    "/interview-sessions",
    status_code=status.HTTP_201_CREATED,
)
def create_interview_session(
    request: InterviewSessionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if current_user.role == "recruiter":
        candidate = find_candidate(
            db,
            request.candidate_id,
            owner_id=current_user.id,
        )
    elif current_user.role == "candidate":
        candidate = find_candidate_by_user_id(
            db,
            current_user.id,
        )
        if candidate is not None and candidate.id != request.candidate_id:
            candidate = None
    else:
        candidate = None

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found or access denied.",
        )

    session = start_interview_session(
        db=db,
        candidate_id=candidate.id,
        skill=request.skill.strip(),
        difficulty=request.difficulty,
    )

    return {
        "message": "Interview session created successfully",
        "session_id": session.id,
        "candidate_id": session.candidate_id,
        "skill": session.skill,
        "difficulty": session.difficulty,
        "status": session.status,
        "created_at": session.created_at,
    }


# ---------------------------------------------------------------------------
# CANDIDATE PROFILE LOOKUP, UPDATE AND DELETE: RECRUITER ONLY
# ---------------------------------------------------------------------------


@router.get("/candidates/{candidate_id}")
def get_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidate = find_candidate(
        db,
        candidate_id,
        owner_id=current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    return serialize_candidate(candidate)


@router.put("/candidates/{candidate_id}")
def update_candidate_endpoint(
    candidate_id: int,
    candidate_data: CandidateCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    try:
        candidate = update_candidate_service(
            db,
            candidate_id,
            candidate_data.name,
            candidate_data.email,
            candidate_data.experience,
            owner_id=current_user.id,
        )

        if candidate is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Candidate not found",
            )

        return serialize_candidate(candidate)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A candidate with this email already exists.",
        ) from exc


@router.delete("/candidates/{candidate_id}")
def remove_candidate_endpoint(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidate = delete_candidate_service(
        db,
        candidate_id,
        owner_id=current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    return {
        "message": "Candidate deleted successfully",
        "id": candidate.id,
    }


# ---------------------------------------------------------------------------
# STANDALONE AI ENDPOINTS
# These retain the existing behavior and do not access stored user records.
# ---------------------------------------------------------------------------


@router.get("/interview-question")
def get_interview_question(
    skill: str = Query(..., min_length=1),
    difficulty: str = Query("beginner"),
):
    allowed_difficulties = ["beginner", "intermediate", "advanced"]
    difficulty = difficulty.lower()

    if difficulty not in allowed_difficulties:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Difficulty must be beginner, intermediate, or advanced"
            ),
        )

    try:
        question = generate_interview_question(
            skill=skill,
            difficulty=difficulty,
        )

        if not question:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI service returned an empty response",
            )

        return {
            "skill": skill,
            "difficulty": difficulty,
            "question": question,
        }
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Failed to generate an interview question "
                "using the AI service"
            ),
        ) from exc


@router.post("/evaluate-answer")
def evaluate_answer(request: AnswerEvaluationRequest):
    try:
        evaluation = evaluate_interview_answer(
            skill=request.skill,
            question=request.question,
            candidate_answer=request.candidate_answer,
        )

        if not evaluation:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="AI service returned an empty evaluation",
            )

        return {
            "skill": request.skill,
            "question": request.question,
            "candidate_answer": request.candidate_answer,
            "evaluation": evaluation,
        }
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Failed to evaluate the answer using the AI service"
            ),
        ) from exc


# ---------------------------------------------------------------------------
# INTERVIEW SESSION DETAILS AND MANAGEMENT
# Both roles can access sessions only through their authorized candidate.
# ---------------------------------------------------------------------------


@router.get("/interview-sessions/{session_id}")
def get_interview_session_details(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session = get_accessible_interview_session(
        db,
        session_id,
        current_user=current_user,
    )

    return {
        "session_id": session.id,
        "candidate_id": session.candidate_id,
        "skill": session.skill,
        "difficulty": session.difficulty,
        "status": session.status,
        "created_at": session.created_at,
    }


@router.get("/candidates/{candidate_id}/interview-sessions")
def get_candidate_interview_sessions(
    candidate_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("recruiter")),
):
    candidate = find_candidate(
        db,
        candidate_id,
        owner_id=current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate not found",
        )

    sessions = list_candidate_sessions(db, candidate_id)

    return {
        "candidate_id": candidate_id,
        "total_sessions": len(sessions),
        "sessions": [
            {
                "session_id": session.id,
                "skill": session.skill,
                "difficulty": session.difficulty,
                "status": session.status,
                "created_at": session.created_at,
            }
            for session in sessions
        ],
    }


@router.patch("/interview-sessions/{session_id}/status")
def update_interview_session_status(
    session_id: int,
    new_status: str = Query(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    get_accessible_interview_session(
        db,
        session_id,
        current_user=current_user,
    )

    try:
        session = change_interview_session_status(
            db=db,
            session_id=session_id,
            new_status=new_status.lower(),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview session not found",
        )

    return {
        "message": "Interview session status updated successfully",
        "session_id": session.id,
        "status": session.status,
    }


# ---------------------------------------------------------------------------
# CANDIDATE-ONLY INTERVIEW EXECUTION
# ---------------------------------------------------------------------------


@router.post(
    "/interview-sessions/{session_id}/questions",
    status_code=status.HTTP_201_CREATED,
)
def generate_and_save_question(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    session = get_accessible_interview_session(
        db,
        session_id,
        current_user=current_user,
    )

    if session.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot add questions to a completed session",
        )

    existing_questions = list_interview_questions(db, session_id)
    previous_questions = [
        question.question for question in existing_questions
    ]

    candidate = find_candidate_by_user_id(
        db,
        current_user.id,
    )

    resume = None

    if candidate:
        resume = (
            db.query(Resume)
            .filter(Resume.candidate_id == candidate.id)
            .order_by(Resume.created_at.desc())
            .first()
        )

    # RAG: Retrieve relevant resume sections
    resume_context = ""

    if resume and resume.extracted_text:
        try:
            query_embedding = generate_embeddings(
                [session.skill]
            )[0]

            relevant_chunks = search_resume_chunks(
                query_embedding=query_embedding,
                resume_id=resume.id,
                top_k=3,
            )

            resume_context = "\n".join(relevant_chunks)

        except Exception:
            logger.exception(
                "RAG retrieval failed for resume_id=%s",
                resume.id,
            )

            # Fallback to the complete resume
            resume_context = resume.extracted_text

    try:
        question_text = generate_interview_question(
            skill=session.skill,
            difficulty=session.difficulty,
            previous_questions=previous_questions,
            resume_text=resume_context,
        )

    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Failed to generate an interview question "
                "using the AI service"
            ),
        ) from exc

    if not question_text or not question_text.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service returned an empty question",
        )

    question_text = question_text.strip()

    existing_questions_normalized = {
        " ".join(question.question.lower().split())
        for question in existing_questions
    }

    normalized_new_question = " ".join(
        question_text.lower().split()
    )

    if normalized_new_question in existing_questions_normalized:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI generated a duplicate question. Please try again.",
        )

    saved_question = save_interview_question(
        db=db,
        session_id=session_id,
        question=question_text,
    )

    return {
        "message": "Interview question generated and saved successfully",
        "session_id": session_id,
        "question_id": saved_question.id,
        "question": saved_question.question,
    }


@router.get("/interview-sessions/{session_id}/questions")
def get_interview_session_questions(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    get_accessible_interview_session(
        db,
        session_id,
        current_user=current_user,
    )

    questions = list_interview_questions(db, session_id)

    return {
        "session_id": session_id,
        "total_questions": len(questions),
        "questions": [
            {
                "question_id": question.id,
                "question": question.question,
                "candidate_answer": question.candidate_answer,
                "evaluation": question.evaluation,
                "score": question.score,
                "created_at": question.created_at,
            }
            for question in questions
        ],
    }


@router.post("/interview-questions/{question_id}/answer")
def submit_interview_answer(
    question_id: int,
    request: SubmitAnswerRequest,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    question = (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.id == question_id)
        .first()
    )

    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview question not found",
        )

    session = get_accessible_interview_session(
        db,
        question.session_id,
        current_user=current_user,
    )

    if session.status != "in_progress":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Cannot submit answers to a completed interview session"
            ),
        )

    candidate_answer = request.candidate_answer.strip()

    if not candidate_answer:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Candidate answer cannot be empty",
        )

    existing_questions = list_interview_questions(db, session.id)
    previous_questions = [
        item.question for item in existing_questions
    ]

    try:
        agent_result = evaluate_candidate_response(
            skill=session.skill,
            question=question.question,
            candidate_answer=candidate_answer,
            previous_questions=previous_questions,
        )
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "The AI service failed while evaluating the answer "
                "or generating a follow-up question"
            ),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    evaluation = agent_result["evaluation"]
    score_match = SCORE_PATTERN.search(evaluation)

    if score_match is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI evaluation did not contain a valid score",
        )

    score = int(score_match.group(1))

    if not 0 <= score <= 10:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI score must be between 0 and 10",
        )

    follow_up_text = agent_result.get("follow_up_question")
    saved_follow_up = None

    if follow_up_text:
        normalized_follow_up = " ".join(
            follow_up_text.lower().split()
        )
        normalized_previous_questions = {
            " ".join(item.question.lower().split())
            for item in existing_questions
        }

        if normalized_follow_up in normalized_previous_questions:
            follow_up_text = None

    try:
        saved_answer = save_question_answer(
            db=db,
            question_id=question_id,
            candidate_answer=candidate_answer,
            evaluation=evaluation,
            score=score,
        )

        if follow_up_text:
            saved_follow_up = save_interview_question(
                db=db,
                session_id=session.id,
                question=follow_up_text.strip(),
            )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not save the answer or follow-up question",
        ) from exc

    return {
        "message": "Answer evaluated and saved successfully",
        "question_id": saved_answer.id,
        "question": question.question,
        "candidate_answer": saved_answer.candidate_answer,
        "evaluation": saved_answer.evaluation,
        "score": saved_answer.score,
        "next_action": agent_result["next_action"],
        "follow_up_question": (
            saved_follow_up.question if saved_follow_up else None
        ),
        "follow_up_question_id": (
            saved_follow_up.id if saved_follow_up else None
        ),
    }


# ---------------------------------------------------------------------------
# INTERVIEW REPORTS
# Both roles can access a report only if they can access its candidate.
# ---------------------------------------------------------------------------


@router.get("/interview-sessions/{session_id}/report")
def get_interview_report(
    session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    session = get_accessible_interview_session(
        db,
        session_id,
        current_user=current_user,
    )

    report = generate_interview_report(db, session_id)

    return {
        "candidate_id": session.candidate_id,
        "skill": session.skill,
        "difficulty": session.difficulty,
        "status": session.status,
        **report,
    }


@router.post("/resumes/{resume_id}/analyze")
def analyze_candidate_resume(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    candidate = find_candidate_by_user_id(
        db,
        current_user.id,
    )

    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile is not linked to this account.",
        )

    resume = get_resume_by_id(
        db,
        resume_id,
        candidate.id,
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found.",
        )

    try:
        if resume.analysis:
            return {
                "resume_id": resume.id,
                "candidate_id": candidate.id,
                "analysis": resume.analysis,
            }
        analysis = analyze_resume(resume.extracted_text)
        resume.analysis = analysis
        db.commit()
        db.refresh(resume)

    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Resume analysis service is unavailable.",
        ) from exc

    return {
        "resume_id": resume.id,
        "candidate_id": candidate.id,
        "analysis": analysis,
    }

@router.get("/resumes/{resume_id}/analysis")
def get_saved_resume_analysis(
    resume_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_role("candidate")),
):
    candidate = find_candidate_by_user_id(db, current_user.id)
    if candidate is None:
        raise HTTPException(
            status_code=404,
            detail="Candidate profile not found.",
        )

    analysis = get_resume_analysis(
        db=db,
        resume_id=resume_id,
        candidate_id=candidate.id,
    )

    if analysis is None:
        raise HTTPException(
            status_code=404,
            detail="Resume analysis not found.",
        )

    return {
        "resume_id": resume_id,
        "candidate_id": candidate.id,
        "analysis": analysis,
    }