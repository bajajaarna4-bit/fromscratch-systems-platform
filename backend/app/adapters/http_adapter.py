from __future__ import annotations

import ipaddress
import socket
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import httpx

from backend.app.adapters.base import ToolAdapter, ToolExecutionError
from backend.app.registry.manifest import ToolManifest


class SSRFSecurityError(ToolExecutionError):
    pass


def is_safe_destination_ip(ip_str: str) -> bool:
    """Verifies that an IP address is a public, routable address not in reserved or private ranges."""
    try:
        ip = ipaddress.ip_address(ip_str)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
        # Block cloud metadata service IP explicitly (169.254.169.254)
        if str(ip) == "169.254.169.254":
            return False
        return True
    except ValueError:
        return False


def validate_url_against_ssrf(url: str, allow_private_for_test: bool = False) -> None:
    """Validates URL hostname and resolved IP address against SSRF attacks."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SSRFSecurityError(f"Blocked URL with disallowed scheme '{parsed.scheme}': {url}")

    hostname = parsed.hostname
    if not hostname:
        raise SSRFSecurityError(f"Invalid URL missing hostname: {url}")

    # Explicit localhost / metadata checks
    if hostname.lower() in ("localhost", "127.0.0.1", "::1", "metadata.google.internal"):
        if not allow_private_for_test:
            raise SSRFSecurityError(f"Blocked SSRF access to internal hostname: {hostname}")

    # DNS resolution check
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        for _, _, _, _, sockaddr in addr_info:
            ip_str = sockaddr[0]
            if not is_safe_destination_ip(ip_str) and not allow_private_for_test:
                raise SSRFSecurityError(
                    f"Blocked SSRF access to private/link-local IP {ip_str} for host '{hostname}'"
                )
    except socket.gaierror:
        # If hostname does not resolve, let httpx handle normal connection error
        pass


class HttpRestAdapter(ToolAdapter):
    """Executes external HTTP/REST endpoints with SSRF guards and OpenAPI import support."""

    def __init__(self, allow_private_for_test: bool = False) -> None:
        self.allow_private_for_test = allow_private_for_test

    async def _invoke(
        self,
        manifest: ToolManifest,
        inputs: Dict[str, Any],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        config = manifest.adapter_config or {}
        url_template = config.get("url") or inputs.get("url")
        if not url_template:
            raise ToolExecutionError(f"Tool '{manifest.id}' missing required URL in config or inputs")

        method = config.get("method", "POST").upper()
        headers = dict(config.get("headers", {}))

        # Check SSRF protection
        validate_url_against_ssrf(url_template, allow_private_for_test=self.allow_private_for_test)

        # Interpolate URL path parameters if provided
        for k, v in inputs.items():
            token = f"{{{k}}}"
            if token in url_template:
                url_template = url_template.replace(token, str(v))

        timeout = float(context.get("timeout_override") or manifest.timeout or 30.0)

        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                if method == "GET":
                    response = await client.get(url_template, params=inputs, headers=headers)
                elif method == "POST":
                    response = await client.post(url_template, json=inputs, headers=headers)
                elif method == "PUT":
                    response = await client.put(url_template, json=inputs, headers=headers)
                elif method == "DELETE":
                    response = await client.delete(url_template, headers=headers)
                else:
                    raise ToolExecutionError(f"Unsupported HTTP method: {method}")

                response.raise_for_status()
                try:
                    return response.json()
                except Exception:
                    return {"text": response.text, "status_code": response.status_code}
            except httpx.HTTPStatusError as e:
                raise ToolExecutionError(
                    f"HTTP call failed with status {e.response.status_code}: {e.response.text}",
                    {"status_code": e.response.status_code},
                ) from e
            except httpx.RequestError as e:
                raise ToolExecutionError(f"HTTP request error: {str(e)}") from e

    @classmethod
    def import_from_openapi(cls, spec: Dict[str, Any]) -> List[ToolManifest]:
        """Parses an OpenAPI 3.0/3.1 document and extracts tool manifests."""
        manifests: List[ToolManifest] = []
        base_url = spec.get("servers", [{}])[0].get("url", "")
        paths = spec.get("paths", {})

        for path, path_item in paths.items():
            for method, operation in path_item.items():
                if method.lower() not in ("get", "post", "put", "delete"):
                    continue

                operation_id = operation.get("operationId") or f"{method}_{path.replace('/', '_').strip('_')}"
                summary = operation.get("summary") or operation.get("description") or f"{method.upper()} {path}"
                tags = operation.get("tags", ["api"])
                category = tags[0].lower() if tags else "api"

                manifest = ToolManifest(
                    id=f"api_{operation_id.lower()}",
                    name=summary[:100],
                    version="1.0.0",
                    description=summary,
                    capabilities=[f"{category}.{operation_id.lower()}"],
                    adapter_type=ToolManifest.model_fields["adapter_type"].default,  # type: ignore[attr-defined]
                    adapter_config={
                        "url": f"{base_url}{path}",
                        "method": method.upper(),
                    },
                )
                manifests.append(manifest)

        return manifests
