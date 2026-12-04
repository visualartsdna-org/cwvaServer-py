"""Server singleton — holds config, DBMgr reference, and shared utilities."""

from datetime import datetime
from util.logging import log_out as _log_out, log_err as _log_err

VERSION = "5.2.0"

# The reference collection's base. A collection's own base is the `domain`
# setting, held by rdf/bases.py.
DOMAIN = "http://visualartsdna.org"


class Server:
    _instance: "Server" = None

    def __init__(self, cfg: dict, test_mode: bool = False):
        Server._instance = self
        self.cfg = cfg
        # The collection's own base, from `domain`, before any query is built.
        # An unusable value raises ValueError, saying what to write.
        from rdf.bases import configure
        configure(cfg.get("domain"))
        self.dbm = None  # set after DBMgr loads
        self.started_at = datetime.now().isoformat()
        # --test CLI flag: suppress GCS metrics snapshot upload on cestfini
        # (dev servers must not write to gcpbucket/stats). Stats are still
        # dumped to the log at shutdown.
        self.test_mode = test_mode

    @classmethod
    def get_instance(cls) -> "Server":
        return cls._instance

    @staticmethod
    def rehost(value):
        """Move internal addresses (the commons or the collection's own base)
        onto this server's host; external ones are returned unchanged."""
        from rdf.bases import rehost
        host = Server.get_instance().cfg["host"]
        if isinstance(value, list):
            return [rehost(v, host) for v in value]
        return rehost(value, host)

    @staticmethod
    def log_out(msg: str):
        _log_out(msg)

    @staticmethod
    def log_err(msg: str):
        _log_err(msg)

    def verbose_log(self, msg: str):
        if self.cfg.get("verbose"):
            Server.log_out(msg)
