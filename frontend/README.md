# TalentSync AI — Milestone 8 frontend

A responsive React and Tailwind CSS dashboard for the existing TalentSync AI FastAPI backend. It does not replace Python matching logic, add authentication, or call OpenAI from the browser.

## 1. Requirements

- Node.js 22.12+ (Node 24 also works), npm, and the existing Python / uv project.
- FastAPI on `http://127.0.0.1:8000`.
- PostgreSQL migrations through Milestone 7, including pgvector and the vector columns. Resume/job parsing and embedding endpoints must work in Swagger.
- Your OpenAI API key remains in the **backend** environment. Never put it in a Vite environment variable.

## 2. Run locally

Copy this entire `frontend/` directory into your existing `~/talentsync-ai/` project. If you already have a frontend directory, back it up and merge intentionally instead of overwriting it.

Terminal 1, backend:

```bash
cd ~/talentsync-ai
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Terminal 2, frontend:

```bash
cd ~/talentsync-ai/frontend
npm ci
cp .env.example .env
npm run dev
```

Open <http://127.0.0.1:5173>. The Vite proxy forwards relative `/api/v1` calls to FastAPI on port 8000. No additional CORS setup is required with the default development configuration.

If you choose to call FastAPI directly by setting `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`, add `CORSMiddleware` to the existing FastAPI app (once, after `app = FastAPI(...)`):

```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

Restart the backend and Vite after configuration changes. Do not use wildcard origins for a production service containing personal resume data.

## 3. Application walkthrough

1. Resumes: choose a nonempty PDF no larger than 5 MB, upload and parse it. Alternatively load a saved resume UUID. Click **Generate embedding** if you want resume-based semantic recommendations.
2. Jobs: add a job, or select an existing job. Extract its requirements, then generate its embedding for search. Index several jobs to make semantic search useful.
3. Resume matching: with both records parsed, run a match. AI recommendations are opt-in. Review the score, coverage, required/preferred skills and experience. The LLM is not used in the browser to calculate the score.
4. Semantic search: enter a query, or find jobs for the selected resume (requires its stored embedding). Select Compare on a result to analyze that job in the matching workspace.
5. Match history: view previously saved backend analyses.

The frontend reads the first 100 jobs and match history records. It has no resume-list endpoint because the earlier backend only exposed retrieval by UUID. All current record state lives in memory; after a page reload, load a saved resume UUID and reselect a job. Embedding status badges only confirm generation in the current session, not whether an existing record already had an embedding.

## 4. API contract

| Method | Path (prefix /api/v1) |
| --- | --- |
| GET | /health |
| POST | /resumes/upload |
| GET | /resumes/{resume_id} |
| POST | /resumes/{resume_id}/parse |
| GET / POST | /jobs/ |
| GET | /jobs/{job_id} |
| POST | /jobs/{job_id}/parse |
| POST | /search/resumes/{resume_id}/embedding |
| POST | /search/jobs/{job_id}/embedding |
| POST | /search/jobs |
| GET | /search/resumes/{resume_id}/jobs |
| GET / POST | /matches/ |
| GET | /matches/{match_id} |

See `src/api.js` for request payloads and response handling. If your local implementation differs from these paths or the previous schemas, adjust only the API client and relevant view. A 409 response generally means parsing or embedding is required first.

## 5. Folder structure

```text
frontend/
├── .env.example
├── .gitignore
├── index.html
├── package.json
├── package-lock.json
├── vite.config.js
├── qa/
│   ├── mock_api.py
│   └── smoke.mjs
└── src/
    ├── App.jsx
    ├── api.js
    ├── index.css
    ├── main.jsx
    ├── components/UI.jsx
    └── pages/
        ├── Overview.jsx
        ├── Resumes.jsx
        ├── Jobs.jsx
        ├── Matches.jsx
        ├── Search.jsx
        └── History.jsx
```

## 6. Tests

```bash
npm run build
```

Optional browser smoke test, using a synthetic API and no real OpenAI calls:

```bash
npx playwright install chromium
npm run test:smoke
```

The test launches a Python mock on port 8100 and a separate Vite server on port 5174. Those ports must be free. Set `CHROMIUM_EXECUTABLE` only if you already have a compatible Chromium executable. The mock validates frontend wiring, not the real backend's database or AI behavior.

Verify the complete workflow against your local APIs with fictional resume data before using a real resume.

## 7. Deployment and privacy

The Vite development proxy is not a production reverse proxy. The production host must route `/api/v1` to FastAPI, or configure a public API origin at build time and allow only the appropriate frontend origins in CORS.

Authentication, authorization, rate limits, production HTTPS, data deletion and consent controls are still required before a public launch. Use synthetic resumes for demos. Do not commit `.env`, real resumes, `node_modules` or `dist`. The browser provides file validation for usability; server validation remains essential.

Compatibility scores and cosine similarity are separate career-development aids, not a hiring probability. AI recommendations should be reviewed for factual accuracy.
