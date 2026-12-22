/**
 * SolSense API Service Layer
 *
 * Uses authFetch() to attach the current Firebase ID token as
 * `Authorization: Bearer <idToken>` for all protected Flask endpoints.
 */

import { auth } from '../config/firebase';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000/api';

// Toggle DEMO MODE vs Real Backend Mode (preserved for compatibility)
export const USE_DEMO_MODE = true;

/**
 * Reusable authenticated fetch wrapper.
 * Automatically attaches Firebase ID token when a user is signed in,
 * preserving caller-supplied headers, method, body, and options.
 */
export async function authFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (!headers.has('Authorization') && auth?.currentUser) {
    const token = await auth.currentUser.getIdToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }
  return fetch(url, { ...options, headers });
}

export const plantService = {
  async getPlants() {
    const res = await authFetch(`${API_BASE_URL}/plants`);
    if (!res.ok) {
      throw new Error(`Failed to fetch plants (${res.status})`);
    }
    const data = await res.json();
    return data.plants || [];
  },
  async createPlant(payload) {
    const res = await authFetch(`${API_BASE_URL}/plants`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to create plant (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  },
  async updatePlant(plantId, payload) {
    const res = await authFetch(`${API_BASE_URL}/plants/${encodeURIComponent(plantId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to update plant (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  },
  async deletePlant(plantId) {
    const res = await authFetch(`${API_BASE_URL}/plants/${encodeURIComponent(plantId)}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to delete plant (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  }
};

export const dashboardService = {
  async getDashboardSummary(plantId = null) {
    const url = plantId
      ? `${API_BASE_URL}/dashboard?plant_id=${encodeURIComponent(plantId)}`
      : `${API_BASE_URL}/dashboard`;
    const res = await authFetch(url);
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to fetch dashboard summary (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  }
};

export const weatherService = {
  async getWeatherData(plantId = null, range = '7D') {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (range) params.set('range', range);
    const res = await authFetch(`${API_BASE_URL}/weather?${params.toString()}`);
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to fetch weather data (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  },
  async syncWeather(plantId = null) {
    const res = await authFetch(`${API_BASE_URL}/weather/sync`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(plantId ? { plant_id: plantId } : {}),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to sync weather (${res.status})`);
    }
    return await res.json();
  }
};

export const solarPerformanceService = {
  async getPerformanceData(plantId = null, startDate = null, endDate = null) {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    const res = await authFetch(`${API_BASE_URL}/solar?${params.toString()}`);
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to fetch solar performance (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  }
};

export const faultDetectionService = {
  async getFaultEvents(filter = 'all', plantId = null) {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (filter) params.set('filter', filter);
    const res = await authFetch(`${API_BASE_URL}/faults?${params.toString()}`);
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to fetch fault events (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  },
  async evaluateFaults(plantId = null) {
    const res = await authFetch(`${API_BASE_URL}/faults/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(plantId ? { plant_id: plantId } : {}),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to evaluate faults (${res.status})`);
    }
    return await res.json();
  },
  async updateAlertStatus(alertId, status) {
    const res = await authFetch(`${API_BASE_URL}/faults/${encodeURIComponent(alertId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to update alert status (${res.status})`);
    }
    return await res.json();
  }
};

export const analyticsService = {
  async getAnalyticsReports(period = 'daily', plantId = null, startDate = null, endDate = null) {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (period) params.set('period', period);
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    const res = await authFetch(`${API_BASE_URL}/analytics?${params.toString()}`);
    if (!res.ok) {
      const errBody = await res.json().catch(() => ({}));
      const err = new Error(errBody.message || `Failed to fetch analytics (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return await res.json();
  },
  getCsvExportUrl(period = 'daily', plantId = null, startDate = null, endDate = null) {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (period) params.set('period', period);
    if (startDate) params.set('start_date', startDate);
    if (endDate) params.set('end_date', endDate);
    return `${API_BASE_URL}/analytics/export/csv?${params.toString()}`;
  },
  async downloadCsv(period = 'daily', plantId = null, startDate = null, endDate = null) {
    const url = this.getCsvExportUrl(period, plantId, startDate, endDate);
    const res = await authFetch(url);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to export CSV (${res.status})`);
    }
    const blob = await res.blob();
    const blobUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = blobUrl;
    link.download = `solsense_analytics_${plantId || 'plant'}_${period}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  }
};

export const profileService = {
  async getUserProfile(idToken = null) {
    const headers = {};
    if (idToken) {
      headers.Authorization = `Bearer ${idToken}`;
    }
    const res = await authFetch(`${API_BASE_URL}/settings`, { headers });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to fetch settings (${res.status})`);
    }
    return await res.json();
  },
  async updateProfile(payload, idToken = null) {
    const headers = { 'Content-Type': 'application/json' };
    if (idToken) {
      headers.Authorization = `Bearer ${idToken}`;
    }
    const res = await authFetch(`${API_BASE_URL}/settings`, {
      method: 'PUT',
      headers,
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || `Failed to save settings (${res.status})`);
    }
    return await res.json();
  }
};
