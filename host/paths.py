"""Which addresses are private. The page pictures the AI reads are static files under /_p/; only our own code reads
them, through the ASSETS binding. Every address that could reach that folder, in any spelling, is answered 404."""
import posixpath
from urllib.parse import unquote

PRIVATE = "/_p"


def private_path(path):
    """True for /_p, /_p/... and every spelling that a server could take for it: percent codes (also twice), upper
    case, double slashes, dot segments, trailing dots."""
    p = path or "/"
    for _ in range(3):  # %255F is %5F after one decode
        p = unquote(p)
    p = p.replace("\\", "/").lower()
    p = "/" + "/".join(x for x in p.split("/") if x)  # double slashes
    p = posixpath.normpath(p)
    first = p.split("/")[1] if p.count("/") else ""
    return first.rstrip(". ") == PRIVATE[1:]
