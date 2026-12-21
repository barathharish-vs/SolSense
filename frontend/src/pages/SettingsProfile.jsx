import React, { useEffect, useState, useCallback } from 'react';
import { profileService } from '../services/api';
import { useAuth } from '../context/AuthContext';
import {
  enableBrowserNotifications,
  disableBrowserNotifications,
  getBrowserNotificationStatus,
  sendTestBrowserNotification,
} from '../services/messaging';

const EMPTY_FORM = {
  user_name: '',
  email: '',
  role: '',
  permissions: '',
  two_factor_enabled: false,
  critical_voltage_drop: 15,
  inverter_temp_alert: 65,
  email_alerts: true,
  sms_alerts: false,
  daily_report_summary: true,
};

export default function SettingsProfile() {
  const { user, getIdToken } = useAuth();
  const [form, setForm] = useState(EMPTY_FORM);
  const [initialForm, setInitialForm] = useState(EMPTY_FORM);
  const [plantDetails, setPlantDetails] = useState(null);
  const [dataSource, setDataSource] = useState('loading');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [saveMessage, setSaveMessage] = useState(null);
  const [pushState, setPushState] = useState({ status: 'idle', message: '' });
  const [testingPush, setTestingPush] = useState(false);

  const handleSendTestPush = async () => {
    setTestingPush(true);
    setPushState((prev) => ({ ...prev, message: '' }));
    const res = await sendTestBrowserNotification();
    setPushState((prev) => ({
      ...prev,
      message: res.message,
      testError: res.status !== 'success',
    }));
    setTestingPush(false);
  };

  useEffect(() => {
    getBrowserNotificationStatus()
      .then((res) => {
        if (res?.enabled) {
          setPushState({ status: 'enabled', message: '' });
        }
      })
      .catch(() => {});
  }, []);

  const handleTogglePush = async () => {
    if (pushState.status === 'enabled') {
      setPushState({ status: 'enabling', message: '' });
      const res = await disableBrowserNotifications();
      if (res.status === 'disabled') {
        setPushState({ status: 'idle', message: res.message });
      } else {
        setPushState({ status: 'enabled', message: res.message || 'Failed to disable notifications.' });
      }
      return;
    }

    setPushState({ status: 'enabling', message: '' });
    const res = await enableBrowserNotifications('Web Browser');
    if (res.status === 'enabled') {
      setPushState({ status: 'enabled', message: 'Browser push notifications enabled for this device.' });
    } else if (res.status === 'denied') {
      setPushState({ status: 'denied', message: res.message || 'Permission denied by browser.' });
    } else if (res.status === 'unsupported') {
      setPushState({ status: 'unsupported', message: res.message || 'Browser does not support push notifications.' });
    } else {
      setPushState({ status: 'error', message: res.message || 'Registration failed.' });
    }
  };

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const token = await getIdToken();
      const res = await profileService.getUserProfile(token);
      const prof = res.profile || res.user_profile || res.settings || {};
      const thr = res.thresholds || {};
      const notif = res.notifications || {};
      const isMySql = res.data_source === 'mysql_database';
      const loaded = {
        user_name: isMySql
          ? prof.name || prof.user_name || user?.displayName || ''
          : user?.displayName || prof.name || prof.user_name || '',
        email: user?.email || prof.email || '',
        role: prof.role || 'Plant Operator',
        permissions: prof.permissions || 'Standard Access',
        two_factor_enabled: Boolean(prof.two_factor_enabled),
        critical_voltage_drop: Number(thr.critical_voltage_drop ?? prof.critical_voltage_drop ?? 15),
        inverter_temp_alert: Number(thr.inverter_temp_alert ?? prof.inverter_temp_alert ?? 65),
        email_alerts: Boolean(notif.email_alerts ?? prof.email_alerts ?? true),
        sms_alerts: Boolean(notif.sms_alerts ?? prof.sms_alerts ?? false),
        daily_report_summary: Boolean(notif.daily_report_summary ?? prof.daily_report_summary ?? true),
      };
      setForm(loaded);
      setInitialForm(loaded);
      setPlantDetails(res.plant_details || null);
      setDataSource(res.data_source || 'mysql_database');
    } catch (err) {
      setError(err.message || 'Failed to load settings.');
    } finally {
      setLoading(false);
    }
  }, [user, getIdToken]);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    setSaveMessage(null);
    try {
      const token = await getIdToken();
      const payload = user?.email ? { ...form, email: user.email } : form;
      const res = await profileService.updateProfile(payload, token);
      setSaveMessage('Settings saved to MySQL database.');
      setDataSource(res.data_source || 'mysql_database');
      setInitialForm(payload);
      setTimeout(() => setSaveMessage(null), 4000);
    } catch (err) {
      setError(err.message || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleDiscard = () => {
    setForm(initialForm);
    setSaveMessage(null);
    setError(null);
  };

  return (
    <div className="flex flex-col w-full pb-16 space-y-space-xl">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-space-md">
        <div>
          <span className="text-label-md text-primary tracking-widest uppercase mb-space-xs block">
            {dataSource === 'mysql_database' ? 'MySQL Database' : 'Demo Fallback'} • Configuration &amp; Profile
          </span>
          <h1 className="text-headline-lg font-headline-lg text-on-surface">Settings &amp; Profile</h1>
        </div>
        <div className="flex items-center gap-space-md">
          <button
            onClick={handleDiscard}
            disabled={loading || saving}
            className="px-space-md py-space-sm rounded-xl bg-surface-container-high text-on-surface text-label-md hover:bg-surface-container-highest transition-all cursor-pointer disabled:opacity-50"
          >
            Discard Changes
          </button>
          <button
            onClick={handleSave}
            disabled={loading || saving}
            className="px-space-lg py-space-sm rounded-xl bg-primary text-on-primary text-label-md hover:bg-surface-tint shadow-sm transition-all flex items-center gap-space-xs cursor-pointer disabled:opacity-50"
          >
            <span className="material-symbols-outlined text-[18px]">save</span>
            <span>{saving ? 'Saving...' : 'Save All Changes'}</span>
          </button>
        </div>
      </div>

      {/* Firebase status notice */}
      <div className="p-space-md bg-surface-container-low rounded-xl border border-surface-container-high text-body-sm text-on-surface-variant">
        <strong className="text-on-surface">Authentication &amp; Push Notifications:</strong>{' '}
        Firebase Auth and Cloud Messaging (FCM) require project credentials (<code>FIREBASE_CREDENTIALS_PATH</code> and <code>VITE_FIREBASE_*</code>).
        Profile, alert thresholds, and notification preferences below are persisted directly in MySQL.
      </div>

      {saveMessage && (
        <div className="p-space-md bg-secondary-fixed text-on-secondary-fixed rounded-xl flex items-center gap-2 border border-primary/20">
          <span className="material-symbols-outlined text-primary text-[20px]">check_circle</span>
          <span className="text-body-md font-medium">{saveMessage}</span>
        </div>
      )}

      {error && (
        <div className="p-space-md bg-error-container/30 text-error rounded-xl border border-error/30 flex items-center justify-between gap-4">
          <span>{error}</span>
          <button
            onClick={loadSettings}
            className="px-space-md py-1 rounded-lg bg-primary text-on-primary text-label-sm cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="bg-surface-container-lowest p-space-xl rounded-xl border border-surface-container-low text-center text-body-md text-on-surface-variant">
          Loading settings from MySQL...
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-space-lg">
          {/* Profile */}
          <div className="bg-surface-container-low rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60 flex flex-col gap-space-md">
            <div className="flex items-center justify-between">
              <h2 className="text-headline-sm font-headline-sm text-on-surface">User Profile</h2>
              <span className="px-space-sm py-space-xs rounded-full bg-secondary-container text-on-secondary-container text-label-sm font-medium">
                Active
              </span>
            </div>

            <div className="flex items-center gap-space-md my-space-xs">
              <div className="relative w-16 h-16 rounded-full overflow-hidden bg-primary flex items-center justify-center text-on-primary text-headline-md font-headline-md shadow-inner border border-primary-container shrink-0">
                <img
                  className="w-full h-full object-cover"
                  alt={form.user_name || 'Operator'}
                  src="https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=256&q=80"
                />
              </div>
              <div className="flex flex-col min-w-0">
                <span className="text-body-lg font-headline-sm text-on-surface truncate">
                  {form.user_name || user?.displayName || 'Operator'}
                </span>
                <span className="text-body-sm text-on-surface-variant truncate">
                  {user?.email || form.email || form.role}
                </span>
              </div>
            </div>

            <div className="flex flex-col gap-space-sm">
              <label className="text-label-md text-on-surface-variant font-medium">Full Name</label>
              <input
                className="bg-surface px-space-md py-space-sm rounded-xl text-on-surface text-body-md border border-surface-container-high"
                type="text"
                value={form.user_name}
                onChange={(e) => setForm({ ...form, user_name: e.target.value })}
              />
            </div>

            <div className="flex flex-col gap-space-sm">
              <label className="text-label-md text-on-surface-variant font-medium">
                Email Address {user?.email ? '(Managed by Firebase Auth)' : ''}
              </label>
              <input
                className={`px-space-md py-space-sm rounded-xl text-body-md border border-surface-container-high ${
                  user?.email
                    ? 'bg-surface-container text-on-surface-variant cursor-not-allowed'
                    : 'bg-surface text-on-surface'
                }`}
                type="email"
                readOnly={Boolean(user?.email)}
                disabled={Boolean(user?.email)}
                value={user?.email || form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>

            <div className="flex flex-col gap-space-sm">
              <label className="text-label-md text-on-surface-variant font-medium">Role</label>
              <input
                className="bg-surface-container px-space-md py-space-sm rounded-xl text-on-surface-variant text-body-md border border-surface-container-high cursor-not-allowed"
                type="text"
                disabled
                value={form.role}
              />
            </div>

            <div className="flex items-center justify-between pt-space-sm border-t border-surface-container">
              <span className="text-body-md text-on-surface">Two-Factor Authentication</span>
              <input
                type="checkbox"
                checked={form.two_factor_enabled}
                onChange={(e) => setForm({ ...form, two_factor_enabled: e.target.checked })}
                className="w-4 h-4 rounded text-primary"
              />
            </div>
          </div>

          {/* Installation Details + Thresholds + Notifications */}
          <div className="lg:col-span-2 flex flex-col gap-space-lg">
            {plantDetails && (
              <div className="bg-surface-container-low rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60 flex flex-col gap-space-md">
                <div className="flex items-center justify-between">
                  <h2 className="text-headline-sm font-headline-sm text-on-surface">Installation Details</h2>
                  <span className="text-label-sm text-primary font-medium flex items-center gap-1">
                    <span className="material-symbols-outlined text-[16px]">verified</span>
                    System Spec
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-space-md pt-space-xs">
                  <div className="bg-surface p-space-md rounded-xl border border-surface-container-high">
                    <span className="text-label-sm text-on-surface-variant block">Plant Name &amp; Capacity</span>
                    <span className="text-body-lg font-headline-sm text-on-surface mt-1 block">
                      {plantDetails.name} — {plantDetails.capacity}
                    </span>
                    <span className="text-body-sm text-on-surface-variant">{plantDetails.type}</span>
                  </div>
                  <div className="bg-surface p-space-md rounded-xl border border-surface-container-high">
                    <span className="text-label-sm text-on-surface-variant block">PV Module Array</span>
                    <span className="text-body-lg font-headline-sm text-on-surface mt-1 block">
                      {plantDetails.panels}
                    </span>
                    <span className="text-body-sm text-on-surface-variant">{plantDetails.location}</span>
                  </div>
                  <div className="bg-surface p-space-md rounded-xl border border-surface-container-high">
                    <span className="text-label-sm text-on-surface-variant block">Inverter Fleet</span>
                    <span className="text-body-lg font-headline-sm text-on-surface mt-1 block">
                      {plantDetails.inverters}
                    </span>
                    <span className="text-body-sm text-on-surface-variant">Grid Tie: {plantDetails.grid_tie_date}</span>
                  </div>
                  <div className="bg-surface p-space-md rounded-xl border border-surface-container-high">
                    <span className="text-label-sm text-on-surface-variant block">Equipment Warranty</span>
                    <span className="text-body-lg font-headline-sm text-on-surface mt-1 block text-primary">
                      {plantDetails.warranty_status}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* Thresholds */}
            <div className="bg-surface-container-low rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60 flex flex-col gap-space-md">
              <h2 className="text-headline-sm font-headline-sm text-on-surface">Alert Thresholds</h2>

              <div>
                <div className="flex justify-between text-body-md mb-1 font-medium">
                  <span className="text-on-surface">Critical Voltage Drop</span>
                  <span className="text-primary font-bold">{form.critical_voltage_drop}%</span>
                </div>
                <input
                  type="range"
                  min="5"
                  max="30"
                  value={form.critical_voltage_drop}
                  onChange={(e) => setForm({ ...form, critical_voltage_drop: Number(e.target.value) })}
                  className="w-full accent-primary cursor-pointer"
                />
              </div>

              <div>
                <div className="flex justify-between text-body-md mb-1 font-medium">
                  <span className="text-on-surface">Inverter Overheating Warning</span>
                  <span className="text-primary font-bold">{form.inverter_temp_alert}°C</span>
                </div>
                <input
                  type="range"
                  min="45"
                  max="85"
                  value={form.inverter_temp_alert}
                  onChange={(e) => setForm({ ...form, inverter_temp_alert: Number(e.target.value) })}
                  className="w-full accent-primary cursor-pointer"
                />
              </div>
            </div>

            {/* Notifications */}
            <div className="bg-surface-container-low rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60 flex flex-col gap-space-md">
              <h2 className="text-headline-sm font-headline-sm text-on-surface">Notification Channels</h2>
              <div className="divide-y divide-surface-container">
                {[
                  { key: 'email_alerts', label: 'Email Alerts (Critical Anomalies)' },
                  { key: 'sms_alerts', label: 'SMS Urgent Dispatch' },
                  { key: 'daily_report_summary', label: 'Daily Summary Digest' },
                ].map(({ key, label }) => (
                  <div key={key} className="flex items-center justify-between gap-3 py-3">
                    <div>
                      <span className="text-body-md font-medium text-on-surface block">{label}</span>
                      <span className="text-body-sm text-on-surface-variant">
                        Status: <strong className="text-on-surface">{form[key] ? 'ON' : 'OFF'}</strong>
                      </span>
                    </div>
                    <label className="relative inline-flex items-center cursor-pointer shrink-0">
                      <input
                        type="checkbox"
                        checked={Boolean(form[key])}
                        onChange={(e) => setForm({ ...form, [key]: e.target.checked })}
                        className="sr-only peer"
                        aria-label={`Toggle ${label}`}
                      />
                      <div className="w-11 h-6 bg-surface-container-highest rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary"></div>
                    </label>
                  </div>
                ))}
                <div className="py-3 space-y-2">
                  <div className="flex items-center justify-between gap-3">
                    <div>
                      <span className="text-body-md font-medium text-on-surface block">Browser Push Notifications</span>
                      <span className="text-body-sm text-on-surface-variant">
                        Status:{' '}
                        <strong className="text-on-surface">
                          {pushState.status === 'enabling'
                            ? 'Enabling...'
                            : pushState.status === 'enabled'
                              ? 'Enabled'
                              : pushState.status === 'denied'
                                ? 'Permission Denied'
                                : pushState.status === 'unsupported'
                                  ? 'Unsupported Browser'
                                  : pushState.status === 'error'
                                    ? 'Registration Failed'
                                    : 'Not Enabled'}
                        </strong>
                      </span>
                    </div>
                    <label className="relative inline-flex items-center cursor-pointer">
                      <input
                        type="checkbox"
                        checked={pushState.status === 'enabled'}
                        disabled={pushState.status === 'enabling'}
                        onChange={handleTogglePush}
                        className="sr-only peer"
                        aria-label="Toggle Browser Push Notifications"
                      />
                      <div className="w-11 h-6 bg-surface-container-highest rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary peer-disabled:opacity-60"></div>
                    </label>
                  </div>
                  {pushState.status === 'enabled' && (
                    <button
                      type="button"
                      onClick={handleSendTestPush}
                      disabled={testingPush}
                      className="px-space-sm py-1 rounded-lg border border-surface-container-high bg-surface text-label-sm text-on-surface hover:bg-surface-container transition-all disabled:opacity-60 cursor-pointer"
                    >
                      {testingPush ? 'Sending...' : 'Send Test Notification'}
                    </button>
                  )}
                  {pushState.message && (
                    <p
                      className={`text-body-sm ${
                        pushState.testError || pushState.status === 'error' || pushState.status === 'denied'
                          ? 'text-error'
                          : 'text-primary'
                      }`}
                    >
                      {pushState.message}
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
