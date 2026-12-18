import asyncio
import json
from typing import Any, Dict, Optional

import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.logging import logger


async def generate_structured_json(
    system_prompt: str,
    user_prompt: str,
    response_schema: Dict[str, Any],
    temperature: float = 0.1,
) -> Dict[str, Any]:
    """Call Google Gemini API with strict JSON schema output and retry/timeout safety."""
    if not settings.is_gemini_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GEMINI_API_KEY is not configured in backend/.env. Configure it server-side to enable AI extraction and generation.",
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.GEMINI_API_KEY,
    }

    last_err: Optional[str] = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=28.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code in (429, 500, 502, 503) and attempt == 0:
                await asyncio.sleep(1.0)
                continue
            if resp.status_code >= 400:
                logger.warning("Gemini API error HTTP %s", resp.status_code)
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Gemini API returned HTTP {resp.status_code}. Verify GEMINI_API_KEY and GEMINI_MODEL.",
                )
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise HTTPException(status_code=502, detail="Gemini API returned no candidates.")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            raw_text = "".join(str(p.get("text") or "") for p in parts).strip()
            return json.loads(raw_text)
        except HTTPException:
            raise
        except json.JSONDecodeError:
            last_err = "Invalid JSON returned by LLM."
        except httpx.HTTPError as exc:
            last_err = f"Network error calling Gemini API ({type(exc).__name__})."
            if attempt == 0:
                await asyncio.sleep(0.8)
                continue

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=last_err or "LLM service unavailable.",
    )
