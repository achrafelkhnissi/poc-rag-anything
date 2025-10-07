# Scripts Directory

This directory contains utility scripts for setting up and managing the project infrastructure.

## setup_incident_elasticsearch_index.py

Creates and configures the Elasticsearch index for incident data with the structure expected by the advisor_app.

### Features

- **Index Creation**: Sets up the `opendata-aiops_internal-incident-similarity_ukg2` index with proper mappings
- **KNN Search Support**: Configures dense vector fields for semantic search using multilingual-e5-large embeddings
- **Sample Data**: Generates realistic incident documents for testing and development
- **Data Verification**: Tests index functionality including KNN search capabilities

### Data Structure

The script creates incidents with all fields expected by the application:

**Core Fields:**
- `number` - Incident identifier (e.g., "INC10447308")
- `short_description` - Brief summary of the incident
- `description` - Detailed description
- `short_description_embedding` - Vector embedding for semantic search
- `description_embedding` - Vector embedding for detailed content search

**Metadata Fields:**
- `opened_at`, `resolved_at` - Timestamps
- `active` - Boolean status
- `phase_state`, `state_display`, `state` - Status information
- `priority` - Business priority (1, 2, 3)
- `risk` - Risk level
- `u_environment` - Environment (Production, etc.)

**Related Entities:**
- `cmdb_ci` - Configuration Item (name, id, type)
- `business_service` - Business Service (name, id, type)

**Resolution Data:**
- `close_notes` - Resolution details
- `close_code` - Resolution classification
- `impact`, `urgency` - Business impact metrics

### Usage

```bash
# Interactive mode (prompts for confirmation)
python scripts/setup_incident_elasticsearch_index.py

# Automatic mode (no prompts, recreates index)
python scripts/setup_incident_elasticsearch_index.py --auto
```

### Prerequisites

1. Elasticsearch running on localhost:9200 (or modify ES_HOST/ES_PORT in script)
2. Python packages: `elasticsearch`

### Sample Incidents

The script generates 8 realistic incident examples covering common IT scenarios:
- Database connectivity issues
- Network problems
- Performance degradation
- Authentication timeouts
- Email service outages
- SSL certificate expiration
- Storage capacity issues
- Backup failures

Each incident includes:
- Realistic descriptions and metadata
- Proper resolution notes and close codes
- Related CI and business service information
- Dummy vector embeddings (1024-dimensional)

### Note on Embeddings

The sample data includes dummy embeddings for testing. In production, embeddings should be generated using the `multilingual-e5-large` model configured in your Elasticsearch cluster.

## setup_elasticsearch_index.py

Original script for setting up a different index structure (document-based RAG system). This creates the `opendata-aiops_internal-eureka` index for general document search.
