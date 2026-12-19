/**
 * SolSense API Service Layer
 * 
 * NOTE: This is a structured service abstraction layer for SolSense.
 * Currently returns realistic, simulated demonstration data.
 * When the Python Flask backend is ready, replace mock responses with
 * fetch/axios calls to the Flask REST endpoints (e.g. `/api/v1/...`).
 */

import { dashboardData } from '../data/dashboardData';
import { weatherData } from '../data/weatherData';
import { solarPerformanceData } from '../data/performanceData';
import { faultDetectionData } from '../data/faultData';
import { analyticsData } from '../data/analyticsData';
import { userProfileData } from '../data/userProfileData';

const SIMULATED_LATENCY_MS = 150;

const API_BASE_URL = 'http://127.0.0.1:5000/api';

// Toggle DEMO MODE vs Real Backend Mode (set to false to use live Flask/MySQL APIs)
export const USE_DEMO_MODE = true;

const delay = (ms = SIMULATED_LATENCY_MS) => new Promise((resolve) => setTimeout(resolve, ms));

export const plantService = {
  async getPlants() {
    const res = await fetch(`${API_BASE_URL}/plants`);
    if (!res.ok) {
      throw new Error(`Failed to fetch plants (${res.status})`);
    }
    const data = await res.json();
    return data.plants || [];
  }
};

export const dashboardService = {
  async getDashboardSummary(plantId = null) {
    const url = plantId
      ? `${API_BASE_URL}/dashboard?plant_id=${encodeURIComponent(plantId)}`
      : `${API_BASE_URL}/dashboard`;
    const res = await fetch(url);
    if (!res.ok) {
      throw new Error(`Failed to fetch dashboard summary (${res.status})`);
    }
    return await res.json();
  }
};

export const weatherService = {
  async getWeatherData(plantId = null, range = '7D') {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (range) params.set('range', range);
    const res = await fetch(`${API_BASE_URL}/weather?${params.toString()}`);
    if (!res.ok) {
      throw new Error(`Failed to fetch weather data (${res.status})`);
    }
    return await res.json();
  },
  async syncWeather(plantId = null) {
    const res = await fetch(`${API_BASE_URL}/weather/sync`, {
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
  async getPerformanceData(plantId = 'PVDAQ-10', date = 'today') {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (date) params.set('date', date);
    const res = await fetch(`${API_BASE_URL}/solar?${params.toString()}`);
    if (!res.ok) {
      throw new Error(`Failed to fetch solar performance (${res.status})`);
    }
    return await res.json();
  }
};

export const faultDetectionService = {
  async getFaultEvents(filter = 'all', plantId = 'PVDAQ-10') {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (filter) params.set('filter', filter);
    const res = await fetch(`${API_BASE_URL}/faults?${params.toString()}`);
    if (!res.ok) {
      throw new Error(`Failed to fetch fault events (${res.status})`);
    }
    return await res.json();
  }
};

export const analyticsService = {
  async getAnalyticsReports(period = 'daily', plantId = 'PVDAQ-10') {
    const params = new URLSearchParams();
    if (plantId) params.set('plant_id', plantId);
    if (period) params.set('period', period);
    const res = await fetch(`${API_BASE_URL}/analytics?${params.toString()}`);
    if (!res.ok) {
      throw new Error(`Failed to fetch analytics (${res.status})`);
    }
    return await res.json();
  }
};

export const profileService = {
  async getUserProfile() {
    const res = await fetch(`${API_BASE_URL}/settings`);
    if (!res.ok) {
      throw new Error(`Failed to fetch settings (${res.status})`);
    }
    return await res.json();
  },
  async updateProfile() {
    throw new Error('Updating settings is not supported by the backend yet (no PUT /api/settings endpoint).');
  }
};
