# Customer Support Platform — Backend

Django 4.2 + DRF 3.16 + Django Channels + Daphne backend for the AI-powered VS Code Customer Support Platform.

## Setup

```powershell
cd backend
# Create venv (Python 3.12 recommended)
uv venv --python 3.12 .venv
.venv\Scripts\activate
uv pip install -r requirements.txt

# Configure environment
Copy-Item .env.example .env
# Edit .env with your PostgreSQL 18 credentials (and optional GEMINI_API_KEY)
```

### Database & Server

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver   # Runs via Daphne ASGI with WebSocket support
```

### Running Tests

```powershell
python manage.py test
```

## API Endpoints

### Auth (`/api/auth/`)
- `POST /api/auth/register/` — Register user/admin, returns `{ user, access, refresh }`
- `POST /api/auth/login/` — Login with email/password, returns `{ user, access, refresh }`
- `POST /api/auth/refresh/` — Refresh JWT access token
- `GET / PATCH /api/auth/me/` — Current user profile (and `is_online` toggle)
- `GET /api/auth/agents/` — (Admin) List support agents (`?is_online=true`)

### Chat — User (`/api/chat/`)
- `GET / POST /api/chat/sessions/` — List or create sessions
- `GET /api/chat/sessions/{id}/` — Get session with messages
- `POST /api/chat/sessions/{id}/messages/` — Send message (auto AI reply when `is_ai_handled=True`)
- `POST /api/chat/sessions/{id}/handoff/` — Request human agent

### Chat — Admin (`/api/admin/chat/`)
- `GET /api/admin/chat/sessions/` — List all sessions (`status`, `is_ai_handled`, `agent`, `unassigned`, `user`)
- `GET /api/admin/chat/sessions/{id}/` — Get session with messages
- `POST /api/admin/chat/sessions/{id}/assign/` — Assign session to an agent (defaults to current admin)
- `POST /api/admin/chat/sessions/{id}/resolve/` — Mark session as resolved
- `GET /api/admin/chat/sessions/search/?q=...` — Search history across titles, users, and message text
- `POST /api/admin/chat/sessions/{id}/messages/` — Send an agent reply

### WebSockets (JWT via `?token=<access_token>` or `Authorization: Bearer`)
- `ws://localhost:8000/ws/chat/<session_id>/?token=<access_token>`
  - Client → Server: `join_session`, `send_message`, `typing_start`, `typing_stop`, `request_handoff`
  - Server → Client: `new_message`, `user_typing`, `user_joined`, `user_left`, `session_status_changed`, `agent_assigned`, `error`
- `ws://localhost:8000/ws/admin/notifications/?token=<access_token>`
  - Broadcasts live session updates & handoff requests to online admins
