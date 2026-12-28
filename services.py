from datetime import date
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

LEVELS = {"10th": 1, "Intermediate": 2, "Diploma": 2, "Degree": 3, "B.Tech": 3, "Postgraduate": 4}
# Illustrative only. Replace with per-job values from each official notification.
RELAX = {"General": 0, "EWS": 0, "OBC": 3, "SC": 5, "ST": 5}

def status(job, today=None):
    today = today or date.today().isoformat()
    if not job["open_date"] or not job["close_date"]:
        return "Dates not verified"
    if today < job["open_date"]:
        return "Upcoming"
    return "Open" if today <= job["close_date"] else "Closed"

def eligibility(user, job):
    reasons = []
    limit = job["max_age"] + RELAX.get(user["category"], 0)
    if user["age"] < job["min_age"]:
        reasons.append(f"Age {user['age']} is below the minimum of {job['min_age']}.")
    if user["age"] > limit:
        reasons.append(f"Age {user['age']} is above the limit of {limit} for {user['category']}.")
    if LEVELS.get(user["education"], 0) < LEVELS[job["education"]]:
        reasons.append(f"Requires {job['education']} or higher.")
    return {"eligible": not reasons, "reasons": reasons}

def answer(query, notes, lang="en"):
    """notes: [topic, english, telugu]. Character n-grams work for both scripts."""
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
    matrix = vec.fit_transform([f"{t} {t} {en} {te}" for t, en, te in notes])
    scores = cosine_similarity(vec.transform([query]), matrix)[0]
    best = scores.argmax()
    telugu = lang == "te" or any("\u0c00" <= c <= "\u0c7f" for c in query)
    if scores[best] < 0.08:
        return "దీనికి నా దగ్గర సమాధానం లేదు." if telugu else "I don't have a note on that yet. Try an AIML topic name."
    return notes[best][2 if telugu else 1]
