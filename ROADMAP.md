# CWVA Roadmap

Ideas and future directions. Not commitments — priorities will shift.

---

## Immediate (pre-commit) ✓ COMPLETE

- [x] LICENSE — MIT
- [x] git init and initial commit to `visualartsdna-org/cwvaServer-py`

### Notes
- SPARQL Update via `/sparqlEndpoint` is blocked (403). Enable via
  `"sparqlUpdates": true` config when needed — currently no use case.

---

## v5.1 — RELEASED

5.1.0 was the feature release, tagged `v5.1.0`; current is **5.2.2**. See
"Maintenance releases" below for 5.1.1–5.1.9, and v5.2 for 5.2.0–5.2.2.

The feature cycle is documented in **[V5.1PLAN.md](V5.1PLAN.md)** — full design
notes, decisions and verification for each item:

| # | Item |
|---|---|
| 1 | AI-generated content notice — `the:AI` pages, configurable text and icon |
| 2 | Video support — `schema:video`, `/media` route with HTTP Range, native player |
| 3 | Labels instead of CURIs for ObjectProperty values (discrete-anchor rule) |
| 4 | Alphabetical ordering of collection members, ordered in SPARQL |
| 5 | Model/vocabulary label integrity shape — `res/checks/labels.shacl` |

Also delivered in this release:

| Item | Status |
|---|---|
| Reference model fetch | ✓ complete — `util/reference.py`, `rdf/db_mgr.py` |
| Free-tier GCP deployment guide | ✓ complete — documentation only, below |
| Conditional GCP metrics | ◐ partial — one piece outstanding, see below |
| Production log fixes | ✓ five issues found in 5.0 logs — see V5.1PLAN.md |

The log fixes closed the two sources of 500s (detail-route identifier
validation, `/documents/` directory read), an unauthenticated open fetch proxy
on `/md2html`, the missing `robots.txt` (5,237 404s), and HEAD returning 405
across the whole site. All were pre-existing in 5.0.

### Conditional GCP metrics ◐ PARTIAL
When `GCP_BUCKET` is not set or `cloud` is null:
- Metrics Dashboard removed from Explore page Quick Access
- Cestfini skips GCP snapshot (metrics still dumped to `cwva.log` on shutdown)
- `/metricTables` returns a "not available in local deployment" page
- In-memory metrics and rate limiting continue to work unchanged

The cestfini log dump already covers immediate needs for local deployments —
the full metrics JSON is written to `cwva.log` at every shutdown.

**Remaining:** `/metricTables` currently returns a bare `PlainTextResponse`
("GCP_BUCKET not configured", 503) rather than the styled "not available in
local deployment" page described above — see `servlet_base.py`. The Explore
page Quick Access link is likewise still unconditional.

### Reference model fetch from visualartsdna.org ✓ COMPLETE
Fetches canonical ontology and vocab from the reference deployment at startup
and refresh via `referenceModel: "https://visualartsdna.org"` config field.
Fails gracefully — local cached copy used if reference server is unreachable.
Implemented in `util/reference.py`, invoked from `rdf/db_mgr.py`.

### Free-tier GCP Deployment Guide ✓ COMPLETE (documentation)
Recommended zero-cost configuration:
- GCP e2-micro (0.25 vCPU burst to 2, 1GB RAM, 30GB disk) in us-central1
- HTTP only — no TLS required for read-only public art data
- Externally hosted images to eliminate image egress
- GCP bucket for TTL only (same-region — no egress charges)
- `referenceModel: "https://visualartsdna.org"` for ontology
- Metrics via cestfini log dump; optional nightly compiler cron

Practical limits:
- Personal portfolio (50 works, low traffic): excellent
- Small collection (100–200 works, modest traffic): good
- Production scale (295+ works, bot traffic): marginal on RAM and egress

TLS via Caddy is available as an optional enhancement — see TLS section below.

Note the externally-hosted-images line depends on Hosted Image Support, which
is still pending under v5.3 below.

### Maintenance releases

