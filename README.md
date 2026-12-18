# CWVA Python Server

Python/FastAPI server for [VisualArtsDNA](https://visualartsdna.org) — a single server
handling all HTML pages, RDF data, static assets, and AI agent proxy.

---

## A CWVA deployment

A CWVA deployment has two parts. **cwva-py publishes** the collection: the gallery, the work pages, the linked data. **The [CWVA dashboard](https://github.com/visualartsdna-org/cwva-dashboard) is where the collection is made and kept right**: forms for works, artists and artist profiles; annotation from the shared thesaurus; checks on every record against the ontology and the collection's own rules; a review of exactly what will change before anything is published; a history of published changes, so one can be rolled back; provenance and storage records; and optional AI-assisted analysis of criticism. It runs on your own computer, never on the public server, and writes to the folder, git repository or bucket that cwva-py reads. **Every deployment should include it.** Writing Turtle by hand remains possible, but it gets none of those checks. Start with [START_HERE.md](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/START_HERE.md).

The dashboard needs Linux or Windows 11 with WSL2, Python 3.11+, git, and cwva-py
5.2.0 or later. It listens on
`localhost` only (port 8100). Its AI-assisted steps are optional and need an API key.
It does not replace cwva-py, which still serves the public site.

cwva-py never changes your records. At first start it may fetch the reference ontology
and thesaurus into empty folders; with a bucket, its local folders are a copy it
refreshes from the bucket.

---

## Quick Start

### Folder layout

```
~/cwva-py/
├── main/           # this repo (cwvaServer-py)
├── metacontent/    # shared ontology — model/ and vocab/
│   ├── model/
│   └── vocab/
├── content/        # your data — git repo
│   ├── data/       # artwork TTL files
│   ├── tags/       # tag TTL files
│   ├── documents/  # Markdown and PDF documents
│   ├── images/     # images (excluded from git — see content/.gitignore)
│   └── provenance/ # placeholder for future expansion
├── dashboard/      # the CWVA dashboard (its own repository)
├── inbox/          # the dashboard's drop folder, for files the forms use
└── thumbnails/     # auto-generated — not in git, not in content/
```

`metacontent/model/` and `metacontent/vocab/` are populated automatically
from `referenceModel` (visualartsdna.org) on first startup if empty. Most
users need no action here. Advanced users can optionally clone the
`cwvaMetacontent` repository into `~/cwva-py/metacontent/` for version control
or community participation in ontology development.

### Local deployment (no cloud storage)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp config/serverCwva.example.rson config/serverCwva.rson
# Edit serverCwva.rson — set paths to match your ~/cwva-py/ layout:
#   "model":     "/home/you/cwva-py/metacontent/model"
#   "vocab":     "/home/you/cwva-py/metacontent/vocab"
#   "data":      "/home/you/cwva-py/content/data"
#   "tags":      "/home/you/cwva-py/content/tags"
#   "documents": "/home/you/cwva-py/content/documents"
#   "images":    "/home/you/cwva-py/content/images"
#   "thumbnails":"/home/you/cwva-py/thumbnails"
#   "cloud": null
.venv/bin/python main.py -cfg config/serverCwva.rson
```

Then install the dashboard ([START_HERE.md](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/START_HERE.md)) to create records. Placing TTL
files in `content/data/` and `content/tags/` by hand also works ([DATA_GUIDE.md](DATA_GUIDE.md)).
No `GCP_BUCKET` env var needed.
The ontology is fetched automatically from `referenceModel` on first startup.

### GCP-backed deployment

```bash
export GCP_BUCKET=your-bucket-name
cp config/serverCwva.example.rson config/serverCwva.rson
# Edit serverCwva.rson:
#   "cloud": {"src": "ttl"}
#   set the model/vocab/data/tags paths as in the local example above —
#   bucket blobs are routed to them by name (ttl/model/cwva.ttl → "model" path)
.venv/bin/python main.py -cfg config/serverCwva.rson
```

TTL files sync from the bucket at startup and on every `/refresh`. Images and
documents are fetched on demand and cached locally.

---

## Requirements

- Python 3.11+
- GCP Application Default Credentials: `gcloud auth application-default login`

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Debian and Ubuntu need the `python3-venv` package, and recent releases refuse a
system-wide `pip install`. `.venv/` is ignored by git. Commands below written as
`python` assume it is active: `source .venv/bin/activate`.

---

## Environment Variables

Never stored in config files or committed to git.

| Variable | Required | Purpose |
|---|---|---|
| `GCP_BUCKET` | When `cloud` is configured | GCP bucket name for TTL/image/document sync |
| `ANTHROPIC_API_KEY` | When `agentUrl` is configured | Anthropic API key (used by the agent service, not the server directly) |

```bash
export GCP_BUCKET=your-bucket-name
export ANTHROPIC_API_KEY=your-anthropic-key
```

---

## Running

```bash
python main.py -cfg config/serverCwva.rson
```

Copy `config/serverCwva.example.rson` to `config/serverCwva.rson` and fill in values
for your environment. The config file is excluded from git via `.gitignore`.

### `--test` mode (development)

```bash
python main.py -cfg config/serverCwva.rson --test
```

Use `--test` on development servers. When set, the server does **not** upload its
metrics snapshot to `gs://<GCP_BUCKET>/stats/` on `cestfini` shutdown — that folder
is reserved for production data. The metrics are still dumped to the log at shutdown,
so they remain available in dev. Without `--test`, a server with `GCP_BUCKET` defined
writes `stats/metrics-<timestamp>.json` to the bucket on every graceful shutdown.

To bind port 80 on Linux as a non-root user, grant the capability once:

```bash
sudo setcap 'cap_net_bind_service=+ep' $(which python3)
```

Or run behind a reverse proxy (nginx, etc.) on a high port.

---

## Configuration

RSON is JSON with `#` comment support. See `config/serverCwva.example.rson` for a
fully annotated template. Key fields:

| Field | Type | Description |
|---|---|---|
| `port` | int | Port to listen on (80 for production) |
| `host` | string | Public base URL of this server, no trailing slash |
| `dir` | string | Base directory for static assets and `res/`; use `"."` |
| `cloud` | object | GCP sync: `{"src": "bucket-prefix"}`, or `null` for local-only. Blobs route to the `model`/`vocab`/`data`/`tags` paths below by name |
| `referenceModel` | string | Live CWVA server to fetch ontology and vocabulary from when `model`/`vocab` are empty; `null` to manage them yourself |
| `data` | string | Absolute path to artwork instance TTL folder |
| `model` | string | Absolute path to ontology TTL folder |
| `vocab` | string | Absolute path to vocabulary TTL folder |
| `tags` | string | Absolute path to tag TTL folder |
| `images` | string | Absolute path to images cache folder |
| `media` | string | Optional folder for video served by `/media`; falls back to `images` when unset |
| `thumbnails` | string | Absolute path to thumbnails cache folder |
| `documents` | string | Absolute path to documents cache folder |
| `domain` | string | The collection's own base, for its works, images and documents (e.g. `http://janedoe-art.com`). Absent or blank: `http://visualartsdna.org`. The ontology and thesaurus are always `http://visualartsdna.org`. `http://` or `https://`, a lower-case host, an optional port, nothing after; an unusable value stops startup with what to write |
| `verbose` | bool | Log every request path to stdout (default: `false`) |
| `clobber` | bool | Overwrite local files on GCP sync (default: `false`) |
| `multithreaded` | bool | Parallel threads for GCP TTL sync (default: `false`) |
| `primaryHost` | bool | Reserved for multi-host deployments |
| `sparql` | bool | Enable the SPARQL browser at `/sparql` (default: `false`) |
| `agentUrl` | string | AI agent base URL; omit to disable the Ask page |
| `agentTimeout` | int | Seconds to wait for agent response (default: `60`) |
| `aiNoticeText` | string | Wording of the AI-generated content notice (default `AI-generated material`); `""` suppresses it |
| `aiNoticeIcon` | string | Label image for that notice (default `/static/ai-generated-label.png`); `""` renders text only |
| `welcomeText` | string | Gallery home page welcome paragraph (falls back to the VisualArtsDNA default) |
| `contactEmail` | string | Footer email address (default: `visualartsdna@gmail.com`) |
| `copyrightName` | string | Name in the footer copyright line (default: `visualartsdna.org`) |
| `bindHost` | string | Address to listen on (default `0.0.0.0`, every interface). The dashboard's cwva-py view sets `127.0.0.1`. When it is a loopback address, the server also answers only to a `Host` of `localhost`, `127.0.0.1` or `[::1]` with its port (421 otherwise), against DNS rebinding |
| `provenance` | string | Optional provenance folder. Loaded **only** when `bindHost` is a loopback address (`127.0.0.1`, `::1`; not the name `localhost`), so provenance is never published; used by the dashboard's cwva-py view |

### ~/.secrets.rson

Required for token-authenticated `/cmd` commands. Create this file
in your home directory on every machine that will run the server
or send admin commands:

```json
{
  "secrets": {
    "phrase": "your-secret-phrase"
  }
}
```

Never committed to git — lives only on the server and on any
machine running `cwva_cmd.py`. Choose any phrase; it must match
on both ends. A `#` inside the phrase is fine from 5.1.9.

Clients send the token in the `X-CWVA-Token` request header, which keeps it out of
the access log. From 5.2.0 it is accepted nowhere else: `?token=` in the URL is
refused. `cwva_cmd.py`, `metricsCompiler.py` and the dashboard (1.0.5 and later)
send the header.

---

## Tools

### cwva_cmd.py

Standalone admin utility for sending token-authenticated commands
to the server. Lives in `tools/` inside the server repo.

```bash
python ~/cwva-py/main/tools/cwva_cmd.py refresh  -H http://your-server -p 8080
python ~/cwva-py/main/tools/cwva_cmd.py cestfini -H http://your-server -p 8080
python ~/cwva-py/main/tools/cwva_cmd.py status   -H http://your-server -p 8080
# Token-authenticated. Queries server OS health remotely —
# system load, Python/Java processes, disk, logs, error count.

# Or set env var to avoid typing --cfg every time
export CWVA_CFG=~/cwva-py/main/config/serverCwva.rson
python ~/cwva-py/main/tools/cwva_cmd.py status
```

Requires `~/.secrets.rson` with the same phrase as the server.
No dependencies outside the Python standard library.

### vmwatch.py

Health check for the server host, run from cron. Checks the server process,
memory, disk, load, `/status` and the gallery on localhost, the triple count of
the last data load, new errors in `err.log`, and traffic. Emails when an alert
starts, every 6 hours while it lasts, and when it clears. Expects the server's
`out.log` and `err.log` in the repo directory, as written by `start.s`.

```bash
python3 tools/vmwatch.py --dry-run      # report only
python3 tools/vmwatch.py --test-email   # check SMTP settings
```

Setup is in [installOptions.md](installOptions.md#monitoring). Thresholds can be
overridden with a `"vmwatch"` section in `serverCwva.rson`.

---

## Production Deployment (Caddy)

The server runs on an internal port (e.g. 8080) behind [Caddy](https://caddyserver.com),
which handles TLS termination, automatic Let's Encrypt certificates, and HTTP→HTTPS redirect.

**Caddyfile:**
```
visualartsdna.org {
    reverse_proxy localhost:8080
}
```

**`serverCwva.rson` for production:**
```json
{
  "port": 8080,
  "host": "https://visualartsdna.org",
  "domain": "http://visualartsdna.org"
}
```

Set `host` to the public-facing HTTPS URL, not the internal port. This value is used
in nav links and URI rehosting — if it points to `localhost:8080` the rendered HTML
will contain URLs clients cannot reach.

The server trusts `X-Forwarded-For` from `127.0.0.1` (Caddy), so client IPs are
recorded correctly in metrics and rate limiting applies per real IP, not Caddy's address.

---

## Routes

### HTML Pages

| Route | Description |
|---|---|
| `GET /` | Gallery — paginated artwork grid, sort by Date or Title |
| `GET /browseSort` | Gallery re-sort (`?order=Date\|Title`) |
| `GET /browseFilter` | Gallery filter (`?artist=all\|name`) |
| `GET /work/{guid}` | Artwork detail page |
| `GET /model/{class}` | Ontology class detail page |
| `GET /thesaurus/{term}` | Thesaurus term detail page |
| `GET /vocabTree` | Concepts / vocabulary tree |
| `GET /explore` | Explore — Cytoscape graphs, collections, data visualizations |
| `GET /sparql` | Built-in SPARQL browser (rate-limited, timeout-guarded) |
| `GET /agentClient` | Ask/AI page (requires `agentUrl`) |
| `GET /about` | About page |
| `GET /modelviewer` | 3D GLB viewer — `?work=work:guid`, optional `?selectBkgnd=uri` |
| `GET /guid` | UUID generator utility — new UUID on each load, copy button |

### RDF Data Endpoints

All detail routes (`/work/`, `/model/`, `/thesaurus/`) support RDF format negotiation
via `?format=` or `Accept` header: `ttl`, `rdf/xml`, `n-triples`, `n3`, `jsonld`.

| Route | Description |
|---|---|
| `GET /model` | Schema/ontology store (Turtle default) |
| `GET /schema` | Alias for `/model` — Groovy server compatibility |
| `GET /vocab` | Vocabulary store |
| `GET /thesaurus` | Alias for `/vocab` |
| `GET /data` | Merged instance+tag+vocab store |
| `GET /rdfs` | RDFS-inferred store |
| `GET,POST /sparqlEndpoint` | SPARQL 1.1 SELECT endpoint — returns `application/sparql-results+json`; 10s timeout (408), 10,000-row cap, updates refused (403) |

### Static and Binary Assets

| Route | Description |
|---|---|
| `GET /dist/*` | JS bundles (served from `{dir}/dist/`) |
| `GET /html/*` | Static HTML files (served from `{dir}/html/`) |
| `GET /static/*` | Project assets shipped with the code (served from `{dir}/static/`) |
| `GET /images/*` | Images (jpg, png, gif, webp, glb, ico, usdz) — on-demand GCP fetch |
| `GET,HEAD /media/*` | Video (mp4, webm, m4v, mov, ogv) — streamed with HTTP Range support so browsers can seek |
| `GET /thumbnails/*` | Resized thumbnails (≤700 px wide) — built from the local image, else fetched from GCP; rebuilt when the local image is newer; 404 if one cannot be made |
| `GET /documents/*` | PDF and Markdown documents — on-demand GCP fetch |
| `GET /favicon.ico` `/favicon.png` | Favicon |

### Operations

| Route | Description |
|---|---|
| `GET /status` | Health check — `{"status": "ok"}` |
| `GET /status/os` | Token-validated OS health — system, processes, disk, logs, error count (JSON) |
| `GET /metrics` | Token-validated JSON dump of in-memory request metrics (keyed by visitor IP, so not public) |
| `GET /metricTables` | Metrics dashboard HTML (served from GCS `stats/chart.html`) |
| `GET /explore/graph-data` | Cytoscape node/edge JSON for Explore page |
| `GET /md2html?doc={iri}` | Render a Markdown document from its own address (this collection's or visualartsdna.org's), with raw HTML escaped; the page shows the document's IRI |
| `POST /agent/query` | Proxy to `agentUrl`; rate-limited 10 req/10 min/IP |
| `GET /refresh` | 403 — use `/cmd?cmd=refresh` |
| `GET /cestfini` | 403 — use `/cmd?cmd=cestfini` |
| `GET /cmd?cmd={c}` | Token-validated (`X-CWVA-Token` header) commands: `refresh` (reload data; 409 `{"status": "busy", …}` if one is already running), `cestfini` (push metrics + shutdown) |

---

## Project Structure

```
cwva-server/
├── main.py                    # entry point
├── server.py                  # Server singleton (cfg, dbm, started_at)
├── servlet.py                 # primary routes + FastAPI app factory
├── servlet_base.py            # secondary routes + static asset handlers
├── requirements.txt
├── config/
│   └── serverCwva.example.rson   # config template
├── rdf/
│   ├── db_mgr.py              # TTL loading, RDFS inference, SKOS rules, Policy
│   ├── query_support.py       # all SPARQL queries
│   ├── prefixes.py            # namespace prefixes + FOR_QUERY string
│   └── policy.py              # SPARQL UPDATE runner
├── services/
│   ├── browse_works.py        # Gallery page
│   ├── rdf2html.py            # detail page (works, model classes, thesaurus terms)
│   ├── sparql_browser.py      # built-in SPARQL browser
│   ├── explore.py             # Explore page (Cytoscape graphs + collections)
│   ├── vocab_tree.py          # Concepts page
│   ├── about.py               # About page
│   ├── agent_client.py        # Ask/AI page
│   └── model_viewer.py        # 3D GLB viewer (/modelviewer)
├── tools/
│   ├── cwva_cmd.py            # standalone admin CLI (refresh, cestfini, status)
│   ├── metricsCompiler.py     # nightly metrics dashboard; production cron
│   └── vmwatch.py             # cron health check with email alerts
├── util/
│   ├── rson.py                # RSON config loader
│   ├── gcp.py                 # GCP bucket sync, on-demand fetch, metrics push
│   ├── reference.py           # referenceModel ontology/vocab bootstrap fetch
│   ├── html_template.py       # HTML head/nav/tail templates
│   ├── metrics.py             # request metrics and UA classifier
│   ├── logging.py             # log_out() → stdout, log_err() → stderr (ISO 8601)
│   └── token.py               # /cmd token validation
└── res/
    ├── Policy.upd             # SPARQL UPDATE policy (not committed)
    ├── servletPolicy.rson     # path policy config
    └── *.shacl                # SHACL validation shapes
```

---

## Architecture

```
Client
  │
  ▼
CWVA Server  (Python/FastAPI)
  ├── HTML pages — RDFLib SPARQL queries → rendered HTML
  ├── RDF stores — RDFS inference via owlrl, SKOS rules, Policy UPDATEs
  ├── Static assets — on-demand GCP fetch + local cache
  ├── SPARQL browser — built-in, rate-limited, timeout-guarded
  └── AI agent proxy — /agent/query → agentUrl
```

The RDF data layer loads at startup: instance TTL files are merged with vocabulary
and ontology, RDFS inference is applied, then SKOS rules and Policy UPDATEs run.
The resulting `rdfs` graph is the primary query target for all page rendering.

---

## Data Model

The server loads six RDF stores:

| Store | Source | Purpose |
|---|---|---|
| `instances` | `cfg.data` | Artwork instance files |
| `tags` | `cfg.tags` | Tag files |
| `vocab` | `cfg.vocab` | SKOS vocabulary files |
| `schema` | `cfg.model` | Ontology (cwva.ttl, entity.ttl, etc.) |
| `data` | instances + tags + vocab | Merged, non-inferred |
| `rdfs` | all of the above + inference | Primary query target |

---

## Ontology and Vocabulary

The ontology and vocabulary are also served as linked data:

- Ontology documentation: [LODE server](https://lode.opencitations.net/extract?read_as=owl&url=https://visualartsdna.org/model)
- Ontology RDF: `/model` (Turtle) or with `?format=` for other serializations
- Vocabulary RDF: `/vocab`
- Archived at: [DBpedia Archivo](https://archivo.dbpedia.org/info?o=http://visualartsdna.org/model/)

## Getting Help
**Managing data** — the [CWVA dashboard](https://github.com/visualartsdna-org/cwva-dashboard); start with [START_HERE.md](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/START_HERE.md).

**Sample Data** — see DATA_GUIDE.md for sample data and data development best practices.

**Deployment problems** — server won't start, config issues, 
path errors:  
Share your `serverCwva.rson` (remove any API keys), the startup 
log output, your OS, and Python version with Claude.

**Development and extension** — modifying or extending the code:  
Share `CLAUDE.md` with Claude for full architecture context, 
key decisions, and implementation notes.


