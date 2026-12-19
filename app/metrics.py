"""Prometheus metrics. Prometheus reads them from GET /metrics.

Two groups:
- about the API itself (requests, how long they take)
- about the websites DeployPulse watches (up or down, response time)
"""
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, ProcessCollector, PlatformCollector

registry = CollectorRegistry()
ProcessCollector(registry=registry)     # CPU and memory of this Python process
PlatformCollector(registry=registry)    # Python version info

# ---- The API ---------------------------------------------------------------
api_requests = Counter(
    "deploypulse_api_requests_total",
    "API requests handled",
    ["method", "endpoint", "status_code"],
    registry=registry,
)
api_latency = Histogram(
    "deploypulse_api_request_seconds",
    "Time to answer an API request",
    ["endpoint"],
    buckets=(0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1),
    registry=registry,
)

# ---- The watched websites --------------------------------------------------
site_up = Gauge(
    "deploypulse_site_up",
    "1 if the last check of the site succeeded, 0 if it failed",
    ["site"],
    registry=registry,
)
site_response = Gauge(
    "deploypulse_site_response_seconds",
    "Response time of the last check of the site",
    ["site"],
    registry=registry,
)
checks = Counter(
    "deploypulse_checks_total",
    "Site checks done, by result (up, slow, down)",
    ["site", "result"],
    registry=registry,
)
check_duration = Histogram(
    "deploypulse_check_duration_seconds",
    "How long site checks take",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 3, 5),
    registry=registry,
)
sites_watched = Gauge(
    "deploypulse_sites_watched",
    "Number of websites being watched",
    registry=registry,
)
