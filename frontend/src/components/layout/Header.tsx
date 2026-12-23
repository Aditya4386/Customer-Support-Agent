import { Avatar } from '../Avatar';
import { Button } from '../Button';
import { useAuth } from '../../contexts/AuthContext';

  interface HeaderProps {
    onMenuClick?: () => void;
  }

  export const Header = ({ onMenuClick }: HeaderProps) => {
    const { user, logout } = useAuth();

    return (
              <header className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 sticky top-0 z-30 h-16 flex items-center justify-between px-4 sm:px-6 lg:px-8">
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={onMenuClick}
                    className="lg:hidden p-2 rounded-lg text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700"
                    aria-label="Toggle navigation"
                  >
                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                    </svg>
                  </button>
                  <span className="text-sm font-medium text-gray-500 dark:text-gray-400">
                    VS Code Customer Support
                  </span>
                </div>

            <div className="flex items-center gap-3">
              <div className="hidden sm:flex items-center gap-2">
                <Avatar
                  name={user?.name || 'User'}
                  size="sm"
                  status={user?.role === 'admin' ? 'online' : undefined}
                />
                <span className="text-sm font-medium text-gray-700 dark:text-gray-200">
                  {user?.name}
                </span>
              </div>
              <Button variant="outline" size="sm" onClick={logout}>
                Logout
              </Button>
            </div>
          </header>
          );
};
