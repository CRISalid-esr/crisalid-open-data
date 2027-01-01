FROM python:3.14-slim AS build

WORKDIR /src
RUN python -m venv /venv
COPY pyproject.toml README.md ./
COPY app ./app
RUN /venv/bin/pip install --no-cache-dir .


FROM python:3.14-slim

COPY --from=build /venv /venv

ENV PATH=/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HEALTH_PORT=8080

# Empty: `python -m` looks for modules in the current directory first
WORKDIR /work

# Numeric, so that Kubernetes can check that it is not root
USER 10001:10001

# Without a shell, so that Python receives SIGTERM. No HEALTHCHECK: `rebuild` has no health
# endpoint, see the README
CMD ["python", "-m", "app.cli", "listen"]
