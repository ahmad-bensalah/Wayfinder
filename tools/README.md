# wayfinder-tools

The Python side of Wayfinder, one `wayfinder` command:

| Command | What it does |
|---|---|
| `wayfinder seed` | Creates the Gitea groups and repos of the demo and pushes their content. |
| `wayfinder catalog-check FILE` | Checks a `catalog-info.yaml` (owner, type, lifecycle, docs annotation). |
| `wayfinder techdocs publish` | Builds a repo's TechDocs with mkdocs and uploads them to MinIO (S3). |
| `wayfinder exporter` | Serves the adoption metrics for Prometheus. |
| `wayfinder cleanup` | Deletes expired test environments (GitOps file first, then the namespace). |
| `wayfinder demo` | Runs both software templates end to end and writes `reports/demo-run.json`. |

Tests: `uv run pytest`. Lint: `uv run ruff check . && uv run ruff format --check .`
