"""Network helpers."""

import ipaddress


def is_loopback(host) -> bool:
    """True only for a LITERAL loopback address (127.0.0.0/8, ::1).

    Names do not count, "localhost" included: a name is resolved, and can be
    configured to mean another address. Absent, empty or any other value is
    False. Agreed with the dashboard (L-0066, C2-21); tests/shared/loopback.json
    holds the cases both sides test.
    """
    try:
        return ipaddress.ip_address(str(host).strip()).is_loopback if host else False
    except ValueError:
        return False


_LOOPBACK_NAMES = ("localhost", "127.0.0.1", "[::1]")


def allowed_host(host, port) -> bool:
    """True if a request's Host header names this machine on the served port.

    For a server bound to loopback (the dashboard's cwva-py view): refusing any
    other Host defeats DNS rebinding, where an attacker's domain is made to
    resolve to 127.0.0.1 so that the browser treats its requests as same-origin
    and lets its page READ the answers (provenance included). Unlike bindHost,
    the NAME "localhost" is allowed here: it is what the browser legitimately
    sends. The port is required. tests/shared/host.json holds the cases, shared
    with the dashboard (ledger L-0076, L-0077).
    """
    if not host or port is None:
        return False
    return str(host).strip().lower() in {f"{n}:{int(port)}" for n in _LOOPBACK_NAMES}
