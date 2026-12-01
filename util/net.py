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
