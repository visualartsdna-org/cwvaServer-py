"""RSON loader — JSON with # comments (whole-line or inline).

A `#` starts a comment only OUTSIDE a string: a phrase or URL containing `#`
(`"pa#ss"`, `"http://x.org/#frag"`) is kept whole. Until 5.1.9 every `#` to the
end of the line was stripped, which broke such values with a JSON error far
from the cause (cross-review R1-05). The dashboard follows the same rule, and
tests/shared/rson.json holds the cases both must pass.
"""

import json


def strip_comments(text: str) -> str:
    """text with every `#` comment removed, strings left intact."""
    out = []
    for line in text.splitlines():
        in_str = esc = False
        for i, ch in enumerate(line):
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "#":
                line = line[:i].rstrip()
                break
        out.append(line)
    return "\n".join(out)


def loads(text: str):
    return json.loads(strip_comments(text))


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return loads(f.read())
