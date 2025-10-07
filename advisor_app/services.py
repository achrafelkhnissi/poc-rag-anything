import os, random
from typing import Any, Dict, List, Optional
import httpx
import asyncio
from typing import Optional
from openai import AsyncOpenAI
from httpx_auth import HeaderApiKey
from elasticsearch import Elasticsearch
from dotenv import load_dotenv
from advisor_app.config import CONFIG

#ronment variables from .env file
load_dotenv()


# ==================
# Config via ELK
# ==================
# Allow disabling ElasticSearch usage for local/demo runs by setting the
# environment variable USE_RAG_ANYTHING=1|true. This keeps the module usable
# when ES/certs aren't available locally.
USE_RAG_ANYTHING = str(os.getenv("USE_RAG_ANYTHING", "false")).lower() in ("1", "true", "yes")
ES_INDEX_INCIDENT_NAME = os.getenv('ES_INDEX_INCIDENT_NAME', 'opendata-aiops_internal-incident-similarity_ukg2')
ES_MODEL_ID = os.getenv('ES_MODEL_ID','multilingual-e5-large')
KEY_LOC = os.getenv('KEY_LOC','/mnt/data/certs/aiops-opendata-prod.key')
CTR_LOC = os.getenv('CTR_LOC','/mnt/data/certs/aiops-opendata-prod.crt')
ES_HOST = os.getenv('ES_HOST','https://es-opendata.group.echonet:9200')
CA_CERT = os.getenv('CA_CERT','/mnt/data/certs/cert.pem')
elastic_client: Optional[Elasticsearch] = None
if not USE_RAG_ANYTHING:
    # Check if we're using HTTPS (requires SSL) or HTTP (no SSL)
    if ES_HOST.startswith('https://'):
        # HTTPS - use SSL certificates
        es_config = {
            'hosts': ES_HOST,
            'ca_certs': CA_CERT,
            'client_cert': CTR_LOC,
            'client_key': KEY_LOC,
            'verify_certs': True
        }
    else:
        # HTTP - no SSL certificates needed
        es_config = {
            'hosts': ES_HOST,
            'verify_certs': False
        }

    elastic_client = Elasticsearch(**es_config, request_timeout=3600)


# ==================
# Config via OPENAI
# ==================
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "")
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "")
SSL_CERT_FILE   = os.getenv("SSL_CERT_FILE", "")

# Only set SSL certificate environment variables if the certificate file exists
# This prevents SSL errors in local development environments
import os.path
if os.path.exists(SSL_CERT_FILE):
    os.environ.setdefault("REQUESTS_CA_BUNDLE", SSL_CERT_FILE)
    os.environ["REQUESTS_CA_BUNDLE"] = SSL_CERT_FILE
    os.environ["SSL_CERT_FILE"] = SSL_CERT_FILE
else:
    # For local development, don't set SSL certificate paths that don't exist
    SSL_CERT_FILE = None

# _client_lock = asyncio.Lock()
# _cached_client: Optional[AsyncOpenAI] = None

