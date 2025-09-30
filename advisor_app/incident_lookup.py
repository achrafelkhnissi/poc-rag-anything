import os

from typing import Optional, List, Dict
from elasticsearch import Elasticsearch
from config import CONFIG


# -------- CONFIG -------- #
USE_RAG_ANYTHING = False
ES_INDEX_INCIDENT_NAME = os.getenv('ES_INDEX_INCIDENT_NAME', 'opendata-aiops_internal-incident-similarity_ukg2')
ES_MODEL_ID = os.getenv('ES_MODEL_ID','multilingual-e5-large')
KEY_LOC = os.getenv('KEY_LOC','/mnt/data/certs/aiops-opendata-prod.key')
CTR_LOC = os.getenv('CTR_LOC','/mnt/data/certs/aiops-opendata-prod.crt')
ES_HOST = os.getenv('ES_HOST','https://es-opendata.group.echonet:9200')
CA_CERT = os.getenv('CA_CERT','/mnt/data/certs/cert.pem')

# -------- Elastic Client -------- #
elastic_client: Optional[Elasticsearch] = None
es_config = {
    'hosts': ES_HOST,
    'ca_certs': CA_CERT,
    'client_cert': CTR_LOC,
    'client_key': KEY_LOC
}
elastic_client = Elasticsearch(**es_config, request_timeout=3600, verify_certs=True)


async def get_incident_by_id(incident_id: str) -> Optional[Dict]:
    """
    Récupère un incident par son ID.
    If RagAnything is OFF -> Elastic
    If RagAnything is ON  -> Stub RagAnything
    """
    if USE_RAG_ANYTHING:
        return {"id": incident_id, "source": "raganything"}

    if elastic_client is None:
        raise RuntimeError("ElasticSearch client not initialized")

    number = incident_id.upper()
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
        filtred_doc = {key:incident_doc.get(key) for key, _ in incident_doc.items() if key in CONFIG.INC_KEYS}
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

    return elastic_client.search(index=ES_INDEX_INCIDENT_NAME, body=body)


