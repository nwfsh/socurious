from fastapi import APIRouter, Query, Request 
from src.api.services.question_service import get_random_question, get_random_questions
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

        ):
    return get_random_question(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy)

@router.get("/random/batch")
@limiter.limit(RATE_LIMIT)
def random_questions(
        request: Request,
        topic: List[str]| None = Query(None, max_length=20),
        min_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        max_intimacy: float | None = Query(None, ge=-0.25, le=1.0),
        limit: int = Query(12, ge=1, le=50),
        deck: Literal["girls", "guys"] | None = None,  # special decks, see DECKS in question_repo
        ):
    return get_random_questions(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy, limit=limit, deck=deck)