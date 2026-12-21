# AI Interview Coach

An AI-powered interview preparation platform built using **Python, FastAPI, PostgreSQL, Google Gemini, and ChromaDB**.

AI Interview Coach helps candidates prepare for technical interviews through AI-generated questions, answer evaluation, resume analysis, and resume-based question generation using Retrieval-Augmented Generation (RAG).

## Key Features

- User authentication using JWT.
- Candidate and recruiter role-based access.
- Candidate management with search, filtering, sorting, and pagination.
- Interview session creation and management.
- AI-generated technical interview questions using Google Gemini.
- AI-powered candidate answer evaluation.
- Resume upload and text extraction (PDF and DOCX).
- AI-based resume analysis.
- Resume embeddings and semantic search using ChromaDB.
- RAG-based interview question generation using resume context.


## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python 3.13 |
| Backend Framework | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| AI Model | Google Gemini |
| Vector Database | ChromaDB |
| Embedding Model | gemini-embedding-001 |
| Authentication | JWT |
| Resume Processing | PyPDF, python-docx |
| Testing | Pytest |
| API Documentation | Swagger UI |
| Version Control | Git and GitHub |


## Project Architecture

The application follows a layered architecture:

```text
AI Interview Coach
│
├── app/
│   ├── routers/
│   │   └── API endpoints
│   │
│   ├── services/
│   │   ├── AI services (Gemini)
│   │   ├── Resume processing
│   │   ├── Embedding generation
│   │   ├── Vector storage (ChromaDB)
│   │   └── RAG pipeline
│   │
│   ├── models/
│   │   └── Database models
│   │
│   ├── schemas/
│   │   └── Request and response validation
│   │
│   └── database/
│       └── Database connection
│
├── tests/
├── chroma_db/
├── requirements.txt
└── README.md
```

**Architecture flow:**

1. FastAPI handles incoming API requests.
2. Authentication and role-based authorization validate users.
3. Service modules handle business logic.
4. PostgreSQL stores application data.
5. Gemini generates interview questions and evaluates answers.
6. ChromaDB stores resume embeddings and retrieves relevant resume content.
7. RAG combines retrieved resume context with the interview prompt.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Gayatri1001/AI-Interview-Coach.git
cd AI-Interview-Coach
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

**Windows:**

```bash
venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file in the project root and configure:

```env
DATABASE_URL=your_postgresql_database_url
GEMINI_API_KEY=your_gemini_api_key
SECRET_KEY=your_secret_key
```

Use your own credentials. Never commit your `.env` file to GitHub.

### 6. Run the application

```bash
uvicorn app.main:app --reload
```

### 7. Open API documentation

Visit:

```text
http://127.0.0.1:8000/docs
```


## API Endpoints

The application exposes RESTful APIs for authentication, candidate management, resume processing, and interview preparation.

| Module | Endpoint | Method | Purpose |
|---|---|---|---|
| Authentication | `/register` | POST | Register a user |
| Authentication | `/login` | POST | Authenticate user |
| Candidates | `/candidates` | GET | Retrieve candidates |
| Candidates | `/candidates` | POST | Create candidate |
| Resume | `/resumes/upload` | POST | Upload resume |
| Resume | `/resumes/{resume_id}/analysis` | GET | Analyze resume |
| Interviews | `/interview-sessions` | POST | Create interview session |
| Interviews | `/interview-sessions/{session_id}/questions` | POST | Generate interview question |
| Interviews | `/interview-sessions/{session_id}` | GET | Retrieve interview session |

For the complete API documentation, run the application and visit `/docs`.


## Retrieval-Augmented Generation (RAG)

The project uses RAG to generate interview questions based on the candidate's uploaded resume.

### Workflow

1. Candidate uploads a PDF or DOCX resume.
2. Resume text is extracted.
3. Extracted text is divided into smaller chunks.
4. Gemini embedding model converts chunks into numerical vectors.
5. ChromaDB stores the vectors with resume metadata.
6. When an interview question is requested, the interview topic is converted into an embedding.
7. ChromaDB retrieves relevant resume content using similarity search.
8. Retrieved context is passed to Gemini to generate a personalized interview question.

### RAG Components

- **Chunking:** Splits resume text into manageable sections.
- **Embeddings:** Converts text into numerical representations.
- **Vector Database:** ChromaDB stores and retrieves embeddings.
- **LLM:** Google Gemini generates context-aware interview questions.

This approach helps generate questions relevant to the candidate's actual skills and experience.


## Testing

The project uses Pytest for automated testing.

### Run all tests

```bash
python -m pytest -v
```

### Run tests with a concise summary

```bash
python -m pytest -q
```

The test suite covers API endpoints, authentication, authorization, candidate operations, resume processing, and interview workflows.


## Future Enhancements

- Build a React-based frontend.
- Add interview performance dashboards.
- Support additional AI model providers.
- Improve resume retrieval with advanced chunking and ranking.
- Add recruiter dashboards and candidate comparison features.
- Deploy the application to a cloud platform.

## Project Status

The core backend implementation is complete, including authentication, candidate management, resume analysis, AI-powered interviews, and RAG-based resume question generation.

Final testing, documentation, and deployment preparation are ongoing.

## Author

**Gayatri Ladkat**

GitHub: [Gayatri1001](https://github.com/Gayatri1001)