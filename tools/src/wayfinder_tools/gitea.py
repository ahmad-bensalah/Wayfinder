"""Gitea API calls and git sync used by `make up` and the cleanup job."""

from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from .http import Client, HttpError


@dataclass
class Gitea:
    url: str  # e.g. http://gitea.127.0.0.1.nip.io:3001
    user: str
    token: str

    @property
    def api(self) -> Client:
        return Client.basic(self.url.rstrip("/") + "/api/v1", self.user, self.token)

    # --- groups and repos -------------------------------------------------
    def ensure_org(self, name: str, description: str = "") -> bool:
        """Create a public organisation (a "group" in the theme). True if created."""
        try:
            self.api.post(
                "/orgs", {"username": name, "visibility": "public", "description": description}
            )
            return True
        except HttpError as e:
            if e.status == 422:  # already exists
                return False
            raise

    def ensure_repo(self, org: str, name: str, description: str = "") -> bool:
        try:
            self.api.post(
                f"/orgs/{org}/repos",
                {
                    "name": name,
                    "description": description,
                    "default_branch": "main",
                    "private": False,
                    "auto_init": False,
                },
            )
            return True
        except HttpError as e:
            if e.status == 409:
                return False
            raise

    def set_org_secret(self, org: str, name: str, value: str) -> None:
        self.api.request("PUT", f"/orgs/{org}/actions/secrets/{name}", {"data": value})

    def list_org_repos(self, org: str) -> list[dict]:
        repos, page = [], 1
        while True:
            batch = self.api.get(f"/orgs/{org}/repos?limit=50&page={page}") or []
            repos += batch
            if len(batch) < 50:
                return repos
            page += 1

    def file_exists(self, org: str, repo: str, path: str, ref: str = "main") -> bool:
        status, _ = self.api.request(
            "GET", f"/repos/{org}/{repo}/contents/{quote(path)}?ref={ref}", ok=(200, 404)
        )
        return status == 200

    def delete_file(self, org: str, repo: str, path: str, message: str) -> bool:
        """Delete one file on main. False if it was already gone."""
        status, meta = self.api.request(
            "GET", f"/repos/{org}/{repo}/contents/{quote(path)}?ref=main", ok=(200, 404)
        )
        if status == 404:
            return False
        self.api.request(
            "DELETE",
            f"/repos/{org}/{repo}/contents/{quote(path)}",
            {"sha": meta["sha"], "message": message, "branch": "main"},
        )
        return True

    def read_file(self, org: str, repo: str, path: str, ref: str = "main") -> str | None:
        status, meta = self.api.request(
            "GET", f"/repos/{org}/{repo}/contents/{quote(path)}?ref={ref}", ok=(200, 404)
        )
        return base64.b64decode(meta["content"]).decode() if status == 200 else None

    def put_file(self, org: str, repo: str, path: str, content: str, message: str) -> None:
        status, meta = self.api.request(
            "GET", f"/repos/{org}/{repo}/contents/{quote(path)}?ref=main", ok=(200, 404)
        )
        body = {
            "content": base64.b64encode(content.encode()).decode(),
            "message": message,
            "branch": "main",
        }
        if status == 200:
            body["sha"] = meta["sha"]
            self.api.request("PUT", f"/repos/{org}/{repo}/contents/{quote(path)}", body)
        else:
            self.api.post(f"/repos/{org}/{repo}/contents/{quote(path)}", body)

    # --- git --------------------------------------------------------------
    def clone_url(self, org: str, repo: str) -> str:
        parts = urlsplit(self.url)
        netloc = f"{quote(self.user)}:{quote(self.token)}@{parts.netloc}"
        return urlunsplit((parts.scheme, netloc, f"/{org}/{repo}.git", "", ""))

    def sync_repo(self, org: str, repo: str, sources: list[tuple[Path, str]], message: str) -> bool:
        """Make the repo's main branch hold exactly `sources` (dir -> path in repo).

        Clones the repo, replaces its tree, commits only if something changed and
        pushes. Returns True when a commit was pushed.
        """
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / repo
            git = ["git", "-c", "user.name=Wayfinder seed", "-c", "user.email=seed@wayfinder.test"]
            url = self.clone_url(org, repo)
            subprocess.run(["git", "clone", "-q", url, str(work)], check=True, capture_output=True)
            subprocess.run(git + ["checkout", "-q", "-B", "main"], cwd=work, check=True)
            for child in work.iterdir():
                if child.name != ".git":
                    shutil.rmtree(child) if child.is_dir() else child.unlink()
            for src, dest in sources:
                target = work / dest if dest else work
                shutil.copytree(
                    src,
                    target,
                    dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "site", ".terraform"),
                )
            subprocess.run(git + ["add", "-A"], cwd=work, check=True)
            changed = subprocess.run(git + ["diff", "--cached", "--quiet"], cwd=work).returncode
            if not changed:
                return False
            subprocess.run(git + ["commit", "-q", "-m", message], cwd=work, check=True)
            subprocess.run(
                git + ["push", "-q", "origin", "main"], cwd=work, check=True, capture_output=True
            )
            return True
