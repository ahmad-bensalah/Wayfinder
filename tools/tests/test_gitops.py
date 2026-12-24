import yaml

from wayfinder_tools import gitops


class FakeGitea:
    def __init__(self, files=None):
        self.files = dict(files or {})
        self.messages = []

    def read_file(self, org, repo, path, ref="main"):
        return self.files.get((org, repo, path))

    def put_file(self, org, repo, path, content, message):
        self.files[(org, repo, path)] = content
        self.messages.append(message)


def test_deploy_writes_the_file_argo_cd_reads():
    g = FakeGitea()
    path = gitops.deploy(
        g,
        "pricing-api",
        "payments",
        "dev",
        "gitea.127.0.0.1.nip.io:3001/payments/pricing-api:abc123",
        "http://gitea.127.0.0.1.nip.io:3001/payments/pricing-api.git",
    )
    assert path == "services/pricing-api/dev.yaml"
    doc = yaml.safe_load(g.files[("platform", "gitops", path)])
    assert doc == {
        "service": "pricing-api",
        "team": "payments",
        "env": "dev",
        "image": "gitea.127.0.0.1.nip.io:3001/payments/pricing-api:abc123",
        "chart": {
            "repoURL": "http://gitea.127.0.0.1.nip.io:3001/payments/pricing-api.git",
            "revision": "main",
            "path": "chart",
        },
    }
    assert g.messages == ["deploy: pricing-api abc123 to dev"]


def test_promote_copies_the_same_image():
    g = FakeGitea()
    gitops.deploy(g, "svc", "payments", "dev", "reg/svc:abc", "http://x/svc.git")
    gitops.promote(g, "svc", "dev", "staging")
    staging = yaml.safe_load(g.files[("platform", "gitops", "services/svc/staging.yaml")])
    assert staging["env"] == "staging" and staging["image"] == "reg/svc:abc"


def test_promote_without_dev_fails():
    import pytest

    with pytest.raises(SystemExit):
        gitops.promote(FakeGitea(), "svc", "dev", "staging")
