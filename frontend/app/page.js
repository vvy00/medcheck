import Link from "next/link";

const CHECKS = [
  {
    icon: "=",
    term: "Repeated ingredients",
    text: "Brand names hide what is inside. Tylenol and Excedrin both contain acetaminophen, and taking both can double the dose without you noticing.",
  },
  {
    icon: "≈",
    term: "Drugs of the same type",
    text: "Two NSAIDs, such as Advil and Aleve, add the same risks without adding more relief.",
  },
  {
    icon: "!",
    term: "Known risky pairs",
    text: "Combinations with documented dangers, such as opioids with benzodiazepines or NSAIDs with blood thinners.",
  },
  {
    icon: "Σ",
    term: "Daily totals",
    text: "Enter a dose and how often you take it. MedCheck adds up the day and compares it with label limits for acetaminophen, ibuprofen, naproxen and aspirin.",
  },
];

const STEPS = [
  { title: "You list your medications", text: "Brand or generic names. Typos are fine." },
  { title: "RxNorm finds the ingredients", text: "The NIH drug naming database turns each name into its active ingredients." },
  { title: "openFDA adds label data", text: "Official FDA warnings, plus each drug’s FDA class." },
  { title: "Fixed rules decide what to flag", text: "Warnings come from written rules, not from an AI. An optional AI model only rewrites them in plain English." },
];

const STATS = [
  { n: "2", label: "official data sources: RxNorm and openFDA" },
  { n: "38", label: "common medications in the search list" },
  { n: "19", label: "written rules for dangerous pairs" },
  { n: "20", label: "drug classes checked for overlap" },
];

const FAQ = [
  { q: "Is MedCheck medical advice?", a: "No. It is an education project. Ask a pharmacist or doctor before starting, stopping or changing any medication." },
  { q: "Does it store my medications?", a: "Your recent checks are saved only in your own browser, and you can clear them at any time. They are not shown to anyone else." },
  { q: "Where do the warnings come from?", a: "From written rules, backed by FDA label data. An optional AI model only rewrites the warning in plain English; it never decides what gets flagged." },
  { q: "What if nothing is flagged?", a: "That does not mean the combination is safe. MedCheck knows a limited set of drugs, so always confirm with a pharmacist." },
];

const LIMITS = [
  "MedCheck knows a limited set of drugs and interactions. The rules are hand-written and have not been reviewed by a pharmacist.",
  "No flags does not mean a combination is safe.",
  "Daily dose checks work for single-ingredient products only.",
  "It is an education project, not medical advice. Ask a pharmacist or doctor before changing any medication.",
];

export default function Landing() {
  return (
    <div className="lp">
      <header className="lp-header">
        <div className="lp-wrap lp-header-row">
          <Link href="/" className="lp-logo">
            MedCheck
          </Link>
          <nav className="lp-nav" aria-label="Page sections">
            <a href="#features">What it checks</a>
            <a href="#how">How it works</a>
            <a href="#faq">FAQ</a>
            <Link href="/check" className="btn btn-primary">
              Open the checker
            </Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="lp-hero" aria-labelledby="hero-title">
          <div className="lp-wrap lp-hero-grid">
            <div>
              <span className="lp-pill">Free · No sign-up</span>
              <h1 id="hero-title">Know what’s in your medicine cabinet</h1>
              <p className="lp-lede">
                Enter what you take. MedCheck spots repeated ingredients, drugs of the same type, known dangerous pairs, and daily totals that run too high.
              </p>
              <div className="lp-cta-row">
                <Link href="/check" className="btn btn-primary btn-lg">
                  Check my medications
                </Link>
                <a href="#how">See how it works</a>
              </div>
              <p className="lp-fine">Your recent checks stay in your own browser.</p>
            </div>

            <figure className="lp-device" aria-label="Example result for Tylenol and Excedrin">
              <div className="lp-device-bar" aria-hidden="true">
                <i /> <i /> <i />
                <span>MedCheck · Example result</span>
              </div>
              <div className="lp-device-body">
                <div className="lp-chips" aria-label="Medications entered">
                  <span>Tylenol</span>
                  <span>Excedrin</span>
                </div>
                <div className="flag sev-high">
                  <div className="flag-head">
                    <span className="sev-tag">High priority</span>
                    <p className="flag-title">Acetaminophen appears in more than one medication</p>
                  </div>
                  <p>
                    Tylenol, Excedrin all contain acetaminophen. Taking them together can double up the dose without you noticing.
                  </p>
                  <p className="meta">Source: built-in rule</p>
                </div>
              </div>
            </figure>
          </div>
        </section>

        <section className="lp-stats" aria-label="MedCheck at a glance">
          <div className="lp-wrap">
            <dl className="lp-stats-row">
              {STATS.map((x) => (
                <div key={x.n + x.label}>
                  <dt>{x.n}</dt>
                  <dd>{x.label}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>

        <section className="lp-section" id="features" aria-labelledby="checks-title">
          <div className="lp-wrap">
            <h2 id="checks-title">Four checks in one place</h2>
            <p className="lp-sub">MedCheck looks past brand names to what is really in each medication.</p>
            <ul className="lp-cards">
              {CHECKS.map((c) => (
                <li className="lp-card" key={c.term}>
                  <span className="lp-icon" aria-hidden="true">
                    {c.icon}
                  </span>
                  <h3>{c.term}</h3>
                  <p>{c.text}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="lp-section" id="how" aria-labelledby="how-title">
          <div className="lp-wrap">
            <h2 id="how-title">How it works</h2>
            <p className="lp-sub">From a list of names to a clear answer in a few seconds.</p>
            <ol className="lp-steps">
              {STEPS.map((s) => (
                <li key={s.title}>
                  <b>{s.title}</b>
                  <p>{s.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="lp-section" aria-labelledby="limits-title">
          <div className="lp-wrap">
            <div className="lp-limits">
              <h2 id="limits-title">What MedCheck can’t do</h2>
              <ul>
                {LIMITS.map((l) => (
                  <li key={l}>{l}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="lp-section" id="faq" aria-labelledby="faq-title">
          <div className="lp-wrap">
            <h2 id="faq-title">Questions</h2>
            <div className="lp-faq">
              {FAQ.map((f) => (
                <details key={f.q}>
                  <summary>{f.q}</summary>
                  <p>{f.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        <section className="lp-band" aria-label="Open the checker">
          <div className="lp-wrap lp-band-row">
            <h2>Try it with your own medications</h2>
            <Link href="/check" className="btn btn-light btn-lg">
              Check my medications
            </Link>
          </div>
        </section>
      </main>

      <footer className="lp-footer">
        <div className="lp-wrap">
          <p>Built with drug data from RxNorm (National Library of Medicine) and openFDA. An educational project, not medical advice.</p>
        </div>
      </footer>
    </div>
  );
}
