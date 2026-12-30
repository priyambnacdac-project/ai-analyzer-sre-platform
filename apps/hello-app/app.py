"""Simple 'hello' service instrumented for SLIs (request count by status code + latency histogram)."""
import os
import random
import socket
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

app = Flask(__name__)

POD_NAME = os.getenv("POD_NAME", socket.gethostname())
ERROR_RATE = float(os.getenv("ERROR_RATE", "0"))            # 0.0 - 1.0: fraction of "/" calls that fail
EXTRA_LATENCY_MS = int(os.getenv("EXTRA_LATENCY_MS", "0"))  # artificial delay for "/"

# Exposed as http_requests_total{method,path,code}
REQUESTS = Counter("http_requests", "HTTP requests", ["method", "path", "code"])
# Bucket 0.3 is used by the SLA/AI app for the "fast enough" latency SLI. Keep these values in sync!
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency in seconds", ["path"],
    buckets=(0.05, 0.1, 0.3, 0.5, 1.0, 2.0),
)
UNTRACKED = {"/metrics", "/healthz"}  # probes/scrapes must not count as user traffic


@app.before_request
def _start_timer():
    g.start = time.perf_counter()


@app.after_request
def _record(resp):
    if request.path not in UNTRACKED:
        path = request.url_rule.rule if request.url_rule else "unmatched"
        REQUESTS.labels(request.method, path, str(resp.status_code)).inc()
        LATENCY.labels(path).observe(time.perf_counter() - g.start)
    return resp


@app.route("/")
def hello():
    if EXTRA_LATENCY_MS:
        time.sleep(EXTRA_LATENCY_MS / 1000)
    if ERROR_RATE and random.random() < ERROR_RATE:
        return jsonify(error="injected failure", pod=POD_NAME), 500
    return jsonify(message="Hello from the CDAC Noida August-February Batch 2026-2027 PG-ITISS", pod=POD_NAME)


@app.route("/fail")
def fail():
    """Always returns HTTP 500 - handy to burn error budget on purpose."""
    return jsonify(error="intentional failure", pod=POD_NAME), 500


@app.route("/slow")
def slow():
    """Sleeps ?ms=... (max 3000) - handy to test the latency SLI."""
    ms = max(0, min(int(request.args.get("ms", "500")), 3000))
    time.sleep(ms / 1000)
    return jsonify(message="slow hello", slept_ms=ms, pod=POD_NAME)


@app.route("/healthz")
def healthz():
    return "ok"


@app.route("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
