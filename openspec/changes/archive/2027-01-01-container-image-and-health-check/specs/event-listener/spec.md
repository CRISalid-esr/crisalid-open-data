# Spec Delta

## ADDED Requirements

### Requirement: The listener reports its health
When a health port is configured, the listener SHALL answer HTTP requests for `/health` on it: with status 200 while it is consuming its queue, and with status 503 otherwise, including before consumption has started.

#### Scenario: Consuming
- **WHEN** the listener is consuming its queue, whether or not messages arrive
- **THEN** the endpoint answers with status 200

#### Scenario: Broker lost, then back
- **WHEN** the connection to the broker is lost
- **THEN** the endpoint answers with status 503, and with status 200 again once consumption has resumed

#### Scenario: Queue deleted
- **WHEN** the queue is deleted while the listener is connected
- **THEN** the endpoint answers with status 503 until the listener consumes the queue again

#### Scenario: Process stuck
- **WHEN** the process no longer handles anything
- **THEN** the endpoint does not answer

### Requirement: Waiting for a service is healthy
The listener SHALL stay healthy while it waits for the source or the store to come back, since restarting it would not help. The logs report the outage.

#### Scenario: Store unreachable
- **WHEN** the store is unreachable and the current message is being retried
- **THEN** the endpoint answers with status 200

### Requirement: The health endpoint reveals nothing
The answers of the health endpoint SHALL hold only whether the listener is healthy: no identifier, address, setting or error message.

#### Scenario: Unhealthy answer
- **WHEN** the endpoint answers with status 503 after a connection error
- **THEN** the answer gives neither the address of the broker nor the error

#### Scenario: Other address
- **WHEN** an address other than `/health` is requested
- **THEN** the endpoint answers with status 404

### Requirement: The health endpoint is optional
Without a configured health port, the listener SHALL open no port and otherwise behave the same. If the configured port cannot be opened, the command SHALL end with an error status and a message that names the port.

#### Scenario: No port configured
- **WHEN** `listen` is run without `HEALTH_PORT`, or with an empty one
- **THEN** it consumes its queue and opens no port

#### Scenario: Port already used
- **WHEN** another process already uses the configured port
- **THEN** `listen` ends with an error status and names the port

#### Scenario: Full pass
- **WHEN** `rebuild` is run with a health port configured, beside a listener using that port
- **THEN** it works as usual and opens no port

### Requirement: Health can be checked by a command
The service SHALL provide a command that asks the health endpoint of the listener on the same machine, and ends with status 0 if the listener is healthy, and 1 in any other case, within 5 seconds.

#### Scenario: Healthy listener
- **WHEN** the command is run beside a listener that is consuming
- **THEN** it ends with status 0

#### Scenario: No answer
- **WHEN** the listener is stuck, stopped, or has no health port
- **THEN** the command ends with status 1 within 5 seconds
