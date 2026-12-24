"""Delete expired test environments.

A test environment is a namespace labelled `wayfinder.io/environment=true` with a
`wayfinder.io/ttl-minutes` label. It expires `ttl` minutes after the namespace was
created. Expired environments are removed from the GitOps repo first (so Argo CD
does not create them again), then the namespace is deleted.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

log = logging.getLogger("wayfinder.cleanup")

ENV_LABEL = "wayfinder.io/environment"
TTL_LABEL = "wayfinder.io/ttl-minutes"
NAME_LABEL = "wayfinder.io/environment-name"


@dataclass(frozen=True)
class Environment:
    namespace: str
    name: str
    created: datetime
    ttl: timedelta

    @property
    def expires(self) -> datetime:
        return self.created + self.ttl

    def expired(self, now: datetime) -> bool:
        return now >= self.expires


def parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def environments(namespaces: list[dict]) -> list[Environment]:
    out = []
    for ns in namespaces:
        md = ns["metadata"]
        labels = md.get("labels") or {}
        if labels.get(ENV_LABEL) != "true" or TTL_LABEL not in labels:
            continue
        try:
            ttl = timedelta(minutes=int(labels[TTL_LABEL]))
        except ValueError:
            log.warning("namespace %s has a bad ttl label %r", md["name"], labels[TTL_LABEL])
            continue
        out.append(
            Environment(
                namespace=md["name"],
                name=labels.get(NAME_LABEL, md["name"].removeprefix("env-")),
                created=parse_time(md["creationTimestamp"]),
                ttl=ttl,
            )
        )
    return out


def run(
    kube, gitea, now: datetime | None = None, gitops=("platform", "gitops"), dry_run: bool = False
) -> list[str]:
    """Remove every expired environment. Returns the namespaces it removed."""
    now = now or datetime.now(UTC)
    removed = []
    for env in environments(kube.namespaces(f"{ENV_LABEL}=true")):
        if not env.expired(now):
            log.info("%s: %s left", env.namespace, env.expires - now)
            continue
        log.info("%s expired at %s", env.namespace, env.expires.isoformat())
        if dry_run:
            removed.append(env.namespace)
            continue
        # GitOps first: removing the file makes Argo CD delete the Application and
        # prune the namespace. Deleting the namespace here as well races Argo CD's
        # self-heal, which keeps retrying a sync into a namespace that is going away.
        if gitea.delete_file(
            *gitops,
            f"environments/{env.name}.yaml",
            f"chore: remove expired test environment {env.name}",
        ):
            log.info("%s: removed from GitOps, Argo CD prunes it", env.namespace)
        else:
            # No file (made by hand, or Argo CD has not pruned it by the next run).
            log.info("%s: not in GitOps, deleting the namespace", env.namespace)
            kube.delete_namespace(env.namespace)
        removed.append(env.namespace)
    return removed
