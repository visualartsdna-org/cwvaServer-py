"""The shared test tables (tests/shared/*.json), run against cwva-py's code.

The same files sit in the dashboard's tests/shared/, byte for byte, and its
suite runs its own code over them (agreed in the ledger, L-0066 and L-0068).

    python -m unittest discover -s tests        # from the repository root

PINS records each table's SHA-256. Change a table only together with the
dashboard's copy and a ledger entry naming the old and new hash; then update
the pin here and there. When the dashboard is checked out beside this
repository (../dashboard), the copies are also compared directly.
"""

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "tests" / "shared"
SIBLING = ROOT.parent / "dashboard" / "tests" / "shared"
sys.path.insert(0, str(ROOT))

from util import rson, token  # noqa: E402
from util.net import allowed_host, is_loopback  # noqa: E402

PINS = {
    "domain.json": "08b7261023a822025c47b6cc6991263d97d96e070c455726af00173897de2d98",
    "host.json": "3dcbfa423379c22a2b9e51b0a34c3fa68a8a4f80d44555f378ef5d9e3ae792a9",
    "label.json": "339b73ccad5798817a546dcdb076d2ea3cbc4ecfaa1f0fc7df04cf0e0e608c56",
    "loopback.json": "37a762a97817a5b14ee220af990fd37949ada216ff715f403a6e482f625b518d",
    "rson.json": "b8948f6f7a85846702a34e69967763ec02dd7a2614ce8d4d3ae1be70d26a5ef4",
    "token.json": "724707031238f1e5166ec112fb6def9680e05e8551dc165b3bd54427c4a1207e",
}


def _table(name):
    return json.loads((SHARED / name).read_text(encoding="utf-8"))


def _tool(name):
    """A standalone tool, imported from its file."""
    path = ROOT / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_tool_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Pins(unittest.TestCase):
    def test_each_table_matches_its_pin(self):
        for name, pin in PINS.items():
            digest = hashlib.sha256((SHARED / name).read_bytes()).hexdigest()
            self.assertEqual(digest, pin, f"{name} changed: update both repos and the ledger")

    def test_sibling_copies_are_identical(self):
        if not SIBLING.is_dir():
            self.skipTest("no dashboard checkout beside this repository")
        for name in PINS:
            other = SIBLING / name
            if other.exists():
                self.assertEqual((SHARED / name).read_bytes(), other.read_bytes(),
                                 f"{name} differs from the dashboard's copy")


class Rson(unittest.TestCase):
    """util/rson.py and the inline parsers in the standalone tools."""

    def setUp(self):
        self.loaders = {"util.rson": rson.load}
        for tool in ("cwva_cmd", "metricsCompiler", "vmwatch"):
            mod = _tool(tool)
            self.loaders[tool] = (lambda p, f=mod.rson_load: f(Path(p))) if tool == "vmwatch" \
                else mod.rson_load

    def test_cases(self):
        for case in _table("rson.json")["cases"]:
            with tempfile.NamedTemporaryFile("w", suffix=".rson", delete=False,
                                             encoding="utf-8") as f:
                f.write(case["input"])
            for who, load in self.loaders.items():
                with self.subTest(case=case["name"], parser=who):
                    if case.get("error"):
                        with self.assertRaises(ValueError):
                            load(f.name)
                    else:
                        self.assertEqual(load(f.name), case["expect"])
            Path(f.name).unlink()


