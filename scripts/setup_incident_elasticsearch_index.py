#!/usr/bin/env python
"""
Script to create and configure the Elasticsearch index for incident data.
This script creates the 'opendata-aiops_internal-incident-similarity_ukg2' index
with proper mappings for incident management and KNN semantic search.

Based on the data structure expected by the advisor_app.
"""

import sys
import json
from datetime import datetime, timedelta
from elasticsearch import Elasticsearch
from elasticsearch.exceptions import RequestError

# Configuration
ES_HOST = "localhost"
ES_PORT = 9200
INDEX_NAME = "opendata-aiops_internal-incident-similarity_ukg2"
EMBEDDING_MODEL_ID = "multilingual-e5-large"
EMBEDDING_DIM = 1024  # multilingual-e5-large produces 1024-dimensional vectors


def create_index_mapping():
    """Define the index mapping for incident documents with embeddings."""
    return {
        "settings": {
            "number_of_shards": 1,
            "number_of_replicas": 0
        },
        "mappings": {
            "properties": {
                # Incident identifiers
                "number": {
                    "type": "keyword"
                },

                # Text fields for incident description
                "short_description": {
                    "type": "text",
                    "analyzer": "standard",
                    "fields": {
                        "keyword": {
                            "type": "keyword",
                            "ignore_above": 256
                        }
                    }
                },
                "description": {
                    "type": "text",
                    "analyzer": "standard"
                },

                # Vector embeddings for semantic search
                "short_description_embedding": {
                    "type": "dense_vector",
                    "dims": EMBEDDING_DIM,
                    "index": True,
                    "similarity": "cosine"
                },
                "description_embedding": {
                    "type": "dense_vector",
                    "dims": EMBEDDING_DIM,
                    "index": True,
                    "similarity": "cosine"
                },

                # Incident metadata
                "opened_at": {
                    "type": "date",
                    "format": "strict_date_optional_time||epoch_millis"
                },
                "active": {
                    "type": "boolean"
                },
                "phase_state": {
                    "type": "keyword"
                },
                "state_display": {
                    "type": "keyword"
                },
                "priority": {
                    "type": "keyword"
                },
                "risk": {
                    "type": "keyword"
                },
                "u_environment": {
                    "type": "keyword"
                },

                # Related entities
                "cmdb_ci": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "text"},
                        "id": {"type": "keyword"},
                        "type": {"type": "keyword"}
                    }
                },
                "business_service": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "text"},
                        "id": {"type": "keyword"},
                        "type": {"type": "keyword"}
                    }
                },

                # Resolution data
                "close_notes": {
                    "type": "text",
                    "analyzer": "standard"
                },
                "close_code": {
                    "type": "keyword"
                },
                "resolved_at": {
                    "type": "date",
                    "format": "strict_date_optional_time||epoch_millis"
                },
                "state": {
                    "type": "keyword"
                },

                # Additional fields that might be useful
                "work_notes_display": {
                    "type": "text",
                    "analyzer": "standard"
                },
                "impact": {
                    "type": "keyword"
                },
                "urgency": {
                    "type": "keyword"
                }
            }
        }
    }


