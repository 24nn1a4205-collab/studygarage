const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const csrf = $("meta[name=csrf]").content;
async function api(url, data, method) {
  const r = await fetch("/api/" + url, {method: method || (data ? "POST" : "GET"),
    headers: {"Content-Type": "application/json", "X-CSRF-Token": csrf}, body: data && JSON.stringify(data)});
  const j = await r.json().catch(() => ({error: "Server error. Try again."}));
  if (!r.ok) { $("#msg").innerHTML = `<div class="alert alert-danger">${esc(j.error)}</div>`; throw Error(j.error); }
  $("#msg").innerHTML = ""; return j;
}
const card = (h, b) => `<div class="card mb-3"><div class="card-body"><h2 class="h5">${h}</h2>${b}</div></div>`;
const bar = (n, total) => `<div class="progress mb-2"><div class="progress-bar bg-success" style="width:${total ? 100 * n / total : 0}%">${n}/${total}</div></div>`;
const input = (name, type = "text", label = name) => `<label class="form-label d-block">${label}<input class="form-control" name="${name}" type="${type}" required></label>`;
const select = (name, items) => `<label class="form-label d-block">${name}<select class="form-select" name="${name}">${items.map(i => `<option>${i}</option>`).join("")}</select></label>`;
const profile = () => input("age", "number") + select("education", ["10th","Intermediate","Diploma","Degree","B.Tech","Postgraduate"]) + select("category", ["General","EWS","OBC","SC","ST"]);
const values = f => Object.fromEntries(new FormData(f));
const onSubmit = (id, fn) => $(id).onsubmit = e => { e.preventDefault(); fn(values(e.target)); };
let timer;

function auth() {
  $("#side").hidden = true;
  $("#view").innerHTML = card("Log in", `<form id="in">${input("email","email")}${input("password","password")}<button class="btn btn-success">Log in</button></form>`) +
    card("Create account", `<form id="up">${input("name")}${input("email","email")}${input("password","password","password (8+ characters)")}${profile()}<button class="btn btn-success">Register</button></form>`);
  onSubmit("#in", d => api("login", d).then(start));
  onSubmit("#up", d => api("register", d).then(start));
}

const pages = {
  async Dashboard() {
    const [me, jobs, res, learn, tasks] = await Promise.all(["me","jobs","results","learning","tasks"].map(u => api(u)));
    const today = new Date().toLocaleDateString("en-CA");
    const due = [...tasks.filter(t => !t.done && t.due <= today).map(t => t.title),
      ...jobs.filter(j => j.remind && j.remind <= today).map(j => "Check " + j.title)];
    return card(`Welcome, ${esc(me.name)}`, `<p>Potentially eligible for ${jobs.filter(j => j.eligible).length} of ${jobs.length} listed exams.</p>Topics completed${bar(learn.done.filter(t => learn.notes.some(n => n[0] === t)).length, learn.notes.length)}`) +
      card("Reminders", due.map(esc).join("<br>") || "Nothing due today.") +
      card("Test history", res.map(r => `<div>${esc(r.taken)}, accuracy ${Math.round(100*r.score/r.total)}%, correct ${r.score}, incorrect or skipped ${r.total-r.score}${bar(r.score, r.total)}</div>`).join("") || "Take a mock test to see your scores.") +
      card("Revise these", [...new Set(res.slice(0,5).flatMap(r => r.weak))].map(esc).join(", ") || "No weak topics yet.");
  },
  async Learning() {
    const [d, t] = await Promise.all([api("learning"), api("topics")]);
    return d.notes.map(([name, en, te]) => card(esc(name), `<p>${esc(en)}</p><p lang="te">${esc(te)}</p>${check(name, d.done)} <button class="btn btn-sm btn-outline-success" data-test='${esc(JSON.stringify({subject: name === "Artificial Intelligence" ? "AI" : name}))}' ${t.some(x => x.subject === name || name === "Artificial Intelligence") ? "" : "disabled"}>Practise</button>`)).join("");
  },
  async Assistant() {
    return card("Ask a question", `<form id="ask">${input("question")}${select("lang", ["en","te"])}<button class="btn btn-success">Ask</button></form><p id="out" class="mt-3"></p>`);
  },
  async Jobs(savedOnly) {
    const [jobs, d] = await Promise.all([api("jobs"), api("learning")]);
    return `<div class="alert alert-warning">Age and education rules are unverified samples. This is not official eligibility. Read the current notification.</div><input id="search" class="form-control mb-3" placeholder="Search jobs" aria-label="Search jobs">` +
      (jobs.filter(j => !savedOnly || j.saved).map(j => `<div class="job">${card(esc(j.title), `<p>${esc(j.type)}. Status: ${j.status}. Last verified: ${esc(j.verified_on || "never")}.<br>Apply opens: ${j.open_date || "see notification"}, closes: ${j.close_date || "see notification"}, exam: ${j.exam_date || "see notification"}.<br>Sample rule: age ${j.min_age} to ${j.max_age}, ${j.education}.</p><p><b>${j.eligible ? "Potentially eligible" : "Likely not eligible"}</b> ${j.reasons.map(esc).join(" ")}</p><a href="${esc(j.url)}" target="_blank" rel="noopener">Official website (notification PDF and apply)</a>${j.pdf ? ` <a href="${esc(j.pdf)}">PDF</a>` : ""}
<details class="my-2"><summary>Syllabus (sample)</summary>${Object.entries(j.subjects).map(([s, ts]) => `<b>${s}</b><br>${ts.map(x => check(x, d.done)).join(" ")}<br>`).join("")}</details>
<button class="btn btn-sm btn-success" data-test='{"job_id":${j.id}}'>Take mock test</button> <label>Remind me <input type="date" data-remind="${j.id}" value="${j.remind || ""}"></label> <button class="btn btn-sm btn-outline-success" data-save="${j.id}" data-on="${j.saved}">${j.saved ? "Remove bookmark" : "Bookmark"}</button>`)}</div>`).join("") || "No saved jobs yet. Bookmark one from Jobs.");
  },
  Saved() { return pages.Jobs(true); },
  async "Mock test"() {
    const t = await api("topics");
    return card("New mock test", `<form id="mock">${select("exam", ["All subjects"])}${select("subject", ["Any", ...new Set(t.map(x => x.subject))])}${select("topic", ["Any", ...new Set(t.map(x => x.topic))])}${input("count","number","number of questions")}<button class="btn btn-success">Start test</button></form>`);
  },
  async Planner() {
    const t = await api("tasks");
    return card("Add a study target", `<form id="plan">${input("title")}${input("due","date")}<button class="btn btn-success">Add target</button></form>`) +
      card("Timetable", t.map(x => `<label class="d-block"><input type="checkbox" data-task="${x.id}" ${x.done ? "checked" : ""}> ${esc(x.due)}: ${esc(x.title)}</label>`).join("") || "Add your first target.");
  },
  async Profile() { return card("Your details", `<form id="prof">${profile()}<button class="btn btn-success">Save details</button></form>`); }
};
const check = (name, done) => `<label class="me-2"><input type="checkbox" data-topic="${esc(name)}" ${done.includes(name) ? "checked" : ""}> ${esc(name)} done</label>`;

