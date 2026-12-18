"""Primary route handlers and FastAPI app factory — port of Servlet.groovy.

Page-rendering routes (gallery, browser, etc.) are stubs returning 200 until
Stage 3.  Routing, static file mounts, and proxy wiring are fully configured.
"""

import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Scope, Receive, Send

from server import Server
from rdf.prefixes import bind_standard_prefixes
from util import metrics
from util.html_template import head, tail
from util.logging import log_err
import servlet_base
from services import about as about_svc
from services import agent_client as agent_client_svc
from services import explore as explore_svc
from services import model_viewer as model_viewer_svc
from services import sparql_browser as sparql_browser_svc
from services import vocab_tree as vocab_tree_svc


MOBILE_RE = re.compile(
    r"Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini", re.IGNORECASE
)


def _is_mobile(request: Request) -> bool:
    ua = request.headers.get("user-agent", "")
    return bool(MOBILE_RE.search(ua))


FORMAT_MIME = {
    "ttl":       "text/turtle",
    "rdf/xml":   "application/rdf+xml",
    "xml":       "application/rdf+xml",
    "n-triples": "application/n-triples",
    "n3":        "text/n3",
    "jsonld":    "application/ld+json",
    "json-ld":   "application/ld+json",
}

# Map Accept header MIME types back to our format keys
_ACCEPT_MAP = {v: k for k, v in FORMAT_MIME.items()}
# Prefer canonical keys when multiple keys share the same MIME
_ACCEPT_MAP["application/rdf+xml"]  = "rdf/xml"
_ACCEPT_MAP["application/ld+json"]  = "jsonld"

# RDFLib format string for each of our keys
_RDFLIB_FMT = {
    "ttl":       "turtle",
    "rdf/xml":   "xml",
    "xml":       "xml",
    "n-triples": "nt",
    "n3":        "n3",
    "jsonld":    "json-ld",
    "json-ld":   "json-ld",
}


class LoopbackHostGuard:
    """ASGI middleware: refuse (421) any request whose Host is not this machine."""

    def __init__(self, app: ASGIApp, port: int):
        self.app, self.port = app, port

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] in ("http", "websocket"):
            from util.net import allowed_host
            host = dict(scope.get("headers") or []).get(b"host", b"").decode("latin-1")
            if not allowed_host(host, self.port):
                if scope["type"] == "http":
                    await PlainTextResponse(
                        "Misdirected request: this server answers only to "
                        f"localhost:{self.port}, 127.0.0.1:{self.port} or [::1]:{self.port}",
                        status_code=421)(scope, receive, send)
                return
        await self.app(scope, receive, send)


