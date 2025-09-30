# app/integrations/openai_client.py
import os
import httpx
import asyncio
from typing import Optional
from openai import AsyncOpenAI
from httpx_auth import HeaderApiKey


# ==================
# Config via ENV
# ==================
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://llmaas-ap88967-prod.data.cloud.net.intra")
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "sk-IrvTUvMaL-ITG-AIOPS-dev")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "Meta-Llama-33-70B-Instruct")
SSL_CERT_FILE   = os.getenv("SSL_CERT_FILE", "/mnt/data/certs/cert.pem")

# Optionnel : certains environnements utilisent aussi cette var
os.environ.setdefault("REQUESTS_CA_BUNDLE", SSL_CERT_FILE)
os.environ["REQUESTS_CA_BUNDLE"] = "/mnt/data/certs/cert.pem"
os.environ["SSL_CERT_FILE"] = "/mnt/data/certs/cert.pem"

async def _resolve_redirect(url: str) -> str:
    """Résout l’URL finale (si ton service redirige)."""
    async with httpx.AsyncClient(verify=SSL_CERT_FILE, follow_redirects=True, timeout=10) as cli:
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

        base = await _resolve_redirect(OPENAI_BASE_URL)
        # Auth via header `api_key` (spécifique à ton infra)
        auth = HeaderApiKey(OPENAI_API_KEY, "api_key")
        http_client = httpx.AsyncClient(auth=auth, verify=SSL_CERT_FILE, timeout=60)

        _cached_client = AsyncOpenAI(
            base_url=base,
            api_key="sk-YLcbxvcH04eyq37h7MbGYg",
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


