# "Ladies, …": Teaching a Model Who a Question Is Talking To

socurious is my side project: a pipeline that turns Reddit posts into a feed of questions to ask friends, family or your partner, the kind that get people to open up. It cleans questions, drops near-duplicates and tags each with a topic and intimacy level.

The catch is the source. Reddit questions are written *at* someone: "Men, …", "Women who …", "Nurses of Reddit, …". Ask one across the dinner table and the person opposite probably isn't in that group. A good opener works for whoever you're with.

**TL;DR:** I replaced my hand-written regex rules with a classifier. On a random sample of real questions, it cuts weird questions from 21 to about 11 per 100 served (the old rules: 18), while keeping 92% of good ones. It still misses directed questions that don't announce who they're for.

## My regex era

My first fix was a regex rule that stripped leading addresses like "Men, …". It handled about 226 questions, then every edge case needed its own guard: "Why do men…" must stay, but "Men, why do you…" should go. My rule set was growing faster than the list of things it caught.

So: **stop writing rules and learn them from labelled examples.** Each question gets one of three labels, decided by one test: *remove who it's addressed to; can a typical partner answer it from their own life?*

- **general**: already fine. *"What truth about life did you learn too late?"*
- **fixable**: aimed at a group, but survives a rewrite. *"Men, what's your favourite fragrance/cologne to wear?"*
- **unsalvageable**: only the group can answer. *"People whose house straddles a state line, what's that like?"*

## Labelling 784 questions by hand (it's fine, I'm fine)

Out of about 12,300 raw Reddit questions, I sampled from two pools: a **random** pool that mirrors real data, and an **enriched** pool of questions with group words like "men" or "people who". When fixable ran short, I added **targeted** batches of fixable-looking questions ("Ladies, …").

Take a look at Figure 1: random rows are mostly blue (general); enriched and targeted rows hold the directed ones.

![Figure 1](img/fig1.png)

*Figure 1: Labels by pool. Train: 549 questions. Test: 150 random + 85 enriched.*

So I scored test as two separate sets: a **primary** set (the random 150) for what the app will feel like, and a **challenge** set (the enriched 85) for the tricky group-word questions. Surprise: 32 of the 150 random questions (21%) are directed, far more than I'd assumed.

## Picking a model that isn't trying too hard

I tried Naive Bayes, L1-regularised logistic regression and gradient boosting, all on the same features: words, short phrases, the first word, and shape features I designed. My favourite is the **comma bucket**, which counts the words before an early comma. One word ("Men,") almost always means fixable, while a long filter ("Men who have been cheated on,") leans unsalvageable.

Logistic regression won cross-validation on train (macro F1 0.76, vs 0.74 boosting and 0.69 Naive Bayes) and overfit the least. Figure 2 shows its validation score still climbing as the train–validation gap shrinks.

![Figure 2](img/fig2.png)

*Figure 2: Logreg learning curve (cross-validation on train). Validation macro F1 rises from 0.59 to 0.75; the gap ends at 0.16.*

## The report card

On the primary (random) test set, serving only questions the model is at least 80% sure are general:

| | weird per 100 served | good kept |
|---|---|---|
| serve everything | 21 | 100% |
| old regex rules | 18 | 98% |
| **logistic regression** | **11** | **92%** |

Take a look at Figure 3: compare the old rules' tiny orange (recall) bars with the models'.

![Figure 3](img/fig3.png)

*Figure 3: Precision and recall for "directed" on both test sets. On random data, the rules catch 19% of directed questions; logreg catches 50% at 0.76 precision.*

The model catches the "Women who …" shape my regex never could: *"Women who casually dated multiple people at the same time, how did you eventually narrow it down…"* and *"Guys who ended your first relationship, how did you know it wasn't meant to be?"*.

Its misses show up in Figure 4 (fixable row, left).

![Figure 4](img/fig4.png)

*Figure 4: Logreg confusion matrices on both test sets. On random data, 9 of 13 fixable questions get called general.*

Those fixable misses look like *"Do you get butterflies with her?"*: no address, just a "her" assuming who your partner is. The unsalvageable ones that slip through have no group word at all: *"What was your experience with being romantically scammed?"* or *"Which Whey protein brand do you recommend based on your own experience?"*. A model that only sees words can't tell these assume something about you.

Was replacing the rules worth it? Yes: weird questions nearly halved, on data the model never saw. But one in nine served questions is still weird.

## Things that should make you squint

- **One labeller (me).** Relabelling 50 test questions 17 days later, I agreed with myself 40 times (Cohen's kappa 0.68), mostly slipping on "about a group" (*"Do a lot of men…"*, general) vs "aimed at a group" (*"Men, do you…"*).
- **Few fixable questions in test.** With only 24 and 13 fixable in the challenge and primary sets, one question moves fixable recall by 4–8 points.
- **Enriched data flattered cross-validation.** Train's directed questions mostly announce themselves. Fixable recall was 0.70 in cross-validation but 0.33 on the challenge set. Directed questions without group words are a blind spot, and only the random set reveals it.
- **I designed the guideline and features on this same data.** The comma buckets came from staring at these questions, so they may fit them better than whatever Reddit writes next.

## What's next

Next up: a model that understands meaning (sentence embeddings or an LLM), so *"butterflies with her"* and *"romantically scammed"* stop slipping through. Then the rewriter, which turns *"Men, what's your favourite cologne?"* into something you can ask anyone. Got a partner and a quiet evening? Try socurious.
