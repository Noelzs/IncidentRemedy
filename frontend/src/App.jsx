import React, { useState } from 'react';
import './index.css';
import { useIncidents } from './hooks/useIncidents';
import KpiGrid from './components/KpiGrid';
import IncidentsTable from './components/IncidentsTable';
import Sidebar from './components/Sidebar';
import IncidentPanel from './components/IncidentPanel';
import Analytics from './components/Analytics';
import OnCall from './components/OnCall';
import Infrastructure from './components/Infrastructure';

const TABS = [
  { key: 'dashboard', label: 'Dashboard' },
  { key: 'analytics', label: 'Analytics' },
  { key: 'oncall', label: 'On-Call' },
  { key: 'infrastructure', label: 'Infrastructure' },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedId, setSelectedId] = useState(null);
  const { incidents, analytics, wsStatus, refreshAll } = useIncidents();

  const selectedIncident = incidents.find(i => i.id === selectedId) || null;

  function handleSelect(id) {
    setSelectedId(id);
  }

  function handleClosePanel() {
    setSelectedId(null);
  }

  return (
    <div className="container">
      <div className="app-header">
        <h1>IncidentRemedy</h1>
      </div>

      <div className="nav-tabs">
        {TABS.map(tab => (
          <button
            key={tab.key}
            className={`nav-tab ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'dashboard' && (
        <div>
          <KpiGrid incidents={incidents} analytics={analytics} />
          <div className="main-layout">
            <IncidentsTable
              incidents={incidents}
              selectedId={selectedId}
              onSelect={handleSelect}
              wsStatus={wsStatus}
              onRefresh={refreshAll}
            />
            <Sidebar incidents={incidents} />
          </div>
        </div>
      )}

      {activeTab === 'analytics' && (
        <Analytics incidents={incidents} analytics={analytics} />
      )}

      {activeTab === 'oncall' && <OnCall />}

      {activeTab === 'infrastructure' && (
        <Infrastructure incidents={incidents} />
      )}

      {selectedIncident && (
        <IncidentPanel
          incident={selectedIncident}
          onClose={handleClosePanel}
          onRefresh={refreshAll}
        />
      )}
    </div>
  );
}