| Version | Content |
|---|---|
| 5.1.1 | Responsiveness: page handlers off the event loop, `query_tags()` ~2.9s → ~0.06s, SPARQL timeout cancels the query, `/sparqlEndpoint` guarded, large-image and stale thumbnails, OpenAPI off, `.loadLock` removed |
| 5.1.2 | **Do not deploy** — name collision broke the TTL sync; empty data store |
| 5.1.3 | Fixes 5.1.2; sync failures are logged. Bucket downloads are atomic, with timeouts |
| 5.1.4 | GCP uptime checks excluded from metrics |
| 5.1.5 | `tools/vmwatch.py`; sample data splits artist and artist profile |
| 5.1.9 | From the cwva-py/dashboard reconciliation (collab/RECONCILIATION.md): refresh lock and 409; `bindHost` (and a Host guard when bound to loopback); token in the `X-CWVA-Token` header; provenance only on loopback; label rule (100 characters); all literals shown escaped; RSON `#` in strings; reference fetch only into empty folders; refresh without a bucket no longer 500s; shared test tables (`tests/`); dashboard calls not counted as visitors |
| 5.1.8 | `/metrics` requires a token (it published visitor IPs; R1-01). `tools/metricsCompiler.py` joins the repo and sends one |
| 5.1.7 | Default licence is `the:CC-4-0-by-nd` (thesaurus) instead of `work:CC-4-0`; same licence, CC BY-ND 4.0 |
| 5.1.6 | Sample works state `vad:CreativeWork`, so the sample gallery shows; artist menu built from the data; example port 8081; `.venv` instructions |

**The 2026-11-21 incident:** production became unresponsive after ~47h, a stop
request was refused with an invalid token, and after `kill -9` the restart was
slow. The logs contain no response times, so the cause is **not proven**. The
leading explanation is detail pages blocking the event loop for seconds each
under crawler traffic. Not checked: VM memory/OOM records, and whether a second
server was started while the first was running (log names suggest 13:53).

### Open items (as of 5.2.0)
- vmwatch: real email delivery is untested; SMTP and cron are not known to be
  set up on the VM. It alerts on a single failed probe, without a retry
- Uptime check covers `/status` only; a check on `/` requiring `/work/` would
  also detect an empty gallery
- Sync failures are logged but startup still continues on a partial store
- Uvicorn access lines carry no timestamps or durations

(Overlapping refreshes have been serialized since 5.1.9.)
---

## v5.2 — collections under their own domain

**5.2.0:** cwva-py honours the `domain` setting. A collection's works, images and
documents live under its own domain; the ontology and thesaurus stay under
`http://visualartsdna.org`; both are served from the collection's own server
(`rdf/bases.py`). A work resolves to the collection's own record, else to a commons
record of that name. An unusable `domain` stops startup; works none of which are under
the domain are reported. Tokens only in the `X-CWVA-Token` header. The documentation
presents the CWVA dashboard as part of every deployment. Agreed with the dashboard in
collab/RECONCILIATION.md; tested on an own-domain collection and, for the reference
collection, byte-identical with 5.1.9.

**5.2.1:** superseded records. A detail page whose subject carries `owl:deprecated true`
or any `dct:isReplacedBy` opens with a notice: the record is deprecated, its
`skos:historyNote`s, and a link to each replacement (label, CURI fallback). Nothing is
hidden and no listing changes. Written by the dashboard's Supersede Entity (1.0.11);
agreed in ledger L-0108–L-0113.

