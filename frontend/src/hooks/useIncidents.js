import { useState, useEffect, useCallback, useRef } from 'react';
import { API } from '../utils/helpers';

export function useIncidents() {
  const [incidents, setIncidents] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [wsStatus, setWsStatus] = useState('Connecting');
  const wsRef = useRef(null);

  const refreshAll = useCallback(async () => {
    try {
      const [incRes, anaRes] = await Promise.all([
        fetch(`${API}/incidents`),
        fetch(`${API}/analytics`).catch(() => null),
      ]);
      const incs = await incRes.json();
      setIncidents(incs);
      if (anaRes) {
        const ana = await anaRes.json();
        setAnalytics(ana);
      }
    } catch (e) {
      console.error('Fetch error:', e);
    }
  }, []);

  const connectWS = useCallback(() => {
    const ws = new WebSocket('ws://127.0.0.1:8000/api/ws');
    wsRef.current = ws;

    ws.onopen = () => setWsStatus('Live');
    ws.onmessage = (e) => {
      const d = JSON.parse(e.data);
      if (d.type === 'incident.updated') {
        refreshAll();
      }
    };
    ws.onclose = () => {
      setWsStatus('Reconnecting');
      setTimeout(connectWS, 3000);
    };
  }, [refreshAll]);

  useEffect(() => {
    connectWS();
    refreshAll();
    const interval = setInterval(refreshAll, 10000);
    return () => {
      clearInterval(interval);
      if (wsRef.current) wsRef.current.close();
    };
  }, [connectWS, refreshAll]);

  return { incidents, analytics, wsStatus, refreshAll };
}
