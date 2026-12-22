/**
 * SolSense Browser Push Notification Helper (FCM)
 * Requests permission ONLY when explicitly triggered by the user.
 */
import { getToken, deleteToken, onMessage } from 'firebase/messaging';
import { getFirebaseMessaging, vapidKey } from '../config/firebase';
import { authFetch } from './api';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000/api';

function buildServiceWorkerUrl() {
  const qs = new URLSearchParams({
    apiKey: import.meta.env.VITE_FIREBASE_API_KEY || '',
    authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || '',
    projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID || '',
    storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET || '',
    messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || '',
    appId: import.meta.env.VITE_FIREBASE_APP_ID || '',
  });
  return `/firebase-messaging-sw.js?${qs.toString()}`;
}

export async function enableBrowserNotifications(deviceLabel = 'Web Browser') {
  if (typeof window === 'undefined' || !('Notification' in window) || !('serviceWorker' in navigator)) {
    return { status: 'unsupported', message: 'Browser does not support push notifications.' };
  }
  if (!vapidKey) {
    return { status: 'error', message: 'VITE_FIREBASE_VAPID_KEY is missing in frontend/.env.' };
  }

  const messaging = await getFirebaseMessaging();
  if (!messaging) {
    return { status: 'unsupported', message: 'Firebase Messaging is not supported in this browser.' };
  }

  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    return { status: 'denied', message: 'Notification permission was denied.' };
  }

  try {
    const registration = await navigator.serviceWorker.register(buildServiceWorkerUrl());
    const token = await getToken(messaging, { vapidKey, serviceWorkerRegistration: registration });
    if (!token) {
      return { status: 'error', message: 'Failed to obtain FCM device token.' };
    }

    const res = await authFetch(`${API_BASE_URL}/notifications/token`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token, device_label: deviceLabel }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      return { status: 'error', message: err.message || `Token registration failed (${res.status}).` };
    }
    return { status: 'enabled', token };
  } catch (err) {
    return { status: 'error', message: err?.message || 'Push notification registration failed.' };
  }
}

export async function getBrowserNotificationStatus() {
  const res = await authFetch(`${API_BASE_URL}/notifications/status`);
  if (!res.ok) {
    return { enabled: false, device_count: 0 };
  }
  return await res.json();
}

export async function disableBrowserNotifications() {
  const messaging = await getFirebaseMessaging();
  let token = null;
  if (messaging && vapidKey && typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
    const reg = await navigator.serviceWorker.getRegistration('/firebase-messaging-sw.js').catch(() => null);
    if (reg) {
      token = await getToken(messaging, { vapidKey, serviceWorkerRegistration: reg }).catch(() => null);
    }
  }

  if (token) {
    const res = await authFetch(`${API_BASE_URL}/notifications/token`, {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token }),
    });
    if (!res.ok && res.status !== 404) {
      const err = await res.json().catch(() => ({}));
      return { status: 'error', message: err.message || `Failed to disable notifications (${res.status}).` };
    }
  }

  if (messaging) {
    await deleteToken(messaging).catch(() => {});
  }
  return { status: 'disabled', message: 'Browser push notifications disabled for this device.' };
}

export async function sendTestBrowserNotification() {
  const res = await authFetch(`${API_BASE_URL}/notifications/test`, {
    method: 'POST',
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return { status: 'error', message: data.message || `Test notification failed (${res.status}).` };
  }
  return { status: 'success', message: data.message || 'Test notification sent.' };
}

export async function listenForegroundMessages(callback) {
  const messaging = await getFirebaseMessaging();
  if (!messaging) return () => {};
  return onMessage(messaging, callback);
}
