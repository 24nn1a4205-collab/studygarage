import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from app import create_app

def test_main_flow(tmp_path):
    c = create_app({"DATABASE": str(tmp_path / "t.db"), "TESTING": True}).test_client()
    token = re.search(r'name="csrf" content="(\w+)"', c.get("/").text)[1]
    h = {"X-CSRF-Token": token}
    post = lambda url, data: c.post("/api/" + url, json=data, headers=h)
    assert c.get("/api/jobs").status_code == 401
    assert c.post("/api/login", json={}).status_code == 403
    assert post("register", {"name": "A", "email": "a@b.in", "password": "password1", "age": 27,
                             "education": "Degree", "category": "OBC"}).status_code == 201
    jobs = {j["title"]: j for j in c.get("/api/jobs").json}
    assert jobs["SSC CGL"]["eligible"] and jobs["Telangana Police SI"]["eligible"]
    assert post("jobs/1/save", {"remind": "2027-01-10"}).status_code == 200
    assert post("jobs/1/save", {"remind": "bad"}).status_code == 400
    assert "స్పామ్" in post("ask", {"question": "machine learning", "lang": "te"}).json["answer"]
    post("progress", {"topic": "Python", "done": True})
    assert c.get("/api/tasks").json[0]["title"] == "Revise Python"
    t = post("tests", {"job_id": 1, "count": 3}).json
    assert len(t["questions"]) == 3 and "answer" not in t["questions"][0]
    r = post(f"tests/{t['id']}/submit", {"answers": {}}).json
    assert r["score"] == 0 and r["weak"]
    assert post(f"tests/{t['id']}/submit", {"answers": {}}).status_code == 409
    assert len(c.get("/api/results").json) == 1
