<p align="center">
  <img src="assets/logo.svg" alt="Wayfinder logo: a compass on an indigo tile, its orange needle pointing the way" width="168">
</p>

<h1 align="center">Wayfinder</h1>

<p align="center">
  An internal developer portal on Backstage, running on one Kind cluster:<br>
  catalogue, docs and self-service templates, delivered by Gitea and Argo CD.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/backstage-1.58-9BF0E1?logo=backstage&logoColor=white" alt="Backstage 1.58">
  <img src="https://img.shields.io/badge/typescript-5-3178C6?logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/argo%20cd-2.13-EF7B4D?logo=argo&logoColor=white" alt="Argo CD 2.13">
  <img src="https://img.shields.io/badge/gitea-1.22-609926?logo=gitea&logoColor=white" alt="Gitea 1.22">
  <img src="https://img.shields.io/badge/opentofu-azure-FFDA18?logo=opentofu&logoColor=black" alt="OpenTofu on Azure">
  <a href="https://github.com/ahmad-bensalah/Wayfinder/actions/workflows/ci.yml"><img src="https://github.com/ahmad-bensalah/Wayfinder/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="MIT license"></a>
</p>

<p align="center">
  <a href="#a-new-service-before-the-coffee-cools">Scenario</a>
  ·
  <a href="#architecture">Architecture</a>
  ·
  <a href="#two-templates">Templates</a>
  ·
  <a href="#measured-on-a-real-run">Results</a>
  ·
  <a href="#local-setup">Local setup</a>
  ·
  <a href="#limits">Limits</a>
</p>

<br>

A team needs a new service. Someone opens a ticket, someone else creates a
repo, copies a pipeline from an older project, writes a Helm chart, asks for
a namespace and forgets the docs. A month later nobody knows who owns it.
Wayfinder puts one portal in front of that work. Every service, team, API and
doc is in one catalogue read from Git, and two forms turn a request into a
commit: a new service with its pipeline, chart, docs and owner, or a test
environment that deletes itself when its time is up.

## A new service before the coffee cools

<p align="center">
  <img src="assets/scenario.gif" alt="Three panels. Lina, on the payments team, needs a new pricing-api; usually that means a ticket and a wait. Lina opens Wayfinder and fills one form: name pricing-api, team Payments. 47.3 seconds later pricing-api runs in payments-dev, with a green CI pipeline, published docs and payments-team as owner." width="900">
</p>

The names come from the demo. Lina Haddad is a user of the `payments-team`
group in [`demo/repos/platform/org/org.yaml`](demo/repos/platform/org/org.yaml),
and `pricing-api` is the service `make demo` creates with the
**Create a new Python service** template. The 47.3 seconds come from
[`reports/demo-run.json`](reports/demo-run.json): template start to the
Deployment being Available in `payments-dev`.

## Architecture

<p align="center">
  <img src="assets/architecture.gif" alt="Animated diagram, How Wayfinder Turns a Form into a Running Service: developers ask the portal; Git, CI and Argo CD make the change, and the portal shows what runs." width="900">
</p>

Everything runs on one machine. Kind runs the cluster; Gitea and its Actions
runner run as two Docker containers on the same Docker network, so the
cluster and the browser reach Gitea by one name, `gitea.127.0.0.1.nip.io`.

1. **Portal.** Backstage 1.58 with PostgreSQL, in namespace `wayfinder`. The
   Gitea discovery module reads `catalog-info.yaml` from every repo of the
   `platform`, `payments` and `discovery` groups every 30 seconds. The
   Kubernetes plugin lists pods and Deployments by the label
   `backstage.io/kubernetes-id`.
2. **Code.** Gitea 1.22 holds the service repos, the GitOps repo
   `platform/gitops`, the templates and the container registry. Its theme
   copies GitLab's colours and words (Merge Requests, Groups).
3. **CI.** Gitea Actions jobs run in one prebuilt image (`ci-image/`) with
   ruff, pytest, mkdocs, the Docker CLI and `crane`.
4. **GitOps.** Argo CD 2.13 syncs an app of apps from `platform/gitops`. Two
   ApplicationSets turn files into Applications:
   `services/<service>/<env>.yaml` into a Deployment in `<team>-<env>`, and
   `environments/<name>.yaml` into a namespace with a quota.
