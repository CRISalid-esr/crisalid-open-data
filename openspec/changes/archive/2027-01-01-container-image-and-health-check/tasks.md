# Tasks

## 1. Health of the listener

- [x] 1.1 Add the optional setting `HEALTH_PORT` (1 to 65535, blank meaning none) and document it in `.env.example` and the settings table of the README; verify with settings tests for a valid, a blank, a missing and an out-of-range value
- [x] 1.2 Add `ConsumptionProbe` to `app/messaging/listener.py` and fill it in from `listen()` (design decision 2); verify with fake channels: no channel yet, consumer listed, no consumer, channel closed, and a channel that never becomes ready, answered within the limit
- [x] 1.3 Implement `app/health.py` (design decision 1); verify with tests on a real local port: 200, 503, 404 for another address, a method other than `GET`, an incomplete request that is dropped, and a body that holds nothing but the state
- [x] 1.4 Start the endpoint from the `listen` command, before the connection to the broker; verify with command tests: no port opened without the setting, status 1 and the port named when it is already used, a prompt stop on `SIGTERM` with a request in progress, and `rebuild` unaffected by the setting
- [x] 1.5 Implement `app/healthcheck.py` with the standard library only; verify with tests that it ends with 0 on 200, and with 1 on 503, on a refused connection, on a server that never answers (within 5 seconds) and without `HEALTH_PORT`, and that it ignores proxy variables

## 2. Image

- [x] 2.1 Write `.dockerignore` and the `Dockerfile` (design decision 6); verify that the image builds, runs as a user other than root, and that listing its files shows no `.env`, `tmp/`, `tests/` or `.git`, with synthetic `.env` and `tmp/` files in a copy of the repository as the build directory
- [x] 2.2 Verify the commands of the image with a read-only filesystem: `--help` ends with 0, `listen` without settings ends with 1 and names the variables, and a synthetic rules module mounted on `/rules` is loaded, as shown by its line in the logs
- [x] 2.3 Document the image in the README: running both commands, the full pass beside the listener, a mounted rules module, the health check blocks for Docker Compose and Kubernetes with the advice on thresholds, and the port not to publish; verify that the Docker commands run as written

## 3. Workflows

- [x] 3.1 Add the `image` job to `ci_pull_request.yml` (design decision 7); verify by running its shell steps locally, and that they fail with a command that cannot start
- [x] 3.2 Add `cd_push_dev_main.yaml` and `cd_release.yaml`, using the current major versions of the actions; verify with `actionlint`, and by running the steps that compute the tags locally for the current `pyproject.toml` and for `v1.2.3`. The publication itself can only be verified after the merge
- [x] 3.3 Document the published tags and the two required secrets in the README; verify that they match the workflows

## 4. Integration checks

- [x] 4.1 On a throwaway RabbitMQ container and network, run the image read-only with synthetic settings and unreachable source and store, waiting for the broker by its log and not by `docker exec`, which can break its startup. Verify with `python -m app.healthcheck` inside the container: healthy when idle, healthy while a synthetic message is retried, unhealthy when the broker is stopped then healthy again, healthy again after the queue is deleted, unhealthy when the process is suspended, and status 0 on `docker stop`. Remove the containers, the network and the image afterwards
- [x] 4.2 Amend `docs/intents/init.md`: the image and its publication belong to this repository, its deployment to crisalid-deployment, and the listener has a health endpoint; verify that sections 2, 7 and 8 agree with the specifications
- [x] 4.3 Run `APP_ENV=TEST pytest` and `pylint --rcfile=.pylintrc app/`; verify that both succeed and that the score does not regress

## Workflow follow-up

- Before the merge, a maintainer creates the Docker Hub repository and the secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`.
- After the merge, check that the `dev` tag was published and that it starts.
