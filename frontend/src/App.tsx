import type { ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/layout/Layout';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { WebSocketProvider } from './contexts/WebSocketContext';
import { AdminChat } from './pages/AdminChat';
import { AdminDashboard } from './pages/AdminDashboard';
import { PrivacyPolicy, TermsOfService } from './pages/Legal';
import { Login } from './pages/Login';
import { Register } from './pages/Register';
import { UserChat } from './pages/UserChat';
import { UserDashboard } from './pages/UserDashboard';

  function FullPageLoader() {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900 text-gray-600 dark:text-gray-300 text-sm">
        Loading...
      </div>
    );
  }

  function ProtectedRoute({
    children,
    allowedRole,
  }: {
    children: ReactNode;
    allowedRole?: 'user' | 'admin';
  }) {
    const { user, isAuthenticated, isLoading } = useAuth();

    if (isLoading) return <FullPageLoader />;
    if (!isAuthenticated || !user) return <Navigate to="/login" replace />;

    if (allowedRole && user.role !== allowedRole) {
      return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />;
    }

    return <>{children}</>;
  }

  function PublicRoute({ children }: { children: ReactNode }) {
    const { user, isAuthenticated, isLoading } = useAuth();

    if (isLoading) return <FullPageLoader />;
    if (isAuthenticated && user) {
      return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />;
    }

    return <>{children}</>;
  }

  function RootRedirect() {
    const { user, isAuthenticated, isLoading } = useAuth();
    if (isLoading) return <FullPageLoader />;
    if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
    return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />;
  }

  export default function App() {
    return (
        <BrowserRouter>
          <AuthProvider>
            <WebSocketProvider>
              <Routes>
                <Route path="/" element={<RootRedirect />} />
            <Route path="/privacy" element={<PrivacyPolicy />} />
            <Route path="/terms" element={<TermsOfService />} />

                <Route
                  path="/login"
                  element={
                    <PublicRoute>
                      <Login />
                    </PublicRoute>
                  }
                />
                <Route
                  path="/register"
                  element={
                    <PublicRoute>
                      <Register />
                    </PublicRoute>
                  }
                />

                {/* Customer routes */}
                <Route
                  element={
                    <ProtectedRoute allowedRole="user">
                      <Layout />
                    </ProtectedRoute>
                  }
                >
                  <Route path="/dashboard" element={<UserDashboard />} />
                  <Route path="/chat" element={<UserChat />} />
                  <Route path="/chat/:sessionId" element={<UserChat />} />
                </Route>

              {/* Admin agent routes */}
              <Route
                element={
                  <ProtectedRoute allowedRole="admin">
                    <Layout />
                  </ProtectedRoute>
                }
              >
                <Route path="/admin" element={<AdminDashboard />} />
                <Route path="/admin/chats" element={<AdminChat />} />
                <Route path="/admin/chats/:sessionId" element={<AdminChat />} />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </WebSocketProvider>
        </AuthProvider>
      </BrowserRouter >
  );
  }
