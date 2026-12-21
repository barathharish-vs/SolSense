/* eslint-disable no-undef */
/**
 * SolSense Firebase Cloud Messaging Service Worker
 * Receives background push notifications and opens/focuses SolSense on click.
 * Config is passed dynamically via URL query params during registration so no
 * credentials are hardcoded in this public file.
 */
importScripts('https://www.gstatic.com/firebasejs/10.14.1/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.14.1/firebase-messaging-compat.js');

const params = new URL(self.location.href).searchParams;
const config = {
  apiKey: params.get('apiKey') || '',
  authDomain: params.get('authDomain') || '',
  projectId: params.get('projectId') || '',
  storageBucket: params.get('storageBucket') || '',
  messagingSenderId: params.get('messagingSenderId') || '',
  appId: params.get('appId') || '',
};

if (config.apiKey && config.projectId && config.appId && config.messagingSenderId) {
  firebase.initializeApp(config);
  const messaging = firebase.messaging();

  messaging.onBackgroundMessage((payload) => {
    const title = payload?.notification?.title || 'SolSense Alert';
    const body = payload?.notification?.body || 'New solar plant alert received.';
    self.registration.showNotification(title, {
      body,
      icon: '/favicon.ico',
      data: payload?.data || {},
    });
  });
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if ('focus' in client) return client.focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow('/faults');
      return undefined;
    })
  );
});
