# app/integrations/openai_client.py
import os
import httpx
import asyncio
from typing import Optional
from openai import AsyncOpenAI
from httpx_auth import HeaderApiKey
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


# ==================
# Config via ENV
# ==================
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "")
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "")

# Disable SSL verification completely
DISABLE_SSL_VERIFY = True  # <-- toggle if needed later


async def _resolve_redirect(url: str) -> str:
    """Resolve final URL (handles internal redirects)."""
    async with httpx.AsyncClient(verify=not DISABLE_SSL_VERIFY, follow_redirects=True, timeout=10) as cli:
        r = await cli.head(url)
        r.raise_for_status()
        return str(r.url)


_client_lock = asyncio.Lock()
_cached_client: Optional[AsyncOpenAI] = None


async def get_openai_client() -> AsyncOpenAI:
    global _cached_client
    if _cached_client:
        return _cached_client

    async with _client_lock:
        if _cached_client:
            return _cached_client

        # Use the base URL directly without redirect resolution for OpenAI API
        base = OPENAI_BASE_URL

        # For standard OpenAI API, use the default authentication (api_key parameter)
        # Don't use custom auth headers for the official OpenAI API
        if "api.openai.com" in OPENAI_BASE_URL:
            http_client = httpx.AsyncClient(
                verify=not DISABLE_SSL_VERIFY,
                timeout=60
            )
            _cached_client = AsyncOpenAI(
                base_url=base,
                api_key=OPENAI_API_KEY,
                http_client=http_client,
            )
        else:
            # For custom OpenAI-compatible APIs, use custom auth
            auth = HeaderApiKey(OPENAI_API_KEY, "api_key")
            http_client = httpx.AsyncClient(
                auth=auth,
                verify=not DISABLE_SSL_VERIFY,
                timeout=60
            )
            _cached_client = AsyncOpenAI(
                base_url=base,
                api_key=OPENAI_API_KEY,
                http_client=http_client,
            )

        return _cached_client


async def ask_text(prompt: str, temperature: float = 0.0, max_tokens: int = 500) -> str:
    client = await get_openai_client()
    resp = await client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": "You are a helpful SRE assistant."},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()
