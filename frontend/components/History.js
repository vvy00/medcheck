"use client";

/** Recent checks, saved only in this browser (see page.js). Select one to reopen it. */
export default function History({ items, onSelect, onClear }) {
  return (
    <section className="panel history" aria-label="Recent checks">
      <div className="history-head">
        <h2>Recent checks</h2>
        {items.length > 0 && (
          <button type="button" className="ghost" onClick={onClear}>
            Clear history
          </button>
        )}
      </div>
      <p className="meta">Saved only in this browser. Nobody else can see them.</p>
      {items.length === 0 ? (
        <p className="hint">Checks you run will appear here.</p>
      ) : (
        <ul>
          {items.map((h) => (
            <li key={h.id}>
              <button type="button" className="ghost" onClick={() => onSelect(h.result)}>
                {h.names.join(", ")}
              </button>
              <span className={`sev-tag sev-${h.result.risk_level}`}>{h.result.risk_level}</span>
              <span className="meta">{new Date(h.time).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
