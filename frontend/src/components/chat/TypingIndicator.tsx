import type { TypingIndicator } from '../../types';

interface TypingIndicatorProps {
  users: TypingIndicator[];
  currentUserId: string | number;
}

export const TypingIndicatorComponent = ({ users, currentUserId }: TypingIndicatorProps) => {
  const filteredUsers = users.filter(
    (u) => String(u.user_id) !== String(currentUserId) && u.is_typing
  );

  if (filteredUsers.length === 0) return null;

  const text =
    filteredUsers.length === 1
      ? `${filteredUsers[0].user_name} is typing...`
      : `${filteredUsers.length} people are typing...`;

  return (
      <div className="flex items-center gap-2 px-4 py-2 text-sm text-gray-500 dark:text-gray-400">
        <div className="flex gap-1">
          <span className="w-1.5 h-1.5 bg-current rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
          <span className="w-1.5 h-1.5 bg-current rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
          <span className="w-1.5 h-1.5 bg-current rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
        </div>
        <span>{text}</span>
      </div>
      );
};
