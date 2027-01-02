"""
CERIF terms used by the conversion.

CERIF is still changing: its terms appear in this module only, tied to one commit of
https://github.com/EuroCRIS/CERIF-Core (serializations/RDF/core.ttl).
"""
from rdflib import Namespace, URIRef

CERIF_CORE_COMMIT = "84fa31216d1eb6eddf0241a2a1f85b4cc2ba97c6"

# To be raised whenever the same public view gives different triples
MAPPING_VERSION = "0.1.0"

CERIF = Namespace("https://w3id.org/cerif2/")

# Classes
ORGANISATION_UNIT: URIRef = CERIF["Organisation_Unit"]
PERSON: URIRef = CERIF["Person"]
PERSON_NAME: URIRef = CERIF["Person_Name"]
MEMBERSHIP: URIRef = CERIF["Membership"]
EMPLOYMENT: URIRef = CERIF["Employment"]
INVOLVEMENT: URIRef = CERIF["Involvement"]
RESPONSIBILITY: URIRef = CERIF["Responsibility"]
POSITION: URIRef = CERIF["Position"]
DATE_RANGE: URIRef = CERIF["Date_Range"]
ROR_IDENTIFIER: URIRef = CERIF["ROR_Identifier"]
ISNI_IDENTIFIER: URIRef = CERIF["ISNI_Identifier"]
WIKIDATA_AGENT_IDENTIFIER: URIRef = CERIF["Wikidata_Agent_Identifier"]
ORCID_IDENTIFIER: URIRef = CERIF["ORCID_Identifier"]
LOCAL_AGENT_IDENTIFIER: URIRef = CERIF["Local_Agent_Identifier"]

# Properties
NAME: URIRef = CERIF["Group_or_Organisation_Unit#name"]
ACRONYM: URIRef = CERIF["Group_or_Organisation_Unit#acronym"]
DESCRIPTION: URIRef = CERIF["Group_or_Organisation_Unit#description"]
HAS_PERSON_NAME: URIRef = CERIF["Person#name"]
DISPLAY_NAME: URIRef = CERIF["Person_Name#displayName"]
FIRST_NAMES: URIRef = CERIF["Person_Name#firstNames"]
FAMILY_NAMES: URIRef = CERIF["Person_Name#familyNames"]
HAS_IDENTIFIER: URIRef = CERIF["Agent#hasIdentifier"]
ROR_ID: URIRef = CERIF["ROR_Identifier#rorId"]
ISNI_ID: URIRef = CERIF["ISNI_Identifier#isniId"]
WIKIDATA_ID: URIRef = CERIF["Wikidata_Agent_Identifier#wikidataId"]
ORCID_ID: URIRef = CERIF["ORCID_Identifier#orcidId"]
LOCAL_ID: URIRef = CERIF["Local_Agent_Identifier#localId"]
IS_PART_OF: URIRef = CERIF["Organisation_Unit#isPartOf"]
HAS_ACTOR: URIRef = CERIF["Activity#hasActor"]
INVOLVES_ACTOR_IN: URIRef = CERIF["Involvement#involvesActorIn"]
HAS_DATE_RANGE: URIRef = CERIF["Activity#dateRange"]
START_DATE: URIRef = CERIF["Date_Range#startDate"]
END_DATE: URIRef = CERIF["Date_Range#endDate"]
HAS_POSITION: URIRef = CERIF["Involvement#position"]
POSITION_CODE: URIRef = CERIF["Position#code"]
POSITION_TITLE: URIRef = CERIF["Position#title"]

# Used as if CERIF defined them (https://github.com/EuroCRIS/CERIF-Core/issues/40). To be
# reviewed as soon as it does, which the tests signal.
PROVISIONAL_TERMS = frozenset({RESPONSIBILITY})

# Every term declared above, compared by the tests with those that CERIF defines
TERMS = frozenset(
    value for value in list(globals().values()) if isinstance(value, URIRef) and value in CERIF
)
