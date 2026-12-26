"""Application AI Analyzer Portal: login-protected web UI. Computes SLI/SLO/SLA/error budget of the hello-app pods
from Prometheus, adds a short LLM narrative, and stores every report in SQLite on the PVC (/data)."""
import hmac
import json
import os
import secrets
import sqlite3
import time
from datetime import datetime, timezone

from flask import Flask, abort, flash, redirect, render_template_string, request, session, url_for
from prometheus_client import Counter, Histogram, start_http_server

import sla

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",  # set true once you add HTTPS
    PERMANENT_SESSION_LIFETIME=3600,
)
ADMIN_USER = os.environ["ADMIN_USER"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
DB_PATH = os.getenv("DB_PATH", "/data/sla.db")

REPORTS = Counter("sla_reports_generated", "Reports generated")
FAILURES = Counter("sla_report_failures", "Reports that failed", ["reason"])
LLM_SECONDS = Histogram("sla_llm_seconds", "Time spent in the LLM", buckets=(0.5, 1, 2, 5, 10, 30, 60))
if os.getenv("DISABLE_METRICS_SERVER") != "1":
    start_http_server(9100)  # separate port so /metrics is NOT exposed through the public load balancer


# ------------------------- storage (PVC) -------------------------
def db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, created_by TEXT NOT NULL,
            window TEXT NOT NULL, result TEXT NOT NULL, rule_summary TEXT NOT NULL, llm_summary TEXT)""")


init_db()

# ------------------------- auth helpers -------------------------
_failed = {}  # ip -> [timestamps]  (in-memory; fine for 1 replica)


def _too_many_failures(ip):
    now = time.time()
    _failed[ip] = [t for t in _failed.get(ip, []) if now - t < 300]
    return len(_failed[ip]) >= 5


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(24)
    return session["csrf"]


def check_csrf():
    if not hmac.compare_digest(request.form.get("csrf", ""), session.get("csrf", "x")):
        abort(400, "bad CSRF token")


def login_required(fn):
    from functools import wraps

    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("user"):
            return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapper


def pct(v):
    return "n/a" if v is None else f"{v * 100:.3f}%"


def num(v, d=2):
    return "n/a" if v is None else f"{v:.{d}f}"


# ------------------------- UI -------------------------
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Application AI Analyzer Portal</title>
<style>body{font-family:system-ui,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#222}
table{border-collapse:collapse;width:100%;margin:.5rem 0}td,th{border:1px solid #ccc;padding:.35rem .6rem;text-align:left}
.card{border:1px solid #ccc;border-radius:8px;padding:1rem;margin:1rem 0}.ok{color:#0a7d2c;font-weight:600}.bad{color:#c0392b;font-weight:600}
input,select,button{padding:.4rem;margin:.2rem}.flash{background:#fdecea;padding:.6rem;border-radius:6px}small{color:#666}</style></head><body>
<h1>Application AI Analyzer Portal</h1>
{% if session.user %}<p>Signed in as <b>{{ session.user }}</b> &middot; <a href="{{ url_for('index') }}">Home</a> &middot;
<form style="display:inline" method="post" action="{{ url_for('logout') }}"><input type="hidden" name="csrf" value="{{ csrf }}"><button>Log out</button></form></p>{% endif %}
{% for m in get_flashed_messages() %}<p class="flash">{{ m }}</p>{% endfor %}

{% if view == 'login' %}
<div class="card"><form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<p><label>User ID <input name="username" autofocus required></label></p>
<p><label>Password <input name="password" type="password" required></label></p><button>Sign in</button></form></div>

{% elif view == 'index' %}
<div class="card"><h3>New report for <code>hello-app</code> (both pods)</h3>
<form method="post" action="{{ url_for('create_report') }}"><input type="hidden" name="csrf" value="{{ csrf }}">
<label>Window <select name="window">{% for w in windows %}<option {{ 'selected' if w=='1h' }}>{{ w }}</option>{% endfor %}</select></label>
<label>Availability SLO % <input name="avail" value="99.5" size="5"></label>
<label>Latency SLO % <input name="lat" value="95" size="5"></label>
<label>"Fast" means under (s) <select name="le">{% for t in thresholds %}<option {{ 'selected' if t=='0.3' }}>{{ t }}</option>{% endfor %}</select></label>
<label>SLA % <input name="sla" value="99.0" size="5"></label>
<button>Generate report</button></form>
<small>SLI = what really happened. SLO = internal goal. SLA = promise to customers (looser than the SLO). Error budget = how much failure the SLO still allows.</small></div>
<h3>History (stored on the PVC)</h3><table><tr><th>#</th><th>When (UTC)</th><th>By</th><th>Window</th></tr>
{% for r in rows %}<tr><td><a href="{{ url_for('show_report', rid=r['id']) }}">{{ r['id'] }}</a></td><td>{{ r['created_at'] }}</td><td>{{ r['created_by'] }}</td><td>{{ r['window'] }}</td></tr>
{% else %}<tr><td colspan="4">No reports yet.</td></tr>{% endfor %}</table>

{% elif view == 'report' %}
{% set o = res.overall %}{% set eb = o.error_budget %}
<h3>Report #{{ rid }} &mdash; window {{ res.window }} <small>({{ created }} UTC)</small></h3>
<div class="card"><table>
<tr><th></th><th>Actual (SLI)</th><th>Target</th><th>Status</th></tr>
<tr><td>Availability (non-5xx)</td><td>{{ pct(o.availability_sli) }}</td><td>SLO {{ pct(o.availability_slo) }}</td><td class="{{ 'ok' if o.availability_slo_met else 'bad' }}">{{ 'met' if o.availability_slo_met else ('BREACHED' if o.availability_slo_met is false else 'no data') }}</td></tr>
<tr><td>Latency (&lt; {{ res.latency_threshold_s }} s)</td><td>{{ pct(o.latency_sli) }}</td><td>SLO {{ pct(o.latency_slo) }}</td><td class="{{ 'ok' if o.latency_slo_met else 'bad' }}">{{ 'met' if o.latency_slo_met else ('BREACHED' if o.latency_slo_met is false else 'no data') }}</td></tr>
<tr><td>SLA (customer promise)</td><td>{{ pct(o.availability_sli) }}</td><td>{{ pct(o.sla_target) }}</td><td class="{{ 'ok' if o.sla_met else 'bad' }}">{{ 'met' if o.sla_met else ('BREACHED' if o.sla_met is false else 'no data') }}</td></tr></table>
<p><b>Error budget:</b> allowed errors {{ num(eb.allowed_errors) }} &middot; consumed {{ num(eb.consumed_pct,1) }}% &middot; remaining {{ num(eb.remaining_pct,1) }}% &middot; burn rate {{ num(eb.burn_rate) }}x
<br><small>Burn rate 1x = using the budget exactly as fast as allowed. Counts come from Prometheus increase() so they can be fractional.</small></p>
<p>Requests {{ num(o.requests,0) }} &middot; errors {{ num(o.errors,0) }} &middot; rate {{ num(o.request_rate_per_s,3) }}/s</p></div>
<div class="card"><h4>Per pod</h4><table><tr><th>Pod</th><th>Requests</th><th>Availability</th><th>Latency SLI</th><th>p95 (s)</th><th>Budget used</th><th>Restarts</th><th>Mem MiB</th><th>Up</th></tr>
{% for pod, d in res.pods.items() %}<tr><td>{{ pod }}</td><td>{{ num(d.requests,0) }}</td><td>{{ pct(d.availability_sli) }}</td><td>{{ pct(d.latency_sli) }}</td><td>{{ num(d.p95_latency_s,3) }}</td><td>{{ num(d.error_budget.consumed_pct,1) }}%</td><td>{{ num(d.restarts,0) }}</td><td>{{ num(d.memory_mib,0) }}</td><td>{{ 'yes' if d.up==1 else 'NO' if d.up==0 else 'n/a' }}</td></tr>{% endfor %}</table>
<p><small>Round-robin DNS <code>{{ res.dns_name }}</code> currently resolves to: {{ res.dns_endpoints|join(', ') or 'nothing (not resolvable from here)' }}</small></p></div>
<div class="card"><h4>Summary</h4><p><b>Calculated:</b> {{ rule }}</p>
{% if llm %}<p><b>AI narrative</b> <small>(flan-t5-small, a very small model - double-check against the numbers above)</small>: {{ llm }}</p>{% endif %}</div>
{% endif %}</body></html>"""


