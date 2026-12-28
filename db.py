import json, sqlite3
from pathlib import Path
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT,
 age INTEGER, education TEXT, category TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, title TEXT, type TEXT, min_age INTEGER, max_age INTEGER,
 education TEXT, url TEXT, pdf TEXT, open_date TEXT, close_date TEXT, exam_date TEXT, verified_on TEXT, subjects TEXT);
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY, subject TEXT, topic TEXT, question TEXT, options TEXT,
 answer INTEGER, explanation TEXT);
CREATE TABLE IF NOT EXISTS progress(user_id INTEGER, topic TEXT, UNIQUE(user_id, topic));
CREATE TABLE IF NOT EXISTS tests(id INTEGER PRIMARY KEY, user_id INTEGER, qids TEXT, started REAL, seconds INTEGER,
 score INTEGER, total INTEGER, weak TEXT, taken TEXT);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, due TEXT, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS saved(user_id INTEGER, job_id INTEGER, remind TEXT, UNIQUE(user_id, job_id));
"""

def seed_data():
    return json.loads((Path(__file__).parent / "data/seed.json").read_text(encoding="utf-8"))

def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db

def rows(sql, *args):
    return [dict(r) for r in db().execute(sql, args)]

def run(sql, *args):
    cur = db().execute(sql, args)
    db().commit()
    return cur.lastrowid

def init_db():
    db().executescript(SCHEMA)
    data = seed_data()
    if not rows("SELECT 1 FROM jobs LIMIT 1"):
        for j in data["jobs"]:
            run("INSERT INTO jobs(title,type,min_age,max_age,education,url,subjects) VALUES(?,?,?,?,?,?,?)",
                j[0], j[1], j[2], j[3], j[4], j[5], json.dumps(j[6]))
        for q in data["questions"]:
            run("INSERT INTO questions(subject,topic,question,options,answer,explanation) VALUES(?,?,?,?,?,?)",
                q[0], q[1], q[2], json.dumps(q[3]), q[4], q[5])