def generate_sample_incidents():
    """Generate sample incident documents with realistic data."""

    # Base date for generating timestamps
    base_date = datetime.now() - timedelta(days=365)

    incidents = [
        {
            "number": "INC10447308",
            "short_description": "Database connection timeout in payment service",
            "description": "Users are experiencing timeout errors when processing payments. The payment service is unable to connect to the primary database. Error logs show 'Connection timeout after 30 seconds'. This is impacting all payment transactions across the platform.",
            "opened_at": (base_date + timedelta(days=30)).isoformat(),
            "resolved_at": (base_date + timedelta(days=30, hours=2)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "1",
            "risk": "High",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Payment Processing Service",
                "id": "ci_payment_svc_001",
                "type": "Application Service"
            },
            "business_service": {
                "name": "E-commerce Platform",
                "id": "bs_ecommerce_001",
                "type": "Business Service"
            },
            "close_notes": "Issue resolved by restarting the database connection pool and updating the connection timeout settings from 30s to 60s. Implemented monitoring alerts for database connection health.",
            "close_code": "Solved (Permanently)",
            "impact": "1",
            "urgency": "1"
        },
        {
            "number": "INC10447320",
            "short_description": "Network connectivity issues affecting API gateway",
            "description": "Intermittent network connectivity issues causing API gateway timeouts. Users report slow response times and failed API calls. Network monitoring shows packet loss between load balancer and backend services.",
            "opened_at": (base_date + timedelta(days=45)).isoformat(),
            "resolved_at": (base_date + timedelta(days=45, hours=4)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "2",
            "risk": "Medium",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "API Gateway Cluster",
                "id": "ci_api_gateway_001",
                "type": "Network Device"
            },
            "business_service": {
                "name": "API Management Platform",
                "id": "bs_api_mgmt_001",
                "type": "Business Service"
            },
            "close_notes": "Network team identified and replaced faulty network switch causing packet loss. Updated network monitoring thresholds and implemented redundant routing.",
            "close_code": "Solved (Permanently)",
            "impact": "2",
            "urgency": "2"
        },
        {
            "number": "INC10447335",
            "short_description": "Database performance degradation - slow queries",
            "description": "Database queries are running significantly slower than normal. Query execution times have increased from 200ms average to 5-10 seconds. This is affecting application response times and user experience across multiple services.",
            "opened_at": (base_date + timedelta(days=60)).isoformat(),
            "resolved_at": (base_date + timedelta(days=60, hours=6)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "1",
            "risk": "High",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Primary Database Server",
                "id": "ci_db_primary_001",
                "type": "Database"
            },
            "business_service": {
                "name": "Customer Data Platform",
                "id": "bs_customer_data_001",
                "type": "Business Service"
            },
            "close_notes": "Database performance issue was caused by missing indexes on frequently queried tables. Added appropriate indexes and optimized slow-running queries. Implemented query performance monitoring.",
            "close_code": "Solved (Permanently)",
            "impact": "1",
            "urgency": "1"
        },
        {
            "number": "INC10447342",
            "short_description": "Application timeout errors in user authentication service",
            "description": "Users are experiencing timeout errors during login attempts. The authentication service is timing out after 30 seconds. Error rate has increased to 15% of all login attempts. This is preventing users from accessing the application.",
            "opened_at": (base_date + timedelta(days=75)).isoformat(),
            "resolved_at": (base_date + timedelta(days=75, hours=3)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "1",
            "risk": "High",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Authentication Service",
                "id": "ci_auth_svc_001",
                "type": "Application Service"
            },
            "business_service": {
                "name": "User Management Platform",
                "id": "bs_user_mgmt_001",
                "type": "Business Service"
            },
            "close_notes": "Authentication timeout was caused by increased load and insufficient connection pooling. Scaled up authentication service instances and optimized connection pool configuration. Added auto-scaling policies.",
            "close_code": "Solved (Permanently)",
            "impact": "1",
            "urgency": "1"
        },
        {
            "number": "INC10523456",
            "short_description": "Email service outage - emails not being delivered",
            "description": "Complete email service outage affecting both internal and external email delivery. SMTP server is not responding to connection requests. Queue shows 2000+ pending emails. Business impact includes customer communications and internal notifications.",
            "opened_at": (base_date + timedelta(days=90)).isoformat(),
            "resolved_at": (base_date + timedelta(days=90, hours=5)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "1",
            "risk": "Critical",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Email Server Cluster",
                "id": "ci_email_cluster_001",
                "type": "Mail Server"
            },
            "business_service": {
                "name": "Communication Services",
                "id": "bs_communications_001",
                "type": "Business Service"
            },
            "close_notes": "Email service outage was caused by disk space exhaustion on the mail server. Cleared log files, increased disk capacity, and implemented disk space monitoring alerts. All queued emails were successfully delivered.",
            "close_code": "Solved (Permanently)",
            "impact": "1",
            "urgency": "1"
        },
        {
            "number": "INC10556789",
            "short_description": "Web application SSL certificate expired",
            "description": "Web application is showing SSL certificate warnings and users cannot access the site securely. Certificate expired yesterday at midnight. This is preventing secure connections to the main application portal.",
            "opened_at": (base_date + timedelta(days=105)).isoformat(),
            "resolved_at": (base_date + timedelta(days=105, hours=1)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "2",
            "risk": "Medium",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Web Application Portal",
                "id": "ci_web_portal_001",
                "type": "Web Application"
            },
            "business_service": {
                "name": "Customer Portal",
                "id": "bs_customer_portal_001",
                "type": "Business Service"
            },
            "close_notes": "Updated SSL certificate with new one valid for 2 years. Implemented automated certificate renewal process and monitoring alerts 30 days before expiration.",
            "close_code": "Solved (Permanently)",
            "impact": "2",
            "urgency": "2"
        },
        {
            "number": "INC10567890",
            "short_description": "File storage service running out of space",
            "description": "File storage service showing 95% disk utilization warning. Users are starting to experience upload failures. Storage growth rate is 2GB per day and system will be full within 48 hours if not addressed.",
            "opened_at": (base_date + timedelta(days=120)).isoformat(),
            "resolved_at": (base_date + timedelta(days=120, hours=8)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "2",
            "risk": "Medium",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "File Storage Cluster",
                "id": "ci_storage_cluster_001",
                "type": "Storage System"
            },
            "business_service": {
                "name": "Document Management System",
                "id": "bs_document_mgmt_001",
                "type": "Business Service"
            },
            "close_notes": "Added additional storage capacity (500GB) and implemented automated cleanup of temporary files older than 30 days. Set up storage monitoring and alerting at 80% utilization.",
            "close_code": "Solved (Permanently)",
            "impact": "3",
            "urgency": "2"
        },
        {
            "number": "INC10578901",
            "short_description": "Backup job failures for customer database",
            "description": "Nightly backup job for customer database has been failing for the past 3 days. Error logs indicate 'insufficient disk space on backup target'. Last successful backup was 72 hours ago, creating data recovery risk.",
            "opened_at": (base_date + timedelta(days=135)).isoformat(),
            "resolved_at": (base_date + timedelta(days=135, hours=4)).isoformat(),
            "active": False,
            "phase_state": "Closed",
            "state_display": "Resolved",
            "state": "6",
            "priority": "2",
            "risk": "High",
            "u_environment": "Production",
            "cmdb_ci": {
                "name": "Backup Storage System",
                "id": "ci_backup_storage_001",
                "type": "Storage System"
            },
            "business_service": {
                "name": "Data Protection Services",
                "id": "bs_data_protection_001",
                "type": "Business Service"
            },
            "close_notes": "Cleared old backup files and increased backup storage capacity. Implemented backup retention policy and automated cleanup. Successfully completed full backup verification.",
            "close_code": "Solved (Permanently)",
            "impact": "2",
            "urgency": "2"
        }
    ]

    # Add dummy embeddings to each incident
    for i, incident in enumerate(incidents):
        # Generate simple dummy embeddings (in production, these would be created by the multilingual-e5-large model)
        short_desc_embedding = [0.001 * ((i * 7 + idx) % 100 + 1) for idx in range(EMBEDDING_DIM)]
        desc_embedding = [0.001 * ((i * 11 + idx) % 100 + 1) for idx in range(EMBEDDING_DIM)]

        incident["short_description_embedding"] = short_desc_embedding
        incident["description_embedding"] = desc_embedding

        # Add work notes if not present
        if "work_notes_display" not in incident:
            incident["work_notes_display"] = f"Initial investigation and resolution for {incident['number']}"

    return incidents