async function show(page) {
  clearInterval(timer);
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.textContent === page));
  $("#view").innerHTML = await pages[page]();
  if (page === "Assistant") onSubmit("#ask", d => api("ask", d).then(r => $("#out").textContent = r.answer));
  if (page === "Planner") onSubmit("#plan", d => api("tasks", d).then(() => show(page)));
  if (page === "Profile") {
    const me = await api("me");
    ["age","education","category"].forEach(k => $(`#prof [name=${k}]`).value = me[k]);
    onSubmit("#prof", d => api("me", d, "PUT").then(() => show("Jobs")));
  }
  if (page === "Mock test") {
    const jobs = await api("jobs");
    $("[name=exam]").innerHTML = '<option value="">All subjects</option>' + jobs.map(j => `<option value="${j.id}">${esc(j.title)}</option>`).join("");
    $("[name=count]").value = 5;
    onSubmit("#mock", d => quiz({job_id: d.exam, count: d.count, subject: d.subject === "Any" ? "" : d.subject, topic: d.topic === "Any" ? "" : d.topic}));
  }
}

async function quiz(options) {
  const t = await api("tests", {count: 5, ...options});
  clearInterval(timer);
  $("#view").innerHTML = `<p id="clock" class="h4"></p><form id="quiz">${t.questions.map((q, i) => card(`${i+1}. ${esc(q.question)}`, q.options.map((o, n) => `<label class="d-block"><input type="radio" name="${q.id}" value="${n}"> ${esc(o)}</label>`).join(""))).join("")}<button class="btn btn-success">Finish test</button></form>`;
  const end = Date.now() + t.seconds * 1000;
  let sent = false;
  const finish = async () => {
    if (sent) return;
    sent = true; clearInterval(timer);
    const answers = {};
    new FormData($("#quiz")).forEach((v, k) => answers[k] = Number(v));
    const r = await api(`tests/${t.id}/submit`, {answers});
    $("#view").innerHTML = card(`Score: ${r.score}/${r.total}`, bar(r.score, r.total) + `Revise: ${r.weak.map(esc).join(", ") || "nothing"}`) +
      r.review.map(q => card(esc(q.question), `<b>${q.correct ? "Correct" : "Incorrect"}</b>. Answer: ${esc(q.right)}. ${esc(q.explanation)}`)).join("");
  };
  $("#quiz").onsubmit = e => { e.preventDefault(); finish(); };
  const tick = () => {
    const left = Math.max(0, Math.round((end - Date.now()) / 1000));
    $("#clock").textContent = `Time left ${Math.floor(left/60)}:${String(left%60).padStart(2,"0")}`;
    if (!left) finish();
  };
  tick(); timer = setInterval(tick, 500);
}

document.addEventListener("click", async e => {
  const b = e.target.closest("button");
  if (b?.dataset.test) quiz(JSON.parse(b.dataset.test));
  if (b?.dataset.save) {
    const id = b.dataset.save;
    await api(`jobs/${id}/save`, b.dataset.on === "true" ? {remove: true} : {remind: $(`[data-remind="${id}"]`).value});
    show($("nav a.on").textContent);
  }
});
document.addEventListener("change", e => {
  const d = e.target.dataset;
  if (d.topic) api("progress", {topic: d.topic, done: e.target.checked});
  if (d.task) api("tasks/" + d.task, {}, "PUT");
  if (d.remind && e.target.value) api(`jobs/${d.remind}/save`, {remind: e.target.value}).then(() => show($("nav a.on").textContent));
});
document.addEventListener("input", e => {
  if (e.target.id === "search") document.querySelectorAll(".job").forEach(j => j.hidden = !j.textContent.toLowerCase().includes(e.target.value.toLowerCase()));
});
$("nav").innerHTML = Object.keys(pages).map(p => `<a href="#">${p}</a>`).join("");
$("nav").onclick = e => { if (e.target.tagName === "A") { e.preventDefault(); show(e.target.textContent); } };
$("#theme").onclick = () => { const h = document.documentElement; h.dataset.bsTheme = h.dataset.bsTheme === "dark" ? "light" : "dark"; };
$("#logout").onclick = () => api("logout", {}).then(auth);
function start() { $("#side").hidden = false; show("Dashboard"); }
fetch("/api/me").then(r => r.ok ? start() : auth());
