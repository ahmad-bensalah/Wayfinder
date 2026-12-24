# ADR 0001: Which developer portal to build on

- Status: accepted
- Date: 2026-12-24
- Deciders: platform team

## Context

Developers ask the platform team the same questions every week: who owns this
service, where are its docs, how do I get a new service or a test namespace.
We want one entry point that answers them, filled from what already exists
(the Git host and the Kubernetes cluster), not from a wiki someone has to keep
up to date.

Constraints for this platform:

1. **Self-hosted.** Code, ownership data and docs stay on our own
   infrastructure. The Git host is a self-hosted Gitea; the cluster is ours.
2. **GitOps for every change.** Self-service actions must end in a commit or a
   merge request that Argo CD applies, not in a direct call to the cluster.
3. **Small team.** One or two platform engineers will run it next to their
   other work.
4. **Budget close to zero** for tooling licences.

## Options

**A. Backstage** (CNCF, open source, self-hosted). Software catalogue,
software templates (scaffolder), TechDocs and a plugin system, written in
TypeScript.

**B. A SaaS portal** (Port, Cortex). Hosted catalogue and scorecards, with
self-service actions that call your webhooks or CI.

**C. A light in-house portal.** A small web app that reads `catalog-info.yaml`
files from the Git host and links to CI, docs and dashboards, plus a few forms.

## Criteria

| Criterion | A. Backstage | B. SaaS (Port, Cortex) | C. In-house |
|---|---|---|---|
| Licence cost | None (Apache 2.0). | Per-seat subscription; prices are on the vendors' pages and change, so none are quoted here. | None. |
| Running cost | One Node.js service and PostgreSQL. Here: one pod with a 1.5 GiB memory limit, a 182 MB compressed image. | Nothing to run; the vendor runs it. | One small service. |
| Maintenance | Real. Backstage ships monthly releases; the app is a TypeScript monorepo to upgrade (`backstage-cli versions:bump`). This repo is on 1.58.0. | Low: the vendor upgrades. Our work is the integrations. | Everything is ours: every feature, every bug, every security fix. |
| Self-hosting, data location | Fully self-hosted. Works with no internet access to a vendor. | Data lives with the vendor. Reaching a self-hosted Gitea and a private cluster needs an agent or exposed webhooks. | Fully self-hosted. |
| Catalogue from Git and Kubernetes | Official Gitea discovery module, official Kubernetes plugin. Both used here with configuration only. | Built-in integrations for the big Git hosts; Gitea support has to be checked per vendor. | To write: parsing, relations, ownership, search. |
| Docs next to the code | TechDocs (mkdocs) built in; built in CI and served from S3 here. | Usually links out to docs. | To write. |
| Self-service actions | Scaffolder with templates in Git. The one missing action was written here: 184 lines of TypeScript plus 153 lines of tests (`wayfinder:gitea:merge-request`). | Action forms that call webhooks or pipelines; the logic still lives in our CI. | To write: forms, validation, audit, retries. |
| Plugins | Large open-source plugin directory; anything else is a TypeScript package. | Vendor features and its integration catalogue. | None. |
| Lock-in | Low: entities are YAML files in our repos (`catalog-info.yaml`). | Medium: catalogue model and scorecards live in the vendor's format. | None, but the knowledge sits with whoever wrote it. |
| Time to a first useful version | Days: `create-app`, the Gitea and Kubernetes modules, TechDocs on S3 and two templates are mostly configuration. | Hours to days for the catalogue; actions need CI work either way. | Weeks to reach what A gives out of the box. |

## Decision

**We build on Backstage (option A).**

The deciding criteria are self-hosting and the GitOps flow. Backstage runs next
to our self-hosted Gitea and cluster with official modules for both, its
templates live in Git, and its one missing piece for our flow (open a merge
request on Gitea) was a small, tested scaffolder action. A SaaS portal would
need an outbound agent into our network and a subscription, for a catalogue we
can fill with YAML files we already own. An in-house portal would cost us the
catalogue model, docs and scaffolder that Backstage already has, and leave a
small team maintaining all of it.

## Consequences

- We accept the upgrade work: a monthly `backstage-cli versions:bump`, CI
  (`yarn tsc`, `yarn test`, `yarn build:backend`) must stay green on it.
- The app needs TypeScript skills on the platform team.
- Ownership data lives in `catalog-info.yaml` in each repo; the catalogue
  coverage metric (`wayfinder_catalog_coverage_ratio`) tells us which repos
  are missing one.
- We revisit this if the platform team cannot keep up with upgrades for two
  releases in a row, or if the company moves its Git hosting to a SaaS host,
  which would weaken the self-hosting argument.
