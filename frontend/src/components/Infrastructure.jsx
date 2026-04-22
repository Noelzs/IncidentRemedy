import React from 'react';

export default function Infrastructure({ incidents }) {
  const services = {};
  incidents.forEach(i => {
    if (!services[i.service]) services[i.service] = [];
    services[i.service].push(i);
  });

  let healthy = 0, degraded = 0, down = 0;

  const cards = Object.entries(services).map(([name, incs]) => {
    const active = incs.filter(i => !['resolved', 'post-mortem'].includes(i.status));
    let state = 'healthy';
    if (active.some(i => i.severity === 'critical')) state = 'down';
    else if (active.some(i => i.severity === 'high')) state = 'degraded';

    if (state === 'healthy') healthy++;
    else if (state === 'degraded') degraded++;
    else down++;

    const colorClass = state === 'down' ? 'red' : state === 'degraded' ? 'yellow' : 'green';
    const statusIcon = state === 'down' ? '🔴 Down' : state === 'degraded' ? '🟡 Degraded' : '🟢 Healthy';

    return { name, incs, active, colorClass, statusIcon };
  });

  return (
    <div>
      <div className="infra-summary">
        <span className="summary-pill">🟢 Healthy: {healthy}</span>
        <span className="summary-pill">🟡 Degraded: {degraded}</span>
        <span className="summary-pill">🔴 Down: {down}</span>
      </div>
      <div className="infra-grid">
        {cards.length > 0 ? cards.map(({ name, incs, active, colorClass, statusIcon }) => (
          <div className={`infra-card ${colorClass}`} key={name}>
            <strong>{name}</strong>
            <div style={{ margin: '8px 0' }}>{statusIcon}</div>
            <div style={{ fontSize: 13, color: '#5c6b7a' }}>Incidents: {incs.length}</div>
            <div style={{ fontSize: 13, color: '#5c6b7a' }}>Active: {active.length}</div>
          </div>
        )) : <div>No services</div>}
      </div>
    </div>
  );
}
