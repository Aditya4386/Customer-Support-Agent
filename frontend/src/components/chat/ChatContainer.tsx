import { useEffect, useRef } from 'react';
import { MessageBubble } from './MessageBubble';
import { TypingIndicatorComponent } from './TypingIndicator';
import { MessageInput } from './MessageInput';
import type { Message, TypingIndicator, User } from '../../types';

interface ChatContainerProps {
  messages: Message[];
  currentUser: User;
  onSend: (content: string) => void;
  onTyping: (isTyping: boolean) => void;
  onHandoff?: () => void;
  typingUsers: TypingIndicator[];
  isConnected: boolean;
  isLoading?: boolean;
  isAiHandled?: boolean;
  disabled?: boolean;
}

export const ChatContainer = ({
  messages,
  currentUser,
  onSend,
  onTyping,
  onHandoff,
  typingUsers,
  isConnected,
  isLoading = false,
  isAiHandled = false,
  disabled = false,
}: ChatContainerProps) => {
  const messagesEndRef = useRef<HTMLDivElement>(null);

      useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
      }, [messages.length]);

      return (
        <div className="flex flex-col h-full overflow-hidden bg-gray-50 dark:bg-gray-900">
          {!isConnected && (
            <div className="px-4 py-1.5 bg-yellow-100 dark:bg-yellow-900/30 border-b border-yellow-300 dark:border-yellow-700 text-center text-xs text-yellow-800 dark:text-yellow-300">
              Reconnecting live updates... messages will still send.
            </div>
          )}

                <div className="flex-1 overflow-y-auto p-4">
                  {isLoading ? (
                    <div className="flex justify-center py-8 text-sm text-gray-500">Loading messages...</div>
                  ) : messages.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-full text-center text-gray-500 dark:text-gray-400 py-12">
                      <p className="text-base font-medium">Ask any VS Code question to get started</p>
                      <p className="text-sm mt-1">
                        Our Gemini AI assistant replies instantly — or click &quot;Talk to Human&quot; anytime.
                      </p>
                    </div>
                    ): (
                        messages.map((message) => (
                          <MessageBubble
                            key={message.id}
                            message={message}
                            currentUserId={currentUser.id}
                          />
                  ))
        )}

                  <TypingIndicatorComponent users={typingUsers} currentUserId={String(currentUser.id)} />
                  <div ref={messagesEndRef} />
                </div>

                <MessageInput
                  onSend={onSend}
                  onTyping={onTyping}
                  onHandoff={onHandoff}
                  isAiHandled={isAiHandled}
                  disabled={disabled}
                  placeholder={disabled ? 'This chat is resolved' : 'Type a message...'}
                  showHandoff={!!onHandoff}
                />
              </div>
            );
};
