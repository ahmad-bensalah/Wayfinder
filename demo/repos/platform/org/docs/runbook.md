# Platform runbook

| Symptom | Look at |
|---|---|
| A new repo does not appear in the catalogue | Its `catalog-info.yaml` at the repo root, and the catalogue logs (`kubectl -n wayfinder logs deploy/wayfinder-portal`). |
| Docs say "not found" | The repo's `techdocs` (or `ci` / docs) pipeline in Gitea; it publishes to the `techdocs` bucket in MinIO. |
| A service file was merged but nothing runs | The `services` ApplicationSet and the Application `<service>-<env>` in Argo CD. |
| A test environment outlived its TTL | The `env-cleanup` CronJob in namespace `wayfinder`. |
