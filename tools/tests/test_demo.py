import pytest

from wayfinder_tools.demo import last_run_ok, workflow_state


class FakeApi:
    def __init__(self, statuses):
        self.statuses = statuses

    def get(self, path):
        return {"statuses": [{"context": c, "status": s} for c, s in self.statuses]}


class FakeGitea:
    def __init__(self, statuses):
        self.api = FakeApi(statuses)


def state(*statuses):
    return workflow_state(FakeGitea(statuses), "o", "r", "ci")


def test_all_jobs_green_is_success():
    assert state(("ci / lint (push)", "success"), ("ci / build (push)", "success")) == "success"


def test_one_running_job_is_pending():
    assert state(("ci / lint (push)", "success"), ("ci / build (push)", "pending")) == "pending"


def test_other_workflows_are_ignored():
    assert state(("techdocs / docs (push)", "failure")) == "missing"


def test_a_failed_job_raises():
    with pytest.raises(RuntimeError):
        last_run_ok(FakeGitea([("ci / test (push)", "failure")]), "o", "r", "ci")


def test_a_job_that_has_not_reported_keeps_it_pending():
    statuses = [("ci / lint (push)", "success"), ("ci / test (push)", "success")]
    got = workflow_state(FakeGitea(statuses), "o", "r", "ci", jobs=("lint", "test", "build"))
    assert got == "pending"