def build_app(srv: Server) -> FastAPI:
    app = FastAPI(title="CWVA Server", docs_url=None, redoc_url=None, openapi_url=None)
    cfg = srv.cfg

    # ------------------------------------------------------------------
    # Static file mounts
    # ------------------------------------------------------------------
    base_dir = cfg.get("dir", ".")
    dist_dir = Path(base_dir) / "dist"
    html_dir = Path(base_dir) / "html"
    # Project assets shipped with the code, as opposed to user content under
    # cfg.images — e.g. the AI-generated-material label.  Kept in the repo so a
    # fresh clone renders them without depending on synced user content.
    static_dir = Path(base_dir) / "static"

    if dist_dir.exists():
        app.mount("/dist", StaticFiles(directory=str(dist_dir)), name="dist")
    if html_dir.exists():
        app.mount("/html", StaticFiles(directory=str(html_dir)), name="html")
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # ------------------------------------------------------------------
    # Proxy headers — trust X-Forwarded-For from localhost (Caddy etc.)
    # Makes request.client.host the real client IP, not the proxy address.
    # ------------------------------------------------------------------
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=["127.0.0.1"])

    # ------------------------------------------------------------------
    # Loopback-bound servers (the dashboard's cwva-py view) answer only to a
    # Host naming this machine: localhost, 127.0.0.1 or [::1] with the port.
    # Defeats DNS rebinding. Public servers (bindHost not loopback) unaffected.
    # Added last, so it is the outermost layer and also guards static mounts.
    # ------------------------------------------------------------------
    from util.net import is_loopback
    if is_loopback(cfg.get("bindHost")):
        app.add_middleware(LoopbackHostGuard, port=cfg.get("port", 80))

    # ------------------------------------------------------------------
    # Middleware — record metrics on every request (skip images/favicon)
    # ------------------------------------------------------------------
    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next):
        response = await call_next(request)
        # Handlers may override the recorded path via request.state.metrics_path
        # (e.g. catch-all sets it to "/unknownPath" so the actual path is never stored)
        path = getattr(request.state, "metrics_path", request.url.path)
        if metrics.should_record(path, request):
            metrics.record(request, path)
        return response

    # ------------------------------------------------------------------
    # Primary routes
    #
    # Page and RDF-export handlers are plain `def`, not `async def`: they do
    # blocking RDFLib work (SPARQL, serialization), and FastAPI runs a sync
    # handler in its threadpool.  As `async def` that work ran on the event
    # loop itself, so one slow page stalled every other request — /status
    # and /cmd included.
    # ------------------------------------------------------------------

    @app.get("/")
    def home(request: Request, order: str = "Date", artist: str = "all",
                   offset: int = 0, limit: int = 20, page: int = 1):
        mobile = _is_mobile(request)
        return _browse_works_stub(srv, order, artist, offset, limit, page, mobile)

    @app.get("/browseSort")
    def browse_sort(request: Request, order: str = "Date", artist: str = "all",
                          offset: int = 0, limit: int = 20, page: int = 1):
        mobile = _is_mobile(request)
        return _browse_works_stub(srv, order, artist, offset, limit, page, mobile)

    @app.get("/browseFilter")
    def browse_filter(request: Request, order: str = "Date", artist: str = "all",
                             offset: int = 0, limit: int = 20, page: int = 1):
        mobile = _is_mobile(request)
        return _browse_works_stub(srv, order, artist, offset, limit, page, mobile)

    @app.get("/work/{guid}")
    def work_detail(guid: str, request: Request, format: str = ""):
        return _rdf2html_stub(srv, "work", guid, request, format)

    @app.get("/model/{cls}")
    def model_detail(cls: str, request: Request, format: str = ""):
        return _rdf2html_stub(srv, "model", cls, request, format)

    @app.get("/thesaurus/{term}")
    def thesaurus_detail(term: str, request: Request, format: str = ""):
        return _rdf2html_stub(srv, "thesaurus", term, request, format)

    # ops: and tko: IRIs are linked from records like any other; until 5.2.2
    # they rendered as /operations/... and /takeout/... links with no route.
    @app.get("/operations/{term}")
    def operations_detail(term: str, request: Request, format: str = ""):
        return _rdf2html_stub(srv, "operations", term, request, format)

    @app.get("/takeout/{term}")
    def takeout_detail(term: str, request: Request, format: str = ""):
        return _rdf2html_stub(srv, "takeout", term, request, format)

    @app.get("/thesaurus")
    def thesaurus_endpoint(request: Request, format: str = ""):
        if srv.dbm is None:
            return PlainTextResponse("data store not yet loaded", status_code=503)
        return _serve_graph(srv.dbm.vocab, request, format)

    @app.get("/data")
    def data_endpoint(request: Request, format: str = ""):
        if srv.dbm is None:
            return PlainTextResponse("data store not yet loaded", status_code=503)
        return _serve_graph(srv.dbm.data, request, format)

    @app.get("/model")
    @app.get("/schema")
    def model_ttl(request: Request, format: str = ""):
        if srv.dbm is None:
            return PlainTextResponse("data store not yet loaded", status_code=503)
        return _serve_graph(srv.dbm.schema, request, format)

    @app.get("/rdfs")
    def rdfs_endpoint(request: Request, format: str = ""):
        if srv.dbm is None:
            return PlainTextResponse("rdfs store not yet loaded", status_code=503)
        return _serve_graph(srv.dbm.rdfs, request, format)

    @app.get("/vocab")
    def vocab_endpoint(request: Request, format: str = ""):
        if srv.dbm is None:
            return PlainTextResponse("vocab store not yet loaded", status_code=503)
        return _serve_graph(srv.dbm.vocab, request, format)

    @app.get("/vocabTree")
    def vocab_tree(request: Request):
        if srv.dbm is None:
            return _html(head(cfg["host"], server=srv) + "<p>Data not yet loaded.</p>" + tail())
        return _html(vocab_tree_svc.get(srv))

    @app.get("/agentClient")
    def agent_client(request: Request):
        return _html(agent_client_svc.get(srv))

    @app.get("/explore")
    def explore(request: Request):
        if srv.dbm is None:
            return _html(head(cfg["host"], server=srv) + "<p>Data not yet loaded.</p>" + tail())
        return _html(explore_svc.get(srv, _is_mobile(request)))

    @app.get("/about")
    def about(request: Request):
        return _html(about_svc.get(srv))

    @app.get("/modelviewer")
    def modelviewer(request: Request, work: str = "", bkg: str = ""):
        if srv.dbm is None or not work:
            host = srv.cfg.get("host", "")
            return _html(head(host, server=srv) + "<p>No work specified.</p>" + tail())
        mobile = _is_mobile(request)
        return _html(model_viewer_svc.get(srv, work, bkg, mobile))

    # --- temporary error-handler smoke tests (comment out after verifying) ---
    #@app.get("/boom500")
    #async def boom500():
    #    raise RuntimeError("deliberate 500 test")
    # -------------------------------------------------------------------------
    #@app.get("/boom404")
    #async def boom404():
    #    from fastapi import HTTPException
    #    raise HTTPException(status_code=404)
    # -------------------------------------------------------------------------

    # ------------------------------------------------------------------
    # /sparql — built-in browser (timeout + row cap + rate limit)
    # ------------------------------------------------------------------

    @app.get("/sparql")
    async def sparql_browser(request: Request):
        mobile = _is_mobile(request)
        result = await sparql_browser_svc.process(srv, request, mobile)
        if isinstance(result, str):
            return _html(result)
        return result  # Response (e.g. 429)

    # ------------------------------------------------------------------
    # Secondary routes (servlet_base)
    # ------------------------------------------------------------------
    app.include_router(servlet_base.router)

    # ------------------------------------------------------------------
    # Exception handlers — styled HTML error pages
    # ------------------------------------------------------------------

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            body = head(cfg.get("host", ""), server=srv) + """
<h2>Page Not Found</h2>
<p>The page you requested doesn't exist.</p>
<p><a href="/">Return to Gallery</a></p>
""" + tail()
        else:
            body = head(cfg.get("host", ""), server=srv) + f"""
<h2>Error {exc.status_code}</h2>
<p>{exc.detail}</p>
""" + tail()
        return Response(content=body, media_type="text/html; charset=utf-8",
                        status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        log_err(f"Unhandled error on {request.url.path}: {exc}")
        body = head(cfg.get("host", ""), server=srv) + """
<h2>Server Error</h2>
<p>Something went wrong. Please try again.</p>
""" + tail()
        return Response(content=body, media_type="text/html; charset=utf-8", status_code=500)

    # FastAPI does not derive HEAD from GET, so every page answered 405 to the
    # HEAD requests uptime monitors and crawlers send — including HEAD / on the
    # home page. Add HEAD to each GET route once, after registration.
    # /media declares its own HEAD handler and is already correct.
    from fastapi.routing import APIRoute
    for route in app.routes:
        if isinstance(route, APIRoute) and "GET" in route.methods:
            route.methods = set(route.methods) | {"HEAD"}

    return app


# ---------------------------------------------------------------------------
# Page helpers
# ---------------------------------------------------------------------------

def _html(body: str) -> Response:
    return Response(content=body, media_type="text/html; charset=utf-8")


def _resolve_format(request: Request, fmt_param: str) -> str:
    """Return a FORMAT_MIME key from ?format= param, then Accept header, else ''."""
    if fmt_param:
        return fmt_param.lower()
    accept = request.headers.get("accept", "")
    for mime, key in _ACCEPT_MAP.items():
        if mime in accept:
            return key
    return ""


def _serve_graph(g, request: Request, fmt_param: str = "") -> Response:
    """Serialize an RDFLib graph with format negotiation.

    Resolution order: ?format= query param → Accept header → Turtle default.
    """
    fmt = _resolve_format(request, fmt_param)
    rdflib_fmt = _RDFLIB_FMT.get(fmt, "turtle")
    mime = FORMAT_MIME.get(fmt, "text/turtle")
    bind_standard_prefixes(g)
    content = g.serialize(format=rdflib_fmt)
    return Response(content=content, media_type=mime)


def _browse_works_stub(srv: Server, order, artist, offset, limit, page, mobile) -> Response:
    if srv.dbm is None:
        host = srv.cfg["host"]
        return _html(head(host, server=srv) + "<p>Data not yet loaded.</p>" + tail())
    from services.browse_works import build_page
    return _html(build_page(srv, order, artist, offset, limit, page, mobile))


def _rdf2html_stub(srv: Server, ns: str, guid: str, request: Request, fmt: str) -> Response:
    if srv.dbm is None:
        host = srv.cfg["host"]
        return _html(head(host, server=srv) + "<p>Data not yet loaded.</p>" + tail())

    # An identifier that cannot form a valid IRI is a bad request, not a server
    # fault — reject it as 404 rather than letting the SPARQL parser raise.
    from rdf.query_support import QuerySupport, _valid_local_name, describes, detail_iri
    if not _valid_local_name(guid):
        raise StarletteHTTPException(status_code=404, detail="Not found")

    # The path names exactly one IRI (detail_iri); if this site holds nothing
    # about it, the resource is not here: 404, for the page and for ?format=
    # alike.  Until 5.2.2 this answered 200 with an empty page or document.
    if not describes(srv.dbm, detail_iri(ns, guid)):
        raise StarletteHTTPException(status_code=404, detail="Not found")

    fmt = _resolve_format(request, fmt)
    if fmt in FORMAT_MIME:
        qs = QuerySupport(srv.dbm.rdfs)
        g = qs.get_one_instance_model(ns, guid)
        return _serve_graph(g, request, fmt)

    from services.rdf2html import process
    mobile = _is_mobile(request)
    host = srv.cfg["host"]
    body = process(srv, ns, guid, host, mobile)
    return _html(body)
