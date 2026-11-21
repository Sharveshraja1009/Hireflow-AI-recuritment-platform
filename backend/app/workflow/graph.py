"""LangGraph orchestration of the seven HireFlow agents.

One StateGraph with a phase router at START. Human approval checkpoints end a run; the
recruiter's decision (via the API) re-enters the graph at the next phase. Durable workflow
state lives in the database (applications.workflow_stage, approval_requests), so workflows
survive restarts and can be resumed from any phase.

  screening: intake -> intelligence -> [job?] job_analysis -> matching -> decision -> communication(ack)
  match:     job_analysis -> matching -> decision -> communication(ack)
  schedule:  scheduling                       (after recruiter shortlist approval)
  invite:    communication(invitation)        (after recruiter confirms interview)
  message:   communication(follow-up/reminder)
  dispatch:  dispatch                         (after recruiter approves an email)
"""
import logging
import operator
import uuid
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..agents.communication import communication_agent, dispatch_agent
from ..agents.decision import decision_agent
from ..agents.intake import intake_agent
from ..agents.intelligence import intelligence_agent
from ..agents.job_analysis import job_analysis_agent
from ..agents.matching import matching_agent
from ..agents.scheduling import scheduling_agent
from ..database import SessionLocal
from ..models import AgentEvent

log = logging.getLogger("hireflow.workflow")


class WorkflowState(TypedDict, total=False):
    workflow_id: str
    phase: str
    resume_id: int | None
    job_id: int | None
    candidate_id: int | None
    application_id: int | None
    assessment_id: int | None
    interview_id: int | None
    communication_id: int | None
    comm_type: str | None
    schedule_request: dict
    criteria: dict
    profile: dict
    halt: bool
    failed: bool
    duplicate_of: int | None
    errors: list
    trail: list
    routes: Annotated[list, operator.add]


PHASE_ENTRY = {
    "screening": "intake",
    "match": "job_analysis",
    "schedule": "scheduling",
    "invite": "communication",
    "message": "communication",
    "dispatch": "dispatch",
}


def route_start(state: WorkflowState) -> str:
    return PHASE_ENTRY.get(state.get("phase", "screening"), "intake")


def after_intake(state: WorkflowState) -> str:
    return END if state.get("failed") or state.get("halt") else "intelligence"


def after_intelligence(state: WorkflowState) -> str:
    if state.get("failed"):
        return END
    return "job_analysis" if state.get("job_id") else END


def ok_or_end(next_node: str):
    def router(state: WorkflowState) -> str:
        return END if state.get("failed") else next_node

    router.__name__ = f"to_{next_node}"
    return router


def build_graph():
    g = StateGraph(WorkflowState)
    g.add_node("intake", intake_agent)
    g.add_node("intelligence", intelligence_agent)
    g.add_node("job_analysis", job_analysis_agent)
    g.add_node("matching", matching_agent)
    g.add_node("decision", decision_agent)
    g.add_node("communication", communication_agent)
    g.add_node("scheduling", scheduling_agent)
    g.add_node("dispatch", dispatch_agent)

    g.add_conditional_edges(START, route_start, list(PHASE_ENTRY.values()))
    g.add_conditional_edges("intake", after_intake, ["intelligence", END])
    g.add_conditional_edges("intelligence", after_intelligence, ["job_analysis", END])
    g.add_conditional_edges("job_analysis", ok_or_end("matching"), ["matching", END])
    g.add_conditional_edges("matching", ok_or_end("decision"), ["decision", END])
    g.add_conditional_edges("decision", ok_or_end("communication"), ["communication", END])
    g.add_edge("communication", END)
    g.add_edge("scheduling", END)
    g.add_edge("dispatch", END)
    return g.compile()


GRAPH = build_graph()


def new_workflow_id() -> str:
    return f"wf-{uuid.uuid4().hex[:12]}"


def run_workflow(db, phase: str, **inputs: Any) -> dict:
    state: WorkflowState = {"workflow_id": inputs.pop("workflow_id", None) or new_workflow_id(), "phase": phase,
                            "errors": [], "trail": [], "routes": [], **inputs}
    if phase == "screening" and state.get("job_id") is None:
        state["job_id"] = None
    db.add(AgentEvent(workflow_id=state["workflow_id"], agent_name="Workflow Orchestrator", event_type="routed",
                      message=f"LangGraph workflow started (phase: {phase})", data={k: v for k, v in inputs.items() if isinstance(v, (int, str))}))
    db.commit()
    final = GRAPH.invoke(state, config={"configurable": {"db": db}, "recursion_limit": 25})
    status = "failed" if final.get("failed") else "completed"
    db.add(AgentEvent(workflow_id=state["workflow_id"], agent_name="Workflow Orchestrator", event_type=status,
                      message=f"Workflow {status} ({len(final.get('trail', []))} agent steps)"))
    db.commit()
    return final


def run_workflow_background(phase: str, **inputs: Any) -> None:
    db = SessionLocal()
    try:
        run_workflow(db, phase, **inputs)
    except Exception:
        log.exception("Background workflow failed")
    finally:
        db.close()
