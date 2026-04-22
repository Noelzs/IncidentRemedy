export const API = 'http://127.0.0.1:8000/api';

export const PRIORITY_MAP = { critical: 'P1', high: 'P2', medium: 'P3', low: 'P4' };
export const PRIORITY_ORDER = { critical: 1, high: 2, medium: 3, low: 4 };

export const STAGES = ['detected', 'triage', 'escalated', 'resolved', 'post-mortem'];
export const STAGE_NAMES = {
  detected: 'Detected',
  triage: 'Triage',
  escalated: 'Escalated',
  resolved: 'Resolved',
  'post-mortem': 'Post-Mortem',
};

export function formatDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  const months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  let hours = d.getHours();
  const ampm = hours >= 12 ? 'pm' : 'am';
  hours = hours % 12 || 12;
  const mins = String(d.getMinutes()).padStart(2, '0');
  return `${months[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()} ${hours}:${mins}${ampm}`;
}

export function getStageTime(inc, stage) {
  const map = {
    detected: inc.created_at,
    triage: inc.acknowledged_at,
    escalated: inc.escalated_at,
    resolved: inc.resolved_at,
    'post-mortem': inc.postmortem_at,
  };
  return map[stage] ? formatDateTime(map[stage]) : null;
}

export function getDisplayId(inc) {
  return inc.display_id || `INC-${58990 + inc.id - 1}`;
}

export function isActive(inc) {
  return !['resolved', 'post-mortem'].includes(inc.status);
}
