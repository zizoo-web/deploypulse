import asyncio

import httpx
from fastapi.testclient import TestClient

from app import checker
from app.main import app, store

client = TestClient(app)


def run_check(site):
    async def go():
        async with httpx.AsyncClient() as http:
            return await checker.check_site(http, store, site)
    return asyncio.run(go())


def test_health_says_healthy():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_add_a_site_and_see_it_in_the_list():
    r = client.post("/api/sites", json={"name": "docs", "url": "https://docs.example.org"})
    assert r.status_code == 201
    assert r.json()["status"] == "pending"          # not checked yet
    names = [s["name"] for s in client.get("/api/sites").json()["sites"]]
    assert "docs" in names


def test_the_same_url_twice_is_refused_with_409():
    body = {"name": "twice", "url": "https://twice.example.org"}
    assert client.post("/api/sites", json=body).status_code == 201
    assert client.post("/api/sites", json=body).status_code == 409


def test_an_invalid_url_is_refused_with_422():
    r = client.post("/api/sites", json={"name": "bad", "url": "not a url"})
    assert r.status_code == 422


def test_checks_of_an_unknown_site_give_404():
    assert client.get("/api/sites/9999/checks").status_code == 404


def test_a_working_site_is_up_and_appears_in_the_history(fake_site):
    site = store.add_site("fake-ok", fake_site + "/ok")
    assert run_check(site)["result"] == "up"
    body = client.get(f"/api/sites/{site['id']}/checks").json()
    assert body["uptime_percent"] == 100.0
    assert body["checks"][0]["status_code"] == 200


def test_a_slow_site_is_marked_slow(fake_site):
    site = store.add_site("fake-slow", fake_site + "/slow")
    assert run_check(site)["result"] == "slow"


def test_a_site_answering_500_is_down(fake_site):
    site = store.add_site("fake-broken", fake_site + "/broken")
    check = run_check(site)
    assert check["result"] == "down"
    assert check["status_code"] == 500


def test_a_site_that_does_not_answer_is_down():
    site = store.add_site("nobody-home", "http://127.0.0.1:9")    # nothing listens on port 9
    check = run_check(site)
    assert check["result"] == "down"
    assert check["error"] == "ConnectError"


def test_metrics_show_site_status_and_api_requests():
    text = client.get("/metrics").text
    assert 'deploypulse_site_up{site="fake-broken"} 0.0' in text
    assert "deploypulse_api_requests_total" in text
