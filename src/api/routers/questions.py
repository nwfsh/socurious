import os
import secrets

from fastapi import APIRouter, Header, HTTPException, Query, Request
from src.api.services.question_service import get_random_question, get_random_questions, hide_question
from src.api.limiter import limiter
from typing import List, Literal

router = APIRouter()

# per visitor (ip). each deck load or topic / intimacy change is one request
RATE_LIMIT = "60/minute"

@router.get("/random")
@limiter.limit(RATE_LIMIT)
def random_question(
        request: Request,
        topic: List[str] | None = Query(None, max_length=20),
        min_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        max_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        depth: int | None = Query(None, ge=0, le=2),  # 0 Surface Level, 1 Diving Deeper, 2 Abyss (ADR 016)
        ):
    return get_random_question(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy, depth=depth)

@router.get("/random/batch")
@limiter.limit(RATE_LIMIT)
def random_questions(
        request: Request,
        topic: List[str]| None = Query(None, max_length=20),
        min_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        max_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        limit: int = Query(12, ge=1, le=50),
        deck: Literal["girls", "guys"] | None = None,  # special decks, see DECKS in question_repo
        depth: int | None = Query(None, ge=0, le=2),  # 0 Surface Level, 1 Diving Deeper, 2 Abyss (ADR 016)
        ):
    return get_random_questions(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy, limit=limit, deck=deck, depth=depth)


# admin hide button: only works with the right X-Admin-Key header. ADMIN_KEY lives in the api's env only (never the
# site's VITE_ env, that gets bundled into the public js). no ADMIN_KEY set = hiding is switched off
ADMIN_RATE_LIMIT = "30/minute"


def check_admin(key: str | None):
    admin_key = os.getenv("ADMIN_KEY", "")
    if not admin_key or not key or not secrets.compare_digest(key, admin_key):  # compare_digest: no timing hints
        raise HTTPException(status_code=401, detail="Not allowed")


@router.post("/{question_id}/hide")
@limiter.limit(ADMIN_RATE_LIMIT)
def hide(request: Request, question_id: int, x_admin_key: str | None = Header(None)):
    check_admin(x_admin_key)
    return hide_question(question_id, True)


@router.delete("/{question_id}/hide")
@limiter.limit(ADMIN_RATE_LIMIT)
def unhide(request: Request, question_id: int, x_admin_key: str | None = Header(None)):
    check_admin(x_admin_key)
    return hide_question(question_id, False)
