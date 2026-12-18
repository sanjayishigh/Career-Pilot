from functools import lru_cache
from typing import Optional
import httpx
import jwt
from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import logger


class AuthenticatedUser(BaseModel):
    id: str
    email: Optional[str] = None
    role: str = "authenticated"
    token: str


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=300)


async def verify_supabase_token(token: str) -> AuthenticatedUser:
    """Verify a Supabase JWT via JWKS, HS256 secret, or Supabase Auth /user endpoint."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer access token.",
        )

    # 1. Try local HS256 verification if SUPABASE_JWT_SECRET is configured
    if settings.SUPABASE_JWT_SECRET:
        try:
            payload = jwt.decode(
                token,
                settings.SUPABASE_JWT_SECRET,
                algorithms=["HS256"],
                audience="authenticated",
            )
            sub = payload.get("sub")
            if sub:
                return AuthenticatedUser(
                    id=str(sub),
                    email=payload.get("email"),
                    role=str(payload.get("role") or "authenticated"),
                    token=token,
                )
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token has expired.")
        except jwt.PyJWTError:
            pass

    # 2. Try Supabase JWKS (ES256 / RS256 asymmetric keys)
    if settings.SUPABASE_URL and "your-project-ref" not in settings.SUPABASE_URL:
        jwks_url = f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"
        try:
            header = jwt.get_unverified_header(token)
            alg = header.get("alg", "")
            if alg in ("ES256", "RS256"):
                signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    audience="authenticated",
                )
                sub = payload.get("sub")
                if sub:
                    return AuthenticatedUser(
                        id=str(sub),
                        email=payload.get("email"),
                        role=str(payload.get("role") or "authenticated"),
                        token=token,
                    )
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session token has expired.")
        except Exception as exc:
            logger.debug("JWKS verification fallback triggered: %s", type(exc).__name__)

        # 3. Fallback: validate directly against Supabase Auth /auth/v1/user
        apikey = settings.SUPABASE_PUBLISHABLE_KEY or settings.SUPABASE_SERVICE_ROLE_KEY
        if apikey:
            try:
                async with httpx.AsyncClient(timeout=8.0) as client:
                    resp = await client.get(
                        f"{settings.SUPABASE_URL}/auth/v1/user",
                        headers={
                            "apikey": apikey,
                            "Authorization": f"Bearer {token}",
                        },
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("id"):
                        return AuthenticatedUser(
                            id=str(data["id"]),
                            email=data.get("email"),
                            role=str(data.get("role") or "authenticated"),
                            token=token,
                        )
                elif resp.status_code in (401, 403):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid or expired Supabase session token.",
                    )
            except HTTPException:
                raise
            except httpx.HTTPError as exc:
                logger.warning("Supabase Auth user check network failure: %s", type(exc).__name__)
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Cannot reach Supabase Auth service to verify session token.",
                )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication verification failed. Ensure Supabase credentials and valid JWT are provided.",
    )


async def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header with Bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1].strip()
    return await verify_supabase_token(token)
