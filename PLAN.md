# Customer Support Platform - Implementation Plan

## Project Overview
A real-time customer support platform with **streaming AI-powered chat support** for VS Code questions, seamless human agent handoff, and chat history management — deployed live on Render.

- **Live Frontend**: https://customer-support-agent-k6nx.onrender.com
- **Live Backend**: https://customer-support-agent-backend-1ry1.onrender.com

## Tech Stack
- **Backend**: Django 4.2, Django REST Framework 3.16.1, Django Channels 4.1 (`InMemoryChannelLayer`), Daphne 4.1 (ASGI server)
- **Frontend**: React 19, TypeScript, Tailwind CSS v4 (`@tailwindcss/vite`), React Router v7, Vite
- **Database**: PostgreSQL 18 (local & Render Managed PostgreSQL)
- **Auth**: JWT (`djangorestframework-simplejwt`) with rotating & blacklisted refresh tokens
- **AI**: Official Google Gemini API (`google-genai==3.12.0`, default `gemini-3.1-flash-lite`) with live streaming (`generate_content_stream`) and local VS Code KB fallback

## Project Structure
```text
Customer-Support-Agent/
├── backend/
│   ├── config/             # Django settings, ASGI (Daphne + OriginValidator), URLs
│   ├── accounts/           # Custom email User model, roles, JWT auth APIs
│   ├── chat/               # ChatSession & Message models, REST APIs, WS consumers
│   ├── ai_agent/           # Gemini streaming/structured agent & VS Code KB
│   ├── Procfile            # Render ASGI start command
│   ├── requirements.txt
│   └── manage.py
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable UI, layout shell, and chat widgets
│   │   ├── pages/          # Login, Register, UserDashboard, UserChat, AdminDashboard, AdminChat
│   │   ├── hooks/          # useChat, useUserSessions, useAdminSessions
│   │   ├── contexts/       # AuthContext, WebSocketContext
│   │   ├── services/       # API client with automatic token refresh
│   │   └── types/          # TypeScript interfaces
│   ├── vercel.json
│   └── package.json
├── PLAN.md
└── README.md
```

## Implementation Phases

### Phase 1: Backend Foundation
- [x] Set up Django project with DRF, Channels, and Daphne
- [x] Configure PostgreSQL 18 (`DATABASE_URL` with SSL/unquoting + local `DB_*` env vars)
- [x] Implement custom email-based `User` model with roles (`user` / `admin`) and `is_online`
- [x] JWT authentication system (register, login, refresh with rotation/blacklist, profile)
- [x] Role-based permissions & auth rate throttling

### Phase 2: Chat System Backend
- [x] `ChatSession` model (`id`, `user`, `agent`, `title`, `status`, `is_ai_handled`, timestamps)
- [x] `Message` model (`id`, `session`, `sender`, `content`, `message_type`, `metadata`, timestamp)
- [x] Django Channels WebSocket consumers with JWT auth middleware (`ChatConsumer`, `AdminNotificationConsumer`)
- [x] Instant user message broadcast + real-time typing indicators
- [x] User & admin chat session management, assignment, resolution, and search APIs

### Phase 3: AI Support Agent (Google Gemini)
- [x] 16-topic curated VS Code knowledge base setup
- [x] Official Google Gemini API integration (`google-genai` SDK, `gemini-3.1-flash-lite`)
- [x] Live token-by-token streaming via `generate_content_stream` (`ai_stream_start`, `ai_stream_chunk`, `ai_stream_end`)
- [x] Structured Pydantic output for REST endpoint + graceful KB fallback on error/missing key
- [x] Handoff logic (explicit human request & low-confidence threshold)
- [x] Agent online availability tracking

### Phase 4: Frontend - Auth & Layout
- [x] React + TypeScript + Tailwind CSS v4 + Vite setup
- [x] Auth pages: Login, Register with role selection
- [x] Auth context & automatic JWT token refresh
- [x] Protected routes & role-based navigation shell

### Phase 5: Frontend - User Dashboard & Chat
- [x] User dashboard (conversation summary, history, New Chat)
- [x] Minimal chat sidebar showing **title only** with in-place updates (no reload flicker)
- [x] Optimistic instant user messages & live streaming AI message bubble
- [x] Real-time WebSocket connection with typing indicators and human handoff

### Phase 6: Frontend - Admin Dashboard
- [x] Admin dashboard (active chat requests table, status filters, search, live WS alerts)
- [x] Multi-session agent chat interface
- [x] Assign to Me & Mark as Resolved functionality
- [x] Chat search/history across titles, users, and message text

### Phase 7: Testing & Deployment
- [x] Automated backend tests (auth, AI agent/streaming, REST chat, admin APIs, WebSockets)
- [x] Frontend TypeScript check & Vite production build
- [x] Cross-domain WebSocket `OriginValidator` & Render proxy SSL hardening
- [x] Deployed to Render (Static Site frontend + Daphne Web Service backend + Managed PostgreSQL 18)

## Database Models

### `User` (`AbstractUser`)
- `email` (unique, login identifier)
- `role`: `'user' | 'admin'`
- `is_online` (for agents)
- `created_at`

### `ChatSession`
- `id` (UUID)
- `user` (FK to `User`)
- `agent` (FK to `User`, nullable)
- `title` (auto-populated from first customer message)
- `status`: `'waiting' | 'active' | 'resolved' | 'closed'`
- `is_ai_handled` (boolean)
- `created_at`, `updated_at`

### `Message`
- `id` (UUID)
- `session` (FK to `ChatSession`)
- `sender` (FK to `User`, nullable for AI/system messages)
- `content` (Text)
- `message_type`: `'text' | 'system' | 'handoff_request'`
- `metadata` (JSON: `sender_type`, `is_ai`, `confidence`, `provider`, `streamed`, etc.)
- `created_at`

## WebSocket Events

### Client → Server
- `join_session`
- `send_message`
- `typing_start`
- `typing_stop`
- `request_handoff`

### Server → Client
- `new_message`
- `ai_stream_start`
- `ai_stream_chunk`
- `ai_stream_end`
- `user_typing`
- `user_joined`
- `user_left`
- `session_status_changed`
- `agent_assigned`
- `error`

## Security Considerations
- Short-lived JWT access tokens (60m) + rotating/blacklisted refresh tokens (7d)
- HTTPS & WSS in production with `SECURE_PROXY_SSL_HEADER`
- Strict `CORS_ALLOWED_ORIGINS` and Channels `OriginValidator`
- Input validation, max message length, and role-based permissions
- Rate limiting on anon, user, and auth endpoints
- WebSocket JWT authentication & session ownership checks
