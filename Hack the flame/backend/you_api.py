import os, time
from pathlib import Path
import httpx

BASE = "https://ydc-index.io/v1"
PLACEHOLDER_KEY = "paste_your_key_here"

def _api_key():
    key = os.environ.get("YDC_API_KEY", "").strip()
    if not key or key == PLACEHOLDER_KEY:
        raise ValueError("YDC_API_KEY is missing or still set to the placeholder in backend/.env.")
    return key

def _format_http_error(exc):
    status = exc.response.status_code
    if status in (401, 403):
        return f"You.com API rejected the API key (HTTP {status}). Check YDC_API_KEY in backend/.env."
    detail = ""
    try:
        data = exc.response.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                detail = err.get("message") or err.get("code") or ""
            else:
                detail = data.get("message") or data.get("detail") or (err if isinstance(err, str) else "")
    except ValueError:
        detail = (exc.response.text or "").strip()
    detail = str(detail).strip()[:200]
    return f"You.com API error (HTTP {status}){': ' + detail if detail else ''}"

def _post(path, body):
    headers = {"X-API-Key": _api_key()}
    for attempt in range(3):
        try:
            r = httpx.post(BASE + path, json=body, timeout=30, headers=headers)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (429,) or status >= 500:
                if attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
            raise ValueError(_format_http_error(exc)) from None
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            if attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise ValueError(f"Could not reach You.com API: {exc.__class__.__name__}") from None
        except ValueError:
            raise ValueError("You.com API returned an invalid JSON response.") from None

def search(query):
    data = _post("/search", {"query": query, "count": 10})
    res = data.get("results") if isinstance(data, dict) else None
    if not isinstance(res, dict):
        return []
    items = (res.get("web") or []) + (res.get("news") or [])
    return [item for item in items if isinstance(item, dict) and isinstance(item.get("url"), str) and item["url"].strip()]

def contents(url):
    if url == "demo":   # local test page, no API call
        return Path(__file__).with_name("demo_page.txt").read_text(encoding="utf-8")
    if not url.startswith(("http://", "https://")):
        raise ValueError("Page URL must start with http:// or https:// (or be 'demo').")
    # Uses the You.com Contents API (note: newer integrations may migrate to POST /v1/extract).
    pages = _post("/contents", {"urls": [url], "formats": ["markdown"]})
    text = pages[0].get("markdown") if isinstance(pages, list) and pages and isinstance(pages[0], dict) else None
    if not text or not text.strip():
        raise ValueError("No content returned for this page.")
    return text
