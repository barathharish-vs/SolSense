import React, { useEffect, useState } from 'react';
import { weatherService } from '../services/api';
import NoPlantEmptyState from '../components/NoPlantEmptyState';

function buildPath(values, minVal, maxVal, width = 500, height = 160, padX = 20, padY = 10) {
  if (!values.length) return '';
  const span = maxVal - minVal || 1;
  const coords = values.map((v, idx) => {
    const x = values.length > 1 ? padX + (idx / (values.length - 1)) * (width - padX * 2) : width / 2;
    const y = padY + (1 - (v - minVal) / span) * (height - padY * 2);
    return { x, y };
  });
  let d = `M ${coords[0].x.toFixed(1)},${coords[0].y.toFixed(1)}`;
  for (let i = 0; i < coords.length - 1; i++) {
    const cx = ((coords[i].x + coords[i + 1].x) / 2).toFixed(1);
    d += ` C ${cx},${coords[i].y.toFixed(1)} ${cx},${coords[i + 1].y.toFixed(1)} ${coords[i + 1].x.toFixed(1)},${coords[i + 1].y.toFixed(1)}`;
  }
  return d;
}

export default function WeatherMonitoring() {
  const [activeRange, setActiveRange] = useState('7D');
  const [weather, setWeather] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);
  const [noOwnedPlant, setNoOwnedPlant] = useState(false);

  const loadWeather = async (range) => {
    setLoading(true);
    setError(null);
    setNoOwnedPlant(false);
    try {
      const res = await weatherService.getWeatherData(null, range);
      setWeather(res);
    } catch (err) {
      if (err.status === 404) {
        setNoOwnedPlant(true);
        setWeather(null);
      } else {
        setError(err.message || 'Unable to connect to SolSense weather API.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWeather(activeRange);
  }, [activeRange]);

  const handleSync = async () => {
    setSyncing(true);
    setError(null);
    try {
      await weatherService.syncWeather(weather?.plant_id || null);
      await loadWeather(activeRange);
    } catch (err) {
      setError(err.message || 'Failed to sync weather from Open-Meteo.');
    } finally {
      setSyncing(false);
    }
  };

  if (loading && !weather) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-on-surface-variant">
        <span className="material-symbols-outlined text-[36px] text-primary animate-spin mb-2">progress_activity</span>
        <p className="text-body-md">Loading live weather observations...</p>
      </div>
    );
  }

  if (noOwnedPlant) {
    return (
      <NoPlantEmptyState
        onPlantCreated={() => {
          setNoOwnedPlant(false);
          loadWeather(activeRange);
        }}
      />
    );
  }

  if (error) {
    return (
      <div className="bg-error-container/40 border border-error/30 rounded-xl p-space-lg text-on-surface flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="material-symbols-outlined text-error text-[28px]">error</span>
          <div>
            <h2 className="text-headline-sm font-headline-sm text-error">Weather API Error</h2>
            <p className="text-body-sm text-on-surface-variant">{error}</p>
          </div>
        </div>
        <button
          onClick={() => loadWeather(activeRange)}
          className="bg-primary text-on-primary px-space-md py-space-sm rounded-xl text-label-md font-medium cursor-pointer"
        >
          Retry
        </button>
      </div>
    );
  }

  // Never silently display demonstration values as live measurements
  if (!weather || weather.is_demonstration_data || !weather.current) {
    return (
      <div className="bg-surface-container-low rounded-xl p-space-xl text-center border border-surface-container-high/60 space-y-4 my-4">
        <span className="material-symbols-outlined text-[40px] text-on-surface-variant">cloud_off</span>
        <h2 className="text-headline-md font-headline-md text-on-surface">No live weather data available yet</h2>
        <p className="text-body-md text-on-surface-variant max-w-md mx-auto">
          No real weather observations are currently stored in MySQL for this plant. Sync from Open-Meteo to fetch the latest observation.
        </p>
        <button
          onClick={handleSync}
          disabled={syncing}
          className="bg-primary hover:bg-surface-tint text-on-primary px-space-lg py-space-sm rounded-xl text-label-md font-medium cursor-pointer disabled:opacity-70"
        >
          {syncing ? 'Syncing...' : 'Sync Weather from Open-Meteo'}
        </button>
      </div>
    );
  }

  const { current, trend = [] } = weather;
  const irrValues = trend.map((d) => Number(d.irradiance));
  const tempValues = trend.map((d) => Number(d.temp));
  const irrPath = buildPath(irrValues, Math.min(0, ...irrValues), Math.max(100, ...irrValues));
  const tempPath = buildPath(tempValues, Math.min(-10, ...tempValues), Math.max(30, ...tempValues));

  const formatValue = (val, fallback = 'N/A') =>
    val !== null && val !== undefined && val !== '' ? val : fallback;

  return (
    <div className="flex flex-col w-full pb-16 space-y-space-xl">
      {/* Top Banner / Weather Metrics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-space-lg">
        <div className="lg:col-span-2 bg-surface-container-low rounded-xl p-space-lg flex flex-col justify-between relative overflow-hidden shadow-sm border border-surface-container-high/60">
          <div className="absolute top-0 right-0 w-64 h-64 bg-primary-fixed/20 rounded-full blur-3xl pointer-events-none -mr-16 -mt-16"></div>

          <div className="flex justify-between items-start mb-space-lg relative z-10">
            <div>
              <span className="text-label-sm font-label-sm tracking-wider uppercase text-on-surface-variant">
                LIVE OBSERVATION • {weather.plant_id} • {current.sensor_status || 'Open-Meteo API'}
              </span>
              <h2 className="text-headline-lg font-headline-lg text-on-surface mt-space-xs">
                {formatValue(current.condition, 'Observed Weather')}
              </h2>
            </div>
            <button
              onClick={handleSync}
              disabled={syncing}
              title="Sync latest weather from Open-Meteo"
              className="bg-primary text-on-primary p-space-md rounded-xl flex items-center justify-center shadow-sm cursor-pointer disabled:opacity-70"
            >
              <span className={`material-symbols-outlined text-[28px] ${syncing ? 'animate-spin' : 'fill-1'}`}>
                {syncing ? 'progress_activity' : 'wb_sunny'}
              </span>
            </button>
          </div>

          <div className="grid grid-cols-3 gap-space-md my-space-md relative z-10">
            <div>
              <span className="text-body-sm font-body-sm text-on-surface-variant block">Temperature</span>
              <span className="text-headline-md font-headline-md text-on-surface">
                {formatValue(current.temperature)}{current.temp_unit || '°C'}
              </span>
            </div>
            <div>
              <span className="text-body-sm font-body-sm text-on-surface-variant block">Humidity</span>
              <span className="text-headline-md font-headline-md text-on-surface">
                {formatValue(current.humidity)}{current.humidity_unit || '%'}
              </span>
            </div>
            <div>
              <span className="text-body-sm font-body-sm text-on-surface-variant block">Wind Speed</span>
              <span className="text-headline-md font-headline-md text-on-surface">
                {formatValue(current.wind_speed)} <span className="text-body-md font-body-md text-on-surface-variant">m/s</span>
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between pt-space-md border-t border-surface-container-high relative z-10 text-label-md font-label-md text-on-surface-variant">
            <span>Source: MySQL ({weather.data_source})</span>
            <span className="text-primary font-bold flex items-center gap-space-xs">
              <span className="w-2 h-2 rounded-full bg-tertiary"></span>
              Observed: {formatValue(current.last_sync, 'Unknown')}
            </span>
          </div>
        </div>

        {/* Solar Irradiance Card */}
        <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col justify-between shadow-sm border border-surface-container-high/60">
          <div>
            <div className="flex justify-between items-center mb-space-md">
              <span className="text-label-sm font-label-sm tracking-wider uppercase text-on-surface-variant">
                Solar Irradiance
              </span>
              <span className="material-symbols-outlined text-tertiary">flare</span>
            </div>
            <div className="text-[36px] font-headline-lg text-on-surface leading-none mb-space-xs">
              {formatValue(current.irradiance)} <span className="text-body-lg font-body-lg text-on-surface-variant">{current.irradiance_unit || 'W/m²'}</span>
            </div>
            <p className="text-body-sm font-body-sm text-on-surface-variant">
              Shortwave radiation reported by Open-Meteo.
            </p>
          </div>
        </div>

        {/* Atmosphere Stats Card */}
        <div className="bg-surface-container-low rounded-xl p-space-lg flex flex-col justify-between shadow-sm border border-surface-container-high/60">
          <div className="space-y-space-md">
            <div className="flex justify-between items-center">
              <span className="text-label-sm font-label-sm tracking-wider uppercase text-on-surface-variant">
                Cloud Cover
              </span>
              <span className="material-symbols-outlined text-secondary">cloud</span>
            </div>
            <div className="flex justify-between items-baseline">
              <span className="text-body-sm font-body-sm text-on-surface-variant">Observed Cloud Cover</span>
              <span className="text-headline-sm font-headline-sm text-on-surface">{formatValue(current.cloud_cover)}</span>
            </div>
            <div className="text-body-sm text-on-surface-variant">
              Barometric pressure and thermal derating are omitted until sourced from a verified sensor or calculation.
            </div>
          </div>
        </div>
      </div>

      {/* Historical Trends */}
      <div className="bg-surface-container-low rounded-xl p-space-lg shadow-sm border border-surface-container-high/60 flex flex-col justify-between">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-space-lg gap-space-md">
          <div>
            <h3 className="text-headline-md font-headline-md text-on-surface">Historical Weather Trends</h3>
            <p className="text-body-sm font-body-sm text-on-surface-variant">
              Recorded Solar Irradiance (W/m²) &amp; Ambient Temperature (°C) — Past {activeRange}
            </p>
          </div>
          <div className="flex gap-space-xs bg-surface-container p-space-xs rounded-xl">
            {['7D', '30D', '1Y'].map((range) => (
              <button
                key={range}
                onClick={() => setActiveRange(range)}
                className={`px-space-md py-space-xs rounded-lg text-label-md font-label-md transition-all cursor-pointer ${
                  activeRange === range
                    ? 'bg-surface text-on-surface shadow-sm font-bold'
                    : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                {range}
              </button>
            ))}
          </div>
        </div>

        {trend.length >= 2 ? (
          <div className="w-full h-64 flex flex-col justify-between relative my-space-md">
            <div className="absolute inset-0 flex flex-col justify-between pointer-events-none opacity-20">
              <div className="border-b border-outline w-full"></div>
              <div className="border-b border-outline w-full"></div>
              <div className="border-b border-outline w-full"></div>
              <div className="border-b border-outline w-full"></div>
            </div>

            <svg className="w-full h-full overflow-visible" viewBox="0 0 500 180" preserveAspectRatio="none">
              {irrPath && (
                <path d={irrPath} fill="none" stroke="#14213D" strokeWidth="3" strokeLinecap="round" />
              )}
              {tempPath && (
                <path d={tempPath} fill="none" stroke="#FFB020" strokeWidth="2.5" strokeDasharray="4 4" strokeLinecap="round" />
              )}
            </svg>

            <div className="flex justify-between text-label-sm font-label-sm text-on-surface-variant pt-space-xs border-t border-surface-container-high">
              {trend.map((d, idx) => (
                <span key={idx}>{d.day}</span>
              ))}
            </div>
          </div>
        ) : trend.length === 1 ? (
          <div className="py-10 px-4 my-space-md rounded-xl bg-surface-container text-center space-y-2">
            <span className="material-symbols-outlined text-[28px] text-primary">show_chart</span>
            <p className="text-body-md font-medium text-on-surface">Only 1 observation recorded so far</p>
            <p className="text-body-sm text-on-surface-variant">
              {trend[0].day}: {trend[0].irradiance} W/m² • {trend[0].temp}°C — Sync again later to build a multi-point trend curve.
            </p>
          </div>
        ) : (
          <div className="py-12 text-center text-body-sm text-on-surface-variant">
            No historical trend records available yet.
          </div>
        )}

        <div className="flex items-center gap-space-lg text-label-sm font-label-sm text-on-surface-variant border-t border-surface-container-high pt-space-md">
          <div className="flex items-center gap-space-xs">
            <span className="w-3 h-3 rounded-full bg-primary"></span>
            <span>Irradiance (W/m²)</span>
          </div>
          <div className="flex items-center gap-space-xs">
            <span className="w-3 h-0.5 bg-tertiary"></span>
            <span>Temperature (°C)</span>
          </div>
        </div>
      </div>
    </div>
  );
}
