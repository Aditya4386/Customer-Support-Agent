import { useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Badge, StatusBadge } from '../components/Badge';
import { Button } from '../components/Button';
import { ChatContainer } from '../components/chat/ChatContainer';
import { SessionList } from '../components/chat/SessionList';
import { useAuth } from '../contexts/AuthContext';
import { useChat, useUserSessions } from '../hooks/useChat';

export const UserChat = () => {
  const { sessionId } = useParams<{ sessionId?: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { sessions, isLoading: sessionsLoading, createSession, updateSessionPreview } = useUserSessions();
  const {
    session,
    messages,
    isLoading,
    error,
    isConnected,
    typingUsers,
    sendMessage,
    sendTyping,
    requestHandoff,
  } = useChat(sessionId ?? null, false, user);

  useEffect(() => {
    if (!sessionId && sessions.length > 0 && !sessionsLoading) {
      navigate(`/chat/${sessions[0].id}`, { replace: true });
    }
  }, [sessionId, sessions, sessionsLoading, navigate]);

  const handleNewChat = async () => {
    const created = await createSession();
    if (created) navigate(`/chat/${created.id}`);
  };

  const handleSend = async (content: string) => {
    await sendMessage(content);
    if (sessionId) {
      updateSessionPreview(sessionId, (prev) => ({
        ...prev,
        title:
          prev.title && prev.title !== 'New Support Chat'
            ? prev.title
            : content.slice(0, 60) + (content.length > 60 ? '...' : ''),
        updated_at: new Date().toISOString(),
        last_message: {
          id: `local-${Date.now()}`,
          content,
          message_type: 'text',
          sender_type: 'user',
          created_at: new Date().toISOString(),
        },
      }));
    }
  };

  if (!user) return null;

  const isClosed = session?.status === 'resolved' || session?.status === 'closed';

  return (
    <div className="flex flex-col md:flex-row h-[calc(100vh-8rem)] bg-white dark:bg-gray-800 rounded-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="w-full md:w-72 border-b md:border-b-0 md:border-r border-gray-200 dark:border-gray-700 flex flex-col max-h-56 md:max-h-none">
        <div className="p-3 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-900 dark:text-white">Chats</h2>
          <Button size="sm" onClick={handleNewChat}>New</Button>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          <SessionList
            sessions={sessions}
            currentUser={user}
            selectedSessionId={sessionId}
            isLoading={sessionsLoading && sessions.length === 0}
            emptyMessage="No chats yet"
            titleOnly={true}
            onSelect={(s) => navigate(`/chat/${s.id}`)}
          />
        </div>
      </div>

      <div className="flex-1 flex flex-col min-h-0">
        {!sessionId ? (
          <div className="flex-1 flex flex-col items-center justify-center p-6 text-center text-gray-500">
            <p className="font-medium text-gray-900 dark:text-white">Start a support conversation</p>
            <p className="text-sm mt-1 mb-4">Get instant help with VS Code from our Gemini AI assistant.</p>
            <Button onClick={handleNewChat}>Start New Chat</Button>
          </div>
        ) : (
          <>
            <div className="px-4 py-3 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="text-sm font-semibold text-gray-900 dark:text-white truncate">
                  {session?.title || 'Support Chat'}
                </h3>
                <div className="flex items-center gap-2 mt-1">
                  {session && <StatusBadge status={session.status} />}
                  {session?.is_ai_handled ? (
                    <Badge variant="info" size="sm">AI Assistant</Badge>
                  ) : session?.agent ? (
                    <Badge variant="success" size="sm">Agent: {session.agent.name}</Badge>
                  ) : (
                    <Badge variant="warning" size="sm">Waiting for human agent</Badge>
                  )}
                </div>
              </div>
              {error && <span className="text-xs text-red-500 truncate">{error}</span>}
            </div>

            <div className="flex-1 min-h-0">
              <ChatContainer
                messages={messages}
                currentUser={user}
                onSend={handleSend}
                onTyping={sendTyping}
                onHandoff={session?.is_ai_handled && !isClosed ? requestHandoff : undefined}
                typingUsers={typingUsers}
                isConnected={isConnected}
                isLoading={isLoading}
                isAiHandled={!!session?.is_ai_handled}
                disabled={isClosed}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
};