5. **Docs.** Each repo's pipeline builds its `docs/` with mkdocs and uploads
   the site to the `techdocs` bucket in MinIO. The portal reads it from there
   and never builds docs itself.
6. **Metrics.** An exporter asks Backstage, Gitea and Kubernetes for the
   adoption numbers; Prometheus scrapes it and Grafana shows them.

**No step changes the cluster by hand: a form makes a commit or a merge
request, and Argo CD applies it.** The one exception is the cleanup job,
and even it removes a file from Git first.

## The catalogue

| Kind | In the demo |
|---|---|
| Groups | `engineering`, with `payments-team`, `discovery-team` and `platform-team` |
| Users | 5, each in one team |
| Domain, Systems | `commerce`; `checkout`, `product-discovery`, `wayfinder` |
| Components | `payments-api`, `ledger-worker`, `search-api`, `catalog-web`, `recommendations`, `fraud-rules`, `wayfinder-portal`, and every service a template creates |
| Not in the catalogue | `payments/settlement-scripts` and `discovery/legacy-indexer`: repos with no `catalog-info.yaml` |
| APIs | `payments-api` and `search-api` (OpenAPI), with providers and consumers |

Each service links to its Gitea repo and its CI runs, has an owner, a
lifecycle and a `techdocs-ref`, and its pods show on the Kubernetes tab. A
repo joins the catalogue when it has a `catalog-info.yaml` at its root;
there is no register step. `wayfinder catalog-check` fails a pipeline when
an entity has no owner, type, lifecycle or docs reference.

The demo is not perfect on purpose. Two legacy repos have no
`catalog-info.yaml`, and `fraud-rules` is catalogued but has no docs yet.
A real organisation starts with gaps like these, and the adoption dashboard
exists to show them.

## Two templates

| Template | What it makes | What happens next |
|---|---|---|
| **Create a new Python service** | A Gitea repo in the team's group: a small HTTP service, tests, a Dockerfile, a Helm chart, `catalog-info.yaml`, `docs/` and two pipelines. | `ci.yml` runs lint, test, build and push, then commits `services/<name>/dev.yaml` to the GitOps repo; Argo CD deploys it to `<team>-dev`. A `v*` tag runs `promote.yml`, which copies the same image tag to `staging.yaml`. |
| **Request a test environment** | A merge request on `platform/gitops` adding `environments/<name>.yaml`: team, size (`small` or `medium`), lifetime and reason. | Once merged, Argo CD creates `env-<name>` with a ResourceQuota, a LimitRange and the label `wayfinder.io/ttl-minutes`. |

Gitea's scaffolder module only creates repos, so the merge request is a
custom action, `wayfinder:gitea:merge-request`
([`giteaMergeRequest.ts`](backstage/packages/backend/src/modules/giteaMergeRequest.ts),
with 6 Jest tests). It commits the rendered files to a new branch through
Gitea's contents API and opens the pull request in one call each.

### When an environment expires

The `env-cleanup` CronJob runs every 5 minutes. An environment expires at
its namespace's creation time plus `wayfinder.io/ttl-minutes`. For each
expired one the job deletes `environments/<name>.yaml` from the GitOps repo,
and Argo CD then deletes the Application and prunes the namespace. The job
deletes a namespace itself only when there is no file to remove. An earlier
version deleted both at once; Argo CD's self-heal then kept retrying a sync
into the dying namespace and the Application never went away.

## Adoption metrics

The exporter (`wayfinder exporter`, port 9102) computes these on every
scrape:

| Metric | Source |
|---|---|
| `wayfinder_catalog_coverage_ratio` | Gitea repos of the team groups that have a catalogue entity |
| `wayfinder_docs_coverage_ratio` | Components with a `techdocs-ref` whose site is in the bucket |
| `wayfinder_template_runs{template,status}` | Scaffolder tasks |
| `wayfinder_service_lead_time_seconds{service}` | Scaffolder task start to the service's `<team>-dev` Deployment becoming Available |

The Grafana dashboard **Wayfinder adoption** shows them, with coverage over
time. After the `make demo` below it read 78 % catalogue coverage (7 of 9
team repos), 88 % docs coverage (7 of 8 components), 2 template runs and
45.0 s to create `pricing-api`.

## Measured on a real run

All numbers come from one run on 24 December 2026, on a laptop: `make down`, then
`make up` from zero, then `make demo`. The Docker build cache and the base
images were already on the host; the Kind node pulled every cluster image
again.

