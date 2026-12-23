import { Avatar } from '../Avatar';
import { Badge } from '../Badge';
import type { Message } from '../../types';

interface MessageBubbleProps {
  message: Message;
  currentUserId: string | number;
  showAvatar?: boolean;
  showName?: boolean;
}

  export const MessageBubble = ({
    message,
    currentUserId,
    showAvatar = true,
    showName = true,
  }: MessageBubbleProps) => {
    const isSystem = message.message_type === 'system';
    const isHandoff = message.message_type === 'handoff_request';
    const isAi = message.sender_type === 'ai' || (!message.sender && !isSystem && !isHandoff);
    const isOwn = !!message.sender && String(message.sender.id) === String(currentUserId);
    const senderName =
      message.sender_name || (isAi ? 'VS Code AI Assistant' : message.sender?.name || 'System');
    const isAgent = message.sender_type === 'agent' || message.sender?.role === 'admin';

    if (isSystem) {
      return (
        <div className="flex justify-center my-2">
          <span className="px-3 py-1 text-xs text-gray-500 dark:text-gray-400 bg-gray-100 dark:bg-gray-800 rounded-full">
            {message.content}
          </span>
        </div>
      );
    }

    if (isHandoff) {
      return (
        <div className="flex justify-center my-2">
          <Badge variant="warning" className="flex items-center gap-1.5">
            {message.content || 'Transferring to human agent...'}
          </Badge>
        </div>
      );
    }

    return (
      <div className={`flex gap-3 my-3 ${isOwn ? 'flex-row-reverse' : ''}`}>
        {showAvatar && !isOwn && (
        <Avatar name={isAi ? 'AI' : senderName} size="sm" />
        )}
          {showAvatar && isOwn && <div className="w-8 flex-shrink-0" />}

          <div className={`max-w-[75%] ${isOwn ? 'text-right' : ''}`}>
            {showName && !isOwn && (
              <div className="flex items-center gap-2 mb-1">
                <span className="text-sm font-medium text-gray-900 dark:text-gray-100">
                  {senderName}
                </span>
            {isAi && (
                  <Badge variant="info" size="sm">AI</Badge>
                )}
                {!isAi && isAgent && (
                  <Badge variant="success" size="sm">Agent</Badge>
                )}
              </div>
            )}


            <div
              className={`
            inline-block px-4 py-2.5 rounded-2xl text-left
            ${isOwn
              ? 'bg-blue-600 text-white rounded-tr-sm'
              : isAi
                ? 'bg-white dark:bg-gray-800 border border-blue-200 dark:border-blue-900 text-gray-900 dark:text-gray-100 rounded-tl-sm'
                : 'bg-gray-200 dark:bg-gray-700 text-gray-900 dark:text-gray-100 rounded-tl-sm'
            }
          `}
        >
            <p className="whitespace-pre-wrap text-sm leading-relaxed">
            {message.content}
            {Boolean(message.metadata?.streaming) && (
              <span className="inline-block w-1.5 h-4 ml-1 align-middle bg-blue-500 animate-pulse rounded-sm" />
            )}
          </p>
          </div>

            <div className={`flex items-center gap-2 mt-1 text-xs text-gray-500 dark:text-gray-400 ${isOwn ? 'justify-end' : ''}`}>
              <time dateTime={message.created_at}>
                {new Date(message.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </time>
            </div>
          </div>
        </div>
        );
};
