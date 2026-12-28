import json, os, secrets, time
from datetime import date, timedelta
from functools import wraps
from pathlib import Path
from flask import Flask, abort, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash
from db import db, init_db, rows, run, seed_data
from services import LEVELS, RELAX, answer, eligibility, status

def load_env():
    env = Path(__file__).parent / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else abort(400, "Send a JSON object.")

def text(d, key, size=200):
    v = str(d.get(key, "")).strip()
    return v if 0 < len(v) <= size else abort(400, f"Enter a valid {key}.")

def profile_fields(d):
    try:
        age = int(d.get("age"))
    except (TypeError, ValueError):
        abort(400, "Age must be a number.")
    edu, cat = text(d, "education"), text(d, "category")
    if not 14 <= age <= 70 or edu not in LEVELS or cat not in RELAX:
        abort(400, "Check age (14-70), education and category.")
    return age, edu, cat

def day(value):
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        abort(400, "Use a valid date.")

def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not rows("SELECT 1 FROM users WHERE id=?", session.get("uid")):
            abort(401, "Please log in.")
        return fn(*a, **kw)
    return wrapper

def create_app(config=None):
    load_env()
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                      DATABASE=os.environ.get("DATABASE", "studygarage.db"),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      MAX_CONTENT_LENGTH=64 * 1024)
    app.config.update(config or {})
    with app.app_context():
        init_db()

    @app.teardown_appcontext
    def close(_):
        from flask import g
        if "db" in g:
            g.pop("db").close()

    @app.before_request
    def csrf():
        if request.method in ("POST", "PUT", "DELETE"):
            token = session.get("csrf")
            if not token or request.headers.get("X-CSRF-Token") != token:
                abort(403, "Session expired. Reload the page.")

    @app.errorhandler(HTTPException)
    def http_error(e):
        return jsonify(error=e.description), e.code

    @app.get("/")
    def index():
        session.setdefault("csrf", secrets.token_hex(16))
        return render_template("index.html", csrf=session["csrf"])

    @app.post("/api/register")
    def register():
        d = body()
        email, pw = text(d, "email").lower(), str(d.get("password", ""))
        if "@" not in email or len(pw) < 8:
            abort(400, "Use a valid email and a password of 8+ characters.")
        if rows("SELECT 1 FROM users WHERE email=?", email):
            abort(409, "That email is already registered.")
        uid = run("INSERT INTO users(name,email,password,age,education,category) VALUES(?,?,?,?,?,?)",
                  text(d, "name", 80), email, generate_password_hash(pw), *profile_fields(d))
        session["uid"] = uid
        return jsonify(ok=True), 201

    @app.post("/api/login")
    def login():
        d = body()
        user = rows("SELECT * FROM users WHERE email=?", str(d.get("email", "")).strip().lower())
        if not user or not check_password_hash(user[0]["password"], str(d.get("password", ""))):
            abort(401, "Wrong email or password.")
        session["uid"] = user[0]["id"]
        return jsonify(ok=True)

    @app.post("/api/logout")
    def logout():
        session.pop("uid", None)
        return jsonify(ok=True)

    @app.get("/api/me")
    @login_required
    def me():
        return jsonify(rows("SELECT name,email,age,education,category FROM users WHERE id=?", session["uid"])[0])

    @app.put("/api/me")
    @login_required
    def update_me():
        run("UPDATE users SET age=?,education=?,category=? WHERE id=?", *profile_fields(body()), session["uid"])
        return jsonify(ok=True)

    @app.get("/api/jobs")
    @login_required
    def jobs():
        user = rows("SELECT * FROM users WHERE id=?", session["uid"])[0]
        saved = {r["job_id"]: r["remind"] for r in rows("SELECT * FROM saved WHERE user_id=?", user["id"])}
        return jsonify([{**j, "subjects": json.loads(j["subjects"]), "status": status(j),
                         **eligibility(user, j), "saved": j["id"] in saved, "remind": saved.get(j["id"])}
                        for j in rows("SELECT * FROM jobs")])

    @app.post("/api/jobs/<int:job_id>/save")
    @login_required
    def save_job(job_id):
        if not rows("SELECT 1 FROM jobs WHERE id=?", job_id):
            abort(404, "Job not found.")
        d, uid = body(), session["uid"]
        if d.get("remove"):
            run("DELETE FROM saved WHERE user_id=? AND job_id=?", uid, job_id)
        else:
            run("INSERT OR REPLACE INTO saved VALUES(?,?,?)", uid, job_id,
                day(d["remind"]) if d.get("remind") else None)
        return jsonify(ok=True)

    @app.get("/api/learning")
    @login_required
    def learning():
        done = [r["topic"] for r in rows("SELECT topic FROM progress WHERE user_id=?", session["uid"])]
        return jsonify(notes=seed_data()["notes"], done=done)

    @app.post("/api/progress")
    @login_required
    def progress():
        d, uid = body(), session["uid"]
        topic = text(d, "topic")
        if d.get("done"):
            if not rows("SELECT 1 FROM progress WHERE user_id=? AND topic=?", uid, topic):
                run("INSERT INTO progress VALUES(?,?)", uid, topic)
                run("INSERT INTO tasks(user_id,title,due) VALUES(?,?,?)", uid, f"Revise {topic}",
                    (date.today() + timedelta(days=3)).isoformat())
        else:
            run("DELETE FROM progress WHERE user_id=? AND topic=?", uid, topic)
        return jsonify(ok=True)

    @app.post("/api/ask")
    @login_required
    def ask():
        d = body()
        return jsonify(answer=answer(text(d, "question", 500), seed_data()["notes"], d.get("lang", "en")))

    @app.get("/api/topics")
    @login_required
    def topics():
        return jsonify(rows("SELECT subject,topic,COUNT(*) n FROM questions GROUP BY subject,topic"))

    @app.post("/api/tests")
    @login_required
    def start_test():
        d = body()
        try:
            count = max(1, min(50, int(d.get("count", 5))))
        except (TypeError, ValueError):
            abort(400, "Question count must be a number.")
        where, args = [], []
        if d.get("job_id"):
            job = rows("SELECT subjects FROM jobs WHERE id=?", d["job_id"]) or abort(404, "Job not found.")
            names = list(json.loads(job[0]["subjects"]))
            where.append(f"subject IN ({','.join('?' * len(names))})")
            args += names
        for key in ("subject", "topic"):
            if d.get(key):
                where.append(f"{key}=?")
                args.append(str(d[key]))
        sql = "SELECT * FROM questions" + (" WHERE " + " AND ".join(where) if where else "")
        qs = rows(sql + " ORDER BY RANDOM() LIMIT ?", *args, count)
        if not qs:
            abort(404, "No questions for that choice yet.")
        tid = run("INSERT INTO tests(user_id,qids,started,seconds) VALUES(?,?,?,?)", session["uid"],
                  json.dumps([q["id"] for q in qs]), time.time(), len(qs) * 60)
        return jsonify(id=tid, seconds=len(qs) * 60, questions=[
            {"id": q["id"], "question": q["question"], "options": json.loads(q["options"])} for q in qs])

    @app.post("/api/tests/<int:tid>/submit")
    @login_required
    def submit(tid):
        found = rows("SELECT * FROM tests WHERE id=? AND user_id=?", tid, session["uid"])
        if not found:
            abort(404, "Test not found.")
        test = found[0]
        if test["score"] is not None:
            abort(409, "This test was already submitted.")
        given = body().get("answers", {})
        if not isinstance(given, dict):
            abort(400, "Invalid answers.")
        late = time.time() - test["started"] > test["seconds"] + 15
        review, weak, score = [], set(), 0
        for qid in json.loads(test["qids"]):
            q = rows("SELECT * FROM questions WHERE id=?", qid)[0]
            chosen = None if late else given.get(str(qid))
            options = json.loads(q["options"])
            ok = chosen == q["answer"]
            score += ok
            if not ok:
                weak.add(q["topic"])
            review.append({"question": q["question"], "correct": ok, "right": options[q["answer"]],
                           "explanation": q["explanation"]})
        run("UPDATE tests SET score=?,total=?,weak=?,taken=? WHERE id=?", score, len(review),
            json.dumps(sorted(weak)), date.today().isoformat(), tid)
        return jsonify(score=score, total=len(review), late=late, weak=sorted(weak), review=review)

    @app.get("/api/results")
    @login_required
    def results():
        return jsonify([{**r, "weak": json.loads(r["weak"])} for r in rows(
            "SELECT score,total,weak,taken FROM tests WHERE user_id=? AND score IS NOT NULL ORDER BY id DESC",
            session["uid"])])

    @app.route("/api/tasks", methods=["GET", "POST"])
    @login_required
    def tasks():
        uid = session["uid"]
        if request.method == "POST":
            d = body()
            run("INSERT INTO tasks(user_id,title,due) VALUES(?,?,?)", uid, text(d, "title", 120), day(d.get("due")))
        return jsonify(rows("SELECT * FROM tasks WHERE user_id=? ORDER BY done,due", uid))

    @app.put("/api/tasks/<int:task_id>")
    @login_required
    def toggle(task_id):
        run("UPDATE tasks SET done=1-done WHERE id=? AND user_id=?", task_id, session["uid"])
        return jsonify(ok=True)

    return app

if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
