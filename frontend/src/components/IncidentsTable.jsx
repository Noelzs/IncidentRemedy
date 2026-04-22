import React, { useState, useMemo } from 'react';
import { PRIORITY_MAP, PRIORITY_ORDER, formatDateTime, getDisplayId } from '../utils/helpers';

export default function IncidentsTable({ incidents, selectedId, onSelect, wsStatus, onRefresh }) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [sortColumn, setSortColumn] = useState('id');
  const [sortDir, setSortDir] = useState('desc');

  function handleSort(col) {
    if (sortColumn === col) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc');
    } else {
      setSortColumn(col);
      setSortDir('asc');
    }
  }

  const filtered = useMemo(() => {
    let list = incidents.filter(i => {
      const s = search.toLowerCase();
      if (s && !i.service?.toLowerCase().includes(s) && !String(i.id).includes(s) && !i.title?.toLowerCase().includes(s)) return false;
      if (statusFilter && i.status !== statusFilter) return false;
      if (priorityFilter && i.severity !== priorityFilter) return false;
      return true;
    });

    list = [...list].sort((a, b) => {
      let valA, valB;
      if (sortColumn === 'id') { valA = a.id; valB = b.id; }
      else if (sortColumn === 'status') {
        const order = ['detected','triage','escalated','resolved','post-mortem'];
        valA = order.indexOf(a.status); valB = order.indexOf(b.status);
      } else if (sortColumn === 'priority') {
        valA = PRIORITY_ORDER[a.severity] || 99; valB = PRIORITY_ORDER[b.severity] || 99;
      } else if (sortColumn === 'created') {
        valA = new Date(a.created_at).getTime(); valB = new Date(b.created_at).getTime();
      } else return 0;
      return sortDir === 'asc' ? (valA > valB ? 1 : -1) : (valA < valB ? 1 : -1);
    });

    return list;
  }, [incidents, search, statusFilter, priorityFilter, sortColumn, sortDir]);

  function thClass(col) {
    if (sortColumn !== col) return '';
    return sortDir === 'asc' ? 'sorted-asc' : 'sorted-desc';
  }

  return (
    <div>
      <div className="filters">
        <input
          type="text"
          className="filter-input"
          placeholder="Search incidents..."
          value={search}
          onChange={e => setSearch(e.target.value)}
        />
        <select className="filter-input" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="detected">DETECTED</option>
          <option value="triage">TRIAGE</option>
          <option value="escalated">ESCALATED</option>
          <option value="resolved">RESOLVED</option>
          <option value="post-mortem">POST-MORTEM</option>
        </select>
        <select className="filter-input" value={priorityFilter} onChange={e => setPriorityFilter(e.target.value)}>
          <option value="">All priorities</option>
          <option value="critical">P1 - CRITICAL</option>
          <option value="high">P2 - HIGH</option>
          <option value="medium">P3 - MEDIUM</option>
          <option value="low">P4 - LOW</option>
        </select>
        <span style={{ flex: 1 }} />
        <span className={`ws-status ${wsStatus === 'Live' ? 'ws-connected' : ''}`}>
          WS: {wsStatus}
        </span>
        <button className="btn" onClick={onRefresh}>Refresh</button>
      </div>

      <div className="table-container">
        <table>
          <thead>
            <tr>
              <th className={thClass('id')} onClick={() => handleSort('id')}>ID</th>
              <th className={thClass('status')} onClick={() => handleSort('status')}>STATUS</th>
              <th className={thClass('priority')} onClick={() => handleSort('priority')}>PRIORITY</th>
              <th>Title</th>
              <th>Service</th>
              <th className={thClass('created')} onClick={() => handleSort('created')}>CREATED</th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr><td colSpan="6" className="empty-state">No incidents found</td></tr>
            ) : filtered.map(i => {
              const priorityLabel = PRIORITY_MAP[i.severity] || i.severity?.toUpperCase() || '—';
              const displayId = getDisplayId(i);
              return (
                <tr
                  key={i.id}
                  className={selectedId === i.id ? 'selected' : ''}
                  onClick={() => onSelect(i.id)}
                >
                  <td>
                    <strong>{displayId}</strong>
                    {i.alert_count > 1 && <span className="alert-count">+{i.alert_count - 1}</span>}
                  </td>
                  <td><span className={`badge badge-${i.status}`}>{i.status.toUpperCase()}</span></td>
                  <td><span className={`badge badge-${i.severity}`}>{priorityLabel}</span></td>
                  <td>{i.title || i.service}</td>
                  <td><span className="service-link">{i.service}</span></td>
                  <td>{formatDateTime(i.created_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
