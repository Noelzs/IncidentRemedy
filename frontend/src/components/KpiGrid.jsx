import React from 'react';
import { isActive } from '../utils/helpers';

export default function KpiGrid({ incidents, analytics }) {
  const active = incidents.filter(isActive);
  const resolved = incidents.filter(i => i.status === 'resolved');
  const critical = incidents.filter(i => i.severity === 'critical' && isActive(i));

  let mttr = '—';
  if (analytics?.mttr_seconds) {
    const m = Math.floor(analytics.mttr_seconds / 60);
    const s = Math.floor(analytics.mttr_seconds % 60);
    mttr = `${m}m ${s}s`;
  }

  const kpis = [
    { label: 'Total Incidents', value: incidents.length },
    { label: 'Active Incidents', value: active.length },
    { label: 'Resolved Today', value: resolved.length },
    { label: 'Critical (P1)', value: critical.length },
    { label: 'Avg MTTR', value: mttr },
  ];

  return (
    <div className="kpi-grid">
      {kpis.map(({ label, value }) => (
        <div className="kpi-card" key={label}>
          <div className="kpi-label">{label}</div>
          <div className="kpi-value">{value}</div>
        </div>
      ))}
    </div>
  );
}
