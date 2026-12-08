# Data Guide — cwvaServer-py

**The recommended way to make and change data is the [CWVA dashboard](https://github.com/visualartsdna-org/cwva-dashboard)**: forms
for works, artists and profiles, checks on every record, and a review of exactly
what will change before anything is published. Begin with its [START_HERE.md](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/START_HERE.md).
This guide is the reference for the files themselves, and for editing them by hand.

If you use both, publish or discard the dashboard's drafts before editing files by
hand, then press **Refresh** in the dashboard. Keep one record per file, named for
its identifier (`{guid}.ttl`): the dashboard's editors cannot open a file holding
several. [Bringing in an existing collection](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/docs/about/existing-collection.md)
explains how to prepare hand-written data.

## Folder Layout

```
~/cwva-py/
├── main/               # cwvaServer-py code repo
├── metacontent/        # shared ontology (community governed)
│   ├── model/          # OWL ontology TTL files — populated from referenceModel
│   └── vocab/          # SKOS vocabulary TTL files — populated from referenceModel
├── content/            # your data (user governed, git repo)
│   ├── data/           # one TTL file per artwork (named {guid}.ttl)
│   ├── tags/           # tag and note TTL files linked to works
│   ├── documents/      # Markdown and PDF documents referenced by works
│   ├── images/         # work images — excluded from git (see content/.gitignore)
│   └── provenance/     # placeholder for future expansion
└── thumbnails/         # auto-generated resized images — not in any repo
```

`metacontent/model/` and `metacontent/vocab/` are populated automatically
from `referenceModel` (visualartsdna.org) on first startup if empty. Most
users need no action here. Advanced users who want version control or
community participation in ontology development can optionally clone the
`cwvaMetacontent` repository into `~/cwva-py/metacontent/` instead.

---

## Sample Data

Sample data is provided to show your newly installed cwvaServer-py in action.

### Unzip

Find the sample data at `cwvaServer-py/sample-data/cwvaContent-sample.zip`.
Unpack it directly into `~/cwva-py/` — it expands into the `content/` subtree.
Python's own unzip works everywhere, including a fresh WSL without `unzip`:

```bash
python3 -m zipfile -e ~/cwva-py/main/sample-data/cwvaContent-sample.zip ~/cwva-py
```

This populates:

| Zip path | Destination |
|---|---|
| `content/data/*.ttl` | `~/cwva-py/content/data/` |
| `content/tags/*.ttl` | `~/cwva-py/content/tags/` |
| `content/documents/*` | `~/cwva-py/content/documents/` |
| `content/images/*` | `~/cwva-py/content/images/` |
| `content/.gitignore` | `~/cwva-py/content/.gitignore` |
| `content/provenance/` | `~/cwva-py/content/provenance/` (empty placeholder) |

> **Note on images in the sample zip:** Images are included in the sample zip
> for convenience so the sample artworks display correctly out of the box.
> The sample zip is a bootstrap archive, not a git repo — it has no git history
> and no `.git` folder. Once you initialize a content git repo, images are
> excluded by `content/.gitignore` and are not committed going forward.

Then restart or refresh your server:

```bash
# If the server is not yet running:
python main.py -cfg config/serverCwva.rson

# If the server is already running:
python tools/cwva_cmd.py refresh -H http://localhost -p 8081
```

You should see six artworks on the Home page. Browse each work to see the
kind of information available — title, materials, dimensions, process notes,
artist profile, and image.

---

## Images and Git

Images are excluded from the content git repo by `content/.gitignore`:

```gitignore
images/
thumbnails/
```

This is intentional — image files are typically too large for standard git
hosting. Options for managing images:

| Option | Best for |
|---|---|
| **GCP bucket** | Production deployments — images sync on demand |
| **Hosted image service** | Simple public hosting (Postimages, Imgur, etc.) |
| **Git LFS** | If your git host supports it and you want images in version control |
| **Local folder only** | Development machines where images are managed manually |

For GCP deployments, images are fetched on demand from the bucket and cached
locally in `content/images/`. Thumbnails are auto-generated into `~/cwva-py/thumbnails/`
and are never committed to any repo.

---

## Note on Images in Markdown Docs

Stable external image sources suitable for markdown documents:

- **Wikimedia Commons** — ask ChatGPT (or other AI) for direct file 
   URLs from `upload.wikimedia.org` when copying AI sessions to 
   markdown doc for content. Permanent, freely licensed, maintained 
   by a non-profit.
- **Hosted image services** — Postimages, Cloudinary, or similar
  for your own images.

Avoid session-temporary URLs from AI tools — they expire quickly.

---

## Which install are you?

How a change to the data reaches the site depends on how cwva-py is set up. The
instructions below that add or change files refer to this table. **C, D and E,
with the dashboard, are the recommended installs**; A and B are for collections
kept by hand.

| | Install | To add or change a file |
|---|---|---|
| A | cwva-py alone, data in a folder | Put the file in the folder, then restart or refresh cwva-py |
| B | cwva-py alone, data in a bucket | Upload it to the bucket, then restart or refresh. A file put in the local folders is erased at the next start |
| C | With the CWVA dashboard, data in a folder | Use a dashboard form (or Load TTL, if configured). By hand only with no drafts waiting; then press Refresh in the dashboard |
| D | With the dashboard, data in a git repository | As C. A hand edit must be committed before Refresh: the dashboard treats an uncommitted edit as a change made elsewhere |
| E | With the dashboard, data in a bucket | Through the dashboard only |

---

## Data Development Best Practices

### Namespaces

Use existing namespace prefixes wherever possible:

| Prefix | Namespace | Use for |
|---|---|---|
| `vad:` | `http://visualartsdna.org/model/` | Defined properties and classes |
| `work:` | `<your domain>/work/` | Your works, artists, profiles, entities (see [Your domain](#your-domain)) |
| `the:` | `http://visualartsdna.org/thesaurus/` | Concepts, notes, thesaurus terms |
| `schema:` | `https://schema.org/` | Standard metadata (image, dateCreated, etc.) |
| `skos:` | `http://www.w3.org/2004/02/skos/core#` | Concept relationships and notes |
| `rdfs:` | `http://www.w3.org/2000/01/rdf-schema#` | Labels and comments |

### Your domain

Your records live under **your own domain**, the `domain` setting in the server's
config (for example `http://janedoe-art.com`). From cwva-py 5.2.0:

| Kind of address | Base |
|---|---|
| Your works, artists, profiles, entities (`work/`), images (`images/`), documents (`documents/`) | your domain |
| Ontology terms (`vad:`, `model/`) and thesaurus concepts (`the:`, `thesaurus/`) | always `http://visualartsdna.org` |

```turtle
@prefix work: <http://janedoe-art.com/work/> .

work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    a vad:Watercolor, vad:CreativeWork ;
    rdfs:label "My Work" ;
    schema:image <http://janedoe-art.com/images/myWork.jpg> .
```

The domain identifies your records, so choose it once: changing it later means
changing every identifier. Without a `domain` setting it is
`http://visualartsdna.org`, which is right only for the reference collection and the
sample, whose records are under `http://visualartsdna.org` on purpose. cwva-py
serves only the two bases: a record under any other namespace loads, but its links
lead off the site. Concepts you create stay in the thesaurus namespace for now; a
later release lets a collection keep its own.

---

### Image and Document URIs

Images and documents are under your domain, like your works:

```turtle
schema:image <http://janedoe-art.com/images/myImage.jpg> ;
the:mdDocument <http://janedoe-art.com/documents/myDoc.md> ;
the:pdfDocument <http://janedoe-art.com/documents/myDoc.pdf> ;
```

Note the namespace: `mdDocument`, `pdfDocument`, and `tag` are `the:`
(thesaurus), **not** `vad:`. Using `vad:mdDocument` produces a triple the
browser page will not render as a document link.

At runtime both bases, your domain and `http://visualartsdna.org`, are served from
your own server: links and images point back to your local datastore, and a
document is fetched from it even if your domain is not on the internet yet. The
`host` setting (where the server answers) can change freely; `domain` (what your
records are called) should not.

---

### URI Identifiers

**Always use GUID-based URI identifiers for new data instances.** Your server
provides a GUID generator at:

```
http://localhost:8081/guid
```

Refresh the page to generate a new GUID. Copy it and use it as your URI
local name:

```turtle
work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    a vad:Watercolor, vad:CreativeWork ;
    rdfs:label "My Work" .
```

You can use camel-cased word or name URIs (`work:MyPainting`) but be aware
they risk conflicts when your data is combined with data from other servers.
A conflict is not destructive — conflicting data is merged into a single
instance — but it can be hard to untangle cleanly. GUIDs eliminate this risk.

---

### Adding New Properties

You can invent new properties for your data:

1. **Check first** — look through the model files (`metacontent/model/`) to
   see if the property already exists
2. **Choose a namespace** — use `vad:` for properties aligned with the core
   ontology, or your own namespace for domain-specific properties
3. **Use it** — just reference your new property and value in the TTL file.
   The browser page will display it automatically with the predicate URI as
   the label
4. **Define it** — create a model TTL file in `metacontent/model/` (see
   [Which install are you?](#which-install-are-you) for how it reaches the site) with an
   `rdfs:label` for your property. This replaces the raw URI with a readable
   label in the browser page

```turtle
# In your model file
vad:myNewProperty
    a rdf:Property ;
    rdfs:label "My New Property" ;
    rdfs:comment "Description of what this property means." .
```

---

### Video

Attach video with `schema:video`. Two forms, both supported:

```turtle
# Simple — a direct URL to the file
work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    schema:video <http://visualartsdna.org/media/turntable360.mp4> .

# With a caption — a VideoObject carrying its own label
work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    schema:video [
        a schema:VideoObject ;
        schema:contentUrl <http://visualartsdna.org/media/turntable360.mp4> ;
        rdfs:label "360 degree turntable view"
    ] .
```

The browser page renders a native HTML5 player with standard controls. The
VideoObject's `rdfs:label` appears as a caption beneath the player, linked to
the video file — so the label doubles as a direct download or open-in-tab link.

**Always give a VideoObject an `rdfs:label`.** It is the label predicate used
everywhere else in the model, and it supplies the caption. `schema:name` is
optional — add it when you want a schema.org-native title for search engines
and structured-data consumers. The two may hold the same literal or different
ones:

```turtle
    schema:video [
        a schema:VideoObject ;
        schema:contentUrl <http://visualartsdna.org/media/turntable360.mp4> ;
        rdfs:label  "360 degree turntable view" ;      # caption, required
        schema:name "Unmoored: Swing — turntable, 12s" # schema.org, optional
    ] .
```

The server checks this rule at startup (`res/video.shacl`) and logs a violation
for any VideoObject missing `rdfs:label` or `schema:contentUrl`. Loading is
never blocked — check the log.

Place the file in your images folder, or in a separate folder named by the
optional `media` config field. Videos are always served from `/media/`, which
supports HTTP Range requests so viewers can scrub the timeline — the `/images/`
route deliberately refuses video. You can write either path in your data; a
`/images/*.mp4` URI is rerouted to `/media/` automatically.

Keep files modest. Video is the largest asset a page can carry and it is served
from your server on every play, so a several-hundred-megabyte master will hurt
on a small VM. Export a web-sized H.264 MP4.

---

### Types: every work states two

Give each work its own form **and** `vad:CreativeWork`:

```turtle
work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    a vad:Watercolor, vad:CreativeWork ;
    rdfs:label "My Work" .
```

Neither implies the other, and the gallery lists only `vad:CreativeWork`. A work
with just its form loads and has a page, but does not appear on the Home page.
The gallery also needs the work's `rdfs:label`, `schema:image`,
`schema:dateCreated` and `vad:hasArtistProfile`, a profile with `vad:artist`, and
an artist with an `rdfs:label`.

---

### Licence and Copyright

At load, `res/Policy.upd` gives every `vad:CreativeWork` that does not state one a
`schema:license` (`the:CC-4-0-by-nd`, CC BY-ND 4.0). It also gives it a
`schema:copyrightNotice`, but only when the work has a `schema:datePublished` and an
artist with a label (`vad:hasArtistProfile` → `vad:artist` → `rdfs:label`), since
the notice is built from the year and the artist's name. This is the default for
every collection, including yours. To choose otherwise, state them on the work, or
change or remove those statements in `res/Policy.upd` and restart.

---

### Labels

A label (`rdfs:label`, `skos:prefLabel`) is checked at load against one rule,
shared with the CWVA dashboard: **1 to 100 characters, no space at the start or
end, no `<`, no control characters (tabs, line breaks)**; anything else is allowed,
including accented letters, quotes and other scripts. A label that breaks the rule
is reported in the log, never refused at load. The dashboard checks the same rule
when a label is entered.

All text on the site is shown as text: markup written in a label, note or
description is displayed, never run. HTML entities such as `&copy;` still show as
the character (©).

---

### Process Notes and Artist Observations

Use `skos:note` to capture process observations, artist statements, and
informal remarks about a work:

```turtle
work:7ca0ed90-8118-461f-8757-9ee35f9fc30f
    skos:note "I love pushing this paint around with the knife." .
```

Notes are displayed on the browser page and serve as the natural source
for future concept extraction and tag generation. Write freely — the richer
the note, the more useful it becomes as a record of creative practice.

---

### Checking for Errors

When loading new data for the first time, check the server log for syntax
errors. The log identifies the file and the specific failure:

```
ERROR loading content/data/mywork.ttl: ...
```

Other files continue to load normally — a single bad file does not prevent
the rest of the data from being available. Fix the error in the TTL file,
then restart or refresh the server and check the log again.

Common TTL syntax issues:
- Missing trailing `.` at the end of a subject block
- Unclosed triple-quoted strings
- Undeclared namespace prefix
- Invalid datatype URI

---

## See Also

- `README.md` — installation and quick start
- `installOptions.md` — deployment options and configuration reference
- `ROADMAP.md` — planned features including the authoring agent
