import React, { useEffect, useState } from 'react';
import { faultDetectionService } from '../services/api';
import NoPlantEmptyState from '../components/NoPlantEmptyState';

export default function FaultDetection() {
  const [filterSeverity, setFilterSeverity] = useState('all');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [evaluating, setEvaluating] = useState(false);
  const [evalFeedback, setEvalFeedback] = useState(null);
  const [error, setError] = useState(null);
  const [noOwnedPlant, setNoOwnedPlant] = useState(false);

  const loadFaults = async (filter) => {
    setLoading(true);
    setError(null);
    setNoOwnedPlant(false);
    try {
      const res = await faultDetectionService.getFaultEvents(filter);
      setData(res);
    } catch (err) {
      if (err.status === 404) {
        setNoOwnedPlant(true);
        setData(null);
      } else {
        setError(err.message || 'Unable to connect to SolSense faults API.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFaults(filterSeverity);
  }, [filterSeverity]);

  const handleEvaluate = async () => {
    setEvaluating(true);
    setEvalFeedback(null);
    setError(null);
    try {
      const res = await faultDetectionService.evaluateFaults();
      const evaluated = res?.evaluated_predictions ?? 0;
      const created = res?.created_count ?? 0;
      const duplicates = res?.skipped_duplicates ?? 0;
      const simulated = res?.skipped_simulated ?? 0;
      const reconciled = res?.reconciliation?.updated ?? 0;
      setEvalFeedback({
        evaluated,
        created,
        duplicates,
        simulated,
        reconciled,
        timestamp: new Date().toLocaleTimeString(),
      });
      await loadFaults(filterSeverity);
    } catch (err) {
      setError(err.message || 'Failed to evaluate plant faults.');
    } finally {
      setEvaluating(false);
    }
  };

  const handleStatusUpdate = async (alertId, newStatus) => {
    try {
      await faultDetectionService.updateAlertStatus(alertId, newStatus);
      await loadFaults(filterSeverity);
    } catch (err) {
      setError(err.message || 'Failed to update alert status.');
    }
  };

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center py-24 text-on-surface-variant">
        <span className="material-symbols-outlined text-[36px] text-primary animate-spin mb-2">progress_activity</span>
        <p className="text-body-md">Loading fault alerts from MySQL...</p>
      </div>
    );
  }

  if (noOwnedPlant) {
    return (
      <NoPlantEmptyState
        onPlantCreated={() => {
          setNoOwnedPlant(false);
          loadFaults(filterSeverity);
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
            <h2 className="text-headline-sm font-headline-sm text-error">Faults API Error</h2>
            <p className="text-body-sm text-on-surface-variant">{error}</p>
          </div>
        </div>
        <button
          onClick={() => loadFaults(filterSeverity)}
          className="bg-primary text-on-primary px-space-md py-space-sm rounded-xl text-label-md font-medium cursor-pointer"
        >
          Retry
        </button>
      </div>
    );
  }

  const anomalies = data?.anomalies || [];

  return (
    <div className="flex flex-col w-full pb-16 space-y-space-xl">
      {/* Top Overview Banner & Metrics Bento */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-lg">
        {/* Status Card (4 cols) */}
        <div className="lg:col-span-4 bg-surface-container-low rounded-xl p-space-lg flex flex-col justify-between shadow-sm relative overflow-hidden border border-surface-container-high/60">
          <div>
            <div className="flex items-center justify-between mb-space-md">
              <span className="text-label-lg font-label-lg text-on-surface-variant uppercase tracking-wider">
                Alert Evaluator
              </span>
              <span className="px-space-md py-space-xs bg-primary-container text-on-primary-container rounded-full text-label-md flex items-center gap-space-xs">
                <span className="material-symbols-outlined text-[16px]">verified</span>
                MySQL
              </span>
            </div>
            <div className="flex items-baseline gap-space-md">
              <h2 className="text-headline-lg font-headline-lg text-on-surface">
                {data?.health_score || 'N/A'}
              </h2>
            </div>
            <p className="text-body-sm text-on-surface-variant mt-1">
              Health index unavailable without string-level telemetry.
            </p>
          </div>
          <div className="mt-space-lg pt-space-md">
            <button
              onClick={handleEvaluate}
              disabled={evaluating}
              className="w-full bg-primary hover:bg-surface-tint text-on-primary py-space-sm px-space-md rounded-xl text-label-md font-medium transition-all cursor-pointer disabled:opacity-70"
            >
              {evaluating ? 'Evaluating Predictions...' : 'Run Fault Evaluation'}
            </button>
          </div>
        </div>

        {/* Active Diagnostics Quick Stats (8 cols) */}
        <div className="lg:col-span-8 bg-surface-container-low rounded-xl p-space-lg shadow-sm grid grid-cols-1 md:grid-cols-3 gap-space-lg border border-surface-container-high/60">
          <div className="flex flex-col justify-between p-space-md bg-surface-container-lowest rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-on-surface-variant mb-space-sm">
              <span className="text-label-md uppercase tracking-wider font-label-md">Critical Alerts</span>
              <span className="material-symbols-outlined text-error">error</span>
            </div>
            <div>
              <div className="text-headline-md font-headline-md text-on-surface">
                {data?.critical_count ?? 0}
              </div>
              <span className="text-body-sm text-on-surface-variant">From MySQL fault_alerts</span>
            </div>
          </div>

          <div className="flex flex-col justify-between p-space-md bg-surface-container-lowest rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-on-surface-variant mb-space-sm">
              <span className="text-label-md uppercase tracking-wider font-label-md">Warnings</span>
              <span className="material-symbols-outlined text-tertiary">warning</span>
            </div>
            <div>
              <div className="text-headline-md font-headline-md text-on-surface">
                {data?.warning_count ?? 0}
              </div>
              <span className="text-body-sm text-on-surface-variant">Deviation warnings</span>
            </div>
          </div>

          <div className="flex flex-col justify-between p-space-md bg-surface-container-lowest rounded-xl shadow-xs">
            <div className="flex items-center justify-between text-on-surface-variant mb-space-sm">
              <span className="text-label-md uppercase tracking-wider font-label-md">Total Filtered</span>
              <span className="material-symbols-outlined text-primary">list_alt</span>
            </div>
            <div>
              <div className="text-headline-md font-headline-md text-on-surface">
                {data?.total_anomalies ?? 0}
              </div>
              <span className="text-body-sm text-on-surface-variant">Filter: {filterSeverity}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Evaluation Feedback Banner */}
      {evalFeedback && (
        <div className="bg-secondary-fixed/70 border border-primary/20 rounded-xl px-space-lg py-space-md flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-on-secondary-fixed">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-[20px]">check_circle</span>
            <span className="text-body-md font-medium">
              Fault evaluation completed ({evalFeedback.timestamp}): evaluated{' '}
              <strong>{evalFeedback.evaluated}</strong> prediction(s), created{' '}
              <strong>{evalFeedback.created}</strong> alert(s), skipped{' '}
              <strong>{evalFeedback.duplicates}</strong> duplicate(s)
              {evalFeedback.simulated > 0 ? `, skipped ${evalFeedback.simulated} simulated` : ''}
              {evalFeedback.reconciled > 0 ? `, reconciled ${evalFeedback.reconciled} actual(s)` : ''}.
            </span>
          </div>
          <button
            onClick={() => setEvalFeedback(null)}
            className="text-label-sm font-medium text-on-secondary-fixed/80 hover:text-on-secondary-fixed cursor-pointer self-end sm:self-auto"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Events Section Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-space-md">
        <div>
          <h3 className="text-headline-md font-headline-md text-on-surface">Fault Alerts</h3>
          <p className="text-body-md text-on-surface-variant">
            Persistent alerts evaluated from prediction deviations (simulated readings excluded).
          </p>
        </div>
        <div className="flex items-center gap-space-xs bg-surface-container p-space-xs rounded-xl">
          {['all', 'critical', 'warning'].map((sev) => (
            <button
              key={sev}
              onClick={() => setFilterSeverity(sev)}
              className={`px-space-md py-space-xs rounded-lg text-label-md font-label-md capitalize transition-all cursor-pointer ${
                filterSeverity === sev
                  ? 'bg-surface text-on-surface shadow-sm font-semibold'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Alert Cards or Empty State */}
      {anomalies.length === 0 ? (
        <div className="bg-surface-container-low rounded-xl p-space-xl text-center border border-surface-container-high/60 space-y-3">
          <span className="material-symbols-outlined text-[40px] text-primary">verified_user</span>
          <h2 className="text-headline-md font-headline-md text-on-surface">No fault alerts recorded</h2>
          <p className="text-body-md text-on-surface-variant max-w-md mx-auto">
            No persistent alerts match the current filter in MySQL. Click "Run Fault Evaluation" to scan prediction deviations.
          </p>
        </div>
      ) : (
        <div className="space-y-space-md">
          {anomalies.map((item) => (
            <div
              key={item.id}
              className="bg-surface-container-low rounded-xl p-space-lg shadow-sm border border-surface-container-high/60 flex flex-col md:flex-row md:items-center justify-between gap-space-md"
            >
              <div className="flex items-start gap-space-md">
                <div
                  className={`p-space-sm rounded-xl shrink-0 mt-1 ${
                    item.severity === 'critical'
                      ? 'bg-error-container text-on-error-container'
                      : 'bg-tertiary-container text-on-tertiary-container'
                  }`}
                >
                  <span className="material-symbols-outlined text-[24px]">
                    {item.severity === 'critical' ? 'error' : 'warning'}
                  </span>
                </div>
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-space-sm">
                    <span className="text-headline-sm font-headline-sm text-on-surface">{item.fault_category}</span>
                    <span
                      className={`px-space-sm py-0.5 rounded-full text-label-sm font-medium uppercase ${
                        item.severity === 'critical'
                          ? 'bg-error text-on-error'
                          : 'bg-tertiary text-on-tertiary'
                      }`}
                    >
                      {item.severity}
                    </span>
                    <span className="text-body-sm text-on-surface-variant">• {item.timestamp}</span>
                  </div>
                  <p className="text-body-sm text-on-surface-variant">{item.description}</p>
                </div>
              </div>

              <div className="flex flex-row md:flex-col items-center md:items-end justify-between gap-space-sm shrink-0 border-t md:border-t-0 border-surface-container-high pt-space-sm md:pt-0">
                <span className="px-space-md py-1 rounded-full bg-surface text-on-surface text-label-sm font-medium border border-surface-container-high">
                  {item.status}
                </span>
                <div className="flex gap-2">
                  {item.status !== 'Acknowledged' && item.status !== 'Resolved' && (
                    <button
                      onClick={() => handleStatusUpdate(item.id, 'Acknowledged')}
                      className="bg-primary hover:bg-surface-tint text-on-primary px-space-md py-space-xs rounded-xl text-label-md font-medium transition-all shadow-xs cursor-pointer"
                    >
                      Acknowledge
                    </button>
                  )}
                  {item.status !== 'Resolved' && (
                    <button
                      onClick={() => handleStatusUpdate(item.id, 'Resolved')}
                      className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface px-space-md py-space-xs rounded-xl text-label-md font-medium transition-all cursor-pointer"
                    >
                      Resolve
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