async def get_incident_by_id(incident_id: str) -> Optional[Dict[str, Any]]:

    INC_KEYS: List[str] = [
    'number',
    'opened_at',
    'active',
    'phase_state',
    'state_display'
    'priority',
    'risk',
    'u_environment',
    'short_description',
    'description',
    'cmdb_ci',
    'business_service'
    ]

    # If USE_RAG_ANYTHING is enabled, return a mock incident for demo purposes
    if USE_RAG_ANYTHING:
        return {
            "id": incident_id,
            "number": incident_id,
            "short_description": f"Sample incident {incident_id} for demo purposes",
            "description": f"This is a mock incident created for demonstration. In a real environment, this would be fetched from the incident management system.",
            "priority": "2",
            "state_display": "Resolved",
            "risk": "Low",
            "u_environment": "Production",
            "opened_at": "2024-01-15T10:30:00Z",
            "cmdb_ci": "web-server-prod-01",
            "business_service": "Customer Portal"
        }

    if elastic_client is None:
        raise RuntimeError("ElasticSearch client not initialized")

    number = incident_id.upper()
    # Exact match
    exact_query = {
    "query": {
            "term": {
            "number": number
                }
            }
        }


    exact_response = elastic_client.search(index=ES_INDEX_INCIDENT_NAME, body=exact_query)
    exact_hits = exact_response.get("hits", {}).get("hits", [])

    if exact_hits:
        incident_doc = exact_hits[0]["_source"]
        filtred_doc = {}
        # filtred_doc = {key:incident_doc.get(key) for key, _ in incident_doc.items() if key in INC_KEYS}
        filtred_doc['id'] = incident_doc.get("number", "")
        filtred_doc['number'] = incident_doc.get("number", "")
        filtred_doc['opened_at'] = incident_doc.get("opened_at", "")
        filtred_doc['active'] = incident_doc.get("active", "")
        filtred_doc['state_display'] = incident_doc.get("state_display", "")
        filtred_doc['priority'] = incident_doc.get("priority", "")
        filtred_doc['risk'] = incident_doc.get("risk", "")
        filtred_doc['u_environment'] = incident_doc.get("u_environment", "")
        filtred_doc['short_description'] = incident_doc.get("short_description", "")
        filtred_doc['description'] = incident_doc.get("description", "")
        filtred_doc['cmdb_ci'] = incident_doc.get("cmdb_ci", "")
        filtred_doc['business_service'] = incident_doc.get("business_service", "")

        return {
            "search execution": "exact_match",
            **filtred_doc
        }

    # Suggestions
    fuzzy_query = {
        "query": {
            "prefix": {
                "number": {
                    "value": number
                }
            }
        },
        "size": 5
        }

    fuzzy_response = elastic_client.search(index=ES_INDEX_INCIDENT_NAME, body=fuzzy_query)
    fuzzy_hits = fuzzy_response.get("hits", {}).get("hits", [])
    suggestions = [hit["_source"]["number"] for hit in fuzzy_hits]
    return {
        "execution": "suggestion",
        "message": f"Incident number '{number}' not found.",
        "suggestions": suggestions if suggestions else "No similar incidents found."
    }

    return None

async def semantic_search_incidents(
    text_short_desc: str,
    text_desc: str,
    priorities=("1", "2", "3"),
    states=("Closed", "Resolved"),
    limit: int = 5) -> List[Dict]:
    """
    If RagAnything is OFF -> Elastic
    If RagAnything is ON  -> Stub RagAnything
    """
    # if DEMO:
    #     return demo_semantic_search_incidents(text_short_desc, text_desc, priorities, states, limit)
    # raise NotImplementedError("Wire your real semantic_search_incidents here.")

    # ElasticSearch version
    if elastic_client is None:
        raise RuntimeError("ElasticSearch client not initialized")

    common_filter = [
        {"range": {"opened_at": {"gte": "now-2y", "lte": "now"}}},
        {"terms": {"priority": list(priorities)}},
        {"terms": {"state_display": list(states)}},
        {
            "bool": {
                "should": [
                    {"exists": {"field": "close_notes"}},
                    {"exists": {"field": "close_code"}},
                ],
                "minimum_should_match": 1,
            }
        },
    ]

    body = {
        "size": limit,
        "knn": [
            {
                "field": "short_description_embedding",
                "query_vector_builder": {
                    "text_embedding": {
                        'model_id': ES_MODEL_ID,
                        "model_text": 'query: ' + text_short_desc,}
                },
                "k": 200,
                "num_candidates": 2000,
                "boost": 1.0,
                "filter": common_filter,
            },
            {
                "field": "description_embedding",
                "query_vector_builder": {
                    "text_embedding": {
                        'model_id': ES_MODEL_ID,
                        "model_text": 'query: ' + text_desc,}
                },
                "k": 200,
                "num_candidates": 2000,
                "boost": 1.5,
                "filter": common_filter,
            },
        ],
        "rank": {"rrf": {"rank_window_size": 100, "rank_constant": 60}},
        "_source": {
            "includes": [
                "number", "short_description", "description",
                "priority", "state", "opened_at",
                "cmdb_ci", "business_service",
                "close_notes", "close_code",
                # "work_notes_display",
            ]
        },
    }

    res = elastic_client.search(index=ES_INDEX_INCIDENT_NAME, body=body)
    return res.get("hits", {}).get("hits", [])

