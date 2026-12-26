import os
from psycopg_pool import ConnectionPool

# one pool for the whole api, opened/closed in main.py
# reusing connections skips the ~130ms (1s+ when the db is cold) connect on every request
# check= tests a connection before handing it out, incase the db dropped it while idle
pool = ConnectionPool(
    os.getenv("DATABASE_URL", ""),
    min_size=1,
    max_size=5,
    check=ConnectionPool.check_connection,
    open=False,
)

# directed classifier (ADR 012/013): only serve questions the model is >= 80% sure are general
# NULL p_general = not classified yet, not served either. kept in sync with SERVE_THRESHOLD in src/transform/filters.py
SERVE_THRESHOLD = 0.8
# personal classifier (ADR 014): and only questions it's >= 70% sure are personal (about the person answering)
# NULL p_personal isn't served either. kept in sync with PERSONAL_THRESHOLD in src/transform/filters.py
PERSONAL_THRESHOLD = 0.7

# special decks: questions aimed at one group, which the main feed hides (p_general < 0.8, the directed classifier).
# who it's aimed at comes from how it addresses the reader: "Ladies, ...", "Women who ...", "As a woman ...", or a
# ", ladies?" at the end. same for men. questions that mention both but address neither aren't in either deck
DECKS = {
    "girls": r"^\s*(ladies|women|girls|gals|females)\M|^\s*(as an?|for) (woman|women|girl|girls|lady|ladies|female|mom|mother|wife)\M|,\s*(ladies|women|girls|gals)\s*[?!.]*\s*$",
    "guys": r"^\s*(men|guys|gentlemen|fellas|dudes|boys|males|bros)\M|^\s*(as an?|for) (man|men|guy|guys|dude|dudes|male|dad|father|husband)\M|,\s*(men|guys|fellas|gentlemen|dudes|bros)\s*[?!.]*\s*$",
}

# questions that talk about the site they came from ("tell Reddit", "Redditors", "this app") aren't served anywhere.
# the pipeline rejects new ones (mentions_platform in src/transform/filters.py, kept in sync), this hides the ones already in
# the table. to bring them back: drop the "q.text !~* %s" conditions below
# questions that take something about the reader for granted ("Why did you cheat?", "What made you quit?") are hidden
# until the rewriter fixes them (assumes_reader in src/transform/filters.py, kept in sync). to bring them back: drop the
# ASSUMES conditions below
ASSUMES = r"^\s*(why (did|do|does|are|were|have|would) you|what made you)\M"
# questions written to a crowd ("y'all", "does anyone else...", "who here...") are hidden too until the rewriter asks them
# to one person (crowd_question in src/transform/filters.py, kept in sync). to bring them back: drop the CROWD conditions
CROWD = r"\m(y['’]?all|you all|(all|any|many|much|most|some|few|which|who) of (you|ya)|who among you|who here|anyone here|anybody here)\M|^\s*((does|do|has|have|did|is|was|can|would|will) (anyone|anybody)|(anyone|anybody)\M)"
PLATFORM = r"\m(reddit\w*|subreddits?|r/\w+|redditors?|upvot\w*|downvot\w*|lemmy\w*|lemmings?|fediverse|fedi|piefed|kbin|mbin|mastodon)\M|\mthis (app|sub|site|thread|post|community)\M|\min the comments\M"

