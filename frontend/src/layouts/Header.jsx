import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { faultDetectionService } from '../services/api';

export default function Header({ title = 'Dashboard', onToggleMobileNav }) {
  const navigate = useNavigate();
  const [showNotifications, setShowNotifications] = useState(false);
  const [alerts, setAlerts] = useState([]);

  useEffect(() => {
    let active = true;
    faultDetectionService
      .getFaultEvents('all')
      .then((res) => {
        if (!active) return;
        const rows = (res?.anomalies || []).filter(
          (a) => a.status !== 'Resolved' && a.status !== 'Dismissed'
        );
        setAlerts(rows.slice(0, 5));
      })
      .catch(() => {
        if (active) setAlerts([]);
      });
    return () => {
      active = false;
    };
  }, [title]);

  return (
    <header className="fixed top-0 left-0 lg:left-64 right-0 h-16 bg-surface/80 backdrop-blur-xl shadow-[0_1px_8px_rgba(0,0,0,0.04)] z-40 flex items-center justify-between px-space-lg border-b border-surface-container">
      {/* Left side: Hamburger button (mobile) + Page Title */}
      <div className="flex items-center gap-space-md">
        <button
          onClick={onToggleMobileNav}
          className="lg:hidden p-space-xs text-on-surface-variant hover:text-on-surface transition-colors"
          aria-label="Open navigation menu"
        >
          <span className="material-symbols-outlined text-[24px]">menu</span>
        </button>
        <span className="text-headline-sm font-headline-sm text-on-surface truncate">
          {title}
        </span>
      </div>

      {/* Right side: Weather Pill, Date, Notification Icon, User Profile */}
      <div className="flex items-center gap-space-md sm:gap-space-lg">
        {/* Weather Pill */}
        <div className="hidden sm:flex items-center gap-space-xs bg-secondary-container px-space-md py-space-xs rounded-full text-on-secondary-container text-label-md">
          <span className="material-symbols-outlined text-[16px]">wb_sunny</span>
          <span>{title === 'Weather Monitoring' ? 'Open-Meteo Live' : 'Demo: 28°C, Clear'}</span>
        </div>

        {/* Date Display */}
        <span className="hidden md:inline-block text-body-md text-on-surface-variant">
          {title === 'Weather Monitoring' ? 'UTC Observation' : 'Demo: Oct 24, 2024'}
        </span>

        {/* Notifications Button wired to real MySQL fault alerts */}
        <div className="relative">
          <button
            onClick={() => setShowNotifications(!showNotifications)}
            className="relative p-space-xs text-on-surface-variant hover:text-on-surface transition-colors rounded-lg focus:outline-none focus:ring-2 focus:ring-primary/20 cursor-pointer"
            aria-label="Notifications"
          >
            <span className="material-symbols-outlined text-[22px]">notifications</span>
            {alerts.length > 0 && (
              <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-error"></span>
            )}
          </button>

          {showNotifications && (
            <div className="absolute right-0 mt-2 w-80 bg-surface-container-lowest rounded-xl shadow-xl border border-surface-container-high p-space-md z-50">
              <div className="flex items-center justify-between pb-2 border-b border-surface-container-high mb-2">
                <span className="text-label-lg font-headline-sm text-on-surface">
                  Fault Alerts ({alerts.length})
                </span>
                <button
                  onClick={() => {
                    setShowNotifications(false);
                    navigate('/faults');
                  }}
                  className="text-label-sm text-primary cursor-pointer hover:underline"
                >
                  View all
                </button>
              </div>
              {alerts.length === 0 ? (
                <p className="text-body-sm text-on-surface-variant py-3 text-center">
                  No active fault alerts.
                </p>
              ) : (
                <div className="space-y-2 text-body-sm">
                  {alerts.map((alert) => (
                    <div
                      key={alert.id}
                      className="p-2 rounded-lg bg-surface-container-low hover:bg-surface-container transition-colors cursor-pointer"
                      onClick={() => {
                        setShowNotifications(false);
                        navigate('/faults');
                      }}
                    >
                      <div
                        className={`flex items-center gap-1.5 font-medium text-xs ${
                          alert.severity === 'critical' ? 'text-error' : 'text-primary'
                        }`}
                      >
                        <span className="material-symbols-outlined text-[14px]">
                          {alert.severity === 'critical' ? 'error' : 'warning'}
                        </span>
                        {alert.fault_category || alert.severity}
                      </div>
                      <p className="text-on-surface-variant text-xs mt-0.5 line-clamp-2">
                        {alert.description || alert.issue}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Profile Avatar (Navigates to Settings & Profile) */}
        <button
          onClick={() => navigate('/settings')}
          className="w-8 h-8 rounded-full bg-primary overflow-hidden flex items-center justify-center text-on-primary hover:opacity-90 transition-opacity focus:outline-none focus:ring-2 focus:ring-primary ring-offset-2 ring-offset-surface cursor-pointer"
          title="Settings & Profile"
        >
          <img
            src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=256&q=80"
            alt="Operator profile"
            className="w-full h-full object-cover"
          />
        </button>
      </div>
    </header>
  );
}
