# CareCircle Lite

A shared, mobile-first care coordination web app for families caring for an aging parent — replacing scattered WhatsApp messages and phone calls with a single **Today** dashboard, one-tap completion attribution, and a streaming **"Ask about today"** assistant.

---

## Quick Start (One Command)

Ensure Docker Desktop is running, then from the repository root run:

```bash
docker compose up --build
```

Once started:
- **Web App (Today Dashboard)**: http://localhost:3000
- **FastAPI Interactive Docs (Swagger)**: http://localhost:8000/docs
- **PostgreSQL**: `localhost:5432` (db: `carecircle`, user: `careuser`, password: `carepassword`)

On first startup, the backend automatically creates all database tables and seeds sample data for **Eleanor Sharma (Mum)**, family members (**Ravi**, **Priya**, **Sarah**), and realistic care tasks for today (`overdue`, `due`, and `done`).

### Optional: Enable Live LLM Streaming

The **"Ask about today"** assistant works out-of-the-box with zero API keys via a context-aware streaming synthesizer. To use a live LLM instead, copy `.env.example` to `.env` and set one of:

```env
GEMINI_API_KEY=your_key_here
# or GROQ_API_KEY=your_key_here
# or OPENAI_API_KEY=your_key_here
```

---

## Running Locally (Without Docker)

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> Note: By default `backend/app/core/config.py` expects PostgreSQL (`postgresql+asyncpg://careuser:carepassword@localhost:5432/carecircle`). You can override `DATABASE_URL` in `.env` (for example, `sqlite+aiosqlite:///./carecircle.db` for quick local testing).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite serves the UI at http://localhost:5173 and proxies `/api/*` requests to `http://localhost:8000`.

---

## Running Tests

The backend includes a `pytest` suite (`backend/tests/`) covering today's grouping logic, timezone bounds, overdue-to-done transitions, concurrent completion idempotency, CRUD lifecycle, and SSE assistant streaming + database logging:

```bash
cd backend
pytest -v
```

Tests run against an isolated in-memory async SQLite database (`sqlite+aiosqlite:///:memory:`), so no external PostgreSQL instance is needed to execute the suite.

---

## Design Choices & Assumptions

1. **Caregiver-First Mobile & Desktop UX (`frontend/src/`)**:
   - Tired caregivers on phones need clarity over density: large typography, high-contrast status cards (Rose for **Overdue**, Sky/White for **Due Today**, Emerald for **Done**), oversized touch targets (`min-h-[52px]`), and one-tap **"Mark Done"** directly on each card with zero hidden menus.
   - On desktop (`lg`+), **"Ask about today"** sits in a sticky right-hand column alongside both the **Care Profiles Home** screen (querying across all profiles or mentioning a person directly like *"Did Grandpa take his medicine?"*) and each person's **Today** profile page; on mobile, it stays at the top for quick reach.
   - **Caregiver Login / Onboarding with Initials Avatar** (*Nice-to-have*): Family members sign in or onboard with their name and **relation** (e.g., *Daughter*, *Son*, *Visiting Nurse*) via `POST /api/members/login`, or one-tap sign in from existing members. Each caregiver gets a color-coded circular initials avatar shown in the header and completion badges.

2. **Timezone-Aware "Today" Grouping (`backend/app/services/task_service.py`)**:
   - The frontend sends the browser's `utc_offset_minutes` (`-new Date().getTimezoneOffset()`) to `GET /api/tasks/today` and `POST /api/assistant/ask` so "today" boundaries match the caregiver's local day rather than server UTC midnight.
   - Any uncompleted task whose `due_time < now` is classified as **Overdue** (including tasks carried over from earlier so missed medicines never disappear silently).

3. **Concurrent / Double-Completion Handling (*Nice-to-have*)**:
   - `POST /api/tasks/{id}/complete` uses row locking (`SELECT ... FOR UPDATE`) and checks current status. If two family members tap **"Mark Done"** at nearly the same time, the second request succeeds idempotently (`already_completed: true`) while preserving the first caregiver's name and timestamp, returning a clear toast notification (`"Already marked done by Ravi."`).

4. **Dual-Mode Streaming Assistant & Audit Logging (`backend/app/services/assistant_service.py`)**:
   - `POST /api/assistant/ask` builds a structured plain-text snapshot of today's tasks and streams responses via **Server-Sent Events (SSE)** (`text/event-stream`) with `X-Accel-Buffering: no` in both FastAPI and Nginx so chunks flush immediately.
   - If no LLM key is configured (or if an external provider fails), a deterministic context-aware synthesizer streams word-by-word from the real database tasks—guaranteeing `docker compose up` always works reliably.
   - Every query logs `question`, `context_sent`, `answer`, `model_used`, and `latency_ms` into `ai_assistant_logs`, inspectable via `GET /api/assistant/logs` or the **AI Logs** drawer in the UI.

5. **Voice Input (*Nice-to-have*)**:
   - Added browser-native Web Speech API support (`frontend/src/hooks/useSpeechRecognition.ts`) in the **"Ask about today"** input for hands-free queries on supported browsers.

---

## API Overview

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health check |
| `GET` | `/api/recipients` | List care recipients |
| `GET` | `/api/recipients/overview` | List care recipients with adherence % and today counts |
| `POST` | `/api/recipients` | Create a new care recipient profile |
| `GET` | `/api/members` | List family members / caregivers |
| `POST` | `/api/members/login` | Sign in or onboard a family member with name and relation |
| `GET` | `/api/tasks/today` | Today's tasks grouped into `overdue`, `due`, `done` |
| `GET` | `/api/tasks` | List tasks (optional `status`, `category`, `recipient_id` filters) |
| `POST` | `/api/tasks` | Create a new care task |
| `PATCH` | `/api/tasks/{task_id}` | Update task fields |
| `POST` | `/api/tasks/{task_id}/complete` | Idempotent one-tap mark done (`completed_by_id`) |
| `POST` | `/api/tasks/{task_id}/uncomplete` | Revert a completed task back to pending |
| `DELETE` | `/api/tasks/{task_id}` | Delete a care task |
| `POST` | `/api/invites` | Generate a 7-day shareable family invite link (`/?invite=<token>`) |
| `GET` | `/api/invites/{token}` | Validate an invite token and retrieve inviter/profile info |
| `POST` | `/api/assistant/ask` | SSE streaming response grounded in profiles (home) or personal tasks + logs (profile) |
| `GET` | `/api/assistant/logs` | View logged AI queries, scopes, contexts, answers, and latencies |

---

## What We Would Do Next With More Time

- **Real-time Push / WebSockets Sync**: Broadcast task completions immediately across open caregiver devices so two phones stay in sync without polling or manual refresh.
- **Recurring Schedules & Medication Templates**: Support daily/weekly recurrence rules (e.g., *every day at 8:00 AM & 8:00 PM*) and auto-generate each day's checklist.
- **Database Migrations with Alembic**: Replace `create_all` startup initialization with versioned Alembic migrations for safe production schema evolution.
- **WhatsApp / Push Reminders**: Send gentle reminders when critical medicine tasks cross 15–30 minutes overdue.
- **Authentication & Multi-Family Tenancy**: Add magic-link or OTP auth scoped per family care circle.

---

## AI Tools Used

- **Antigravity (AI Coding Assistant)**: Used for architecture planning, scaffolding the FastAPI + SQLAlchemy backend, writing the SSE streaming service and React TypeScript components, generating the `pytest` suite, and troubleshooting SQLAlchemy identity-map caching uncovered during test execution. All generated code, tests, and configurations were reviewed and verified directly.
