# Customer Support Agent

A real-time VS Code Customer Support platform powered by **Google Gemini (`google-genai`)**, **Django + DRF + Channels + Daphne**, **PostgreSQL 18**, and **React + TypeScript + Tailwind CSS v4**.

Customers chat instantly with an AI support assistant backed by a curated VS Code knowledge base, and can seamlessly hand off conversations to live human support agents via WebSockets.

## Tech Stack

- **Backend**: Django 4.2, Django REST Framework 3.16, Django Channels 4.1 (In-Memory Channel Layer), Daphne 4.1 (ASGI)
- **AI**: Official Google Gemini API (`google-genai==3.12.0`, default model `gemini-3.1-flash-lite`) with Pydantic structured outputs and local KB fallback
- **Auth**: JWT (`djangorestframework-simplejwt`) with rotating & blacklisted refresh tokens
- **Database**: PostgreSQL 18
- **Frontend**: React 19, TypeScript, Tailwind CSS v4 (`@tailwindcss/vite`), React Router v7, Vite

## Project Structure

```text
Customer-Support-Agent/
├── backend/
│   ├── config/            # Django settings, ASGI (Daphne + Channels), URLs
│   ├── accounts/          # Custom email-based User model, roles, JWT auth APIs
│   ├── ai_agent/          # Gemini API service & VS Code knowledge base fallback
│   ├── chat/              # ChatSession & Message models, REST APIs, WS consumers
│   ├── Procfile           # Production ASGI start command
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/    # Reusable UI, layout shell, and chat components
│   │   ├── contexts/      # AuthContext (JWT) & WebSocketContext (live chat)
│   │   ├── hooks/         # useChat, useUserSessions, useAdminSessions
│   │   ├── pages/         # Login, Register, UserDashboard, UserChat, AdminDashboard, AdminChat
│   │   ├── services/      # REST API client with automatic JWT refresh
│   │   └── types/         # Shared TypeScript interfaces
│   ├── vercel.json        # SPA route rewrite config for deployment
│   └── .env.example
├── PLAN.md
└── README.md
```

## Local Setup

### 1. Backend (`backend/`)

```powershell
cd backend
uv venv --python 3.12 .venv
.venv\Scripts\activate
uv pip install -r requirements.txt

Copy-Item .env.example .env
# Set DJANGO_SECRET_KEY, DB_* (PostgreSQL 18), and GEMINI_API_KEY in backend/.env

python manage.py migrate
python manage.py createsuperuser   # optional
python manage.py runserver 127.0.0.1:8000   # runs Daphne ASGI (HTTP + WebSockets)
```

Run tests against PostgreSQL:

```powershell
python manage.py test
```

### 2. Frontend (`frontend/`)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## Environment Variables

### `backend/.env`

| Variable | Description |
|---|---|
| `DJANGO_SECRET_KEY` | Secret key (generate a strong random value in production) |
| `DJANGO_DEBUG` | `True` for local dev, `False` for production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames |
| `DATABASE_URL` | Optional PostgreSQL connection URL (overrides `DB_*`) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL 18 connection settings |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins |
| `CSRF_TRUSTED_ORIGINS` | Optional override (defaults to `CORS_ALLOWED_ORIGINS`) |
| `GEMINI_API_KEY` | Google Gemini API key from Google AI Studio |
| `GEMINI_MODEL` | Gemini model ID (default: `gemini-3.1-flash-lite`) |
| `GEMINI_TIMEOUT_MS` | Request timeout in milliseconds (default: `20000`) |
| `AI_HANDOFF_CONFIDENCE_THRESHOLD` | Confidence cutoff triggering human handoff (`0.4`) |

### `frontend/.env`

| Variable | Example |
|---|---|
| `VITE_API_URL` | `http://127.0.0.1:8000/api` (prod: `https://<backend>/api`) |
| `VITE_WS_URL` | `ws://127.0.0.1:8000/ws` (prod: `wss://<backend>/ws`) |

## Key Endpoints

- **Health**: `GET /health`, `GET /api/health/`
- **Auth**: `POST /api/auth/register/`, `POST /api/auth/login/`, `POST /api/auth/refresh/`, `GET|PATCH /api/auth/me/`, `GET /api/auth/agents/`
- **User Chat**: `GET|POST /api/chat/sessions/`, `GET /api/chat/sessions/{id}/`, `POST /api/chat/sessions/{id}/messages/`, `POST /api/chat/sessions/{id}/handoff/`
- **Admin Chat**: `GET /api/admin/chat/sessions/` (`?status=`, `?search=`, `?unassigned=true`), `GET /api/admin/chat/sessions/{id}/`, `POST /api/admin/chat/sessions/{id}/assign/`, `POST /api/admin/chat/sessions/{id}/messages/`, `POST /api/admin/chat/sessions/{id}/resolve/`, `GET /api/admin/chat/sessions/search/?q=...`
- **WebSockets**:
  - `ws://<host>/ws/chat/<session_id>/?token=<access_token>`
  - `ws://<host>/ws/admin/notifications/?token=<access_token>`

## Deployment Notes

- **Backend**: Deploy `backend/` as a single-worker Daphne ASGI service (`daphne -b 0.0.0.0 -p $PORT config.asgi:application` via `backend/Procfile`) with a managed PostgreSQL database. Run `python manage.py migrate` on release. Because Channels uses `InMemoryChannelLayer`, keep the backend at 1 worker instance.
- **Frontend**: Deploy `frontend/` as a static Vite site (`npm run build`, output `dist/`) with `VITE_API_URL` (`https://...`) and `VITE_WS_URL` (`wss://...`). `frontend/vercel.json` handles SPA route rewrites.
