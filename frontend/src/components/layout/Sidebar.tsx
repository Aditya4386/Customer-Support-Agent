import { NavLink } from 'react-router-dom';
import { Avatar } from '../Avatar';
import { useAuth } from '../../contexts/AuthContext';

interface SidebarProps {
  isOpen: boolean;
  onClose: () => void;
}

export const Sidebar = ({ isOpen, onClose }: SidebarProps) => {
  const { user } = useAuth();

  const navLinks =
    user?.role === 'admin'
      ? [
        { path: '/admin', label: 'Dashboard', end: true },
        { path: '/admin/chats', label: 'Active Chats', end: false },
      ]
      : [
        { path: '/dashboard', label: 'Dashboard', end: true },
        { path: '/chat', label: 'Chat', end: false },
      ];

  return (
    <>
      {isOpen && (
          <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}

        <aside
          className={`
          fixed lg:static inset-y-0 left-0 z-50 w-60 bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700
          transform transition-transform duration-200 ease-in-out lg:translate-x-0
          ${isOpen ? 'translate-x-0' : '-translate-x-full'}
        `}
        >
          <div className="flex flex-col h-full">
                <div className="flex items-center gap-3 px-4 h-16 border-b border-gray-200 dark:border-gray-700">
                  <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center text-white font-bold text-sm">
                    SH
                  </div>
                  <div>
                    <h1 className="text-base font-bold text-gray-900 dark:text-white leading-tight">
                      SupportHub
                    </h1>
                    <p className="text-xs text-gray-500 dark:text-gray-400 capitalize">
                      {user?.role === 'admin' ? 'Support Agent' : 'Customer'}
                    </p>
                  </div>
                </div>

                  <nav className="flex-1 p-3 space-y-1">
                    {navLinks.map((link) => (
                      <NavLink
                        key={link.path}
                        to={link.path}
                        end={link.end}
                        onClick={onClose}
                        className={({ isActive }) => `
                  flex items-center px-3 py-2.5 rounded-lg text-sm font-medium transition-colors
                  ${isActive
                            ? 'bg-blue-50 dark:bg-blue-900/30 text-blue-700 dark:text-blue-300'
                            : 'text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-100 hover:bg-gray-100 dark:hover:bg-gray-700'
                          }
                `}
                      >
                        {link.label}
                      </NavLink>
                    ))}
                  </nav>

                  <div className="p-4 border-t border-gray-200 dark:border-gray-700">
                    <div className="flex items-center gap-3">
                      <Avatar
                        name={user?.name || 'User'}
                        size="sm"
                        status={user?.role === 'admin' ? 'online' : undefined}
                      />
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium text-gray-900 dark:text-white truncate">
                          {user?.name}
                        </p>
                        <p className="text-xs text-gray-500 dark:text-gray-400 truncate">
                          {user?.email}
                        </p>
                      </div>
                    </div>
                  </div>
              </div>
            </aside>
          </>
          );
};
