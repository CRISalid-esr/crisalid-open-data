from typing import Tuple

import pytest

from app.evaluation import EvaluationError, LoadedEntities, load
from app.models.public.base import EntityRef
from app.models.public.structure import PublicStructure
from app.models.source.base import EntityIdentity
from app.models.source.structure import SourceInclusion
from app.rules.engine import RuleEngine
from app.rules.entity_types import ENTITY_TYPES, EntityType
from app.rules.loader import register_defaults
from app.rules.registry import RuleRegistry
from app.source.base import SourceError
from tests.fakes import FakeSource
from tests.helpers import TODAY, engine, structure

LAB, TEAM, UNIV = "local-SECRET-LAB", "local-SECRET-TEAM", "local-SECRET-UNIV"
SUPPORT, EXTERNAL_UID = "local-SECRET-SUPPORT", "uai-0000000X"


def link(source, uid):
    """Build a link to a structure of a source"""
    target = source.structures[uid]
    return {"target": {
        "uid": uid, "public_id": target.public_id, "external": target.external
    }}


async def loaded(source, uid, module=None):
    """Load a structure and prepare the application of the rules"""
    return LoadedEntities(engine(module), await load({"structure": source}, "structure", uid), TODAY)


async def test_chain_of_parents_is_loaded_level_by_level():
    source = FakeSource()
    entities = await load({"structure": source}, "structure", TEAM)
    assert {key.uid for key in entities} == {TEAM, LAB, UNIV, SUPPORT, EXTERNAL_UID}
    # The university is reached twice, and read once
    assert source.reads == [[TEAM], [LAB], [SUPPORT, UNIV, EXTERNAL_UID]]


async def test_loop_of_links():
    source = FakeSource()
    source.change(UNIV, part_of=[link(source, TEAM), link(source, UNIV)])
    entities = await load({"structure": source}, "structure", TEAM)
    assert {key.uid for key in entities} == {TEAM, LAB, UNIV, SUPPORT, EXTERNAL_UID}
    # Links in a loop are not a loop of conditions
    publication = (await loaded(source, UNIV)).publish("structure", UNIV)
    assert publication.decision.published and len(publication.view.part_of) == 2


async def test_target_that_no_longer_exists():
    source = FakeSource()
    del source.structures[LAB]
    structures = await loaded(source, TEAM)
    assert structures.is_published("structure", LAB) is False
    publication = structures.publish("structure", TEAM)
    assert publication.decision.published and publication.view.part_of == ()


async def test_failed_read_of_a_target():
    source = FakeSource()
    source.failing.add(LAB)
    with pytest.raises(SourceError):
        await load({"structure": source}, "structure", TEAM)


async def test_type_must_match():
    structures = await loaded(FakeSource(), LAB)
    assert structures.is_published("external-structure", EXTERNAL_UID)
    assert not structures.is_published("structure", EXTERNAL_UID)
    assert not structures.is_published("external-structure", UNIV)
    with pytest.raises(EvaluationError):
        structures.is_published("person", UNIV)


async def test_question_about_a_structure_that_was_not_loaded():
    structures = await loaded(FakeSource(), LAB, "asking_about_a_stranger")
    decision = structures.publish("structure", LAB).decision
    assert not decision.published
    assert (decision.failed_condition, decision.error) == ("P1-STRUCT-10", "EvaluationError")


async def test_condition_about_a_chain_of_parents():
    source = FakeSource({
        "a": structure(uid="a"),
        "b": structure(uid="b", part_of=[{"target": {"uid": "a"}}]),
        "c": structure(uid="c", part_of=[{"target": {"uid": "b"}}]),
    })
    assert (await loaded(source, "c", "looping")).publish("structure", "c").decision.published
    source.change("a", types=["OrganizationUnit"])
    decision = (await loaded(source, "c", "looping")).publish("structure", "c").decision
    assert decision.failed_condition == "P1-STRUCT-10"


@pytest.mark.parametrize("uid", ["a", "b"])
async def test_conditions_in_a_loop(uid):
    source = FakeSource({
        "a": structure(uid="a", part_of=[{"target": {"uid": "b"}}]),
        "b": structure(uid="b", part_of=[{"target": {"uid": "a"}}]),
    })
    decision = (await loaded(source, uid, "looping")).publish("structure", uid).decision
    assert (decision.published, decision.failed_condition) == (False, "P1-STRUCT-10")


class Thing(EntityIdentity):
    """An entity of a type that comes after structures"""
    part_of: Tuple[SourceInclusion, ...] = ()


def thing_ref(thing):
    """There is no kind of address for things: borrow one that accepts any identifier"""
    return EntityRef(kind="external-structure", identifier=thing.uid)


@pytest.fixture(name="registry")
def _registry(monkeypatch):
    """The default rules, to which a test adds its own, with a type `thing`"""
    monkeypatch.setitem(ENTITY_TYPES, "thing", EntityType(
        "thing", Thing, PublicStructure, thing_ref, rank=1, links={"part_of": ("part_of",)}
    ))
    registry = RuleRegistry()
    register_defaults(registry)
    registry.view("thing")(lambda thing: PublicStructure(ref=thing_ref(thing)))
    return registry


async def things(registry, entity_type, **fields):
    """Load a thing that is part of a structure and has the same `uid`"""
    parent = structure(uid="same")
    thing = Thing(uid="same", part_of=[{"target": {"uid": "same"}}], **fields)
    sources = {"structure": FakeSource({"same": parent}), "thing": FakeSource({"same": thing})}
    return LoadedEntities(
        RuleEngine(registry.build()), await load(sources, entity_type, "same"), TODAY
    )


@pytest.mark.parametrize("published", ["structure", "thing"])
async def test_same_uid_in_two_types(registry, published):
    registry.condition("thing", "THING-01")(lambda thing, context: published == "thing")
    registry.condition("structure", "STRUCT-02")(lambda item, context: published == "structure")
    entities = await things(registry, "thing")
    for entity_type in ("structure", "thing"):
        assert entities.is_published(entity_type, "same") is (entity_type == published)
        decision = entities.publish(entity_type, "same").decision
        assert decision.published is (entity_type == published)


async def test_question_about_an_earlier_type(registry):
    registry.condition("thing", "THING-01")(
        lambda thing, context: context.is_published("structure", thing.uid)
    )
    entities = await things(registry, "thing")
    assert entities.publish("thing", "same").decision.published


@pytest.mark.parametrize("start", ["structure", "thing"])
async def test_question_about_a_later_type(registry, start):
    """The answer does not depend on whether the later entity happens to be loaded"""
    registry.condition("thing", "THING-01")(lambda thing, context: True)
    registry.condition("structure", "STRUCT-02")(
        lambda item, context: context.is_published("thing", item.uid) or True
    )
    decision = (await things(registry, start)).publish("structure", "same").decision
    assert (decision.published, decision.failed_condition, decision.error) == (
        False, "STRUCT-02", "EvaluationError"
    )
