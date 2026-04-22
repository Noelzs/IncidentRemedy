import React, { useEffect, useRef } from 'react';
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement, LineElement,
  BarElement, ArcElement, Title, Tooltip, Legend, Filler,
} from 'chart.js';
import { Line, Doughnut, Bar } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement,
  BarElement, ArcElement, Title, Tooltip, Legend, Filler
);

export default function Analytics({ incidents, analytics }) {
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const mttrData = analytics?.mttr_trend || [22, 18, 25, 15, 30, 20, 12];

  const severityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
  incidents.forEach(i => { if (severityCounts[i.severity] !== undefined) severityCounts[i.severity]++; });

  const services = {};
  incidents.forEach(i => { services[i.service] = (services[i.service] || 0) + 1; });
  const topServices = Object.entries(services).sort((a, b) => b[1] - a[1]).slice(0, 6);

  const hourCounts = Array(24).fill(0);
  incidents.forEach(i => { hourCounts[new Date(i.created_at).getHours()]++; });

  return (
    <div className="charts-grid">
      <div className="chart-card">
        <div className="chart-title">MTTR Trend</div>
        <Line
          data={{
            labels: days,
            datasets: [{
              label: 'MTTR (minutes)',
              data: mttrData,
              borderColor: '#1976d2',
              backgroundColor: 'rgba(25,118,210,0.1)',
              tension: 0.3,
              fill: true,
            }],
          }}
          options={{ responsive: true }}
        />
      </div>

      <div className="chart-card">
        <div className="chart-title">Incidents by Severity</div>
        <Doughnut
          data={{
            labels: ['P1 - Critical', 'P2 - High', 'P3 - Medium', 'P4 - Low'],
            datasets: [{
              data: [severityCounts.critical, severityCounts.high, severityCounts.medium, severityCounts.low],
              backgroundColor: ['#c5221f', '#ef6c00', '#f9ab00', '#1565c0'],
            }],
          }}
        />
      </div>

      <div className="chart-card">
        <div className="chart-title">Incidents per Service</div>
        <Bar
          data={{
            labels: topServices.map(s => s[0]),
            datasets: [{
              label: 'Incidents',
              data: topServices.map(s => s[1]),
              backgroundColor: '#1976d2',
            }],
          }}
          options={{ indexAxis: 'y', plugins: { legend: { display: false } } }}
        />
      </div>

      <div className="chart-card">
        <div className="chart-title">Incidents by Hour</div>
        <Bar
          data={{
            labels: Array.from({ length: 24 }, (_, i) => `${i}:00`),
            datasets: [{
              label: 'Incidents',
              data: hourCounts,
              backgroundColor: '#7c3aed',
            }],
          }}
        />
      </div>
    </div>
  );
}
