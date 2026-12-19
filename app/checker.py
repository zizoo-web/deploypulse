"""The site checker: visits a website and records the result.

A check has three possible results:
- up:   the site answered with a status below 400, quickly
- slow: the site answered fine, but slower than SLOW_SECONDS
- down: no answer, a timeout, or an error status (400 or more)
"""
import asyncio
import os
import time
from datetime import datetime, timezone

import httpx

from app import metrics
from app.logs import get_logger
from app.store import Store

log = get_logger()

TIMEOUT_SECONDS = float(os.getenv("CHECK_TIMEOUT", "5"))
SLOW_SECONDS = float(os.getenv("SLOW_SECONDS", "1"))


async def check_site(client: httpx.AsyncClient, store: Store, site: dict) -> dict:
    started = time.perf_counter()
    status_code, error = None, None
    try:
        response = await client.get(site["url"], timeout=TIMEOUT_SECONDS, follow_redirects=True)
        status_code = response.status_code
    except httpx.HTTPError as exc:               # timeout, connection refused, bad DNS...
        error = type(exc).__name__
    seconds = time.perf_counter() - started

    if error or status_code >= 400:
        result = "down"
    elif seconds > SLOW_SECONDS:
        result = "slow"
    else:
        result = "up"

    check = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "result": result,
        "status_code": status_code,
        "response_ms": round(seconds * 1000),
        "error": error,
    }
    store.add_check(site["id"], check)

    # Metrics: the dashboard and the alerts read these.
    name = site["name"]
    metrics.site_up.labels(site=name).set(0 if result == "down" else 1)
    metrics.site_response.labels(site=name).set(seconds)
    metrics.checks.labels(site=name, result=result).inc()
    metrics.check_duration.observe(seconds)

    # Logs: info when fine, warn when slow, error when down.
    fields = {"fields": {"site": name, "url": site["url"], **check}}
    if result == "down":
        log.error("site check failed", extra=fields)
    elif result == "slow":
        log.warning("site is slow", extra=fields)
    else:
        log.info("site check ok", extra=fields)
    return check


async def check_all(client: httpx.AsyncClient, store: Store) -> None:
    sites = store.list_sites()
    await asyncio.gather(*(check_site(client, store, s) for s in sites))


async def run_forever(store: Store, interval: float) -> None:
    """Background loop started with the app: check every site, wait, repeat."""
    log.info("checker started", extra={"fields": {"interval_s": interval}})
    async with httpx.AsyncClient(headers={"User-Agent": "DeployPulse/1.0"}) as client:
        while True:
            await check_all(client, store)
            await asyncio.sleep(interval)
