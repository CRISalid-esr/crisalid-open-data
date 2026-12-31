"""
Full pass: brings the whole store in line with the source, without ever emptying it.
"""
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple

from loguru import logger

from app.mapping.iris import InvalidIriError
from app.models.public.structure import StructureRef, StructureScope
from app.pipeline import Change, Outcome, Pipeline
from app.rules.registry import EXTERNAL_STRUCTURE, STRUCTURE
from app.source.base import SourceError, SourceUnavailableError
from app.store.base import StoreError, StoreUnavailableError, Violation


class EmptySourceError(Exception):
    """The source lists nothing although the store holds graphs: it is not to be trusted."""


@dataclass
class Counts:
    """What a full pass did for one type of entity."""
    published: int = 0
    refused: Dict[str, int] = field(default_factory=dict)  # by failing condition
    failed: int = 0


@dataclass
class Summary:
    """Result of a full pass. `stopped` tells why it did not go to its end, if so."""
    entities: Dict[str, Counts]
    deleted: int
    violations: Tuple[Violation, ...] = ()
    stopped: Optional[str] = None

    @property
    def succeeded(self) -> bool:
        """Whether the pass went to its end, without any failure or forbidden data."""
        failed = any(counts.failed for counts in self.entities.values())
        return not (self.stopped or failed or self.violations)

    def lines(self) -> List[str]:
        """The summary as text, for the report of a dry run."""
        lines = []
        for entity_type, counts in self.entities.items():
            lines.append(f"{entity_type}: {counts.published} published, {counts.failed} failed")
            lines += [
                f"{entity_type}: {count} refused by {condition}"
                for condition, count in sorted(counts.refused.items())
            ]
        lines.append(f"graphs deleted: {self.deleted}")
        if self.stopped:
            lines.append(f"stopped before the end: {self.stopped}")
        return lines


