import re
from langdetect import detect, LangDetectException
from profanity_check import predict

 # also desinging which function should run first to filter out the bad results 
 # and kick off to the next one asap 


def extract_question(text: str) -> str | None:
    """If the title contains a question followed by non-question trailing
    text, extract just the question part. Returns None if no '?' found."""
    text = text.replace("？", "?")  # full-width question mark (chinese / japanese keyboards) counts too
    if "?" not in text:
        return None
    
    # split at ? 
    question_part, _, trailing = text.partition("?")
    cleaned = (question_part + "?").strip()
    return cleaned[0].upper() + cleaned[1:] if cleaned else cleaned


def contains_i_pronoun(title:str) -> bool:
    return bool(re.search(r'\bI\b', title, re.IGNORECASE))

def contains_me_pronoun(title: str) -> bool:
    return bool(re.search(r'\bme\b', title))

def contains_my_pronoun(title: str) -> bool:
    return bool(re.search(r'\bmy\b', title, re.IGNORECASE))

def contains_im_pronoun(title: str) -> bool:
    return bool(re.search(r'\bim\b', title, re.IGNORECASE))

def is_too_short(title: str, min_words: int = 4) -> bool:
    if title is None:
        return False
    words = [w for w in title.strip().split() if any(c.isalnum() for c in w)]
    return len(words) < min_words

def targets_specific_group(title: str) -> bool:
    t = title.lower()
    patterns = ["people who", "for those with", "to the people of", "to those who", " as a ", "what are your stories", "in reddit"]
    return any(p in t for p in patterns)

def targets_reddit_audience(title: str) -> bool:
    t = title.lower()
    return bool(re.search(r'\bof reddit\b', t))

## talks about the site it was posted on ("tell Reddit", "Redditors", "this subreddit", "this app"), not a question for a friend
## kept in sync with PLATFORM in src/api/repository/question_repo.py, which hides the ones already in the questions table
PLATFORM_PATTERN = r"\b(reddit\w*|subreddits?|r/\w+|redditors?|upvot\w*|downvot\w*|lemmy\w*|lemmings?|fediverse|fedi|piefed|kbin|mbin|mastodon)\b|\bthis (app|sub|site|thread|post|community)\b|\bin the comments\b"

def mentions_platform(title: str) -> bool:
    return bool(re.search(PLATFORM_PATTERN, title, re.IGNORECASE))

## takes for granted something about the reader's life ("Why did you cheat?", "What made you quit?", "Why are you still
## single?"): fine for whoever it's true for, awkward for everyone else. NOT rejected here, so the rewriter can turn them
## into ones that ask first ("Have you ever cheated? Why?"). the api hides them until then
## kept in sync with ASSUMES in src/api/repository/question_repo.py
ASSUMES_PATTERN = r"^\s*(why (did|do|does|are|were|have|would) you\b|what made you\b)"

def assumes_reader(title: str) -> bool:
    return bool(re.search(ASSUMES_PATTERN, title, re.IGNORECASE))

## written to a whole forum instead of one person ("What are y'all having for dinner?", "Does anyone else hate X?",
## "Who here..."). NOT rejected here: the rewriter turns them into ones that ask the reader ("Do you hate X?"), the api
## hides them until then. "anyone" only counts when it's who's being asked (at the start), not "have you told anyone?"
## kept in sync with CROWD in src/api/repository/question_repo.py
CROWD_PATTERN = (r"\b(y['’]?all|you all|(all|any|many|much|most|some|few|which|who) of (you|ya)|who among you|who here|anyone here|anybody here)\b"
                 r"|^\s*((does|do|has|have|did|is|was|can|would|will) (anyone|anybody)|(anyone|anybody)\b)")

def crowd_question(title: str) -> bool:
    return bool(re.search(CROWD_PATTERN, title, re.IGNORECASE))

def is_ama_format(title: str) -> bool:
    """Reddit AMA posts: 'ama' as a standalone word, often with age/gender flair."""
    return bool(re.search(r'\bama\b', title.lower()))


