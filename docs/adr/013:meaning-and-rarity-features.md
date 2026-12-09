# ADR 013: Add meaning (sentence embeddings) and word rarity (Zipf) to the directed classifier

**Status:** Proposed
**Date:** 2026-12-08

## Context

ADR 012's L1 logreg was scored once on the locked test set (2026-12-06). On the primary set (150 random questions), serving at 0.8 confidence lets ~11 weird questions per 100 through (95% range for general precision 0.84–0.94). That beats serving everything (21) and the old rules (18), but one in nine shown questions is still weird.

The misses share a shape: **no group word to spot.** The model blocks 84% of directed questions that contain group words, but only 59% in the random sample. They come in two kinds:

- **A trait built into the question:** *"What was your experience with being romantically scammed?"*, *"What is the worst part of a vasectomy?"*, *"Which Whey protein brand do you recommend based on your own experience?"*. These are `unsalvageable`. The words are rare and specific.
- **A gendered word assuming who your partner is:** *"Do you get butterflies with her?"*, *"…you and your spouse or wife…"*. These are `fixable`. The words are all common.

The current features (word n-grams, first word, comma buckets) treat words as IDs. They can't tell that "romantically scammed" is a rare experience, or that "her" assumes something.

## Decision

Try two new feature sets on the same train data, alone and combined, against the current logreg:

| Contender | Features | Aimed at |
|---|---|---|
| A. current (baseline) | n-grams + START + SHAPE + comma buckets | — |
| B1. + Zipf rarity | A + a Zipf rarity bucket (rare in English overall) | trait-in-question misses |
| B2. + IDF rarity | A + an IDF rarity bucket (rare in socurious's own questions) | same, other source |
| C. embeddings | sentence embedding (`all-MiniLM-L6-v2`, already used for dedup, ADR 010) → logreg | both kinds, by meaning |
| D. embeddings + A + best rarity | C stacked with the better of B1/B2's sparse features | both |

**Zipf rarity bucket.** Each content word gets its Zipf frequency from the `wordfreq` library (0–8 scale: "the" ≈ 7.7, "vasectomy" ≈ 2.5). The feature is the rarest content word in the question, bucketed like the comma buckets: `RARE_very` / `RARE_some` / `RARE_none`. Bucket edges are set by looking at train only. Stopwords and the existing group words are excluded, so it measures the *topic*, not the address.

**IDF rarity bucket.** Same bucketing, but rarity comes from inverse document frequency over all ~12,300 raw socurious questions instead of general English. No labels are used, so computing it on every raw question leaks nothing from test. The two measure different things: a word can be rare in English but common on Reddit (*"subreddit"*), or common in English but rare in these questions. Expectation: little or no gain over Zipf, since Reddit questions are a small, skewed corpus. It's included to check, not because it's expected to win.

Both rarity features measure *how rare* a word is, not what it means. Only the embeddings (C) carry meaning.

**Expected limits, stated up front:**
- Rarity can't help the "her" kind, which is all common words. Only embeddings might.
- Rarity will also fire on general questions about niche topics (*Sylvia Plath*, *Martian Manhunter*, *r/SpeculativeEvolution*). Whether that hurts general precision is what the comparison measures. Niche topics as their own problem are ADR 014.

### How it's judged

- **Train only, for picking.** Repeated 5-fold CV (3 shuffles), same as ADR 012. Metric order unchanged: general precision at 0.8 confidence first, fixable precision second, plus the full per-label table.
- **Check the misses directly.** A gain only counts if it comes from the blind spot. Report how many of train's no-group-word directed questions each contender blocks.
- **Small grids only.** One bucket-edge choice, one C value per contender. More tuning on the same CV starts to overfit it (ADR 012, nested CV notes).
- **Test once, for the winner only.** The test set was already used once in ADR 012. Scoring the single winner on it once more is an honest *comparison* with logreg (same questions), but the number is a little optimistic now. The serving audit after this ADR is the fresh, final check.

## Alternatives considered

- **Fine-tuned encoder (e.g. DistilBERT).** Usually stronger than frozen embeddings, but 549 labels is small for fine-tuning and it overfits easily. Revisit if C helps and the curve is still rising.
- **Prompted LLM, few-shot, with the labelling guideline as the prompt.** No training, and it reads meaning well. But it costs money and time per question, and its answers can drift between runs. Kept as a later comparison.
- **Hyperbolic (Poincaré) embeddings for word specificity.** They place general words near the centre and specific ones near the edge. A frequency list gives most of that signal far more simply.
- **More keyword-sampled labels.** Won't help: the misses have no keywords to sample on.

## Consequences

- New dependency: `wordfreq`. `sentence-transformers` is already installed.
- Embeddings make the model slower and less readable than L1 logreg's weight list. If B alone gets most of the gain, prefer B.
- The serving audit (label ~200–300 random questions the final model would serve) waits until this ADR picks a model.
