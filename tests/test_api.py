

from fastapi.testclient import TestClient

from sqlalchemy import create_engine

from sqlalchemy.orm import sessionmaker

from sqlalchemy.pool import StaticPool


from app.main import app

from app.database.base import Base

from app.database.dependencies import get_db

from app.models.candidate import Candidate

import pytest

from google.genai.errors import APIError

from app.routers import home

from fastapi import Depends

from sqlalchemy.orm import Session


from app.core.auth_dependencies import get_current_user

from app.models.user import User


from fastapi import Depends, Request

from fastapi.security import HTTPAuthorizationCredentials


from app.core.auth_dependencies import (

    get_current_user as real_get_current_user,

    bearer_scheme,

)


# Create a separate in-memory database for testing

test_engine = create_engine(

    "sqlite://",

    connect_args={"check_same_thread": False},

    poolclass=StaticPool,

)


TestingSessionLocal = sessionmaker(

    autocommit=False,

    autoflush=False,

    bind=test_engine,

)


# Create test tables

Base.metadata.create_all(bind=test_engine)


# Override the application's real database dependency

def override_get_db():

    db = TestingSessionLocal()

    try:

        yield db

    finally:

        db.close()


def override_get_current_user(

    request: Request,

    credentials: HTTPAuthorizationCredentials | None = Depends(

        bearer_scheme

    ),

    db: Session = Depends(override_get_db),

):

    # Preserve real JWT authentication tests.

    if request.url.path == "/api/auth/me":

        return real_get_current_user(credentials, db)

    # Use a test recruiter for existing protected API tests.

    user = (

        db.query(User)

        .filter(User.email == "test-recruiter@example.com")

        .first()

    )

    if user is None:

        user = User(

            email="test-recruiter@example.com",

            hashed_password="test-password-hash",

            role="recruiter",

            is_active=True,

        )

        db.add(user)

        db.commit()

        db.refresh(user)

    return user


app.dependency_overrides[get_db] = override_get_db

app.dependency_overrides[get_current_user] = override_get_current_user


client = TestClient(app)


# @pytest.fixture defines reusable setup logic for tests.

# autouse=True runs the fixture automatically for each test.

@pytest.fixture(autouse=True)
def clean_database():

    # drop_all() removes existing test tables.
    Base.metadata.drop_all(bind=test_engine)

    # create_all() recreates empty tables
    Base.metadata.create_all(bind=test_engine)

    yield  # yield allows the test to execute after setup


def test_api_starts():

    response = client.get("/docs")

    assert response.status_code == 200


def test_get_candidates():

    response = client.get("/api/candidates")

    assert response.status_code == 200

    assert isinstance(response.json(), list)


def test_get_nonexistent_candidate():

    response = client.get("/api/candidates/999999")

    assert response.status_code == 404

    assert response.json()["detail"] == "Candidate not found"


def test_invalid_pagination_limit():

    response = client.get(

        "/api/candidates/paginated?skip=0&limit=0"

    )

    assert response.status_code == 422


def test_duplicate_candidate_email():

    candidate = {

        "name": "Test Candidate",

        "email": "duplicate-test@example.com",

        "experience": 3,

    }

    first_response = client.post(

        "/api/candidates", json=candidate

    )

    assert first_response.status_code == 201

    second_response = client.post(

        "/api/candidates", json=candidate

    )

    assert second_response.status_code == 409


def test_filter_candidates_by_experience():

    candidate = {

        "name": "Filter Tester",

        "email": "filter-test@example.com",

        "experience": 3,

    }

    create_response = client.post(

        "/api/candidates", json=candidate

    )

    assert create_response.status_code == 201

    response = client.get(

        "/api/candidates/filter?min_experience=2&max_experience=5"

    )

    assert response.status_code == 200

    assert any(

        c["email"] == "filter-test@example.com"

        for c in response.json()

    )


def test_invalid_experience_range():

    response = client.get(

        "/api/candidates/filter?min_experience=6&max_experience=3"

    )

    assert response.status_code == 422

    assert response.json()["detail"] == (

        "Minimum experience cannot exceed maximum experience."

    )


def test_create_candidate_invalid_email():

    candidate = {

        "name": "Test Candidate",

        "email": "invalid-email",

        "experience": 3,

    }

    response = client.post("/api/candidates", json=candidate)

    assert response.status_code == 422


