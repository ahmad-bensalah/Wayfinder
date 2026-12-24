"""`make demo`: run both software templates end to end and time every step.

1. "Create a new Python service": scaffolder task -> Gitea repo -> CI pipeline
   (lint, test, build, push, deploy dev) -> Argo CD -> Deployment Available in
   <team>-dev; then a git tag promotes the same image to <team>-staging.
2. "Request a test environment": scaffolder task -> merge request on the GitOps
   repo -> merged by the platform admin -> Argo CD creates the namespace with its
   quota -> the cleanup job deletes it once the TTL has passed.

Timings are measured here, on this run, and written to reports/demo-run.json.
"""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from .backstage import Backstage
from .gitea import Gitea


def kubectl(*args: str) -> str:
    return subprocess.run(
        ["kubectl", "--context", "kind-wayfinder", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def wait(what: str, check: Callable[[], object], timeout: float, every: float = 5) -> object:
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        try:
            result = check()
        except Exception:  # transient: API not ready, object not there yet
            result = None
        if result:
            print(f"   ok  {what} ({time.monotonic() - start:.0f}s)")
            return result
        time.sleep(every)
    raise TimeoutError(f"timed out after {timeout:.0f}s waiting for {what}")


def deployment_available(namespace: str, name: str) -> bool:
    out = kubectl(
        "get",
        "deploy",
        "-n",
        namespace,
        "-l",
        f"backstage.io/kubernetes-id={name}",
        "-o",
        "jsonpath={.items[*].status.conditions[?(@.type=='Available')].status}",
    )
    return "True" in out.split()


def task_done(bs: Backstage, task_id: str) -> dict | None:
    t = bs.task(task_id)
    if t["status"] in ("failed", "cancelled"):
        raise RuntimeError(f"scaffolder task {task_id} {t['status']}")
    return t if t["status"] == "completed" else None


def workflow_state(
    gitea: Gitea, org: str, repo: str, workflow: str, ref: str = "main", jobs: tuple = ()
) -> str:
    """State of a workflow's jobs on a commit, from the statuses Gitea Actions sets.

    Gitea 1.22 has no API for Actions runs, but every job reports a commit status
    with the context "<workflow> / <job> (<event>)".
    """
    data = gitea.api.get(f"/repos/{org}/{repo}/commits/{ref}/status")
    mine = [s for s in data.get("statuses") or [] if s["context"].startswith(f"{workflow} / ")]
    states = [s["status"] for s in mine]
    if not states:
        return "missing"
    seen = {s["context"].split(" / ", 1)[1].split(" (")[0] for s in mine}
    if any(job not in seen for job in jobs):  # a later job has not reported yet
        return "pending"
    if any(st in ("failure", "error") for st in states):
        return "failure"
    if all(st == "success" for st in states):
        return "success"
    return "pending"


def last_run_ok(
    gitea: Gitea, org: str, repo: str, workflow: str, ref: str = "main", jobs: tuple = ()
) -> bool:
    state = workflow_state(gitea, org, repo, workflow, ref, jobs)
    if state == "failure":
        raise RuntimeError(f"{org}/{repo}: workflow {workflow} failed on {ref}")
    return state == "success"


# Jobs of the template's ci.yml; the run is green only once every one has passed.
CI_JOBS = ("lint", "test", "build", "deploy-dev", "docs")


def free_name(gitea: Gitea, org: str, base: str) -> str:
    existing = {r["name"] for r in gitea.list_org_repos(org)}
    name, n = base, 2
    while name in existing:
        name, n = f"{base}-{n}", n + 1
    return name


def stamp(t0: float) -> float:
    return round(time.monotonic() - t0, 1)


def python_service(bs: Backstage, gitea: Gitea, team: str) -> dict:
    name = free_name(gitea, team, "pricing-api")
    print(f"1. Create a new Python service: {team}/{name}")
    t0 = time.monotonic()
    task_id = bs.run_template(
        "template:default/python-service",
        {
            "name": name,
            "team": team,
            "description": "Quotes prices for a basket. Created by make demo.",
        },
    )
    wait("scaffolder task completed", lambda: task_done(bs, task_id), 300, 2)
    t_repo = stamp(t0)
    wait(
        "CI pipeline green (lint, test, build, push, deploy dev)",
        lambda: last_run_ok(gitea, team, name, "ci", jobs=CI_JOBS),
        900,
        10,
    )
    t_ci = stamp(t0)
    wait(
        f"Deployment Available in {team}-dev",
        lambda: deployment_available(f"{team}-dev", name),
        600,
        5,
    )
    t_dev = stamp(t0)

    tag = gitea.api.post(
        f"/repos/{team}/{name}/tags",
        {"tag_name": "v0.1.0", "target": "main", "message": "promote to staging"},
    )
    tagged = tag["commit"]["sha"]  # the status API takes a SHA or branch, not a tag
    t1 = time.monotonic()
    wait(
        "promote pipeline green",
        lambda: last_run_ok(gitea, team, name, "promote", tagged, ("promote-staging",)),
        600,
        10,
    )
    wait(
        f"Deployment Available in {team}-staging",
        lambda: deployment_available(f"{team}-staging", name),
        600,
        5,
    )
    return {
        "service": f"{team}/{name}",
        "task_id": task_id,
        "seconds_to_repo": t_repo,
        "seconds_to_ci_green": t_ci,
        "seconds_to_running_in_dev": t_dev,
        "seconds_promote_to_staging": round(time.monotonic() - t1, 1),
    }


def test_environment(
    bs: Backstage, gitea: Gitea, team: str, ttl_minutes: int, run_cleanup: bool
) -> dict:
    name = f"demo-{datetime.now(UTC):%H%M%S}"
    print(f"2. Request a test environment: {name} (TTL {ttl_minutes} min)")
    t0 = time.monotonic()
    task_id = bs.run_template(
        "template:default/test-environment",
        {
            "name": name,
            "team": team,
            "size": "small",
            "ttlMinutes": ttl_minutes,
            "reason": "make demo",
        },
    )
    task = wait("scaffolder task completed", lambda: task_done(bs, task_id), 300, 2)
    t_pr = stamp(t0)
    pr = gitea.api.get("/repos/platform/gitops/pulls?state=open&limit=50")
    number = next(p["number"] for p in pr if p["head"]["ref"] == f"env/{name}")
    # The platform admin approves the merge request (the review step of the GitOps flow).
    # Gitea answers 405 "try again later" until its mergeability check has run.
    wait(
        f"merge request !{number} merged",
        lambda: (
            gitea.api.post(
                f"/repos/platform/gitops/pulls/{number}/merge",
                {"Do": "merge", "delete_branch_after_merge": True},
            )
            or True
        ),
        120,
        3,
    )
    ns = f"env-{name}"
    wait(
        f"namespace {ns} with its ResourceQuota",
        lambda: kubectl("get", "resourcequota", "-n", ns, "-o", "name").strip(),
        300,
        5,
    )
    t_ns = stamp(t0)
    out = {
        "environment": ns,
        "task_id": task_id,
        "merge_request": number,
        "seconds_to_merge_request": t_pr,
        "seconds_to_namespace": t_ns,
        "ttl_minutes": ttl_minutes,
        "task_output": task.get("output"),
    }
    if run_cleanup:
        # The TTL counts from the namespace's creation, as the cleanup job sees it.
        created = kubectl("get", "ns", ns, "-o", "jsonpath={.metadata.creationTimestamp}")
        expires = datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp()
        expires += ttl_minutes * 60
        print(f"   waiting for the TTL to pass ({ttl_minutes} min from namespace creation)")
        time.sleep(max(0, expires - time.time()) + 5)
        job = f"cleanup-demo-{int(time.time())}"
        kubectl("-n", "wayfinder", "create", "job", job, "--from=cronjob/env-cleanup")
        wait(
            "cleanup job finished",
            lambda: (
                kubectl("-n", "wayfinder", "get", "job", job, "-o", "jsonpath={.status.succeeded}")
                == "1"
            ),
            300,
            5,
        )
        wait(
            f"namespace {ns} deleted", lambda: ns not in kubectl("get", "ns", "-o", "name"), 300, 5
        )
        out["deleted_by_cleanup_after_seconds"] = stamp(t0)
    return out


def run(
    bs: Backstage,
    gitea: Gitea,
    report: Path,
    team: str = "payments",
    ttl_minutes: int = 5,
    run_cleanup: bool = True,
) -> dict:
    started = datetime.now(UTC).isoformat(timespec="seconds")
    result = {
        "started_at": started,
        "python_service": python_service(bs, gitea, team),
        "test_environment": test_environment(bs, gitea, team, ttl_minutes, run_cleanup),
    }
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {report}")
    return result
