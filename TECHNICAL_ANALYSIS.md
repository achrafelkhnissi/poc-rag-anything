# Technical Analysis: Exploration POC - Intelligent Incident Response System

## Executive Summary

The **Exploration POC** is an intelligent incident management system that combines Large Language Models (LLMs), vector search, and graph-based workflows to provide automated incident analysis, exploration, and resolution guidance. The system implements a sophisticated intent classification mechanism to route user queries through specialized processing pipelines optimized for different types of incident-related interactions.

## System Architecture

### Core Technologies

- **LangGraph**: Orchestrates the decision workflow as a state machine
- **OpenAI/LLM Integration**: Provides natural language understanding and generation
- **Elasticsearch**: Stores incident data with vector embeddings for semantic search
- **Streamlit**: Web interface for user interactions
- **Python/AsyncIO**: Asynchronous processing for performance

### High-Level Architecture

```
[User Query] → [Intent Classification] → [Workflow Routing] → [Processing Pipeline] → [Response Generation]
                                                ↓
                                        [GENERAL|RESOLUTION|EXPLORE]
                                                ↓
                                     [Specialized Node Processing]
```

## Intent Classification System

The system implements a three-tier intent classification mechanism:

### 1. Primary LLM Classification

- **Input**: User query text
- **Process**: LLM analyzes the query using `SYSTEM_INTENT_MENU` prompt
- **Output**: One of three intents:
  - **GENERAL**: Explanatory IT Q&A (definitions, concepts)
  - **RESOLUTION**: Troubleshooting and incident resolution guidance
  - **EXPLORE**: Incident-specific exploration and analysis

### 2. Regex Fallback Detection

- **Pattern**: `INC\d+` or `INC[\s\-:_]*([0-9]{6,})`
- **Rule**: Presence of incident ID → **EXPLORE** intent
- **Purpose**: Ensures incident references are always captured

### 3. Heuristic Fallback

- **Keywords**: "error", "incident", "fix", "resolve", "failed", "issue", "crash", "down", "timeout"
- **Logic**: Keyword presence → **RESOLUTION**, otherwise **GENERAL**
- **Purpose**: Provides classification when LLM is unavailable

## Workflow Processing Pipelines

### GENERAL Branch

**Purpose**: Handle general IT knowledge queries

**Processing Flow**:

1. `node_general`: Uses `SYSTEM_GENERAL` prompt for knowledge-based responses
2. `node_update_memory`: Updates conversation history
3. **End**: Returns formatted answer

**Characteristics**:

- Conversational, concise responses
- Markdown formatting
- No incident data retrieval
- Focus on educational content

### EXPLORE Branch

**Purpose**: Deep-dive analysis of specific incidents

**Processing Flow**:

1. `node_pinned`: Incident identification and retrieval
   - Extracts incident ID from query or session memory
   - Calls `get_incident_by_id()` to fetch from Elasticsearch
   - Handles incident not found scenarios with suggestions
2. `node_incident_exploration`: Contextual analysis
   - Builds incident context (description, priority, state, impact, CI, business service)
   - Uses `PROMPT_EXPLORE_INCIDENT_V2` for narrative generation
   - Adapts response style based on query specificity
3. `node_update_memory`: Session state management

**Key Features**:

- **Incident Pinning**: Maintains incident context across conversation
- **Smart Responses**: Specific field queries vs. comprehensive summaries
- **Rich Context**: Includes business impact, technical details, and timeline
- **Human-Readable Formatting**: Converts technical data to narrative form

### RESOLUTION Branch

**Purpose**: Provide incident resolution guidance using similarity matching

**Processing Flow**:

1. `node_pinned`: Establishes incident context
2. `node_retrieve`: Semantic similarity search
   - Dual vector search on short description and description embeddings
   - Reciprocal Rank Fusion (RRF) for result ranking
   - Filtering by priority, state, and temporal constraints
3. `node_decide`: Decision logic for response mode
   - **Hit Mode**: High-confidence similar incident found
   - **Fallback Mode**: No sufficiently similar incidents
4. `node_draft`: Response generation
   - **Hit**: Uses similar incident resolution as template
   - **Fallback**: Generic troubleshooting playbook
5. `node_format`: Final response formatting
6. `node_update_memory`: State persistence

**Decision Logic**:

- **Rank Threshold**: Top result within top 2 positions
- **Relative Guards**:
  - Score share ≥ 30% of top results
  - Margin ≥ 15% between top results
- **Deduplication**: Removes duplicate incidents and excludes pinned incident

## Data Integration

### Elasticsearch Integration

**Index**: `opendata-aiops_internal-incident-similarity_ukg2`
**Model**: `multilingual-e5-large` for embeddings

**Search Strategy**:

- **Dual KNN Search**: Separate queries for short description and detailed description
- **Boost Configuration**: Description field weighted 1.5x vs. short description
- **Filtering**:
  - Temporal: Last 2 years
  - Priority: Configurable (default: 1, 2, 3)
  - State: Resolved/Closed incidents only
  - Resolution Data: Must have close_notes or close_code

**Query Structure**:

```json
{
  "knn": [
    {
      "field": "short_description_embedding",
      "query_vector_builder": {
        "text_embedding": {
          "model_id": "multilingual-e5-large",
          "model_text": "query: <user_query>"
        }
      }
    }
  ],
  "rank": { "rrf": { "rank_window_size": 100, "rank_constant": 60 } }
}
```

