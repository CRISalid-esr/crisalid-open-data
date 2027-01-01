# Proposal

## Why

The service can only be run from a checkout, while the CRISalid stack deploys images pulled from Docker Hub. And once `listen` runs unattended, nothing tells an orchestrator whether it still follows the events: the process stays up while its connection to the broker is lost.

## What Changes

- Add a container image that runs `listen` by default, and `rebuild` on request. It runs without root rights and without a writable filesystem.
- Publish the image as `crisalidesr/crisalid-open-data`: development tags on each push to `dev-main`, version tags on each `v<major>.<minor>.<patch>` git tag, as the other CRISalid components do, except that pre-release tags such as `v1.2.3-rc1` publish nothing.
- Build the image and try it on each pull request, without publishing it.
- Add an optional health endpoint to `listen`, on the port given by the new setting `HEALTH_PORT`. It answers that the listener is healthy while it consumes its queue, and unhealthy otherwise. An unreachable source or triple store does not make it unhealthy.
- Add a small command that asks this endpoint, for container health checks: the image has no `curl`.

Not in this change:

- the component directory, the schedule of the full pass and the queue definitions in crisalid-deployment;
- a health check for `rebuild`, whose exit status is enough;
- metrics, and any detail in the answer of the endpoint;
- images for other platforms than `linux/amd64`, the only one the other components publish.

## Capabilities

### New Capabilities

- `container-image`: what the image runs, what it needs and never contains, and when it is published under which tags.

### Modified Capabilities

- `event-listener`: requirements are added for the health of the listener. The existing ones do not change.

## Impact

- New files: `Dockerfile`, `.dockerignore`, `app/health.py`, `app/healthcheck.py`, two workflows in `.github/workflows/`. Changes in `app/messaging/listener.py`, `app/cli.py`, `app/settings/`, the pull request workflow, the README, `.env.example` and the intent document.
- New setting: `HEALTH_PORT`, optional. Without it, `listen` behaves as today.
- No new Python dependency.
- The GitHub repository needs the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`, and Docker Hub the repository `crisalidesr/crisalid-open-data`. Both are set up by a maintainer.
