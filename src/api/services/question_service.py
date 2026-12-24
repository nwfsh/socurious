from src.api.repository.question_repo import fetch_random_question, fetch_random_questions, set_hidden
from fastapi import HTTPException

def get_random_question(topic: list[str] | None = None, min_intimacy: float | None = None, max_intimacy: float | None = None, depth: int | None = None):
    result = fetch_random_question(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy, depth=depth)
    if result is None:
        raise HTTPException(status_code=404, detail="No question found matching the given filters")
    return result

def get_random_questions(topic: list[str] | None = None, min_intimacy: float | None = None, max_intimacy: float | None = None, limit: int = 12, deck: str | None = None, depth: int | None = None):
    return fetch_random_questions(topic=topic, min_intimacy=min_intimacy, max_intimacy=max_intimacy, limit=limit, deck=deck, depth=depth)

def hide_question(question_id: int, hidden: bool = True):
    if not set_hidden(question_id, hidden):
        raise HTTPException(status_code=404, detail="No question with that id")
    return {"id": question_id, "hidden": hidden}
