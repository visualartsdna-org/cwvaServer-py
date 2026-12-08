"""The two bases a collection's addresses are built on (cwva-py 5.2.0).

* The COMMONS, ``http://visualartsdna.org``: the shared ontology and
  thesaurus (``model/``, ``thesaurus/``, ``operations/``, ``takeout/``), and
  any record a collection cites from the reference collection.
* The collection's OWN base, the ``domain`` setting: its works, images and
  documents (``work/``, ``images/``, ``documents/``). For the reference
  collection the two are the same.

Both are internal: links to either stay on this site. Concepts stay in the
commons namespace in 5.2.0, whatever the domain (Rick, REC_REV.md RS-21);
moving them is a later release, together with the dashboard's minting,
annotation and tagging.

``configure()`` is called once, from ``Server.__init__``, before anything
builds a query. Everything that needs a base asks this module at use, never
copies it at import, which is why ``rdf.prefixes`` builds its prefix block in
a function.

The ``domain`` rule is shared with the dashboard (tests/shared/domain.json).
cwva-py READS records, so it is lenient where the dashboard, which MINTS them,
is strict: absent or blank means the commons, and ``https://visualartsdna.org``
(with or without a trailing slash) is read as the commons.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDF

COMMONS = "http://visualartsdna.org"
_COMMONS_HOST = "visualartsdna.org"
_LABEL = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
_DOMAIN = re.compile(rf"(https?)://({_LABEL}(?:\.{_LABEL})*)(?::([1-9][0-9]{{0,4}}))?")
_DEFAULT_PORT = {"http": "80", "https": "443"}

_own = COMMONS


def check_domain(raw) -> str:
    """The normalised base for a `domain` setting, or ValueError saying what to write."""
    if raw is None or not str(raw).strip():
        return COMMONS
    value = str(raw).strip().rstrip("/")
    m = _DOMAIN.fullmatch(value)
    if m is None or (m.group(3) and int(m.group(3)) > 65535):
        raise ValueError(
            f"`domain` is {raw!r}, which cannot be the base of a record's identifier. "
            "Write http:// or https://, then a lower-case host name (and a port only "
            "if your site needs one), and nothing after it: http://janedoe-art.com")
    scheme, host, port = m.groups()
    if port == _DEFAULT_PORT[scheme]:
        raise ValueError(
            f"`domain` is {raw!r}: port {port} is what {scheme} already means, "
            f"so leave it out: {scheme}://{host}")
    if host == _COMMONS_HOST:
        return COMMONS
    return value


def configure(raw) -> str:
    """Set the collection's own base from the `domain` setting; returns it."""
    global _own
    _own = check_domain(raw)
    from rdf import prefixes
    prefixes.NS_MAP["work"] = work_ns()
    return _own


def own() -> str:
    return _own


def work_ns() -> Namespace:
    return Namespace(f"{_own}/work/")


def commons_work_ns() -> Namespace:
    return Namespace(f"{COMMONS}/work/")


def _site(uri: str):
    """(host, port) of an http(s) URI, scheme-insensitive, or None."""
    try:
        p = urlparse(str(uri))
        if p.scheme not in ("http", "https") or not p.hostname:
            return None
        return p.hostname.lower(), p.port
    except ValueError:
        return None


def is_internal(uri) -> bool:
    """True for an address under the commons or under the collection's own base.

    Compares the parsed host and port, never a substring: until 5.2.0 any URI
    merely CONTAINING "visualartsdna.org" counted, including
    http://example.com/?x=visualartsdna.org.
    """
    site = _site(uri)
    if site is None:
        return False
    host, port = site
    if host == _COMMONS_HOST and port is None:
        return True
    own_site = _site(_own)
    return own_site is not None and site == own_site


def to_path(uri) -> str:
    """Root-relative path for an internal address; external ones unchanged."""
    return urlparse(str(uri)).path if is_internal(uri) else str(uri)


def rehost(uri: str, host: str) -> str:
    """An internal address moved onto this server's `host`; external unchanged."""
    if not is_internal(uri):
        return uri
    p = urlparse(str(uri))
    return host.rstrip("/") + p.path + (f"?{p.query}" if p.query else "")


def resolve_work(local: str, instances: Graph | None) -> URIRef:
    """The IRI for /work/{local}: the collection's own record, else the commons'.

    Existence is decided in the NON-inferred instances store. The inferred store
    types every IRI that is merely mentioned as rdfs:Resource, so a stray
    reference would pass for a record (cross-review objection A). With neither
    present, the collection's own IRI.
    """
    mine = URIRef(str(work_ns()) + local)
    if instances is None or _own == COMMONS:
        return mine
    if (mine, None, None) in instances:
        return mine
    shared = URIRef(str(commons_work_ns()) + local)
    if (shared, None, None) in instances:
        return shared
    return mine


def own_work_count(instances: Graph) -> tuple[int, int]:
    """(works in the data, how many are under the collection's own base).

    Works state vad:CreativeWork (DATA_GUIDE "Types"), so the non-inferred
    store is enough. Used by the startup warning.
    """
    cw = URIRef("http://visualartsdna.org/model/CreativeWork")
    works = [s for s in instances.subjects(RDF.type, cw) if isinstance(s, URIRef)]
    base = str(work_ns())
    return len(works), sum(1 for w in works if str(w).startswith(base))
