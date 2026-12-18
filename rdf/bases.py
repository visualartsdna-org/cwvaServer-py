"""The two bases a collection's addresses are built on (cwva-py 5.2.0).

* The COMMONS, ``http://visualartsdna.org``: the shared ontology and
  thesaurus (``model/``, ``thesaurus/``, ``operations/``, ``takeout/``), and
  any record a collection cites from the reference collection.
* The collection's OWN base, the ``domain`` setting: its works, images and
  documents (``work/``, ``images/``, ``documents/``). For the reference
  collection the two are the same.

Only the OWN base is internal (Rick, ledger L-0124). On the reference site the
two bases are the same, so everything stays local. On a collection under its
own domain, every commons IRI (concepts, model terms, works, images,
documents) is external: shown in full and linked to visualartsdna.org itself,
which serves it. A page address names exactly one IRI, and back (L-0120):
`to_path()` and `detail_iri()` in rdf/query_support.py are inverses, with no
fallback from one base to the other.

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
    """True for an address under the collection's own base, and nothing else.

    Compares the parsed host and port, never a substring: until 5.2.0 any URI
    merely CONTAINING "visualartsdna.org" counted, including
    http://example.com/?x=visualartsdna.org.

    Until 5.2.2 the commons counted as internal on every site, so on a
    collection with its own domain <domain>/images/blue.jpg and
    http://visualartsdna.org/images/blue.jpg both became /images/blue.jpg:
    two IRIs behind one address. Now a commons IRI is internal only where the
    commons IS the own base (the reference site).
    """
    site = _site(uri)
    return site is not None and site == _site(_own)


def to_path(uri) -> str:
    """Root-relative path for an internal address; external ones unchanged."""
    return urlparse(str(uri)).path if is_internal(uri) else str(uri)


def rehost(uri: str, host: str) -> str:
    """An internal address moved onto this server's `host`; external unchanged."""
    if not is_internal(uri):
        return uri
    p = urlparse(str(uri))
    return host.rstrip("/") + p.path + (f"?{p.query}" if p.query else "")


def own_work_count(instances: Graph) -> tuple[int, int]:
    """(works in the data, how many are under the collection's own base).

    Works state vad:CreativeWork (DATA_GUIDE "Types"), so the non-inferred
    store is enough. Used by the startup warning.
    """
    cw = URIRef("http://visualartsdna.org/model/CreativeWork")
    works = [s for s in instances.subjects(RDF.type, cw) if isinstance(s, URIRef)]
    base = str(work_ns())
    return len(works), sum(1 for w in works if str(w).startswith(base))
