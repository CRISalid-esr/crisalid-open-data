# Design

## Context

`listen` waits without limit for the source, the store and the broker (`event-listener`), so a running process says little. Motivation and scope are in `proposal.md`.

Checked during design, with a trial image and throwaway RabbitMQ 4.3.1 containers, `aio-pika` 10.2:

- On `python:3.14-slim`, every dependency installs without a compiler. The image is 166 MB. The commands start with a read-only filesystem and an unprivileged user. The image has no `curl`, `pgrep` or `nc`.
- With Python as the first process of the container, `docker stop` ends a consuming listener in 0.3 s, with status 0.
- On the channel used by the listener, the open state and the list of consumers follow reality:

| Event | Observed |
|---|---|
| consumption starts | a consumer is listed |
| queue deleted | no consumer at once; back after about 2 s |
| broker stopped | channel not ready about 1 s later; back when the broker is |
| broker frozen, connection still open | nothing seen for 18 s, with a heartbeat of 5 s |

- `aio-pika` drops a silent connection after `3 × (heartbeat + 1)` seconds: about 3 minutes with the default heartbeat.
- Importing `app.cli` takes about 0.7 s, a script using only the standard library 0.1 s.

In crisalid-deployment, health checks are defined in the Compose file of each component, not in images, and scheduled commands run inside the container of a running service (`job-exec` of Ofelia). The project intends to run on Kubernetes too.

## Goals / Non-Goals

**Goals:**
- The same check works for Docker Compose and Kubernetes.
- `aio_pika` stays known to `app/messaging/listener.py` only.

**Non-Goals:**
- Restarting unhealthy containers: Docker Compose does not do it, Kubernetes does. The listener recovers on its own in the known cases.
- Pinned dependencies (see Risks).

## Decisions

### 1. An HTTP endpoint in the event loop of the listener

`app/health.py` opens a port with `asyncio.start_server`, reads the request line, answers and closes. Being in the same event loop as the consumption, it stops answering when the loop is stuck, without any watchdog.

*Alternatives:* a heartbeat file needs a writable filesystem, which the intent excludes. `pgrep`, as in the harvester, only says that the process exists, which the container engine already knows. A web framework would be a dependency for one fixed answer.

The server only does what a probe needs: `GET /health` gives 200 or 503 with a fixed one-word body, anything else 404. A request that does not arrive within 2 seconds is dropped.

It listens on all interfaces, since Kubernetes probes come from outside the container. The answer holds nothing to protect, but the port has no reason to be published.

### 2. Healthy means: a consumer is registered on an open channel

`listener.py` gets a small `ConsumptionProbe`, given to `listen()` and filled in once the channel exists. Its `is_consuming()` is true when the channel is open and lists a consumer. Getting the underlying channel waits while the connection is being restored, so it is limited to 1 second, and a timeout counts as not consuming. `app/health.py` receives this function and knows nothing about the broker.

The endpoint gives the state of the moment. How long a failure is tolerated is the business of the orchestrator, through its number of retries: a restart of the broker must not count as a failure. Keeping a delay here as well would add up with it.

A message being retried does not matter: the consumer stays registered.

*Alternative:* the date of the last message. A quiet knowledge graph would look like a failure.

### 3. `HEALTH_PORT`, set by the image

Optional in `AppSettings`, from 1 to 65535, blank meaning none, like the other optional settings. Outside the image nothing changes: no port is opened in development or in tests. The image sets it to 8080, so that a deployment has nothing to configure.

The server starts before the connection to the broker, so that a slow start is seen as unhealthy and not as an absent port. If the port cannot be opened, `listen` ends with status 1, like for any other wrong setting.

`rebuild` never reads the setting, so it can run inside the container of the listener.

### 4. `python -m app.healthcheck`

A module that only uses the standard library: it asks `http://127.0.0.1:$HEALTH_PORT/health` with a limit of 3 seconds, and ends with 0 or 1. It is run every 30 seconds for as long as the service lives, so it does not load `app.cli`. It ignores the proxy variables of the environment, which would otherwise divert the request.

### 5. No `HEALTHCHECK` in the image

It would apply to every container of the image, and mark as unhealthy a long full pass, which has no endpoint. The README gives the block to copy for the listener:

```yaml
healthcheck:
  test: [ "CMD", "python", "-m", "app.healthcheck" ]
  interval: 30s
  timeout: 5s
  retries: 5
  start_period: 30s
```

and the equivalent `httpGet` probe for Kubernetes. Five retries leave more than two minutes for a restart of the broker.

### 6. Dockerfile

Two stages on `python:3.14-slim`: the first installs the package into a virtual environment, the second copies that environment only, so the sources and the build tools stay out.

- `WORKDIR` is an empty directory. `python -m` puts the current directory first on the Python path, and a copy of the sources there would hide the installed package.
- `CMD ["python", "-m", "app.cli", "listen"]`, without `ENTRYPOINT`: other commands are given in full, as for the other components, and are the same with `docker exec`.
- The exec form makes Python the first process, which receives `SIGTERM` directly.
- A numeric `USER`, so that Kubernetes can check that it is not root.
- `APP_ENV` is left unset: production is the default.
- A rules module is mounted anywhere, for instance on `/rules`, with `PYTHONPATH=/rules`.

`.dockerignore` excludes everything, then allows `app/`, `pyproject.toml` and `README.md` (named by `pyproject.toml`), minus the compiled files. A working directory may hold credentials and real data from the graph: a list of exclusions would miss the next file.

### 7. Workflows

`cd_push_dev_main.yaml` and `cd_release.yaml` follow those of crisalid-ikg, with `contents: read` as their only permission. QEMU is left out, since a single platform is built. The version of the development tag, `0.1-dev`, is read from `pyproject.toml`, where crisalid-ikg writes it in the workflow and has to remember to change it.

The pull request workflow gets an `image` job, without secrets: it builds the image, then runs it read-only with `--help`, and without settings, expecting status 1. The second loads what the first does not, up to the settings.

## Risks / Trade-offs

- [A frozen broker is only noticed after about 3 minutes] → Accepted: nothing is lost, and a lower heartbeat would cut healthy connections under load.
- [`consumers` belongs to the channel of `aiormq`, under `aio-pika`] → Its use is limited to one function, and an integration check covers it. The major version of `aio-pika` is bounded.
- [Dependencies are bounded, not pinned: two builds of the same commit may differ] → Same as the CI today. A deployment that needs stability uses a full version tag, which is built once. A lock file would be a change of its own.
- [`SIGTERM` during the first second, before the listener has set its handlers, is ignored by the first process of a container] → The engine kills it after its delay. Nothing is lost, since nothing was consumed.
- [On Kubernetes, a liveness probe restarts the listener during a long outage of the broker, and the new one fails to start until it is back] → No message is lost. The README advises a tolerant threshold.
- [Without the Docker Hub secrets, the publishing workflows fail] → They only run after a merge, and do not block pull requests.

## Migration Plan

1. A maintainer creates the Docker Hub repository and the two secrets, before the merge.
2. The merge into `dev-main` publishes the `dev` tag.
3. crisalid-deployment gets its component directory, with the health check of decision 5.

To go back, remove the workflows. Published tags stay on Docker Hub until deleted there.
