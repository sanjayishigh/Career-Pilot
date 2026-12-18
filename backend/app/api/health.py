import socket
from typing import Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    application: str
    version: str
    storage_backend: str
    supabase_configured: bool
    gemini_configured: bool
    gmail_oauth_configured: bool
    embedding_model: str


class SupabaseDiagnosticResponse(BaseModel):
    supabase_url: str
    hostname: str
    local_dns_resolved: bool
    local_dns_ips: list[str]
    doh_status: Optional[int] = None
    doh_resolved_ips: list[str]
    auth_health_reachable: bool
    auth_health_status_code: Optional[int] = None
    diagnosis: str
    action_required: Optional[str] = None


@router.get("/health", response_model=HealthResponse, tags=["Health"])
async def get_health() -> HealthResponse:
    """Return application health status and safe capability flags (never exposes secrets)."""
    return HealthResponse(
        status="healthy",
        application=settings.PROJECT_NAME,
        version=settings.VERSION,
        storage_backend=settings.active_storage_backend,
        supabase_configured=settings.is_supabase_configured,
        gemini_configured=settings.is_gemini_configured,
        gmail_oauth_configured=settings.is_gmail_oauth_configured,
        embedding_model=settings.EMBEDDING_MODEL,
    )


@router.get("/diagnostics/supabase", response_model=SupabaseDiagnosticResponse, tags=["Health"])
async def diagnose_supabase() -> SupabaseDiagnosticResponse:
    """Distinguish local DNS/ISP interception, non-existent Supabase projects (NXDOMAIN), and Auth HTTP errors."""
    url = settings.SUPABASE_URL or ""
    parsed = urlparse(url)
    host = parsed.hostname or ""

    if not host or "your-project-ref" in host:
        return SupabaseDiagnosticResponse(
            supabase_url=url,
            hostname=host,
            local_dns_resolved=False,
            local_dns_ips=[],
            auth_health_reachable=False,
            diagnosis="SUPABASE_URL / VITE_SUPABASE_URL is missing or still uses placeholder text.",
            action_required="Set your active Supabase project URL in .env.local and backend/.env.",
        )

    local_ips: list[str] = []
    local_dns_ok = False
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        local_ips = sorted({str(info[4][0]) for info in infos})
        local_dns_ok = len(local_ips) > 0
    except OSError:
        local_dns_ok = False

    doh_status: Optional[int] = None
    doh_ips: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            doh_resp = await client.get("https://dns.google/resolve", params={"name": host})
            if doh_resp.status_code == 200:
                payload = doh_resp.json()
                doh_status = payload.get("Status")
                doh_ips = [a["data"] for a in payload.get("Answer", []) if a.get("type") == 1 and "data" in a]
    except httpx.HTTPError:
        pass

    auth_ok = False
    auth_code: Optional[int] = None
    if local_dns_ok:
        try:
            headers = {}
            if settings.SUPABASE_PUBLISHABLE_KEY:
                headers["apikey"] = settings.SUPABASE_PUBLISHABLE_KEY
            async with httpx.AsyncClient(timeout=6.0) as client:
                r = await client.get(f"{url}/auth/v1/health", headers=headers)
                auth_code = r.status_code
                auth_ok = 200 <= r.status_code < 300
        except httpx.HTTPError:
            auth_ok = False

    if doh_status == 3:
        diagnosis = f"Authoritative DNS returned NXDOMAIN (Status 3) for '{host}'. This Supabase project URL does not exist or has been deleted/paused."
        action = "Create or restore a Supabase project in Supabase Dashboard and update VITE_SUPABASE_URL + SUPABASE_URL + keys."
    elif not local_dns_ok and doh_status == 0 and doh_ips:
        diagnosis = f"Local DNS failed to resolve '{host}', while DNS-over-HTTPS resolved {doh_ips}. Your local router/ISP DNS is blocking or failing on *.supabase.co."
        action = "Enable DNS-over-HTTPS (Cloudflare 1.1.1.1 or Google 8.8.8.8) in your browser/OS or connect via VPN/custom domain."
    elif auth_ok:
        diagnosis = "Supabase Auth health endpoint is reachable and healthy."
        action = None
    elif local_dns_ok:
        diagnosis = f"DNS resolved ({local_ips}), but HTTPS health check to {url}/auth/v1/health failed (status={auth_code})."
        action = "Verify your Supabase project is active (not paused) and firewall/TLS allows outbound port 443."
    else:
        diagnosis = f"Could not resolve '{host}' via local DNS or DoH."
        action = "Check internet connectivity and verify VITE_SUPABASE_URL / SUPABASE_URL."

    return SupabaseDiagnosticResponse(
        supabase_url=url,
        hostname=host,
        local_dns_resolved=local_dns_ok,
        local_dns_ips=local_ips,
        doh_status=doh_status,
        doh_resolved_ips=doh_ips,
        auth_health_reachable=auth_ok,
        auth_health_status_code=auth_code,
        diagnosis=diagnosis,
        action_required=action,
    )
