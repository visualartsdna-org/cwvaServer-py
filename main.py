"""Entry point — load config, initialize server, start uvicorn."""

import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import uvicorn

from util.rson import load as rson_load
from server import Server
from servlet import build_app


def _ensure_dirs(cfg: dict):
    """Create required local directories if they don't exist."""
    for key in ("data", "model", "vocab", "tags", "images", "thumbnails", "documents"):
        d = cfg.get(key, "")
        if d:
            try:
                Path(d).mkdir(parents=True, exist_ok=True)
            except OSError as e:
                # The dashboard's cwva-py view runs this read-only over its
                # sandbox, where git keeps no empty folders: a missing folder
                # cannot be created there, and is simply empty (R2-04).
                Server.log_out(f"WARNING: cannot create {key} folder {d} ({e}); continuing without it")


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "-cfg":
        print("Usage: python main.py -cfg cwvaServer.rson [--test]")
        sys.exit(1)

    cfg_path = sys.argv[2]
    cfg = rson_load(cfg_path)

    # --test: dev mode — suppress GCS metrics snapshot upload on cestfini so
    # dev servers never write to gcpbucket/stats (production data only).
    test_mode = "--test" in sys.argv[3:]

    # Normalize env var casing: prod sets `gcp_bucket` (lowercase); the rest of
    # the codebase reads `GCP_BUCKET`. Promote the lowercase value if the
    # canonical name is unset, so every downstream os.environ.get works unchanged.
    if not os.environ.get("GCP_BUCKET") and os.environ.get("gcp_bucket"):
        os.environ["GCP_BUCKET"] = os.environ["gcp_bucket"]

    # Validate required environment variables
    if not os.environ.get("GCP_BUCKET") and cfg.get("cloud"):
        Server.log_out("WARNING: GCP_BUCKET not set — TTL sync and on-demand image/thumbnail fetch will be disabled")
    if not os.environ.get("ANTHROPIC_API_KEY") and cfg.get("agentUrl"):
        Server.log_out("WARNING: ANTHROPIC_API_KEY not set — Ask/AI page will fail")

    try:
        srv = Server(cfg, test_mode=test_mode)
    except ValueError as e:  # an unusable `domain`: the message says what to write
        Server.log_err(f"Cannot start: {e}")
        sys.exit(2)
    srv.verbose_log(f"Config loaded from {cfg_path}")
    if test_mode:
        Server.log_out("Running in --test mode — metrics snapshots will NOT be uploaded to GCP on shutdown")

    _ensure_dirs(cfg)

    # Evict stale cached images at startup (TTL sync runs inside DBMgr.__init__)
    if cfg.get("cloud") and os.environ.get("GCP_BUCKET") and cfg.get("images"):
        from util.gcp import evict_stale_images
        Server.log_out("Checking local image freshness against GCP bucket...")
        deleted = evict_stale_images(cfg["images"], thumbnails_dir=cfg.get("thumbnails"))
        if deleted:
            Server.log_out(f"Evicted {deleted} stale local image(s)")

    from rdf.db_mgr import DBMgr
    srv.dbm = DBMgr(cfg)

    app = build_app(srv)

    port = cfg.get("port", 80)
    # bindHost: the address to listen on; absent, null or "" means every
    # interface, as before (R2-02, agreed with the dashboard in L-0052). The
    # dashboard's cwva-py view writes "127.0.0.1" so undistributed drafts stay on
    # this machine; it also wraps uvicorn.run as a second guard, so keep starting
    # the server through uvicorn.run (CLAUDE.md).
    bind = cfg.get("bindHost") or "0.0.0.0"
    Server.log_out(f"Starting CWVA server on {bind}:{port}")
    uvicorn.run(app, host=bind, port=port)


if __name__ == "__main__":
    main()
