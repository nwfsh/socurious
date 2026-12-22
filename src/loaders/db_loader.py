import psycopg
from src.adapters.lemmy import LemmyAdapter
# from src.adapters.reddit_rss import RedditRSSAdapter  # reddit rss is dead (ADR 015), see ADAPTERS below
import os
from dotenv import load_dotenv
from collections import Counter
from src.transform.filters import should_reject


load_dotenv()

# which adapter fetches each platform. reddit isn't here anymore: it shut down every .rss feed on 2026-11-13 (ADR 015),
# so its sources are skipped. their old questions stay in the table
ADAPTERS = {
    "lemmy": lambda name: LemmyAdapter([name.removeprefix("c/")]),
    # "reddit": lambda name: RedditRSSAdapter([name]),  # dead since 2026-11-13, kept in case reddit brings feeds back
}

def main():
    # grab sources, then close the connection so it doesnt sit idle during the sleeps
    # (the db server drops idle connections, which crashed the commit at the end)
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        sources = conn.execute("SELECT id, name, platform FROM sources").fetchall()

    # fetch everything first, no db connection open
    fetched = []
    for source_id, source_name, platform in sources:
        if platform not in ADAPTERS:
            print(f"{source_name}: skipped, no working adapter for {platform}")
            continue
        posts = ADAPTERS[platform](source_name).fetch_all()
        print(f"{source_name}: fetched {len(posts)}")
        fetched.append((source_id, posts))

    total = sum(len(posts) for _, posts in fetched)
    if total == 0:
        # every feed came back empty, fail loudly instead of passing with nothing
        raise SystemExit("fetched 0 posts from every source, check the adapters")

    # now open a fresh connection just for the inserts
    with psycopg.connect(os.getenv("DATABASE_URL")) as conn:
        for source_id, posts in fetched:
            for post in posts:
                conn.execute(
                    """
                    INSERT INTO raw_questions (source_id, post_id, raw_title, url, author)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (source_id, post_id) DO NOTHING
                    """,
                    ##  old posts wont get inserted into database
                    (source_id, post.post_id, post.title, post.url, post.author),
                )
        conn.commit()

    print(f"total fetched: {total}")


if __name__ == "__main__":
    main()
