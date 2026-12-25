import React, { useState } from 'react';
import { Link, Outlet } from 'react-router-dom';
import { Header } from './Header';
import { Sidebar } from './Sidebar';

interface LayoutProps {
  showSidebar?: boolean;
}

export const Layout = ({ showSidebar = true }: LayoutProps) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex">
      {showSidebar && (
        <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <Header onMenuClick={() => setSidebarOpen((prev) => !prev)} />

        <main className="flex-1 overflow-auto">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
            <Outlet />
          </div>
        </main>

        <footer className="border-t border-gray-200 dark:border-gray-700 py-3 px-6 text-center text-xs text-gray-500 dark:text-gray-400">
          <Link to="/privacy" className="hover:underline">Privacy Policy</Link>
          <span className="mx-2">·</span>
          <Link to="/terms" className="hover:underline">Terms of Service</Link>
        </footer>
      </div>
    </div>
  );
};

export const AuthLayout = ({ children }: { children: React.ReactNode }) => {
  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900 flex flex-col items-center justify-center p-4 gap-4">
      <div className="w-full max-w-md">{children}</div>
      <div className="text-xs text-gray-500 dark:text-gray-400">
        <Link to="/privacy" className="hover:underline">Privacy Policy</Link>
        <span className="mx-2">·</span>
        <Link to="/terms" className="hover:underline">Terms of Service</Link>
      </div>
    </div>
  );
};
