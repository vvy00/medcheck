"use client";

import { useState } from "react";
import MedicationForm from "../components/MedicationForm";
import Results from "../components/Results";
import History from "../components/History";

// Where the backend lives:
//  - NEXT_PUBLIC_API_URL if set (local development, or a separately hosted backend)
//  - otherwise "" in production, meaning the same site (the Vercel Services setup serves /api/* itself)
//  - otherwise the local backend
const API = process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "production" ? "" : "http://localhost:8000");

export default function Home() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function analyze(medications) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ medications }),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body.detail === "string" ? body.detail : "The check could not be completed. Review the form and try again.");
      }
      setResult(await res.json());
    } catch (e) {
      setError(e.message || "Could not reach the server. Make sure the backend is running.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <header className="masthead">
        <h1>MedCheck</h1>
        <p>List what you take. We look for repeated ingredients, drugs that overlap, and daily totals that run too high.</p>
      </header>
      <div className="layout">
        <MedicationForm onSubmit={analyze} loading={loading} />
        <Results result={result} loading={loading} error={error} />
      </div>
      <History apiUrl={API} refreshKey={result?.history_id} onSelect={setResult} />
    </main>
  );
}
