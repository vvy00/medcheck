"use client";

import { useEffect, useState } from "react";
import { MEDICATIONS, TIMES_PER_DAY, findMedication } from "../data/medications";

const EXAMPLES = ["Advil", "Excedrin", "Warfarin"];
const OTHER = "__other";
const STORAGE_KEY = "medcheck_rows";
// Built-in crypto UUIDs only exist on secure (https or localhost) pages; a phone opening the site over a
// plain http network address would crash on them, so use a simple counter-based id instead.
let nextId = 0;
const uid = () => `row-${Date.now().toString(36)}-${nextId++}`;
const blank = () => ({ id: uid(), name: "", dose: "", doseCustom: "", freq: "" });

/**
 * Medication list editor. Calls onSubmit with [{name, dose_mg?, frequency_per_day?}].
 *
 * - The name box searches a list of common medications but accepts any name.
 * - When the name matches a known single-ingredient medication, the dose is a dropdown
 *   of its common strengths (with "Other amount").
 * - Combination products (e.g. Percocet) have no dose dropdown: one number cannot be
 *   matched to several ingredients, so the backend does not check those doses.
 */
export default function MedicationForm({ onSubmit, loading }) {
  const [rows, setRows] = useState([blank(), blank()]);

  // The form always starts empty. An earlier version saved the last list; remove that old copy.
  useEffect(() => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* ignore */
    }
  }, []);


  const update = (id, patch) => setRows((rs) => rs.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  const remove = (id) => setRows((rs) => (rs.length > 1 ? rs.filter((r) => r.id !== id) : rs));

  function setName(row, name) {
    const changedDrug = findMedication(name)?.name !== findMedication(row.name)?.name;
    // strengths differ between drugs, so a dose chosen for the old drug no longer applies
    update(row.id, changedDrug ? { name, dose: "", doseCustom: "" } : { name });
  }

  function addExample(name) {
    setRows((rs) => {
      const emptyIdx = rs.findIndex((r) => !r.name.trim());
      if (emptyIdx >= 0) return rs.map((r, i) => (i === emptyIdx ? { ...r, name } : r));
      return [...rs, { ...blank(), name }];
    });
  }

  function doseValue(r) {
    const raw = r.dose === OTHER ? r.doseCustom : r.dose;
    return raw === "" ? null : Number(raw);
  }

  function submit(e) {
    e.preventDefault();
    const medications = rows
      .filter((r) => r.name.trim())
      .map((r) => {
        const dose = findMedication(r.name)?.doses === null ? null : doseValue(r);
        return {
          name: r.name.trim(),
          ...(dose != null && !Number.isNaN(dose) && dose > 0 && { dose_mg: dose }),
          ...(r.freq !== "" && { frequency_per_day: Number(r.freq) }),
        };
      });
    if (medications.length) onSubmit(medications);
  }

  const filled = rows.filter((r) => r.name.trim()).length;

  return (
    <form className="panel form" onSubmit={submit}>
      <h2>Your medications</h2>
      <p className="hint">Start typing a name, or pick from the list. Add the dose and how often you take it to check daily totals.</p>

      <datalist id="medication-options">
        {MEDICATIONS.map((m) => (
          <option key={m.name} value={m.name}>
            {m.generic}
          </option>
        ))}
      </datalist>

      <div className="rows">
        {rows.map((r, i) => {
          const entry = findMedication(r.name);
          const isCombo = entry && entry.doses === null;
          return (
            <div className="med" key={r.id}>
              <div className="row">
                <label className="field grow">
                  <span>Medication {i + 1}</span>
                  <input
                    list="medication-options"
                    value={r.name}
                    onChange={(e) => setName(r, e.target.value)}
                    placeholder="Search, e.g. Advil"
                    maxLength={100}
                    autoComplete="off"
                  />
                </label>

                <label className="field num">
                  <span>Dose (mg)</span>
                  {entry && !isCombo ? (
                    <select value={r.dose} onChange={(e) => update(r.id, { dose: e.target.value })}>
                      <option value="">Select</option>
                      {entry.doses.map((d) => (
                        <option key={d} value={d}>
                          {d} mg
                        </option>
                      ))}
                      <option value={OTHER}>Other amount…</option>
                    </select>
                  ) : (
                    <input
                      type="number"
                      min="0"
                      step="any"
                      inputMode="decimal"
                      value={isCombo ? "" : r.dose}
                      onChange={(e) => update(r.id, { dose: e.target.value })}
                      disabled={isCombo}
                      placeholder={isCombo ? "n/a" : ""}
                    />
                  )}
                </label>

                <label className="field num">
                  <span>Times per day</span>
                  <select value={r.freq} onChange={(e) => update(r.id, { freq: e.target.value })}>
                    <option value="">Select</option>
                    {TIMES_PER_DAY.map((n) => (
                      <option key={n} value={n}>
                        {n}×
                      </option>
                    ))}
                  </select>
                </label>

                <button type="button" className="ghost" onClick={() => remove(r.id)} aria-label={`Remove medication ${i + 1}`} disabled={rows.length === 1}>
                  Remove
                </button>
              </div>

              {entry && r.dose === OTHER && (
                <label className="field custom">
                  <span>Dose in mg</span>
                  <input type="number" min="0" step="any" inputMode="decimal" value={r.doseCustom} onChange={(e) => update(r.id, { doseCustom: e.target.value })} />
                </label>
              )}
              {entry && (
                <p className="med-hint">
                  Active ingredient: {entry.generic}
                  {isCombo && " · combination product, so the dose is not checked"}
                </p>
              )}
            </div>
          );
        })}
      </div>

      <div className="actions">
        <button type="button" className="secondary" onClick={() => setRows((rs) => [...rs, blank()])} disabled={rows.length >= 15}>
          Add medication
        </button>
        <button type="button" className="ghost" onClick={() => setRows([blank(), blank()])}>
          Clear all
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
