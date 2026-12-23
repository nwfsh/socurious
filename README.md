# socurious
a deck of questions to get to know your friends, family or partner better. questions come from "ask" communities online (reddit, now lemmy), get cleaned, deduped and filtered by models i trained on my own labels, then served one card at a time.

## how it works

1. **fetch** (daily, github actions): new posts from c/asklemmy on lemmy.world. reddit shut down its rss feeds on 2026-11-13 so it's lemmy now (ADR 015), the old reddit questions are still in the db
2. **clean + dedup**: hard reject rules, then embedding dedup so near-duplicates don't show up twice
3. **classify**: two classifiers trained on my labels, saved as scores on each question
   - **directed** -> is the question aimed at a group ("Ladies, ...", "Men who ...") instead of a person (ADR 012/013). only served if P(general) >= 0.8, group ones are kept for girls/guys night decks later
   - **personal** -> is the answer about the person, not just a debate take (ADR 014). only served if P(personal) >= 0.7
   - plus a topic label and a pretrained intimacy score
4. **api** (fastapi on render): random batches of served questions, filtered by intimacy level
5. **site** (vite + react on vercel): pick an intimacy level (Surface Level, Diving Deeper or Abyss), add who's playing, flip through cards, end the session to see how many you went through

### in progress

- **our own intimacy levels** (ADR 016): the pretrained score rewards sex words n misses real vulnerability, so i'm labelling 300 questions myself to train a model for the levels instead
- **rewriter**: a local llm (ollama) suggests keep / rewrite / drop for questions that assume your gender or who you're into, i approve each one before anything goes live

## file structure

```
socurious/
├── .github/workflows/pipeline.yml   daily run: fetch -> clean/dedup -> classify
├── migrations/                      postgres schema, 001 to 010, run in order
├── src/
│   ├── adapters/                    lemmy.py (live), reddit_rss.py (dead since rss shutdown)
│   ├── loaders/db_loader.py         fetch step, saves posts into raw_questions
│   ├── transform/                   raw_questions -> questions
│   │   ├── filters.py               hard reject rules + directed/personal classifiers n their thresholds
│   │   ├── load_clean.py            clean + dedup + classify, inserts into questions
│   │   ├── classify.py              topic + intimacy score
│   │   ├── review_*.py              look over what filters/classify did
│   │   └── ...                      dedup tuning, embedding tests, reset
│   ├── api/                         fastapi backend: routers -> services -> repository (sql), rate limited
│   └── ml/                          offline ml, run by hand, not in the pipeline
│       ├── common.py                shared helpers (jsonl, paths)
│       ├── topic/                   topic classifier experiments
│       ├── directed/                directed classifier: label, train, compare, backfill (see its README)
│       ├── personal/                personal classifier: sample, label, compare, backfill
│       ├── depth/                   intimacy level labeller (ADR 016)
│       └── rewrite/                 llm rewrite suggestions + review app
├── data/                            hand labels + results for each ml task (topic, directed, personal, depth, rewrite)
├── models/                          trained .joblib models (directed, personal)
├── notebooks/result.ipynb           all the ml results in one place
├── frontend/                        vite + react + tailwind/shadcn
│   └── src/
│       ├── App.tsx, main.tsx
│       └── components/              CardBox, QuestionCard, Stack, Dock, Nav, ModeSelectModal, ...
├── docs/
│   ├── adr/                         decision records 001 to 016
│   ├── guidelines/                  how i label: directed, personal, depth
│   ├── blog/                        write-up on the directed classifier
│   └── notes.txt, futurefeatures.txt, ...
├── requirements.txt                 pipeline deps
└── requirements-api.txt             api deps
```

## running it

- pipeline: `python3 -m src.loaders.db_loader`, then `python3 -m src.transform.load_clean`, then `python3 -m src.transform.classify` (needs `DATABASE_URL`, `HF_TOKEN` in `.env`)
- api: `uvicorn src.api.main:app --reload`
- site: `cd frontend && npm install && npm run dev`
- labellers: `streamlit run src/ml/<task>/app.py`
