import React, { useEffect, useState, useCallback } from 'react';
import { analyticsService, plantService } from '../services/api';
import NoPlantEmptyState from '../components/NoPlantEmptyState';

const PERIODS = ['daily', 'weekly', 'monthly', 'yearly', 'custom'];

function fmt(val, suffix = '') {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return 'N/A';
  return `${val}${suffix}`;
}

export default function AnalyticsReports() {
  const [plants, setPlants] = useState([]);
  const [selectedPlantId, setSelectedPlantId] = useState('');
  const [activePeriod, setActivePeriod] = useState('daily');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [dropdownOpen, setDropdownOpen] = useState(false);

  const [report, setReport] = useState(null);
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
        // Plant dropdown stays optional; analytics endpoint defaults to first registered plant
      });
  }, []);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    setNoOwnedPlant(false);
    try {
      const data = await analyticsService.getAnalyticsReports(
        activePeriod,
        selectedPlantId || null,
        activePeriod === 'custom' ? startDate || null : null,
        activePeriod === 'custom' ? endDate || null : null
      );
      setReport(data);
    } catch (err) {
      if (err.status === 404) {
        setNoOwnedPlant(true);
        setReport(null);
      } else {
        setError(err.message || 'Failed to load analytics report.');
        setReport(null);
      }
    } finally {
      setLoading(false);
    }
  }, [activePeriod, selectedPlantId, startDate, endDate]);

  useEffect(() => {
    if (activePeriod === 'custom' && (!startDate || !endDate)) {
      return;
    }
    loadAnalytics();
  }, [activePeriod, selectedPlantId, startDate, endDate, loadAnalytics]);

  const handleDownloadCsv = async () => {
    setDropdownOpen(false);
    try {
      await analyticsService.downloadCsv(
        activePeriod,
        selectedPlantId || null,
        activePeriod === 'custom' ? startDate || null : null,
        activePeriod === 'custom' ? endDate || null : null
      );
    } catch (err) {
      setError(err.message || 'Failed to export CSV report.');
    }
  };

  const handlePrintPdf = () => {
    setDropdownOpen(false);
    window.print();
  };

  const gen = report?.generation || {};
  const pred = report?.prediction_performance || {};
  const fault = report?.fault_analytics || {};
  const genTrend = gen.trend || [];
  const maxTrendPower = Math.max(
    ...genTrend.map((b) => (b.peak_power_kw ?? b.avg_power_kw ?? 0)),
    0
  );
  const compTrend = pred.comparison_trend || [];
  const maxCompPower = Math.max(
    ...compTrend.map((c) => Math.max(c.actual_kw ?? 0, c.predicted_kw ?? 0)),
    0
  );

  return (
    <div className="flex flex-col w-full pb-16 space-y-space-xl">
      {/* Header & Controls */}
      <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-space-md">
        <div className="flex flex-wrap items-center gap-space-sm">
          <div className="flex items-center gap-space-xs bg-surface-container-low p-space-xs rounded-xl border border-surface-container-high/60">
            {PERIODS.map((period) => (
              <button
                key={period}
                onClick={() => setActivePeriod(period)}
                className={`px-space-md py-space-sm rounded-lg text-label-md capitalize transition-all cursor-pointer ${
                  activePeriod === period
                    ? 'bg-primary text-on-primary font-bold shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                {period}
              </button>
            ))}
          </div>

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
        </div>

        <div className="flex items-center gap-space-md relative print:hidden">
          <button
            onClick={() => setDropdownOpen(!dropdownOpen)}
            className="flex items-center gap-space-sm bg-primary text-on-primary px-space-md py-space-sm rounded-xl text-label-lg hover:bg-surface-tint transition-all shadow-sm cursor-pointer"
          >
            <span className="material-symbols-outlined text-[20px]">download</span>
            <span>Export Report</span>
            <span className="material-symbols-outlined text-[16px]">expand_more</span>
          </button>

          {dropdownOpen && (
            <div className="absolute right-0 top-12 w-52 bg-surface-container-lowest rounded-xl shadow-xl z-50 p-space-xs flex flex-col gap-space-xs border border-surface-container-high">
              <button
                onClick={handleDownloadCsv}
                className="flex items-center gap-space-md px-space-md py-space-sm rounded-lg text-body-md text-on-surface hover:bg-surface-container-low transition-all text-left cursor-pointer"
              >
                <span className="material-symbols-outlined text-[18px] text-primary">csv</span>
                <span>CSV Spreadsheet</span>
              </button>
              <button
                onClick={handlePrintPdf}
                className="flex items-center gap-space-md px-space-md py-space-sm rounded-lg text-body-md text-on-surface hover:bg-surface-container-low transition-all text-left cursor-pointer"
              >
                <span className="material-symbols-outlined text-[18px] text-primary">picture_as_pdf</span>
                <span>Print / Save PDF</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Custom Date Range Pickers */}
      {activePeriod === 'custom' && (
        <div className="flex flex-wrap items-end gap-space-md bg-surface-container-lowest p-space-md rounded-xl border border-surface-container-low">
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
            Start Date
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="px-space-sm py-1.5 rounded-lg border border-surface-container-high bg-surface-container-low text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1 text-label-sm text-on-surface-variant">
            End Date
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="px-space-sm py-1.5 rounded-lg border border-surface-container-high bg-surface-container-low text-on-surface"
            />
          </label>
          <button
            onClick={loadAnalytics}
            disabled={!startDate || !endDate}
            className="px-space-md py-2 rounded-lg bg-primary text-on-primary text-label-md disabled:opacity-50 cursor-pointer"
          >
            Apply Range
          </button>
        </div>
      )}

      {/* Data Source Badge */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-body-sm text-on-surface-variant">
        <span>
          Source:{' '}
          <strong className="text-on-surface">
            {report?.data_source === 'mysql_database' ? 'MySQL Database (Real Records)' : 'Loading...'}
          </strong>
          {report?.plant ? ` — ${report.plant.name} (${report.plant.id})` : ''}
        </span>
        <span className="capitalize">Period: {activePeriod}</span>
      </div>

      {/* Loading / Error States */}
      {loading && (
        <div className="bg-surface-container-lowest rounded-xl p-space-xl border border-surface-container-low text-center text-body-md text-on-surface-variant">
          Loading analytics from MySQL...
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
            loadAnalytics();
          }}
        />
      )}

      {!loading && error && (
        <div className="bg-error-container/30 text-error rounded-xl p-space-lg border border-error/30 flex items-center justify-between gap-4">
          <span>{error}</span>
          <button
            onClick={loadAnalytics}
            className="px-space-md py-1.5 rounded-lg bg-primary text-on-primary text-label-sm cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {!loading && !error && report && (
        <>
          {/* Section A: Energy Generation KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-lg">
            <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low">
              <div className="flex items-center justify-between mb-space-sm">
                <span className="text-label-md text-on-surface-variant uppercase tracking-wider">Total Energy</span>
                <span className="material-symbols-outlined text-[20px] text-primary">bolt</span>
              </div>
              <div className="text-headline-lg font-headline-lg text-on-surface">
                {fmt(gen.total_energy_kwh, ' kWh')}
              </div>
              <div className="text-body-sm text-on-surface-variant mt-1">
                {gen.total_energy_kwh === null ? 'Unavailable in stored readings' : 'Sum of valid readings'}
              </div>
            </div>

            <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low">
              <div className="flex items-center justify-between mb-space-sm">
                <span className="text-label-md text-on-surface-variant uppercase tracking-wider">Avg AC Power</span>
                <span className="material-symbols-outlined text-[20px] text-primary">speed</span>
              </div>
              <div className="text-headline-lg font-headline-lg text-on-surface">
                {fmt(gen.avg_power_kw, ' kW')}
              </div>
              <div className="text-body-sm text-on-surface-variant mt-1">
                Real, non-simulated readings
              </div>
            </div>

            <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low">
              <div className="flex items-center justify-between mb-space-sm">
                <span className="text-label-md text-on-surface-variant uppercase tracking-wider">Peak AC Power</span>
                <span className="material-symbols-outlined text-[20px] text-primary">trending_up</span>
              </div>
              <div className="text-headline-lg font-headline-lg text-on-surface">
                {fmt(gen.peak_power_kw, ' kW')}
              </div>
              <div className="text-body-sm text-on-surface-variant mt-1">
                Maximum valid reading
              </div>
            </div>

            <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low">
              <div className="flex items-center justify-between mb-space-sm">
                <span className="text-label-md text-on-surface-variant uppercase tracking-wider">Valid Readings</span>
                <span className="material-symbols-outlined text-[20px] text-primary">database</span>
              </div>
              <div className="text-headline-lg font-headline-lg text-on-surface">
                {gen.reading_count ?? 0}
              </div>
              <div className="text-body-sm text-on-surface-variant mt-1">
                Excluded warnings &amp; simulated
              </div>
            </div>
          </div>

          {/* Generation Trend Chart */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-space-sm mb-space-lg">
              <div>
                <h3 className="text-headline-sm font-headline-sm text-on-surface">Generation Trend</h3>
                <p className="text-body-sm text-on-surface-variant">
                  Average and peak AC power aggregated by {activePeriod} bucket from MySQL
                </p>
              </div>
              <div className="flex items-center gap-space-md text-label-sm">
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-sm bg-primary"></span>
                  <span className="text-on-surface font-medium">Avg Power (kW)</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="w-3 h-3 rounded-sm bg-secondary-container"></span>
                  <span className="text-on-surface-variant">Peak Power (kW)</span>
                </div>
              </div>
            </div>

            {genTrend.length === 0 ? (
              <div className="py-12 text-center text-body-md text-on-surface-variant">
                No valid solar readings available for the selected plant and period.
              </div>
            ) : (
              <div className="w-full h-64 flex items-end justify-around gap-3 pt-8 pb-4 border-b border-surface-container overflow-x-auto">
                {genTrend.map((bar, idx) => {
                  const avgH = maxTrendPower > 0 ? ((bar.avg_power_kw ?? 0) / maxTrendPower) * 100 : 0;
                  const peakH = maxTrendPower > 0 ? ((bar.peak_power_kw ?? 0) / maxTrendPower) * 100 : 0;
                  return (
                    <div key={idx} className="flex-1 min-w-[60px] flex flex-col items-center gap-2 h-full justify-end group">
                      <div className="text-xs text-on-surface-variant opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
                        {fmt(bar.avg_power_kw, ' kW')}
                      </div>
                      <div className="w-full max-w-[48px] flex items-end gap-1.5 h-44 justify-center">
                        <div
                          className="w-1/2 bg-primary rounded-t-md hover:bg-surface-tint transition-all"
                          style={{ height: `${Math.max(4, Math.min(100, avgH))}%` }}
                          title={`Avg: ${fmt(bar.avg_power_kw, ' kW')}`}
                        />
                        <div
                          className="w-1/2 bg-secondary-container rounded-t-md hover:bg-secondary transition-all"
                          style={{ height: `${Math.max(4, Math.min(100, peakH))}%` }}
                          title={`Peak: ${fmt(bar.peak_power_kw, ' kW')}`}
                        />
                      </div>
                      <span className="text-label-sm text-on-surface font-medium whitespace-nowrap">{bar.label}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Section B & C: Prediction Performance */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low space-y-space-lg">
            <div>
              <h3 className="text-headline-sm font-headline-sm text-on-surface">Prediction Performance</h3>
              <p className="text-body-sm text-on-surface-variant">
                Metrics computed from matched actual vs. predicted power records only (simulated excluded)
              </p>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-5 gap-space-md">
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Evaluated</div>
                <div className="text-title-lg font-bold text-on-surface">{pred.evaluated_count ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">MAE (kW)</div>
                <div className="text-title-lg font-bold text-on-surface">{fmt(pred.mae_kw)}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">RMSE (kW)</div>
                <div className="text-title-lg font-bold text-on-surface">{fmt(pred.rmse_kw)}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">MAPE (%)</div>
                <div className="text-title-lg font-bold text-on-surface">{fmt(pred.mape_pct, '%')}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Accuracy</div>
                <div className="text-title-lg font-bold text-on-surface">{fmt(pred.accuracy_pct, '%')}</div>
              </div>
            </div>

            {compTrend.length === 0 ? (
              <div className="py-6 text-center text-body-md text-on-surface-variant">
                No matched actual vs. predicted records available yet.
              </div>
            ) : (
              <div className="space-y-3">
                {compTrend.map((row, idx) => (
                  <div key={idx} className="flex flex-col sm:flex-row sm:items-center gap-2 text-body-sm">
                    <span className="w-36 text-on-surface-variant shrink-0">{row.label}</span>
                    <div className="flex-1 flex flex-col gap-1">
                      <div className="flex items-center gap-2">
                        <span className="w-16 text-xs text-on-surface">Actual</span>
                        <div className="flex-1 bg-surface-container-low h-3 rounded-full overflow-hidden">
                          <div
                            className="bg-primary h-full rounded-full"
                            style={{ width: `${maxCompPower > 0 ? (row.actual_kw / maxCompPower) * 100 : 0}%` }}
                          />
                        </div>
                        <span className="w-20 text-right font-medium">{row.actual_kw} kW</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="w-16 text-xs text-on-surface-variant">Predicted</span>
                        <div className="flex-1 bg-surface-container-low h-3 rounded-full overflow-hidden">
                          <div
                            className="bg-secondary-container h-full rounded-full"
                            style={{ width: `${maxCompPower > 0 ? (row.predicted_kw / maxCompPower) * 100 : 0}%` }}
                          />
                        </div>
                        <span className="w-20 text-right text-on-surface-variant">{row.predicted_kw} kW</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Section D: Fault Analytics */}
          <div className="bg-surface-container-lowest rounded-xl p-space-lg shadow-sm border border-surface-container-low space-y-space-md">
            <div>
              <h3 className="text-headline-sm font-headline-sm text-on-surface">Fault Analytics</h3>
              <p className="text-body-sm text-on-surface-variant">
                Summary of persistent fault alerts stored in MySQL
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-space-md">
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Total</div>
                <div className="text-title-lg font-bold text-on-surface">{fault.total_alerts ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Critical</div>
                <div className="text-title-lg font-bold text-error">{fault.critical_count ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Warning</div>
                <div className="text-title-lg font-bold text-on-surface">{fault.warning_count ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Info</div>
                <div className="text-title-lg font-bold text-on-surface">{fault.info_count ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Active</div>
                <div className="text-title-lg font-bold text-primary">{fault.active_count ?? 0}</div>
              </div>
              <div className="p-space-md rounded-lg bg-surface-container-low">
                <div className="text-label-sm text-on-surface-variant">Resolved</div>
                <div className="text-title-lg font-bold text-on-surface">{fault.resolved_count ?? 0}</div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
