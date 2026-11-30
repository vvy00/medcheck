const LABEL = { high: "High priority", moderate: "Review", low: "Note", none: "No flags found" };

/** Overall banner, flag cards, then the ingredient ledger. */
export default function Results({ result, loading, error }) {
  if (error) {
    return (
      <section className="panel results" aria-live="polite">
        <div className="banner sev-high" role="alert">
          <strong>Something went wrong</strong>
          <p>{error}</p>
        </div>
      </section>
    );
  }
  if (!result) {
    return (
      <section className="panel results empty" aria-live="polite">
        <h2>Results</h2>
        <p>{loading ? "Checking your medications…" : "Add at least one medication and select “Check medications”."}</p>
      </section>
    );
  }

  return (
    <section className="panel results" aria-live="polite" aria-busy={loading}>
      <div className={`banner sev-${result.risk_level}`}>
        <strong>{LABEL[result.risk_level]}</strong>
        <p>{result.summary}</p>
      </div>
      <p className="meta source">
        {result.explanation_source === "llm"
          ? "The summary above and the explanations on this page were written by an AI model from the rules' findings and FDA label text. The warnings themselves come from fixed rules, not the AI."
          : "The summary and explanations on this page come from the built-in rules. AI explanations are turned off."}
      </p>

      {result.flags.length > 0 && (
        <ul className="flags">
          {result.flags.map((f, i) => (
            <li key={i} className={`flag sev-${f.severity}`}>
              <div className="flag-head">
                <span className="sev-tag">{LABEL[f.severity]}</span>
                <h3>{f.title}</h3>
              </div>
              <p>{f.explanation || f.detail}</p>
              {f.medications.length > 0 && <p className="meta">Involves: {f.medications.join(", ")}</p>}
            </li>
          ))}
        </ul>
      )}

      <Ledger rows={result.ingredient_summary} />

      <details className="labels">
        <summary>FDA label excerpts{Object.keys(result.label_excerpts).length === 0 ? " (none available)" : ""}</summary>
        {Object.entries(result.label_excerpts).map(([name, sections]) => (
          <div key={name}>
            <h4>{name}</h4>
            {Object.entries(sections).map(([section, text]) => (
              <p key={section}>
                <b>{section.replace(/_/g, " ")}:</b> {text}
              </p>
            ))}
          </div>
        ))}
      </details>

      <p className="disclaimer">{result.disclaimer}</p>
    </section>
  );
}

/** One row per active ingredient: which products supply it, and daily mg against label limits. */
function Ledger({ rows }) {
  if (!rows?.length) return null;
  return (
    <div className="ledger">
      <h3>Active ingredients</h3>
      <ul>
        {rows.map((r) => {
          const scale = r.absolute_max_mg || null;
          const pct = scale && r.total_daily_mg != null ? Math.min(100, (r.total_daily_mg / scale) * 100) : 0;
          const tick = scale && r.label_max_mg ? (r.label_max_mg / scale) * 100 : null;
          const over = scale && r.total_daily_mg > scale ? "high" : r.label_max_mg && r.total_daily_mg > r.label_max_mg ? "moderate" : "ok";
          return (
            <li key={r.name}>
              <div className="ledger-head">
                <b>{r.name}</b>
                <span className="meta">from {r.sources.join(" + ")}</span>
              </div>
              {r.classes?.length > 0 && <p className="meta">FDA class: {r.classes.join(", ")}</p>}
              {scale && r.total_daily_mg != null ? (
                <>
                  <div className="bar" role="img" aria-label={`${r.total_daily_mg} mg per day. Label limit ${r.label_max_mg} mg. Maximum ${r.absolute_max_mg} mg.`}>
                    <div className={`fill ${over}`} style={{ width: `${pct}%` }} />
                    {tick != null && tick < 100 && <div className="tick" style={{ left: `${tick}%` }} />}
                  </div>
                  <p className="meta">
                    {r.total_daily_mg} mg/day · label limit {r.label_max_mg} mg · maximum {r.absolute_max_mg} mg
                  </p>
                </>
              ) : (
                <p className="meta">{r.total_daily_mg != null ? `${r.total_daily_mg} mg/day (no limit on file)` : "No daily total (dose not entered or combination product)"}</p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