**5.2.2:** links name the resource they open (Rick's law, CLAUDE.md "Law: Linked Data
and RDF govern"; ledger L-0120–L-0133). Only the collection's own base is shown
root-relative; on a collection with its own domain every visualartsdna.org IRI links to
visualartsdna.org. A page address names exactly one IRI: no own-else-commons fallback, and
a record this site holds nothing about is a 404. `/operations/` and `/takeout/` terms have
pages. Files are found by their exact path, never by file name; video streams from its own
address under `/images`. `/md2html` takes the document's true IRI, shows it, and renders
the markdown with raw HTML escaped. On the reference site nothing else changes. Remaining
audit items await Rick's review (L-0131).

Next in this line: concepts under a collection's own domain (design session first,
with the dashboard's minting, annotation and tagging); the dashboard's action for
updating the commons in existing collections; showing provenance on work pages.
---

## Near-term (v5.3)

Three items carried forward from the v5.1 scope, plus HDRI background support.
None started.

| Item | Status |
|---|---|
| Reference model proxy for browser page | ☐ not started |
| GitHub-backed deployment | ☐ not started |
| Hosted image support | ☐ not started |
| HDRI background support | ◐ serving layer shipped in 5.1; modelling and rendering not started |

### Reference model proxy for browser page ☐ NOT STARTED
A request to `/model/{cls}` or `/thesaurus/{term}` that finds no local match
redirects to `referenceModel/model/{cls}` or `referenceModel/thesaurus/{term}`.
Lets an implementor build a specialized collection using the CWVA ontology
without replicating or maintaining the full model locally.

The detail routes in `servlet.py` currently have no redirect path — a miss
falls through to the standard not-found page.

### GitHub-backed deployment ☐ NOT STARTED
`provider: github` as an alternative to GCP for TTL data sync. Users clone
their data repository once; the server does `git pull --ff-only` on refresh.
A `util/sync.py` dispatcher would front both providers; it does not exist yet,
and today's sync path is GCP-only (`util/gcp.py`, called from `rdf/db_mgr.py`).

**Folder sync parameterization** — a prerequisite for this work, not a
separate task. GCP sync clears and re-populates all configured folders before
each load — the bucket is sole source of truth. Git sync must not pre-clear;
git manages its own deletes and renames. Mixed deployments (git for user data
with `referenceModel` for ontology, or git for ontology with GCP for data)
therefore need a per-folder sync provider config:

```json
"sync": {
    "data":  "gcp",
    "tags":  "gcp",
    "model": "reference",
    "vocab": "git"
}
```

### Hosted Image Support ☐ NOT STARTED
Support external image URIs in `schema:image` (Postimages, Cloudinary, etc.).
Server fetches and caches on first request, generates thumbnail from cached copy.
Benefit for free-tier GCP: image traffic bypasses the VM entirely.

**Blocker to clear first:** `_href()` in `services/rdf2html.py` and the gallery
thumbnail path in `services/browse_works.py` unconditionally reduce every URI
to `urlparse(uri).path`, so an absolute external URL is truncated to its path
component (`https://i.postimg.cc/abc.jpg` → `/abc.jpg`). Those call sites must
pass absolute off-host URLs through unchanged before hosted images can work.
Note this rule exists for a reason — see the root-relative/WSL2 decision in
CLAUDE.md — so the fix is a host check, not removal.


### HDRI Background Support ◐ PARTIAL — modelling scheduled

Real high-dynamic-range environment maps for `<model-viewer>`. Today every
background is a JPEG fed to both `environment-image` and `skybox-image`; a JPEG
carries no values above 1.0, so reflections and highlights are flat.

**Shipped in 5.1 (serving layer only, inert):**
- `HDRI_SUFFIXES = {".hdr"}` in `servlet_base.py`, folded into `IMAGE_SUFFIXES`
- `/images/*.hdr` serves as `image/vnd.radiance`, **streamed** not read whole —
  a 2k `.hdr` is ~7 MB and `read_bytes()` would spike memory per viewer
- `/thumbnails/*.hdr` returns 404 rather than raising inside Pillow
- `.exr` is one entry away if ever needed

Nothing references an HDR: no ontology term, no renderer change. The one `.hdr`
in the images folder (`pillars_2k.hdr`) is referenced by no TTL.

**Modelling (decided, needs scheduling — affects the dashboard composer too):**

```turtle
work:065bb1fd… a the:Image ;
    the:topic the:Background ;
    schema:image     <…/irelandPano.jpg> ;   # <img> preview, stays displayable
    vad:imageHdrSky  <…/irelandPano.hdr> ;   # skybox-image
    vad:imageHdrEnv  <…/irelandPano.hdr> .   # environment-image
```

Rule: **if only one of the two HDR properties is present, use it for both.**
`schema:image` keeps its implicit contract — something a browser can render in
`<img>` — which is why the `.hdr` does not go there. `vad:image3d` is the
existing precedent for the same principle.

**Three traps, all confirmed:**

1. **Declare `rdfs:domain the:Image`, or omit domain.** Do *not* copy
   `vad:image3d`'s `rdfs:domain vad:CreativeWork` — RDFS asserts domains, so
   every background carrying an HDR would become a CreativeWork.
2. **Range `rdfs:Resource`.** A range is an assertion; anything narrower
   publishes a claim you do not mean. Same lesson as `schema:video`.
3. **Browsers cannot decode Radiance `.hdr` in `<img>`.** Any renderer change
   must not emit one.

**Three call sites feed a single image to both attributes today** — put the
fallback in one shared resolver so it cannot drift:
- `services/model_viewer.py` — from the selected background's `schema:image`
- `services/explore.py` `_mv_widget()` — from the tagged entity's `schema:image`
- `services/rdf2html.py` `_do_3d()` — **skybox only; sets no `environment-image`
  at all**, so inline 3D widgets currently get model-viewer's default lighting.
  Worth closing as part of this.

**Rendering the entity page** needs no HDR decoder and no thumbnail pipeline.
Embed a skybox-only `<model-viewer>` with the companion JPEG as `poster` and
`reveal="interaction"`, so the thumbnail shows immediately and the ~7 MB HDR is
fetched only on click:

```html
<model-viewer skybox-image="/images/irelandPano.hdr"
              poster="/thumbnails/irelandPano.jpg"
              reveal="interaction" camera-controls>
```

Structurally identical to the existing `vad:image3d` treatment (inline widget
plus a link to the full `/modelviewer` page).

**SHACL.** The one-image-per-background rule becomes "at least one of the two
HDR properties" — an `sh:or` over two `minCount 1` shapes, `maxCount 1` on each,
and `schema:image` `maxCount 1` as the preview. Write it after the properties
land, not before.

**Thumbnails: not needed, but a mechanism exists.** `/thumbnails/` has one
consumer (`browse_works.py`, gallery tiles, `vad:CreativeWork` only), so nothing
asks for an HDRI thumbnail. Pillow cannot decode Radiance; imageio, cv2, numpy
and ImageMagick are absent. **ffmpeg is installed and works**:
`ffmpeg -i x.hdr -vf scale=700:-1 out.jpg` produced a usable 29.6 KB JPEG from
the 6.9 MB source (mean 55/255, no crushed blacks, 2.5% clipped). The proper
tone-mapping chain (`zscale=t=linear,tonemap=reinhard,…`) fails with "no path
between colorspaces" because Radiance files carry no colorspace tags — needs
explicit input flags if ever wanted.

---

## Medium-term (v6.0) — Database Configuration

### Large-Scale Deployment — Apache Jena Fuseki + TDB2

For very large deployments — federated catalogs aggregating hundreds of
artists, or collections exceeding one million triples — replace RDFLib's
in-memory graph with Apache Jena Fuseki + TDB2.

Fuseki exposes a standard SPARQL endpoint. RDFLib queries it via
`SPARQLStore` — the migration surface in cwvaServer-py is confined to
`db_mgr.py`. All query, rendering, and application code is unchanged.

The full inference pipeline moves into Jena: RDFS reasoner, skos.rules in
native Jena rule syntax, Policy.upd via standard SPARQL 1.1 Update (IRI()
handled natively), and SHACL via jena-shacl. cwvaServer-py becomes a pure
HTTP/HTML application querying a Fuseki endpoint.

A `sparqlEndpoint` config field signals db_mgr.py to use the remote store:
```json
"sparqlEndpoint": "http://localhost:3030/cwva/sparql"
```

When absent, existing RDFLib in-memory behavior is unchanged. CE deployments
are unaffected.

v6.0 will implement and validate this configuration — running Fuseki + TDB2
parallel with RDFLib in-memory, comparing query results, inference output, and
page rendering across the full production path set before cutting over.

See [DATABASE.md](DATABASE.md) for full implementation details and
[DBTESTPLAN.md](DBTESTPLAN.md) for the v6.0 test plan.

### Log-based metrics for local deployments
Add `--log-file` option to `metricsCompiler.py` as an alternative input to
GCP snapshots. The compiler finds metrics JSON blocks in the log (each followed
by a `fini` line), aggregates by date/IP/path, and produces the same Chart.js
dashboard. No GCP required.

`tools/metricsCompiler.py` is in this repo from 5.1.8.

### TLS via Caddy (optional enhancement)
```
# Caddyfile
visualartsdna.org {
    reverse_proxy localhost:8080
}
```
Caddy handles Let's Encrypt certificates automatically. Not required for a
read-only personal collection.

### Ask page — production agent integration
Full integration requires the SPARQL agent running on the same host:
- Move agent to production GCP instance alongside cwva server
- Configure `agentUrl: "http://localhost:8090"` in production rson
- Test end-to-end with Claude API key in `ANTHROPIC_API_KEY` env var

### Security audit logging
Known scanner patterns (Log4Shell attempts, ONVIF probes, etc.) currently
log to stdout. Route to stderr so `cwva_err.log` becomes a useful security
audit trail. A simple path/UA classifier distinguishes scanner traffic from
legitimate unknown paths.

*(Folder sync parameterization moved to the v5.3 GitHub-backed deployment
entry above — it is a prerequisite of that work, not a separate v6.0 item.)*

---

## Longer-term

### Licences in the thesaurus ✓ COMPLETE (2026-11-29)
Licences moved out of `work:` into `the:`, with an entry for each licence type, so
that every collection holds them and the link always resolves.

- `vocab/licenses.ttl`: a `the:` concept per licence (e.g. `the:CC-4-0-by-nd`,
  `the:CC-4-0-by`, `the:CC-4-0-by-nc`), in the bucket
- `res/Policy.upd` (5.1.7): the default is `the:CC-4-0-by-nd`, CC BY-ND 4.0, the
  same licence as before. An artist names another there
- `schemaSupplement.ttl`: `schema:license` is an `owl:ObjectProperty` with range
  `rdfs:Resource`, so pages show the licence's label
- The 16 works that stated `work:CC-4-0` no longer state a licence and take the
  default. `licenseWorks.ttl` (the `work:CC-4-0` record) and `license.ttl` (an
  unused dataset description pointing at it) were deleted from the bucket

Outstanding elsewhere: `licenses.ttl` and the new `schemaSupplement.ttl` are not
yet in `cwvaMetacontent`, which is behind the bucket.

### Grounding: show a concept's source phrase in context
Concepts made by concept derivation carry grounding evidence: the phrase they came
from and the entity whose document holds it. The node comes in two shapes, both
written by the CWVA dashboard (`dts/grounding.py`): on a **concept**, from
derivation (`the:phrase`, `the:srcEntity`, `the:match`, below), and on an
**entity**, from tagging (`the:phrase`, `the:concept`). For example:

```turtle
the:BrokenColor a skos:Concept ;
    rdfs:label "Broken color" ;
    the:grounding [ rdfs:label "ground verified" ;
            the:phrase "dashed, broken colour" ;
            the:srcEntity work:566e91f5-e293-4d78-a246-c34b74e64a97 ;
            the:match [ the:concept the:tubeColor ;
                        the:distance "0.7273"^^xs:float ;
                        the:matchType "fuzzy" ] ] .
```

The capability: from a concept's page, show `the:phrase` in context in the
`the:srcEntity` document, so a reader can navigate to the place it originated.
Today the page shows only the grounding's label, because a labelled blank node
renders as that label inline.

The subtlety: **the source entity may be on a different host.** A Community
Edition user looking at `the:BrokenColor` may need a source entity hosted on
`visualartsdna.org`, or conceivably elsewhere, which their own collection does not
hold. This meets v5.2's split between the commons and a collection's own addresses.
Details to be worked out at design time.

Locating the phrase should follow the dashboard's rule, not a new one: its
`dts/documents.py` (`verify_phrase`, `context_around`) is the reference, including
how a NOT FOUND grounding is labelled.

### Integration with the concept derivation/tagging agent

(see `concept_agent_design.md` — maintained with the concept agent, not in this repo)

At tagging time the concept agent generates a concise critical abstract alongside tag output in a single Claude API call. The summary is stored as vad:hasSummary on the document instance in the TTL output — generated once, stored permanently, no API call at browse time.
Format: one or two paragraphs, 100-150 words, present tense, third person. Written as a critical abstract grounded in the tagged concepts.
Displayed in rdf2html.py as a styled block above the property table for criticism document instances — a fast reading path for large documents without opening the full markdown.
Requires vad:hasSummary added to the cwva ontology as a datatype property. See concept_agent_design.md, Document Summary Generation section for full implementation details.

### Authoring Agent (`cwva_author.py`)
*The [CWVA dashboard](https://github.com/visualartsdna-org/cwva-dashboard) now provides form-based authoring, checks, review and
AI-assisted concept derivation. What remains of this entry is natural-language entry
on top of the dashboard's forms.*

A CLI tool (or lightweight web UI) that lowers the barrier to creating RDF
content for non-technical users — artists, curators, educators — who are
domain experts but not RDF practitioners.

Capabilities envisioned:
- **Guided installation and configuration** — walks a new user through setup,
  explains each config field, validates the result
- **TTL synthesis from natural language** — given a description of an artwork,
  a document, or dictated notes, generates valid Turtle conforming to the CWVA
  ontology
- **Concept extraction and tag generation** — extracts concepts from notes and
  criticism, matches against the thesaurus, proposes new terms where needed,
  generates tag TTL with artist confirmation
- **Transitional misunderstanding capture** — identifies moments in criticism
  where an older interpretive model reorganizes, preserving the evolution of
  artistic seeing as structured data
- **Ontology and RDF tutoring** — explains concepts in context using the
  user's own data as examples
- **Data validation** — checks generated TTL against the model before writing,
  explains violations in plain language

Implementation: standalone script in `tools/`, talks to the Claude API, writes
TTL into the local content folder. Requires `ANTHROPIC_API_KEY` env var.

### Demo Dataset
A minimal curated dataset — 10–20 works with a stripped-down ontology and a
few vocabulary files — that lets someone evaluate the system end-to-end
immediately after cloning the repo. Candidate home: a separate
`cwvaContent-demo` repository.

### Windows Support
The server runs on Windows with no code changes. The shell scripts (`start`,
`stop`, `refresh`, `status`) are Linux/macOS only. PowerShell analogs would
make Windows a first-class deployment target if there is demand.

### AR Mode for 3D Works

Android and Meta Quest AR work natively via model-viewer WebXR/Scene Viewer
(GLB direct — no conversion needed). iOS AR requires USDZ sidecar via AR
Quick Look — generate from original Blender source rather than converting
from GLB. Apple Vision Pro is the longer-term spatial computing target.

```html
<model-viewer src="work.glb" ios-src="work.usdz"
              ar ar-modes="webxr scene-viewer quick-look"
              camera-controls>
</model-viewer>
```

### Federated Gallery and Artist Directory

visualartsdna.org could maintain a directory of deployed cwvaServer-py
instances and optionally query remote `/sparqlEndpoint` endpoints to display
works from multiple artists in a shared gallery. Each artist maintains full
ownership and control. No central database — the gallery is a view, not a copy.

### A Living Vocabulary

The shared ontology represents the universal grammar of creative work. The
thesaurus is where practice diverges — domain-specific concept schemes
maintained by practitioner communities.

Deployment levels:
- **CE default** — `referenceModel` fetch, zero management
- **Pinned version** — clone `cwva-ontology` at a known-good tag
- **Extended model** — domain-specific TTL alongside community ontology
- **Community contribution** — pull requests to `cwva-ontology`

On staying current: the server could log a notice when the local ontology
repo is behind its remote, leaving the update decision to the user. A
`"ontologyAutoUpdate": true` config flag could enable automatic pull.
A `referenceTag` field alongside `referenceModel` would allow pinning
to a known-good version.

---

## Architecture

The system architecture across all deployment configurations:

![CWVA Architecture](https://visualartsdna.org/images/systemArchitectureV1.0.jpg)

Five layers:
- **Source of truth** — GCP bucket, Git repo, Local disk, visualartsdna.org (referenceModel)
- **cwvaServer-py** — db_mgr (load/infer/policy) → data stores (RDFLib / Fuseki+TDB2 / any SPARQL store) → servlet + query_support
- **Clients** — Browser (desktop/mobile), AR viewer, Search engine crawlers, Remote federated nodes
- **Agents** — SPARQL agent, Authoring agent, Metrics compiler, cwva_cmd
- **Federation** (future) — Artist directory, Federated gallery, cwva-ontology governance

Also available via [System Documentation](https://visualartsdna.org/thesaurus/OperationalCollection) on the live server.

---

## Notes

- Priorities will shift based on community interest after open source release
- The authoring agent is the highest-impact longer-term feature — it makes
  the system accessible to domain experts without RDF background
- Free-tier GCP + GitHub TTL + hosted images = zero-cost production deployment
  for a personal collection — worth validating as a complete reference path
- v6.0 is a dedicated database configuration release — meaningful architectural
  change deserving its own version and proper testing
