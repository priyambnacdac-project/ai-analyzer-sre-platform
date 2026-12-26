"""SLI / SLO / SLA / error-budget maths + Prometheus queries (no AI in here: numbers must be exact)."""
import math
import os
import re
import socket

import requests

PROM_URL = os.getenv("PROMETHEUS_URL", "http://prometheus.monitoring.svc.cluster.local:9090")
TARGET_JOB = os.getenv("TARGET_JOB", "hello-app")
TARGET_NS = os.getenv("TARGET_NAMESPACE", "sre-demo")
TARGET_DNS = os.getenv("TARGET_DNS", f"hello-app-headless.{TARGET_NS}.svc.cluster.local")

WINDOWS = ["15m", "1h", "6h", "24h", "7d"]
# must match the histogram buckets defined in hello-app (prometheus_client prints 1.0 and 2.0)
LATENCY_THRESHOLDS = ["0.05", "0.1", "0.3", "0.5", "1.0", "2.0"]
_WINDOW_RE = re.compile(r"^(\d{1,3})([mhd])$")


class PromError(Exception):
    pass


def window_seconds(window: str) -> int:
    m = _WINDOW_RE.match(window)
    if not m:
        raise ValueError(f"bad window: {window}")
    return int(m.group(1)) * {"m": 60, "h": 3600, "d": 86400}[m.group(2)]


def evaluate(total, bad, fast, count, avail_slo, latency_slo, sla_target):
    """Pure function: raw counts in, SLI/SLO/SLA/error-budget numbers out."""
    out = {
        "requests": total, "errors": bad,
        "availability_sli": None, "latency_sli": None,
        "availability_slo": avail_slo, "latency_slo": latency_slo, "sla_target": sla_target,
        "availability_slo_met": None, "latency_slo_met": None, "sla_met": None,
        "error_budget": {"allowed_errors": None, "consumed_pct": None, "remaining_pct": None, "burn_rate": None},
    }
    if total:
        sli = 1 - bad / total
        allowed = total * (1 - avail_slo)
        out["availability_sli"] = sli
        out["availability_slo_met"] = sli >= avail_slo
        out["sla_met"] = sli >= sla_target
        consumed = bad / allowed * 100 if allowed > 0 else None
        out["error_budget"] = {
            "allowed_errors": allowed,
            "consumed_pct": consumed,
            "remaining_pct": None if consumed is None else 100 - consumed,
            # 1.0 = spending budget exactly as fast as allowed; >1 = will exhaust budget early
            "burn_rate": (bad / total) / (1 - avail_slo),
        }
    if count:
        out["latency_sli"] = fast / count
        out["latency_slo_met"] = out["latency_sli"] >= latency_slo
    return out


def _query(q: str):
    try:
        r = requests.get(f"{PROM_URL}/api/v1/query", params={"query": q}, timeout=15)
        r.raise_for_status()
        body = r.json()
    except requests.RequestException as exc:
        raise PromError(f"cannot reach Prometheus: {exc}") from exc
    if body.get("status") != "success":
        raise PromError(f"Prometheus error: {body.get('error')}")
    return body["data"]["result"]


def _by_pod(q: str) -> dict:
    out = {}
    for s in _query(q):
        v = float(s["value"][1])
        if not math.isnan(v):
            out[s["metric"].get("pod", "unknown")] = v
    return out


def discover_dns_endpoints():
    """What the round-robin DNS name resolves to right now (the hello pod IPs)."""
    try:
        infos = socket.getaddrinfo(TARGET_DNS, None, socket.AF_INET)
        return sorted({i[4][0] for i in infos})
    except socket.gaierror:
        return []


def collect(window: str, avail_slo: float, latency_slo: float, latency_le: str, sla_target: float) -> dict:
    if window not in WINDOWS or latency_le not in LATENCY_THRESHOLDS:
        raise ValueError("unsupported window or latency threshold")
    sel = f'job="{TARGET_JOB}",namespace="{TARGET_NS}"'
    w = window
    total = _by_pod(f"sum by (pod) (increase(http_requests_total{{{sel}}}[{w}]))")
    bad = _by_pod(f'sum by (pod) (increase(http_requests_total{{{sel},code=~"5.."}}[{w}]))')
    fast = _by_pod(f'sum by (pod) (increase(http_request_duration_seconds_bucket{{{sel},le="{latency_le}"}}[{w}]))')
    count = _by_pod(f"sum by (pod) (increase(http_request_duration_seconds_count{{{sel}}}[{w}]))")
    p95 = _by_pod(
        f"histogram_quantile(0.95, sum by (pod, le) (increase(http_request_duration_seconds_bucket{{{sel}}}[{w}])))"
    )
    up = _by_pod(f"up{{{sel}}}")
    restarts = _by_pod(
        f'sum by (pod) (kube_pod_container_status_restarts_total{{namespace="{TARGET_NS}",pod=~"{TARGET_JOB}-.*"}})'
    )
    mem = _by_pod(
        f'sum by (pod) (container_memory_working_set_bytes{{namespace="{TARGET_NS}",pod=~"{TARGET_JOB}-.*",container="{TARGET_JOB}"}})'
    )

    pods = sorted(set(total) | set(count) | set(up) | set(restarts))
    seconds = window_seconds(w)

    def pack(t, b, f, c):
        return evaluate(t, b, f, c, avail_slo, latency_slo, sla_target)

    result = {
        "window": w, "latency_threshold_s": float(latency_le), "dns_name": TARGET_DNS,
        "dns_endpoints": discover_dns_endpoints(),
        "overall": pack(sum(total.values()), sum(bad.values()), sum(fast.values()), sum(count.values())),
        "pods": {},
    }
    result["overall"]["request_rate_per_s"] = sum(total.values()) / seconds
    for pod in pods:
        d = pack(total.get(pod, 0.0), bad.get(pod, 0.0), fast.get(pod, 0.0), count.get(pod, 0.0))
        d.update({
            "request_rate_per_s": total.get(pod, 0.0) / seconds,
            "p95_latency_s": p95.get(pod),
            "up": up.get(pod),
            "restarts": restarts.get(pod),
            "memory_mib": None if pod not in mem else mem[pod] / 1024 / 1024,
        })
        result["pods"][pod] = d
    return result


def _pct(v):
    return "n/a" if v is None else f"{v * 100:.2f}%"


def facts_text(r: dict) -> str:
    o = r["overall"]
    eb = o["error_budget"]
    consumed = "n/a" if eb["consumed_pct"] is None else f"{eb['consumed_pct']:.0f}%"
    return (
        f"Service hello-app over the last {r['window']}: {int(o['requests'])} requests, {int(o['errors'])} errors. "
        f"Availability {_pct(o['availability_sli'])} (SLO {_pct(o['availability_slo'])}). "
        f"Latency SLI {_pct(o['latency_sli'])} under {r['latency_threshold_s']} s (SLO {_pct(o['latency_slo'])}). "
        f"Error budget consumed {consumed}, burn rate "
        f"{'n/a' if eb['burn_rate'] is None else round(eb['burn_rate'], 2)}. "
        f"SLA {'met' if o['sla_met'] else 'NOT met' if o['sla_met'] is False else 'unknown'}."
    )


def rule_based_summary(r: dict) -> str:
    """Deterministic fallback text (always correct) shown next to the LLM text."""
    o = r["overall"]
    if not o["requests"]:
        return "No traffic was recorded in this window, so SLIs cannot be calculated yet."
    eb = o["error_budget"]
    verdict = "healthy" if o["availability_slo_met"] and o["latency_slo_met"] is not False else "at risk"
    return f"Service is {verdict}. {facts_text(r)}"