def test_create_candidate_invalid_experience():

    candidate = {

        "name": "Test Candidate",

        "email": "experience-test@example.com",

        "experience": 50,

    }

    response = client.post("/api/candidates", json=candidate)

    assert response.status_code == 422


def test_sort_candidates_ascending():

    candidates = [

        {

            "name": "Senior Tester",

            "email": "senior-test@example.com",

            "experience": 8,

        },

        {

            "name": "Junior Tester",

            "email": "junior-test@example.com",

            "experience": 2,

        },

    ]

    for candidate in candidates:

        response = client.post("/api/candidates", json=candidate)

        assert response.status_code == 201

    response = client.get("/api/candidates/sort?descending=false")

    assert response.status_code == 200

    experiences = [c["experience"] for c in response.json()]

    assert experiences == sorted(experiences)


def test_sort_candidates_descending():

    response = client.get("/api/candidates/sort?descending=true")

    assert response.status_code == 200

    experiences = [c["experience"] for c in response.json()]

    assert experiences == sorted(experiences, reverse=True)


def test_candidates_pagination_limit():

    for i in range(3):

        candidate = {

            "name": f"Pagination Tester {i}",

            "email": f"pagination{i}@example.com",

            "experience": i + 1,

        }

        response = client.post("/api/candidates", json=candidate)

        assert response.status_code == 201

    response = client.get("/api/candidates/paginated?skip=0&limit=2")

    assert response.status_code == 200

    assert len(response.json()) == 2


def test_generate_interview_question_success(monkeypatch):

    def mock_generate_question(skill, difficulty):

        return "What is the Global Interpreter Lock in Python?"

    monkeypatch.setattr(

        home,

        "generate_interview_question",

        mock_generate_question,

    )

    response = client.get(

        "/api/interview-question",

        params={"skill": "Python", "difficulty": "intermediate"},

    )

    assert response.status_code == 200

    assert response.json()["skill"] == "Python"

    assert response.json()["difficulty"] == "intermediate"

    assert "Global Interpreter Lock" in response.json()["question"]


def test_generate_interview_question_invalid_difficulty():

    response = client.get(

        "/api/interview-question",

        params={"skill": "Python", "difficulty": "expert"},

    )

    assert response.status_code == 422

    assert response.json()["detail"] == (

        "Difficulty must be beginner, intermediate, or advanced"

    )


def test_generate_interview_question_gemini_error(monkeypatch):

    def mock_generate_question(skill, difficulty):

        raise APIError(

            code=503,

            response_json={"error": "Simulated Gemini failure"},

            response=None,

        )

    monkeypatch.setattr(

        home,

        "generate_interview_question",

        mock_generate_question,

    )

    response = client.get(

        "/api/interview-question",

        params={"skill": "Python", "difficulty": "intermediate"},

    )

    assert response.status_code == 502

    assert response.json()["detail"] == (

        "Failed to generate an interview question using the AI service"

    )


def test_evaluate_answer_success(monkeypatch):

    def mock_evaluate_answer(skill, question, candidate_answer):

        return "Score: 8/10\n\nStrengths: Correct explanation."

    monkeypatch.setattr(

        home,

        "evaluate_interview_answer",

        mock_evaluate_answer,

    )

    response = client.post(

        "/api/evaluate-answer",

        json={

            "skill": "Python",

            "question": "What is the difference between a list and a tuple?",

            "candidate_answer": "A list is mutable, while a tuple is immutable.",

        },

    )

    assert response.status_code == 200

    assert response.json()["skill"] == "Python"

    assert "Score: 8/10" in response.json()["evaluation"]


def test_evaluate_answer_invalid_length():

    response = client.post(

        "/api/evaluate-answer",

        json={

            "skill": "Python",

            "question": "What is the difference between a list and a tuple?",

            "candidate_answer": "Yes",

        },

    )

    assert response.status_code == 422


def test_evaluate_answer_gemini_error(monkeypatch):

    def mock_evaluate_answer(skill, question, candidate_answer):

        raise APIError(

            code=503,

            response_json={"error": "Simulated Gemini failure"},

            response=None,

        )

    monkeypatch.setattr(

        home,

        "evaluate_interview_answer",

        mock_evaluate_answer,

    )

    response = client.post(

        "/api/evaluate-answer",

        json={

            "skill": "Python",

            "question": "What is the difference between a list and a tuple?",

            "candidate_answer": "A list is mutable, while a tuple is immutable.",

        },

    )

    assert response.status_code == 502

    assert response.json()["detail"] == (

        "Failed to evaluate the answer using the AI service"

    )


