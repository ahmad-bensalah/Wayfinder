# Wayfinder: an internal developer portal on Backstage, Gitea, Argo CD and Kind.
SHELL := /bin/bash
.DEFAULT_GOAL := help

NODE_BIN ?= $(firstword $(wildcard $(HOME)/.local/node24/bin) $(dir $(shell command -v node)))
export PATH := $(NODE_BIN):$(HOME)/.local/bin:$(PATH)
YARN := node $(CURDIR)/backstage/.yarn/releases/yarn-4.13.0.cjs

.PHONY: help
help: ## List the targets
	@grep -hE '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[1m%-16s\033[0m %s\n", $$1, $$2}'

## ---- the demo ----------------------------------------------------------

.PHONY: up
up: preflight cluster gitea images platform urls ## Create the whole demo on Kind from zero

.PHONY: demo
demo: ## Run both software templates end to end (writes reports/demo-run.json)
	cd tools && PYTHONUNBUFFERED=1 GITEA_URL=http://gitea.127.0.0.1.nip.io:3001 GITEA_USERNAME=wayfinder-admin \
	  GITEA_TOKEN=$$(cat ../.wayfinder/gitea-token) \
	  WAYFINDER_METRICS_TOKEN=$$(cat ../.wayfinder/metrics-token) \
	  uv run --quiet wayfinder demo --report ../reports/demo-run.json

.PHONY: down
down: ## Delete the cluster, Gitea, the runner and their volumes
	-kind delete cluster --name wayfinder
	-docker rm -f wayfinder-runner wayfinder-gitea
	-docker volume rm wayfinder-gitea wayfinder-runner
	rm -rf .wayfinder

.PHONY: stop
stop: ## Stop everything but keep the data (start again with make up)
	-docker stop wayfinder-runner wayfinder-gitea wayfinder-control-plane

.PHONY: storage
storage: ## Print the disk used by the demo
	@bash scripts/storage.sh

## ---- steps of make up --------------------------------------------------

.PHONY: preflight
preflight:
	@for t in docker kind kubectl helm uv node git; do \
	  command -v $$t >/dev/null || { echo "missing: $$t"; exit 1; }; done
	@node -e 'process.exit(+process.versions.node.split(".")[0] >= 24 ? 0 : 1)' \
	  || { echo "Backstage needs Node 24+ (set NODE_BIN)"; exit 1; }

.PHONY: cluster
cluster:
	bash scripts/cluster-up.sh

.PHONY: gitea
gitea:
	bash scripts/gitea-up.sh
	bash scripts/wire-cluster.sh

.PHONY: images
images: backstage-image ## Build the Backstage, tools and CI images
	docker build -q -t wayfinder-tools:local tools
	docker build -q -f ci-image/Dockerfile -t wayfinder-ci:local .

.PHONY: backstage-image
backstage-image:
	cd backstage && $(YARN) install --immutable && $(YARN) tsc && $(YARN) build:backend
	docker build -q -f backstage/packages/backend/Dockerfile -t wayfinder-backstage:local backstage

.PHONY: platform
platform:
	bash scripts/platform-up.sh

.PHONY: urls
urls:
	@echo
	@echo "  Wayfinder (Backstage)  http://localhost:7007"
	@echo "  Gitea                  http://gitea.127.0.0.1.nip.io:3001  (wayfinder-admin, password in .wayfinder/gitea-admin-password)"
	@echo "  Argo CD                http://localhost:8080        (read-only without login)"
	@echo "  Grafana                http://localhost:3000"
	@echo "  Prometheus             http://localhost:9090"

## ---- checks ------------------------------------------------------------

.PHONY: test
test: test-python test-backstage test-skeleton ## Run every test

.PHONY: test-python
test-python:
	cd tools && uv run pytest -q

.PHONY: test-backstage
test-backstage:
	cd backstage && CI=1 $(YARN) test:all --passWithNoTests

.PHONY: test-skeleton
test-skeleton: ## Render the Python service template and test what it produces
	bash scripts/test-skeleton.sh

.PHONY: lint
lint: ## Lint Python, TypeScript, charts and OpenTofu
	cd tools && uv run ruff check . && uv run ruff format --check .
	cd backstage && $(YARN) tsc && $(YARN) lint:all
	for c in charts/*/; do helm lint --quiet $$c; done
	cd infra/azure && tofu fmt -check -recursive
