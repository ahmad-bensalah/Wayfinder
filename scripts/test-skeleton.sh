#!/usr/bin/env bash
# Render the "Create a new Python service" skeleton the way the scaffolder does
# (nunjucks ${{ values.x }}), then lint, test and helm-lint the result.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)/demo-svc"
python3 - "$ROOT/templates/python-service/skeleton" "$OUT" <<'PY'
import re, shutil, sys
from pathlib import Path
src, out = Path(sys.argv[1]), Path(sys.argv[2])
values = {"name": "demo-svc", "description": "Skeleton test", "team": "payments",
          "owner": "group:default/payments-team", "giteaUrl": "http://gitea.127.0.0.1.nip.io:3001"}
for f in src.rglob("*"):
    if not f.is_file():
        continue
    rel = f.relative_to(src)
    dest = out / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    text = f.read_text()
    if not rel.as_posix().startswith(".gitea/workflows/"):
        text = re.sub(r"\{% raw %\}|\{% endraw %\}", "", text)
        text = re.sub(r"\$\{\{\s*values\.(\w+)\s*\}\}", lambda m: values[m.group(1)], text)
    dest.write_text(text)
PY
cd "$OUT"
grep -rn 'values\.' --include='*.py' --include='*.yaml' --include='*.toml' --include='*.md' . \
  && { echo "unrendered placeholder"; exit 1; } || true
uvx --quiet ruff check . && uvx --quiet ruff format --check .
uvx --quiet --with pytest pytest -q
helm lint --quiet chart --set image=example/demo-svc:1
helm template t chart --set image=example/demo-svc:1 | grep -q 'backstage.io/kubernetes-id: demo-svc'
(cd "$ROOT/tools" && uv run --quiet wayfinder catalog-check "$OUT/catalog-info.yaml")
echo "skeleton ok: $OUT"
