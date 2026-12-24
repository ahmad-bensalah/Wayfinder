# Job image for the Gitea Actions runner: Python, Node (for actions/checkout),
# git, the docker CLI (builds use the host daemon), crane (pushes to Gitea's
# plain-HTTP registry without changing the host daemon config) and the wayfinder tools with
# the TechDocs extras (mkdocs, techdocs-core, boto3).
FROM python:3.12-slim
ARG NODE_VERSION=20.18.1
ARG DOCKER_VERSION=27.4.1
ARG CRANE_VERSION=0.22.1
RUN apt-get update && apt-get install -y --no-install-recommends git curl ca-certificates xz-utils \
 && curl -fsSL https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz \
    | tar -xJ -C /usr/local --strip-components=1 --exclude='*/include' --exclude='*/share' \
 && curl -fsSL https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_VERSION}.tgz \
    | tar -xz -C /usr/local/bin --strip-components=1 docker/docker \
 && curl -fsSL https://github.com/google/go-containerregistry/releases/download/v${CRANE_VERSION}/go-containerregistry_Linux_x86_64.tar.gz \
    | tar -xz -C /usr/local/bin crane \
 && apt-get purge -y xz-utils && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
COPY tools /src/tools
RUN pip install --no-cache-dir "/src/tools[techdocs]" ruff==0.8.4 pytest==8.3.4 && rm -rf /src
