# ADR 013: Add meaning (sentence embeddings) and word rarity (Zipf) to the directed classifier

**Status:** Decided 2026-12-21: keep words-only L1 logreg; rarity dropped; embeddings add nothing measurable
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

**IDF rarity bucket.** Same bucketing, but rarity comes from inverse document frequency over socurious's own questions instead of general English. **IDF is fit on the training data only**, and inside cross-validation it's refit on each fold's training part, so neither the validation fold nor the test set ever shapes it (corrected 2026-12-08: the first draft counted all ~12,300 raw questions, which would leak test questions into the feature). Cost: 549 questions is a small corpus, so most words appear once and IDF can only separate "seen often" from "seen rarely". The two measure different things: a word can be rare in English but common on Reddit (*"subreddit"*), or common in English but rare in these questions. Expectation: little or no gain over Zipf, since Reddit questions are a small, skewed corpus. It's included to check, not because it's expected to win.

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

## Results so far (2026-12-08, train CV only, test not opened)

| | general P at 0.8 | good kept | AP | fixable P / R | macro F1 |
|---|---|---|---|---|---|
| A current | 0.925 | 0.79 | 0.922 | 0.76 / 0.70 | 0.757 |
| B1 + Zipf | 0.923 | 0.77 | 0.928 | 0.76 / 0.69 | 0.754 |
| B2 + IDF | 0.925 | 0.78 | 0.922 | 0.76 / 0.69 | 0.754 |
| C embeddings | 0.906 | 0.39 | 0.886 | 0.69 / 0.49 | 0.640 |
| D embeddings + IDF | 0.921 | 0.83 | 0.936 | 0.76 / 0.66 | 0.759 |

Neither rarity feature moves anything beyond noise. Embeddings alone are worse; on top of the text features they roughly tie. Weaker regularisation (C=10, 100) made C and D worse.

**The blocker is data, not features: train holds only 5 directed questions with no group word.** Train was sampled by group words, so the blind spot is almost absent from it. No feature can learn a pattern it has 5 examples of, and CV can't measure it either. Before any winner is scored on test, train needs a **blind-spot batch**: questions with no group word, picked by rare words (Zipf < 2.5) or by partner-gender words (*her*, *his*, *wife*, *husband*, *gf*, *bf*), mixed with random picks as before. Then this comparison is rerun.

**Follow-up (2026-12-09): scaling the embeddings.** Standardising the embedding columns (fit per fold) made C and D worse at every C tried (1, 0.1, 0.01): D's general precision fell to 0.85–0.91 and good kept to 0.59–0.77. Once scaled, the 384 dense columns outweigh the word features and overfit 549 rows. The unscaled D stays the best embedding version, and it only ties A.

## Fair rerun and decision (2026-12-21)

Two changes after the first run: train grew to 600 with a **blind-spot batch** (35 questions with no group word, picked by a rare word or a partner-gender word, plus 15 random), taking no-group-word directed questions in train from 5 to 16. And every contender got the **same tuning budget**: nested CV, with an inner 3-fold grid over C (0.1, 1, 10) and L1/L2, so the baseline's earlier head start is gone.

| | general P at 0.8 | good kept | fixable P / R | macro F1 | blind spot blocked (of 16) |
|---|---|---|---|---|---|
| A words | 0.914 | 0.78 | 0.71 / 0.62 | 0.708 ± 0.013 | 0.38 |
| C meaning | 0.859 | 0.65 | 0.62 / 0.53 | 0.644 ± 0.018 | 0.62 |
| D words + meaning | 0.915 | 0.78 | 0.71 / 0.61 | 0.712 ± 0.013 | 0.44 |

With equal tuning, words + meaning ties words alone on every metric; the blind-spot gap is one question out of 16. Meaning alone blocks more of the blind spot but is worse at everything else. Scores are lower than the first run because nested CV is stricter and batch 6 added harder questions, so the two runs aren't directly comparable.

**Decision: ship words-only L1 logreg** (simplest, fastest, readable, same score). Zipf and IDF are dropped. Embeddings are revisited only if train gains many more blind-spot examples. Caveat for later test scoring: the blind-spot clue words were chosen after seeing test misses, so test is no longer a clean final check; the serving audit is.

## Follow-up (2026-12-23): numbers and ages

Idea: numbers might flag directed questions. A plain "has a digit" flag has **no signal**: 38% of labelled questions are directed with or without a digit, because most numbers are dates, prices and counts (*"2020"*, *"under 50$"*, *"1000 years ago"*). Ages specifically do signal it (*"Men 40+"*, *"M27"*, *"29M."*), so an age flag (`SHAPE_age`) was tested on top of the live word features, same nested CV:

| | general P at 0.8 | good kept | weird / 100 served | AP | macro F1 |
|---|---|---|---|---|---|
| A words (live) | 0.914 | 0.78 | 8.6 | 0.911 | 0.708 ± 0.013 |
| A words + age | 0.912 | 0.78 | 8.8 | 0.909 | 0.708 ± 0.013 |

No change beyond noise. Only 7 of 597 train questions mention an age (6 directed), and most of those also open with a group word the model already uses. Not shipped; worth retrying once train has more age examples (18 served questions match the age pattern). Script: `src/ml/directed/compare_age.py`.
