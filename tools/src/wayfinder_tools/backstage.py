"""Backstage API calls: catalogue, TechDocs metadata, scaffolder tasks."""

from __future__ import annotations

from urllib.parse import quote

from .http import Client


class Backstage:
    def __init__(self, base_url: str, token: str):
        self.c = Client.bearer(base_url.rstrip("/"), token, timeout=60)

    def entities(self, kind: str) -> list[dict]:
        items, cursor = [], None
        while True:
            q = f"/api/catalog/entities/by-query?filter=kind={kind}&limit=200"
            if cursor:
                q = f"/api/catalog/entities/by-query?cursor={quote(cursor)}&limit=200"
            page = self.c.get(q)
            items += page["items"]
            cursor = (page.get("pageInfo") or {}).get("nextCursor")
            if not cursor:
                return items

    def docs_published(self, namespace: str, kind: str, name: str) -> bool:
        status, _ = self.c.request(
            "GET", f"/api/techdocs/metadata/techdocs/{namespace}/{kind}/{name}", ok=(200, 404, 500)
        )
        return status == 200

    def tasks(self) -> list[dict]:
        return self.c.get("/api/scaffolder/v2/tasks?limit=1000").get("tasks", [])

    def run_template(self, template_ref: str, values: dict) -> str:
        return self.c.post(
            "/api/scaffolder/v2/tasks", {"templateRef": template_ref, "values": values}
        )["id"]

    def task(self, task_id: str) -> dict:
        return self.c.get(f"/api/scaffolder/v2/tasks/{task_id}")

    def task_events(self, task_id: str) -> list[dict]:
        return self.c.get(f"/api/scaffolder/v2/tasks/{task_id}/events")

    def refresh(self, entity_ref: str) -> None:
        self.c.post("/api/catalog/refresh", {"entityRef": entity_ref})
