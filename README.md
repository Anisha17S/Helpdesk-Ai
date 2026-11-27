# AI Helpdesk

A full-stack support ticket system where AI handles the busywork: auto-categorizing
new tickets, drafting agent replies, and summarizing long conversation threads.

Built with **React (Vite)**, **FastAPI**, **SQLite/PostgreSQL (SQLAlchemy)**, and the
**Anthropic Claude API**.

## Features

- Role-based auth (customer / agent / admin) with JWT
- Customers create tickets and reply in a thread
- Agents see all tickets, can filter by status/priority, assign, and resolve
- **AI auto-categorization** — every new ticket is automatically tagged with a
  category and priority by Claude
- **AI chatbot first response** — when a ticket is created, an AI bot immediately
  tries to resolve it. Every customer reply gets another bot turn, until the bot
  either marks the issue resolved, escalates to a human, or hits a 3-attempt
  safety limit and escalates automatically. Customers can also click
  "Talk to a human instead" to skip the bot at any time.
- **AI thread summarization** — agents can get a 2-4 sentence catch-up on a long thread
- **AI draft reply** — agents can generate a suggested response, edit it, then send

## Project structure

```
helpdesk-ai/
  backend/          FastAPI app
    main.py         routes
    models.py       SQLAlchemy models
    schemas.py      Pydantic schemas
    auth.py         JWT auth + password hashing
    ai.py           Claude API calls (categorize / draft / summarize)
    database.py     DB engine/session
    seed.py         demo data
    requirements.txt
    .env.example
  frontend/         React (Vite) app
    src/
      pages/        Login, Signup, Dashboard, CreateTicket, TicketDetail
      components/   Navbar
      context/      AuthContext
      api.js        fetch wrapper for the backend API
```

## Running it locally

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# edit .env and add your ANTHROPIC_API_KEY (https://console.anthropic.com/)

python seed.py                # creates demo users + tickets
uvicorn main:app --reload     # runs on http://localhost:8000
```

Demo logins (password `password123` for all):
- `customer@demo.com` — customer
- `agent@demo.com` — agent
- `admin@demo.com` — admin

API docs auto-generated at `http://localhost:8000/docs`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev      # runs on http://localhost:5173, proxies /api to the backend
```

Open `http://localhost:5173` and log in with one of the demo accounts above.

## How the AI features work

- **Categorization** (`ai.categorize_ticket`): on ticket creation, the title +
  description are sent to Claude, which returns a JSON object with `category`,
  `priority`, and a short `reasoning` string. Agents can re-run this manually too.
- **Bot-first response** (`ai.bot_reply`): also on ticket creation, Claude
  responds directly to the customer as a tier-1 support bot. It returns
  structured JSON — `message`, `resolved`, `escalate` — so the backend knows
  whether to keep the bot in the loop, close the ticket, or flag it for a
  human. Every subsequent customer reply (while `escalated` is still false)
  triggers another bot turn the same way. A hard safety net in the backend
  forces `escalate = true` after 3 attempts regardless of what the model
  says, so a customer can never get stuck looping with the bot forever.
  The customer can also escalate manually at any time via the
  `POST /tickets/:id/escalate` endpoint ("Talk to a human instead").
- **Draft reply** (`ai.draft_reply`): once a ticket is escalated, sends the
  ticket + full thread history to Claude and asks it to draft the *agent's*
  next reply. The agent reviews/edits before sending — nothing is auto-sent.
- **Summarization** (`ai.summarize_thread`): condenses a ticket + thread into
  2-4 sentences so an agent picking up a long-running ticket can get up to speed fast.

All AI calls are isolated in `backend/ai.py` so you can swap models/providers
in one place, and ticket creation still succeeds even if an AI call fails
(it falls back to default category/priority, and simply skips the bot's
first reply for that round rather than blocking ticket creation).

## Deploying

- **Frontend**: `npm run build` in `frontend/`, deploy the `dist/` folder to
  Vercel/Netlify. Set the API base URL (or keep the Vite proxy pattern with
  a reverse proxy in production).
- **Backend**: deploy to Render/Railway/Fly.io. Set `ANTHROPIC_API_KEY`,
  `SECRET_KEY`, and `DATABASE_URL` (e.g. a managed Postgres) as environment
  variables.

## Resume bullet you can use

> Built a full-stack AI-enhanced helpdesk (React, FastAPI, PostgreSQL) with
> role-based access control; integrated the Claude API so an AI chatbot
> handles tier-1 support automatically — categorizing tickets, resolving
> common issues, and escalating to human agents when needed — with AI-assisted
> reply drafting and thread summarization for the agents who take over.

## Possible extensions

- Real-time updates via WebSockets
- Email notifications on new replies / escalations
- File attachments on tickets
- RAG over a knowledge base so the bot can answer product-specific questions accurately
- Analytics dashboard (bot resolution rate, avg time-to-escalation, tickets by category, agent load)


## Architecture

```mermaid
flowchart TD
    A["Frontend (React + Vite)<br/>Pages, AuthContext, api.js"] -->|HTTP + JWT header| B
    subgraph B["Backend (FastAPI)"]
        C["Auth<br/>JWT, bcrypt, roles"]
        D["Ticket routes<br/>Tickets and messages"]
        E["Bot logic<br/>Escalation and 3-try cap"]
        F["AI module (ai.py)<br/>Categorize, reply, draft, summarize"]
        E --> F
    end
    D -->|SQLAlchemy| G[("Database (SQLite)<br/>users, tickets, ticket_messages")]
    F -->|HTTPS API call| H["Claude API<br/>or mock mode"]
```