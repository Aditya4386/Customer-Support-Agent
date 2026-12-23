import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import { useWebSocket } from '../contexts/WebSocketContext';
import type { ChatSession, Message, User } from '../types';

export function useChat(sessionId: string | null, isAdmin = false, currentUser?: User | null) {
  const [session, setSession] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const {
    isConnected,
    typingUsers,
    connect,
    disconnect,
    sendMessage,
    sendTyping,
    requestHandoff,
    onNewMessage,
    onAiStreamStart,
    onAiStreamChunk,
    onAiStreamEnd,
    onStatusChange,
  } = useWebSocket();

  useEffect(() => {
    if (!sessionId) {
      setSession(null);
      setMessages([]);
      disconnect();
      return;
    }

    let cancelled = false;

    const loadSession = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const data = isAdmin
          ? await api.getAdminSession(sessionId)
          : await api.getSession(sessionId);
        if (cancelled) return;
        setSession(data);
        setMessages(data.messages || []);
        connect(sessionId);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load chat');
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    loadSession();

    const unsubscribeMessage = onNewMessage((incoming) => {
      if (incoming.session && String(incoming.session) !== sessionId) return;
      setMessages((prev) => {
        if (prev.some((m) => m.id === incoming.id)) return prev;
        // Replace optimistic local user message when the persisted copy arrives from server.
        const tempIdx = prev.findIndex(
          (m) =>
            m.id.startsWith('temp-') &&
            m.content === incoming.content &&
            String(m.sender?.id) === String(incoming.sender?.id)
        );
        if (tempIdx !== -1) {
          const next = [...prev];
          next[tempIdx] = incoming;
          return next;
        }
        return [...prev, incoming];
      });
    });

    const unsubscribeStreamStart = onAiStreamStart((evt) => {
      if (String(evt.session_id) !== sessionId) return;
      setMessages((prev) => {
        if (prev.some((m) => m.id === evt.message_id)) return prev;
        return [
          ...prev,
          {
            id: evt.message_id,
            session: evt.session_id,
            sender: null,
            sender_type: 'ai',
            sender_name: evt.sender_name || 'VS Code AI Assistant',
            content: '',
            message_type: 'text',
            metadata: { streaming: true },
            created_at: evt.created_at,
          },
        ];
      });
    });

    const unsubscribeStreamChunk = onAiStreamChunk((evt) => {
      if (String(evt.session_id) !== sessionId) return;
      setMessages((prev) => {
        const idx = prev.findIndex((m) => m.id === evt.message_id);
        if (idx === -1) {
          return [
            ...prev,
            {
              id: evt.message_id,
              session: evt.session_id,
              sender: null,
              sender_type: 'ai',
              sender_name: 'VS Code AI Assistant',
              content: evt.chunk,
              message_type: 'text',
              metadata: { streaming: true },
              created_at: new Date().toISOString(),
            },
          ];
        }
        const next = [...prev];
        next[idx] = { ...next[idx], content: next[idx].content + evt.chunk };
        return next;
      });
    });

    const unsubscribeStreamEnd = onAiStreamEnd((evt) => {
      if (String(evt.session_id) !== sessionId) return;
      setMessages((prev) => {
        const existsPersisted = prev.some((m) => m.id === evt.message.id);
        if (existsPersisted) {
          return prev.filter((m) => m.id !== evt.message_id);
        }
        const idx = prev.findIndex((m) => m.id === evt.message_id);
        if (idx !== -1) {
          const next = [...prev];
          next[idx] = evt.message;
          return next;
        }
        return [...prev, evt.message];
      });
    });

    const unsubscribeStatus = onStatusChange((update) => {
      setSession((prev) => {
        if (!prev) return prev;
        if (update.session && update.session.id === prev.id) {
          return { ...prev, ...update.session };
        }
        return {
          ...prev,
          ...(update.status ? { status: update.status } : {}),
          ...(update.is_ai_handled !== undefined ? { is_ai_handled: update.is_ai_handled } : {}),
          ...(update.agent !== undefined ? { agent: update.agent } : {}),
        };
      });
    });

    return () => {
      cancelled = true;
      unsubscribeMessage();
      unsubscribeStreamStart();
      unsubscribeStreamChunk();
      unsubscribeStreamEnd();
      unsubscribeStatus();
      disconnect();
    };
  }, [
    sessionId,
    isAdmin,
    connect,
    disconnect,
    onNewMessage,
    onAiStreamStart,
    onAiStreamChunk,
    onAiStreamEnd,
    onStatusChange,
  ]);

  const sendMessageHandler = useCallback(
    async (content: string) => {
      const trimmed = content.trim();
      if (!sessionId || !trimmed) return;

      // Show the user's message instantly on the chat area before the server/AI responds.
      const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      if (currentUser) {
        const optimisticMessage: Message = {
          id: tempId,
          session: sessionId,
          sender: currentUser,
          sender_type: currentUser.role === 'admin' ? 'agent' : 'user',
          sender_name: currentUser.name,
          content: trimmed,
          message_type: 'text',
          metadata: {},
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, optimisticMessage]);
      }

      const sentViaWs = sendMessage(trimmed);
      if (!sentViaWs) {
        try {
          const res = await api.sendMessage(sessionId, trimmed);
          setMessages((prev) => {
            const next = prev.filter((m) => m.id !== tempId);
            for (const msg of [res.message, res.ai_reply, res.handoff_message]) {
              if (msg && !next.some((m) => m.id === msg.id)) next.push(msg);
            }
            return next;
          });
          setSession(res.session);
        } catch (err) {
          setMessages((prev) => prev.filter((m) => m.id !== tempId));
          setError(err instanceof Error ? err.message : 'Failed to send message');
        }
      }
    },
    [sessionId, currentUser, sendMessage]
  );

  const requestHandoffHandler = useCallback(async () => {
    if (!sessionId) return;
    try {
      requestHandoff();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to request handoff');
    }
  }, [sessionId, requestHandoff]);

  const reloadSession = useCallback(async () => {
    if (!sessionId) return;
    try {
      const data = isAdmin
        ? await api.getAdminSession(sessionId)
        : await api.getSession(sessionId);
      setSession(data);
      setMessages(data.messages || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reload chat');
    }
  }, [sessionId, isAdmin]);

  return {
    session,
    setSession,
    messages,
    isLoading,
    error,
    isConnected,
    typingUsers,
    sendMessage: sendMessageHandler,
    sendTyping,
    requestHandoff: requestHandoffHandler,
    reloadSession,
  };
}

