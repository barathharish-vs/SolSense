/**
 * Stale-data freshness helper for SolSense monitoring views.
 * Never claims old or missing readings are live.
 */
export function getFreshnessStatus(timestampIso, { isDemo = false, maxAgeMinutes = 15 } = {}) {
  if (isDemo) {
    return { label: 'Demo', tone: 'demo', ageText: 'Demonstration data' };
  }
  if (!timestampIso) {
    return { label: 'Offline', tone: 'offline', ageText: 'No timestamp' };
  }
  const ts = new Date(timestampIso);
  if (Number.isNaN(ts.getTime())) {
    return { label: 'Offline', tone: 'offline', ageText: 'Invalid timestamp' };
  }
  const diffMs = Date.now() - ts.getTime();
  if (diffMs < 0) {
    return { label: 'Live', tone: 'live', ageText: 'Just now' };
  }
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin <= maxAgeMinutes) {
    return { label: 'Live', tone: 'live', ageText: diffMin < 1 ? 'Just now' : `${diffMin}m ago` };
  }
  const diffHours = Math.floor(diffMin / 60);
  if (diffHours < 48) {
    return { label: 'Stale', tone: 'stale', ageText: `${diffHours}h ago` };
  }
  const diffDays = Math.floor(diffHours / 24);
  return { label: 'Stale', tone: 'stale', ageText: `${diffDays}d ago` };
}
