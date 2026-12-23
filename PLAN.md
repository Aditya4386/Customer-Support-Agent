# Customer Support Platform - Implementation Plan

## Project Overview
Build a real-time customer support platform with AI-powered chat support for VS Code questions, human agent handoff, and chat history management.

## Tech Stack
- **Backend**: Django 4.x, Django REST Framework 3.16.1, Django Channels (WebSockets), Daphne (ASGI server)
- **Frontend**: React 19.2, TypeScript 5.9.3, Tailwind CSS 4.1.17
- **Database**: PostgreSQL 18
- **Auth**: JWT (djangorestframework-simplejwt)
- **Real-time**: Django Channels with In-Memory Channel Layer + Daphne ASGI server

## Project Structure
```
customer-support-platform/
├── backend/                 # Django project
│   ├── config/             # Django settings
│   ├── accounts/           # User authentication & profiles
│   ├── chat/               # Chat models, consumers, views
│   ├── ai_agent/           # AI support agent for VS Code
│   └── manage.py
├── frontend/               # React + TypeScript + Tailwind
│   ├── src/
│   │   ├── components/     # Reusable UI components
│   │   ├── pages/          # Page components
│   │   ├── hooks/          # Custom React hooks
│   │   ├── contexts/       # React contexts (Auth, WebSocket)
│   │   ├── services/       # API services
│   │   ├── types/          # TypeScript types
│   │   └── utils/          # Utility functions
│   ├── package.json
│   └── tailwind.config.js
└── docker-compose.yml      # For PostgreSQL + Redis
```

## Implementation Phases

### Phase 1: Backend Foundation (Week 1)
- [ ] Set up Django project with DRF and Channels
- [ ] Configure PostgreSQL and Redis
- [ ] Implement User model with roles (User/Admin)
- [ ] JWT authentication system (register, login, refresh)
- [ ] Role-based permissions

### Phase 2: Chat System Backend (Week 2)
- [ ] Chat Session model (user, agent, status, created_at)
- [ ] Message model (session, sender, content, timestamp, metadata)
- [ ] Django Channels WebSocket consumers
- [ ] Real-time messaging with typing indicators
- [ ] Chat session management APIs

### Phase 3: AI Support Agent (Week 2-3)
- [ ] VS Code knowledge base setup
- [x] AI agent service (Official Google Gemini API via `google-genai` SDK)
- [ ] Handoff logic (AI → Human agent)
- [ ] Agent availability tracking

### Phase 4: Frontend - Auth & Layout (Week 3)
- [ ] React + TypeScript + Tailwind setup
- [ ] Auth pages: Login, Register
- [ ] Auth context & token management
- [ ] Protected routes & role-based navigation

### Phase 5: Frontend - User Dashboard & Chat (Week 3-4)
- [ ] User dashboard (chat history, new chat)
- [ ] Chat interface (message list, input, typing indicator)
- [ ] Real-time WebSocket connection
- [ ] Chat history with pagination

### Phase 6: Frontend - Admin Dashboard (Week 4)
- [ ] Admin dashboard (active chat requests)
- [ ] Agent chat interface (multiple conversations)
- [ ] Mark as resolved functionality
- [ ] Chat search/history for agents

### Phase 7: Integration & Testing (Week 4-5)
- [ ] End-to-end integration
- [ ] Cross-browser testing
- [ ] Responsive design verification
- [ ] Performance optimization

## Database Models

### User (AbstractUser)
- email (unique)
- role: 'user' | 'admin'
- is_online (for agents)
- created_at

### ChatSession
- id (UUID)
- user (FK to User)
- agent (FK to User, nullable)
- status: 'waiting' | 'active' | 'resolved' | 'closed'
- is_ai_handled (boolean)
- created_at, updated_at

### Message
- id (UUID)
- session (FK to ChatSession)
- sender (FK to User)
- content (Text)
- message_type: 'text' | 'system' | 'handoff_request'
- metadata (JSON)
- created_at

## API Endpoints

### Auth
- POST /api/auth/register/
- POST /api/auth/login/
- POST /api/auth/refresh/
- GET /api/auth/me/

### Chat (User)
- GET /api/chat/sessions/ - List user's sessions
- POST /api/chat/sessions/ - Create new session
- GET /api/chat/sessions/{id}/ - Get session with messages
- POST /api/chat/sessions/{id}/messages/ - Send message
- POST /api/chat/sessions/{id}/handoff/ - Request human agent

### Chat (Admin)
- GET /api/admin/chat/sessions/ - List all sessions (with filters)
- GET /api/admin/chat/sessions/{id}/ - Get session
- POST /api/admin/chat/sessions/{id}/assign/ - Assign to agent
- POST /api/admin/chat/sessions/{id}/resolve/ - Mark resolved
- GET /api/admin/chat/sessions/search/ - Search history

## WebSocket Events

### Client → Server
- `join_session` - Join chat room
- `send_message` - Send message
- `typing_start` - Typing indicator start
- `typing_stop` - Typing indicator stop
- `request_handoff` - Request human agent

### Server → Client
- `new_message` - Receive message
- `user_typing` - Typing indicator
- `user_joined` - User joined session
- `user_left` - User left session
- `session_status_changed` - Status update
- `agent_assigned` - Agent assigned

## Frontend Pages

1. **Login Page** - Email/password, link to register
2. **Register Page** - Name, email, password, role selection
3. **User Dashboard** - Chat history list, "New Chat" button
4. **User Chat Page** - Full chat interface with AI agent
5. **Admin Dashboard** - Active chat requests table, filters
6. **Admin Chat Page** - Multi-session agent interface

## AI Agent Implementation
- Use Official Google Gemini API (`google-genai` SDK, `gemini-3.1-flash-lite`)
- System prompt: VS Code expert knowledge
- Context: Previous messages in session
- Handoff trigger: User requests human, or AI confidence low

## Security Considerations
- JWT with short expiry + refresh tokens
- HTTPS in production
- CORS configuration
- Input validation & sanitization
- Rate limiting on auth endpoints
- WebSocket authentication

## Deliverables
- Complete Django + React project
- Docker Compose for local development
- README with setup instructions
- All 5 submission milestones met