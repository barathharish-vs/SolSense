import React, { useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';
import Header from './Header';
import { listenForegroundMessages } from '../services/messaging';

const routeTitles = {
  '/': 'Dashboard',
  '/weather': 'Weather Monitoring',
  '/solar-performance': 'Solar Performance',
  '/faults': 'Fault Detection',
  '/analytics': 'Analytics & Reports',
  '/settings': 'Settings & Profile',
};

export default function AppLayout({ children, onSignOut }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const location = useLocation();

  useEffect(() => {
    let unsubscribe = () => {};
    let mounted = true;

    listenForegroundMessages((payload) => {
      const title = payload?.notification?.title || payload?.data?.title || 'SolSense Notification';
      const body = payload?.notification?.body || payload?.data?.body || 'New alert received.';
      if (mounted) {
        setToast({ title, body, id: Date.now() });
        setTimeout(() => {
          if (mounted) setToast(null);
        }, 6000);
      }
      if (typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted') {
        try {
          new Notification(title, { body });
        } catch {
          // Ignore native notification errors; in-app toast already displayed
        }
      }
    }).then((unsub) => {
      if (mounted && typeof unsub === 'function') {
        unsubscribe = unsub;
      } else if (typeof unsub === 'function') {
        unsub();
      }
    });

    return () => {
      mounted = false;
      unsubscribe();
    };
  }, []);

  const currentTitle = routeTitles[location.pathname] || 'Dashboard';

  return (
    <div className="min-h-screen bg-surface font-body-md text-on-surface">
      {/* Desktop Fixed Sidebar (w-64) */}
      <div className="hidden lg:block fixed left-0 top-0 bottom-0 w-64 z-50">
        <Sidebar onSignOut={onSignOut} />
      </div>

      {/* Mobile Drawer Backdrop & Sidebar */}
      {mobileNavOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/40 backdrop-blur-sm z-50 transition-opacity"
          onClick={() => setMobileNavOpen(false)}
        >
          <div
            className="w-64 h-full bg-surface-container-low shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <Sidebar onCloseMobile={() => setMobileNavOpen(false)} onSignOut={onSignOut} />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="lg:pl-64 min-h-screen flex flex-col">
        {/* Top Fixed Header */}
        <Header
          title={currentTitle}
          onToggleMobileNav={() => setMobileNavOpen(!mobileNavOpen)}
        />

        {/* Page Content Viewport */}
        <main className="relative pt-16 flex-1 bg-surface p-space-md sm:p-space-lg">
          {/* Data Source Banner indicator */}
          {location.pathname === '/weather' ? (
            <div className="mb-4 px-3 py-1.5 rounded-lg bg-secondary-fixed/50 border border-primary/15 flex items-center justify-between text-xs text-on-surface">
              <span className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[15px] text-primary">cloud_done</span>
                <span><strong>Live Weather Mode:</strong> Displaying Open-Meteo observations stored in MySQL.</span>
              </span>
            </div>
          ) : location.pathname === '/faults' ? (
            <div className="mb-4 px-3 py-1.5 rounded-lg bg-secondary-fixed/50 border border-primary/15 flex items-center justify-between text-xs text-on-surface">
              <span className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[15px] text-primary">database</span>
                <span><strong>MySQL Alert Mode:</strong> Displaying persistent fault alerts evaluated from real prediction deviations.</span>
              </span>
            </div>
          ) : (
            <div className="mb-4 px-3 py-1.5 rounded-lg bg-surface-container border border-surface-container-high flex items-center justify-between text-xs text-on-surface-variant">
              <span className="flex items-center gap-1.5">
                <span className="material-symbols-outlined text-[15px] text-tertiary">info</span>
                <span><strong>Demonstration Mode:</strong> UI displaying realistic sample telemetry data. Real Python/Flask backend and hardware connections will link via the API service layer.</span>
              </span>
            </div>
          )}

          {children || <Outlet />}
        </main>
      </div>

      {/* Foreground FCM Notification Toast */}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed top-20 right-4 z-[60] max-w-sm bg-primary text-on-primary rounded-xl shadow-2xl border border-white/15 p-space-md flex items-start gap-3"
        >
          <span className="material-symbols-outlined text-[20px] shrink-0 mt-0.5">notifications_active</span>
          <div className="min-w-0 flex-1">
            <div className="text-label-lg font-bold truncate">{toast.title}</div>
            <p className="text-body-sm opacity-90 mt-0.5">{toast.body}</p>
          </div>
          <button
            type="button"
            onClick={() => setToast(null)}
            aria-label="Dismiss notification"
            className="opacity-75 hover:opacity-100 cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]">close</span>
          </button>
        </div>
      )}
    </div>
  );
}
