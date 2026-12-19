"""Where DeployPulse keeps its data: in memory.

Each site keeps only its last MAX_CHECKS checks (a deque drops the oldest),
so memory stays small however long the app runs.
"""
from collections import deque

MAX_CHECKS = 50


class Store:
    def __init__(self) -> None:
        self.sites: dict[int, dict] = {}
        self.checks: dict[int, deque] = {}
        self.next_id = 1

    def add_site(self, name: str, url: str) -> dict:
        site = {"id": self.next_id, "name": name, "url": url}
        self.sites[site["id"]] = site
        self.checks[site["id"]] = deque(maxlen=MAX_CHECKS)
        self.next_id += 1
        return site

    def find_by_url(self, url: str) -> dict | None:
        return next((s for s in self.sites.values() if s["url"] == url), None)

    def get_site(self, site_id: int) -> dict | None:
        return self.sites.get(site_id)

    def list_sites(self) -> list[dict]:
        return list(self.sites.values())

    def add_check(self, site_id: int, check: dict) -> None:
        self.checks[site_id].append(check)

    def last_check(self, site_id: int) -> dict | None:
        history = self.checks.get(site_id)
        return history[-1] if history else None

    def history(self, site_id: int, limit: int) -> list[dict]:
        """Newest first."""
        return list(reversed(self.checks[site_id]))[:limit]
