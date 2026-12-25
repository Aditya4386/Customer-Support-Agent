import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { api } from '../services/api';
import type { ChatSession, Message, TypingIndicator, WebSocketMessage } from '../types';

interface SessionUpdateEvent {
  status?: ChatSession['status'];
  is_ai_handled?: boolean;
  agent?: ChatSession['agent'];
  session?: ChatSession;
}

export interface AiStreamStartEvent {
  message_id: string;
  session_id: string;
  sender_name: string;
  created_at: string;
}

export interface AiStreamChunkEvent {
  message_id: string;
  session_id: string;
  chunk: string;
}

export interface AiStreamEndEvent {
  message_id: string;
  session_id: string;
  message: Message;
}

interface WebSocketContextType {
  isConnected: boolean;
  connect: (sessionId: string) => void;
  disconnect: () => void;
  sendMessage: (content: string) => boolean;
  sendTyping: (isTyping: boolean) => void;
  requestHandoff: () => void;
  lastMessage: Message | null;
  typingUsers: TypingIndicator[];
  sessionStatus: ChatSession['status'] | null;
  onNewMessage: (callback: (message: Message) => void) => () => void;
  onAiStreamStart: (callback: (event: AiStreamStartEvent) => void) => () => void;
  onAiStreamChunk: (callback: (event: AiStreamChunkEvent) => void) => () => void;
  onAiStreamEnd: (callback: (event: AiStreamEndEvent) => void) => () => void;
  onTyping: (callback: (typing: TypingIndicator) => void) => () => void;
  onStatusChange: (callback: (update: SessionUpdateEvent) => void) => () => void;
}

const WebSocketContext = createContext<WebSocketContextType | undefined>(undefined);

const WS_BASE_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';
const MAX_RECONNECT_ATTEMPTS = 5;
const NON_RETRYABLE_CLOSE_CODES = new Set([4001, 4003]);

