import { Avatar } from '../Avatar';
import { Badge, StatusBadge } from '../Badge';
import type { ChatSession, User } from '../../types';

interface SessionListProps {
  sessions: ChatSession[];
  currentUser: User;
  onSelect: (session: ChatSession) => void;
  selectedSessionId?: string;
  isLoading?: boolean;
  emptyMessage?: string;
  showAgent?: boolean;
  titleOnly?: boolean;
}

export const SessionList = ({
  sessions,
  currentUser,
  onSelect,
  selectedSessionId,
  isLoading = false,
  emptyMessage = 'No conversations yet',
  showAgent = false,
  titleOnly = false,
}: SessionListProps) => {
  if (isLoading) {
    return (
      <div className="space-y-2 p-2">
        {[1, 2, 3].map((i) => (
          <div
            key={i}
            className={`${titleOnly ? 'h-10' : 'h-16'} bg-gray-200 dark:bg-gray-700 rounded-lg animate-pulse`}
          />
        ))}
      </div>
    );
  }

  if (sessions.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 px-4 text-center text-gray-500 dark:text-gray-400">
        <p className="text-sm font-medium">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <div className="space-y-1 overflow-y-auto">
      {sessions.map((session) => {
        const isCustomerView = String(session.user.id) === String(currentUser.id);
        const displayName = isCustomerView
          ? session.title || 'New Support Chat'
          : session.user.name || session.user.email;
        const isSelected = session.id === selectedSessionId;
        const lastMessage = session.last_message;

        if (titleOnly) {
          return (
            <button
              key={session.id}
              type="button"
              onClick={() => onSelect(session)}
              title={displayName}
              className={`
                w-full px-3 py-2.5 rounded-lg text-left text-sm truncate transition-colors
                ${isSelected
                  ? 'bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-200 font-medium border border-blue-200 dark:border-blue-800'
                  : 'text-gray-700 dark:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700/60 border border-transparent'
                }
              `}
            >
              {displayName}
            </button>
          );
        }

        return (
          <button
            key={session.id}
            type="button"
            onClick={() => onSelect(session)}
            className={`
              w-full flex items-center gap-3 p-3 rounded-lg transition-colors text-left
              ${isSelected
                ? 'bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800'
                : 'hover:bg-gray-100 dark:hover:bg-gray-800 border border-transparent'
              }
            `}
          >
            <Avatar
              name={isCustomerView ? (session.agent?.name || 'AI') : displayName}
              size="md"
              status={!isCustomerView ? undefined : session.agent?.is_online ? 'online' : undefined}
            />

            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-sm font-medium truncate text-gray-900 dark:text-gray-100">
                  {displayName}
                </h4>
                <span className="text-xs text-gray-400 whitespace-nowrap">
                  {lastMessage
                    ? new Date(lastMessage.created_at).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })
                    : ''}
                </span>
              </div>

              <div className="flex items-center gap-1.5 mt-1 flex-wrap">
                <StatusBadge status={session.status} />
                {session.is_ai_handled && (
                  <Badge variant="info" size="sm">AI</Badge>
                )}
                {showAgent && session.agent && (
                  <Badge variant="outline" size="sm">{session.agent.name}</Badge>
                )}
              </div>

              {lastMessage && (
                <p className="mt-1 text-xs text-gray-500 dark:text-gray-400 truncate">
                  {lastMessage.sender_type === 'ai' ? 'AI: ' : ''}
                  {lastMessage.content}
                </p>
              )}
            </div>
          </button>
        );
      })}
    </div>
  );
};
