# Deep Research Lab

A portfolio-grade research agent app built with FastAPI, DSPy, Tavily, OpenAI, React, and Vite.

The app turns a research brief into a cited report through a visible workflow: clarify the request, plan subtopics, gather sources, process evidence, synthesize a report, and annotate claims with citations.

## Why This Project Exists

Most agent demos hide the interesting work behind a single chat response. Deep Research Lab exposes the workflow as an auditable research trace, so a reviewer can see the planning steps, source ledger, and final cited output.

This implementation is inspired by the public `cmpnd-ai/dspy-tutorial-deep-research` tutorial, but it is built as an original full-stack portfolio app rather than a notebook clone.

## Features

- Clarifying question flow before research starts.
- Budget presets for light, medium, and deep research.
- Server-sent progress events for each workflow stage.
- Source de-duplication and PDF skip handling.
- Final markdown-style report with inline citations.
- Source ledger with summaries and processing status.
- JSON artifact saved for each completed run.
- Responsive custom UI with a research cartography visual direction.

## Project Structure

```text
deep-research-lab/
  backend/
    app/
      config.py
      job_store.py
      main.py
      models.py
      research_workflow.py
    requirements.txt
    .env.example
  frontend/
    src/
      App.tsx
      api.ts
      styles.css
      types.ts
    package.json
    .env.example
```

## Requirements

- Python 3.12 recommended.
- Node.js 20+.
- OpenAI API key.
- Tavily API key.

## Backend Setup

Run these commands from `deep-research-lab/backend`.

If `python` opens the Microsoft Store or is not found after installation, restart your terminal. On this machine, the direct Python path is:

```powershell
& "C:\Users\Bruger\AppData\Local\Programs\Python\Python312\python.exe" --version
```

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Create your environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and add:

```env
OPENAI_API_KEY=your-openai-key
TAVILY_API_KEY=your-tavily-key
OPENAI_MODEL=openai/gpt-4o-mini
FRONTEND_ORIGIN=http://localhost:5173
ARTIFACT_DIR=artifacts
```

Start the API:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`.

## Frontend Setup

Run these commands from `deep-research-lab/frontend`.

Install dependencies:

```powershell
npm install
```

Start the dev server:

```powershell
npm run dev
```

The app will be available at `http://localhost:5173`.

## API Overview

- `GET /api/health`: health check.
- `POST /api/research/clarify`: generate clarifying questions.
- `POST /api/research/run`: start a background research job.
- `GET /api/research/{job_id}`: fetch current job state and result.
- `GET /api/research/{job_id}/events`: stream progress events.
- `GET /api/research/{job_id}/artifact`: download the saved JSON artifact.

## Portfolio Notes

Good demo prompts:

- Compare how three cities are adapting their waterfronts for climate resilience, with citations.
- Research the current state of open-source small language models for local developer tools.
- Explain how vertical farming companies have changed strategy since 2020, citing sources.

Use `light` for quick demos and `medium` for portfolio recordings. `deep` can take longer and cost more because it asks the model to inspect more sources.
