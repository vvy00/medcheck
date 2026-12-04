# Demo script, Q&A and slide outline

Plan for about 5 minutes of talking plus live demo. Adjust to your time slot.

## Before you present (do this the day before)
- [ ] Start both programs with `start-backend.ps1` and `start-frontend.ps1`
- [ ] Run `python -m scripts.smoke_test` and write down your own numbers (pairs tested, pairs flagged)
- [ ] Rehearse every pair below on the website, and time one check with the AI on
- [ ] Decide AI on or off. If a check takes more than a few seconds, turn it off (answer `n` at the start prompt)
- [ ] Have two backup pairs ready, and a screenshot of each result in case the internet fails
- [ ] Check the repo on GitHub: no keys or `.env` files, README renders

## Live demo flow
Start on the landing page (`/`). Read the headline and the "What MedCheck can't do" section aloud, then click **Check my medications** to open the checker. Type each pair below into the checker.

| Step | Enter | What to say | You should see |
|---|---|---|---|
| 1. Dose check | Tylenol, 1000 mg, 5 times a day | "It adds up the daily total, so this person is above the maximum for acetaminophen." | High: 5,000 mg/day above the maximum |
| 2. It stays quiet when safe | Advil 200 mg 3×, Tylenol 500 mg 4× | "Both drugs are within their limits, so it doesn't cry wolf." | No flags found |
| 3. Dangerous combination | Xanax 0.5 mg 3×, Percocet (no dose) | "Percocet has two ingredients, so one dose number can't be matched. It says so instead of guessing." | High: opioid with a benzodiazepine, FDA class shown, boxed warning excerpt |
| 4. Audience | Any two drugs they suggest | "Let's try yours." | Whatever the rules and labels support. Be honest if there is no flag |

## How it works (about 1 minute, show the flowchart)
1. The website sends the medication list to the backend.
2. RxNorm turns brand names and typos into active ingredients.
3. openFDA supplies each drug's official label text and its FDA drug class.
4. A **safety engine** of fixed rules decides which flags to raise. No AI is involved in that decision.
5. An optional AI model (Gemini) rewrites the flags in plain English. It cannot add or remove a flag.
6. Results and lookups are cached in SQLite, and every check is saved to history.

Key sentence: **"The rules decide, the AI only explains."** That is why every warning can be traced to a rule or an FDA label.

## Validation (about 30 seconds)
Say what you actually measured. For example:
> "I tested 18 known-dangerous pairs against the live services. 17 were flagged on the first run. The one miss, Vicodin, turned out to be a discontinued brand RxNorm no longer links to ingredients, so I added a small fallback table. I also tried harmless pairs and they came out clean."

Update the numbers after your final run of `python -m scripts.smoke_test`.

## Limits (about 45 seconds, say these yourself)
- The rules (about 19 pair rules, a few class rules and 4 dose limits) are hand-written and **not reviewed by a pharmacist**.
- It only flags what it knows about, so **no flag does not mean safe**.
- Dose checks work for single-ingredient products only.
- A real version would use a licensed interaction database and clinical review.

## Likely questions
| Question | Honest answer |
|---|---|
| Does it catch every dangerous combination? | No. It covers a curated set plus anything an FDA label names. Widening it means more rules or a licensed database. |
| What is the training data? | There is no model to train. It is rule-based on top of two public APIs. The optional AI was trained by Google and only rewrites results. |
| Can the AI make something up? | It is told to use only the flags and label text, it cannot change a flag, and its output is validated. The warnings come from rules. I still read its text before presenting. |
| Why not let the AI find interactions? | An AI can sound confident and be wrong. For a safety tool I wanted every flag traceable to a rule. |
| Where do the rules come from? | Well-documented interactions, such as the FDA boxed warning for opioids with benzodiazepines. They are in `rules.json` and need clinical review. |
| What if a drug name isn't recognized? | It says so and leaves that drug out. Some discontinued brands fail in RxNorm, so there is a small alias table. |
| What would you do with more time? | Pharmacist review of the rules, a licensed interaction database, more drugs, and a validation set of known interactions. |
| Did you use AI to build this? | Be honest and follow your program's policy on AI use. Mention it if required. |

## If something breaks
- **Website says failed to fetch:** the backend isn't running. Check its window.
- **A check is slow:** restart the backend and answer `n` to turn the AI off. The app works the same with standard explanations.
- **No internet:** show your screenshots and walk through the architecture.

## Slide outline (8 slides)
1. **Title.** MedCheck: medication overlap and interaction checker. Your name, program, mentor.
2. **The problem.** People take several medications, often with overlapping ingredients (for example acetaminophen in many products). Mistakes cause overdoses and dangerous combinations.
3. **What it does.** Duplicate ingredients, drug class overlap, risky pairs, daily dose limits. Screenshot of a result.
4. **Architecture.** Your flowchart. One sentence on each box.
5. **Design decision.** Rules decide, AI explains. Show the explanation labelled as AI-written.
6. **Live demo.** (Switch to the website.)
7. **Validation and limits.** Your smoke test numbers, the Vicodin story, and the honest limits.
8. **Next steps.** Pharmacist review, licensed database, more rules, a bigger validation set. Link to the GitHub repo.