export function WebSocketProvider({ children }: { children: ReactNode }) {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<Message | null>(null);
  const [typingUsers, setTypingUsers] = useState<TypingIndicator[]>([]);
  const [sessionStatus, setSessionStatus] = useState<ChatSession['status'] | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const sessionIdRef = useRef<string | null>(null);
  const intentionalCloseRef = useRef(false);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const connectRef = useRef<(id: string) => void>(() => {});

  const messageCallbacksRef = useRef<Set<(message: Message) => void>>(new Set());
  const streamStartCallbacksRef = useRef<Set<(event: AiStreamStartEvent) => void>>(new Set());
  const streamChunkCallbacksRef = useRef<Set<(event: AiStreamChunkEvent) => void>>(new Set());
  const streamEndCallbacksRef = useRef<Set<(event: AiStreamEndEvent) => void>>(new Set());
  const typingCallbacksRef = useRef<Set<(typing: TypingIndicator) => void>>(new Set());
  const statusCallbacksRef = useRef<Set<(update: SessionUpdateEvent) => void>>(new Set());

  const handleMessage = useCallback((raw: WebSocketMessage) => {
    const eventType = raw.type || raw.event;
    const data = raw.data;

    switch (eventType) {
      case 'new_message': {
        const message = (raw.payload || data?.message) as Message | undefined;
        if (!message) break;
        setLastMessage(message);
        messageCallbacksRef.current.forEach((cb) => cb(message));
        break;
      }
      case 'ai_stream_start': {
        const evt = (data || raw.payload) as AiStreamStartEvent | undefined;
        if (!evt?.message_id) break;
        streamStartCallbacksRef.current.forEach((cb) => cb(evt));
        break;
      }
      case 'ai_stream_chunk': {
        const evt = (data || raw.payload) as AiStreamChunkEvent | undefined;
        if (!evt?.message_id || typeof evt.chunk !== 'string') break;
        streamChunkCallbacksRef.current.forEach((cb) => cb(evt));
        break;
      }
      case 'ai_stream_end': {
        const evt = (data || raw.payload) as AiStreamEndEvent | undefined;
        if (!evt?.message_id || !evt.message) break;
        setLastMessage(evt.message);
        streamEndCallbacksRef.current.forEach((cb) => cb(evt));
        break;
      }
      case 'user_typing': {
        const typing = (raw.payload || data) as TypingIndicator | undefined;
        if (!typing || typing.user_id === undefined) break;
        const normalized: TypingIndicator = {
          user_id: String(typing.user_id),
          user_name: typing.user_name || 'Someone',
          is_typing: Boolean(typing.is_typing),
        };
        setTypingUsers((prev) => {
          const filtered = prev.filter((t) => t.user_id !== normalized.user_id);
          return normalized.is_typing ? [...filtered, normalized] : filtered;
        });
        typingCallbacksRef.current.forEach((cb) => cb(normalized));
        break;
      }
      case 'session_status_changed':
      case 'agent_assigned': {
        const status = (
          typeof raw.payload === 'string' ? raw.payload : data?.status
        ) as ChatSession['status'] | undefined;
        const update: SessionUpdateEvent = {
          status,
          is_ai_handled: typeof data?.is_ai_handled === 'boolean' ? data.is_ai_handled : undefined,
          agent: (data?.agent as ChatSession['agent']) ?? undefined,
          session: (data?.session as ChatSession) ?? undefined,
        };
        if (status) setSessionStatus(status);
        statusCallbacksRef.current.forEach((cb) => cb(update));
        break;
      }
      case 'error': {
        console.error('WebSocket error event:', raw.payload || data);
        break;
      }
    }
  }, []);

  const clearReconnect = () => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
  };

  const connect = useCallback(
    (sessionId: string) => {
      clearReconnect();
      if (wsRef.current) {
        intentionalCloseRef.current = true;
        wsRef.current.close();
        wsRef.current = null;
      }

      sessionIdRef.current = sessionId;
      intentionalCloseRef.current = false;
      setTypingUsers([]);

      const token = api.getAccessToken();
      if (!token) return;

      const wsUrl = `${WS_BASE_URL}/chat/${sessionId}/?token=${encodeURIComponent(token)}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (wsRef.current !== ws) return;
        reconnectAttemptsRef.current = 0;
        setIsConnected(true);
      };

      ws.onmessage = (event) => {
        if (wsRef.current !== ws) return;
        try {
          const parsed: WebSocketMessage = JSON.parse(event.data);
          handleMessage(parsed);
        } catch (err) {
          console.error('Failed to parse WebSocket message:', err);
        }
      };

      ws.onclose = (event) => {
        if (wsRef.current === ws) {
          setIsConnected(false);
          wsRef.current = null;
        }
        if (
          intentionalCloseRef.current ||
          sessionIdRef.current !== sessionId ||
          NON_RETRYABLE_CLOSE_CODES.has(event.code)
        ) {
          return;
        }
        if (reconnectAttemptsRef.current >= MAX_RECONNECT_ATTEMPTS) {
          return;
        }
        const delayMs = Math.min(1000 * 2 ** reconnectAttemptsRef.current, 30000);
        reconnectAttemptsRef.current += 1;
        reconnectTimeoutRef.current = setTimeout(() => {
          if (sessionIdRef.current === sessionId) {
            connectRef.current(sessionId);
          }
        }, delayMs);
      };

      ws.onerror = () => {
        // onclose will handle reconnect if needed
      };
    },
    [handleMessage]
  );

  useEffect(() => {
    connectRef.current = connect;
  }, [connect]);

  const disconnect = useCallback(() => {
    intentionalCloseRef.current = true;
    sessionIdRef.current = null;
    reconnectAttemptsRef.current = 0;
    clearReconnect();
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
    setTypingUsers([]);
  }, []);

  const sendMessage = useCallback((content: string): boolean => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: 'send_message',
          payload: { content },
        })
      );
      return true;
    }
    return false;
  }, []);

  const sendTyping = useCallback((isTyping: boolean) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: isTyping ? 'typing_start' : 'typing_stop',
          payload: {},
        })
      );
    }
  }, []);

  const requestHandoff = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: 'request_handoff',
          payload: {},
        })
      );
    }
  }, []);

  const onNewMessage = useCallback((callback: (message: Message) => void) => {
    messageCallbacksRef.current.add(callback);
    return () => {
      messageCallbacksRef.current.delete(callback);
    };
  }, []);

  const onAiStreamStart = useCallback((callback: (event: AiStreamStartEvent) => void) => {
    streamStartCallbacksRef.current.add(callback);
    return () => {
      streamStartCallbacksRef.current.delete(callback);
    };
  }, []);

  const onAiStreamChunk = useCallback((callback: (event: AiStreamChunkEvent) => void) => {
    streamChunkCallbacksRef.current.add(callback);
    return () => {
      streamChunkCallbacksRef.current.delete(callback);
    };
  }, []);

  const onAiStreamEnd = useCallback((callback: (event: AiStreamEndEvent) => void) => {
    streamEndCallbacksRef.current.add(callback);
    return () => {
      streamEndCallbacksRef.current.delete(callback);
    };
  }, []);

  const onTyping = useCallback((callback: (typing: TypingIndicator) => void) => {
    typingCallbacksRef.current.add(callback);
    return () => {
      typingCallbacksRef.current.delete(callback);
    };
  }, []);

  const onStatusChange = useCallback((callback: (update: SessionUpdateEvent) => void) => {
    statusCallbacksRef.current.add(callback);
    return () => {
      statusCallbacksRef.current.delete(callback);
    };
  }, []);

  useEffect(() => {
    return () => {
      disconnect();
    };
  }, [disconnect]);

  return (
    <WebSocketContext.Provider
      value={{
        isConnected,
        connect,
        disconnect,
        sendMessage,
        sendTyping,
        requestHandoff,
        lastMessage,
        typingUsers,
        sessionStatus,
        onNewMessage,
        onAiStreamStart,
        onAiStreamChunk,
        onAiStreamEnd,
        onTyping,
        onStatusChange,
      }}
    >
      {children}
    </WebSocketContext.Provider>
  );
}

export function useWebSocket() {
  const context = useContext(WebSocketContext);
  if (!context) {
    throw new Error('useWebSocket must be used within a WebSocketProvider');
  }
  return context;
}