def test_create_interview_session():

    candidate_response = client.post(

        "/api/candidates",

        json={

            "name": "Test Candidate",

            "email": "session_test@example.com",

            "experience": 2,

        },

    )

    assert candidate_response.status_code == 201

    candidate_id = candidate_response.json()["id"]

    response = client.post(

        "/api/interview-sessions",

        json={

            "candidate_id": candidate_id,

            "skill": "Python",

            "difficulty": "beginner",

        },

    )

    assert response.status_code == 201

    assert response.json()["skill"] == "Python"

    assert response.json()["status"] == "in_progress"


def test_get_nonexistent_interview_session():

    response = client.get("/api/interview-sessions/9999")

    assert response.status_code == 404


def test_list_candidate_interview_sessions():

    candidate_response = client.post(

        "/api/candidates",

        json={

            "name": "Session Tester",

            "email": "session_list@example.com",

            "experience": 3,

        },

    )

    assert candidate_response.status_code == 201

    candidate_id = candidate_response.json()["id"]

    client.post(

        "/api/interview-sessions",

        json={

            "candidate_id": candidate_id,

            "skill": "FastAPI",

            "difficulty": "intermediate",

        },

    )

    response = client.get(

        f"/api/candidates/{candidate_id}/interview-sessions"

    )

    assert response.status_code == 200

    assert response.json()["total_sessions"] == 1

    assert response.json()["sessions"][0]["skill"] == "FastAPI"


def test_update_interview_session_status():

    candidate_response = client.post(

        "/api/candidates",

        json={

            "name": "Status Tester",

            "email": "session_status@example.com",

            "experience": 1,

        },

    )

    assert candidate_response.status_code == 201

    candidate_id = candidate_response.json()["id"]

    session_response = client.post(

        "/api/interview-sessions",

        json={

            "candidate_id": candidate_id,

            "skill": "Django",

            "difficulty": "beginner",

        },

    )

    assert session_response.status_code == 201

    session_id = session_response.json()["session_id"]

    response = client.patch(

        f"/api/interview-sessions/{session_id}/status",

        params={"new_status": "completed"},

    )

    assert response.status_code == 200

    assert response.json()["status"] == "completed"


def test_invalid_interview_session_status():

    candidate_response = client.post(

        "/api/candidates",

        json={

            "name": "Test Candidate",

            "email": "invalid-status@example.com",

            "experience": 2,

            "skills": ["Python"],

        },

    )

    assert candidate_response.status_code == 201

    candidate_id = candidate_response.json()["id"]

    session_response = client.post(

        "/api/interview-sessions",

        json={

            "candidate_id": candidate_id,

            "skill": "Python",

            "difficulty": "beginner",

        },

    )

    assert session_response.status_code == 201

    session_id = session_response.json()["session_id"]

    response = client.patch(

        f"/api/interview-sessions/{session_id}/status",

        params={"new_status": "invalid"},

    )

    assert response.status_code == 422


def test_register_user_success():

    response = client.post(

        "/api/auth/register",

        json={

            "email": "newuser@example.com",

            "password": "TestPassword123",

        },

    )

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == "newuser@example.com"

    assert data["is_active"] is True

    assert "hashed_password" not in data

    assert "password" not in data


def test_register_duplicate_email():

    payload = {

        "email": "duplicate@example.com",

        "password": "TestPassword123",

    }

    first_response = client.post(

        "/api/auth/register",

        json=payload,

    )

    second_response = client.post(

        "/api/auth/register",

        json=payload,

    )

    assert first_response.status_code == 201

    assert second_response.status_code == 409


def test_login_success():

    client.post(

        "/api/auth/register",

        json={

            "email": "loginuser@example.com",

            "password": "TestPassword123",

        },

    )

    response = client.post(

        "/api/auth/login",

        json={

            "email": "loginuser@example.com",

            "password": "TestPassword123",

        },

    )

    assert response.status_code == 200

    assert response.json()["access_token"]

    assert response.json()["token_type"] == "bearer"


