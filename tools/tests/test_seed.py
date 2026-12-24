from pathlib import Path

from wayfinder_tools.seed import plan

ROOT = Path(__file__).resolve().parents[2]


def test_plan_covers_demo_gitops_and_templates():
    repos = {(g, r) for g, r, _, _ in plan(ROOT)}
    assert {
        ("payments", "payments-api"),
        ("payments", "ledger-worker"),
        ("discovery", "search-api"),
        ("discovery", "catalog-web"),
        ("discovery", "recommendations"),
        ("platform", "org"),
        ("platform", "gitops"),
        ("platform", "templates"),
    } <= repos


def test_gitops_repo_carries_the_charts():
    gitops = next(s for g, r, s, _ in plan(ROOT) if r == "gitops")
    assert (ROOT / "charts", "charts") in gitops


def test_docs_repos_wait_for_the_second_phase():
    from wayfinder_tools.seed import has_docs_pipeline

    by_repo = {r: has_docs_pipeline(src) for _, r, src, _ in plan(ROOT)}
    assert by_repo["payments-api"] and by_repo["org"]
    assert not by_repo["gitops"] and not by_repo["templates"]
