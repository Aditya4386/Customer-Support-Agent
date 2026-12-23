import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Button } from '../Button';

interface MessageInputProps {
  onSend: (content: string) => void;
  onTyping: (isTyping: boolean) => void;
  disabled?: boolean;
  placeholder?: string;
  showHandoff?: boolean;
  onHandoff?: () => void;
  isAiHandled?: boolean;
}

  export const MessageInput = ({
    onSend,
    onTyping,
    disabled = false,
    placeholder = 'Type a message...',
    showHandoff = false,
    onHandoff,
    isAiHandled = false,
  }: MessageInputProps) => {
    const textareaRef = useRef<HTMLTextAreaElement>(null);
    const [content, setContent] = useState('');
    const [height, setHeight] = useState(44);
    const typingTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

    const adjustHeight = useCallback(() => {
      if (textareaRef.current) {
        textareaRef.current.style.height = 'auto';
        const newHeight = Math.min(Math.max(textareaRef.current.scrollHeight, 44), 160);
        setHeight(newHeight);
      }
    }, []);

    useEffect(() => {
      adjustHeight();
    }, [content, adjustHeight]);

    useEffect(() => {
      return () => {
        if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      };
    }, []);

    const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      setContent(e.target.value);
      onTyping(true);
        if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
        typingTimeoutRef.current = setTimeout(() => onTyping(false), 1500);
      };

      const handleSubmit = () => {
        if (content.trim() && !disabled) {
          onSend(content.trim());
          setContent('');
          onTyping(false);
          if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
        }
      };

      const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          handleSubmit();
        }
      };

      return (
        <div className="border-t border-gray-200 dark:border-gray-700 p-4 bg-white dark:bg-gray-800">
          <div className="flex items-end gap-2">
            <textarea
              ref={textareaRef}
              value={content}
              onChange={handleChange}
              onKeyDown={handleKeyDown}
              disabled={disabled}
              placeholder={placeholder}
              rows={1}
              style={{ height: `${height}px` }}
              className="flex-1 px-4 py-2.5 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-gray-100 dark:disabled:bg-gray-800 disabled:cursor-not-allowed resize-none"
            />

            <div className="flex items-center gap-2">
              {showHandoff && isAiHandled && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={onHandoff}
                  disabled={disabled}
                  className="h-11 whitespace-nowrap"
                >
                  Talk to Human
                </Button>
              )}
              <Button
                variant="primary"
                size="sm"
                onClick={handleSubmit}
                disabled={disabled || !content.trim()}
                className="h-11 px-4"
              >
                Send
              </Button>
            </div>
          </div>
            <p className="mt-1.5 text-xs text-gray-400 text-right">
              Enter to send, Shift+Enter for new line
            </p>
        </div>
      );
    };
