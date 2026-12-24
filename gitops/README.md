# platform/gitops

Desired state of the Wayfinder cluster. Argo CD syncs this repo; nobody runs
`kubectl apply` by hand.

| Path | Synced as |
|---|---|
| `bootstrap/root.yaml` | The root Application (app of apps). Applied once by `make up`. |
| `apps/` | One Argo CD Application per platform component, plus two ApplicationSets. |
| `services/<service>/<env>.yaml` | One file per service and environment -> Application `<service>-<env>` in namespace `<team>-<env>`. CI pipelines write these files. |
| `environments/<name>.yaml` | One file per test environment -> namespace `env-<name>` with a quota and a TTL. Added by merge requests from the "Request a test environment" template, removed by the cleanup job. |
| `charts/` | The Helm charts the Applications install. |