## two layers (ADR 012):
##   layer 1 format_reject   = is it even a usable question? these rules stay forever
##   layer 2 directed_reject = is it aimed at a group? regex for now, the directed classifier replaces this later
## cheap to expensive, layer 1 always runs first

def format_reject(title: str) -> tuple[bool, str | None, str | None]:
    title = extract_question(title)
    if title is None:
        return True, "not_a_question", None
    if is_too_short(title):
        return True, "too_short", None
    if contains_i_pronoun(title):
        return True, "contains_i", None
    if contains_me_pronoun(title):
        return True, "contains_me", None
    if contains_my_pronoun(title):
        return True, "contains_my", None
    if contains_im_pronoun(title):
        return True, "contains_im", None
    if is_ama_format(title):
        return True, "is_ask_me_anything", None
    if mentions_platform(title):
        return True, "mentions_platform", None

    # if not is_english(title):
    #     return True, "not_english"
    # if contains_hate_speech(title):
    #     return True, "contain_hate_speech"
    return False, None, title


## the old regex rules, kept as the baseline score_rules.py measures (ADR 012 step 2). no longer used by the pipeline
def directed_reject_rules(question: str) -> tuple[bool, str | None]:
    if targets_specific_group(question):
        return True, "contains_certain_group"
    if targets_reddit_audience(question):
        return True, "contains_reddit_audience"
    return False, None


## the directed classifier (ADR 012/013): words-only L1 logreg, loaded once on first use
## only serve a question if the model is >= 80% sure its general (ADR 012, clean feed over keeping every question)
SERVE_THRESHOLD = 0.8
_directed_model = None


def directed_classify(question: str) -> tuple[str, float]:
    """(most likely label, P(general)) for an already cleaned question"""
    global _directed_model
    if _directed_model is None:
        from src.ml.directed.logreg import load_or_train  # sklearn only loads when the classifier is first needed
        _directed_model = load_or_train()
    probs = _directed_model.predict_proba([question])[0]
    classes = list(_directed_model.classes_)
    return str(classes[probs.argmax()]), float(probs[classes.index("general")])


## the personal classifier (ADR 014): embeddings -> logreg. NOT a reject: every question gets its p_personal stored,
## and the api only serves p_personal >= 0.7. the rest stay in the table for a discussion deck later
PERSONAL_THRESHOLD = 0.7
_personal_model = None


def personal_classify(question: str) -> float:
    """P(personal) for an already cleaned question"""
    global _personal_model
    if _personal_model is None:
        from src.ml.personal.model import load_or_train
        _personal_model = load_or_train()
    return float(_personal_model.predict_proba([question])[0][list(_personal_model.classes_).index(True)])


## the depth model (ADR 016): our own intimacy level, 0 Surface Level, 1 Diving Deeper, 2 Abyss. NOT a reject, just stored
## so the site's levels can filter on it
_depth_model = None


def depth_classify(question: str) -> int:
    """0 / 1 / 2 for an already cleaned question"""
    global _depth_model
    from src.ml.depth.model import levels, load_or_train
    if _depth_model is None:
        _depth_model = load_or_train()
    return int(levels(_depth_model, [question])[0])


## takes an already cleaned question from format_reject, not a raw title
## reasons keep the label so the rewriter can find the fixable ones later:
##   directed_fixable / directed_unsalvageable, or directed_unsure = leans general but under 80% sure
def directed_reject(question: str) -> tuple[bool, str | None]:
    label, p_general = directed_classify(question)
    if p_general >= SERVE_THRESHOLD:
        return False, None
    return True, f"directed_{'unsure' if label == 'general' else label}"


## only the format rules reject now. directed questions are kept (with their label and p_general stored at insert):
## the main feed hides them, and the girls / guys night special decks are made of them
def should_reject(title: str) -> tuple[bool, str | None, str | None]:
    rejected, reason, question = format_reject(title)
    if rejected:
        return True, reason, None
    return False, None, question


    
