
from google import genai
from google.genai import types

from app.core.config import GEMINI_API_KEY


client = genai.Client(api_key=GEMINI_API_KEY)


def generate_interview_question(
    skill: str,
    difficulty: str = "beginner",
    previous_questions: list[str] | None = None,
    resume_text: str = "",
):
    previous_questions = previous_questions or []

    previous_questions_text = (
        "\n".join(f"- {question}" for question in previous_questions)
        if previous_questions
        else "None"
    )

    prompt = f"""
You are an experienced technical interviewer.

Candidate Resume:
{resume_text}

Generate exactly ONE {difficulty}-level interview question
about {skill}.

Use the candidate's resume to understand their skills
and experience. Make the question relevant to their profile.

Previously asked questions:
{previous_questions_text}

Strict rules:
1. Do not repeat previous questions.
2. Test a different concept from previous questions.
3. Consider the candidate's experience.
4. Return only the question.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    return (response.text or "").strip()


def evaluate_interview_answer(
    skill: str,
    question: str,
    candidate_answer: str,
):
    prompt = f"""
You are a technical interviewer evaluating a candidate's answer.

Skill: {skill}
Interview Question: {question}
Candidate's Answer: {candidate_answer}

Evaluate the answer based on:
1. Technical correctness
2. Clarity of explanation
3. Completeness

Give a score out of 10.

Return your evaluation in this format:

Score: X/10

Strengths:
- What the candidate explained correctly

Areas for Improvement:
- What is missing or incorrect

Suggested Answer:
- A concise, technically correct answer
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    return (response.text or "").strip()


def generate_follow_up_question(
    skill: str,
    previous_question: str,
    candidate_answer: str,
    evaluation: str,
    previous_questions: list[str] | None = None,
):
    """Generate a follow-up question targeting a weak concept."""

    previous_questions = previous_questions or []

    previous_questions_text = (
        "\n".join(f"- {question}" for question in previous_questions)
        if previous_questions
        else "None"
    )

    prompt = f"""
You are an adaptive technical interviewer.

Skill: {skill}
Previous Question: {previous_question}
Candidate's Answer: {candidate_answer}
Evaluation: {evaluation}

Previously asked questions:
{previous_questions_text}

Your task:
1. Identify the concept the candidate struggled with.
2. Generate exactly ONE follow-up question about that concept.
3. Test understanding without repeating the previous question.
4. Do not repeat or closely rephrase any listed question.
5. Return only the question, without an answer or explanation.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    return (response.text or "").strip()


def analyze_resume(resume_text: str):
    prompt = f"""
You are an experienced technical recruiter.

Analyze the following candidate resume.

Resume:
{resume_text}

Provide the analysis in this format:

1. Professional Summary:
Write a short summary of the candidate.

2. Technical Skills:
List the technical skills found in the resume.

3. Experience:
Summarize the candidate's experience.

4. Strengths:
List the candidate's key strengths.

5. Missing Skills:
Suggest important skills the candidate could improve.

6. Overall Assessment:
Give a short assessment of the candidate's profile.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    return (response.text or "").strip()


def get_python_question(topic: str):
    """Generate a basic Python interview question."""

    return f"Explain {topic} with a simple Python example."


python_question_tool = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="get_python_question",
            description="Generate a Python interview question for a given topic.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "topic": types.Schema(
                        type=types.Type.STRING,
                        description="The Python topic for the interview question."
                    )
                },
                required=["topic"]
            )
        )
    ]
)

def run_tool_calling_demo(user_prompt: str):
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=user_prompt,
        config=types.GenerateContentConfig(
            tools=[python_question_tool],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=True
            )
        )
    )

    return response