def render(view, **ctx):
    return render_template_string(PAGE, view=view, csrf=csrf_token(), pct=pct, num=num,
                                  windows=sla.WINDOWS, thresholds=sla.LATENCY_THRESHOLDS, **ctx)


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        check_csrf()
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
        if _too_many_failures(ip):
            return render("login"), 429
        user_ok = hmac.compare_digest(request.form.get("username", ""), ADMIN_USER)
        pass_ok = hmac.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD)
        if user_ok and pass_ok:
            session.clear()
            session["user"] = ADMIN_USER
            session.permanent = True
            return redirect(url_for("index"))
        _failed.setdefault(ip, []).append(time.time())
        flash("Invalid user id or password")
    return render("login")


@app.route("/logout", methods=["POST"])
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    with db() as c:
        rows = c.execute("SELECT id, created_at, created_by, window FROM reports ORDER BY id DESC LIMIT 25").fetchall()
    return render("index", rows=rows)


def _float(name, lo, hi):
    v = float(request.form[name])
    if not lo < v < hi:
        raise ValueError(name)
    return v / 100


@app.route("/reports", methods=["POST"])
@login_required
def create_report():
    check_csrf()
    try:
        window = request.form["window"]
        le = request.form["le"]
        avail, lat, sla_t = _float("avail", 0, 100), _float("lat", 0, 100), _float("sla", 0, 100)
        result = sla.collect(window, avail, lat, le, sla_t)
    except (ValueError, KeyError):
        FAILURES.labels("bad_input").inc()
        flash("Invalid input (percentages must be between 0 and 100)")
        return redirect(url_for("index"))
    except sla.PromError as exc:
        FAILURES.labels("prometheus").inc()
        flash(str(exc))
        return redirect(url_for("index"))

    rule = sla.rule_based_summary(result)
    llm_text = None
    if result["overall"]["requests"]:
        try:
            with LLM_SECONDS.time():
                import llm
                llm_text = llm.narrate(sla.facts_text(result))
        except Exception as exc:  # LLM is optional: never block the report
            app.logger.warning("LLM failed: %s", exc)
            FAILURES.labels("llm").inc()
    with db() as c:
        cur = c.execute(
            "INSERT INTO reports(created_at, created_by, window, result, rule_summary, llm_summary) VALUES(?,?,?,?,?,?)",
            (datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), session["user"], window,
             json.dumps(result), rule, llm_text))
        rid = cur.lastrowid
    REPORTS.inc()
    return redirect(url_for("show_report", rid=rid))


@app.route("/reports/<int:rid>")
@login_required
def show_report(rid):
    with db() as c:
        row = c.execute("SELECT * FROM reports WHERE id=?", (rid,)).fetchone()
    if not row:
        abort(404)
    return render("report", rid=rid, res=json.loads(row["result"]), rule=row["rule_summary"],
                  llm=row["llm_summary"], created=row["created_at"])
