# ADR 015: Get new questions from Lemmy after Reddit shut down RSS

**Status:** Accepted
**Date:** 2026-12-22

## Context

ADR 001 chose Reddit's public RSS feeds because the official API was closed to new self-service sign-ups. On **November 13, 2026, Reddit shut down every `.rss` URL** (announced on r/modnews on September 30). Feeds now return an empty Atom document titled "Not Found" from rss.reddit.com. The daily pipeline has been failing since about November 19 with every feed at 404.

Reddit offers no replacement for feeds outside communities you moderate. The API is still closed to new apps, and is reportedly ending in March 2027.

## Options

- **Scrape reddit.com.** Rejected, as in ADR 001: against Reddit's terms, quickly blocked, and breaks with every redesign.
- **Reddit API.** Not available to new apps, and reportedly ending.
- **Lemmy.** An open, federated, Reddit-like forum. Its REST API is public, needs no account or key to read public posts, and is meant to be used. It has the same kind of "ask" communities.
- **Stop adding questions.** Viable for a while: 8,579 questions, about 2,450 served after the personal filter (ADR 014).

## Decision

Fetch new questions from **c/asklemmy on lemmy.world** through Lemmy's public API:

```
GET https://lemmy.world/api/v3/post/list?community_name=asklemmy&sort=New&limit=50&page=1
```

- New `LemmyAdapter` in `src/adapters/lemmy.py`, returning the same `RawPost` as the RSS adapter. Cleaning, dedup, both classifiers and the API are unchanged; this is the swap ADR 001's adapter design was built for.
- The newest 100 posts per run (2 pages, 2 s apart). Pinned, deleted and removed posts are skipped.
- `post_id` is lemmy.world's id for the post; `url` is its permanent `ap_id`. lemmy.world also lists posts federated from other servers (lemmy.zip, reddthat.com…), which come through the same way.
- Migration 010 adds `c/asklemmy` as a source with platform `lemmy`. The loader picks an adapter by platform and skips platforms without one, so the Reddit sources stay (their questions remain) but aren't fetched.
- The site footer credits both Reddit and Lemmy.

## Dry run (2026-12-22)

The newest 100 asklemmy posts through the existing filters and classifiers (without the intimacy floor and dedup): **28 would be served**. 47 were hidden as not personal, 8 as directed, and 17 by the format rules. Served examples: *"What do you need to get off your chest right now?"*, *"What's the last dream you can remember?"*, *"What do you like to do when the power's out?"*.

## Consequences

- **Much lower volume.** asklemmy gets a few dozen posts a day, against hundreds across six subreddits. At roughly a quarter served, that's a handful of new cards a day.
- **A different community.** Lemmy users skew tech-leaning, with some meta posts about Lemmy itself. Both classifiers were trained on Reddit questions only, so the first Lemmy batches should be spot-checked; misses would be new labels for the personal or directed model.
- **More communities are cheap to add later:** one row in `sources` each (e.g. `nostupidquestions`).
