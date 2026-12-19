import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import AppLayout from './layouts/AppLayout';
import SignIn from './pages/SignIn';
import Dashboard from './pages/Dashboard';
import WeatherMonitoring from './pages/WeatherMonitoring';
import SolarPerformance from './pages/SolarPerformance';
import FaultDetection from './pages/FaultDetection';
import AnalyticsReports from './pages/AnalyticsReports';
import SettingsProfile from './pages/SettingsProfile';

function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface text-on-surface-variant text-body-md">
        Checking authentication...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

function AppRoutes() {
  const { isAuthenticated, logout } = useAuth();

  return (
    <Routes>
      <Route
        path="/"
        element={
          isAuthenticated ? (
            <Navigate to="/dashboard" replace />
          ) : (
            <SignIn />
          )
        }
      />

      <Route
        path="/login"
        element={isAuthenticated ? <Navigate to="/dashboard" replace /> : <SignIn />}
      />

      <Route
        element={
          <ProtectedRoute>
            <AppLayout onSignOut={logout} />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/weather" element={<WeatherMonitoring />} />
        <Route path="/solar-performance" element={<SolarPerformance />} />
        <Route path="/faults" element={<FaultDetection />} />
        <Route path="/analytics" element={<AnalyticsReports />} />
        <Route path="/settings" element={<SettingsProfile />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
