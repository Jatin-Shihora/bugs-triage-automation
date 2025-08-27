from langgraph.graph import StateGraph, END
from typing import TypedDict, List
from .severity import classify_severity
from .similarity import retrieve_similar
from .cause import infer_cause
from .patch import suggest_patch

# It's better practice to define the state shape explicitly with TypedDict
# for better type hinting and clarity.
class BugState(TypedDict):
    bug_report: str
    severity: str
    severity_rationale: str
    similar_issues: List[dict]
    likely_cause: str
    cause_reasoning: str
    cause_confidence: float
    patch_summary: str
    patch_code: str
    patch_steps: List[str]

def build_graph():
    graph = StateGraph(BugState)

    # Register nodes
    graph.add_node("severity", classify_severity)
    graph.add_node("similarity", retrieve_similar)
    graph.add_node("cause", infer_cause)
    graph.add_node("patch", suggest_patch)

    # Define edges for a sequential flow
    graph.set_entry_point("severity")
    graph.add_edge("severity", "similarity")
    graph.add_edge("similarity", "cause")
    graph.add_edge("cause", "patch")
    graph.add_edge("patch", END)

    return graph.compile()

# Entrypoint for running
def run_pipeline(bug_report: str) -> dict:
    """
    Run the bug triage pipeline on a single bug report.
    """
    # Note: The initial state should match the keys defined in BugState
    initial_state = {"bug_report": bug_report}
    graph = build_graph()
    final_state = graph.invoke(initial_state)
    return final_state
