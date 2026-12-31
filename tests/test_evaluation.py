import pytest

from app.evaluation import EvaluationError, LoadedStructures, load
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
    return LoadedStructures(engine(module), await load(source, uid), TODAY)


async def test_chain_of_parents_is_loaded_level_by_level():
    source = FakeSource()
    structures = await load(source, TEAM)
    assert set(structures) == {TEAM, LAB, UNIV, SUPPORT, EXTERNAL_UID}
    # The university is reached twice, and read once
    assert source.reads == [[TEAM], [LAB], [SUPPORT, UNIV, EXTERNAL_UID]]


async def test_loop_of_links():
    source = FakeSource()
    source.change(UNIV, part_of=[link(source, TEAM), link(source, UNIV)])
    assert set(await load(source, TEAM)) == {TEAM, LAB, UNIV, SUPPORT, EXTERNAL_UID}
    # Links in a loop are not a loop of conditions
    publication = (await loaded(source, UNIV)).publish(UNIV)
    assert publication.decision.published and len(publication.view.part_of) == 2


async def test_target_that_no_longer_exists():
    source = FakeSource()
    del source.structures[LAB]
    structures = await loaded(source, TEAM)
    assert structures.is_published("structure", LAB) is False
    publication = structures.publish(TEAM)
    assert publication.decision.published and publication.view.part_of == ()


async def test_failed_read_of_a_target():
    source = FakeSource()
    source.failing.add(LAB)
    with pytest.raises(SourceError):
        await load(source, TEAM)


async def test_type_must_match():
    structures = await loaded(FakeSource(), LAB)
    assert structures.is_published("external-structure", EXTERNAL_UID)
    assert not structures.is_published("structure", EXTERNAL_UID)
    assert not structures.is_published("external-structure", UNIV)
    with pytest.raises(EvaluationError):
        structures.is_published("person", UNIV)


async def test_question_about_a_structure_that_was_not_loaded():
    structures = await loaded(FakeSource(), LAB, "asking_about_a_stranger")
    decision = structures.publish(LAB).decision
    assert not decision.published
    assert (decision.failed_condition, decision.error) == ("P1-STRUCT-10", "EvaluationError")


async def test_condition_about_a_chain_of_parents():
    source = FakeSource({
        "a": structure(uid="a"),
        "b": structure(uid="b", part_of=[{"target": {"uid": "a"}}]),
        "c": structure(uid="c", part_of=[{"target": {"uid": "b"}}]),
    })
    assert (await loaded(source, "c", "looping")).publish("c").decision.published
    source.change("a", types=["OrganizationUnit"])
    decision = (await loaded(source, "c", "looping")).publish("c").decision
    assert decision.failed_condition == "P1-STRUCT-10"


@pytest.mark.parametrize("uid", ["a", "b"])
async def test_conditions_in_a_loop(uid):
    source = FakeSource({
        "a": structure(uid="a", part_of=[{"target": {"uid": "b"}}]),
        "b": structure(uid="b", part_of=[{"target": {"uid": "a"}}]),
    })
    decision = (await loaded(source, uid, "looping")).publish(uid).decision
    assert (decision.published, decision.failed_condition) == (False, "P1-STRUCT-10")
