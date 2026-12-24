"""Adoption metrics for Wayfinder, exposed to Prometheus.

Every value is computed on each scrape from live sources, nothing is stored:
  - Gitea: which service repos exist;
  - the Backstage catalogue: which repos it knows, owners, docs annotations;
  - the TechDocs API: whether docs were really published;
  - the scaffolder task list: templates run and their status;
  - Kubernetes: when a scaffolded service's dev Deployment became Available.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

from prometheus_client.core import GaugeMetricFamily

log = logging.getLogger("wayfinder.metrics")

ORIGIN = "backstage.io/managed-by-origin-location"
DOCS = "backstage.io/techdocs-ref"
K8S_ID = "backstage.io/kubernetes-id"


@dataclass
class Snapshot:
    repos: dict[str, list[str]]  # group -> repo html urls
    components: list[dict]
    docs_published: set[str]  # component names whose techdocs metadata exists
    tasks: list[dict]
    deployments: list[dict]
    service_template: str = "template:default/python-service"


@dataclass
class Result:
    repos_total: dict[str, int] = field(default_factory=dict)
    repos_in_catalog: dict[str, int] = field(default_factory=dict)
    components: int = 0
    with_owner: int = 0
    with_docs: int = 0
    template_runs: dict[tuple[str, str], int] = field(default_factory=dict)
    lead_times: dict[str, float] = field(default_factory=dict)

    @property
    def catalog_coverage(self) -> float:
        total = sum(self.repos_total.values())
        return sum(self.repos_in_catalog.values()) / total if total else 0.0

    @property
    def docs_coverage(self) -> float:
        return self.with_docs / self.components if self.components else 0.0


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def available_since(deploy: dict) -> datetime | None:
    for cond in (deploy.get("status") or {}).get("conditions") or []:
        if cond.get("type") == "Available" and cond.get("status") == "True":
            return parse_ts(cond["lastTransitionTime"])
    return None


def compute(s: Snapshot) -> Result:
    r = Result()
    origins = {((c["metadata"].get("annotations") or {}).get(ORIGIN) or "") for c in s.components}
    for group, urls in s.repos.items():
        r.repos_total[group] = len(urls)
        r.repos_in_catalog[group] = sum(
            1 for u in urls if any(o.removeprefix("url:").startswith(u + "/") for o in origins)
        )

    r.components = len(s.components)
    for c in s.components:
        ann = c["metadata"].get("annotations") or {}
        if (c.get("spec") or {}).get("owner"):
            r.with_owner += 1
        if DOCS in ann and c["metadata"]["name"] in s.docs_published:
            r.with_docs += 1

    deploys = {}
    for d in s.deployments:
        kid = (d["metadata"].get("labels") or {}).get(K8S_ID)
        if kid:
            deploys.setdefault((kid, d["metadata"]["namespace"]), d)

    # Oldest first, so a re-created service is timed from the run that created
    # its current Deployment, not from an earlier run with the same name.
    for t in sorted(s.tasks, key=lambda t: t.get("createdAt") or ""):
        spec = t.get("spec") or {}
        template = (spec.get("templateInfo") or {}).get("entityRef", "unknown")
        key = (template, t.get("status", "unknown"))
        r.template_runs[key] = r.template_runs.get(key, 0) + 1
        if template != s.service_template or t.get("status") != "completed":
            continue
        params = spec.get("parameters") or {}
        name, team = params.get("name"), params.get("team")
        d = deploys.get((name, f"{team}-dev"))
        ready = available_since(d) if d else None
        started = parse_ts(t["createdAt"])
        created = d and d["metadata"].get("creationTimestamp")
        if ready and (not created or started <= parse_ts(created)):
            r.lead_times[name] = (ready - started).total_seconds()
    return r


def families(r: Result) -> list[GaugeMetricFamily]:
    repos = GaugeMetricFamily("wayfinder_repositories", "Service repos in Gitea", labels=["group"])
    in_cat = GaugeMetricFamily(
        "wayfinder_repositories_in_catalog",
        "Service repos known to the catalogue",
        labels=["group"],
    )
    for g, n in sorted(r.repos_total.items()):
        repos.add_metric([g], n)
        in_cat.add_metric([g], r.repos_in_catalog.get(g, 0))
    runs = GaugeMetricFamily(
        "wayfinder_template_runs",
        "Scaffolder tasks by template and status",
        labels=["template", "status"],
    )
    for (tpl, status), n in sorted(r.template_runs.items()):
        runs.add_metric([tpl.rsplit("/", 1)[-1], status], n)  # "python-service"
    lead = GaugeMetricFamily(
        "wayfinder_service_lead_time_seconds",
        "Template start to the service's dev Deployment being Available",
        labels=["service"],
    )
    for svc, sec in sorted(r.lead_times.items()):
        lead.add_metric([svc], sec)
    return [
        repos,
        in_cat,
        runs,
        lead,
        GaugeMetricFamily(
            "wayfinder_catalog_coverage_ratio",
            "Share of service repos that are in the catalogue",
            value=r.catalog_coverage,
        ),
        GaugeMetricFamily(
            "wayfinder_components", "Components in the catalogue", value=r.components
        ),
        GaugeMetricFamily(
            "wayfinder_components_with_owner", "Components with an owner", value=r.with_owner
        ),
        GaugeMetricFamily(
            "wayfinder_components_with_docs",
            "Components whose TechDocs are published",
            value=r.with_docs,
        ),
        GaugeMetricFamily(
            "wayfinder_docs_coverage_ratio",
            "Share of components with published TechDocs",
            value=r.docs_coverage,
        ),
    ]


class Collector:
    """prometheus_client collector that takes a fresh snapshot on every scrape."""

    def __init__(self, take_snapshot):
        self.take_snapshot = take_snapshot

    def collect(self):
        start = time.monotonic()
        up = GaugeMetricFamily("wayfinder_exporter_up", "1 if the last scrape worked")
        try:
            yield from families(compute(self.take_snapshot()))
            up.add_metric([], 1)
        except Exception:  # keep serving, report the failure as a metric
            log.exception("scrape failed")
            up.add_metric([], 0)
        yield up
        yield GaugeMetricFamily(
            "wayfinder_exporter_scrape_seconds", "Scrape duration", value=time.monotonic() - start
        )
