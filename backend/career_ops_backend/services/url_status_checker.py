"""Checks whether a job's apply_url is still reachable before queueing
an auto-apply task. Used as a pre-flight gate ahead of Browser-Use."""

import logging

import httpx

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 12.0
USER_AGENT = "Mozilla/5.0 (compatible; CareerOpsBot/1.0; +https://career-ops.local)"


async def check_url_status(url: str) -> dict:
    """Returns {"ok": bool, "status_code": int | None, "error": str | None}.

    Tries HEAD first (cheap), falls back to GET if the server doesn't
    support HEAD (some ATS platforms return 405 for HEAD requests).
    """
    headers = {"User-Agent": USER_AGENT}

    async with httpx.AsyncClient(follow_redirects=True, timeout=TIMEOUT_SECONDS) as client:
        try:
            response = await client.head(url, headers=headers)
            if response.status_code == 405:
                # Some servers reject HEAD — retry with GET
                response = await client.get(url, headers=headers)
        except httpx.RequestError as exc:
            logger.warning("URL check failed for %s: %s", url, exc)
            return {"ok": False, "status_code": None, "error": str(exc)}

        ok = 200 <= response.status_code < 300
        return {"ok": ok, "status_code": response.status_code, "error": None}