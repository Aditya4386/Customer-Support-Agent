import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Badge, StatusBadge } from '../components/Badge';
import { Button } from '../components/Button';
import { ChatContainer } from '../components/chat/ChatContainer';
import { SessionList } from '../components/chat/SessionList';
import { useAuth } from '../contexts/AuthContext';
import { useAdminSessions, useChat } from '../hooks/useChat';

export const AdminChat = () => {
  const { sessionId } = useParams<{ sessionId?: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { sessions, isLoading: sessionsLoading, loadSessions, assignAgent, resolveSession } =
    useAdminSessions();
  const {
    session,
    messages,
    isLoading,
    error,
    isConnected,
    typingUsers,
    sendMessage,
    sendTyping,
    reloadSession,
  } = useChat(sessionId ?? null, true, user);

  useEffect(() => {
    if (!sessionId && sessions.length > 0 && !sessionsLoading) {
      navigate(`/admin/chats/${sessions[0].id}`, { replace: true });
    }
  }, [sessionId, sessions, sessionsLoading, navigate]);

  const handleAssign = async () => {
    if (!sessionId) return;
    await assignAgent(sessionId);
    await reloadSession();
    await loadSessions({ silent: true });
  };

  const handleResolve = async () => {
    if (!sessionId) return;
    await resolveSession(sessionId);
    await reloadSession();
    await loadSessions({ silent: true });
  };

  if (!user) return null;

  const isClosed = session?.status === 'resolved' || session?.status === 'closed';

  return (
    <div className="flex flex-col md:flex-row h-[calc(100vh-8rem)] bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="w-full md:w-80 border-b md:border-b-0 md:border-r border-gray-200 dark:border-gray-700 flex flex-col max-h-56 md:max-h-none">
        <div className="p-3 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-900 dark:text-white">All Sessions</h2>
          <Button size="sm" variant="ghost" onClick={() => loadSessions({ silent: true })}>Refresh</Button>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          <SessionList
            sessions={sessions}
            currentUser={user}
            selectedSessionId={sessionId}
            isLoading={sessionsLoading && sessions.length === 0}
            showAgent={true}
            emptyMessage="No customer sessions yet"
            onSelect={(s) => navigate(`/admin/chats/${s.id}`)}
          />
        </div>
      </div>

      <div className="flex-1 flex flex-col min-h-0">
        {!sessionId ? (
          <div className="flex-1 flex items-center justify-center p-6 text-gray-500 text-sm">
            Select a conversation from the left to reply.
          </div>
        ) : (
          <>
            <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-sm font-semibold text-gray-900 dark:text-white truncate">
                  {session?.user.name} — {session?.title || 'Support Chat'}
                </h3>
                <div className="flex items-center gap-2 mt-1">
                  {session && <StatusBadge status={session.status} />}
                  {session?.is_ai_handled && <Badge variant="info" size="sm">AI Handled</Badge>}
                  {session?.agent && <Badge variant="outline" size="sm">Assigned: {session.agent.name}</Badge>}
                </div>
              </div>

              <div className="flex items-center gap-2">
                {error && <span className="text-xs text-red-500">{error}</span>}
                {!isClosed && (!session?.agent || String(session.agent.id) !== String(user.id)) && (
                  <Button size="sm" onClick={handleAssign}>Assign to Me</Button>
                )}
                {!isClosed && (
                  <Button size="sm" variant="outline" onClick={handleResolve}>Mark Resolved</Button>
                )}
              </div>
            </div>

            <div className="flex-1 min-h-0">
              <ChatContainer
                messages={messages}
                currentUser={user}
                onSend={sendMessage}
                onTyping={sendTyping}
                typingUsers={typingUsers}
                isConnected={isConnected}
                isLoading={isLoading}
                isAiHandled={false}
                disabled={isClosed}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
};