async def _resolve_redirect(url: str) -> str:
    """Résout l’URL finale (si ton service redirige)."""
    async with httpx.AsyncClient(verify=SSL_CERT_FILE if SSL_CERT_FILE else True, follow_redirects=True, timeout=10) as cli:
        r = await cli.head(url)
        r.raise_for_status()
        return str(r.url)

async def get_openai_client() -> AsyncOpenAI:
    """
    Retourne un client AsyncOpenAI configuré pour l'API OpenAI.
    """
    global _cached_client, _client_lock

    if _cached_client is not None:
        return _cached_client

    if _client_lock is None:
        _client_lock = asyncio.Lock()

    async with _client_lock:
        if _cached_client:
            return _cached_client

        # Use the base URL directly without redirect resolution for OpenAI API
        base = OPENAI_BASE_URL

        # For standard OpenAI API, use the default authentication (api_key parameter)
        # Don't use custom auth headers for the official OpenAI API
        if "api.openai.com" in OPENAI_BASE_URL:
            http_client = httpx.AsyncClient(
                verify=not (SSL_CERT_FILE == ""),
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
                verify=SSL_CERT_FILE if SSL_CERT_FILE else True,
                timeout=60
            )
            _cached_client = AsyncOpenAI(
                base_url=base,
                api_key=OPENAI_API_KEY,
                http_client=http_client,
            )

        return _cached_client

async def ask_text(prompt: str,
                 system: str="You are a helpful SRE assistant",
                 temperature: float = 0.0,
                 max_tokens: int = 500) -> str:
    """
    Appel texte minimal /v1/chat/completions (OpenAI-compatible).
    """
    client = await get_openai_client()
    resp = await client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()

_cached_client: Optional[AsyncOpenAI]     = None
_client_lock:   Optional[asyncio.Lock]    = None

_httpx_client:  Optional[httpx.AsyncClient] = None
_httpx_lock:  Optional[asyncio.Lock] = None
_cached_base:   Optional[str]             = None


async def _resolve_redirect(url: str) -> str:
    """
    Résout l’URL finale par HEAD si ton service redirige. Purement async.
    """
    if not url:
        return url
    async with httpx.AsyncClient(verify=SSL_CERT_FILE if SSL_CERT_FILE else True, follow_redirects=True, timeout=15.0) as cli:
        r = await cli.head(url)
        r.raise_for_status()
        return str(r.url)

async def _get_httpx_client() -> httpx.AsyncClient:
    """
    Crée un httpx.AsyncClient réutilisable — seulement au premier appel.
    (Aucun objet async créé à l'import.)
    """
    global _httpx_client, _httpx_lock
    if _httpx_client is not None:
        return _httpx_client

    if _httpx_lock is None:
        _httpx_lock = asyncio.Lock()  # ✅ créé DANS une coroutine (loop présente)

    async with _httpx_lock:
        if _httpx_client is None:
            # Si ton backend exige un header custom (ex: "api_key": ...), dé-commente:
            # headers = {"api_key": OPENAI_API_KEY}   # <— exemple
            # _httpx_client = httpx.AsyncClient(verify=SSL_CERT_FILE, timeout=60.0, headers=headers)
            _httpx_client = httpx.AsyncClient(verify=SSL_CERT_FILE if SSL_CERT_FILE else True, timeout=60.0)
    return _httpx_client



async def ask_text(
    prompt: str,
    system: Optional[str] = None,
    temperature: float = 0.3,
    max_tokens: int = 900,
) -> str:
    """
    Appel chat.completions OpenAI compatible (async).
    Utilisé pour: classification d'intent, rédaction de réponse, fallback.
    """
    client = await get_openai_client()

    messages: List[Dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    resp = await client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()
