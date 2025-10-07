# PoC RAG Anything - Incident Advisor

This project implements an intelligent incident management system using LangGraph for workflow orchestration and RAG (Retrieval-Augmented Generation) for incident resolution recommendations.

## Quick Start

### Running the Streamlit App
```bash
# Install dependencies
pip install -r req.txt

# Copy and configure environment
cp .env.example .env
# Edit .env with your API keys

# Run the Streamlit application
streamlit run advisor_app/app.py
```

### Using LangGraph Studio
```bash
# Install LangGraph CLI
pip install langgraph-cli

# Start LangGraph Studio
langgraph dev

# Open http://localhost:8123 in your browser
```

For detailed LangGraph Studio usage, see [LANGGRAPH_STUDIO.md](LANGGRAPH_STUDIO.md).

---

# Technical Design Review (TDR) – Exploration Branch

## 1. Objectif
La branche **Exploration** permet de répondre aux questions de l’utilisateur concernant un incident précis :
- Résumé narratif (*storytelling* de l’incident),
- Exploration de champs spécifiques (priorité, statut, impact, CI impactés),
- Fournir une vue détaillée uniquement sur l’incident détecté (*pinned*).

## 2. Détection de l’intention

### a) Classifier (via LLM)
- Le nœud `node_classify_or_menu` envoie la query utilisateur au LLM avec un prompt `SYSTEM_INTENT_MENU`.
- Le modèle retourne un label : **GENERAL**, **RESOLUTION** ou **EXPLORE**.

### b) Fallback heuristique
- Regex : présence de `INC|id+` → **EXPLORE**.
- Mots clés *explore*, *what do you know about incident*, *tell me about incident* → **EXPLORE**.

### c) Routing Graph
- Si `state.intent == EXPLORE` → graphe route vers la branche **Exploration**.

## 3. Tools utilisés

a) `get_incident_by_id(incident_id)` : récupère un incident depuis **Elasticsearch**.

b) LLM (`# ask_text`) avec `PROMPT_EXPLORE_INCIDENT` : génère un résumé enrichi ou une réponse ciblée
*(peut ne pas être considéré comme un “tool”)*.


## 4. Nœuds du Graphe (Exploration Branch)

### a) node_pinned
- Vérifie si un incident est déjà *pinned*.
- Sinon, essaie d’extraire un incident id de la query.
- Appelle `get_incident_by_id`.
- Si trouvé → stocke dans `state.pinned_incident`.

### b) node_incident_exploration
- Construit un contexte incident : id, description, priorité, statut, impact, CI, business service.
- Génère le prompt complet pour le LLM et renseigne `state.answer`.

### c) node_answer
- Formate la réponse finale et la renvoie à l’utilisateur.

## Appendix – Exemples d’intentions

- `who is Shakespeare ?` → **GENERAL**
- `Can you check INC12151523?` → **EXPLORE**
- `What do you know about INC11588803?` → **EXPLORE**
- `What is the priority of this incident?` → **EXPLORE**
- `propose a resolution for this incident.` → **RESOLUTION**
