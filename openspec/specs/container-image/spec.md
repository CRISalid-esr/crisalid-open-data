# container-image Specification

## Purpose

Packages the service as a container image that the CRISalid stack can deploy, for the listener and the full pass alike, and defines how that image is published.

## Requirements

### Requirement: One image for both entry points
The image SHALL run `listen` when no command is given, and SHALL run `rebuild`, with its options, when asked to. Both SHALL be configured by environment variables only.

#### Scenario: Default command
- **WHEN** a container is started with valid settings and no command
- **THEN** the listener starts, with its health endpoint on port 8080

#### Scenario: Full pass in its own container
- **WHEN** a container is started with the `rebuild` command
- **THEN** the full pass runs, and the container ends with its exit status

#### Scenario: Full pass beside the listener
- **WHEN** `rebuild` is run inside the container of a running listener
- **THEN** the full pass runs, and the listener goes on

#### Scenario: Missing setting
- **WHEN** a container is started without a required setting
- **THEN** it ends with an error status, and its output names the variable

### Requirement: Restricted execution
The image SHALL run as a user without root rights, and SHALL work with a read-only filesystem.

#### Scenario: Read-only filesystem
- **WHEN** a container is started with a read-only root filesystem
- **THEN** `listen` and `rebuild` work as they do otherwise

#### Scenario: User
- **WHEN** a container is started without naming a user
- **THEN** its process does not run as root

### Requirement: Stopping the container stops the listener cleanly
A stop requested by the container engine SHALL reach the listener, which stops as it does outside a container.

#### Scenario: Container stopped
- **WHEN** the container of a running listener is stopped
- **THEN** it ends with status 0 before the engine kills it

### Requirement: The image holds the service only
The image SHALL contain the service and what it needs to run. Local settings, scratch files, tests and the git history SHALL NOT enter the image nor any of its layers, whatever the state of the directory it is built from.

#### Scenario: Built from a working directory
- **WHEN** the image is built from a directory that holds a `.env` file and a `tmp/` directory
- **THEN** neither is in the image, nor sent to the builder

### Requirement: Institution rules can be added
An institution SHALL be able to use its rules module with the published image, without building another one, by mounting it and naming it in the settings.

#### Scenario: Mounted module
- **WHEN** a rules module is mounted in the container, its directory is on the Python path and `RULES_MODULE` names it
- **THEN** its rules apply

### Requirement: The image is published
Each push to `dev-main` SHALL publish the image under the tags `dev` and `<major>.<minor>-dev`. Each git tag `v<major>.<minor>.<patch>` SHALL publish it under `<major>.<minor>.<patch>`, `<major>.<minor>`, `<major>` and `latest`. Each image SHALL name the commit it was built from.

#### Scenario: Merge into dev-main
- **WHEN** a pull request is merged into `dev-main`
- **THEN** `crisalidesr/crisalid-open-data:dev` is built from the merged commit

#### Scenario: Release
- **WHEN** the git tag `v1.2.3` is pushed
- **THEN** the image is published as `1.2.3`, `1.2`, `1` and `latest`

### Requirement: Pull requests check the image
Each pull request to `dev-main` SHALL build the image and run it, and SHALL NOT publish anything.

#### Scenario: Broken image
- **WHEN** a pull request makes the build fail, or an image whose command cannot start
- **THEN** the checks of the pull request fail
