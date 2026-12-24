"""Minimal in-cluster Kubernetes API access (service account token)."""

from __future__ import annotations

import os
from pathlib import Path

from .http import Client

SA = Path("/var/run/secrets/kubernetes.io/serviceaccount")


def in_cluster() -> Client:
    host = os.environ.get("KUBERNETES_SERVICE_HOST", "kubernetes.default.svc")
    port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
    token = (SA / "token").read_text().strip()
    return Client.bearer(f"https://{host}:{port}", token, ca_file=str(SA / "ca.crt"))


class Kube:
    def __init__(self, client: Client):
        self.c = client

    def namespaces(self, label_selector: str = "") -> list[dict]:
        q = f"?labelSelector={label_selector}" if label_selector else ""
        return self.c.get(f"/api/v1/namespaces{q}")["items"]

    def delete_namespace(self, name: str) -> None:
        self.c.request("DELETE", f"/api/v1/namespaces/{name}", ok=(200, 202, 404))

    def deployments(self) -> list[dict]:
        return self.c.get("/apis/apps/v1/deployments")["items"]
