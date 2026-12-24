"""Write deployment files in platform/gitops. CI pipelines call these; Argo CD
turns each `services/<service>/<env>.yaml` into an Application."""

from __future__ import annotations

import yaml

GITOPS = ("platform", "gitops")


def service_file(
    service: str,
    team: str,
    env: str,
    image: str,
    chart_repo: str,
    chart_path: str = "chart",
    revision: str = "main",
) -> str:
    doc = {
        "service": service,
        "team": team,
        "env": env,
        "image": image,
        "chart": {"repoURL": chart_repo, "revision": revision, "path": chart_path},
    }
    return yaml.safe_dump(doc, sort_keys=False)


def deploy(
    gitea, service: str, team: str, env: str, image: str, chart_repo: str, chart_path: str = "chart"
) -> str:
    path = f"services/{service}/{env}.yaml"
    gitea.put_file(
        *GITOPS,
        path,
        service_file(service, team, env, image, chart_repo, chart_path),
        f"deploy: {service} {image.rsplit(':', 1)[-1]} to {env}",
    )
    return path


def promote(gitea, service: str, source: str, target: str) -> str:
    """Copy the image running in `source` to `target`: same artifact, new env."""
    raw = gitea.read_file(*GITOPS, f"services/{service}/{source}.yaml")
    if raw is None:
        raise SystemExit(f"{service} has no {source} deployment to promote")
    doc = yaml.safe_load(raw)
    doc["env"] = target
    path = f"services/{service}/{target}.yaml"
    gitea.put_file(
        *GITOPS,
        path,
        yaml.safe_dump(doc, sort_keys=False),
        f"promote: {service} {doc['image'].rsplit(':', 1)[-1]} {source} -> {target}",
    )
    return path
