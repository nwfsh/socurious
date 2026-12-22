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

Two binary labels, labelled in the same pass, each with its own model. **Personal first.**

### Label 1: `personal` vs `discussion`

A question is **`personal`** if the answer is about the person answering: their life, memories, feelings, preferences, habits, values or hypotheticals about themselves. *"What's the best advice you've ever got?"*, *"Would you rather live by the sea or in the mountains?"*

It is **`discussion`** if the answer is a view on a topic outside the person: society, the world, other people, facts. *"Is it selfish to do good things to make yourself feel better?"*, *"Should celebrities be cancelled for old tweets?"*

The test: **does the answer tell you something about them, or about what they think of something else?** Opinions count as personal only when the question asks about the person's own experience of it (*"Have you ever done something good just to feel better?"*).

The default feed serves `personal`. `discussion` becomes an opt-in deck.

### Label 2: `niche` vs `not_niche`

Unchanged from the first draft. A question is **`niche`** if a typical person would need to look something up to answer it, or wouldn't know what it refers to. Widely known things (GTA, Spider-Man, ChatGPT) are `not_niche`.

Most niche questions are discussion questions, so serving only `personal` already removes most of them. The niche model is only needed to keep the discussion deck clean and to catch the odd niche personal question. **It's built only if the audit shows it's needed.**

Edge cases for both go in `docs/guidelines/personal-labelling.md`, written like the directed one: a test, worked cases, a change log.

### Step 0: check the class balance

Before labelling a training set, label **100 random served questions** (P(general) ≥ 0.8, ADR 012 test questions excluded) for both labels. This answers:

- **How common is `personal`?** If it's around 20% or more, random sampling gives enough positives. If it's nearer 5%, the train set needs enriching.
- **How common is `niche` within each?** This decides whether the niche model is worth building.

These 100 are a pilot, not test data. They can join train later, never test.

### Data

- **Reuse what's labelled.** The 835 questions labelled for ADR 012 get the new labels. Test stays test, train stays train.
- **Enrich for personal** if step 0 says so: extra train questions with second-person cues (*you, your, have you ever, would you*), mixed with random picks so the model doesn't just learn "you = personal". (Almost every question says "you", so this cue is weak on its own; the pilot will show how weak.)
- **Self-agreement:** relabel 50 test questions blindly a week or more later and report Cohen's kappa, as in ADR 012.

### Model and metric

Start with what shipped in ADR 013: **words-only L1 logistic regression**, judged on repeated 5-fold CV on train, scored once on test. Only try embeddings if words alone fall short; ADR 013 found they tied.

**Personal precision is the headline** (of the questions served, how many are really personal), same clean-feed priority as ADR 012. Serve only above a confidence threshold picked on train CV. Losing some personal questions is accepted.

## Alternatives considered

- **One three-way label (personal / discussion / niche).** Rejected: niche cuts across both, as the table shows.
- **Niche first.** Rejected: niche questions are mostly discussion, so personal-first removes most of them anyway.
- **A rule on "you".** Almost every Reddit question says "you", including discussion ones (*"Do you think AI art is real art?"*). A cue, not the label.
- **Rewriting niche questions to add context.** Parked until the rewriter exists.

## Open questions

- Where's the line for opinion questions phrased about the person (*"What's your take on AI art?"*)? The guideline should settle it with worked cases before training.
- Should the discussion deck be in the first release, or the default feed just get smaller for now?
