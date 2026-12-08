"""SPARQL prefix declarations and RDFLib namespace objects."""

import re

from rdflib import Graph
from rdflib.namespace import Namespace

FOR_QUERY = """\
prefix dct:    <http://purl.org/dc/terms/>
prefix foaf:   <http://xmlns.com/foaf/0.1/>
prefix ops:    <http://visualartsdna.org/operations/>
prefix owl:    <http://www.w3.org/2002/07/owl#>
prefix prov:   <http://www.w3.org/ns/prov#>
prefix rdf:    <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
prefix rdfs:   <http://www.w3.org/2000/01/rdf-schema#>
prefix schema: <https://schema.org/>
prefix skos:   <http://www.w3.org/2004/02/skos/core#>
prefix the:    <http://visualartsdna.org/thesaurus/>
prefix tko:    <http://visualartsdna.org/takeout/>
prefix vad:    <http://visualartsdna.org/model/>
prefix work:   <http://visualartsdna.org/work/>
prefix xs:     <http://www.w3.org/2001/XMLSchema#>
prefix xsd:    <http://www.w3.org/2001/XMLSchema#>
"""

VAD    = Namespace("http://visualartsdna.org/model/")
WORK   = Namespace("http://visualartsdna.org/work/")
THE    = Namespace("http://visualartsdna.org/thesaurus/")
TKO    = Namespace("http://visualartsdna.org/takeout/")
OPS    = Namespace("http://visualartsdna.org/operations/")
SCHEMA = Namespace("https://schema.org/")

# Maps route namespace name to RDFLib Namespace object
NS_MAP = {
    "work":      WORK,
    "model":     VAD,
    "thesaurus": THE,
}


def _parse(block: str) -> dict:
    return {m.group(1): m.group(2)
            for m in re.finditer(r"prefix\s+(\w*):\s+<([^>]+)>", block, re.IGNORECASE)}


def for_query() -> str:
    """The prefix block every query starts with, `work:` on the collection's own base.

    FOR_QUERY above is the reference collection's block, kept for the few uses
    that must name the commons. From 5.2.0 queries use this function, read at
    use, because the own base is set from the config after these modules are
    imported (rdf/bases.py). For the reference collection the two are identical.
    """
    from rdf.bases import work_ns
    return FOR_QUERY.replace(f"<{WORK}>", f"<{work_ns()}>")


def bind_standard_prefixes(g: Graph, override: bool = False) -> Graph:
    """Bind every prefix from for_query() onto a graph before serialization.

    Without this, RDFLib auto-generates ns1:, ns2: etc. for unbound
    namespaces. Deriving the set from the prefix block keeps a single source of
    truth across sparql_construct, _serve_graph, and db_mgr; `work:` names the
    collection's own base.
    """
    for prefix, namespace in _parse(for_query()).items():
        g.bind(prefix, namespace, override=override)
    return g
