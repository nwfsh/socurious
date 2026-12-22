# Labelling guidelines: personal vs not personal, and niche

How to give each question its two labels from ADR 014. The ADR records *why* these labels exist; this file records *how* to apply them.

This file is meant to change. When you make a new call while labelling, add it to the edge cases with the date. If you change an existing call after labelling has started, recheck the questions you already labelled of that type.

## Label 1: personal vs not personal

For now this is two-way: `personal` vs everything else. Discussion (opinions, debates) and other (facts, trivia, advice) are both `not_personal`; they can be split later if a discussion deck gets built.

> Does the answer tell you something about **them**, or about what they think of **something else**?

| Label | Meaning | Examples |
|---|---|---|
| `personal` | The answer comes from the person's own life: their memories, feelings, habits, preferences, values, relationships, or what they'd do in a hypothetical. Hearing it, you learn something about them. | *"What celebrity's death really affected you?"*, *"Which one habit changed your life?"*, *"Would you prefer a stable family life with money trouble, or money without a social life?"* |
| `not_personal` | Everything else: a view on, or facts about, something outside the person (society, the world, other people, a debate), trivia, advice, recommendations. You learn little about them. | *"Is reincarnation real?"*, *"Did social media replace the soap opera?"*, *"How does Europe make money?"* |

### Rules

**"You" doesn't make it personal.** Almost every question says "you". *"What do you think is the right age to marry?"* asks for a view on marriage in general → `not_personal`. Ask what the answer is *about*, not who it's addressed to.

**Their own experience of a topic is personal.** *"What made you believe ghosts are real?"* is about something that happened to them → `personal`, even though ghosts are a discussion topic. *"Are ghosts real?"* → `not_personal`.

**Hypotheticals about themselves are personal.** *"Would you rather…"*, *"What would you do if…"* → `personal`. Hypotheticals about the world (*"What if Germany had won WW2?"*) → `not_personal`.

**Recommendations, advice and factual questions are not personal.** *"What tourist trap is worth the hype?"*, *"How do I stop worrying about grades?"*, *"How does Europe make money?"* The answer is about the place, the advice or the fact, not the person. These are often weak for both decks; label them `not_personal`.

**Group-aimed questions about their own experience are personal.** *"Avoidant men: what makes you want distance?"*, *"What's it like to date a doctor?"* Whether it's aimed at a group is the directed classifier's job, not this label's. Label by what the answer is about.

**"How do you get over X?" is advice, so not personal.** *"How do you stop the aching hope after a breakup?"*, *"How do you open up your heart after heartbreak?"*, *"How do you become a morning person?"* These ask for a method, like "how to…".

**"Thoughts on X" about relationships, dating or sex is personal.** *"Thoughts on casual sex vs waiting?"*, *"Thoughts on a partner using dating apps for attention?"* The natural answer is their own stance for their own relationships.

**Hypotheticals and preferences about themselves are personal.** Including taste questions without "your": *"What's the most delicious soda?"*, *"Would you get a robot partner over a real one?"*

**Life lessons and "what matters" are personal.** *"What's a harsh truth about life…?"*, *"What actually matters in life?"*, *"What facts should everyone know?"*, *"What advice sounds fake but is real?"*, *"What privilege do most people not realise they have?"* The answer is their own view of life, shaped by their experience. Rarely do two people give the same answer, so it tells you about them.

**Telling feelings or people apart is personal.** *"How can you tell romantic from platonic feelings?"*, *"What's a sign someone is secretly jealous of you?"*, *"Why do we miss a version of ourselves?"* They'd answer from how it works for them.

**"Why do you think [group] does X?" is not personal.** *"Why do you think Gen Z cares so much what others think?"* It's a view about other people.

**"Thoughts on X" is personal when X is something they'd have their own taste or take on** (a game, a phone, an activity): *"How do you feel about GTA 6?"*, *"What do you think of the new iPhone?"* Not when it's a view on society or a group (see "why do you think [group]…").

