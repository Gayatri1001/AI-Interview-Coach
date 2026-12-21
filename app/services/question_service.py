
import re

from sqlalchemy.orm import Session

from app.models.interview_question import InterviewQuestion
from app.repositories.question_repository import (
    create_interview_question,
    get_questions_by_session,
    save_question_answer,
)
from app.services.ai_service import evaluate_interview_answer


SCORE_PATTERN = re.compile(
    r"Score:\s*(\d{1,2})\s*/\s*10\b",
    re.IGNORECASE,
)


def save_interview_question(
    db: Session,
    session_id: int,
    question: str,
):
    return create_interview_question(
        db=db,
        session_id=session_id,
        question=question,
    )


def list_interview_questions(
    db: Session,
    session_id: int,
):
    return get_questions_by_session(
        db=db,
        session_id=session_id,
    )


def submit_and_evaluate_answer(
    db: Session,
    question_id: int,
    candidate_answer: str,
    skill: str,
):
    question = (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.id == question_id)
        .first()
    )

    if question is None:
        return None

    evaluation = evaluate_interview_answer(
        skill=skill,
        question=question.question,
        candidate_answer=candidate_answer,
    )

    if not evaluation:
        raise ValueError("AI evaluation returned an empty response.")

    match = SCORE_PATTERN.search(evaluation)

    if match is None:
        raise ValueError("AI evaluation did not contain a valid score.")

    score = int(match.group(1))

    if not 0 <= score <= 10:
        raise ValueError("AI score must be between 0 and 10.")

    return save_question_answer(
        db=db,
        question_id=question_id,
        candidate_answer=candidate_answer,
        evaluation=evaluation,
        score=score,
    )


def generate_interview_report(
    db: Session,
    session_id: int,
):
    questions = list_interview_questions(db, session_id)

    answered_questions = [
        question
        for question in questions
        if question.candidate_answer and question.score is not None
    ]

    scores = [question.score for question in answered_questions]

    average_score = (
        round(sum(scores) / len(scores), 2)
        if scores
        else 0
    )

    completion_percentage = (
        round((len(answered_questions) / len(questions)) * 100, 2)
        if questions
        else 0
    )

    if not scores:
        performance_rating = "Not evaluated"
    elif average_score >= 8:
        performance_rating = "Excellent"
    elif average_score >= 6:
        performance_rating = "Good"
    elif average_score >= 4:
        performance_rating = "Needs improvement"
    else:
        performance_rating = "Poor"

    if not scores:
        recommendation = (
            "Answer interview questions to receive a "
            "performance recommendation."
        )
    elif average_score >= 8:
        recommendation = (
            "Excellent work! Practice advanced questions "
            "and real-world coding problems."
        )
    elif average_score >= 6:
        recommendation = (
            "Good progress. Review missing concepts and "
            "practice more interview questions."
        )
    elif average_score >= 4:
        recommendation = (
            "Revise core concepts and practice explaining "
            "your answers with examples."
        )
    else:
        recommendation = (
            "Start with fundamental concepts and build "
            "confidence through basic practice."
        )

    return {
        "session_id": session_id,
        "total_questions": len(questions),
        "answered_questions": len(answered_questions),
        "unanswered_questions": (
            len(questions) - len(answered_questions)
        ),
        "completion_percentage": completion_percentage,
        "average_score": average_score,
        "performance_rating": performance_rating,
        "recommendation": recommendation,
        "questions": [
            {
                "question_id": question.id,
                "question": question.question,
                "candidate_answer": question.candidate_answer,
                "score": question.score,
                "evaluation": question.evaluation,
            }
            for question in questions
        ],
    }
