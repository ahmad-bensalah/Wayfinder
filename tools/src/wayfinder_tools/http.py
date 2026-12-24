"""A small JSON-over-HTTP helper on the standard library, so the tools image stays small."""

from __future__ import annotations

import base64
import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any


class HttpError(RuntimeError):
    def __init__(self, method: str, url: str, status: int, body: str):
        super().__init__(f"{method} {url} -> {status}: {body[:300]}")
        self.status = status
        self.body = body


@dataclass
class Client:
    base_url: str
    headers: dict[str, str] = field(default_factory=dict)
    ca_file: str | None = None
    timeout: float = 20.0

    @classmethod
    def basic(cls, base_url: str, user: str, password: str, **kw: Any) -> Client:
        tok = base64.b64encode(f"{user}:{password}".encode()).decode()
        return cls(base_url, {"Authorization": f"Basic {tok}"}, **kw)

    @classmethod
    def bearer(cls, base_url: str, token: str, **kw: Any) -> Client:
        return cls(base_url, {"Authorization": f"Bearer {token}"}, **kw)

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        ok: tuple[int, ...] = (200, 201, 204),
    ) -> tuple[int, Any]:
        url = path if path.startswith("http") else self.base_url.rstrip("/") + path
        data = None
        headers = {"Accept": "application/json", **self.headers}
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        ctx = ssl.create_default_context(cafile=self.ca_file) if self.ca_file else None
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=ctx) as resp:
                status, raw = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        text = raw.decode() if raw else ""
        if status not in ok:
            raise HttpError(method, url, status, text)
        try:
            return status, json.loads(text) if text else None
        except json.JSONDecodeError:
            return status, text

    def get(self, path: str, ok: tuple[int, ...] = (200,)) -> Any:
        return self.request("GET", path, ok=ok)[1]

    def post(self, path: str, body: Any = None, ok: tuple[int, ...] = (200, 201, 204)) -> Any:
        return self.request("POST", path, body, ok=ok)[1]
