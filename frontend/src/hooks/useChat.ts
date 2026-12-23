import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import { useWebSocket } from '../contexts/WebSocketContext';
import type { ChatSession, Message } from '../types';

  export function useChat(sessionId: string | null, isAdmin = false) {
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
          setMessages((prev) =>
            prev.some((m) => m.id === incoming.id) ? prev : [...prev, incoming]
          );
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
            unsubscribeStatus();
            disconnect();
          };
      }, [sessionId, isAdmin, connect, disconnect, onNewMessage, onStatusChange]);

      const sendMessageHandler = useCallback(
        async (content: string) => {
          if (!sessionId || !content.trim()) return;
          const sentViaWs = sendMessage(content.trim());
          if (!sentViaWs) {
            try {
              const res = await api.sendMessage(sessionId, content.trim());
              setMessages((prev) => {
                const next = [...prev];
                for (const msg of [res.message, res.ai_reply, res.handoff_message]) {
                  if (msg && !next.some((m) => m.id === msg.id)) next.push(msg);
                }
                return next;
              });
              setSession(res.session);
            } catch (err) {
              setError(err instanceof Error ? err.message : 'Failed to send message');
            }
          }
        },
        [sessionId, sendMessage]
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

          const loadSessions = useCallback(async (options?: { silent?: boolean }) => {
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
          }, [status, search]);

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
