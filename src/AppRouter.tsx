import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth/AuthContext'
import {
  AuthLoading,
  ForgotPasswordPage,
  LoginPage,
  RegisterPage,
  ResetPasswordPage,
} from './auth/AuthPages'
import DashboardPage from './App'
import { WorkspacePage, NotFoundPage } from './pages/WorkspacePage'

function ProtectedRoutes() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <AuthLoading />
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname)}`} replace />
  return <Outlet />
}

function RoutedApp() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/verify-email" element={<Navigate to="/login" replace />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route element={<ProtectedRoutes />}>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/transactions" element={<WorkspacePage page="transactions" />} />
        <Route path="/budgets" element={<WorkspacePage page="budgets" />} />
        <Route path="/savings-goals" element={<WorkspacePage page="savings-goals" />} />
        <Route path="/trips" element={<WorkspacePage page="trips" />} />
        <Route path="/trips/create" element={<WorkspacePage page="trip-create" />} />
        <Route path="/trips/:tripId" element={<WorkspacePage page="trip-detail" />} />
        <Route path="/travel-planner" element={<WorkspacePage page="travel-planner" />} />
        <Route path="/receipts" element={<WorkspacePage page="receipts" />} />
        <Route path="/ai-assistant" element={<WorkspacePage page="ai-assistant" />} />
        <Route path="/reports" element={<WorkspacePage page="reports" />} />
        <Route path="/notifications" element={<WorkspacePage page="notifications" />} />
        <Route path="/profile" element={<WorkspacePage page="profile" />} />
        <Route path="/settings" element={<WorkspacePage page="settings" />} />
        <Route path="/help" element={<WorkspacePage page="help" />} />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}

export default function AppRouter() {
  return <AuthProvider><RoutedApp /></AuthProvider>
}
