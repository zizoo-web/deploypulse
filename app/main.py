"""DeployPulse: a small website monitoring API.

Endpoints
  POST /api/sites               add a website to watch
  GET  /api/sites               list watched websites and their latest status
  GET  /api/sites/{id}/checks   recent check history of one website
  GET  /health                  is DeployPulse itself alive?
  GET  /metrics                 numbers for Prometheus
"""
import asyncio
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field, HttpUrl

from app import checker, metrics
from app.logs import get_logger
from app.store import Store

log = get_logger()
store = Store()
CHECK_INTERVAL = float(os.getenv("CHECK_INTERVAL", "30"))   # seconds; 0 turns the checker off (tests)
STARTED = time.time()


def seed_sites() -> None:
    """Sites to watch from the start, e.g. SEED_SITES="demo=http://demo-site,example=https://example.com"."""
    for pair in filter(None, os.getenv("SEED_SITES", "").split(",")):
        name, _, url = pair.partition("=")
        if name and url and not store.find_by_url(url):
            store.add_site(name.strip(), url.strip())
    metrics.sites_watched.set(len(store.sites))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the app starts...
    seed_sites()
    task = asyncio.create_task(checker.run_forever(store, CHECK_INTERVAL)) if CHECK_INTERVAL > 0 else None
    log.info("deploypulse started", extra={"fields": {"sites": len(store.sites)}})
    yield
    # ...and once when it stops (docker stop sends SIGTERM, uvicorn then gets here).
    if task:
        task.cancel()
    log.info("deploypulse stopping")


app = FastAPI(title="DeployPulse", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def measure_and_log(request: Request, call_next):
    """Runs around every request: times it, counts it, and writes one log line."""
    started = time.perf_counter()
    response = await call_next(request)
    seconds = time.perf_counter() - started

    route = request.scope.get("route")
    endpoint = route.path if route else "unknown"     # "/api/sites/{site_id}/checks", not ".../7/checks"
    metrics.api_requests.labels(request.method, endpoint, str(response.status_code)).inc()
    metrics.api_latency.labels(endpoint).observe(seconds)

    if endpoint not in ("/health", "/metrics"):       # these are called every few seconds: too noisy
        fields = {"fields": {"method": request.method, "endpoint": endpoint,
                             "status_code": response.status_code, "ms": round(seconds * 1000, 1)}}
        if response.status_code >= 500:
            log.error("api request", extra=fields)
        elif response.status_code >= 400:
            log.warning("api request", extra=fields)
        else:
            log.info("api request", extra=fields)
    return response


class SiteIn(BaseModel):
    name: str = Field(min_length=1, max_length=40, examples=["university"])
    url: HttpUrl = Field(examples=["https://www.nisantasi.edu.tr"])


def site_view(site: dict) -> dict:
    last = store.last_check(site["id"])
    return {**site, "status": last["result"] if last else "pending", "last_check": last}


@app.post("/api/sites", status_code=201)
def add_site(body: SiteIn):
    url = str(body.url)
    if store.find_by_url(url):
        raise HTTPException(status_code=409, detail="this URL is already watched")
    site = store.add_site(body.name, url)
    metrics.sites_watched.set(len(store.sites))
    return site_view(site)


@app.get("/api/sites")
def list_sites():
    return {"count": len(store.sites), "sites": [site_view(s) for s in store.list_sites()]}


@app.get("/api/sites/{site_id}/checks")
def site_checks(site_id: int, limit: int = Query(20, ge=1, le=50)):
    site = store.get_site(site_id)
    if not site:
        raise HTTPException(status_code=404, detail="no site with this id")
    history = store.history(site_id, limit)
    down = sum(1 for c in history if c["result"] == "down")
    uptime = round(100 * (len(history) - down) / len(history), 1) if history else None
    return {"site": site, "uptime_percent": uptime, "checks": history}


@app.get("/health")
def health():
    return {"status": "healthy", "uptime_s": round(time.time() - STARTED), "sites": len(store.sites)}


@app.get("/metrics")
def prometheus_metrics():
    return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)
