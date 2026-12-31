# Structure types

CERIF Core has no term for the type of a structure. A structure therefore has a `dcterms:type`, whose value is an IRI taken from one of the two lists below. This is the only property outside CERIF and RDF that the service publishes.

These IRIs belong to the namespace `https://crisalid.org/ns/`. They are the same for every institution, so that one query works on every endpoint, and they never change once published. They name terms, not structures. For now, nothing is served at these addresses.

The two lists are distinct: `structure-type/team` is a kind of structure, `national-structure-type/TEAM` a national type.

## Kind of structure

`https://crisalid.org/ns/structure-type/{code}`

| Code | Meaning |
|---|---|
| `institution` | Higher education or research institution |
| `institution_subdivision` | Subdivision of an institution, such as a faculty |
| `doctoral_school` | Doctoral school |
| `research_unit` | Unit whose main mission is research |
| `support_unit` | Unit whose main mission is to provide scientific services |
| `administrative_unit` | Unit whose main mission is to provide administrative services |
| `teaching_unit` | Unit whose main mission is teaching |
| `unit_subdivision` | Subdivision of a unit |
| `team` | Team |

Every published internal structure has one. An external structure of an unknown kind has none.

## National type

`https://crisalid.org/ns/national-structure-type/{code}`

These are the codes in use in France. A structure whose national type is missing, or is not in this list, has no IRI of this kind.

| Code | Meaning |
|---|---|
| `UNIV` | University |
| `EPE` | Experimental public institution |
| `EPST` | Public scientific and technological institution |
| `GE` | "Grand établissement", an institution with a special status |
| `COMUE` | Community of universities and institutions |
| `UMR` | Joint research unit |
| `UAR` | Research support unit |
| `UR` | Research unit |
| `IRL` | International research laboratory |
| `UFR` | Training and research unit |
| `FAC` | Faculty |
| `FDR` | Research federation |
| `ED` | Doctoral school |
| `GIS` | Scientific interest group |
| `GIP` | Public interest group |
| `LABEX` | Laboratory of excellence |
| `EUR` | University research school |
| `TEAM` | Team |
| `THEME` | Research theme |

## Example

All research units, whatever the institution:

```sparql
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT DISTINCT ?structure WHERE {
  GRAPH ?structure {
    ?structure dcterms:type <https://crisalid.org/ns/structure-type/research_unit>
  }
}
```
