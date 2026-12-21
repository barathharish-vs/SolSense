import React, { useState } from 'react';
import { plantService } from '../services/api';

/**
 * Consistent empty state for plant-dependent pages when the authenticated
 * Firebase user owns no solar plants yet. Includes a real Create Plant form
 * backed by POST /api/plants (owner_uid assigned server-side from Firebase UID).
 */
export default function NoPlantEmptyState({ onPlantCreated }) {
  const [showForm, setShowForm] = useState(false);
  const [id, setId] = useState('');
  const [name, setName] = useState('');
  const [location, setLocation] = useState('');
  const [capacityKw, setCapacityKw] = useState('');
  const [latitude, setLatitude] = useState('');
  const [longitude, setLongitude] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    if (!id.trim() || !name.trim() || !location.trim() || !capacityKw) {
      setError('All fields are required.');
      return;
    }
    const cap = Number(capacityKw);
    if (Number.isNaN(cap) || cap <= 0) {
      setError('Capacity must be a positive number (kW).');
      return;
    }
    setSubmitting(true);
    try {
      const payload = {
        id: id.trim(),
        name: name.trim(),
        location: location.trim(),
        capacity_kw: cap,
      };
      if (latitude.trim() !== '') payload.latitude = Number(latitude);
      if (longitude.trim() !== '') payload.longitude = Number(longitude);
      const res = await plantService.createPlant(payload);
      setShowForm(false);
      setId('');
      setName('');
      setLocation('');
      setCapacityKw('');
      setLatitude('');
      setLongitude('');
      if (onPlantCreated) onPlantCreated(res.plant);
    } catch (err) {
      setError(err.message || 'Failed to create solar plant.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-surface-container-lowest p-space-xl rounded-xl border border-surface-container-high text-center space-y-space-md max-w-xl mx-auto my-space-lg">
      <span className="material-symbols-outlined text-[40px] text-primary">solar_power</span>
      <h2 className="text-headline-sm font-headline-sm text-on-surface">No solar plant assigned yet</h2>
      <p className="text-body-md text-on-surface-variant">
        Your account does not own any registered solar plants yet. Create a new plant below or ask an administrator to assign one to your account before viewing monitoring data.
      </p>

      {!showForm ? (
        <button
          onClick={() => setShowForm(true)}
          className="inline-flex items-center gap-space-xs bg-primary text-on-primary px-space-lg py-space-sm rounded-xl text-label-lg hover:bg-surface-tint transition-all cursor-pointer"
        >
          <span className="material-symbols-outlined text-[18px]">add</span>
          <span>Create Solar Plant</span>
        </button>
      ) : (
        <form onSubmit={handleSubmit} className="text-left space-y-space-sm pt-space-sm border-t border-surface-container">
          {error && (
            <div className="p-space-sm rounded-lg bg-error-container/30 text-error text-body-sm border border-error/30">
              {error}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
              Plant ID
              <input
                type="text"
                placeholder="PLANT-01"
                value={id}
                onChange={(e) => setId(e.target.value)}
                className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
              />
            </label>
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
              Capacity (kW)
              <input
                type="number"
                step="0.01"
                min="0.01"
                placeholder="10.0"
                value={capacityKw}
                onChange={(e) => setCapacityKw(e.target.value)}
                className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
              />
            </label>
          </div>
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
            Plant Name
            <input
              type="text"
              placeholder="Rooftop Solar Array"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
            />
          </label>
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
            Location
            <input
              type="text"
              placeholder="City, State"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
            />
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
              Latitude (optional)
              <input
                type="number"
                step="0.000001"
                min="-90"
                max="90"
                placeholder="39.7404"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
              />
            </label>
            <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
              Longitude (optional)
              <input
                type="number"
                step="0.000001"
                min="-180"
                max="180"
                placeholder="-105.1774"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                className="px-space-sm py-space-xs rounded-lg border border-surface-container-high bg-surface text-on-surface text-body-md"
              />
            </label>
          </div>
          <div className="flex items-center justify-end gap-space-sm pt-space-xs">
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setError(null);
              }}
              className="px-space-md py-space-xs rounded-lg bg-surface-container-high text-on-surface text-label-md cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-space-md py-space-xs rounded-lg bg-primary text-on-primary text-label-md disabled:opacity-50 cursor-pointer"
            >
              {submitting ? 'Creating...' : 'Create Plant'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
