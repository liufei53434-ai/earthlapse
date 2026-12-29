"""Short-lived permission to read the Planetary Computer's public Sentinel-2 files."""

import json
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from .place import USER_AGENT

FILES = "https://sentinel2l2a01.blob.core.windows.net/sentinel2-l2/"
TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel2l2a01/sentinel2-l2"

# One token covers all the files in this container. A batch of workers needs only one request.
_lock = threading.Lock()
_token = ""
_expires = datetime.min.replace(tzinfo=timezone.utc)


def signed(href: str, rejected: str | None = None) -> str:
    """Sign just before reading. If several readers get a 403, only the first renews the token."""
    global _token, _expires
    if not href.startswith(FILES):
        raise ConnectionError("unexpected location for a Planetary Computer picture")
    with _lock:
        if not _token or _expires <= datetime.now(timezone.utc) + timedelta(minutes=1) or rejected == f"{href}?{_token}":
            request = urllib.request.Request(TOKEN_URL, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                try:
                    answer = json.load(response)
                    expires = datetime.fromisoformat(answer["msft:expiry"])
                    token = answer["token"]
                    if not isinstance(token, str) or not token or expires.tzinfo is None:
                        raise ValueError
                except (KeyError, TypeError, ValueError) as error:
                    raise ConnectionError("couldn't read the Planetary Computer's access token") from error
            _token, _expires = token, expires
        return f"{href}?{_token}"
