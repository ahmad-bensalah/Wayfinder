"""Checks on catalog-info.yaml files, run in CI before docs are published."""

from __future__ import annotations

from pathlib import Path

import yaml

KINDS_NEEDING_OWNER = {"Component", "API", "System", "Resource", "Domain"}


def load_entities(path: str | Path) -> list[dict]:
    with open(path) as f:
        return [d for d in yaml.safe_load_all(f) if d]


def check_entities(entities: list[dict]) -> list[str]:
    """Return a list of problems; empty means the file is fit for the catalogue."""
    problems: list[str] = []
    if not entities:
        return ["no entities in file"]
    for i, e in enumerate(entities):
        where = f"entity {i + 1}"
        kind = e.get("kind")
        name = (e.get("metadata") or {}).get("name")
        if not str(e.get("apiVersion", "")).startswith("backstage.io/"):
            problems.append(f"{where}: apiVersion must be backstage.io/*")
        if not kind:
            problems.append(f"{where}: missing kind")
        if not name:
            problems.append(f"{where}: missing metadata.name")
        else:
            where = f"{kind} {name}"
        spec = e.get("spec") or {}
        if kind in KINDS_NEEDING_OWNER and not spec.get("owner"):
            problems.append(f"{where}: spec.owner is required")
        if kind == "Component":
            for key in ("type", "lifecycle"):
                if not spec.get(key):
                    problems.append(f"{where}: spec.{key} is required")
            ann = (e.get("metadata") or {}).get("annotations") or {}
            if "backstage.io/techdocs-ref" not in ann:
                problems.append(f"{where}: add backstage.io/techdocs-ref so docs show up")
    return problems


def entity_ref(entity: dict) -> tuple[str, str, str]:
    """(namespace, kind, name) as TechDocs stores them: lower case."""
    md = entity.get("metadata") or {}
    return (
        str(md.get("namespace", "default")).lower(),
        str(entity["kind"]).lower(),
        str(md["name"]).lower(),
    )


def docs_entity(entities: list[dict]) -> dict:
    """The entity that owns the docs: the one with a techdocs-ref annotation."""
    for e in entities:
        ann = (e.get("metadata") or {}).get("annotations") or {}
        if "backstage.io/techdocs-ref" in ann:
            return e
    raise ValueError("no entity has a backstage.io/techdocs-ref annotation")