def add_sample_incidents(es, index_name):
    """Add sample incident documents for testing."""
    incidents = generate_sample_incidents()

    print(f"\nAdding {len(incidents)} sample incident documents...")

    for i, incident in enumerate(incidents, 1):
        try:
            es.index(index=index_name, document=incident)
            print(f"  ✓ Incident {i} indexed: {incident['number']} - {incident['short_description'][:50]}...")
        except Exception as e:
            print(f"  ✗ Failed to index incident {i} ({incident['number']}): {e}")

    # Refresh the index to make documents searchable
    try:
        es.indices.refresh(index=index_name)
        print("  ✓ Index refreshed")
    except Exception as e:
        print(f"  ⚠ Warning: Failed to refresh index: {e}")


def verify_index_setup(es, index_name):
    """Verify that the index is properly set up and contains the expected data."""
    print("\n5. Verifying index setup...")

    try:
        # Check index stats
        stats = es.indices.stats(index=index_name)
        doc_count = stats["indices"][index_name]["total"]["docs"]["count"]
        print(f"  ✓ Document count: {doc_count}")

        # Test a simple search
        test_query = {
            "query": {"match_all": {}},
            "size": 1
        }

        response = es.search(index=index_name, body=test_query)
        if response["hits"]["total"]["value"] > 0:
            sample_doc = response["hits"]["hits"][0]["_source"]
            print(f"  ✓ Sample document found: {sample_doc.get('number', 'N/A')}")

        # Test KNN search capability
        if doc_count > 0:
            knn_test = {
                "knn": {
                    "field": "short_description_embedding",
                    "query_vector": [0.1] * EMBEDDING_DIM,
                    "k": 1,
                    "num_candidates": 10
                },
                "size": 1
            }

            try:
                knn_response = es.search(index=index_name, body=knn_test)
                if knn_response["hits"]["total"]["value"] > 0:
                    print("  ✓ KNN search functionality verified")
                else:
                    print("  ⚠ Warning: KNN search returned no results")
            except Exception as e:
                print(f"  ⚠ Warning: KNN search test failed: {e}")

        print("  ✓ Index verification completed successfully")

    except Exception as e:
        print(f"  ✗ Verification failed: {e}")


