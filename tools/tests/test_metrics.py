from wayfinder_tools.metrics import Snapshot, compute, families

G = "http://gitea.127.0.0.1.nip.io:3001"


def comp(name, org, docs=True, owner=True):
    ann = {
        "backstage.io/managed-by-origin-location": f"url:{G}/{org}/{name}/src/branch/main/"
        "catalog-info.yaml"
    }
    if docs:
        ann["backstage.io/techdocs-ref"] = "dir:."
    spec = {"owner": "group:default/x"} if owner else {}
    return {"metadata": {"name": name, "annotations": ann}, "spec": spec}


def deploy(name, ns, ready_at):
    return {
        "metadata": {"name": name, "namespace": ns, "labels": {"backstage.io/kubernetes-id": name}},
        "status": {
            "conditions": [{"type": "Available", "status": "True", "lastTransitionTime": ready_at}]
        },
    }


def task(
    name, status="completed", created="2026-12-24T10:00:00Z", tpl="template:default/python-service"
):
    return {
        "status": status,
        "createdAt": created,
        "spec": {
            "templateInfo": {"entityRef": tpl},
            "parameters": {"name": name, "team": "payments"},
        },
    }


def snap(**kw):
    base = dict(
        repos={
            "payments": [f"{G}/payments/a", f"{G}/payments/b"],
            "discovery": [f"{G}/discovery/c"],
        },
        components=[
            comp("a", "payments"),
            comp("b", "payments", docs=False),
            comp("c", "discovery", owner=False),
        ],
        docs_published={"a", "c"},
        tasks=[],
        deployments=[],
    )
    base.update(kw)
    return Snapshot(**base)


def test_coverage_counts_repos_known_to_the_catalogue():
    s = snap(components=[comp("a", "payments")])
    r = compute(s)
    assert r.repos_in_catalog == {"payments": 1, "discovery": 0}
    assert round(r.catalog_coverage, 3) == round(1 / 3, 3)


def test_repo_prefix_does_not_match_a_longer_name():
    s = snap(repos={"payments": [f"{G}/payments/a"]}, components=[comp("ab", "payments")])
    assert compute(s).repos_in_catalog == {"payments": 0}


def test_docs_need_annotation_and_published_site():
    r = compute(snap())
    assert r.with_docs == 2  # a and c; b has no annotation
    assert r.with_owner == 2
    assert round(r.docs_coverage, 3) == round(2 / 3, 3)


def test_lead_time_is_task_start_to_dev_available():
    s = snap(
        tasks=[task("svc"), task("other", status="failed")],
        deployments=[
            deploy("svc", "payments-dev", "2026-12-24T10:06:30Z"),
            deploy("svc", "payments-staging", "2026-12-24T10:20:00Z"),
        ],
    )
    r = compute(s)
    assert r.lead_times == {"svc": 390.0}
    assert r.template_runs == {
        ("template:default/python-service", "completed"): 1,
        ("template:default/python-service", "failed"): 1,
    }


def test_no_lead_time_before_the_deployment_is_ready():
    assert compute(snap(tasks=[task("svc")])).lead_times == {}


def test_families_expose_ratios():
    names = {f.name for f in families(compute(snap()))}
    assert {
        "wayfinder_catalog_coverage_ratio",
        "wayfinder_docs_coverage_ratio",
        "wayfinder_template_runs",
        "wayfinder_service_lead_time_seconds",
    } <= names


def test_a_recreated_service_is_timed_from_its_latest_run():
    d = deploy("svc", "payments-dev", "2026-12-24T11:01:20Z")
    d["metadata"]["creationTimestamp"] = "2026-12-24T11:00:40Z"
    s = snap(
        tasks=[task("svc", created="2026-12-24T11:00:00Z"), task("svc")],  # newest listed first
        deployments=[d],
    )
    assert compute(s).lead_times == {"svc": 80.0}
