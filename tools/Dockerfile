# wayfinder-tools: the metrics exporter and the test-environment cleanup job.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd -u 10001 wayfinder
USER 10001
ENTRYPOINT ["wayfinder"]
