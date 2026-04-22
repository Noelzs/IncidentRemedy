import React from 'react';
import { API } from '../utils/helpers';
import { PRIORITY_MAP, STAGES, STAGE_NAMES, formatDateTime, getStageTime, getDisplayId } from '../utils/helpers';

export default function IncidentPanel({ incident, onClose, onRefresh }) {
  if (!incident) return null;

  const displayId = getDisplayId(incident);
  const priorityLabel = PRIORITY_MAP[incident.severity] || incident.severity?.toUpperCase();
  const currentIdx = STAGES.indexOf(incident.status);

  async function ackIncident() {
    if (!window.confirm('Acknowledge this incident?')) return;
    await fetch(`${API}/incidents/${incident.id}/ack`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ owner: 'oncall' }),
    });
    await onRefresh();
  }

  async function escalateIncident() {
    if (!window.confirm('Escalate this incident? This cannot be undone.')) return;
    await fetch(`${API}/incidents/${incident.id}/escalate`, { method: 'POST' });
    await onRefresh();
  }

  async function resolveIncident() {
    if (!window.confirm('Resolve this incident? This will close the incident.')) return;
    await fetch(`${API}/incidents/${incident.id}/resolve`, { method: 'POST' });
    await onRefresh();
  }

  async function assignOwner() {
    const owner = window.prompt('Owner email:');
    if (!owner) return;
    await fetch(`${API}/incidents/${incident.id}/assign`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ owner }),
    });
    await onRefresh();
  }

  const isPostMortem = incident.status === 'post-mortem';
  const isResolved = incident.status === 'resolved';
  const isEscalated = incident.status === 'escalated';
  const isTriage = incident.status === 'triage';

  return (
    <>
      <div className="overlay" onClick={onClose} />
      <div className="side-panel open">
        <div className="panel-header">
          <span className="panel-title">{displayId}</span>
          <button className="panel-close" onClick={onClose}>×</button>
        </div>
        <div className="panel-content">
          <div className="incident-title">{incident.title || incident.service}</div>

          <div className="detail-grid">
            <div className="detail-label">Status</div>
            <div className="detail-value">
              <span className={`badge badge-${incident.status}`}>{incident.status.toUpperCase()}</span>
            </div>
            <div className="detail-label">Priority</div>
            <div className="detail-value">
              <span className={`badge badge-${incident.severity}`}>{priorityLabel}</span>
            </div>
            <div className="detail-label">Service</div>
            <div className="detail-value">{incident.service}</div>
            <div className="detail-label">Assignee</div>
            <div className="detail-value">{incident.owner || 'Unassigned'}</div>
            <div className="detail-label">Type</div>
            <div className="detail-value">{incident.type}</div>
            <div className="detail-label">Created</div>
            <div className="detail-value">{formatDateTime(incident.created_at)}</div>
            <div className="detail-label">Alerts</div>
            <div className="detail-value">
              {incident.alert_count || 1} alert{incident.alert_count > 1 ? 's' : ''}
            </div>
          </div>

          <div className="action-bar">
            {!isPostMortem && !isResolved && !isEscalated && !isTriage && (
              <button className="btn btn-primary" onClick={ackIncident}>Acknowledge</button>
            )}
            {!isPostMortem && !isResolved && !isEscalated && (
              <button className="btn" onClick={escalateIncident}>Escalate</button>
            )}
            {!isPostMortem && !isResolved && (
              <button className="btn" onClick={resolveIncident}>Resolve</button>
            )}
            {!isPostMortem && (
              <button className="btn" onClick={assignOwner}>Assign</button>
            )}
          </div>

          <div className="timeline">
            <div className="section-title">Lifecycle</div>
            {STAGES.map((s, idx) => {
              const state = idx < currentIdx ? 'completed' : idx === currentIdx ? 'active' : '';
              return (
                <div className="timeline-step" key={s}>
                  <div className={`timeline-icon ${state}`}>
                    {state === 'completed' ? '✓' : '●'}
                  </div>
                  <div className="timeline-content">
                    <div className="timeline-title">{STAGE_NAMES[s]}</div>
                    <div className="timeline-time">{getStageTime(incident, s) || 'Pending'}</div>
                  </div>
                </div>
              );
            })}
          </div>

          <div>
            <div className="section-title">Grouped Alerts</div>
            {incident.alert_count > 1 ? (
              <div className="alert-item">
                <strong>{incident.alert_count} alerts</strong> grouped into this incident
              </div>
            ) : (
              <div className="empty-state">No grouped alerts</div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