class FullPass:
    """One full pass. To be used once."""

    def __init__(
            self, pipeline: Pipeline, report: Callable[[str], None] = lambda line: None,
            dry_run: bool = False,
    ):
        """
        :param pipeline: the sync of one entity; for a dry run, on a store that writes nothing
        :param report: receives a line per decision, graph written and graph deleted
        :param dry_run: do not check the store, since nothing is written to it
        """
        self._pipeline = pipeline
        self._report = report
        self._dry_run = dry_run
        self._outcomes: Dict[str, Outcome] = {}  # by uid
        self._failures: Set[str] = set()  # uids, or IRIs of graphs that could not be handled
        self._written: Set[str] = set()
        self._deleted: Set[str] = set()

    async def run(self) -> Summary:
        """
        Sync every entity of the source, remove leftovers, then look for forbidden data

        :return: the summary, which also tells if the pass had to stop
        """
        stopped, violations = None, ()
        try:
            await self._sync_all()
            await self._remove_leftovers()
            if not self._dry_run:
                violations = await self._pipeline.store.find_forbidden(self._pipeline.iris.base)
        except (SourceError, StoreError, EmptySourceError) as error:
            stopped = str(error)
            logger.error("Full pass stopped before its end: {}", stopped)
        for violation in violations:
            logger.bind(check=violation.check, graph=violation.graph).error("Forbidden data")
        summary = self._summary(stopped, violations)
        logger.bind(**_fields(summary)).info("Full pass ended")
        return summary

    async def _sync_all(self) -> None:
        uids = await self._pipeline.source.list_uids()
        if not uids and await self._pipeline.store.list_graphs():
            raise EmptySourceError("The source lists no structure, but the store holds graphs")
        for uid in uids:
            await self._sync(uid)

    async def _sync(self, uid: str) -> Optional[Outcome]:
        """Sync one entity. Its failure does not stop the pass, unless a service is lost."""
        try:
            outcome = await self._pipeline.sync(uid)
        except (SourceUnavailableError, StoreUnavailableError):
            raise
        except (SourceError, StoreError) as error:
            self._fail(uid, str(error))
            return None
        except Exception as error:  # pylint: disable=broad-exception-caught
            # The message of an unexpected error may hold data
            self._fail(uid, type(error).__name__)
            return None
        self._outcomes[uid] = outcome
        self._announce(outcome)
        return outcome

    def _fail(self, name: str, reason: str) -> None:
        self._outcomes.pop(name, None)
        self._failures.add(name)
        logger.bind(entity_type=STRUCTURE, uid=name).error("Sync failed: {}", reason)
        self._report(f"fail {STRUCTURE} {name}: {reason}")

    def _announce(self, outcome: Outcome) -> None:
        decision = outcome.decision
        if decision is None:
            return
        name = f"{STRUCTURE} {outcome.uid} ({outcome.change.value})"
        if decision.published:
            self._report(f"publish {name}")
        else:
            error = f": {decision.error}" if decision.error else ""
            self._report(f"refuse {name} {decision.failed_condition}{error}")
        for iri in outcome.written:
            if iri not in self._written:
                self._report(f"write {iri}")
        self._written.update(outcome.written)
        self._deleted.difference_update(outcome.written)
        if outcome.change is Change.LEFT and outcome.iri:
            self._note_deletion(outcome.iri, "not published any more")

    def _note_deletion(self, iri: str, reason: str) -> None:
        self._written.discard(iri)
        self._deleted.add(iri)
        self._report(f"delete {iri}: {reason}")

    async def _delete(self, iri: str, reason: str, level: str = "INFO") -> None:
        try:
            await self._pipeline.store.delete_graph(iri)
        except StoreUnavailableError:
            raise
        except StoreError as error:
            self._fail(iri, str(error))
            return
        self._note_deletion(iri, reason)
        logger.bind(graph=iri).log(level, "Graph deleted: {}", reason)

    async def _remove_leftovers(self) -> None:
        """Handle the graphs that the syncs neither wrote nor deleted."""
        leftovers = await self._pipeline.store.list_graphs() - self._written - self._deleted
        for iri in sorted(leftovers):
            ref = self._parse(iri)
            if ref is None:
                await self._delete(iri, "not an address of this service", "WARNING")
            elif ref.scope is StructureScope.INTERNAL:
                await self._check_leftover(iri, ref.identifier)
        await self._remove_unreferenced()

    async def _check_leftover(self, iri: str, public_id: str) -> None:
        """Ask the source: the graph may have been written by the listener during the pass."""
        try:
            uid = await self._pipeline.source.find_uid(public_id)
        except SourceUnavailableError:
            raise
        except SourceError as error:
            self._fail(iri, str(error))
            return
        if uid in self._failures:
            return
        if uid is not None:
            outcome = await self._sync(uid)
            if outcome is None or outcome.iri == iri:
                return
        await self._delete(iri, "no such structure in the source")

    async def _remove_unreferenced(self) -> None:
        """
        Delete the shared objects that no entity graph refers to, directly or through one
        another. The store has the answer: the source also holds links that are not published.
        """
        shared = {iri for iri in await self._pipeline.store.list_graphs() if self._is_shared(iri)}
        mentions: Dict[str, FrozenSet[str]] = {
            iri: await self._pipeline.store.graphs_mentioning(iri) for iri in shared
        }
        kept: Set[str] = set()
        added = {
            iri for iri in shared if any(self._is_entity(graph) for graph in mentions[iri])
        }
        while added:
            kept |= added
            added = {iri for iri in shared - kept if mentions[iri] & kept}
        for iri in sorted(shared - kept):
            await self._delete(iri, "nothing refers to it")

    def _parse(self, iri: str) -> Optional[StructureRef]:
        try:
            return self._pipeline.iris.parse(iri)
        except InvalidIriError:
            return None

    def _is_shared(self, iri: str) -> bool:
        ref = self._parse(iri)
        return ref is not None and ref.scope is StructureScope.EXTERNAL

    def _is_entity(self, iri: str) -> bool:
        ref = self._parse(iri)
        return ref is not None and ref.scope is StructureScope.INTERNAL

    def _summary(self, stopped: Optional[str], violations: Tuple[Violation, ...]) -> Summary:
        decisions = [item.decision for item in self._outcomes.values() if item.decision]
        shared = sum(self._is_shared(iri) for iri in self._written)
        return Summary(
            entities={
                STRUCTURE: Counts(
                    published=sum(decision.published for decision in decisions),
                    refused=dict(Counter(
                        decision.failed_condition for decision in decisions
                        if not decision.published
                    )),
                    failed=len(self._failures),
                ),
                EXTERNAL_STRUCTURE: Counts(published=shared),
            },
            deleted=len(self._deleted),
            violations=violations,
            stopped=stopped,
        )


def _fields(summary: Summary) -> Dict[str, Any]:
    return {
        "completed": summary.stopped is None,
        "entities": {name: vars(counts) for name, counts in summary.entities.items()},
        "deleted": summary.deleted,
        "violations": len(summary.violations),
    }
