import hashlib, re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
import you_api
from db import connect

def canonical(url):
    if url == "demo":
        return "demo"
    p = urlsplit(url.strip())
    scheme = p.scheme.lower()
    host = (p.hostname or "").lower()
    port = p.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"{host}:{port}" if port else host
    q = urlencode(sorted((k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith("utm_")))
    return urlunsplit((scheme, netloc, p.path.rstrip("/"), q, ""))

def clean_lines(text):
    lines = (re.sub(r"\s+", " ", l).strip() for l in text.splitlines())
    skip = re.compile(r"^(last updated|visitors?\b|views?\b)", re.I)
    return [l for l in lines if l and not skip.match(l)]

def add_alert(c, watch_id, url, summary):
    c.execute("INSERT INTO alerts(watch_id, source_url, summary) VALUES(%s,%s,%s)",
              (watch_id, url, summary[:500]))

def check(watch_id):
    """Run one check and return result dict, or None if the watch does not exist."""
    with connect() as c:
        # row lock stops a manual and a scheduled check from double-alerting
        w = c.execute("SELECT * FROM watches WHERE id=%s FOR UPDATE", (watch_id,)).fetchone()
        if not w:
            return None
        first, new, text = w["last_checked"] is None, 0, None
        try:
            if w["type"] == "topic":
                for item in you_api.search(w["query_or_url"]):
                    url = canonical(item["url"])
                    row = c.execute("INSERT INTO results(watch_id, canonical_url) VALUES(%s,%s) "
                                    "ON CONFLICT DO NOTHING RETURNING 1", (watch_id, url)).fetchone()
                    if row and not first:
                        add_alert(c, watch_id, item["url"], item.get("title") or url)
                        new += 1
            else:
                lines = clean_lines(you_api.contents(w["query_or_url"]))
                if not lines:
                    raise ValueError("No readable text remained after cleaning this page.")
                text = "\n".join(lines)
                old = set((w["last_text"] or "").splitlines())
                seen = set()
                added = []
                for line in lines:
                    if line not in old and line not in seen:
                        seen.add(line)
                        added.append(line)
                if not first and added:
                    add_alert(c, watch_id, w["query_or_url"], " | ".join(added))
                    new = 1
                digest = hashlib.sha256(text.encode()).hexdigest()
                canon_url = canonical(w["query_or_url"])
                c.execute("INSERT INTO results(watch_id, canonical_url, content_hash) VALUES(%s,%s,%s) "
                          "ON CONFLICT(watch_id, canonical_url) DO UPDATE SET content_hash=EXCLUDED.content_hash",
                          (watch_id, canon_url, digest))
        except Exception as e:
            msg = str(e).strip()[:300] or "Check failed."
            try:
                c.rollback()
                c.execute("UPDATE watches SET last_error=%s WHERE id=%s", (msg, watch_id))
            except Exception:
                pass
            return {"error": msg}
        c.execute("UPDATE watches SET last_checked=now(), last_error=NULL, "
                  "last_text=%s WHERE id=%s", (text, watch_id))
        return {"new": new, "baseline": first}