def fetch_random_question(
        topic: list[str] | None = None,
        min_intimacy: float | None = None,
        max_intimacy: float | None = None,
        depth: int | None = None,
        ):
    with pool.connection() as conn:

        conditions = ["q.p_general >= %s", "q.p_personal >= %s", "q.text !~* %s", "q.text !~* %s", "q.text !~* %s", "q.hidden_at IS NULL"]
        params = [SERVE_THRESHOLD, PERSONAL_THRESHOLD, PLATFORM, ASSUMES, CROWD]

        if topic:
            # join %s by the number of topics written, eg: placeholders = '%s,%s'
            placeholders = ','.join(['%s'] * len(topic))
            conditions.append(f"c.name IN ({placeholders})")
            # extend lets u write WHERE c.name IN (%s,%s)
            # -    with params ['relationships', 'career']
            params.extend(topic)

        if min_intimacy is not None:
            conditions.append("q.intimacy_score >= %s")
            params.append(min_intimacy)

        if max_intimacy is not None:
            conditions.append("q.intimacy_score <= %s")
            params.append(max_intimacy)

        # our own intimacy levels (ADR 016, migration 012): 0 Surface Level, 1 Diving Deeper, 2 Abyss. the site uses this
        # now; min / max_intimacy (the old pretrained score) still work for older clients
        if depth is not None:
            conditions.append("q.depth = %s")
            params.append(depth)

        # categories only joined when filtering by topic, so questions without a category still show up
        topic_join = "JOIN question_category qc ON q.id = qc.question_id JOIN categories c ON qc.category_id = c.id" if topic else ""
        row = conn.execute(f"""
            SELECT DISTINCT q.id, q.text, q.intimacy_score, random() AS r
            FROM questions q
            {topic_join}
            WHERE {' AND '.join(conditions)}
            ORDER BY r
            LIMIT 1
        """, params).fetchone()

    return {"id": row[0], "text": row[1], "intimacy_score": float(row[2])} if row else None

def fetch_random_questions(
        topic: list[str] | None = None,
        min_intimacy: float | None = None,
        max_intimacy: float | None = None,
        limit: int = 12,
        deck: str | None = None,
        depth: int | None = None):
    with pool.connection() as conn:

        conditions = ["q.p_general >= %s", "q.p_personal >= %s", "q.text !~* %s", "q.text !~* %s", "q.text !~* %s", "q.hidden_at IS NULL"]
        params = [SERVE_THRESHOLD, PERSONAL_THRESHOLD, PLATFORM, ASSUMES, CROWD]
        if deck:
            # a special deck replaces the main feed's filters (and ignores intimacy)
            conditions = ["q.p_general < %s", "q.text ~* %s", "q.text !~* %s", "q.text !~* %s", "q.text !~* %s", "q.hidden_at IS NULL"]
            params = [SERVE_THRESHOLD, DECKS[deck], PLATFORM, ASSUMES, CROWD]
            min_intimacy = max_intimacy = depth = None

        if topic:
            placeholders = ','.join(['%s'] * len(topic))
            conditions.append(f"c.name IN ({placeholders})")
            params.extend(topic)

        if min_intimacy is not None:
            conditions.append("q.intimacy_score >= %s")
            params.append(min_intimacy)

        if max_intimacy is not None:
            conditions.append("q.intimacy_score <= %s")
            params.append(max_intimacy)

        # our own intimacy levels (ADR 016, migration 012): 0 Surface Level, 1 Diving Deeper, 2 Abyss. the site uses this
        # now; min / max_intimacy (the old pretrained score) still work for older clients
        if depth is not None:
            conditions.append("q.depth = %s")
            params.append(depth)

        topic_join = "JOIN question_category qc ON q.id = qc.question_id JOIN categories c ON qc.category_id = c.id" if topic else ""
        rows = conn.execute(f"""
            WITH matching AS (
                SELECT DISTINCT q.id, q.text, q.intimacy_score
                FROM questions q
                {topic_join}
                WHERE {' AND '.join(conditions)}
            )
            SELECT id, text, intimacy_score
            FROM matching
            ORDER BY random()
            LIMIT %s
        """, params + [limit]).fetchall()

    return [{"id": r[0], "text": r[1], "intimacy_score": float(r[2])} for r in rows]


# hand-picked blacklist (migration 011): the admin hide button on the site. hidden questions are skipped everywhere above
# (q.hidden_at IS NULL). returns False if there's no question with that id
def set_hidden(question_id: int, hidden: bool) -> bool:
    with pool.connection() as conn:
        row = conn.execute(
            f"UPDATE questions SET hidden_at = {'NOW()' if hidden else 'NULL'} WHERE id = %s RETURNING id",
            (question_id,),
        ).fetchone()
    return row is not None