### Incident Data Schema

**Core Fields**:

- `number`: Incident identifier
- `short_description`: Brief summary
- `description`: Detailed description
- `priority`: Business priority (1-3)
- `state_display`: Current state
- `cmdb_ci`: Configuration item
- `business_service`: Affected service
- `close_notes`: Resolution details
- `close_code`: Resolution classification

## Session Management

### In-Memory State

- **Conversation History**: Last 5 exchanges
- **Pinned Incident**: Current incident context
- **Search Results**: Recent similarity matches
- **Operational Mode**: Last processing mode

### State Persistence

- **GraphState**: Comprehensive workflow state
- **Timing Metrics**: Performance monitoring
- **Debug Logs**: Troubleshooting information

## Response Generation

### Prompt Engineering

**EXPLORE Responses**:

- Narrative summaries (220-270 words)
- Field-specific answers for targeted queries
- Human-readable date formatting
- Professional incident report style

**RESOLUTION Responses**:

- **Hit Mode**: Similar incident analysis with action plan
- **Fallback Mode**: Generic troubleshooting methodology
- Production-safe recommendations
- Numbered action plans with validation steps

### Quality Controls

- **Response Validation**: LLM error handling with fallbacks
- **Content Safety**: No sensitive data exposure
- **Format Consistency**: Markdown standardization
- **Length Limits**: Token management for performance

## Performance Characteristics

### Asynchronous Processing

- **Concurrent Operations**: Parallel LLM and ES calls where possible
- **Lazy Initialization**: Client connections on first use
- **Connection Pooling**: Reusable HTTP clients

### Caching Strategy

- **Client Caching**: OpenAI and Elasticsearch clients
- **Session Memory**: Conversation and state persistence
- **Redirect Resolution**: Base URL caching

### Error Handling

- **Graceful Degradation**: Fallback modes for service failures
- **Timeout Management**: Configurable timeouts (60s default)
- **Retry Logic**: Implicit through async patterns

## Security Implementation

### Authentication

- **API Key Authentication**: Custom header-based auth for LLM service
- **Certificate-Based**: Mutual TLS for Elasticsearch
- **Environment Variables**: Secure credential management

### Data Protection

- **Field Filtering**: Limited incident data exposure
- **SSL/TLS**: Encrypted communications
- **Certificate Validation**: CA certificate verification

## Deployment Configuration

### Environment Variables

```bash
# Elasticsearch Configuration
ES_INDEX_INCIDENT_NAME=opendata-aiops_internal-incident-similarity_ukg2
ES_MODEL_ID=multilingual-e5-large
ES_HOST=https://es-opendata.group.echonet:9200
CA_CERT=/mnt/data/certs/cert.pem
CTR_LOC=/mnt/data/certs/aiops-opendata-prod.crt
KEY_LOC=/mnt/data/certs/aiops-opendata-prod.key

# LLM Configuration
OPENAI_BASE_URL=https://llmaas-ap88967-prod.data.cloud.net.intra
OPENAI_API_KEY=sk-IrvTUvMaL-ITG-AIOPS-dev
OPENAI_MODEL=Meta-Llama-33-70B-Instruct
SSL_CERT_FILE=/mnt/data/certs/cert.pem
```

### Dependencies

- **Core**: `langgraph`, `openai`, `elasticsearch`
- **Web**: `streamlit>=1.36`
- **Utilities**: `httpx_auth`, `loguru`, `graphviz`
- **Data**: `pydantic` for type safety

## Key Innovations

### 1. Multi-Modal Intent Classification

Combines LLM intelligence with regex patterns and heuristics for robust intent detection, ensuring no incident queries are misclassified.

### 2. Adaptive Response Generation

Dynamic response formatting based on query specificity - from single field answers to comprehensive incident narratives.

### 3. Semantic Similarity with Business Logic

Advanced vector search with business rule filtering (priority, state, temporal) and confidence scoring for reliable resolution recommendations.

### 4. Graph-Based Workflow Orchestration

LangGraph provides transparent, debuggable workflow execution with clear state transitions and error handling.

### 5. Production-Safe Design

Conservative decision thresholds, fallback modes, and validation steps ensure system reliability in operational environments.

## Limitations and Considerations

### Current Limitations

1. **Single Session**: No multi-user session management
2. **Memory Scope**: In-process memory (not persistent across restarts)
3. **Language Support**: Primarily English-focused prompts
4. **Scaling**: Single-instance deployment model

### Potential Enhancements

1. **Multi-Tenant Support**: User session isolation
2. **Persistent Memory**: Database-backed conversation history
3. **Real-Time Integration**: Live incident feed integration
4. **Advanced Analytics**: Resolution success tracking and optimization

## Conclusion

The Exploration POC represents a sophisticated approach to intelligent incident management, combining modern AI techniques with practical operational requirements. The system's three-branch architecture (GENERAL, EXPLORE, RESOLUTION) provides comprehensive coverage of incident-related user needs while maintaining high reliability through multiple fallback mechanisms and conservative decision-making processes.

The implementation demonstrates effective integration of vector search, language models, and workflow orchestration to create a production-ready system for incident response automation and knowledge management.
