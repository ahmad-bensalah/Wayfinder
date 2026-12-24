# Delivery

Every push to `main` runs `.gitea/workflows/ci.yml`:

1. **lint**: `ruff check` and `ruff format --check`.
2. **test**: `pytest`.
3. **build**: builds the image and pushes it to the Gitea registry, tagged with the commit.
4. **deploy-dev**: writes `services/${{ values.name }}/dev.yaml` in `platform/gitops`;
   Argo CD deploys it to `${{ values.team }}-dev`.
5. **docs**: builds these pages and publishes them to MinIO for Wayfinder.

To promote the image running in dev to staging, push a tag:

```bash
git tag v0.1.0 && git push origin v0.1.0
```

`.gitea/workflows/promote.yml` copies the dev image to `services/${{ values.name }}/staging.yaml`,
so staging runs the exact artifact that was tested in dev.
