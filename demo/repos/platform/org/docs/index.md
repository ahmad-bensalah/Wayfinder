# Using Wayfinder

Wayfinder is the one place to find a service, its owner, its docs and its pods,
and to ask the platform for something new.

## Find things

- **Catalogue**: every repo in the `payments` and `discovery` groups that has a
  `catalog-info.yaml` shows up here within about 30 seconds of a push.
- **Docs**: each service's `docs/` folder, built by its CI pipeline.
- **Kubernetes** tab: pods and deployments labelled
  `backstage.io/kubernetes-id: <service>`.

## Ask for things

| Template | What happens |
|---|---|
| Create a new Python service | A repo in your group with CI, a Helm chart and docs. The first pipeline deploys it to `<team>-dev`. A `v*` tag promotes the same image to `<team>-staging`. |
| Request a test environment | A merge request on `platform/gitops`. When the platform team merges it, Argo CD creates `env-<name>` with a quota. It is deleted when its lifetime ends. |
