"""Permission-enforced multi-agent quantitative research governance.

Defines policy checks and auditable temporal holdout boundaries. It does not itself
provide autonomous LLM agents or a broker connection.
"""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass
from pathlib import Path

HOLDOUT_FRACTION = 0.30
ROLE_CAPABILITIES = {
    "researcher": frozenset({"search_papers", "read_research_data", "propose_idea"}),
    "recipe_writer": frozenset({"search_papers", "read_research_data", "write_strategy_spec"}),
    "developer": frozenset({"read_strategy_spec", "write_strategy_code", "run_unit_tests", "read_public_market_data"}),
    "tester": frozenset({"read_strategy_code", "execute_validation_backtest", "read_validation_results"}),
    "risk_manager": frozenset({"read_candidate_backtest_summary", "read_locked_holdout", "evaluate_holdout"}),
    "reviewer": frozenset({"read_completed_job", "read_audit_log", "read_released_risk_report"}),
    "paper_trading_agent": frozenset({"read_paper_account", "submit_paper_order", "read_paper_positions"}),
    "orchestrator": frozenset({"assign_job", "read_job_status", "append_audit_event"}),
}
READ_ONLY_ROLES = frozenset({"tester", "risk_manager", "reviewer"})
LIVE_RESOURCES = frozenset({"live_terminal", "live_broker_credentials", "live_order_router"})

@dataclass(frozen=True)
class AccessDecision:
    allowed: bool
    role: str
    action: str
    resource: str
    reason: str

def authorize(role: str, action: str, resource: str = "general") -> AccessDecision:
    role, action = str(role or "").strip().lower(), str(action or "").strip().lower()
    resource = str(resource or "general").strip().lower()
    if resource in LIVE_RESOURCES or action in {"place_live_order", "connect_live_broker", "open_live_terminal"}:
        return AccessDecision(False, role, action, resource, "Live trading resources are prohibited for every research agent.")
    if role not in ROLE_CAPABILITIES:
        return AccessDecision(False, role, action, resource, "Unknown role; default deny.")
    if action in {"write_file", "modify_code", "delete_file", "change_strategy_parameters"} and role != "developer":
        return AccessDecision(False, role, action, resource, "Only the developer may modify strategy code or parameters.")
    if role in READ_ONLY_ROLES and action in {"write_file", "modify_code", "delete_file", "write_strategy_spec", "write_strategy_code"}:
        return AccessDecision(False, role, action, resource, "This role is read-only.")
    if resource in {"locked_holdout", "holdout_labels", "holdout_predictions"} and role != "risk_manager":
        return AccessDecision(False, role, action, resource, "Locked out-of-sample data is exclusively accessible to the risk manager.")
    if action in {"read_backtest_results", "read_validation_results"} and role in {"researcher", "recipe_writer", "developer", "orchestrator"}:
        return AccessDecision(False, role, action, resource, "Ideation and implementation roles cannot inspect backtest results.")
    if action not in ROLE_CAPABILITIES[role]:
        return AccessDecision(False, role, action, resource, "Action is not in this role's explicit allow-list.")
    return AccessDecision(True, role, action, resource, "Allowed by role policy.")

def chronological_holdout_indices(row_count: int, holdout_fraction: float = HOLDOUT_FRACTION) -> tuple[list[int], list[int]]:
    if row_count < 10:
        raise ValueError("At least 10 ordered observations are required.")
    if not 0.30 <= holdout_fraction < 0.50:
        raise ValueError("Holdout fraction must be at least 30% and below 50%.")
    cut = int(row_count * (1.0 - holdout_fraction))
    if cut <= 0 or cut >= row_count:
        raise ValueError("Invalid chronological split.")
    return list(range(cut)), list(range(cut, row_count))

def append_hash_chained_audit(path: str | Path, event: dict, actor_role: str = "orchestrator") -> dict:
    if not authorize(actor_role, "append_audit_event", "audit_log").allowed:
        raise PermissionError("Only the orchestrator may append audit events.")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    previous_hash, sequence = "0" * 64, 1
    if target.exists():
        lines = [line for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
        if lines:
            tail = json.loads(lines[-1])
            previous_hash = tail.get("event_hash", "")
            sequence = int(tail.get("sequence", 0)) + 1
            if len(previous_hash) != 64:
                raise ValueError("Existing audit log has an invalid hash chain tail.")
    body = {"sequence": sequence, "actor_role": actor_role, "previous_hash": previous_hash, "event": event}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    record = {**body, "event_hash": hashlib.sha256(canonical.encode("utf-8")).hexdigest()}
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    return record

def verify_audit_chain(path: str | Path) -> bool:
    target = Path(path)
    if not target.exists():
        return True
    previous_hash, sequence = "0" * 64, 1
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        event_hash = record.pop("event_hash", None)
        if record.get("previous_hash") != previous_hash or record.get("sequence") != sequence:
            return False
        canonical = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        if hashlib.sha256(canonical.encode("utf-8")).hexdigest() != event_hash:
            return False
        previous_hash, sequence = event_hash, sequence + 1
    return True
