# StudyGarage

## Run locally (Python 3.10+)
    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    copy .env.example .env          # macOS/Linux: cp .env.example .env  (then set SECRET_KEY)
    python app.py                   # open http://127.0.0.1:5000
    pytest                          # run tests

Demo login: demo@studygarage.local / Demo@12345 (remove before going live).
The database is created and seeded on first run. Bootstrap loads from a CDN, so styling needs internet.

## Structure
app.py (routes and validation), db.py (SQLite), services.py (eligibility, TF-IDF),
data/seed.json (sample jobs, notes, questions), templates/, static/, tests/

## API (JSON; POST/PUT need the X-CSRF-Token header)
POST register, login, logout | GET/PUT me | GET jobs | POST jobs/<id>/save
GET learning, topics, results | POST progress, ask, tests, tests/<id>/submit
GET/POST tasks | PUT tasks/<id>          (all under /api/)

## Job data: verify before real use
Age limits, education rules, relaxations and syllabus are illustrative, not taken from any notification.
No dates or vacancies are included. After checking an official notification, update the row, for example:

    sqlite3 studygarage.db "UPDATE jobs SET open_date='YYYY-MM-DD', close_date='YYYY-MM-DD', pdf='<official url>', verified_on='YYYY-MM-DD', min_age=18, max_age=30 WHERE id=1"

Status (Upcoming, Open, Closed) is then calculated automatically.

## Not included yet
LLM API integration, automatic notification fetching, an admin screen, email/push reminders,
per-job category relaxations, login rate limiting, production server setup.
