# "Ladies, …": Teaching a Model Who a Question Is Talking To

socurious is my side project: a pipeline that turns Reddit posts into a feed of questions to ask friends, family or your partner, the kind that get people to open up. It cleans questions, drops near-duplicates and tags each with a topic and intimacy level.

The catch is the source. Reddit questions are written *at* someone: "Men, …", "Women who …", "Nurses of Reddit, …". Ask one across the dinner table and the person opposite probably isn't in that group. A good opener works for whoever you're with.

**TL;DR:** I replaced my hand-written regex rules with a classifier. On a random sample of real questions, it cuts weird questions from 21 to 11 per 100 shown (my old rules: 18), while keeping 92% of the good ones. It still misses directed questions that don't announce who they're for.

## My regex era

My first fix was a regex rule that stripped leading addresses like "Men, …". It handled about 226 questions, then every edge case needed its own guard: "Why do men…" must stay, but "Men, why do you…" should go. My rule set was growing faster than the list of things it caught.

So: **stop writing rules and learn them from labelled examples.** Each question gets one of three labels, decided by one test: *remove who it's addressed to; can a typical partner answer it from their own life?*

- **general**: already fine. *"What truth about life did you learn too late?"*
- **fixable**: aimed at a group, but survives a rewrite. *"Men, what's your favourite fragrance/cologne to wear?"*
- **unsalvageable**: only the group can answer. *"People whose house straddles a state line, what's that like?"*

## Labelling 784 questions by hand (it's fine, I'm fine)

Out of about 12,300 raw Reddit questions, a random sample is mostly general, so I also picked questions containing group words like "men" or "people who", and later ones that *looked* fixable ("Ladies, …").

Take a look at Figure 1: the random rows are mostly blue (general), while the hand-picked rows hold most of the weird ones.

![Figure 1](img/fig1.png)

*Figure 1: Where my 784 labelled questions came from, and what I labelled them.*

I locked away a test set the model never saw until the very end, and scored it as two parts: the **random sample** (150), which shows what the app will really feel like, and the **group-word questions** (85), the tricky ones. Surprise: 32 of the 150 random questions (21%) are directed, far more than I'd assumed.

## Picking a model that isn't trying too hard

I tried Naive Bayes, L1 logistic regression and gradient boosting, all reading the same features: words, short phrases, the first word, and shapes I designed. My favourite is the **comma bucket**, which counts the words before an early comma. One word ("Men,") almost always means fixable; a long filter ("Men who have been cheated on,") leans unsalvageable.

To pick one, I used cross-validation: train on most of my labels, quiz on the rest, repeat. Logistic regression did best, scoring 0.76 out of 1 on questions it hadn't trained on (boosting 0.74, Naive Bayes 0.69), using a score that counts all three labels equally.

Figure 2 shows that more labels kept helping. Each extra batch made its guesses on unseen questions better.

![Figure 2](img/fig2.png)

*Figure 2: Logistic regression's accuracy on questions it hadn't trained on (cross-validation), as I fed it more labels.*

## The report card

The rule for the app: only show a question if the model is at least 80% sure it's general. Here's how that does on the random test sample, compared with doing nothing (the dummy) and with my old rules. Take a look at Figure 3.

![Figure 3](img/fig3.png)

*Figure 3: Weird questions per 100 shown, on 150 random questions it never saw.*

The model nearly halves the weird questions: 89% of what it shows is fine. It catches the "Women who …" shape my regex never could: *"Women who casually dated multiple people at the same time, how did you eventually narrow it down…"*.

But Figure 4 shows what it misses.

![Figure 4](img/fig4.png)

*Figure 4: Directed questions in the test set that the model blocked vs let into the feed.*

On questions with group words, it blocks 41 of 49 (84%). On the random sample, only 19 of 32 (59%). The ones that slip through don't have a group word to spot: *"Do you get butterflies with her?"* is fixable (a "her" assuming who your partner is), and *"What was your experience with being romantically scammed?"* is unsalvageable. A model that only reads words can't tell that these assume something about you.

Was replacing the rules worth it? Yes: weird questions nearly halved, on data it never saw. But one in nine shown questions is still weird.

## Things that should make you squint

- **One labeller (me).** Relabelling 50 test questions 17 days later, I agreed with myself 40 times (Cohen's kappa 0.68), mostly slipping on "about a group" (*"Do a lot of men…"*, general) vs "aimed at a group" (*"Men, do you…"*).
- **Few fixable questions in test.** With only 24 and 13 fixable in the two test parts, getting one more question right or wrong changes the fixable score by 4–8%.
- **My hand-picked questions flattered cross-validation.** Training was mostly group-word questions, which announce themselves. It caught 70% of fixable questions in cross-validation but only 33% in the group-word test. Only the random sample shows the no-group-word blind spot.
- **I designed the guideline and features on this same data.** The comma buckets came from staring at these questions, so they may fit them better than whatever Reddit writes next.

## What's next

A model that understands meaning (sentence embeddings or an LLM), so *"butterflies with her"* and *"romantically scammed"* stop slipping through. Then the rewriter, which turns *"Men, what's your favourite cologne?"* into something you can ask anyone. Got a partner and a quiet evening? Try socurious.
