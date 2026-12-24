from wayfinder_tools.catalog import check_entities, docs_entity, entity_ref

GOOD = {
    "apiVersion": "backstage.io/v1alpha1",
    "kind": "Component",
    "metadata": {"name": "Pay-API", "annotations": {"backstage.io/techdocs-ref": "dir:."}},
    "spec": {"type": "service", "lifecycle": "production", "owner": "group:default/payments-team"},
}


def test_good_component_has_no_problems():
    assert check_entities([GOOD]) == []


def test_missing_owner_and_docs_are_reported():
    bad = {**GOOD, "metadata": {"name": "x"}, "spec": {"type": "service", "lifecycle": "dev"}}
    problems = check_entities([bad])
    assert any("spec.owner" in p for p in problems)
    assert any("techdocs-ref" in p for p in problems)


def test_empty_file_is_a_problem():
    assert check_entities([]) == ["no entities in file"]


def test_entity_ref_is_lower_case_like_techdocs():
    assert entity_ref(GOOD) == ("default", "component", "pay-api")


def test_docs_entity_skips_apis():
    api = {"apiVersion": "backstage.io/v1alpha1", "kind": "API", "metadata": {"name": "a"}}
    assert docs_entity([api, GOOD]) is GOOD


def test_demo_repos_pass_the_check():
    from pathlib import Path

    from wayfinder_tools.catalog import load_entities

    root = Path(__file__).resolve().parents[2] / "demo" / "repos"
    files = [f for f in root.glob("*/*/catalog-info.yaml") if "platform" not in f.parts]
    assert len(files) == 6
    for f in files:
        problems = check_entities(load_entities(f))
        if (f.parent / "mkdocs.yml").exists():
            assert problems == [], f
        else:  # fraud-rules: catalogued on purpose without docs, the demo's docs gap
            assert problems == [
                "Component fraud-rules: add backstage.io/techdocs-ref so docs show up"
            ], f
