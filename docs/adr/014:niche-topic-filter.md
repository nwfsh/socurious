# ADR 014: A separate classifier for niche-topic questions

**Status:** Proposed
**Date:** 2026-12-08

## Context

Some questions pass every filter but still fall flat at the table, because the other person doesn't know what they're about:

- *"Is there a subreddit like r/SpeculativeEvolution, but for speculative civilizations?"*
- *"Is there a reason why Martian Manhunter who's an Alien is often portrayed as a Black man?"*
- *"What's some of your favorite flash games on pc from sites like Y8, Miniclip etc?"*

These aren't directed. They don't address a group or assume a trait, so ADR 012's classifier correctly labels them `general`. The problem is different: **the topic is too niche.** A good opener works for whoever you're with, and these only work for people who already know the reference.

This needs its own label rather than a fourth directed label. The two questions are independent: a question can be general but niche (*Martian Manhunter*), or directed but not niche (*"Ladies, …"*). Word rarity (ADR 013's Zipf feature) also pulls in opposite directions for the two tasks: a rare word hints at a trait for the directed task, and at a niche topic here. Keeping them separate keeps both labels clean.

## Decision

Build a second classifier, `niche` vs `not_niche`, run after the directed classifier.

### The label test

A question is **`niche`** if either is true for a typical person:

1. **They'd need to look something up to answer it.** *"How much does 1.5 grams of shrooms cost?"*, *"Which subreddit has the lowest average IQ?"*
2. **They wouldn't know what it's referring to.** *"…Martian Manhunter…"*, *"…r/SpeculativeEvolution…"*

Otherwise it's **`not_niche`**, including questions that *mention* something specific that most people know (GTA, Spider-Man, ChatGPT), and opinion questions anyone can have a take on.

"A typical person" rather than "a typical partner", because socurious is for friends and family too. Edge cases go in a new guideline, `docs/guidelines/niche-labelling.md`, written the same way as the directed one: a test, worked cases, and a change log.

### Data

- **Reuse what's already sampled.** The 784 questions labelled for ADR 012 get a second, niche label. The **random** ones (158 train, 150 test) give an unbiased view. Test questions stay test, and train stay train.
- **Enrich for niche**, the same way group words were used for directed: sample extra train questions whose rarest content word has a low Zipf score (ADR 013's feature), mixed with random picks so the model doesn't just learn "rare word = niche".
- **Self-agreement check:** relabel 50 test questions blindly a week or more later and report Cohen's kappa, as in ADR 012. "Look it up" and "know the reference" are both judgment calls, so the kappa will say how stable the label is.

### Models

Same bake-off shape as ADR 012, reusing ADR 013's features: n-grams + Zipf rarity bucket, sentence embeddings, and both. Judged on repeated 5-fold CV on train; the winner is scored once on the locked test set, random and enriched parts reported separately.

### Metric

Same priority as ADR 012: a clean feed over keeping every question. **Not-niche precision is the headline** (of the questions shown, how many a typical person can engage with), with a confidence threshold picked on train CV. Losing some fine questions is accepted.

## Alternatives considered

- **A fourth directed label.** Mixes two independent questions into one label and makes both harder to learn.
- **A Zipf threshold rule, no model.** Simple, but rare words aren't the same as niche topics: *"What is the worst part of a vasectomy?"* has a rare word but everyone knows what a vasectomy is. Rarity is one feature, not the label.
- **Rewriting niche questions to add context** (*"Martian Manhunter, a DC superhero, …"*). Interesting, and it fits the rewriter. Parked until the rewriter exists.

## Open questions

- Should niche questions be dropped, or kept for an opt-in "deep cuts" deck, like unsalvageable questions are kept for group decks?
- Where's the line for widely known pop culture? The guideline should settle this with worked cases before training.