class Token(unittest.TestCase):
    def setUp(self):
        self.hashers = {"util.token": token.java_hashcode,
                        "cwva_cmd": _tool("cwva_cmd").java_hashcode,
                        "metricsCompiler": _tool("metricsCompiler")._java_hashcode}

    def test_cases(self):
        for case in _table("token.json")["cases"]:
            phrase = case["phrase"]
            if "hashcode" in case:
                for who, h in self.hashers.items():
                    with self.subTest(phrase=phrase, hasher=who):
                        self.assertEqual(h(phrase), case["hashcode"])
            elif "token" in case:
                self.assertEqual(str(case["ms"] * token.java_hashcode(phrase)), case["token"])
            else:
                tok = str(case["token_ms"] * token.java_hashcode(phrase))
                with mock.patch.object(token, "_get_phrase", return_value=phrase), \
                        mock.patch.object(token.time, "time", return_value=case["now_ms"] / 1000):
                    with self.subTest(offset=case["token_ms"] - case["now_ms"]):
                        self.assertEqual(token.validate(tok), case["valid"])

    def test_zero_hashcode_refused(self):
        with mock.patch.object(token, "_hc", return_value=0):
            self.assertFalse(token.validate("123"))


class Label(unittest.TestCase):
    def setUp(self):
        t = _table("label.json")
        self.pattern, self.max, self.cases = re.compile(t["pattern"]), t["max_length"], t["cases"]

    def valid(self, label):
        return 1 <= len(label) <= self.max and bool(self.pattern.fullmatch(label))

    def test_cases(self):
        for case in self.cases:
            with self.subTest(why=case["why"]):
                self.assertEqual(self.valid(case["label"]), case["valid"])

    def test_shacl_uses_the_table(self):
        """Every label pattern in res/*.shacl is the table's, with the same length limits."""
        from rdflib import Graph, Namespace, RDFS
        SH = Namespace("http://www.w3.org/ns/shacl#")
        table = _table("label.json")
        for f in ("works.shacl", "entity.shacl", "skos.shacl"):
            g = Graph().parse(ROOT / "res" / f, format="turtle")
            props = [p for p in g.subjects(SH.path, RDFS.label)]
            self.assertTrue(props, f)
            for p in props:
                with self.subTest(shape=f):
                    self.assertEqual(str(g.value(p, SH.pattern)), table["pattern"])
                    self.assertEqual(int(g.value(p, SH.minLength)), 1)
                    self.assertEqual(int(g.value(p, SH.maxLength)), table["max_length"])


class Domain(unittest.TestCase):
    def test_cases(self):
        from rdf.bases import check_domain
        for case in _table("domain.json")["cases"]:
            with self.subTest(raw=case["raw"]):
                if case["cwva_py"] is None:
                    with self.assertRaises(ValueError):
                        check_domain(case["raw"])
                else:
                    self.assertEqual(check_domain(case["raw"]), case["cwva_py"])


class Host(unittest.TestCase):
    def test_cases(self):
        for case in _table("host.json")["cases"]:
            with self.subTest(host=case["host"]):
                self.assertEqual(allowed_host(case["host"], case["port"]), case["allowed"])


class Loopback(unittest.TestCase):
    def test_cases(self):
        for case in _table("loopback.json")["cases"]:
            with self.subTest(bindHost=case["bindHost"]):
                self.assertEqual(is_loopback(case["bindHost"]), case["loopback"])


if __name__ == "__main__":
    unittest.main()


class Requirements(unittest.TestCase):
    """The installed FastAPI lies inside the range requirements.txt states.

    FastAPI 0.142+ answers every request with 500 alongside the current
    opentelemetry-api (R1-11). A fresh install takes the newest version the
    range allows, so the range is the protection; this test catches an
    environment, or a range, that drifts past it.
    """

    def test_fastapi_within_requirements(self):
        import fastapi
        line = next(l for l in (ROOT / "requirements.txt").read_text().splitlines()
                    if l.strip().startswith("fastapi"))
        ver = tuple(int(x) for x in fastapi.__version__.split(".")[:3])
        for op, bound in re.findall(r"(>=|<)\s*([0-9.]+)", line):
            b = tuple(int(x) for x in bound.split("."))
            b = b + (0,) * (3 - len(b))
            with self.subTest(constraint=op + bound):
                self.assertTrue(ver >= b if op == ">=" else ver < b,
                                f"fastapi {fastapi.__version__} outside {line.strip()}")
