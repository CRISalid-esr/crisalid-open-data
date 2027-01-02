"""
Full pass: brings the whole store in line with the source, without ever emptying it.
"""
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple

from loguru import logger

from app.mapping.iris import InvalidIriError
from app.models.keys import EntityKey
from app.models.public.base import EntityRef
from app.pipeline import Change, Outcome, Pipeline
from app.rules.entity_types import ENTITY_TYPES, EntityType
from app.source.base import SourceError, SourceUnavailableError
from app.store.base import StoreError, StoreUnavailableError, Violation

UNKNOWN = "unknown"  # stands for the type of a graph whose address cannot be read


class EmptySourceError(Exception):
    """The source lists no entity of a type of which the store holds graphs."""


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
        self._outcomes: Dict[EntityKey, Outcome] = {}
        # With an IRI in place of the uid for the graphs that could not be handled
        self._failures: Set[EntityKey] = set()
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
        sources = self._pipeline.sources
        # By rank, so that the links of a person never lead to a graph still to be written
        uids = {
            entity_type: await sources[entity_type].list_uids()
            for entity_type in sorted(sources, key=lambda name: ENTITY_TYPES[name].rank)
        }
        # Before the first sync, which could already unpublish what depends on a lost type
        for entity_type in uids:
            if not uids[entity_type]:
                await self._check_absence(ENTITY_TYPES[entity_type])
        for entity_type in uids:
            for uid in uids[entity_type]:
                await self._sync(EntityKey(entity_type, uid))

    async def _check_absence(self, entity_type: EntityType) -> None:
        """
        Check that a type with no entity in the source has no graph in the store either.
        Without the first types, on which the others depend, no graph at all is expected.
        """
        graphs = await self._pipeline.store.list_graphs()
        if entity_type.rank > 0:
            graphs = {iri for iri in graphs if self._type(iri) is entity_type}
        if graphs:
            raise EmptySourceError(
                f"The source lists no {entity_type.name}, but the store holds graphs"
            )

    async def _sync(self, key: EntityKey) -> Optional[Outcome]:
        """Sync one entity. Its failure does not stop the pass, unless a service is lost."""
        try:
            outcome = await self._pipeline.sync(*key)
        except (SourceUnavailableError, StoreUnavailableError):
            raise
        except (SourceError, StoreError) as error:
            self._fail(key, str(error))
            return None
        except Exception as error:  # pylint: disable=broad-exception-caught
            # The message of an unexpected error may hold data
            self._fail(key, type(error).__name__)
            return None
        self._outcomes[key] = outcome
        self._announce(outcome)
        return outcome

    def _fail(self, key: EntityKey, reason: str) -> None:
        self._outcomes.pop(key, None)
        self._failures.add(key)
        logger.bind(entity_type=key.entity_type, uid=key.uid).error("Sync failed: {}", reason)
        self._report(f"fail {key.entity_type} {key.uid}: {reason}")

    def _announce(self, outcome: Outcome) -> None:
        decision = outcome.decision
        if decision is None:
            return
        name = f"{outcome.entity_type} {outcome.uid} ({outcome.change.value})"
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
            ref = self._parse(iri)
            self._fail(EntityKey(ref.kind.value if ref else UNKNOWN, iri), str(error))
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
            elif ENTITY_TYPES[ref.kind.value].source not in self._pipeline.sources:
                await self._delete(iri, "not of a type that this service syncs", "WARNING")
            elif not ENTITY_TYPES[ref.kind.value].shared:
                await self._check_leftover(iri, ref)
        await self._remove_unreferenced()

    async def _check_leftover(self, iri: str, ref: EntityRef) -> None:
        """Ask the source: the graph may have been written by the listener during the pass."""
        entity_type = ref.kind.value
        try:
            uid = await self._pipeline.sources[entity_type].find_uid(ref.identifier)
        except SourceUnavailableError:
            raise
        except SourceError as error:
            self._fail(EntityKey(entity_type, iri), str(error))
            return
        if uid is not None:
            key = EntityKey(entity_type, uid)
            if key in self._failures:
                return
            outcome = await self._sync(key)
            if outcome is None or outcome.iri == iri:
                return
        await self._delete(iri, f"no such {entity_type} in the source")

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

    def _parse(self, iri: str) -> Optional[EntityRef]:
        try:
            return self._pipeline.iris.parse(iri)
        except InvalidIriError:
            return None

    def _type(self, iri: str) -> Optional[EntityType]:
        ref = self._parse(iri)
        return ENTITY_TYPES[ref.kind.value] if ref else None

    def _is_shared(self, iri: str) -> bool:
        entity_type = self._type(iri)
        return entity_type is not None and entity_type.shared

    def _is_entity(self, iri: str) -> bool:
        entity_type = self._type(iri)
        return entity_type is not None and not entity_type.shared

    def _summary(self, stopped: Optional[str], violations: Tuple[Violation, ...]) -> Summary:
        entities = {
            name: self._counts(entity_type) for name, entity_type in ENTITY_TYPES.items()
            if entity_type.source in self._pipeline.sources
        }
        for entity_type, _ in self._failures:  # of graphs of no type listed above
            if entity_type not in entities:
                entities[entity_type] = Counts(failed=self._failed(entity_type))
        return Summary(entities, len(self._deleted), violations, stopped)

    def _counts(self, entity_type: EntityType) -> Counts:
        name = entity_type.name
        if entity_type.shared:  # decided on by the entities that refer to them
            published = sum(self._type(iri) is entity_type for iri in self._written)
            return Counts(published, failed=self._failed(name))
        decisions = [
            outcome.decision for key, outcome in self._outcomes.items()
            if key.entity_type == name and outcome.decision
        ]
        return Counts(
            published=sum(decision.published for decision in decisions),
            refused=dict(Counter(
                decision.failed_condition for decision in decisions if not decision.published
            )),
            failed=self._failed(name),
        )

    def _failed(self, entity_type: str) -> int:
        return sum(key.entity_type == entity_type for key in self._failures)


def _fields(summary: Summary) -> Dict[str, Any]:
    return {
        "completed": summary.stopped is None,
        "entities": {name: vars(counts) for name, counts in summary.entities.items()},
        "deleted": summary.deleted,
        "violations": len(summary.violations),
    }
