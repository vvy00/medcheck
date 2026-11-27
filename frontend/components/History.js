"use client";

import { useEffect, useState } from "react";

/** Recent checks saved by the backend (GET /api/history). Select one to reopen it. */
export default function History({ apiUrl, refreshKey, onSelect }) {
  const [items, setItems] = useState([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${apiUrl}/api/history?limit=10`)
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((data) => !cancelled && (setItems(data), setFailed(false)))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, [apiUrl, refreshKey]);

  if (failed) return null; // history is a convenience; stay quiet if the backend is down
  return (
    <section className="panel history" aria-label="Recent checks">
      <h2>Recent checks</h2>
      {items.length === 0 ? (
        <p className="hint">Checks you run will appear here.</p>
      ) : (
        <ul>
          {items.map((h) => (
            <li key={h.id}>
              <button type="button" className="ghost" onClick={() => onSelect(h.response)}>
                {h.request.medications.map((m) => m.name).join(", ")}
              </button>
              <span className={`sev-tag sev-${h.response.risk_level}`}>{h.response.risk_level}</span>
              <span className="meta">{new Date(h.created_at * 1000).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