| Step | Time |
|---|---|
| `make up`: cluster, Gitea, images, Argo CD, platform, 6 TechDocs pipelines green | 449 s |
| **Python service**: scaffolder task done, repo pushed | 2.0 s |
| CI green (lint, test, build, push, deploy-dev, docs) | 32.1 s |
| **Running in `payments-dev`** | **47.3 s** |
| Tag `v0.1.0` to running in `payments-staging` | 40.5 s |
| **Test environment**: merge request opened | 2.0 s |
| Merged, and the namespace exists with its quota | 36.0 s |
| Namespace gone again, with a 5 minute TTL | 365.7 s |
| `make demo` in total | 454 s |

Times count from the start of each template run, except promotion, which
counts from the tag. They are polled every 2 to 10 seconds, so each can be
up to one poll late. Earlier clean `make up` runs the same
day took 367 s, 429 s and 464 s. The exporter, which reads
the Kubernetes timestamps, gave 45.0 s for the same service.
[`reports/demo-run.json`](reports/demo-run.json) has the raw values.

**Disk.** `make storage` measured 11 GB with everything running:

| What | Size |
|---|---|
| Kind node /var (cluster images, PVs) | 5.6GB |
| volume wayfinder-gitea (repos, registry) | 47MB |
| volume wayfinder-runner (runner state) | 468B |
| image wayfinder-backstage:local | 1006MB |
| image wayfinder-tools:local | 189MB |
| image wayfinder-ci:local | 814MB |
| image gitea/gitea:1.22.6-rootless | 218MB |
| image gitea/act_runner:0.2.11 | 59MB |
| image kindest/node:v1.31.0 | 1.4GB |
| backstage/node_modules (build only) | 1.3GB |
| backstage/packages/backend/dist (build only) | 16MB |
| tools/.venv (build only) | 34MB |
| **total** | **11GB** |

That is more than the 5 GB first estimated. Most of it is the Kind node:
containerd keeps both the compressed layers and the unpacked snapshots of
every image the cluster pulled. `make down` removes the cluster, both
containers and both volumes; the images and `node_modules` stay until you
delete them.

## Screenshots

<table>
  <tr>
    <td width="50%"><b>Catalogue</b><br>Every component with its system, owner and lifecycle.<br><br><img src="assets/screenshots/catalogue.png" alt="Backstage catalogue listing the components with systems and owner teams"></td>
    <td width="50%"><b>TechDocs</b><br>The docs of <code>payments-api</code>, built in CI and read from MinIO.<br><br><img src="assets/screenshots/techdocs.png" alt="TechDocs page of payments-api with owner, system and Kubernetes id"></td>
  </tr>
  <tr>
    <td><b>Scaffolder form</b><br>Create a new Python service.<br><br><img src="assets/screenshots/scaffolder.png" alt="Backstage scaffolder form: name, description and owning team"></td>
    <td><b>Argo CD</b><br>The platform, the services and the test environments as Applications.<br><br><img src="assets/screenshots/argocd.png" alt="Argo CD applications, all Synced and Healthy"></td>
  </tr>
  <tr>
    <td><b>Kubernetes tab</b><br>The pods of <code>pricing-api</code>, found by label.<br><br><img src="assets/screenshots/kubernetes.png" alt="Kubernetes tab of pricing-api showing two pods with no errors"></td>
    <td><b>Grafana</b><br>The adoption dashboard after the demo.<br><br><img src="assets/screenshots/grafana.png" alt="Grafana dashboard with catalogue coverage, docs coverage, templates run and time to create a service"></td>
  </tr>
  <tr>
    <td><b>Gitea</b><br>The new repo's pipelines, with the GitLab-style theme.<br><br><img src="assets/screenshots/gitea.png" alt="Gitea Actions page of payments/pricing-api with green ci and promote runs"></td>
    <td><b>Merge request</b><br>The file the test environment form adds to <code>platform/gitops</code>.<br><br><img src="assets/screenshots/merge-request.png" alt="Gitea merge request on platform/gitops adding environments/demo file with team, size and ttlMinutes"></td>
  </tr>
</table>

To take them again on a running demo:
`uv run --no-project --with playwright python assets/src/screenshots.py`
(set `CHROME_PATH` to use a Chrome you already have).

## Local setup