def test_login_invalid_password():

    client.post(

        "/api/auth/register",

        json={

            "email": "wrongpass@example.com",

            "password": "TestPassword123",

        },

    )

    response = client.post(

        "/api/auth/login",

        json={

            "email": "wrongpass@example.com",

            "password": "WrongPassword123",

        },

    )

    assert response.status_code == 401

    assert response.json()["detail"] == "Invalid email or password."


def test_get_me_without_token():

    response = client.get("/api/auth/me")

    assert response.status_code == 401

    assert response.json()["detail"] == "Not authenticated."


def test_get_me_with_invalid_token():

    response = client.get(

        "/api/auth/me",

        headers={"Authorization": "Bearer invalid-token"},

    )

    assert response.status_code == 401

    assert response.json()["detail"] == "Invalid or expired token."


def test_get_me_with_valid_token():

    client.post(

        "/api/auth/register",

        json={

            "email": "authenticated@example.com",

            "password": "TestPassword123",

        },

    )

    login_response = client.post(

        "/api/auth/login",

        json={

            "email": "authenticated@example.com",

            "password": "TestPassword123",

        },

    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    response = client.get(

        "/api/auth/me",

        headers={"Authorization": f"Bearer {token}"},

    )

    assert response.status_code == 200

    assert response.json()["email"] == "authenticated@example.com"

    assert response.json()["is_active"] is True

    assert "hashed_password" not in response.json()


def test_get_me_with_expired_token():

    from datetime import timedelta

    from app.core.security import create_access_token

    token = create_access_token(

        {"sub": "1"},

        expires_delta=timedelta(seconds=-1),

    )

    response = client.get(

        "/api/auth/me",

        headers={"Authorization": f"Bearer {token}"},

    )

    assert response.status_code == 401

    assert response.json()["detail"] == "Invalid or expired token."


def test_password_is_stored_as_hash():

    from app.core.security import verify_password

    from app.models.user import User

    password = "TestPassword123"

    email = "hashcheck@example.com"

    response = client.post(

        "/api/auth/register",

        json={

            "email": email,

            "password": password,

        },

    )

    assert response.status_code == 201

    db = TestingSessionLocal()

    try:

        user = (

            db.query(User)

            .filter(User.email == email)

            .first()

        )

        assert user is not None

        assert user.hashed_password != password

        assert verify_password(password, user.hashed_password)

    finally:

        db.close()


def test_get_me_rejects_inactive_user():

    from app.models.user import User

    email = "inactive@example.com"

    # Register the user.

    register_response = client.post(

        "/api/auth/register",

        json={

            "email": email,

            "password": "TestPassword123",

        },

    )

    assert register_response.status_code == 201

    # Log in while the account is active.

    login_response = client.post(

        "/api/auth/login",

        json={

            "email": email,

            "password": "TestPassword123",

        },

    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    # Deactivate the user in the test database.

    db = TestingSessionLocal()

    try:

        user = (

            db.query(User)

            .filter(User.email == email)

            .first()

        )

        assert user is not None

        user.is_active = False

        db.commit()

    finally:

        db.close()

    # The previously issued token must no longer grant access.

    response = client.get(

        "/api/auth/me",

        headers={"Authorization": f"Bearer {token}"},

    )

    assert response.status_code == 403

    assert response.json()["detail"] == "This account is inactive."


def test_login_rejects_inactive_user():

    from app.models.user import User

    email = "inactive.login@example.com"

    register_response = client.post(

        "/api/auth/register",

        json={

            "email": email,

            "password": "TestPassword123",

        },

    )

    assert register_response.status_code == 201

    db = TestingSessionLocal()

    try:

        user = (

            db.query(User)

            .filter(User.email == email)

            .first()

        )

        assert user is not None

        user.is_active = False

        db.commit()

    finally:

        db.close()

    response = client.post(

        "/api/auth/login",

        json={

            "email": email,

            "password": "TestPassword123",

        },

    )

    assert response.status_code == 403

    assert response.json()["detail"] == "This account is inactive."


@pytest.fixture
def auth_headers():

    email = "candidate.owner@example.com"

    password = "TestPassword123"

    register_response = client.post(

        "/api/auth/register",

        json={

            "email": email,

            "password": password,

        },

    )

    assert register_response.status_code == 201

    login_response = client.post(

        "/api/auth/login",

        json={

            "email": email,

            "password": password,

        },

    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {

        "Authorization": f"Bearer {token}",

    }
