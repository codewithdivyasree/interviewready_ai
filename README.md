# InterviewReady AI

An adaptive interview-preparation website for Python, DSA, system design, design patterns, SDLC, AWS/Azure monitoring, PySpark, SQL, machine learning, deep learning, and generative AI.

**Live demo:** https://interviewready-ai-lrs5.onrender.com

## Features in the deployed version
- Registration and sign-in with hashed passwords and HttpOnly session cookies.
- Dashboard and persistent-in-database syllabus progress, practice history, and self-managed assignments.
- Coding problem bank and answer downloads. **Python submissions are NOT executed or scored against unit tests.**
- AI tutor and code review using a user-supplied Groq API key entered through AI Settings.
- Five-question mock interview workflow with optional browser speech recognition/synthesis, where supported.
- Full-screen requests, tab/focus-change event reporting, timed assessment sessions, and termination after three reported violations.
- Assessment history and topic completion analytics.
- FastAPI, SQLAlchemy, Docker, Render.

## Using Groq
Create an account on the live website. Open **AI Settings**, enter your key from https://console.groq.com/keys and use model `openai/gpt-oss-20b` if accessible on your Groq account. Press **Test and activate**. Keys are kept only in application memory and are cleared on logout or restart. Never commit secrets or paste them in issues.

## Development
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```
Open http://localhost:8000. Default storage is SQLite (`learning.db`). For production, provide `DATABASE_URL` with a PostgreSQL connection string and set `COOKIE_SECURE=1` under HTTPS.

## Deployment
The repository includes `Dockerfile` and a `render.yaml` blueprint. The currently created Render web service initially uses SQLite unless `DATABASE_URL` is explicitly configured in the Render dashboard. **Render free web services use ephemeral filesystems**, so learning data on SQLite may disappear after redeploy/restart. A separate Render PostgreSQL database (`interviewready-db`) was created, but it is not automatically linked to a manually created web service. To connect it, set `DATABASE_URL` in Render service environment to that database's **internal** connection string, then redeploy. Do not place connection strings in GitHub.

Render's free PostgreSQL databases have a 30-day expiration. This demo's database is scheduled to expire **January 10, 2027**. Choose durable storage before relying on long-term learning history.

## Important limitations
- This is a portfolio demonstration, **not a security-audited or fully production-ready website**. There is no robust public abuse protection, full CSRF defenses, rate limiting, or secure code execution.
- Client-side proctoring cannot stop OS-level application switching or prevent cheating. Browser-reported violations can be bypassed.
- AI evaluations reflect generated text rather than independently tested correctness or calibrated interview scoring. Groq access, microphone support, and all browser workflows have **not been verified end-to-end**.
- The deployed frontend is vanilla JavaScript, not Angular. The website contains a curated practice bank, not every individual question discussed previously.
- API keys are held temporarily in server memory, not encrypted persistent storage. They must be re-entered after server restart.
- Public users should not enter sensitive personal data until the app undergoes a security review.

## Repository layout
```
app.py               FastAPI backend, authentication, progress, AI and assessments
static/index.html    Responsive frontend
requirements.txt     Python dependencies
Dockerfile           Container runtime
render.yaml          Render infrastructure template
.env.example         Safe example configuration
```

This source is provided as a portfolio project. No external credentials are included.
