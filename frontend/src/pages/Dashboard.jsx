import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { dashboardService, plantService } from '../services/api';
import NoPlantEmptyState from '../components/NoPlantEmptyState';
import { getFreshnessStatus } from '../utils/freshness';

function fmt(val, suffix = '') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'N/A';
  return `${val}${suffix}`;
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [plants, setPlants] = useState([]);
  const [selectedPlantId, setSelectedPlantId] = useState('');
  const [apiDashboard, setApiDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [noOwnedPlant, setNoOwnedPlant] = useState(false);

  useEffect(() => {
    plantService
      .getPlants()
      .then((list) => {
        setPlants(list);
        if (list.length > 0 && !selectedPlantId) {
          setSelectedPlantId(list[0].id);
        }
      })
      .catch(() => {
        // Fallback: dashboard endpoint will pick the first registered plant
      });
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    setNoOwnedPlant(false);
    try {
      const summary = await dashboardService.getDashboardSummary(selectedPlantId || null);
      setApiDashboard(summary);
    } catch (err) {
      if (err.status === 404) {
        setNoOwnedPlant(true);
        setApiDashboard(null);
      } else {
        setError(err.message || 'Failed to load dashboard data.');
        setApiDashboard(null);
      }
    } finally {
      setLoading(false);
    }
  }, [selectedPlantId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const summaryMetrics = apiDashboard?.summary_metrics || [];
  const generationHistory = apiDashboard?.generation_history || [];
  const telemetryTable = apiDashboard?.telemetry_table || [];
  const weather = apiDashboard?.weather_summary || null;
  const faults = apiDashboard?.fault_summary || null;
  const isDemo = Boolean(apiDashboard?.is_demonstration_data);
  const freshness = getFreshnessStatus(
    apiDashboard?.status_summary?.date_formatted || null,
    { isDemo, maxAgeMinutes: 15 }
  );

  const maxPower = Math.max(
    ...generationHistory.map((pt) => Math.max(pt.actual ?? 0, pt.predicted ?? 0)),
    0.001
  );

  const buildSmoothPath = (pts) => {
    if (pts.length === 0) return '';
    if (pts.length === 1) return `M ${pts[0].x},${pts[0].y}`;
    let d = `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
    for (let i = 1; i < pts.length; i += 1) {
      const prev = pts[i - 1];
      const curr = pts[i];
      const cx = ((prev.x + curr.x) / 2).toFixed(1);
      d += ` C ${cx},${prev.y.toFixed(1)} ${cx},${curr.y.toFixed(1)} ${curr.x.toFixed(1)},${curr.y.toFixed(1)}`;
    }
    return d;
  };

  const actualCoords = generationHistory
    .map((pt, i) => {
      if (pt.actual === null || pt.actual === undefined) return null;
      const x = generationHistory.length > 1 ? 30 + (i / (generationHistory.length - 1)) * 540 : 300;
      const y = 180 - (pt.actual / maxPower) * 150;
      return { x, y };
    })
    .filter(Boolean);

  const predCoords = generationHistory
    .map((pt, i) => {
      if (pt.predicted === null || pt.predicted === undefined) return null;
      const x = generationHistory.length > 1 ? 30 + (i / (generationHistory.length - 1)) * 540 : 300;
      const y = 180 - (pt.predicted / maxPower) * 150;
      return { x, y };
    })
    .filter(Boolean);

  const actualLinePath = buildSmoothPath(actualCoords);
  const actualAreaPath =
    actualCoords.length > 1
      ? `${actualLinePath} L ${actualCoords[actualCoords.length - 1].x.toFixed(1)},195 L ${actualCoords[0].x.toFixed(1)},195 Z`
      : '';
  const predLinePath = buildSmoothPath(predCoords);
  const predPoints = predCoords;

  return (
    <div className="flex flex-col w-full space-y-space-xl pb-16">
      {/* Top Intro Section */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-space-md">
        <div>
          <div className="flex flex-wrap items-center gap-space-sm mb-space-xs">
            <span className="inline-flex items-center px-space-sm py-1 rounded-full bg-secondary-fixed text-on-secondary-fixed text-label-md">
              <span className="w-2 h-2 rounded-full bg-primary mr-space-xs"></span>
              {loading
                ? 'Loading...'
                : isDemo
                  ? 'Demo Fallback'
                  : `MySQL Database • ${freshness.label}`}
            </span>
            {apiDashboard?.status_summary?.date_formatted && (
              <span className="text-body-sm text-on-surface-variant">
                • {apiDashboard.status_summary.date_formatted}
              </span>
            )}
          </div>
          <h1 className="text-headline-lg font-headline-lg text-on-surface">
            {apiDashboard?.plant_name || 'SolSense Dashboard'}
          </h1>
          {apiDashboard?.plant_id && (
            <p className="text-body-sm text-on-surface-variant">
              Plant ID: {apiDashboard.plant_id}
              {apiDashboard.total_energy_kwh !== null && apiDashboard.total_energy_kwh !== undefined
                ? ` • Daily Energy: ${apiDashboard.total_energy_kwh} kWh`
                : ' • Daily Energy: N/A'}
            </p>
          )}
        </div>

        <div className="flex flex-wrap sm:flex-nowrap items-center gap-space-md shrink-0">
          {plants.length > 0 && (
            <div className="relative inline-block">
              <select
                value={selectedPlantId}
                onChange={(e) => setSelectedPlantId(e.target.value)}
                className="appearance-none bg-surface-container-low text-on-surface px-space-md py-space-sm pr-10 rounded-xl text-label-lg font-label-lg focus:outline-none focus:ring-2 focus:ring-primary border border-surface-container-high cursor-pointer"
              >
                {plants.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.id})
                  </option>
                ))}
              </select>
              <span className="material-symbols-outlined absolute right-3 top-1/2 -translate-y-1/2 text-on-surface-variant pointer-events-none">
                expand_more
              </span>
            </div>
          )}

          <button
            onClick={() => navigate('/faults')}
            className="bg-primary hover:bg-surface-tint text-on-primary px-space-md py-space-sm rounded-xl text-label-lg font-label-lg transition-all flex items-center gap-space-sm shadow-sm cursor-pointer whitespace-nowrap shrink-0"
          >
            <span className="material-symbols-outlined text-[18px]">bolt</span>
            Inspect Faults
          </button>
        </div>
      </div>

      {loading && (
        <div className="bg-surface-container-lowest p-space-xl rounded-xl border border-surface-container-low text-center text-body-md text-on-surface-variant">
          Loading dashboard data from MySQL...
        </div>
      )}

      {!loading && noOwnedPlant && (
        <NoPlantEmptyState
          onPlantCreated={(plant) => {
            if (plant) {
              setPlants((prev) => [...prev, plant]);
              setSelectedPlantId(plant.id);
            }
            setNoOwnedPlant(false);
            loadDashboard();
          }}
        />
      )}

      {!loading && error && (
        <div className="bg-error-container/30 text-error p-space-lg rounded-xl border border-error/30 flex items-center justify-between gap-4">
          <span>{error}</span>
          <button
            onClick={loadDashboard}
            className="px-space-md py-1.5 rounded-lg bg-primary text-on-primary text-label-sm cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && apiDashboard && (
        <>
          {/* Summary Cards Grid (4 Columns) */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-lg">
            {summaryMetrics.map((metric) => (
              <div
                key={metric.id}
                className="bg-surface-container-lowest p-space-lg rounded-xl shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low flex flex-col justify-between"
              >
                <div className="flex items-center justify-between mb-space-md">
                  <span className="text-body-sm text-on-surface-variant font-medium uppercase tracking-wider">
                    {metric.label}
                  </span>
                  <div className="w-8 h-8 rounded-xl bg-secondary-fixed flex items-center justify-center text-primary">
                    <span className="material-symbols-outlined text-[18px]">{metric.icon}</span>
                  </div>
                </div>
                <div>
                  <div className="text-headline-lg font-headline-lg text-on-surface mb-space-xs">
                    {metric.value}{' '}
                    {metric.unit && (
                      <span className="text-body-lg text-on-surface-variant font-normal">{metric.unit}</span>
                    )}
                  </div>
                  <div className="flex items-center text-label-md font-medium text-on-surface-variant">
                    {metric.trend_positive !== null && metric.trend_positive !== undefined && (
                      <span className="material-symbols-outlined text-[16px] mr-1 text-primary">
                        {metric.trend_positive ? 'trending_up' : 'trending_down'}
                      </span>
                    )}
                    <span>{metric.trend}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {/* Main Visualizations Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-space-lg">
            <div className="lg:col-span-2 bg-surface-container-lowest p-space-lg rounded-xl shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low flex flex-col justify-between">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-space-sm mb-space-lg">
                <div>
                  <h2 className="text-headline-sm font-headline-sm text-on-surface">Power Generation Profile</h2>
                  <p className="text-body-sm text-on-surface-variant">
                    Hourly AC power (kW) from {isDemo ? 'demonstration fallback' : 'MySQL readings'}
                  </p>
                </div>
                <div className="flex items-center gap-space-md text-label-sm">
                  <div className="flex items-center gap-1.5">
                    <span className="w-3 h-3 rounded-full bg-primary"></span>
                    <span className="text-on-surface font-medium">Actual</span>
                  </div>
                  {predPoints.length > 0 && (
                    <div className="flex items-center gap-1.5">
                      <span className="w-3 h-1.5 rounded-sm bg-tertiary"></span>
                      <span className="text-on-surface-variant">Predicted</span>
                    </div>
                  )}
                </div>
              </div>

              {generationHistory.length === 0 ? (
                <div className="py-16 text-center text-body-md text-on-surface-variant">
                  No solar power readings available for this plant yet.
                </div>
              ) : (
                <div className="w-full h-64 relative flex flex-col justify-between my-2">
                  <div className="absolute inset-0 flex flex-col justify-between pointer-events-none opacity-25">
                    <div className="border-b border-outline"></div>
                    <div className="border-b border-outline"></div>
                    <div className="border-b border-outline"></div>
                    <div className="border-b border-outline"></div>
                  </div>

                  <svg className="w-full h-full overflow-visible" viewBox="0 0 600 200" preserveAspectRatio="none">
                    <defs>
                      <linearGradient id="primaryAreaGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#14213D" stopOpacity="0.22" />
                        <stop offset="100%" stopColor="#14213D" stopOpacity="0.0" />
                      </linearGradient>
                    </defs>
                    {predCoords.length > 1 && (
                      <path
                        d={predLinePath}
                        fill="none"
                        stroke="#FFB020"
                        strokeWidth="2.5"
                        strokeDasharray="4 4"
                      />
                    )}
                    {actualAreaPath && (
                      <path d={actualAreaPath} fill="url(#primaryAreaGrad)" />
                    )}
                    {actualCoords.length > 1 && (
                      <path
                        d={actualLinePath}
                        fill="none"
                        stroke="#14213D"
                        strokeWidth="3"
                        strokeLinecap="round"
                      />
                    )}
                  </svg>

                  <div className="flex justify-between text-label-sm text-on-surface-variant pt-2 border-t border-surface-container-high overflow-x-auto gap-2">
                    {generationHistory
                      .filter((_, idx) => generationHistory.length <= 8 || idx % Math.ceil(generationHistory.length / 7) === 0 || idx === generationHistory.length - 1)
                      .map((pt, idx) => (
                        <span key={idx} className="whitespace-nowrap">{pt.time}</span>
                      ))}
                  </div>
                </div>
              )}

              <div className="mt-space-md pt-space-sm flex items-center justify-between text-body-sm text-on-surface-variant border-t border-surface-container">
                <span>
                  {predPoints.length > 0
                    ? 'Showing matched actual & predicted power.'
                    : 'No ML predictions available for this date.'}
                </span>
                <button
                  onClick={() => navigate('/solar-performance')}
                  className="text-primary hover:underline font-medium flex items-center gap-1 cursor-pointer"
                >
                  <span>View Solar Performance</span>
                  <span className="material-symbols-outlined text-[16px]">arrow_forward</span>
                </button>
              </div>
            </div>

            {/* Weather & Fault Summary Panel */}
            <div className="bg-surface-container-lowest p-space-lg rounded-xl shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low flex flex-col justify-between space-y-space-md">
              <div>
                <div className="flex items-center justify-between mb-space-md">
                  <h2 className="text-headline-sm font-headline-sm text-on-surface">Site Summary</h2>
                  <span className="px-space-sm py-0.5 rounded-full bg-secondary-fixed text-primary text-label-sm font-semibold">
                    {isDemo ? 'Demo' : 'MySQL'}
                  </span>
                </div>

                <div className="space-y-space-sm">
                  <div className="p-space-md rounded-xl bg-surface-container-low flex items-center justify-between">
                    <div className="flex items-center gap-space-sm">
                      <span className="material-symbols-outlined text-primary text-[20px]">thermostat</span>
                      <span className="text-body-md text-on-surface">Ambient Temp</span>
                    </div>
                    <span className="text-title-md font-bold text-on-surface">
                      {weather ? fmt(weather.temperature, '°C') : 'N/A'}
                    </span>
                  </div>

                  <div className="p-space-md rounded-xl bg-surface-container-low flex items-center justify-between">
                    <div className="flex items-center gap-space-sm">
                      <span className="material-symbols-outlined text-primary text-[20px]">wb_sunny</span>
                      <span className="text-body-md text-on-surface">Weather Irradiance</span>
                    </div>
                    <span className="text-title-md font-bold text-on-surface">
                      {weather ? fmt(weather.solar_irradiance, ' W/m²') : 'N/A'}
                    </span>
                  </div>

                  <div className="p-space-md rounded-xl bg-surface-container-low flex items-center justify-between">
                    <div className="flex items-center gap-space-sm">
                      <span className="material-symbols-outlined text-tertiary text-[20px]">warning</span>
                      <span className="text-body-md text-on-surface">Active Fault Alerts</span>
                    </div>
                    <span className="text-title-md font-bold text-on-surface">
                      {faults ? faults.active : 'N/A'}
                    </span>
                  </div>

                  <div className="p-space-md rounded-xl bg-surface-container-low flex items-center justify-between">
                    <div className="flex items-center gap-space-sm">
                      <span className="material-symbols-outlined text-error text-[20px]">error</span>
                      <span className="text-body-md text-on-surface">Critical Alerts</span>
                    </div>
                    <span className="text-title-md font-bold text-on-surface">
                      {faults ? faults.critical : 'N/A'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="pt-space-sm border-t border-surface-container flex flex-col gap-2">
                <button
                  onClick={() => navigate('/weather')}
                  className="w-full py-space-sm px-space-md rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-label-md font-medium transition-all text-center cursor-pointer"
                >
                  Open Weather Monitoring
                </button>
              </div>
            </div>
          </div>

          {/* String Telemetry Table */}
          <div className="bg-surface-container-lowest p-space-lg rounded-xl shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low">
            <div className="flex items-center justify-between mb-space-md">
              <div>
                <h3 className="text-headline-sm font-headline-sm text-on-surface">String &amp; Inverter Telemetry</h3>
                <p className="text-body-sm text-on-surface-variant">
                  Real string-level telemetry from MySQL (`solar_string_readings`)
                </p>
              </div>
              <button
                onClick={() => navigate('/solar-performance')}
                className="text-primary hover:underline text-label-md font-medium flex items-center gap-1 cursor-pointer"
              >
                <span>Full Matrix</span>
                <span className="material-symbols-outlined text-[16px]">chevron_right</span>
              </button>
            </div>

            {telemetryTable.length === 0 ? (
              <div className="py-8 text-center text-body-md text-on-surface-variant">
                No string-level or inverter-level telemetry recorded for this plant yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-surface-container-high text-label-sm font-medium text-on-surface-variant uppercase tracking-wider">
                      <th className="py-space-sm px-space-md">Identifier</th>
                      <th className="py-space-sm px-space-md">Location</th>
                      <th className="py-space-sm px-space-md">DC Voltage</th>
                      <th className="py-space-sm px-space-md">DC Current</th>
                      <th className="py-space-sm px-space-md">Power</th>
                      <th className="py-space-sm px-space-md">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-container text-body-md">
                    {telemetryTable.map((row) => (
                      <tr key={row.id} className="hover:bg-surface-container-low/60 transition-colors">
                        <td className="py-space-md px-space-md font-semibold text-on-surface">{row.id}</td>
                        <td className="py-space-md px-space-md text-on-surface-variant">{row.location}</td>
                        <td className="py-space-md px-space-md text-on-surface">{row.voltage}</td>
                        <td className="py-space-md px-space-md text-on-surface">{row.current}</td>
                        <td className="py-space-md px-space-md font-semibold text-primary">{row.power}</td>
                        <td className="py-space-md px-space-md">{row.status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
