# Multi-agent NSE Quant Research Governance

## Objective
Strictly separate strategy discovery, implementation, backtesting, out-of-sample risk review and final audit. Permissions are enforced in code, not merely described in agent prompts.

## Agent roles
- Researcher: searches literature, reads permitted development data and proposes hypotheses. Cannot see backtest results.
- Recipe writer: reads papers and permitted development data, writes a machine-readable strategy specification. Cannot access the locked holdout or backtest results.
- Developer: writes strategy code and unit tests. Cannot inspect backtest results, tune from those results, or access holdout observations.
- Tester: reads a frozen code commit and runs validation backtests. Read-only; cannot edit code, specifications, parameters or data. The orchestration service stores outputs.
- Risk manager: only role allowed to open the locked out-of-sample holdout. Read-only; evaluates risk but cannot change code, specifications or parameters.
- Reviewer: read-only access to completed jobs, audit logs and released risk reports. Cannot access raw locked holdout.
- Paper-trading agent: may interact only with an isolated paper account. Live broker credentials, live terminal and live order router are globally denied.
- Orchestrator: assigns tasks and appends audit events. Cannot read backtest results or locked holdout data.

## Data split and anti-leakage
- Sort observations chronologically before splitting.
- Default split: first 70% for research/development/validation; final 30% locked as out-of-sample holdout.
- Never shuffle time-series observations across the split.
- No researcher, recipe writer, developer, tester, reviewer or orchestrator can read raw holdout data. Only the risk manager can.
- Freeze code, strategy specification, parameter set, data version and execution assumptions before tester run and before risk manager unlocks holdout.
- If any strategy, feature or parameter changes after holdout inspection, mark the holdout consumed and require a new untouched future holdout. Never relabel the same holdout as unseen.

## Permissions
The explicit allow-list is implemented in src/agent_research_governance.py. Unknown roles and actions are denied. Tests in tests/test_agent_research_governance.py exercise the separation boundaries.

## Audit
The orchestrator can append hash-chained JSONL audit events. This is tamper-evident, not cryptographically immutable; production should also publish audit events to append-only storage with restricted write credentials.

## Research dashboard metrics
Track actual experiment IDs and states: proposed, spec-ready, code-frozen, validation-running, validation-rejected, risk-review, approved-for-paper, paper-monitoring and archived. Counts must come from the experiment ledger; never hardcode illustrative figures such as 1,989 tested, 1,936 rejected or 10 passed.

## Important limitations
This is a governance foundation and testable access-control module. It does not claim that eight autonomous AI agents are already connected. Every model/tool adapter must call authorize() before accessing a resource or performing an action. No live execution integration is included.
