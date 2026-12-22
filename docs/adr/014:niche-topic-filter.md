# ADR 014: Personal vs discussion, then niche

**Status:** Proposed
**Date:** 2026-12-08, revised 2026-12-22

## Context

The directed classifier (ADR 012/013) is live, and the feed is cleaner, but a lot of what's served still doesn't help two people get to know each other. Two separate problems show up:

1. **Not about the person.** *"Is AI art real art?"*, *"Why are men rough in general?"* Anyone can have a take, but the answer says little about the person giving it. These are fine for a debate, not for getting closer.
2. **Too niche.** *"Is there a subreddit like r/SpeculativeEvolution, but for speculative civilizations?"*, *"Why is Martian Manhunter often portrayed as a Black man?"* Only people who know the reference can answer.

The first draft of this ADR covered only niche. The first problem is the bigger one for socurious, whose point is getting closer to someone.

The two are **independent**, so they can't be one label:

| | not niche | niche |
|---|---|---|
| **personal** | *"What's a fear you've never told anyone?"* | *"What flash games did you play on Y8 as a kid?"* |
| **discussion** | *"Is AI art real art?"* | *"Why is Martian Manhunter portrayed as Black?"* |

This is the same reason niche was kept out of the directed labels.

## Decision

Two binary labels, each with its own model, labelled in two separate passes over the same questions (one label at a time, less task switching). **Personal first.**

### Label 1: `personal` vs `not_personal`

A question is **`personal`** if the answer is about the person answering: their life, memories, feelings, preferences, habits, values or hypotheticals about themselves. *"What's the best advice you've ever got?"*, *"Would you rather live by the sea or in the mountains?"*

It is **`not_personal`** otherwise. That covers discussion (a view on a topic outside the person: *"Is it selfish to do good things to make yourself feel better?"*) and also facts, trivia, advice and questions about the asker's own situation (*"How does Europe make money?"*, *"Should sex feel only this mildly good?"*). Facts and advice don't belong in socurious at all; discussion could become an opt-in deck later, at which point `not_personal` gets split. Revised 2026-12-22 from `personal` vs `discussion`, because many non-personal questions weren't discussion either.

The test: **does the answer tell you something about them, or about what they think of something else?** Opinions count as personal only when the question asks about the person's own experience of it (*"Have you ever done something good just to feel better?"*).

The default feed serves `personal`.

### Label 2: `niche` vs `not_niche`

Unchanged from the first draft. A question is **`niche`** if a typical person would need to look something up to answer it, or wouldn't know what it refers to. Widely known things (GTA, Spider-Man, ChatGPT) are `not_niche`.

Most niche questions are discussion questions, so serving only `personal` already removes most of them. The niche model is only needed to keep the discussion deck clean and to catch the odd niche personal question. **It's built only if the audit shows it's needed.** Parked on 2026-12-22: only label 1 is being labelled for now.

Edge cases for both go in `docs/guidelines/personal-labelling.md`, written like the directed one: a test, worked cases, a change log.

### Step 0: check the class balance

Before labelling a training set, label **100 random served questions** (P(general) ≥ 0.8, ADR 012 test questions excluded) for both labels. This answers:

- **How common is `personal`?** If it's around 20% or more, random sampling gives enough positives. If it's nearer 5%, the train set needs enriching.
- **How common is `niche` within each?** This decides whether the niche model is worth building.

These 100 are a pilot, not test data. They can join train later, never test.

**Result (2026-12-22):** 32 of 100 personal. Common enough that random sampling gives enough positives, so no enriching. Only a third of the current feed is personal, so the model is worth building; the feed shrinks to about a third.

### Data

- **One pool of random served questions, about 500.** The 100 pilot questions plus 400 more, picked by `src/ml/personal/sample.py`. Random only: no enriched or targeted picks, so the labels reflect what's actually served. ADR 012 test questions stay out.
- **Not reusing ADR 012's labelled questions.** Most were enriched for group words and many fail the directed filter, so they don't look like what the personal model will see.
- **Self-agreement:** relabel 50 pool questions blindly a week or more later and report Cohen's kappa, as in ADR 012.

