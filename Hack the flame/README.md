# WebWatch AI

Needs: Python 3.10+, Docker Desktop (or a local PostgreSQL), a You.com API key
with both Search and Contents access.

1. Start the database (in this folder):   docker compose up -d
2. Set up Python:
       cd backend
       python -m venv .venv
       Windows:    .venv\Scripts\activate
       Mac/Linux:  source .venv/bin/activate
       pip install -r requirements.txt
3. Copy .env.example to .env and paste your key.
4. Run:   uvicorn main:app --reload
5. Open http://localhost:8000   (API tester: /docs)

## Demo
1. Add a "Page URL" watch with the value:  demo
2. Check now -> baseline, 0 alerts
3. Add a new line to backend/demo_page.txt and save
4. Check now -> 1 alert
5. Check now again -> 0 alerts (no duplicates)
Then add a Topic watch to show the Search API.
