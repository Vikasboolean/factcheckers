# Fact-Check Agent

A React + Python web app that accepts a PDF, extracts checkable claims, searches live web sources, and returns a verdict for each claim.

## Stack

- Frontend: React, Vite, TypeScript
- Backend: FastAPI, pdfplumber
- Live search: Tavily when `TAVILY_API_KEY` is set, DuckDuckGo fallback otherwise
- LLM reasoning: OpenAI when `OPENAI_API_KEY` is set, rule-based fallback otherwise

## Local Development

Install dependencies once:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
cd ..\frontend
npm install
```

Start both backend and frontend from the project root:

```bash
npm run dev
```

Backend runs on `http://localhost:8000`. Frontend runs on `http://localhost:5173`.

## Environment

Copy the examples and fill in keys:

```bash
copy backend\.env.example backend\.env
copy frontend\.env.example frontend\.env
```

Recommended backend variables:

- `OPENAI_API_KEY`: improves claim extraction and verdict accuracy
- `TAVILY_API_KEY`: improves live web search reliability
- `CORS_ORIGINS`: deployed frontend URL, for example `https://your-app.vercel.app`

## Deployment

### Backend on Render

1. Push this repository to GitHub.
2. Create a new Render Blueprint or Web Service using `backend/render.yaml`.
3. Set `OPENAI_API_KEY`, `TAVILY_API_KEY`, and `CORS_ORIGINS`.
4. Render will run:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

### Frontend on Vercel

1. Import the repo in Vercel.
2. Set the project root to `frontend`.
3. Add `VITE_API_URL` with your Render backend URL.
4. Deploy.

## API

`POST /api/fact-check`

Form field:

- `file`: PDF file

Returns:

- extracted claim count
- summary counts for `verified`, `inaccurate`, `false`
- each claim with evidence URLs and corrected facts when available