You need Docker, `kind`, `kubectl`, `helm`, `uv`, `git` and Node 24
(Backstage 1.58 refuses older versions), and 11 GB of disk. During
`make demo`, `docker stats` showed 2.2 GiB of memory for the Kind node,
178 MiB for Gitea and 24 MiB for the runner, plus each CI job's container
while it runs.

```bash
git clone https://github.com/ahmad-bensalah/Wayfinder.git
cd Wayfinder
make up      # cluster, Gitea, images, Argo CD, the platform and the demo repos
make demo    # runs both templates end to end, writes reports/demo-run.json
make down    # deletes the cluster, Gitea, the runner and their volumes
```

| Service | URL |
|---|---|
| Wayfinder (Backstage), guest sign-in | http://localhost:7007 |
| Gitea, user `wayfinder-admin`, password in `.wayfinder/gitea-admin-password` | http://gitea.127.0.0.1.nip.io:3001 |
| Argo CD, read-only without login | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

`gitea.127.0.0.1.nip.io` is a public wildcard DNS name for 127.0.0.1. Inside
the cluster, CoreDNS and the node's `/etc/hosts` point the same name at the
Gitea container, so a clone URL means the same thing everywhere.

<details>
<summary>What <code>make up</code> does, step by step</summary>

1. `kind create cluster` with host ports 7007, 8080, 3000, 9090 and 9000.
2. Starts Gitea with the theme, creates the admin user and an API token,
   registers the Actions runner.
3. Wires the cluster to Gitea: CoreDNS hosts entry, node `/etc/hosts`,
   containerd registry config for plain HTTP.
4. Builds `wayfinder-backstage`, `wayfinder-tools` and `wayfinder-ci`, and
   loads the first two into Kind.
5. Generates every secret once into `.wayfinder/` (gitignored) and creates
   the Kubernetes secrets.
6. Pushes the groups, `platform/gitops` and `platform/templates` to Gitea,
   installs Argo CD and applies the root Application.
7. Waits for `minio`, `wayfinder-portal`, `metrics` and `env-cleanup` to be
   Synced and Healthy, then pushes the repos with docs and waits for their
   TechDocs pipelines.

</details>

## Configuration

The demo needs no configuration: secrets are generated on first run into
`.wayfinder/`, and `make down` does not delete them. The values people change
live in [`scripts/lib.sh`](scripts/lib.sh):

| Variable | Purpose |
|---|---|
| `CLUSTER` | Kind cluster name (`wayfinder`) |
| `GITEA_HOST`, `GITEA_PORT` | Name and port Gitea answers on, inside and outside the cluster |
| `GITEA_IMAGE`, `RUNNER_IMAGE`, `ARGOCD_VERSION` | Pinned versions |

**Never commit `.wayfinder/` or a `.env`.** Both are in `.gitignore`.

## Azure (OpenTofu)

[`infra/azure/`](infra/azure/) describes the same platform for Azure for
Students: a resource group, a VNet, an NSG that only opens SSH and the
Kubernetes API to `allowed_cidr` (it refuses `0.0.0.0/0`), a static public
IP and one Ubuntu 24.04 `Standard_B1s` VM. cloud-init adds swap, installs
k3s and Argo CD.

**Planned, never applied.** On 24 December 2026, `tofu plan` ran against a
real Azure for Students subscription and returned `Plan: 8 to add, 0 to
change, 0 to destroy`: the resource group, VNet, subnet, NSG and its
association, public IP, NIC and the `Standard_B1s` VM. The plan used a
throwaway SSH key and a documentation address range for `allowed_cidr`.
No `tofu apply` was run, so nothing was created and nothing was billed.
CI runs `tofu validate` and `tofu test`, which plans three cases against a
mocked azurerm provider and needs no credentials.

One `Standard_B1s` (1 vCPU, 1 GiB) is enough for k3s and Argo CD, not for
the whole Wayfinder stack, which used 2.2 GiB on Kind; `vm_size` can be
raised to a billed size.

```bash
cd infra/azure
cp terraform.tfvars.example terraform.tfvars   # subscription, SSH key, your IP
tofu init && tofu plan
```

## Verification

```bash
make test    # pytest for tools/, Jest for Backstage, the rendered template's own checks
make lint    # ruff, tsc, Backstage lint, helm lint, tofu fmt
```

None of these need the cluster. GitHub Actions
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every push:

| Job | Checks |
|---|---|
| `python` | ruff and 32 pytest tests for `tools/` |
| `backstage` | `yarn install --immutable`, `tsc`, lint, 7 Jest tests, backend build |
| `skeleton` | renders the Python service template and runs its own lint, tests, `helm lint` and catalogue check |
| `charts` | `helm lint --strict` and `helm template` for 6 charts, a YAML check of `gitops/` |
| `opentofu` | `tofu fmt`, `validate`, and `tofu test`: 3 plan runs against a mocked azurerm provider |
| `techdocs` | builds the 6 doc sites and publishes them to a MinIO container, then checks the bucket |

## Layout

| Path | Contents |
|---|---|
| [`backstage/`](backstage/) | The Backstage app; the custom action is in `packages/backend/src/modules/` |
| [`templates/`](templates/) | The two Scaffolder templates and their skeletons |
| [`charts/`](charts/) | Helm charts: portal, MinIO, metrics, env-cleanup, test environment, demo service |
| [`gitops/`](gitops/) | What `platform/gitops` starts with: root app, apps, ApplicationSets |
| [`argocd/`](argocd/) | Argo CD install (kustomize over the upstream manifest) |
| [`tools/`](tools/) | The `wayfinder` CLI: seed, catalogue check, TechDocs publish, cleanup, exporter, demo |
| [`demo/repos/`](demo/repos/) | The demo groups, services and org data pushed to Gitea |
| [`gitea/`](gitea/) | Theme, wording and runner config |
| [`ci-image/`](ci-image/) | The image every Gitea Actions job runs in |
| [`infra/azure/`](infra/azure/) | OpenTofu module for Azure |
| [`docs/adr/`](docs/adr/) | [ADR 0001](docs/adr/0001-developer-portal-choice.md): Backstage vs SaaS vs in-house |
| [`scripts/`](scripts/), [`Makefile`](Makefile) | `make up`, `demo`, `down`, `storage`, `test` |

## Why Backstage

[ADR 0001](docs/adr/0001-developer-portal-choice.md) compares Backstage, a
SaaS portal (Port, Cortex) and a small in-house portal on licence cost,
running cost, maintenance, self-hosting, Git and Kubernetes integration,
docs, self-service actions, plugins, lock-in and time to a first version.
It picks Backstage: it is self-hosted, it had official Gitea and Kubernetes
modules, and the one missing piece was a 184-line action. Its cost is the
upgrade work of a TypeScript monorepo with monthly releases.

## Built with

Backstage 1.58.0 (Node 24, TypeScript), PostgreSQL 16, Gitea 1.22.6 with
act_runner 0.2.11, Argo CD v2.13.2, Kind v0.33.0 with Kubernetes v1.31.0,
Helm 3, MinIO, mkdocs with mkdocs-techdocs-core, Prometheus v3.16.0, Grafana
13.4.1, Python 3.12 with uv, and OpenTofu 1.13.13 with azurerm 4.

## Limits

- **Local only.** One Kind node, no TLS, guest sign-in
  (`dangerouslyAllowOutsideDevelopment`) and anonymous read-only Argo CD.
  Nothing here is hardened for a shared network.
- **One shared token.** Pipelines, the portal and the exporter use the Gitea
  admin's token, stored as organisation secrets. A real setup would use a bot
  user per purpose with the smallest scopes.
- **Demo services are stubs.** The five demo services run
  `traefik/whoami`; their catalogue entries, docs and pipelines are real.
  Only template-created services run their own code.
- **Merges are done by the demo.** `make demo` merges the test environment
  request as the admin. There is no review rule or CODEOWNERS on the GitOps
  repo.
- **Images go through `crane`.** Docker 29 with the containerd image store
  refused to push to an HTTP registry, so pipelines `docker save` the image
  and push it with `crane --insecure`.
- **Gitea 1.22 has no API for Actions runs**, so scripts read the commit
  statuses each job reports instead.
- **Metrics are computed on each scrape**, from what exists now. Template runs
  and lead times live as long as Backstage's task table, and Prometheus keeps
  its data on an emptyDir.
- **Azure was planned, not applied.** The module has never created a VM,
  so cloud-init, k3s and Argo CD on Azure are untested.
- **The numbers above are one run on one laptop**, not a benchmark.

## License

[MIT](LICENSE).
