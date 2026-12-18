"""A page address names exactly one IRI, and a link opens the resource it names.

Ledger L-0120, L-0124, L-0129 (cwva-py 5.2.2). Only the collection's own base
is internal; on the reference site the own base is the commons, so nothing
changes there. On a collection with its own domain every commons IRI is shown
in full and links to visualartsdna.org.

Run: python -m unittest discover -s tests
"""

import unittest

from rdf import bases
from rdf.query_support import detail_iri

COMMONS = "http://visualartsdna.org"
OWN = "http://janedoe-art.com"


class _Base(unittest.TestCase):
    domain = None

    def setUp(self):
        bases.configure(self.domain)

    def tearDown(self):
        bases.configure(None)


class ReferenceSite(_Base):
    """own = commons: every visualartsdna.org IRI is local, as before 5.2.2."""

    def test_commons_terms_are_local(self):
        for iri, path in [
            (f"{COMMONS}/work/abc", "/work/abc"),
            (f"{COMMONS}/thesaurus/Glazing", "/thesaurus/Glazing"),
            (f"{COMMONS}/model/CreativeWork", "/model/CreativeWork"),
            (f"{COMMONS}/operations/Status", "/operations/Status"),
            (f"{COMMONS}/images/blue.jpg", "/images/blue.jpg"),
        ]:
            self.assertEqual(bases.to_path(iri), path)

    def test_paths_name_commons_iris(self):
        self.assertEqual(str(detail_iri("thesaurus", "Glazing")),
                         f"{COMMONS}/thesaurus/Glazing")
        self.assertEqual(str(detail_iri("model", "CreativeWork")),
                         f"{COMMONS}/model/CreativeWork")
        self.assertEqual(str(detail_iri("operations", "Status")),
                         f"{COMMONS}/operations/Status")

    def test_https_commons_is_the_same_site(self):
        self.assertEqual(bases.to_path("https://visualartsdna.org/work/x"), "/work/x")

    def test_external_unchanged(self):
        self.assertEqual(bases.to_path("https://schema.org/image"), "https://schema.org/image")
        self.assertEqual(bases.to_path("http://example.com/?x=visualartsdna.org"),
                         "http://example.com/?x=visualartsdna.org")


class OwnDomainSite(_Base):
    """own ≠ commons: only the own base is local; the commons links out."""

    domain = OWN

    def test_own_iris_are_local(self):
        self.assertEqual(bases.to_path(f"{OWN}/work/abc"), "/work/abc")
        self.assertEqual(bases.to_path(f"{OWN}/images/blue.jpg"), "/images/blue.jpg")
        self.assertEqual(bases.to_path(f"{OWN}/thesaurus/Glazing"), "/thesaurus/Glazing")

    def test_commons_iris_link_to_themselves(self):
        for iri in (f"{COMMONS}/work/abc", f"{COMMONS}/thesaurus/Glazing",
                    f"{COMMONS}/model/CreativeWork", f"{COMMONS}/images/blue.jpg",
                    f"{COMMONS}/documents/notes.md", f"{COMMONS}/operations/Status"):
            self.assertFalse(bases.is_internal(iri), iri)
            self.assertEqual(bases.to_path(iri), iri)
            self.assertEqual(bases.rehost(iri, "http://localhost:8095"), iri)

    def test_same_file_name_two_iris_two_addresses(self):
        # Rick: "they are differentiated by their respective URLs"
        self.assertNotEqual(bases.to_path(f"{OWN}/images/blue.jpg"),
                            bases.to_path(f"{COMMONS}/images/blue.jpg"))

    def test_paths_name_own_iris_only(self):
        for ns in ("work", "thesaurus", "model", "operations", "takeout"):
            iri = str(detail_iri(ns, "X"))
            self.assertEqual(iri, f"{OWN}/{ns}/X")
            self.assertEqual(bases.to_path(iri), f"/{ns}/X")   # inverse

    def test_rehost_own(self):
        self.assertEqual(bases.rehost(f"{OWN}/documents/a.md", "http://localhost:8095"),
                         "http://localhost:8095/documents/a.md")


class Thumbnails(_Base):
    domain = OWN

    def test_thumbnail_only_for_own_images(self):
        from services.browse_works import _thumbnail_src
        self.assertEqual(_thumbnail_src(f"{OWN}/images/blue.jpg"), "/thumbnails/blue.jpg")
        self.assertEqual(_thumbnail_src(f"{COMMONS}/images/blue.jpg"),
                         f"{COMMONS}/images/blue.jpg")


if __name__ == "__main__":
    unittest.main()