export function useUserSessions() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSessions = useCallback(async (options?: { silent?: boolean }) => {
    const silent = options?.silent ?? false;
    if (!silent) setIsLoading(true);
    setError(null);
    try {
      const data = await api.getUserSessions();
      setSessions(data.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sessions');
    } finally {
      if (!silent) setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const createSession = useCallback(async (title?: string) => {
    setError(null);
    try {
      const session = await api.createSession(title);
      setSessions((prev) => [session, ...prev]);
      return session;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create session');
      return null;
    }
  }, []);

  const updateSessionPreview = useCallback(
    (sessionId: string, updater: (session: ChatSession) => ChatSession) => {
      setSessions((prev) => {
        const idx = prev.findIndex((s) => s.id === sessionId);
        if (idx === -1) return prev;
        const updated = updater(prev[idx]);
        const next = [...prev];
        next.splice(idx, 1);
        return [updated, ...next];
      });
    },
    []
  );

  return {
    sessions,
    isLoading,
    error,
    loadSessions,
    createSession,
    updateSessionPreview,
  };
}

export function useAdminSessions(status?: string, search?: string) {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadSessions = useCallback(
    async (options?: { silent?: boolean }) => {
      const silent = options?.silent ?? false;
      if (!silent) setIsLoading(true);
      setError(null);
      try {
        const data = await api.getAllSessions({
          status: status || undefined,
          search: search || undefined,
        });
        setSessions(data.results);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load sessions');
      } finally {
        if (!silent) setIsLoading(false);
      }
    },
    [status, search]
  );

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const assignAgent = useCallback(async (sessionId: string) => {
    try {
      const updated = await api.assignAgent(sessionId);
      setSessions((prev) => prev.map((s) => (s.id === sessionId ? updated : s)));
      return updated;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to assign agent');
      return null;
    }
  }, []);

  const resolveSession = useCallback(async (sessionId: string) => {
    try {
      const updated = await api.resolveSession(sessionId);
      setSessions((prev) => prev.map((s) => (s.id === sessionId ? updated : s)));
      return updated;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to resolve session');
      return null;
    }
  }, []);

  return {
    sessions,
    isLoading,
    error,
    loadSessions,
    assignAgent,
    resolveSession,
  };
}
