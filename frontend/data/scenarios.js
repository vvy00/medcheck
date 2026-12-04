// One-click demo scenarios. Each loads the form with these medications and runs the check.
// Doses must be strengths that exist in medications.js (or the form shows them as "Other amount").
export const SCENARIOS = [
  {
    label: "Acetaminophen overdose",
    note: "One drug, a daily total above the maximum",
    meds: [{ name: "Tylenol", dose_mg: 1000, frequency_per_day: 5 }],
  },
  {
    label: "Safe pair",
    note: "Both within limits, so no flags",
    meds: [
      { name: "Advil", dose_mg: 200, frequency_per_day: 3 },
      { name: "Tylenol", dose_mg: 500, frequency_per_day: 4 },
    ],
  },
  {
    label: "Opioid + benzodiazepine",
    note: "FDA boxed-warning combination",
    meds: [
      { name: "Xanax", dose_mg: 0.5, frequency_per_day: 3 },
      { name: "Percocet" },
    ],
  },
  {
    label: "Two NSAIDs",
    note: "Same drug class, doses within limits",
    meds: [
      { name: "Advil", dose_mg: 200, frequency_per_day: 3 },
      { name: "Aleve", dose_mg: 220, frequency_per_day: 2 },
    ],
  },
  {
    label: "NSAID + blood thinner",
    note: "Bleeding risk",
    meds: [
      { name: "Coumadin", dose_mg: 5, frequency_per_day: 1 },
      { name: "Advil", dose_mg: 400, frequency_per_day: 3 },
    ],
  },
];