### Model and metric

A fair bake-off, set before running it (2026-12-22). ADR 013 found words-only tied embeddings for directed, but that task was mostly keywords ("Ladies,", "men who"). Personal is about meaning (is the answer about them or the world?), and two questions can share no telling words, so embeddings get a real chance here.

| Contender | Features → model |
|---|---|
| NB | word 1–3 grams + opening words, counts → Naive Bayes (baseline) |
| A | same words, counts → logreg |
| A′ | same words, TF-IDF weighted → logreg |
| C | sentence embeddings (MiniLM, as ADR 013) → logreg |
| D | A′ words + embeddings → logreg |

Every contender gets the same tuning budget (logreg: C 0.1/1/10 × L1/L2; NB: alpha 0.1/0.5/1). Boosting is skipped; it lost clearly at this data size in ADR 012. The winner is the best average precision, with personal precision at 0.8 as the headline; ties go to the simpler model. Its confident disagreements with the labels are reviewed afterwards, and its top words show the pattern it learned.

**No locked test set; nested cross-validation instead.** The inner folds pick the regularisation strength and the serving threshold; the outer folds score that whole procedure on questions it never saw. Repeated with different splits, so the score has a spread. Everything data-dependent (vocabulary, IDF) is fit inside each fold. This uses all ~500 labels for both training and an honest estimate, and avoids a ~150-question test set too small to trust.

**Personal precision is the headline** (of the questions served, how many are really personal), same clean-feed priority as ADR 012. Serve only above a confidence threshold. Losing some personal questions is accepted.

## Bake-off results (2026-12-22, nested CV, 500 labels, 47% personal)

| | AP | P at 0.8 | personal kept at 0.8 | P at 0.9 | kept at 0.9 |
|---|---|---|---|---|---|
| NB words | 0.893 | 0.815 | 0.83 | 0.839 | 0.78 |
| A words | 0.913 | 0.905 | 0.65 | 0.934 | 0.46 |
| A′ words TF-IDF | 0.903 | 0.919 | 0.65 | 0.925 | 0.43 |
| **C meaning** | **0.944** | **0.967** | 0.57 | 0.972 | 0.39 |
| D TF-IDF + meaning | 0.946 | 0.953 | 0.48 | 0.980 | 0.25 |

AP spread across shuffles is 0.002–0.009. Serving everything would be 0.47 precision.

**Meaning wins this time.** Embeddings beat every word model by about 0.03 AP and 5–6 points of precision at 0.8 (about 3 non-personal per 100 served, against 8–10 for words). This is the opposite of ADR 013, as expected: directed was keywords, personal is meaning. Adding words to the embeddings (D) ties on AP and keeps fewer personal questions, so **C wins on the simpler-model rule.** TF-IDF weighting didn't beat plain counts.

The words model's top features show the pattern it found: *you, your, life, do you, are you, you've, favorite, yourself* for personal; *is, this, why, people, their, how to*, and questions opening with *Is / Why / Can / Do / Does* for not personal.

The cost is volume: at 0.8, C keeps 57% of personal questions. With ~47% of served questions personal, the feed would hold roughly a quarter of what it holds now.

## Alternatives considered

- **One three-way label (personal / discussion / niche).** Rejected: niche cuts across both, as the table shows.
- **Niche first.** Rejected: niche questions are mostly discussion, so personal-first removes most of them anyway.
- **A rule on "you".** Almost every Reddit question says "you", including discussion ones (*"Do you think AI art is real art?"*). A cue, not the label.
- **Rewriting niche questions to add context.** Parked until the rewriter exists.

## Open questions

- Where's the line for opinion questions phrased about the person (*"What's your take on AI art?"*)? The guideline should settle it with worked cases before training.
- Should the discussion deck be in the first release, or the default feed just get smaller for now?
