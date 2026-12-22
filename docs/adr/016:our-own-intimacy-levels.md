# ADR 016: Our own intimacy levels instead of the pretrained intimacy score

**Status:** Proposed
**Date:** 2026-12-22

## Context

The intimacy levels on the site (Surface Level, Diving Deeper, Abyss) are cut-offs on a pretrained intimacy score (the `question_intimacy` model), quick-fixed to below 0.10, 0.10–0.38 and above 0.38. Reading served questions across the score showed it doesn't measure what socurious means by depth:

- It rewards sex and partner words: *"How tall is your partner?"* scores 0.45 (Abyss), *"What is condom sex really like?"* 0.45.
- It misses real vulnerability: *"What is something you genuinely believe but feel would get you criticised for saying out loud?"* scores 0.27.
- Trivia that sounds dark lands deep: *"What's a scary fact you wish you never knew?"* 0.34.

So Abyss fills with sex questions instead of the deep stuff, and the levels don't feel like going deeper.

## Decision

Define the levels ourselves and train a model on our labels, the same way as the personal model (ADR 014).

### The levels

How much the honest answer **reveals**, and how close you'd need to be to answer it: Surface Level (facts, tastes, light opinions), Diving Deeper (memories, feelings, how you see yourself), Abyss (fears, regrets, insecurities, secrets). The definitions and edge cases live in `docs/guidelines/depth-labelling.md`, written in my own words.

**Sexual questions aren't kept out.** There's too much innuendo coming in to separate sex from depth, so each sexual question is labelled wherever it feels right, and the model learns that.

### Data

300 random served questions (passing the directed and personal filters), picked by `src/ml/depth/sample.py`. One label per question, three options. The old pretrained score is stored with each question for the bake-off but never shown while labelling.

### Bake-off

Nested cross-validation, as in ADR 014:

| Contender | |
|---|---|
| Old score, new cut-offs | the pretrained score with cut-offs picked on our labels |
| Embeddings → logreg | sentence embeddings, the setup that won ADR 014 |
| Embeddings + old score | the old score as one extra feature |
| LLM rating | a local LLM rating each question from the guideline |

Headline: how often a question lands in the level I'd put it in, and especially how rarely a Surface question lands in Abyss (or the reverse). The winner becomes a stored `depth` score, and the site's levels switch to it.

## Alternatives considered

- **Keep the pretrained score and tune the cut-offs.** It's in the bake-off, but no cut-off fixes a score that ranks *"How tall is your partner?"* above real vulnerability.
- **A separate "sexual" label for a family-friendly mode.** Possible later as a second label in the same pass; not needed for depth.
