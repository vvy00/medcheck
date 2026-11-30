// Common medications for the search list and dose dropdowns.
//
//   name     what is sent to the API (brand or generic; RxNorm resolves it)
//   generic  active ingredient(s), shown as a hint
//   doses    common strengths in mg per dose, or null for combination products
//            (one dose number cannot be matched to several ingredients, so the
//            backend does not check those doses)
//   also     other names a person might type that should match this entry
//
// Strengths are typical label strengths; "Other amount" lets people enter any dose.
// This is convenience data for the form only; the safety checks never rely on it.
export const MEDICATIONS = [
  { name: "Advil", generic: "ibuprofen", doses: [200, 400, 600, 800], also: ["motrin", "ibuprofen"] },
  { name: "Aleve", generic: "naproxen", doses: [220, 440, 500], also: ["naproxen"] },
  { name: "Aspirin", generic: "aspirin", doses: [81, 325, 500, 650], also: ["bayer"] },
  { name: "Tylenol", generic: "acetaminophen", doses: [325, 500, 650, 1000], also: ["acetaminophen", "paracetamol"] },
  { name: "Excedrin", generic: "acetaminophen / aspirin / caffeine", doses: null, also: [] },
  { name: "Percocet", generic: "oxycodone / acetaminophen", doses: null, also: [] },
  { name: "Vicodin", generic: "hydrocodone / acetaminophen", doses: null, also: [] },
  { name: "Norco", generic: "hydrocodone / acetaminophen", doses: null, also: [] },
  { name: "Oxycodone", generic: "oxycodone", doses: [5, 10, 15, 20, 30], also: ["oxycontin", "roxicodone"] },
  { name: "Ultram", generic: "tramadol", doses: [50, 100], also: ["tramadol"] },
  { name: "Xanax", generic: "alprazolam", doses: [0.25, 0.5, 1, 2], also: ["alprazolam"] },
  { name: "Valium", generic: "diazepam", doses: [2, 5, 10], also: ["diazepam"] },
  { name: "Ativan", generic: "lorazepam", doses: [0.5, 1, 2], also: ["lorazepam"] },
  { name: "Klonopin", generic: "clonazepam", doses: [0.5, 1, 2], also: ["clonazepam"] },
  { name: "Zoloft", generic: "sertraline", doses: [25, 50, 100, 150, 200], also: ["sertraline"] },
  { name: "Prozac", generic: "fluoxetine", doses: [10, 20, 40], also: ["fluoxetine"] },
  { name: "Lexapro", generic: "escitalopram", doses: [5, 10, 20], also: ["escitalopram"] },
  { name: "Cymbalta", generic: "duloxetine", doses: [30, 60], also: ["duloxetine"] },
  { name: "Nardil", generic: "phenelzine", doses: [15], also: ["phenelzine"] },
  { name: "Lithobid", generic: "lithium", doses: [300, 450], also: ["lithium"] },
  { name: "Benadryl", generic: "diphenhydramine", doses: [25, 50], also: ["diphenhydramine"] },
  { name: "Zyrtec", generic: "cetirizine", doses: [5, 10], also: ["cetirizine"] },
  { name: "Claritin", generic: "loratadine", doses: [10], also: ["loratadine"] },
  { name: "Pepcid", generic: "famotidine", doses: [10, 20, 40], also: ["famotidine"] },
  { name: "Coumadin", generic: "warfarin", doses: [1, 2, 2.5, 5, 10], also: ["warfarin"] },
  { name: "Eliquis", generic: "apixaban", doses: [2.5, 5], also: ["apixaban"] },
  { name: "Colcrys", generic: "colchicine", doses: [0.6], also: ["colchicine"] },
  { name: "Clarithromycin", generic: "clarithromycin", doses: [250, 500], also: ["biaxin"] },
  { name: "Diflucan", generic: "fluconazole", doses: [50, 100, 150, 200], also: ["fluconazole"] },
  { name: "Viagra", generic: "sildenafil", doses: [25, 50, 100], also: ["sildenafil"] },
  { name: "Nitrostat", generic: "nitroglycerin", doses: [0.3, 0.4, 0.6], also: ["nitroglycerin"] },
  { name: "Zocor", generic: "simvastatin", doses: [10, 20, 40, 80], also: ["simvastatin"] },
  { name: "Lipitor", generic: "atorvastatin", doses: [10, 20, 40, 80], also: ["atorvastatin"] },
  { name: "Lisinopril", generic: "lisinopril", doses: [2.5, 5, 10, 20, 40], also: ["zestril", "prinivil"] },
  { name: "Losartan", generic: "losartan", doses: [25, 50, 100], also: ["cozaar"] },
  { name: "Aldactone", generic: "spironolactone", doses: [25, 50, 100], also: ["spironolactone"] },
  { name: "Neurontin", generic: "gabapentin", doses: [100, 300, 400, 600, 800], also: ["gabapentin"] },
  { name: "Metformin", generic: "metformin", doses: [500, 850, 1000], also: ["glucophage"] },
];

/** Find the catalog entry for whatever the person typed, ignoring case and extra spaces. */
export function findMedication(typed) {
  const q = (typed || "").trim().toLowerCase();
  if (!q) return null;
  return MEDICATIONS.find((m) => m.name.toLowerCase() === q || m.also.includes(q)) || null;
}

export const TIMES_PER_DAY = [1, 2, 3, 4, 5, 6, 8];
