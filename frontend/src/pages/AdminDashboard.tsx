import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Badge, StatusBadge } from '../components/Badge';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { Input } from '../components/Input';
import { useAuth } from '../contexts/AuthContext';
import { useAdminSessions } from '../hooks/useChat';
import { api } from '../services/api';

const STATUS_FILTERS = [
  { label: 'All', value: '' },
  { label: 'Waiting', value: 'waiting' },
  { label: 'Active', value: 'active' },
  { label: 'Resolved', value: 'resolved' },
];

const WS_BASE_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';

export const AdminDashboard = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [statusFilter, setStatusFilter] = useState('');
  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  const { sessions, isLoading, error, loadSessions, assignAgent, resolveSession } =
    useAdminSessions(statusFilter || undefined, searchQuery || undefined);

  // Live refresh when any customer creates a session or requests a human handoff.
  useEffect(() => {
    const token = api.getAccessToken();
    if (!token || user?.role !== 'admin') return;

    const ws = new WebSocket(`${WS_BASE_URL}/admin/notifications/?token=${encodeURIComponent(token)}`);
    ws.onmessage = () => {
      loadSessions({ silent: true });
    };
    return () => {
      ws.close();
    };
  }, [user?.role, loadSessions]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearchQuery(searchInput.trim());
  };

  const handleAssignAndOpen = async (sessionId: string) => {
    await assignAgent(sessionId);
    navigate(`/admin/chats/${sessionId}`);
  };

  const waitingCount = sessions.filter((s) => s.status === 'waiting').length;
  const activeCount = sessions.filter((s) => s.status === 'active').length;
  const resolvedCount = sessions.filter((s) => s.status === 'resolved').length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 dark:text-white">Admin Dashboard</h1>
          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
            Monitor support requests, take over AI chats, and resolve tickets.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => loadSessions({ silent: true })}>
          Refresh
        </Button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Waiting for Agent</p>
          <p className="text-2xl font-bold text-yellow-600 dark:text-yellow-400 mt-1">{waitingCount}</p>
        </Card>
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Active</p>
          <p className="text-2xl font-bold text-green-600 dark:text-green-400 mt-1">{activeCount}</p>
        </Card>
        <Card padding="sm">
          <p className="text-xs text-gray-500 dark:text-gray-400">Resolved</p>
          <p className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1">{resolvedCount}</p>
        </Card>
      </div>

      <Card padding="sm">
        <div className="flex flex-col md:flex-row gap-3 md:items-center md:justify-between">
          <div className="flex flex-wrap gap-2">
            {STATUS_FILTERS.map((tab) => (
              <button
                key={tab.value || 'all'}
                type="button"
                onClick={() => setStatusFilter(tab.value)}
                className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  statusFilter === tab.value
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearch} className="flex gap-2 w-full md:w-80">
            <Input
              placeholder="Search user, title, or message..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            <Button type="submit" size="sm" variant="secondary">
              Search
            </Button>
          </form>
        </div>
      </Card>

      {error && (
        <div className="p-3 text-sm text-red-600 bg-red-50 dark:bg-red-900/20 rounded-lg">
          {error}
        </div>
      )}

      <Card padding="none" className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-gray-50 dark:bg-gray-700/50 text-xs uppercase text-gray-500 dark:text-gray-400">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Topic</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Handler</th>
                <th className="px-4 py-3">Updated</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
              {isLoading && sessions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-gray-500">
                    Loading sessions...
                  </td>
                </tr>
              ) : sessions.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-gray-500">
                    No chat sessions match the current filter.
                  </td>
                </tr>
              ) : (
                sessions.map((session) => (
                  <tr key={session.id} className="hover:bg-gray-50 dark:hover:bg-gray-700/30">
                    <td className="px-4 py-3">
                      <div className="font-medium text-gray-900 dark:text-white">{session.user.name}</div>
                      <div className="text-xs text-gray-500">{session.user.email}</div>
                    </td>
                    <td className="px-4 py-3 max-w-xs truncate text-gray-700 dark:text-gray-300">
                      {session.title || 'New Support Chat'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={session.status} />
                    </td>
                    <td className="px-4 py-3">
                      {session.is_ai_handled ? (
                        <Badge variant="info" size="sm">AI</Badge>
                      ) : session.agent ? (
                        <Badge variant="outline" size="sm">{session.agent.name}</Badge>
                      ) : (
                        <Badge variant="warning" size="sm">Unassigned</Badge>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500 whitespace-nowrap">
                      {new Date(session.updated_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-2">
                        {!session.agent && session.status !== 'resolved' && (
                          <Button size="sm" onClick={() => handleAssignAndOpen(session.id)}>
                            Assign to Me
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => navigate(`/admin/chats/${session.id}`)}
                        >
                          Open
                        </Button>
                        {session.status !== 'resolved' && (
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => resolveSession(session.id)}
                          >
                            Resolve
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
