"""
Handling of one signal: the structure it names, then those that point to it.
"""
import asyncio
from typing import Awaitable, Callable

from loguru import logger

from app.impact import Neighbours, neighbours_in_source, neighbours_in_store
from app.messaging.signals import Action, InvalidMessageError, Signal
from app.pipeline import Change, InvalidPublicIdError, Pipeline
from app.rules.registry import STRUCTURE
from app.source.base import SourceError, SourceUnavailableError
from app.store.base import StoreError, StoreUnavailableError

_FIRST_DELAY_SECONDS = 1
_LONGEST_DELAY_SECONDS = 60

_UNAVAILABLE = (SourceUnavailableError, StoreUnavailableError)


class NeighboursError(Exception):
    """Some of the structures to sync again could not be. Each was logged on its own."""


# Errors of this service, whose messages hold no data
_DESCRIBED = (
    SourceError, StoreError, InvalidMessageError, InvalidPublicIdError, NeighboursError
)


def failure_reason(error: Exception) -> str:
    """Describe an error for the logs. The message of an unexpected one may hold data."""
    return str(error) if isinstance(error, _DESCRIBED) else type(error).__name__


class SignalHandler:
    """Brings the store in line with the source for one signal at a time."""

    def __init__(
            self, pipeline: Pipeline,
            sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        """
        :param pipeline: the sync of one structure
        :param sleep: waits for a number of seconds
        """
        self._pipeline = pipeline
        self._sleep = sleep

    async def handle(self, signal: Signal, redelivered: bool = False) -> None:
        """
        Handle a signal in full, waiting for as long as the source or the store is lost

        :param signal: the signal
        :param redelivered: whether an earlier handling may have been interrupted
        :raises Exception: if the signal cannot be handled, for a reason of its own
        """
        if signal.action is Action.UNCHANGED:
            return
        # A sync only reports a change once. After an interruption, what had changed is not
        # known any more, so all the structures around are synced.
        interrupted = redelivered
        delay = _FIRST_DELAY_SECONDS
        while True:
            try:
                await self._attempt(signal, interrupted)
                return
            except _UNAVAILABLE as error:
                logger.bind(entity_type=STRUCTURE, uid=signal.uid, retry_in=delay).error(
                    "Service unavailable: {}", error
                )
            await self._sleep(delay)
            delay = min(2 * delay, _LONGEST_DELAY_SECONDS)
            interrupted = True

    async def _attempt(self, signal: Signal, interrupted: bool) -> None:
        neighbours = await self._sync(signal.uid, interrupted, signal.public_id)
        failed = _log_failures(neighbours)
        done = {signal.uid}
        pending = list(neighbours.uids)
        while pending:
            uid = pending.pop(0)
            if uid in done:
                continue
            done.add(uid)
            try:
                neighbours = await self._sync(uid, interrupted)
            except _UNAVAILABLE:
                raise
            except Exception as error:  # pylint: disable=broad-exception-caught
                neighbours = Neighbours(failures={uid: failure_reason(error)})
            failed += _log_failures(neighbours)
            pending += neighbours.uids
        if failed:
            raise NeighboursError(f"{failed} structures pointing to it could not be synced")

    async def _sync(
            self, uid: str, interrupted: bool, public_id: str | None = None
    ) -> Neighbours:
        """
        Sync a structure, or remove its graph if it does not exist any more

        :return: the structures to sync as a result
        """
        pipeline = self._pipeline
        change = (await pipeline.sync(uid)).change
        if change is Change.MISSING:
            if public_id is None:
                return Neighbours()  # never published, or external
            outcome = await pipeline.remove(uid, public_id)
            # Even without a graph: an interrupted attempt may have left links to it
            return await neighbours_in_store(
                pipeline.source, pipeline.store, pipeline.iris, outcome.iri
            )
        if change is Change.UNCHANGED and not interrupted:
            return Neighbours()
        return await neighbours_in_source(pipeline.source, uid)


def _log_failures(neighbours: Neighbours) -> int:
    for name, reason in neighbours.failures.items():
        logger.bind(entity_type=STRUCTURE, uid=name).error("Sync failed: {}", reason)
    return len(neighbours.failures)
