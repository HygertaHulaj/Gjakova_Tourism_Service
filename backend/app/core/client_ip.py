"""Client IP for rate limiting.

`X-Forwarded-For` is only trusted when the direct peer is a configured proxy (TRUSTED_PROXY_IPS); otherwise anyone
could send a fake header and get a fresh rate-limit bucket. Walking the header from the right and skipping trusted
proxies yields the first address a trusted proxy actually saw.
"""

from starlette.requests import Request


def client_ip(request: Request, trusted_proxies: list[str]) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer not in trusted_proxies:
        return peer
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    for address in reversed(forwarded):
        if address not in trusted_proxies:
            return address
    return peer
