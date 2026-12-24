import json
from datetime import UTC, datetime

from wayfinder_tools import techdocs


def make_site(tmp_path):
    repo = tmp_path / "repo"
    site = repo / "site"
    (site / "runbook").mkdir(parents=True)
    (repo / "mkdocs.yml").write_text(
        "site_name: pay\nsite_description: Payments\nplugins:\n  - techdocs-core\n"
    )
    (site / "index.html").write_text("<h1>pay</h1>")
    (site / "runbook" / "index.html").write_text("<h1>runbook</h1>")
    return repo, site


def test_metadata_matches_what_backstage_reads(tmp_path):
    repo, site = make_site(tmp_path)
    meta = techdocs.metadata(repo, site, now=datetime(2026, 12, 24, tzinfo=UTC))
    assert meta["site_name"] == "pay"
    assert meta["files"] == ["index.html", "runbook/index.html"]
    assert meta["build_timestamp"] == 1798070400000
    assert len(meta["etag"]) == 32


def test_etag_changes_with_content(tmp_path):
    repo, site = make_site(tmp_path)
    a = techdocs.metadata(repo, site)["etag"]
    (site / "index.html").write_text("<h1>changed</h1>")
    assert techdocs.metadata(repo, site)["etag"] != a


def test_object_keys_use_the_entity_prefix(tmp_path):
    repo, site = make_site(tmp_path)
    techdocs.write_metadata(repo, site)
    keys = [k for _, k in techdocs.object_keys("default/component/pay", site)]
    assert "default/component/pay/index.html" in keys
    assert "default/component/pay/techdocs_metadata.json" in keys
    assert json.loads((site / "techdocs_metadata.json").read_text())["files"]
