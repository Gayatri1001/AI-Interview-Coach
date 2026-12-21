
import re

from app.services.ai_service import (
    evaluate_interview_answer,
    generate_follow_up_question,
)


def decide_next_action(evaluation):
    """Choose the next action based on the evaluation score."""
    score_match = re.search(
        r"Score:\s*(\d{1,2})\s*/\s*10\b",
        evaluation,
        re.IGNORECASE,
    )

    if score_match is None:
        return "review_evaluation"

    score = int(score_match.group(1))

    if not 0 <= score <= 10:
        return "review_evaluation"

    if score < 6:
        return "ask_follow_up"

    return "ask_next_question"


def evaluate_candidate_response(
    skill,
    question,
    candidate_answer,
    previous_questions=None,
):
    """Evaluate an answer and choose the next interview action."""
    evaluation = evaluate_interview_answer(
        skill=skill,
        question=question,
        candidate_answer=candidate_answer,
    )

    if not evaluation:
        raise ValueError("AI evaluation returned an empty response.")

    next_action = decide_next_action(evaluation)

    result = {
        "skill": skill,
        "question": question,
        "candidate_answer": candidate_answer,
        "evaluation": evaluation,
        "next_action": next_action,
        "follow_up_question": None,
    }

    if next_action == "ask_follow_up":
        follow_up_question = generate_follow_up_question(
            skill=skill,
            previous_question=question,
            candidate_answer=candidate_answer,
            evaluation=evaluation,
            previous_questions=previous_questions or [question],
        )

        if follow_up_question:
            result["follow_up_question"] = follow_up_question

    return result
