# scraper/canonical.py: one canonical form per page, so one page reached by two URLs counts once.
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "referer", "referrer", "sessionid"}


def canonical_url(url: str) -> str:
    """https, lower-case host, no fragment, no tracking parameters, sorted query, no trailing slash.
    Assumes the site is https-only. If a page carries <link rel="canonical">, prefer that."""
    parts = urlsplit(url.strip())
    query = sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_") and k.lower() not in TRACKING)
    path = re.sub(r"/{2,}", "/", parts.path).rstrip("/") or "/"
    scheme = "https" if parts.scheme.lower() in ("http", "https") else parts.scheme.lower()
    return urlunsplit((scheme, parts.netloc.lower(), path, urlencode(query), ""))
