# Customer Support Agent

A real-time VS Code Customer Support platform powered by **Google Gemini (`google-genai`) with live streaming**, **Django + DRF + Channels + Daphne**, **PostgreSQL 18**, and **React + TypeScript + Tailwind CSS v4**.

Customers send messages that appear instantly in the chat, receive **token-by-token streamed AI responses** grounded in a curated VS Code knowledge base, and can seamlessly hand off conversations to live human support agents over WebSockets.

## Live Deployment (Render)

- **Frontend (Static Site)**: https://customer-support-agent-k6nx.onrender.com
- **Backend (Daphne ASGI Web Service)**: https://customer-support-agent-backend-1ry1.onrender.com
- **Health Check**: https://customer-support-agent-backend-1ry1.onrender.com/health
- **Database**: Render Managed PostgreSQL 18 (`oregon`)

*(Note: Free Render web services sleep after ~15 minutes of inactivity; the first request after idle takes ~30–50s to wake up.)*

## Key Features

- **JWT Authentication & Roles**: Email/password registration and login with rotating, blacklisted refresh tokens (`user` and `admin` roles).
- **Instant Messaging & Live Gemini Streaming**: User messages render optimistically and broadcast immediately before AI generation starts; Gemini streams replies live over WebSockets (`ai_stream_start` → `ai_stream_chunk` → `ai_stream_end`).
- **VS Code Knowledge Base + Human Handoff**: Curated 16-topic VS Code KB grounds Gemini and serves as a graceful fallback if the API is unreachable or unconfigured. Explicit human requests or low-confidence answers automatically trigger handoff to human agents.
- **Minimal Chat Sidebar**: Displays chat titles only in the conversation sidebar, updating in place without reloading or flickering.
- **Admin Dashboard & Live Alerts**: Filter by status, search across titles/users/messages, receive real-time handoff notifications via `/ws/admin/notifications/`, assign chats, reply live, and mark sessions resolved.

## Tech Stack

- **Backend**: Django 4.2, Django REST Framework 3.16, Django Channels 4.1 (`InMemoryChannelLayer`), Daphne 4.1 (ASGI)
- **AI**: Official Google Gemini API (`google-genai==3.12.0`, default `gemini-3.1-flash-lite`) with `generate_content_stream` and Pydantic structured output for REST
- **Auth**: `djangorestframework-simplejwt`
- **Database**: PostgreSQL 18
- **Frontend**: React 19, TypeScript, Tailwind CSS v4 (`@tailwindcss/vite`), React Router v7, Vite

## Project Structure

```text
Customer-Support-Agent/
├── backend/
│   ├── config/            # Django settings, ASGI (Daphne + Channels + OriginValidator), URLs
│   ├── accounts/          # Custom email-based User model, roles, JWT auth APIs
│   ├── ai_agent/          # Gemini API service (streaming + structured) & VS Code KB fallback
│   ├── chat/              # ChatSession & Message models, REST APIs, WS consumers
│   ├── Procfile           # Production ASGI start command for Render
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/    # Reusable UI, layout shell, and chat widgets
│   │   ├── contexts/      # AuthContext (JWT) & WebSocketContext (live chat + streaming)
│   │   ├── hooks/         # useChat, useUserSessions, useAdminSessions
│   │   ├── pages/         # Login, Register, UserDashboard, UserChat, AdminDashboard, AdminChat
│   │   ├── services/      # REST API client with automatic JWT refresh
│   │   └── types/         # Shared TypeScript interfaces
│   ├── vercel.json        # SPA rewrite fallback config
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

Open `http://127.0.0.1:5173`.

## Environment Variables

### `backend/.env`

| Variable | Description |
|---|---|
| `DJANGO_SECRET_KEY` | Strong random secret key |
| `DJANGO_DEBUG` | `True` for local dev, `False` for production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames (`RENDER_EXTERNAL_HOSTNAME` auto-appended on Render) |
| `DATABASE_URL` | PostgreSQL connection URL (handles URL-encoded creds and `?sslmode=...`) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Local PostgreSQL 18 fallback when `DATABASE_URL` is unset |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins (also validates WebSocket origins via `OriginValidator`) |
| `CSRF_TRUSTED_ORIGINS` | Optional override (defaults to `CORS_ALLOWED_ORIGINS`) |
| `GEMINI_API_KEY` | Google Gemini API key from Google AI Studio |
| `GEMINI_MODEL` | Gemini model ID (default: `gemini-3.1-flash-lite`) |
| `GEMINI_TIMEOUT_MS` | Request timeout in milliseconds (default: `20000`) |
| `AI_HANDOFF_CONFIDENCE_THRESHOLD` | Confidence cutoff triggering human handoff (`0.4`) |
| `AI_MAX_CONTEXT_MESSAGES` | Max conversation history turns sent to Gemini (`20`) |

### `frontend/.env`

| Variable | Example |
|---|---|
| `VITE_API_URL` | `http://127.0.0.1:8000/api` (prod: `https://<backend>/api`) |
| `VITE_WS_URL` | `ws://127.0.0.1:8000/ws` (prod: `wss://<backend>/ws`) |

## API & WebSocket Reference

### REST Endpoints
- **Health**: `GET /health`, `GET /api/health/`
- **Auth**: `POST /api/auth/register/`, `POST /api/auth/login/`, `POST /api/auth/refresh/`, `GET|PATCH /api/auth/me/`, `GET /api/auth/agents/`
- **User Chat**: `GET|POST /api/chat/sessions/`, `GET /api/chat/sessions/{id}/`, `POST /api/chat/sessions/{id}/messages/`, `POST /api/chat/sessions/{id}/handoff/`
- **Admin Chat**: `GET /api/admin/chat/sessions/` (`?status=`, `?search=`, `?unassigned=true`), `GET /api/admin/chat/sessions/{id}/`, `POST /api/admin/chat/sessions/{id}/assign/`, `POST /api/admin/chat/sessions/{id}/messages/`, `POST /api/admin/chat/sessions/{id}/resolve/`, `GET /api/admin/chat/sessions/search/?q=...`

### WebSockets
- `ws://<host>/ws/chat/<session_id>/?token=<access_token>` (`wss://` in production)
  - Client → Server: `join_session`, `send_message`, `typing_start`, `typing_stop`, `request_handoff`
  - Server → Client: `new_message`, `ai_stream_start`, `ai_stream_chunk`, `ai_stream_end`, `user_typing`, `user_joined`, `user_left`, `session_status_changed`, `agent_assigned`, `error`
- `ws://<host>/ws/admin/notifications/?token=<access_token>` (`wss://` in production)
  - Streams live session updates and handoff requests to online agents.

## Render Deployment Notes

- **Backend**: Web Service (`Root Directory: backend`, `PYTHON_VERSION=3.12.8`, Build: `pip install -r requirements.txt`, Start: `python manage.py migrate && daphne -b 0.0.0.0 -p $PORT config.asgi:application`, Health Check: `/health`, **1 instance** for `InMemoryChannelLayer`).
- **Frontend**: Static Site (`Root Directory: frontend`, Build: `npm install && npm run build`, Publish: `dist`, Rewrite Rule: `/* → /index.html` with Action `Rewrite`).
