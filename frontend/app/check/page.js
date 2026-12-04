"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import MedicationForm from "../../components/MedicationForm";
import Results from "../../components/Results";
import History from "../../components/History";

// Where the backend lives:
//  - NEXT_PUBLIC_API_URL if set (local development, or a separately hosted backend)
//  - otherwise "" in production, meaning the same site (the Vercel Services setup serves /api/* itself)
//  - otherwise the local backend
const API = process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "production" ? "" : "http://localhost:8000");
const HISTORY_KEY = "medcheck_history";
const HISTORY_MAX = 10;

export default function Home() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [history, setHistory] = useState([]);

  // Recent checks live in this browser only, so visitors never see each other's medication lists.
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
      if (Array.isArray(saved)) setHistory(saved);
    } catch {
      /* ignore */
    }
  }, []);

  function remember(medications, res) {
    const entry = { id: Date.now(), time: Date.now(), names: medications.map((m) => m.name), result: res };
    setHistory((prev) => {
      const next = [entry, ...prev].slice(0, HISTORY_MAX);
      try {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      } catch {
        /* storage full or blocked: history just will not persist */
      }
      return next;
    });
  }

  function clearHistory() {
    setHistory([]);
    try {
      localStorage.removeItem(HISTORY_KEY);
    } catch {
      /* ignore */
    }
  }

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
      const data = await res.json();
      setResult(data);
      remember(medications, data);
    } catch (e) {
      setError(e.message || "Could not reach the server. Make sure the backend is running.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="page">
      <Link href="/" className="backlink">
        ← MedCheck home
      </Link>
      <header className="masthead">
        <h1>MedCheck</h1>
        <p>List what you take. We look for repeated ingredients, drugs that overlap, and daily totals that run too high.</p>
      </header>

      <div className="layout">
        <MedicationForm onSubmit={analyze} loading={loading} />
        <Results result={result} loading={loading} error={error} />
      </div>
      <History items={history} onSelect={setResult} onClear={clearHistory} />
    </main>
  );
}
