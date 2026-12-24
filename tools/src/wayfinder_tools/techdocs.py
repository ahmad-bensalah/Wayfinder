"""Build a repo's TechDocs with mkdocs and publish them to S3 (MinIO).

Backstage's `awsS3` publisher expects `<namespace>/<kind>/<name>/...` in the
bucket and a `techdocs_metadata.json` next to `index.html`. This module
produces exactly that, so Backstage can read docs it did not build.
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .catalog import docs_entity, entity_ref, load_entities


def build(repo_dir: Path, site_dir: Path) -> None:
    # Same interpreter as this CLI, so a venv works without being activated.
    subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict", "--site-dir", str(site_dir)],
        cwd=repo_dir,
        check=True,
    )


def site_files(site_dir: Path) -> list[str]:
    return sorted(p.relative_to(site_dir).as_posix() for p in site_dir.rglob("*") if p.is_file())


def metadata(repo_dir: Path, site_dir: Path, now: datetime | None = None) -> dict:
    cfg = yaml.load((repo_dir / "mkdocs.yml").read_text(), Loader=yaml.BaseLoader) or {}
    files = site_files(site_dir)
    digest = hashlib.sha256()
    for rel in files:
        digest.update(rel.encode())
        digest.update((site_dir / rel).read_bytes())
    ts = (now or datetime.now(UTC)).timestamp()
    return {
        "site_name": cfg.get("site_name", ""),
        "site_description": cfg.get("site_description", ""),
        "etag": digest.hexdigest()[:32],
        "build_timestamp": int(ts * 1000),
        "files": [f for f in files if f != "techdocs_metadata.json"],
    }


def write_metadata(repo_dir: Path, site_dir: Path) -> dict:
    meta = metadata(repo_dir, site_dir)
    (site_dir / "techdocs_metadata.json").write_text(json.dumps(meta, indent=2))
    return meta


def object_keys(prefix: str, site_dir: Path) -> list[tuple[Path, str]]:
    return [(site_dir / rel, f"{prefix}/{rel}") for rel in site_files(site_dir)]


def publish(catalog_info: Path, bucket: str, endpoint: str | None = None) -> str:
    repo_dir = catalog_info.parent
    entity = docs_entity(load_entities(catalog_info))
    prefix = "/".join(entity_ref(entity))
    site_dir = repo_dir / "site"
    build(repo_dir, site_dir)
    write_metadata(repo_dir, site_dir)

    import boto3  # only needed when publishing

    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint or os.environ["TECHDOCS_S3_ENDPOINT"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )
    for path, key in object_keys(prefix, site_dir):
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": ctype})
    return prefix
