"""Fill Gitea with the demo: groups, the five service repos, org data,
the GitOps repo and the software templates. Safe to run again."""

from __future__ import annotations

from pathlib import Path

from .gitea import Gitea

GROUPS = {
    "platform": "Platform team: GitOps, templates and the portal.",
    "payments": "Payments team.",
    "discovery": "Discovery team.",
}


def plan(root: Path) -> list[tuple[str, str, list[tuple[Path, str]], str]]:
    """Every repo to sync: (group, repo, [(source dir, path in repo)], description)."""
    repos = []
    for group_dir in sorted((root / "demo" / "repos").iterdir()):
        for repo_dir in sorted(p for p in group_dir.iterdir() if p.is_dir()):
            repos.append((group_dir.name, repo_dir.name, [(repo_dir, "")], ""))
    repos.append(
        (
            "platform",
            "gitops",
            [(root / "gitops", ""), (root / "charts", "charts")],
            "Desired state of the cluster, synced by Argo CD.",
        )
    )
    repos.append(
        (
            "platform",
            "templates",
            [(root / "templates", "")],
            "Wayfinder software templates.",
        )
    )
    return repos


def has_docs_pipeline(sources: list[tuple[Path, str]]) -> bool:
    return any((src / ".gitea" / "workflows" / "techdocs.yml").exists() for src, _ in sources)


def seed(root: Path, gitea: Gitea, secrets: dict[str, str], phase: str = "all") -> list[str]:
    """phase "platform": groups and repos without a docs pipeline (GitOps, templates).
    phase "docs": repos whose push runs a TechDocs pipeline, once MinIO is up."""
    log = []
    for name, desc in GROUPS.items():
        if gitea.ensure_org(name, desc):
            log.append(f"created group {name}")
        for key, value in secrets.items():
            gitea.set_org_secret(name, key, value)
    for group, repo, sources, desc in plan(root):
        docs = has_docs_pipeline(sources)
        if (phase == "platform" and docs) or (phase == "docs" and not docs):
            continue
        if gitea.ensure_repo(group, repo, desc):
            log.append(f"created repo {group}/{repo}")
        if gitea.sync_repo(group, repo, sources, "chore: sync from the Wayfinder repo"):
            log.append(f"pushed {group}/{repo}")
    return log
