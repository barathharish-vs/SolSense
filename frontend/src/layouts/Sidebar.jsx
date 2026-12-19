import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';

const navItems = [
  { path: '/dashboard', label: 'Dashboard', icon: 'dashboard' },
  { path: '/weather', label: 'Weather Monitoring', icon: 'sunny' },
  { path: '/solar-performance', label: 'Solar Performance', icon: 'solar_power' },
  { path: '/faults', label: 'Fault Detection', icon: 'bolt' },
  { path: '/analytics', label: 'Analytics & Reports', icon: 'bar_chart' },
  { path: '/settings', label: 'Settings', icon: 'settings' },
];

export default function Sidebar({ onCloseMobile, onSignOut }) {
  const location = useLocation();
  const isLiveWeatherRoute = location.pathname === '/weather';
  const isLiveFaultsRoute = location.pathname === '/faults';

  return (
    <aside className="h-full w-64 bg-[#14213D] text-white flex flex-col pt-space-xl pb-space-xl border-r border-[#1E3056]">
      {/* Brand Logo Header */}
      <div className="px-space-lg mb-space-xl flex items-center justify-between">
        <NavLink to="/dashboard" className="flex items-center gap-space-md" onClick={onCloseMobile}>
          <div className="w-8 h-8 rounded-xl bg-[#FFB020] flex items-center justify-center text-[#14213D]">
            <span className="material-symbols-outlined text-[20px] fill-1">solar_power</span>
          </div>
          <span className="text-headline-sm font-headline-sm tracking-tight uppercase text-white">
            SolSense
          </span>
        </NavLink>
        {onCloseMobile && (
          <button
            onClick={onCloseMobile}
            className="lg:hidden p-1 text-white/70 hover:text-white rounded-lg"
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        )}
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 px-space-md space-y-space-xs">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.path === '/dashboard'}
            onClick={onCloseMobile}
            className={({ isActive }) =>
              `flex items-center px-space-md py-space-md rounded-xl transition-all ${
                isActive
                  ? 'bg-[#FFB020] text-[#14213D] font-bold shadow-sm'
                  : 'text-white/80 hover:bg-white/10 hover:text-white'
              }`
            }
          >
            <span className="material-symbols-outlined mr-space-md text-[20px]">
              {item.icon}
            </span>
            <span className="text-body-md">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Footer / Demo indicator & Sign Out */}
      <div className="px-space-lg pt-space-md border-t border-white/10 space-y-space-sm">
        <div className="bg-white/10 p-2.5 rounded-xl">
          <div className="flex items-center gap-1.5 text-label-sm font-medium text-[#FFB020] mb-1">
            <span className="w-2 h-2 rounded-full bg-[#FFB020] animate-pulse"></span>
            {isLiveWeatherRoute
              ? 'Live Weather Mode'
              : isLiveFaultsRoute
              ? 'MySQL Alert Mode'
              : 'Demo Telemetry Mode'}
          </div>
          <p className="text-[11px] text-white/70 leading-tight">
            {isLiveWeatherRoute
              ? 'Open-Meteo observations stored in MySQL.'
              : isLiveFaultsRoute
              ? 'Persistent fault alerts from MySQL.'
              : 'Simulated solar array data for frontend review.'}
          </p>
        </div>

        {onSignOut && (
          <button
            onClick={onSignOut}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-label-md text-white/80 hover:text-white hover:bg-white/10 transition-all"
          >
            <span className="material-symbols-outlined text-[18px]">logout</span>
            <span>Sign Out</span>
          </button>
        )}
      </div>
    </aside>
  );
}
