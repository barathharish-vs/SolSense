import React, { useEffect, useState, useCallback } from 'react';
import { plantService, solarPerformanceService } from '../services/api';
import NoPlantEmptyState from '../components/NoPlantEmptyState';

function fmt(val, suffix = '') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'N/A';
  return `${val}${suffix}`;
}

export default function SolarPerformance() {
  const [plants, setPlants] = useState([]);
  const [selectedPlantId, setSelectedPlantId] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [data, setData] = useState(null);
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
      .catch(() => {});
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    setNoOwnedPlant(false);
    try {
      const res = await solarPerformanceService.getPerformanceData(
        selectedPlantId || null,
        startDate || null,
        endDate || null
      );
      setData(res);
    } catch (err) {
      if (err.status === 404) {
        setNoOwnedPlant(true);
        setData(null);
      } else {
        setError(err.message || 'Failed to load solar performance data.');
        setData(null);
      }
    } finally {
      setLoading(false);
    }
  }, [selectedPlantId, startDate, endDate]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const summary = data?.summary || {};
  const readings = data?.readings || [];
  const dailyTrend = data?.daily_trend || [];
  const comparisons = data?.comparisons || [];
  const strings = data?.strings || [];
  const isDemo = Boolean(data?.is_demonstration_data);

  return (
    <div className="flex flex-col w-full pb-16 space-y-space-xl">
      {/* Top Header Section */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-space-md">
        <div>
          <span className="text-label-sm font-label-sm uppercase tracking-wider text-primary mb-space-xs block">
            {isDemo ? 'DEMO FALLBACK' : 'MYSQL DATABASE'}
            {data?.plant_name ? ` • ${data.plant_name}` : ''}
          </span>
          <h1 className="text-headline-lg font-headline-lg text-on-surface">Solar Performance Matrix</h1>
          {data?.latest_timestamp && (
            <p className="text-body-sm text-on-surface-variant">
              Latest reading: {data.latest_timestamp.replace('T', ' ').slice(0, 19)}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-space-sm">
          {plants.length > 0 && (
            <select
              value={selectedPlantId}
              onChange={(e) => setSelectedPlantId(e.target.value)}
              className="px-space-md py-space-sm rounded-xl border border-surface-container-high bg-surface-container-lowest text-label-md text-on-surface"
            >
              {plants.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.id})
                </option>
              ))}
            </select>
          )}
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="px-space-sm py-space-sm rounded-xl border border-surface-container-high bg-surface-container-lowest text-body-sm text-on-surface"
            aria-label="Start date"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="px-space-sm py-space-sm rounded-xl border border-surface-container-high bg-surface-container-lowest text-body-sm text-on-surface"
            aria-label="End date"
          />
          {(startDate || endDate) && (
            <button
              onClick={() => {
                setStartDate('');
                setEndDate('');
              }}
              className="px-space-md py-space-sm rounded-xl bg-surface-container-high text-label-sm text-on-surface cursor-pointer"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {loading && (
        <div className="bg-surface-container-lowest p-space-xl rounded-xl border border-surface-container-low text-center text-body-md text-on-surface-variant">
          Loading solar performance from MySQL...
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
            loadData();
          }}
        />
      )}

      {!loading && error && (
        <div className="bg-error-container/30 text-error p-space-lg rounded-xl border border-error/30 flex items-center justify-between gap-4">
          <span>{error}</span>
          <button
            onClick={loadData}
            className="px-space-md py-1.5 rounded-lg bg-primary text-on-primary text-label-sm cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && data && (
        <>
          {/* Summary Metric Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-space-md">
            {[
              { label: 'AC Power', value: summary.actual_power || 'N/A', sub: summary.actual_power_delta || 'Latest', icon: 'solar_power' },
              { label: 'DC Voltage', value: summary.dc_voltage || 'N/A', sub: summary.dc_voltage_delta || '', icon: 'bolt' },
              { label: 'DC Current', value: summary.string_current || 'N/A', sub: summary.string_current_status || '', icon: 'electric_meter' },
              { label: 'Irradiance', value: summary.irradiance || 'N/A', sub: 'POA / Solar', icon: 'wb_sunny' },
              { label: 'Panel Temp', value: summary.panel_temperature || 'N/A', sub: 'Module', icon: 'thermostat' },
              { label: 'Predicted', value: summary.predicted_power || 'N/A', sub: summary.model_tag || '', icon: 'query_stats' },
            ].map((card) => (
              <div
                key={card.label}
                className="bg-surface-container-low rounded-xl p-space-lg flex flex-col justify-between shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60"
              >
                <div className="flex items-center justify-between mb-space-sm">
                  <span className="text-label-sm font-label-md text-on-surface-variant">{card.label}</span>
                  <span className="p-space-xs bg-primary-fixed/20 text-primary rounded-lg flex items-center justify-center">
                    <span className="material-symbols-outlined text-[18px]">{card.icon}</span>
                  </span>
                </div>
                <div className="text-title-lg font-bold text-on-surface">{card.value}</div>
                <div className="text-xs text-on-surface-variant mt-1">{card.sub}</div>
              </div>
            ))}
          </div>

          {/* Daily Trend */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low">
            <h3 className="text-headline-sm font-headline-sm text-on-surface mb-space-sm">Daily Performance Trends</h3>
            {dailyTrend.length === 0 ? (
              <p className="text-body-md text-on-surface-variant py-4">No valid daily trend records available.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-surface-container-high text-label-sm font-medium text-on-surface-variant uppercase tracking-wider">
                      <th className="py-space-sm px-space-md">Date</th>
                      <th className="py-space-sm px-space-md">Avg AC Power</th>
                      <th className="py-space-sm px-space-md">Peak AC Power</th>
                      <th className="py-space-sm px-space-md">Avg DC Power</th>
                      <th className="py-space-sm px-space-md">Avg Irradiance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-container text-body-md">
                    {dailyTrend.map((d) => (
                      <tr key={d.date}>
                        <td className="py-space-sm px-space-md font-medium">{d.date}</td>
                        <td className="py-space-sm px-space-md">{fmt(d.avg_ac_power_kw, ' kW')}</td>
                        <td className="py-space-sm px-space-md">{fmt(d.peak_ac_power_kw, ' kW')}</td>
                        <td className="py-space-sm px-space-md">{fmt(d.avg_dc_power_kw, ' kW')}</td>
                        <td className="py-space-sm px-space-md">{fmt(d.avg_irradiance_wm2, ' W/m²')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Historical Readings Table */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low">
            <h3 className="text-headline-sm font-headline-sm text-on-surface mb-space-sm">Historical Solar Readings</h3>
            {readings.length === 0 ? (
              <p className="text-body-md text-on-surface-variant py-4">No historical solar readings found for this filter.</p>
            ) : (
              <div className="overflow-x-auto max-h-96 overflow-y-auto">
                <table className="w-full text-left border-collapse">
                  <thead className="sticky top-0 bg-surface-container-lowest">
                    <tr className="border-b border-surface-container-high text-label-sm font-medium text-on-surface-variant uppercase tracking-wider">
                      <th className="py-space-sm px-space-md">Timestamp</th>
                      <th className="py-space-sm px-space-md">AC Power</th>
                      <th className="py-space-sm px-space-md">DC Power</th>
                      <th className="py-space-sm px-space-md">Voltage</th>
                      <th className="py-space-sm px-space-md">Current</th>
                      <th className="py-space-sm px-space-md">Irradiance</th>
                      <th className="py-space-sm px-space-md">Panel Temp</th>
                      <th className="py-space-sm px-space-md">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-container text-body-sm">
                    {readings.map((r, idx) => (
                      <tr key={idx} className="hover:bg-surface-container-low/50">
                        <td className="py-space-xs px-space-md whitespace-nowrap">{r.timestamp.replace('T', ' ').slice(0, 19)}</td>
                        <td className="py-space-xs px-space-md font-medium">{fmt(r.ac_power_kw, ' kW')}</td>
                        <td className="py-space-xs px-space-md">{fmt(r.dc_power_kw, ' kW')}</td>
                        <td className="py-space-xs px-space-md">{fmt(r.dc_voltage_v, ' V')}</td>
                        <td className="py-space-xs px-space-md">{fmt(r.dc_current_a, ' A')}</td>
                        <td className="py-space-xs px-space-md">{fmt(r.irradiance_wm2, ' W/m²')}</td>
                        <td className="py-space-xs px-space-md">{fmt(r.panel_temp_c, ' °C')}</td>
                        <td className="py-space-xs px-space-md capitalize">{r.validation_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Actual vs Predicted Comparison */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-low">
            <h3 className="text-headline-sm font-headline-sm text-on-surface mb-space-sm">Actual vs. Predicted Power</h3>
            {comparisons.length === 0 ? (
              <p className="text-body-md text-on-surface-variant py-4">
                No matched actual vs. predicted records available yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-surface-container-high text-label-sm font-medium text-on-surface-variant uppercase tracking-wider">
                      <th className="py-space-sm px-space-md">Timestamp</th>
                      <th className="py-space-sm px-space-md">Actual (kW)</th>
                      <th className="py-space-sm px-space-md">Predicted (kW)</th>
                      <th className="py-space-sm px-space-md">Deviation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-container text-body-sm">
                    {comparisons.map((c, idx) => (
                      <tr key={idx}>
                        <td className="py-space-xs px-space-md">{c.timestamp.replace('T', ' ').slice(0, 19)}</td>
                        <td className="py-space-xs px-space-md font-medium">{c.actual_kw}</td>
                        <td className="py-space-xs px-space-md">{c.predicted_kw}</td>
                        <td className="py-space-xs px-space-md">{fmt(c.deviation_percent, '%')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* String Level Telemetry */}
          <div className="bg-surface-container-low rounded-xl p-space-lg shadow-[0px_2px_8px_rgba(32,41,35,0.04)] border border-surface-container-high/60">
            <h3 className="text-headline-sm font-headline-sm text-on-surface mb-space-sm">String-Level Telemetry</h3>
            {strings.length === 0 ? (
              <p className="text-body-md text-on-surface-variant py-4">
                No string-level telemetry available in MySQL for this plant.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-surface-container-high text-label-sm font-medium text-on-surface-variant uppercase tracking-wider">
                      <th className="py-space-sm px-space-md">String ID</th>
                      <th className="py-space-sm px-space-md">DC Voltage (V)</th>
                      <th className="py-space-sm px-space-md">Current (A)</th>
                      <th className="py-space-sm px-space-md">Power (kW)</th>
                      <th className="py-space-sm px-space-md">Cell Temp (°C)</th>
                      <th className="py-space-sm px-space-md">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-container text-body-md">
                    {strings.map((str) => (
                      <tr key={str.id}>
                        <td className="py-space-md px-space-md font-semibold text-on-surface">{str.id}</td>
                        <td className="py-space-md px-space-md">{fmt(str.voltage, ' V')}</td>
                        <td className="py-space-md px-space-md">{fmt(str.current, ' A')}</td>
                        <td className="py-space-md px-space-md font-semibold text-primary">{fmt(str.power, ' kW')}</td>
                        <td className="py-space-md px-space-md">{fmt(str.temp, ' °C')}</td>
                        <td className="py-space-md px-space-md">
                          <span
                            className={`inline-flex items-center px-space-sm py-0.5 rounded-full text-label-sm font-medium ${
                              str.status === 'Optimal'
                                ? 'bg-secondary-fixed text-on-secondary-fixed'
                                : 'bg-tertiary-fixed text-on-tertiary-fixed'
                            }`}
                          >
                            <span
                              className={`w-1.5 h-1.5 rounded-full mr-1.5 ${
                                str.status === 'Optimal' ? 'bg-primary' : 'bg-tertiary'
                              }`}
                            ></span>
                            {str.status}
                          </span>
                        </td>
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
