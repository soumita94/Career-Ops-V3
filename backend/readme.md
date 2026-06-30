# Career-Ops Backend

Backend API for the Career-Ops platform built with **FastAPI**, **PostgreSQL**, and **Browser Use** to support job aggregation, profile management, resume handling, and automated job applications.

---

## Features

### Job Aggregation

- Scrape jobs directly from company career pages
- Detect and extract jobs from modern ATS platforms
- Store jobs in PostgreSQL
- Search jobs with filters
- Prevent duplicate job entries

### User Profile Management

- Create profile
- Update profile
- View profile
- Delete profile

### Resume Management

- Upload resume
- Store resume locally
- Generate accessible resume URL
- Link resume to user profile

### Auto Apply

- Start automated job application
- Browser Use powered automation
- Track application status
- Store application history
- Handle failures gracefully (CAPTCHA, validation, unsupported pages)

### API Documentation

Interactive Swagger UI available out of the box.

```
http://127.0.0.1:8000/docs
```

---

# Tech Stack

- FastAPI
- SQLAlchemy
- PostgreSQL
- Browser Use
- Playwright
- Pydantic
- Uvicorn

---

# Project Structure

```
career_ops_backend/
│
├── api/
│   ├── routes/
│   └── schemas/
│
├── database/
│   ├── models.py
│   ├── repository.py
│   └── session.py
│
├── scraper/
│   ├── agents/
│   ├── services/
│   └── prompts/
│
├── services/
│
├── storage/
│   └── resumes/
│
├── main.py
│
└── requirements.txt
```

---

# Installation

Clone the repository

```bash
git clone <repository-url>
cd career_ops_backend
```

Create a virtual environment

```bash
python -m venv .venv
```

Activate it

Windows

```bash
.venv\Scripts\activate
```

Linux / macOS

```bash
source .venv/bin/activate
```

Install dependencies

```bash
pip install -r requirements.txt
```

---

# Environment Variables

Create a `.env` file.

Example

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/career_ops

OPENAI_API_KEY=your_key

HOSTINGER_BASE_URL=http://127.0.0.1:8000

BROWSER_USE_API_KEY=optional
```

---

# Database

Make sure PostgreSQL is running.

Create the required database.

Example

```
career_ops
```

The application creates the required tables on startup.

---

# Run

```bash
uvicorn career_ops_backend.main:app --reload
```

Server

```
http://127.0.0.1:8000
```

Swagger

```
http://127.0.0.1:8000/docs
```

---

# API Endpoints

## Admin

### Sync Company Jobs

```
POST /api/admin/sync
```

Request

```json
{
  "company_url": "https://www.akima.com/"
}
```

---

## Jobs

Search jobs

```
GET /api/jobs/search
```

Optional query parameters

```
keyword

company_name

location

location_type

ats

page

limit
```

---

## Profile

Create

```
POST /api/profile
```

Get

```
GET /api/profile/{profile_id}
```

Update

```
PUT /api/profile/{profile_id}
```

Delete

```
DELETE /api/profile/{profile_id}
```

---

## Resume

Upload resume

```
POST /api/resume/upload
```

Multipart Form

```
profile_id

file
```

---

## Auto Apply

Start application

```
POST /api/apply/start
```

```json
{
  "profile_id": 1,
  "job_id": 5
}
```

---

Application status

```
GET /api/apply/status/{application_id}
```

---

Application history

```
GET /api/apply/history/{profile_id}
```

---

# Typical Workflow

```
Sync Jobs
      │
      ▼
Search Jobs
      │
      ▼
Create Profile
      │
      ▼
Upload Resume
      │
      ▼
Choose Job
      │
      ▼
Start Auto Apply
      │
      ▼
Check Status
      │
      ▼
View History
```

---

# Example

### 1. Sync jobs

```
POST /api/admin/sync
```

↓

583 jobs stored

---

### 2. Search jobs

```
GET /api/jobs/search
```

↓

User selects a job

---

### 3. Create profile

```
POST /api/profile
```

↓

Returns

```
profile_id = 1
```

---

### 4. Upload resume

```
POST /api/resume/upload
```

↓

Resume linked to profile

---

### 5. Start auto apply

```
POST /api/apply/start
```

↓

Returns

```
application_id
```

---

### 6. Monitor status

```
GET /api/apply/status/{application_id}
```

---

### 7. View history

```
GET /api/apply/history/{profile_id}
```

---

# Current Limitations

- Some ATS platforms use CAPTCHA which cannot be bypassed automatically.
- Certain websites require manual verification.
- Success depends on career site accessibility and automation compatibility.

---

# Future Improvements

- Authentication (JWT)
- Redis task queue
- Background workers
- Docker support
- Cloud deployment
- Resume parsing
- AI profile optimization
- Multi-user support
- Advanced job recommendation engine

---

# Development

Run locally

```bash
uvicorn career_ops_backend.main:app --reload
```

Open API documentation

```
http://127.0.0.1:8000/docs
```

---

# License

MIT License