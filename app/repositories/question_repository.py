
from sqlalchemy.orm import Session
from app.models.interview_question import InterviewQuestion


def create_interview_question(
    db: Session,
    session_id: int,
    question: str,
):
    interview_question = InterviewQuestion(
        session_id=session_id,
        question=question,
    )

    db.add(interview_question)
    db.commit()
    db.refresh(interview_question)

    return interview_question


def get_questions_by_session(
    db: Session,
    session_id: int,
):
    return (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.session_id == session_id)
        .order_by(InterviewQuestion.id.asc())
        .all()
    )



def save_question_answer(
    db: Session,
    question_id: int,
    candidate_answer: str,
    evaluation: str,
    score: int,
):
    question = (
        db.query(InterviewQuestion)
        .filter(InterviewQuestion.id == question_id)
        .first()
    )

    if not question:
        return None

    question.candidate_answer = candidate_answer
    question.evaluation = evaluation
    question.score = score

    db.commit()
    db.refresh(question)

    return question
