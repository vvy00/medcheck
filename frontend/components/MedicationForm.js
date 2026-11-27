"use client";

import { useState } from "react";

const EXAMPLES = ["Advil", "Excedrin", "Warfarin"];
const blank = () => ({ id: crypto.randomUUID(), name: "", dose: "", freq: "" });

/** Medication list editor. Calls onSubmit with [{name, dose_mg?, frequency_per_day?}]. */
export default function MedicationForm({ onSubmit, loading }) {
  const [rows, setRows] = useState([blank(), blank()]);

  const update = (id, field, value) => setRows((rs) => rs.map((r) => (r.id === id ? { ...r, [field]: value } : r)));
  const remove = (id) => setRows((rs) => (rs.length > 1 ? rs.filter((r) => r.id !== id) : rs));

  function addExample(name) {
    setRows((rs) => {
      const emptyIdx = rs.findIndex((r) => !r.name.trim());
      if (emptyIdx >= 0) return rs.map((r, i) => (i === emptyIdx ? { ...r, name } : r));
      return [...rs, { ...blank(), name }];
    });
  }

  function submit(e) {
    e.preventDefault();
    const medications = rows
      .filter((r) => r.name.trim())
      .map((r) => ({
        name: r.name.trim(),
        ...(r.dose !== "" && { dose_mg: Number(r.dose) }),
        ...(r.freq !== "" && { frequency_per_day: Number(r.freq) }),
      }));
    if (medications.length) onSubmit(medications);
  }

  const filled = rows.filter((r) => r.name.trim()).length;

  return (
    <form className="panel form" onSubmit={submit}>
      <h2>Your medications</h2>
      <p className="hint">Brand or generic names both work. Add the dose and how often you take it to check daily totals.</p>

      <div className="rows">
        {rows.map((r, i) => (
          <div className="row" key={r.id}>
            <label className="field grow">
              <span>Medication {i + 1}</span>
              <input value={r.name} onChange={(e) => update(r.id, "name", e.target.value)} placeholder="e.g. Advil" maxLength={100} />
            </label>
            <label className="field num">
              <span>Dose (mg)</span>
              <input type="number" min="0" step="any" inputMode="decimal" value={r.dose} onChange={(e) => update(r.id, "dose", e.target.value)} />
            </label>
            <label className="field num">
              <span>Times per day</span>
              <input type="number" min="0" step="any" inputMode="decimal" value={r.freq} onChange={(e) => update(r.id, "freq", e.target.value)} />
            </label>
            <button type="button" className="ghost" onClick={() => remove(r.id)} aria-label={`Remove medication ${i + 1}`} disabled={rows.length === 1}>
              Remove
            </button>
          </div>
        ))}
      </div>

      <div className="actions">
        <button type="button" className="secondary" onClick={() => setRows((rs) => [...rs, blank()])} disabled={rows.length >= 15}>
          Add medication
        </button>
        <button type="submit" className="primary" disabled={loading || filled === 0}>
          {loading ? "Checking…" : "Check medications"}
        </button>
      </div>

      <div className="examples">
        <span>Try:</span>
        {EXAMPLES.map((n) => (
          <button type="button" key={n} className="chip" onClick={() => addExample(n)}>
            {n}
          </button>
        ))}
      </div>
    </form>
  );
}
