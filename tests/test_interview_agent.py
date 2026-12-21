
from app.services.interview_agent import decide_next_action


def test_low_score_asks_follow_up():
    evaluation = "Score: 4/10\nAreas for Improvement: Missing concepts."

    result = decide_next_action(evaluation)

    assert result == "ask_follow_up"


def test_high_score_asks_next_question():
    evaluation = "Score: 8/10\nStrengths: Good explanation."

    result = decide_next_action(evaluation)

    assert result == "ask_next_question"


def test_missing_score_requests_review():
    evaluation = "The answer was evaluated, but no score was returned."

    result = decide_next_action(evaluation)

    assert result == "review_evaluation"


def test_invalid_score_requests_review():
    evaluation = "Score: 11/10\nStrengths: Good explanation."

    result = decide_next_action(evaluation)

    assert result == "review_evaluation"
