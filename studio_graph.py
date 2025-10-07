"""
LangGraph Studio entry point for the Incident Advisor workflow.
This module exposes the graph for LangGraph Studio visualization and debugging.
"""

from advisor_app.graph_workflow import build_graph
from advisor_app.models import GraphState

# Create the graph for LangGraph Studio
graph = build_graph()

# Export the graph function for langgraph.json
def create_graph():
    """Factory function to create the incident advisor graph."""
    return build_graph()

# Make sure the graph is available for Studio
__all__ = ["graph", "create_graph", "GraphState"]
