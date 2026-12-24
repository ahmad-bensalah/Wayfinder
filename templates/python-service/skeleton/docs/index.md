# ${{ values.name }}

${{ values.description }}

Owned by `${{ values.owner }}`. Created from the Wayfinder template
"Create a new Python service".

## Run it locally

```bash
python -m app.main          # serves on :8080
curl localhost:8080/healthz
```

## Test

```bash
ruff check . && pytest -q
```
