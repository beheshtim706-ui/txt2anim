# Text→Cartoon Animation — Minimal Deployable App

This package is a minimal, deployable example of a "story → cartoon animation" web app.
It includes:
- FastAPI backend (`backend/main_story.py`)
- Dockerfile (installs ffmpeg)
- docker-compose.yml for local testing
- A very simple static frontend (`frontend_index.html`) that sends story text to `/api/generate_story`

## Quick local test (Docker Compose)
1. Install Docker and Docker Compose.
2. Copy this project to your machine or use the included container build:
   ```bash
   docker-compose build
   OPENAI_API_KEY=your_openai_key RUNWAY_API_KEY=your_runway_key docker-compose up
   ```
   If you don't have API keys, the server will run and produce mock empty clips so the pipeline can be exercised locally.
3. Open http://localhost:8000/frontend_index.html in your browser.

## Deploy to Render (Docker)
1. Create a new Web Service on Render and choose "Docker" as the environment.
2. Push this repository to GitHub (Render pulls from GitHub).
3. In Render, set `OPENAI_API_KEY` and `RUNWAY_API_KEY` in the Environment -> Variables section.
4. Set the Health Check Path to `/` and the Start Command is handled by the Dockerfile (uvicorn).
5. Deploy. After build, your service will be available at a render.app URL; access `/frontend_index.html` for the demo page.

## Notes & Next steps
- The example uses OpenAI to split the story into scenes. You can replace that with a local LLM or a different provider.
- The Runway API endpoint and fields may differ by provider; replace `RUNWAY_API` and `generate_scene_with_runway` accordingly.
- Production recommendations: use S3 for outputs, a job queue (Redis + Celery), rate-limits, authentication, and cost tracking.

## License
Use freely for experimentation. Do not commit API keys to version control.
