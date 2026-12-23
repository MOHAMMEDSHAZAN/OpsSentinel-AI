"""SSRF validation for monitoring target URLs."""

import ipaddress
import socket
from urllib.parse import urlparse


class SSRFValidationError(ValueError):
    """Raised when a monitoring target URL violates SSRF security policy."""


BLOCKED_METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
}

DEMO_ALLOWED_HOSTS = {"localhost", "127.0.0.1", "demo-gateway", "demo-user-service", "demo-order-service"}


def validate_monitoring_url(url: str, is_demo_target: bool = False) -> str:
    """Validate that a monitoring URL is safe to probe.

    - Only http/https schemes are allowed.
    - Cloud metadata endpoints are always blocked.
    - External targets cannot point to loopback, private, link-local, or reserved IPs.
    - Explicit local demonstration targets allow only approved local demo hostnames.
    """
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise SSRFValidationError("Only http and https URLs are permitted.")
    if not parsed.hostname:
        raise SSRFValidationError("Target URL must include a valid hostname.")

    hostname = parsed.hostname.lower()
    if hostname in BLOCKED_METADATA_HOSTS:
        raise SSRFValidationError("Access to cloud metadata endpoints is blocked.")

    if is_demo_target:
        if hostname not in DEMO_ALLOWED_HOSTS:
            raise SSRFValidationError(
                f"Demo targets must use an approved demo host ({', '.join(sorted(DEMO_ALLOWED_HOSTS))})."
            )
        return url.strip()

    # External targets: reject loopback/private/link-local/reserved IPs
    if hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        raise SSRFValidationError("External targets cannot point to loopback or local addresses.")

    try:
        ip_obj = ipaddress.ip_address(hostname)
        _ensure_public_ip(ip_obj)
    except ValueError:
        # Hostname is a domain name; resolve if possible and check IPs
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            for info in infos:
                addr = info[4][0]
                _ensure_public_ip(ipaddress.ip_address(addr))
        except socket.gaierror:
            # Domain might not resolve in offline test environments; still block obvious local suffixes
            if hostname.endswith((".local", ".internal", ".localhost")):
                raise SSRFValidationError(
                    "Internal domain suffixes are not allowed for external targets."
                ) from None

    return url.strip()


def _ensure_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> None:
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        raise SSRFValidationError("External targets cannot resolve to private, loopback, or reserved IP ranges.")
