import time
import requests

from src.adapters.reddit_rss import RawPost

# lemmy's public api, no account or key needed to read public posts (ADR 015)
# reddit shut down every .rss feed on 2026-11-13, so this replaced the rss adapter
LEMMY_API_URL = "https://{instance}/api/v3/post/list"
USER_AGENT = "socurious-pipeline/0.1 (personal project, read-only)"
PAGE_SIZE = 50  # lemmy's max per page


class LemmyAdapter:
    def __init__(self, communities: list[str], instance: str = "lemmy.world", pages: int = 2):
        self.communities = communities  # e.g. ["asklemmy"], no "c/"
        self.instance = instance        # lemmy.world also lists posts federated from other servers
        self.pages = pages              # newest 100 posts a run, asklemmy gets a few dozen a day

    def fetch_all(self) -> list[RawPost]:
        posts = []
        for community in self.communities:
            posts.extend(self._fetch(community))
        return posts

    def _fetch(self, community: str) -> list[RawPost]:
        posts = []
        for page in range(1, self.pages + 1):
            if page > 1:
                time.sleep(2)  # be polite between pages
            res = requests.get(
                LEMMY_API_URL.format(instance=self.instance),
                params={"community_name": community, "sort": "New", "limit": PAGE_SIZE, "page": page},
                headers={"User-Agent": USER_AGENT},
                timeout=30,
            )
            print(f"  {res.url} -> status={res.status_code}")
            res.raise_for_status()

            for item in res.json()["posts"]:
                post = item["post"]
                # skip pinned mod posts and anything deleted or removed
                if post.get("featured_community") or post.get("featured_local") or post.get("deleted") or post.get("removed"):
                    continue
                posts.append(RawPost(
                    source_name=f"c/{community}",
                    post_id=str(post["id"]),  # lemmy.world's id for the post, unique within this instance
                    author=item.get("creator", {}).get("name"),
                    title=post["name"],
                    url=post["ap_id"],        # the post's permanent url on whichever server it came from
                ))
        return posts
