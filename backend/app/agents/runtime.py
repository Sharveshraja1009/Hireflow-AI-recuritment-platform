"""Agent runtime: wraps each agent as a LangGraph node with execution tracking.

Every node run creates an `agent_executions` row, emits `agent_events` (started, tool_call,
retry, completed/failed), logs tool invocations, measures duration and retries transient errors.
"""
import time
import traceback
from typing import Any, Callable

from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ..models import AgentEvent, AgentExecution, utcnow

ENGINE = "hireflow-local"
MAX_ATTEMPTS = 3


class TransientAgentError(RuntimeError):
    """Raise for errors worth retrying (locked DB, temporary IO problems)."""


class AgentContext:
    def __init__(self, db: Session, execution: AgentExecution, state: dict):
        self.db = db
        self.execution = execution
        self.state = state

    @property
    def workflow_id(self) -> str:
        return self.execution.workflow_id

    def event(self, event_type: str, message: str, **data):
        self.db.add(
            AgentEvent(
                execution_id=self.execution.id,
                workflow_id=self.execution.workflow_id,
                agent_name=self.execution.agent_name,
                event_type=event_type,
                message=message,
                data=data,
            )
        )

    def tool(self, name: str, summary: str, **args):
        """Record a deterministic tool invocation made by the agent."""
        calls = list(self.execution.tool_invocations or [])
        calls.append({"tool": name, "summary": summary, "args": args, "at": utcnow().isoformat()})
        self.execution.tool_invocations = calls
        self.event("tool_call", f"{name}: {summary}", tool=name, **args)

    def task(self, text: str):
        self.execution.current_task = text
        self.db.flush()


def agent_node(agent_name: str, task: str) -> Callable:
    def decorator(fn: Callable[[AgentContext, dict], dict]):
        def node(state: dict, config: Any) -> dict:
            db: Session = config["configurable"]["db"]
            execution = AgentExecution(
                workflow_id=state["workflow_id"],
                application_id=state.get("application_id"),
                resume_id=state.get("resume_id"),
                agent_name=agent_name,
                status="running",
                current_task=task,
                engine=ENGINE,
                tool_invocations=[],
                started_at=utcnow(),
            )
            db.add(execution)
            db.flush()
            ctx = AgentContext(db, execution, state)
            ctx.event("started", f"{agent_name} started: {task}")
            db.commit()
            t0 = time.perf_counter()
            attempt = 0
            while True:
                attempt += 1
                try:
                    update = fn(ctx, state) or {}
                    summary = update.pop("_summary", f"{agent_name} completed")
                    execution.status = update.pop("_status", "success")
                    execution.summary = summary
                    execution.attempts = attempt
                    execution.application_id = update.get("application_id", state.get("application_id"))
                    execution.finished_at = utcnow()
                    execution.duration_ms = int((time.perf_counter() - t0) * 1000)
                    ctx.event("completed", summary)
                    db.commit()
                    trail = list(state.get("trail") or []) + [{"agent": agent_name, "status": execution.status, "summary": summary}]
                    update["trail"] = trail
                    return update
                except (TransientAgentError, OperationalError) as exc:
                    db.rollback()
                    if attempt < MAX_ATTEMPTS:
                        ctx.event("retry", f"Transient error, retrying (attempt {attempt + 1}): {exc}")
                        db.commit()
                        time.sleep(0.2 * attempt)
                        continue
                    return _fail(db, ctx, execution, state, agent_name, exc, attempt, t0)
                except Exception as exc:  # non-retryable
                    db.rollback()
                    return _fail(db, ctx, execution, state, agent_name, exc, attempt, t0)

        node.__name__ = fn.__name__
        node.agent_name = agent_name
        return node

    return decorator


def _fail(db, ctx, execution, state, agent_name, exc, attempt, t0) -> dict:
    execution = db.merge(execution)
    ctx.execution = execution
    execution.status = "failed"
    execution.error = f"{type(exc).__name__}: {exc}"
    execution.summary = f"{agent_name} failed: {exc}"
    execution.attempts = attempt
    execution.finished_at = utcnow()
    execution.duration_ms = int((time.perf_counter() - t0) * 1000)
    ctx.event("failed", execution.summary, trace=traceback.format_exc(limit=3))
    db.commit()
    errors = list(state.get("errors") or []) + [{"agent": agent_name, "error": str(exc)}]
    trail = list(state.get("trail") or []) + [{"agent": agent_name, "status": "failed", "summary": str(exc)}]
    return {"failed": True, "errors": errors, "trail": trail}