**No context, or not a question, is not personal.** *"How would you feel?"*, *"What is your opinion on this?"*, *"Is there someone who would like to talk right now?"* On a card, nobody could answer it.

**Relationships count as their life.** *"How often do you text your SO?"*, *"How seen do you feel in your relationships?"* → `personal`.

## Label 2: niche vs not niche (parked)

Parked on 2026-12-22 to build the personal model first. Kept here for when it comes back.

> Could a **typical person** answer it without looking anything up, and would they know what it's referring to?

| Label | Meaning | Examples |
|---|---|---|
| `not niche` | Anyone can answer from what they already know or have lived. It can name something specific, as long as most people know it (GTA, Spider-Man, ChatGPT, Scrubs). Opinion questions anyone can have a take on are `not niche`, even on big topics. | *"Is reincarnation real?"*, *"What's the first comic book you read?"* |
| `niche` | A typical person would need to look something up, or wouldn't know what it refers to: a specific game, subreddit, subculture, local detail or specialist fact. | *"What's some of your favourite flash games on sites like Y8?"*, *"Is there a subreddit like r/SpeculativeEvolution…?"*, *"Why is Martian Manhunter portrayed as Black?"* |

### Rules

**Opinion vs fact.** A big topic isn't niche if anyone can give an opinion (*"Was the universe always there?"* → `not niche`). A question with one correct answer that most people don't know is niche (*"When did regular people start criticising their country?"* → `niche`).

**Personal questions can be niche too.** *"What flash games did you play on Y8?"* → `personal`, `niche`. The niche label is about whether the reference is known, not about the kind of question.

**Niche is a spectrum; the label is a cut-off on it.** How many people know the reference runs from everyone to almost no one. Draw the line at the friends-and-family test below, and let the model's probability carry the in-between.

**When unsure whether something is widely known**, ask: would most of your friends and family know it without asking? If not → `niche`.

## When you can't decide

If you can't decide in about 10 seconds, press **skip for now** and come back at the end. If it's still unclear then, pick the closer label and add the case below.

## Edge cases

| # | Question | Label | Why | Added |
|---|---|---|---|---|
| 1 | *"What do you think is the right age to marry for a woman & why?"* | not personal, not niche | A view on marriage in general, not about their own life. | 2026-12-22 |
| 2 | *"What made you 100% believe that ghosts are real?"* | personal, not niche | Asks for their own experience, even though the topic is a debate. | 2026-12-22 |
| 3 | *"What is a tourist trap that is actually worth the hype?"* | not personal, not niche | A recommendation: the answer is about the place. | 2026-12-22 |
| 4 | *"You also watching Scrubs?"* | personal, not niche | About their own habits; Scrubs is widely known. | 2026-12-22 |
| 5 | *"How does Europe make money?"* | not personal, niche | A factual question most people would need to look up. | 2026-12-22 |
| 6 | *"What does true love feel like?"* | personal, not niche | Phrased generally, but the only real way to answer is from their own feelings. Compare *"Is true love real?"* → not personal. | 2026-12-22 |
| 7 | *"Would the mummy make a good multiplayer game where you escape a pyramid full of monsters and traps?"* | not personal, not niche | The Mummy is widely known, and the question describes the game, so anyone can have a take. | 2026-12-22 |

## Change log

- 2026-12-22: first version, written for the ADR 014 pilot.
- 2026-12-22: consistency pass over all 500. Group-aimed own-experience questions are personal (6 labels flipped); "how do you get over X" is advice, not personal; "thoughts on" relationship/dating/sex questions are personal (2 flipped). Hypotheticals, preferences and life lessons are personal; "why do you think [group]…" is not. Taste "thoughts on" is personal; no-context questions are not. Second pass: life lessons, telling feelings/people apart and creative hypotheticals are personal. 28 labels changed in total.
- 2026-12-22: niche parked; only label 1 is being labelled for now.
- 2026-12-22: label 1 is now `personal` vs `not_personal` (discussion and facts/advice both count as not personal). Pilot labels already given as `discussion` were renamed.
