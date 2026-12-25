export type UserRole = 'user' | 'admin';

export interface User {
  id: number | string;
  email: string;
  name: string;
  username?: string;
  first_name?: string;
  last_name?: string;
  role: UserRole;
  is_online?: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  access: string;
  refresh: string;
}

export interface LoginCredentials {
  email: string;
  password: string;
}

export interface RegisterData {
  name: string;
  email: string;
  password: string;
  role?: UserRole;
}

export interface LastMessageSummary {
  id: string;
  content: string;
  message_type: 'text' | 'system' | 'handoff_request';
  sender_type: 'user' | 'agent' | 'ai' | 'system';
  created_at: string;
}

export interface ChatSession {
  id: string;
  user: User;
  agent?: User | null;
  title?: string;
  status: 'waiting' | 'active' | 'resolved' | 'closed';
  is_ai_handled: boolean;
  created_at: string;
  updated_at: string;
  last_message?: LastMessageSummary | null;
  message_count?: number;
  unread_count?: number;
}

export interface Message {
  id: string;
  session: string;
  sender: User | null;
  sender_type?: 'user' | 'agent' | 'ai' | 'system';
  sender_name?: string;
  content: string;
  message_type: 'text' | 'system' | 'handoff_request';
  metadata?: Record<string, unknown>;
  created_at: string;
}

export interface ChatSessionDetail extends ChatSession {
  messages: Message[];
}

export interface CreateSessionResponse extends ChatSessionDetail {
  session?: ChatSessionDetail;
  message?: Message | null;
}

export interface SendMessageResponse {
  message: Message;
  ai_reply?: Message | null;
  handoff_message?: Message | null;
  session: ChatSession;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type WebSocketEventType =
  | 'new_message'
  | 'ai_stream_start'
  | 'ai_stream_chunk'
  | 'ai_stream_end'
  | 'user_typing'
  | 'user_joined'
  | 'user_left'
  | 'session_status_changed'
  | 'agent_assigned'
  | 'error';

export interface WebSocketMessage {
  type?: WebSocketEventType;
  event?: WebSocketEventType;
  payload?: unknown;
  data?: Record<string, unknown>;
}

export interface TypingIndicator {
  user_id: string;
  user_name: string;
  is_typing: boolean;
}
