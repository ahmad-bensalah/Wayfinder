"""`wayfinder` command line: one entry point for every platform tool."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        sys.exit(f"missing environment variable {name}")
    return value


def gitea_from_env():
    from .gitea import Gitea

    return Gitea(env("GITEA_URL"), env("GITEA_USERNAME"), env("GITEA_TOKEN"))


def cmd_catalog_check(a) -> int:
    from .catalog import check_entities, load_entities

    problems = check_entities(load_entities(a.file))
    for p in problems:
        print(f"{a.file}: {p}")
    print("ok" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


def cmd_techdocs(a) -> int:
    from .techdocs import publish

    prefix = publish(Path(a.catalog_info), a.bucket)
    print(f"published TechDocs to s3://{a.bucket}/{prefix}/")
    return 0


def cmd_seed(a) -> int:
    from .seed import seed

    secrets = {
        "TECHDOCS_S3_ENDPOINT": env("TECHDOCS_S3_ENDPOINT"),
        "TECHDOCS_S3_ACCESS_KEY": env("TECHDOCS_S3_ACCESS_KEY"),
        "TECHDOCS_S3_SECRET_KEY": env("TECHDOCS_S3_SECRET_KEY"),
        # Gitea refuses secret names starting with GITEA_ or GITHUB_.
        "WAYFINDER_GITEA_USER": env("GITEA_USERNAME"),
        "WAYFINDER_GITEA_TOKEN": env("GITEA_TOKEN"),
    }
    for line in seed(Path(a.root), gitea_from_env(), secrets, a.phase):
        print(line)
    return 0


def cmd_wait_pipelines(a) -> int:
    from .demo import last_run_ok, wait

    g = gitea_from_env()
    for group in a.groups.split(","):
        for repo in g.list_org_repos(group):
            if not g.file_exists(group, repo["name"], f".gitea/workflows/{a.workflow}.yml"):
                continue
            wait(
                f"{group}/{repo['name']} {a.workflow}",
                lambda grp=group, r=repo: last_run_ok(g, grp, r["name"], a.workflow),
                a.timeout,
                5,
            )
    return 0


def cmd_exporter(a) -> int:
    from prometheus_client import start_http_server
    from prometheus_client.core import REGISTRY

    from .backstage import Backstage
    from .k8s import Kube, in_cluster
    from .metrics import Collector, Snapshot

    bs = Backstage(env("BACKSTAGE_URL"), env("WAYFINDER_METRICS_TOKEN"))
    gitea = gitea_from_env()
    kube = Kube(in_cluster())
    groups = env("WAYFINDER_COVERAGE_GROUPS", "payments,discovery").split(",")

    def snapshot() -> Snapshot:
        components = bs.entities("component")
        published = {
            c["metadata"]["name"]
            for c in components
            if "backstage.io/techdocs-ref" in (c["metadata"].get("annotations") or {})
            and bs.docs_published(
                c["metadata"].get("namespace", "default"), "component", c["metadata"]["name"]
            )
        }
        return Snapshot(
            repos={g: [r["html_url"] for r in gitea.list_org_repos(g)] for g in groups},
            components=components,
            docs_published=published,
            tasks=bs.tasks(),
            deployments=kube.deployments(),
        )

    REGISTRY.register(Collector(snapshot))
    start_http_server(a.port)
    logging.info("serving metrics on :%d/metrics", a.port)
    while True:
        time.sleep(3600)


def cmd_cleanup(a) -> int:
    from . import cleanup
    from .k8s import Kube, in_cluster

    removed = cleanup.run(Kube(in_cluster()), gitea_from_env(), dry_run=a.dry_run)
    print(f"removed {len(removed)} expired environment(s): {', '.join(removed) or '-'}")
    return 0


def cmd_gitops(a) -> int:
    from . import gitops

    g = gitea_from_env()
    if a.action == "deploy":
        path = gitops.deploy(g, a.service, a.team, a.env, a.image, a.chart_repo, a.chart_path)
    else:
        path = gitops.promote(g, a.service, a.source, a.target)
    print(f"wrote platform/gitops/{path}")
    return 0


def cmd_demo(a) -> int:
    from . import demo
    from .backstage import Backstage

    bs = Backstage(env("BACKSTAGE_URL", "http://localhost:7007"), env("WAYFINDER_METRICS_TOKEN"))
    demo.run(
        bs,
        gitea_from_env(),
        Path(a.report),
        team=a.team,
        ttl_minutes=a.ttl,
        run_cleanup=not a.skip_cleanup,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    p = argparse.ArgumentParser(prog="wayfinder")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("catalog-check", help="check a catalog-info.yaml file")
    s.add_argument("file")
    s.set_defaults(fn=cmd_catalog_check)

    s = sub.add_parser("techdocs", help="build and publish TechDocs")
    s.add_argument("action", choices=["publish"])
    s.add_argument("--catalog-info", default="catalog-info.yaml")
    s.add_argument("--bucket", default="techdocs")
    s.set_defaults(fn=cmd_techdocs)

    s = sub.add_parser("seed", help="fill Gitea with the demo")
    s.add_argument("--root", default=".")
    s.add_argument("--phase", choices=["all", "platform", "docs"], default="all")
    s.set_defaults(fn=cmd_seed)

    s = sub.add_parser("wait-pipelines", help="wait until every repo's last run is green")
    s.add_argument("--groups", default="platform,payments,discovery")
    s.add_argument("--workflow", default="techdocs", help="workflow name")
    s.add_argument("--timeout", type=int, default=900)
    s.set_defaults(fn=cmd_wait_pipelines)

    s = sub.add_parser("exporter", help="serve adoption metrics for Prometheus")
    s.add_argument("--port", type=int, default=9102)
    s.set_defaults(fn=cmd_exporter)

    s = sub.add_parser("cleanup", help="delete expired test environments")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_cleanup)

    s = sub.add_parser("gitops", help="deploy or promote a service through platform/gitops")
    s.add_argument("action", choices=["deploy", "promote"])
    s.add_argument("--service", required=True)
    s.add_argument("--team")
    s.add_argument("--env", default="dev")
    s.add_argument("--image")
    s.add_argument("--chart-repo")
    s.add_argument("--chart-path", default="chart")
    s.add_argument("--from", dest="source", default="dev")
    s.add_argument("--to", dest="target", default="staging")
    s.set_defaults(fn=cmd_gitops)

    s = sub.add_parser("demo", help="run both templates end to end")
    s.add_argument("--team", default="payments")
    s.add_argument("--ttl", type=int, default=5, help="test environment TTL in minutes")
    s.add_argument("--skip-cleanup", action="store_true")
    s.add_argument("--report", default="reports/demo-run.json")
    s.set_defaults(fn=cmd_demo)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