def main():
    # Check for --auto flag for non-interactive mode
    auto_mode = "--auto" in sys.argv

    print("=" * 80)
    print("Incident Management Elasticsearch Index Setup")
    print("=" * 80)
    print(f"Target Index: {INDEX_NAME}")
    print(f"Embedding Model: {EMBEDDING_MODEL_ID}")
    print(f"Embedding Dimensions: {EMBEDDING_DIM}")

    # Connect to Elasticsearch
    print(f"\n1. Connecting to Elasticsearch at http://{ES_HOST}:{ES_PORT}...")
    es = Elasticsearch(
        hosts=[{"host": ES_HOST, "port": ES_PORT, "scheme": "http"}],
        request_timeout=30
    )

    # Check connection
    try:
        if not es.ping():
            print("✗ Failed to connect to Elasticsearch")
            print("  Make sure Elasticsearch is running on the specified host and port")
            sys.exit(1)
        print("  ✓ Connected successfully")
    except Exception as e:
        print(f"✗ Connection error: {e}")
        sys.exit(1)

    # Check if index exists
    print(f"\n2. Checking if index '{INDEX_NAME}' exists...")
    index_exists = es.indices.exists(index=INDEX_NAME)

    if index_exists:
        print(f"  ⚠ Index '{INDEX_NAME}' already exists")
        if auto_mode:
            print("  Auto mode: Deleting existing index...")
            es.indices.delete(index=INDEX_NAME)
            print("  ✓ Index deleted")
        else:
            response = input("  Do you want to delete and recreate it? (yes/no): ").lower()
            if response == "yes":
                print("  Deleting existing index...")
                es.indices.delete(index=INDEX_NAME)
                print("  ✓ Index deleted")
            else:
                print("  Keeping existing index")
                verify_index_setup(es, INDEX_NAME)
                return

    # Create index
    print(f"\n3. Creating index '{INDEX_NAME}' with incident mappings...")
    try:
        mapping = create_index_mapping()
        es.indices.create(index=INDEX_NAME, body=mapping)
        print("  ✓ Index created successfully")
        print("  ✓ Mappings configured for incident data and KNN search")
    except RequestError as e:
        print(f"  ✗ Failed to create index: {e.info}")
        sys.exit(1)
    except Exception as e:
        print(f"  ✗ Unexpected error: {e}")
        sys.exit(1)

    # Add sample incidents
    print("\n4. Adding sample incident data...")
    if auto_mode:
        print("  Auto mode: Adding sample incidents...")
        add_sample_incidents(es, INDEX_NAME)
    else:
        response = input("  Do you want to add sample incident documents for testing? (yes/no): ").lower()
        if response == "yes":
            add_sample_incidents(es, INDEX_NAME)
        else:
            print("  Skipping sample incident data")

    # Verify setup
    verify_index_setup(es, INDEX_NAME)

    print("\n" + "=" * 80)
    print("✓ Incident Elasticsearch index setup complete!")
    print("=" * 80)
    print(f"\nIndex name: {INDEX_NAME}")
    print(f"Elasticsearch: http://{ES_HOST}:{ES_PORT}")
    print(f"Model ID for embeddings: {EMBEDDING_MODEL_ID}")
    print("\nThe index is now ready for:")
    print("- Incident lookup by number (exact and prefix search)")
    print("- Semantic search using KNN on description embeddings")
    print("- Filtering by priority, state, date ranges")
    print("- Resolution data retrieval (close_notes, close_code)")
    print("\nNote: Sample incidents use dummy embeddings.")
    print("In production, embeddings should be generated by the multilingual-e5-large model.")
    print("=" * 80)


if __name__ == "__main__":
    main()
