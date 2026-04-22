import React from 'react';

const ROTATION = [
  { day: 'Mon', name: 'Alice', initials: 'AC' },
  { day: 'Tue', name: 'Alice', initials: 'AC' },
  { day: 'Wed', name: 'Alice', initials: 'AC' },
  { day: 'Thu', name: 'Bob', initials: 'BS' },
  { day: 'Fri', name: 'Bob', initials: 'BS' },
  { day: 'Sat', name: 'Carol', initials: 'CD' },
  { day: 'Sun', name: 'Carol', initials: 'CD' },
];

const CHAIN = [
  { name: 'Alice Chen', role: 'L1 - Primary', email: 'alice@example.com', delay: 'Immediate' },
  { name: 'Bob Smith', role: 'L2 - Secondary', email: 'bob@example.com', delay: 'After 15min' },
  { name: 'Carol Davis', role: 'L3 - Manager', email: 'carol@example.com', delay: 'After 30min' },
];

export default function OnCall() {
  const today = new Date().getDay();
  const todayIdx = today === 0 ? 6 : today - 1;

  return (
    <div>
      <div className="widget">
        <div className="widget-title">Weekly Rotation</div>
        <div className="calendar-grid">
          {ROTATION.map((d, i) => (
            <div className={`calendar-day ${i === todayIdx ? 'today' : ''}`} key={d.day}>
              <div style={{ fontWeight: 600 }}>{d.day}</div>
              <div style={{ marginTop: 8 }}>
                <span className="avatar">{d.initials}</span> {d.name}
              </div>
              <div style={{ fontSize: 11, color: '#5c6b7a', marginTop: 6 }}>Primary: 9am-9pm</div>
            </div>
          ))}
        </div>
      </div>

      <div className="widget">
        <div className="widget-title">Escalation Chain</div>
        {CHAIN.map(c => {
          const initials = c.name.split(' ').map(n => n[0]).join('');
          return (
            <div className="escalation-step" key={c.name}>
              <div style={{ display: 'flex', gap: 12 }}>
                <span className="avatar">{initials}</span>
                <div>
                  <strong>{c.name}</strong>{' '}
                  <span style={{ color: '#5c6b7a', fontSize: 12 }}>{c.role}</span>
                  <br />
                  <span style={{ fontSize: 12, color: '#5c6b7a' }}>{c.email} • {c.delay}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
