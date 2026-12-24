from datetime import UTC, datetime

from wayfinder_tools import cleanup


def ns(name, created, ttl="60", env="true"):
    labels = {
        "wayfinder.io/environment": env,
        "wayfinder.io/ttl-minutes": ttl,
        "wayfinder.io/environment-name": name.removeprefix("env-"),
    }
    return {"metadata": {"name": name, "creationTimestamp": created, "labels": labels}}


class FakeKube:
    def __init__(self, items):
        self.items, self.deleted = items, []

    def namespaces(self, selector=""):
        return self.items

    def delete_namespace(self, name):
        self.deleted.append(name)


class FakeGitea:
    def __init__(self):
        self.deleted = []

    def delete_file(self, org, repo, path, message):
        self.deleted.append((org, repo, path))
        return True


NOW = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)


def test_only_expired_environments_are_removed_from_gitops():
    kube = FakeKube(
        [
            ns("env-old", "2026-12-24T10:00:00Z", ttl="60"),  # expired at 11:00
            ns("env-fresh", "2026-12-24T11:30:00Z", ttl="60"),  # expires at 12:30
        ]
    )
    gitea = FakeGitea()
    assert cleanup.run(kube, gitea, now=NOW) == ["env-old"]
    assert gitea.deleted == [("platform", "gitops", "environments/old.yaml")]
    assert kube.deleted == []  # Argo CD prunes the namespace


def test_namespace_without_a_gitops_file_is_deleted_directly():
    kube = FakeKube([ns("env-a", "2026-12-24T00:00:00Z")])
    gitea = FakeGitea()
    gitea.delete_file = lambda *a: False  # already gone
    assert cleanup.run(kube, gitea, now=NOW) == ["env-a"]
    assert kube.deleted == ["env-a"]


def test_dry_run_deletes_nothing():
    kube = FakeKube([ns("env-a", "2026-12-24T00:00:00Z")])
    gitea = FakeGitea()
    assert cleanup.run(kube, gitea, now=NOW, dry_run=True) == ["env-a"]
    assert kube.deleted == [] and gitea.deleted == []


def test_bad_or_missing_labels_are_ignored():
    items = [
        ns("env-bad", "2026-12-24T00:00:00Z", ttl="soon"),
        ns("team-ns", "2026-12-24T00:00:00Z", env="false"),
    ]
    assert cleanup.environments(items) == []


def test_expiry_is_exact():
    env = cleanup.environments([ns("env-x", "2026-12-24T11:00:00Z", ttl="60")])[0]
    assert env.expired(NOW) and not env.expired(NOW.replace(minute=0, hour=11, second=59))
