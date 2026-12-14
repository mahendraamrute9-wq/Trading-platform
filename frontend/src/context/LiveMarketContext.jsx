import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';

const LiveMarketContext = createContext(null);

export function LiveMarketProvider({ children }) {
  const [streamStatus, setStreamStatus] = useState('connecting'); // connecting | live | reconnecting
  const [lastUpdateAt, setLastUpdateAt] = useState(null);
  const [refreshTick, setRefreshTick] = useState(0);
  const [lastOrderEvents, setLastOrderEvents] = useState([]);
  const [systemStatus, setSystemStatus] = useState(null);

  useEffect(() => {
    api
      .getSystemStatus()
      .then((s) => {
        setSystemStatus(s);
        if (s.last_refresh_at) setLastUpdateAt(s.last_refresh_at);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const streamUrl = api.getMarketStreamUrl();
    const es = new EventSource(streamUrl);

    es.addEventListener('connected', (event) => {
      setStreamStatus('live');
      try {
        const data = JSON.parse(event.data);
        if (data.last_refresh_at) setLastUpdateAt(data.last_refresh_at);
      } catch {
        // ignore
      }
    });

    es.addEventListener('market_update', (event) => {
      setStreamStatus('live');
      try {
        const data = JSON.parse(event.data);
        if (data.refreshed_at) setLastUpdateAt(data.refreshed_at);
        if (Array.isArray(data.order_events) && data.order_events.length > 0) {
          setLastOrderEvents(data.order_events);
        }
      } catch {
        // ignore
      }
      setRefreshTick((t) => t + 1);
    });

    es.addEventListener('heartbeat', (event) => {
      setStreamStatus('live');
      try {
        const data = JSON.parse(event.data);
        if (data.last_refresh_at) setLastUpdateAt(data.last_refresh_at);
      } catch {
        // ignore
      }
    });

    es.onerror = () => {
      setStreamStatus('reconnecting');
    };

    return () => {
      es.close();
    };
  }, []);

  return (
    <LiveMarketContext.Provider
      value={{
        streamStatus,
        lastUpdateAt,
        refreshTick,
        lastOrderEvents,
        systemStatus,
      }}
    >
      {children}
    </LiveMarketContext.Provider>
  );
}

export function useLiveMarket() {
  const ctx = useContext(LiveMarketContext);
  if (!ctx) throw new Error('useLiveMarket must be used inside LiveMarketProvider');
  return ctx;
}
