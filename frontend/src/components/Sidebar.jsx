import React from 'react';

export default function Sidebar({ incidents }) {
  const services = {};
  incidents.forEach(i => { services[i.service] = (services[i.service] || 0) + 1; });
  const topServices = Object.entries(services).sort((a, b) => b[1] - a[1]).slice(0, 5);

  return (
    <div>
      <div className="widget">
        <div className="widget-title">👥 On-Call Rotation</div>
        <div className="oncall-card">
          <div className="oncall-avatar">AC</div>
          <div className="oncall-info">
            <div className="oncall-name">Alice Chen (L1)</div>
            <div className="oncall-role">Bob Smith (L2) • Carol Davis (L3)</div>
          </div>
        </div>
        <div style={{ marginTop: 12, fontSize: 13, color: '#5c6b7a' }}>
          📞 +1 (555) 555-0123<br />✉️ alice@example.com
        </div>
        <div style={{ marginTop: 12, fontSize: 12, color: '#5c6b7a', borderTop: '1px solid #e8ecf2', paddingTop: 12 }}>
          ⏰ Escalation: L1 → L2 after 15s<br />
          🔔 Notifications: Slack + SMS (L1), Email (L2)
        </div>
      </div>

      <div className="widget">
        <div className="widget-title">🔧 Top Services</div>
        {topServices.length > 0 ? topServices.map(([s, c]) => (
          <div key={s} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0' }}>
            <span>{s}</span><span>{c}</span>
          </div>
        )) : <span>—</span>}
      </div>
    </div>
  );
}
