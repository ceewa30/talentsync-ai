"""Synthetic local API for frontend smoke testing only; never uses OpenAI."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

RESUME = "11111111-1111-4111-8111-111111111111"
JOB = "22222222-2222-4222-8222-222222222222"
MATCH = "33333333-3333-4333-8333-333333333333"
DATE = "2026-01-01T12:00:00Z"

resume = {"id": RESUME, "filename": "sample.pdf", "extracted_text": "Synthetic resume",
          "parsed_data": {}, "created_at": DATE}
job = {"id": JOB, "title": "Python Developer", "company": "Example Labs", "location": "Remote",
       "description": "Python and FastAPI required; Docker preferred.", "parsed_data": {}, "created_at": DATE}
match = {"id": MATCH, "resume_id": RESUME, "job_id": JOB, "match_score": 79.43,
         "scoring_version": "1.0", "created_at": DATE, "match_details": {
             "required_skill_score": 85.71, "preferred_skill_score": 60.0, "experience_score": 80.0,
             "scoring_coverage": 100.0, "experience_status": "below_requirement",
             "matched_required_skills": ["Python", "FastAPI", "PostgreSQL", "SQLAlchemy", "REST API", "Git"], "missing_required_skills": ["Pytest"],
             "matched_preferred_skills": ["Docker", "LangChain", "OpenAI API"], "missing_preferred_skills": ["AWS", "Kubernetes"],
         }, "recommendations": {"summary": "Strong backend foundations.", "strengths": ["Python"],
              "skill_gaps": ["Pytest"], "resume_improvements": ["Describe API testing honestly."],
              "learning_recommendations": ["Practice pytest"], "interview_preparation": ["REST API design"]}}
state = {"resume": False, "job": False, "match": False, "resume_embedding": False, "job_embedding": False}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, value):
        body = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        path = urlsplit(self.path).path
        if path == "/api/v1/health":
            return self.send(200, {"status": "healthy"})
        if path == "/api/v1/jobs/":
            return self.send(200, [job] if state["job"] else [])
        if path == f"/api/v1/jobs/{JOB}" and state["job"]:
            return self.send(200, job)
        if path == f"/api/v1/resumes/{RESUME}" and state["resume"]:
            return self.send(200, resume)
        if path == "/api/v1/matches/":
            return self.send(200, [match] if state["match"] else [])
        if path == f"/api/v1/matches/{MATCH}" and state["match"]:
            return self.send(200, match)
        if path == f"/api/v1/search/resumes/{RESUME}/jobs":
            if not state["resume_embedding"]:
                return self.send(409, {"detail": "Generate the resume embedding first."})
            return self.send(200, results())
        return self.send(404, {"detail": "Record not found."})

    def do_POST(self):  # noqa: N802
        path = urlsplit(self.path).path
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw or b"{}") if "application/json" in self.headers.get("Content-Type", "") else {}
        if path == "/api/v1/resumes/upload":
            if b"%PDF-" not in raw or "boundary=" not in self.headers.get("Content-Type", ""):
                return self.send(400, {"detail": "Expected a multipart PDF."})
            state["resume"] = True
            return self.send(201, resume)
        if path == f"/api/v1/resumes/{RESUME}/parse":
            resume["parsed_data"] = {"full_name": "Sample Candidate", "technical_skills": ["Python", "FastAPI", "Docker", "PostgreSQL", "SQLAlchemy", "REST API", "Git", "LangChain", "OpenAI API"],
                                     "years_of_experience": 4, "work_experience": []}
            return self.send(200, resume)
        if path == "/api/v1/jobs/":
            job.update(body)
            state["job"] = True
            return self.send(201, job)
        if path == f"/api/v1/jobs/{JOB}/parse":
            job["parsed_data"] = {"required_skills": ["Python", "FastAPI", "Pytest", "PostgreSQL", "SQLAlchemy", "REST API", "Git"],
                                  "preferred_skills": ["Docker", "AWS", "Kubernetes", "LangChain", "OpenAI API"], "minimum_years_of_experience": 5}
            return self.send(200, job)
        if path == f"/api/v1/search/resumes/{RESUME}/embedding":
            state["resume_embedding"] = True
            return self.send(200, {"record_id": RESUME, "dimensions": 1536, "embedding_version": "text-embedding-3-small:1536:v1"})
        if path == f"/api/v1/search/jobs/{JOB}/embedding":
            state["job_embedding"] = True
            return self.send(200, {"record_id": JOB, "dimensions": 1536, "embedding_version": "text-embedding-3-small:1536:v1"})
        if path == "/api/v1/search/jobs":
            return self.send(200, results())
        if path == "/api/v1/matches/":
            if body.get("resume_id") != RESUME or body.get("job_id") != JOB:
                return self.send(422, {"detail": "Invalid match references."})
            state["match"] = True
            if not body.get("generate_recommendations"):
                match["recommendations"] = None
            return self.send(201, match)
        return self.send(404, {"detail": "Unknown route."})


def results():
    if not state["job_embedding"]:
        return []
    return [{"job_id": JOB, "title": job["title"], "company": job["company"],
             "location": job["location"], "cosine_similarity": 0.847}]


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8100), Handler).serve_forever()
