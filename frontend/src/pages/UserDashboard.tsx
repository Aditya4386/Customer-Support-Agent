import { useNavigate } from 'react-router-dom';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { SessionList } from '../components/chat/SessionList';
import { useAuth } from '../contexts/AuthContext';
import { useUserSessions } from '../hooks/useChat';

export const UserDashboard = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { sessions, isLoading, error, createSession } = useUserSessions();

  const handleNewChat = async () => {
    const created = await createSession();
    if (created) {
      navigate(`/chat/${created.id}`);
    }
  };

  if (!user) return null;

  const activeCount = sessions.filter((s) => s.status === 'active' || s.status === 'waiting').length;
  const resolvedCount = sessions.filter((s) => s.status === 'resolved').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
            Welcome, {user.name}
          </h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            Ask our Gemini VS Code assistant anything or request a human support agent.
          </p>
        </div>
        <Button onClick={handleNewChat} isLoading={isLoading}>
          New Chat
        </Button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Total Chats</p>
          <p className="text-2xl font-bold text-gray-900 dark:text-white mt-1">{sessions.length}</p>
        </Card>
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Open / Waiting</p>
          <p className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1">{activeCount}</p>
        </Card>
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Resolved</p>
          <p className="text-2xl font-bold text-green-600 dark:text-green-400 mt-1">{resolvedCount}</p>
        </Card>
      </div>

      {error && (
        <div className="p-3 text-sm text-red-600 bg-red-50 dark:bg-red-900/20 rounded-lg">
          {error}
        </div>
      )}

      <Card padding="none">
        <div className="px-5 py-4 border-b border-gray-200 dark:border-gray-700">
          <h2 className="text-base font-semibold text-gray-900 dark:text-white">Your Conversations</h2>
        </div>
        <div className="p-3">
          <SessionList
            sessions={sessions}
            currentUser={user}
            isLoading={isLoading}
            emptyMessage="No conversations yet. Click 'New Chat' to start!"
            onSelect={(session) => navigate(`/chat/${session.id}`)}
          />
        </div>
      </Card>
    </div>
  );
};
